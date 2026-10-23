"""One-time server secrets. Never resets existing credentials; Python 3.6 compatible."""
import os
import secrets
from pathlib import Path

root = Path('/opt/bi-identity-isolated')
folder = root / 'secrets'
folder.mkdir(mode=0o700, parents=True, exist_ok=True)
os.chmod(str(folder), 0o700)

def secret(name):
    path = folder / name
    if not path.exists():
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as out:
            out.write(secrets.token_urlsafe(36))
    return path.read_text().strip()

pg = secret('pg_password')
kc_pg = secret('keycloak_db_password')
bootstrap = secret('bootstrap_password')
secret('tenant_client_secret')
secret('platform_client_secret')
secret('initial_user_password')
target = folder / 'keycloak.env'
if not target.exists():
    fd = os.open(str(target), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as out:
        out.write('KC_DB_PASSWORD=' + kc_pg + '\nKC_BOOTSTRAP_ADMIN_USERNAME=bi-bootstrap\nKC_BOOTSTRAP_ADMIN_PASSWORD=' + bootstrap + '\n')
sql = folder / 'init-keycloak.sql'
if not sql.exists():
    fd = os.open(str(sql), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, 'w') as out:
        out.write("CREATE ROLE keycloak_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD '" + kc_pg + "';\nALTER DATABASE keycloak OWNER TO keycloak_app;\nREVOKE ALL ON DATABASE keycloak FROM PUBLIC;\nGRANT CONNECT ON DATABASE keycloak TO keycloak_app;\n")
print('Identity secrets ready; values suppressed')
