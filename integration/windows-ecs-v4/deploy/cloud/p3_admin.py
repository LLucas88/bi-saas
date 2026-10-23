"""Explicit isolated cloud migration, approved mapping and real-source reconciliation."""
import hashlib
import json
import os
import secrets
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import psycopg
from psycopg import sql

sys.path.insert(0, '/app')
from crm_parser import HEADERS, fingerprint, parse
from worker_admin import replay

password = Path('/secrets/pg_password').read_text().strip()
dsn = f'postgresql://postgres:{password}@postgres/bi_v4_disposable'
action = sys.argv[1]
registration = json.loads(Path('/registration.json').read_text())[0]
tenant, collector = registration['tenant_id'], registration['collector_id']
with psycopg.connect(dsn) as db:
    assert db.execute('SELECT current_database()').fetchone()[0] == 'bi_v4_disposable'
if action == 'bootstrap':
    os.environ['V4_MIGRATION_URL'] = dsn.replace('postgresql://','postgresql+psycopg://',1)
    for _ in range(2):
        subprocess.run([sys.executable,'migrate.py'],check=True)
    with psycopg.connect(dsn) as db:
        existing = db.execute('SELECT tenant_id::text,brand_id,brand_name,crm_brand_id FROM ingest.crm_routes WHERE collector_id=%s',(collector,)).fetchone()
        assert existing is None or existing == (tenant,'1356675','打杂陈','65380125')
        if existing is None:
            db.execute("INSERT INTO ingest.crm_routes(collector_id,tenant_id,brand_id,brand_name,crm_brand_id) VALUES(%s,%s,'1356675','打杂陈','65380125')",(collector,tenant))
            db.execute("INSERT INTO ingest.worker_audit(tenant_id,event,reason,details) VALUES(%s,'approve_route','User confirmed same tenant; isolated real sample only',%s::jsonb)",(tenant,json.dumps({'collector_id':collector,'xy_brand_id':'1356675','crm_brand_id':'65380125'})))
        fields = [{'name': name, 'type': 'date_YYYYMMDD' if i==0 else 'identifier' if i==1 else 'string' if i==2 else 'source_numeric'} for i,name in enumerate(HEADERS)]
        db.execute("UPDATE ingest.feed_definitions SET definition=definition || %s::jsonb WHERE code='crm_brand_day'",(json.dumps({'fields':fields,'source_warning':'90-day sample; date filter refresh unconfirmed; test only'}),))
        target = Path('/secrets/worker_dsn')
        if not target.exists():
            secret = secrets.token_hex(32)
            db.execute(sql.SQL('ALTER ROLE bi_v4_worker PASSWORD {}').format(sql.Literal(secret)))
            target.write_text(f'postgresql://bi_v4_worker:{secret}@postgres/bi_v4_disposable')
            target.chmod(0o444)
    print('P3 migration replay + approved isolated route + restricted worker: PASS')
elif action == 'audit':
    with psycopg.connect(dsn) as db:
        rows = db.execute('SELECT id,status,test_only,digest,private_name,size_bytes,captured_at FROM ingest.batches WHERE collector_id=%s',(collector,)).fetchall()
        assert len(rows)==1
        batch,status,test_only,digest,name,size,captured=rows[0]
        blob=(Path('/raw')/name).read_bytes()
        assert hashlib.sha256(blob).hexdigest()==digest and len(blob)==size
        expected=parse(blob,'1356675','打杂陈')
        assert len(expected)==90 and status=='succeeded' and test_only
        expected={r['day']:json.loads(r['metrics'],parse_float=Decimal) for r in expected}
        for table in ('crm_current','crm_history'):
            actual=db.execute(sql.SQL('SELECT day,metrics::text,test_only FROM ingest.{} WHERE tenant_id=%s').format(sql.Identifier(table)),(tenant,)).fetchall()
            assert len(actual)==90 and all(r[2] for r in actual)
            assert {r[0].isoformat():json.loads(r[1],parse_float=Decimal) for r in actual}==expected
        checkpoint=db.execute('SELECT last_capture,last_fingerprint FROM ingest.crm_routes WHERE collector_id=%s',(collector,)).fetchone()
        assert checkpoint==(captured,fingerprint(parse(blob,'1356675','打杂陈')))
        assert db.execute("SELECT bool_and(relrowsecurity AND relforcerowsecurity) FROM pg_class WHERE relnamespace='ingest'::regnamespace AND relkind='r'").fetchone()[0]
        assert db.execute("SELECT NOT rolsuper AND NOT rolbypassrls FROM pg_roles WHERE rolname='bi_v4_worker'").fetchone()[0]
        db.execute('SET ROLE bi_v4_worker')
        assert db.execute('SELECT count(*) FROM ingest.crm_current').fetchone()[0]==0
        db.execute("SELECT set_config('app.tenant_id',%s,true)",(json.loads(Path('/registration.json').read_text())[1]['tenant_id'],))
        assert db.execute('SELECT count(*) FROM ingest.crm_current').fetchone()[0]==0
        db.execute("SELECT set_config('app.tenant_id',%s,true)",(tenant,))
        assert db.execute('SELECT count(*) FROM ingest.crm_current').fetchone()[0]==90
        print(json.dumps({'batch_id':str(batch),'status':status,'current_rows':90,'history_rows':90,'numeric_cells_compared':90*22,'all_source_values_equal':True,'date_min':min(expected),'date_max':max(expected),'checkpoint_atomic':True,'rls_missing_wrong_correct':True,'test_only':True}))
elif action == 'review':
    with psycopg.connect(dsn) as db:
        print(json.dumps(db.execute("SELECT id::text,status,error_code,attempts FROM ingest.batches WHERE test_only AND status IN ('quarantined','failed')").fetchall()))
elif action == 'replay':
    with psycopg.connect(dsn) as db:
        replay(db,sys.argv[2],sys.argv[3])
    print('Reviewed isolated replay queued; all validations remain active')
else:
    raise SystemExit('Unsupported isolated operation')
