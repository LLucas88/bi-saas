"""One-time isolated P4 session registration; never production identity provisioning."""
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path
import psycopg
from psycopg import sql

password=Path('/secrets/pg_password').read_text().strip()
dsn=f'postgresql://postgres:{password}@postgres/bi_v4_disposable'
registration=json.loads(Path('/p4-registration.json').read_text())
action=sys.argv[1]
with psycopg.connect(dsn) as db:
    assert db.execute('SELECT current_database()').fetchone()[0]=='bi_v4_disposable'
if action=='bootstrap':
    os.environ['V4_MIGRATION_URL']=dsn.replace('postgresql://','postgresql+psycopg://',1)
    for _ in range(2):
        subprocess.run([sys.executable,'migrate.py'],check=True)
    with psycopg.connect(dsn) as db:
        for row in registration:
            db.execute('INSERT INTO ingest.bi_test_tenants(tenant_id) VALUES(%s) ON CONFLICT DO NOTHING',(row['tenant_id'],))
            db.execute('INSERT INTO ingest.bi_test_memberships(tenant_id,user_id) VALUES(%s,%s) ON CONFLICT DO NOTHING',(row['tenant_id'],row['user_id']))
            db.execute("INSERT INTO ingest.bi_test_sessions(token_hash,user_id,expires_at,revoked) VALUES(%s,%s,now()+%s*interval '1 second',%s) ON CONFLICT DO NOTHING",
                       (row['token_hash'],row['user_id'],-1 if row['name']=='expired' else 3600,row['name']=='revoked'))
            if not db.execute('SELECT 1 FROM ingest.bi_test_grants WHERE user_id=%s',(row['user_id'],)).fetchone():
                db.execute("INSERT INTO ingest.bi_test_grants(tenant_id,user_id,action,scope,brand_id,store_id,expires_at) VALUES(%s,%s,%s,%s,%s,%s,now()+interval '1 hour')",
                           (row['tenant_id'],row['user_id'],row['action'],row['scope'],row['brand_id'],row['store_id']))
                db.execute("INSERT INTO ingest.worker_audit(tenant_id,event,reason,details) VALUES(%s,'p4_test_session','Isolated API permission acceptance; expires in one hour',%s::jsonb)",(row['tenant_id'],json.dumps({'user_id':row['user_id'],'scope':row['scope']})))
        target=Path('/secrets/metrics_dsn')
        if not target.exists():
            secret=secrets.token_hex(32)
            db.execute(sql.SQL('ALTER ROLE bi_v4_metrics PASSWORD {}').format(sql.Literal(secret)))
            target.write_text(f'postgresql://bi_v4_metrics:{secret}@postgres/bi_v4_disposable')
            target.chmod(0o444)
    print('P4 migration + isolated expiring sessions + read-only runtime: PASS')
elif action=='revoke':
    with psycopg.connect(dsn) as db:
        for row in registration:
            db.execute('UPDATE ingest.bi_test_sessions SET revoked=true WHERE user_id=%s',(row['user_id'],))
            db.execute("INSERT INTO ingest.worker_audit(tenant_id,event,reason,details) VALUES(%s,'p4_test_revoke','Acceptance complete; test sessions revoked',%s::jsonb)",(row['tenant_id'],json.dumps({'user_id':row['user_id']})))
    print('All P4 acceptance sessions revoked')
elif action=='audit':
    with psycopg.connect(dsn) as db:
        assert db.execute('SELECT count(*) FROM ingest.crm_current').fetchone()[0]==90
        assert db.execute('SELECT count(*) FROM ingest.crm_history').fetchone()[0]==90
        assert db.execute("SELECT bool_and(relrowsecurity AND relforcerowsecurity) FROM pg_class WHERE relnamespace='ingest'::regnamespace AND relkind='r'").fetchone()[0]
        assert db.execute("SELECT NOT rolsuper AND NOT rolbypassrls FROM pg_roles WHERE rolname='bi_v4_metrics'").fetchone()[0]
        print(json.dumps({'current_rows':90,'history_rows':90,'rls_force':True,'unrevoked_test_sessions':db.execute('SELECT count(*) FROM ingest.bi_test_sessions WHERE NOT revoked AND expires_at>now()').fetchone()[0]}))
else:
    raise SystemExit('Unsupported operation')
