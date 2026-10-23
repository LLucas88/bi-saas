"""Server-only RSA envelope import. Never marks email verified or prints credentials."""
import json
import subprocess
from setup_realm import request, ROOT, REALM, EMAIL

def main():
    result = subprocess.run(['openssl', 'pkeyutl', '-decrypt', '-inkey',
        str(ROOT / 'secrets/smtp-transfer-private.pem'), '-pkeyopt', 'rsa_padding_mode:oaep',
        '-pkeyopt', 'rsa_oaep_md:sha256', '-in', str(ROOT / 'smtp-input.enc')],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    data = json.loads(result.stdout)
    if set(data) != {'email', 'authorization_code'} or data['email'] != EMAIL:
        raise ValueError('Unexpected SMTP account')
    code = data['authorization_code']
    if not isinstance(code, str) or not all(ord(c) < 128 for c in code) or not code.isalpha() or len(code) != 16:
        raise ValueError('Expected QQ SMTP authorization code')
    _, auth = request('POST', '/realms/master/protocol/openid-connect/token', {
        'grant_type': 'password', 'client_id': 'admin-cli', 'username': 'bi-bootstrap',
        'password': (ROOT/'secrets/bootstrap_password').read_text().strip()}, form=True)
    prefix = '/admin/realms/' + REALM
    request('PUT', prefix, {'smtpServer': {'host': 'smtp.qq.com', 'port': '465', 'ssl': 'true',
        'starttls': 'false', 'auth': 'true', 'user': EMAIL, 'password': code, 'from': EMAIL,
        'fromDisplayName': 'BI 隔离验收'}, 'verifyEmail': True}, auth['access_token'])
    # Do not print the SMTP settings returned by the admin API (may contain secrets).
    print('SMTP_CONFIGURED: verification mail not sent yet; email verification not bypassed')

if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('SMTP_CONFIGURATION_FAILED: ' + type(exc).__name__)
        raise SystemExit(1)
