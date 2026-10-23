"""Server-only API credentials and new metadata DB; never mutate retained facts."""
import json
import os
from pathlib import Path
import secrets
import psycopg

ROOT = Path('/opt/bi-identity-isolated')
folder = ROOT / 'secrets'

def write(name, value, mode=0o600):
    path = folder / name
    if path.exists():
        return path.read_text().strip()
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    with os.fdopen(fd, 'w') as out:
        out.write(value)
    return value

def main():
    host = 'bi-identity-isolated-postgres-1'
    pg = (folder / 'pg_password').read_text().strip()
    admin = f'postgresql://postgres:{pg}@{host}/postgres'
    with psycopg.connect(admin, autocommit=True) as db:
        if not db.execute("SELECT 1 FROM pg_database WHERE datname='bi_identity'").fetchone():
            db.execute('CREATE DATABASE bi_identity')
    migration = {'ADMIN_DSN': admin.rsplit('/', 1)[0] + '/bi_identity'}
    migration['MIGRATOR_PASSWORD'] = write('migrator_password', secrets.token_urlsafe(36))
    migration['MIGRATION_DATABASE_URL'] = f"postgresql+psycopg://bi_migrator:{migration['MIGRATOR_PASSWORD']}@{host}/bi_identity"
    for role in ['API', 'PLATFORM_ADMIN', 'SYNC_WORKER', 'EXPORT_WORKER', 'CONNECTOR_ADMIN', 'IDENTITY', 'PROVISIONER', 'SCHEDULER', 'MONITOR']:
        migration['BI_' + role + '_PASSWORD'] = write(role.lower() + '_password', secrets.token_urlsafe(36))
    write('migration.env', '\n'.join(k + '=' + v for k, v in migration.items()) + '\n')
    session = write('session_password', secrets.token_hex(32))
    write('redis.conf', 'bind 0.0.0.0\nprotected-mode yes\nrequirepass ' + session + '\nsave ""\nappendonly no\nmaxmemory 40mb\nmaxmemory-policy noeviction\n', 0o444)
    facts = Path('/run/facts-secret/metrics_dsn').read_text().strip().replace('@postgres/', '@bi-v4-cloud-isolated-postgres-1/')
    write('facts_dsn', facts, 0o444)
    config = dict(DATABASE_URL=f"postgresql+psycopg://bi_api_login:{migration['BI_API_PASSWORD']}@{host}/bi_identity",
        IDENTITY_DATABASE_URL=f"postgresql+psycopg://bi_identity_login:{migration['BI_IDENTITY_PASSWORD']}@{host}/bi_identity",
        EXPECTED_DB_LOGIN='bi_api_login', APP_ORIGIN='https://115.29.232.180',
        OIDC_ISSUER='https://115.29.232.180/identity/realms/bi-isolated',
        OIDC_INTERNAL_URL='http://bi-identity-keycloak:8080/identity/realms/bi-isolated',
        OIDC_CLIENT_ID='bi-tenant', OIDC_CLIENT_SECRET=(folder/'tenant_client_secret').read_text().strip(),
        SESSION_REDIS_URL='redis://:' + session + '@sessions:6379/0',
        V4_METRICS_DSN_FILE='/run/secrets/facts_dsn', V4_OIDC_BINDINGS_FILE='/run/bi/bindings.json')
    write('api.env', '\n'.join(k + '=' + v for k, v in config.items()) + '\n')
    if not (ROOT / 'bindings.json').exists():
        (ROOT / 'bindings.json').write_text(json.dumps({'version': 1, 'bindings': []}))
    print('Identity metadata DB and independent runtime credentials prepared; values suppressed')

if __name__ == '__main__':
    main()
