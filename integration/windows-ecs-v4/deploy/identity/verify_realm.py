"""Read-only real Keycloak admin API checks; no credential values in output."""
import json
from setup_realm import request, ROOT, REALM, EMAIL

_, auth = request('POST', '/realms/master/protocol/openid-connect/token', {
    'grant_type': 'password', 'client_id': 'admin-cli', 'username': 'bi-bootstrap',
    'password': (ROOT / 'secrets/bootstrap_password').read_text().strip()}, form=True)
token = auth['access_token']
prefix = '/admin/realms/' + REALM

def get(path=''):
    return request('GET', prefix + path, token=token)[1]

realm = get()
assert not realm['registrationAllowed'] and not realm['resetPasswordAllowed'] and realm['bruteForceProtected']
assert realm['browserFlow'] == 'bi-required-password-otp'
executions = get('/authentication/flows/bi-required-password-otp/executions')
assert {e['providerId'] for e in executions} == {'auth-username-password-form', 'auth-otp-form'}
assert all(e['requirement'] == 'REQUIRED' for e in executions)
for execution in executions:
    config = get('/authentication/config/' + execution['authenticationConfig'])
    assert config['alias'] == ('bi-reference-otp' if execution['providerId'] == 'auth-otp-form' else 'bi-reference-pwd')
    assert config['config']['default.reference.value'] in {'**********', 'pwd', 'otp'}  # API masks values; independently checked in DB
for kind in ['tenant', 'platform']:
    client = get('/clients?clientId=bi-' + kind)[0]
    assert client['enabled'] == (kind == 'tenant')
    assert not client['directAccessGrantsEnabled'] and not client['serviceAccountsEnabled'] and not client['publicClient']
    assert client['attributes']['pkce.code.challenge.method'] == 'S256'
users = get('/users?username=' + EMAIL + '&exact=true')
assert len(users) == 1
user = users[0]
credentials = get('/users/' + user['id'] + '/credentials')
print(json.dumps({'required_password_and_otp_flow': True, 'amr_config_bound_to_executions': True,
    'no_registration_or_password_grant': True, 'platform_disabled': True,
    'account_email': user['email'], 'email_verified': user.get('emailVerified', False),
    'otp_enrolled': any(c['type'] == 'otp' for c in credentials),
    'pending_actions': user.get('requiredActions', []), 'test_only': True}))
