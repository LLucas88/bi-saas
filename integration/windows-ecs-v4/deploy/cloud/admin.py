"""Explicit tools for the isolated P2 acceptance environment only."""
import hashlib
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

import psycopg
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

password = Path('/secrets/pg_password').read_text().strip()
admin = f'postgresql://postgres:{password}@postgres/bi_v4_disposable'
os.environ['V4_MIGRATION_URL'] = admin.replace('postgresql://', 'postgresql+psycopg://', 1)
action = sys.argv[1]
with psycopg.connect(admin) as db:
    assert db.execute('SELECT current_database()').fetchone()[0] == 'bi_v4_disposable'

if action == 'bootstrap':
    subprocess.run([sys.executable, 'migrate.py'], check=True)
    subprocess.run([sys.executable, 'migrate.py'], check=True)
    target = Path('/secrets/runtime_dsn')
    if not target.exists():
        runtime_password = secrets.token_hex(32)
        with psycopg.connect(admin) as db:
            db.execute(sql.SQL('ALTER ROLE bi_v4_ingress PASSWORD {}').format(sql.Literal(runtime_password)))
        target.write_text(f'postgresql://bi_v4_ingress:{runtime_password}@postgres/bi_v4_disposable')
        target.chmod(0o444)
    with psycopg.connect(admin) as db:
        for row in json.loads(Path('/registration.json').read_text()):
            db.execute('''INSERT INTO ingest.collectors(id,tenant_id,feed,token_hash,test_only)
                          VALUES(%s,%s,'crm_brand_day',%s,true) ON CONFLICT(id) DO NOTHING''',
                       (row['collector_id'], row['tenant_id'], row['token_hash']))
    Path('/raw').mkdir(exist_ok=True)
    os.chown('/raw', 10001, 10001)
    os.chmod('/raw', 0o700)
    print('Migration replay, isolated collector registration, raw permissions: PASS')
elif action == 'test':
    runtime = Path('/secrets/runtime_dsn').read_text().strip()
    os.environ.update(V4_TEST_ADMIN_DSN=admin, V4_TEST_RUNTIME_DSN=runtime)
    # Existing tests use synthetic fault fixtures; real public HTTPS is tested from Windows separately.
    raise SystemExit(subprocess.call([sys.executable, '-m', 'pytest', 'tests/test_receiver.py', '-q', '--tb=short']))
elif action == 'audit':
    with psycopg.connect(admin) as db:
        print('PG_VERSION=' + db.execute('SHOW server_version').fetchone()[0])
        rows = db.execute('SELECT id,status,test_only,digest,private_name,size_bytes FROM ingest.batches').fetchall()
        print('BATCH_COUNT=' + str(len(rows)))
        for batch, status, test_only, digest, name, size in rows:
            data = (Path('/raw') / name).read_bytes()
            assert hashlib.sha256(data).hexdigest() == digest and len(data) == size
            assert status == 'received' and test_only
            print(json.dumps({'batch_id': str(batch), 'status': status, 'test_only': test_only,
                              'sha256': digest, 'size': size, 'raw_verified': True}))
        assert db.execute("SELECT bool_and(relrowsecurity AND relforcerowsecurity) FROM pg_class WHERE relnamespace='ingest'::regnamespace AND relkind='r'").fetchone()[0]
        print('RLS_FORCE=PASS')
        db.execute('SET ROLE bi_v4_reconciler')
        import reconcile
        report = reconcile.inventory(db, Path('/raw'))
        assert not any(report.values()), report
        print(json.dumps({'reconciliation': report}))
else:
    raise SystemExit('Unsupported action')
