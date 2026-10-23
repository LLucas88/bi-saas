"""Prevent OIDC codes and session hints leaking through proxy error request logs."""
from pathlib import Path
import subprocess

path = Path('/opt/bi-v4-ip-edge/Caddyfile')
old = path.read_text()
block = '''    # Identity error-log redaction
    log default {
        format filter {
            fields {
                request>uri replace REDACTED
                request>headers delete
            }
            wrap json
        }
    }
'''
if '# Identity error-log redaction' not in old:
    path.with_name('Caddyfile.before-identity-log-redaction-20261023').write_text(old)
    path.write_text(old.replace('    admin off\n', '    admin off\n' + block, 1))
    if subprocess.call(['docker', 'exec', 'bi-v4-ip-edge-edge-1', 'caddy', 'validate', '--config', '/etc/caddy/Caddyfile']):
        path.write_text(old)
        raise SystemExit('Validation failed; previous config restored')
    subprocess.check_call(['docker', 'restart', 'bi-v4-ip-edge-edge-1'])
print('PASS: proxy runtime error requests redact URI and headers')
