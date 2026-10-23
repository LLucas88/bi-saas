"""Narrow route addition, saved rollback, validate before restarting BI-only edge."""
from pathlib import Path
import subprocess

root = Path('/opt/bi-v4-ip-edge')
path = root / 'Caddyfile'
backup = root / 'Caddyfile.before-identity-20261023'
original = path.read_text()
if '# BI isolated identity routes' in original:
    raise SystemExit('Identity routes already installed; no change')
if backup.exists():
    raise SystemExit('Existing rollback file requires inspection')
addition = '''    # BI isolated identity routes
    @identity path /identity/realms/bi-isolated/* /identity/resources/*
    handle @identity {
        request_body {
            max_size 64KB
        }
        reverse_proxy bi-identity-keycloak:8080 {
            header_up X-Forwarded-Host 115.29.232.180
            header_up X-Forwarded-Proto https
            header_up X-Forwarded-Port 443
        }
    }
    handle /identity/* {
        respond "Not found" 404
    }
    @identityApi path / /access /auth/* /api/v1/me/tenants
    handle @identityApi {
        request_body {
            max_size 8KB
        }
        reverse_proxy bi-identity-api:8000
    }
    @identityQuery path_regexp identityQuery ^/v1/bi/tenants/[^/]+/brands/[^/]+/crm-brand-day/query$
    handle @identityQuery {
        request_body {
            max_size 8KB
        }
        reverse_proxy bi-identity-api:8000
    }
'''
assert original.count('    @receiver path') == 1
backup.write_text(original)
path.write_text(original.replace('    @receiver path', addition + '    @receiver path', 1))
result = subprocess.call(['docker', 'exec', 'bi-v4-ip-edge-edge-1', 'caddy', 'validate', '--config', '/etc/caddy/Caddyfile'])
if result:
    path.write_text(original)
    raise SystemExit('Caddy validation failed; previous config restored')
subprocess.check_call(['docker', 'restart', 'bi-v4-ip-edge-edge-1'])
print('BI edge routes installed; original ingestion/metrics routes retained; rollback saved')
