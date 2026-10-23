"""Real public HTTPS acceptance; does not submit human credentials or automate a browser."""
import json
from urllib.parse import urlparse, parse_qs
from uuid import uuid4
import httpx

ORIGIN = 'https://115.29.232.180'
checks = {}

def check(name, condition):
    if not condition:
        raise AssertionError(name)
    checks[name] = 'PASS'

with httpx.Client(base_url=ORIGIN, verify=True, trust_env=False, timeout=20, follow_redirects=False) as client:
    for path in ['/', '/health/live', '/health/edge']:
        check('https_' + path, client.get(path).status_code == 200)
    discovery = client.get('/identity/realms/bi-isolated/.well-known/openid-configuration')
    check('discovery', discovery.status_code == 200)
    provider = discovery.json()
    check('exact_issuer', provider['issuer'] == ORIGIN + '/identity/realms/bi-isolated')
    check('https_endpoints', all(provider[k].startswith(ORIGIN + '/identity/') for k in ['authorization_endpoint', 'token_endpoint', 'jwks_uri']))
    check('jwks', len(client.get(provider['jwks_uri']).json()['keys']) > 0)
    for path in ['/identity/admin/', '/identity/admin/master/console/', '/identity/realms/master/.well-known/openid-configuration', '/identity/health/ready']:
        check('blocked_' + path, client.get(path).status_code == 404)
    check('unauth_session', client.get('/auth/session').status_code == 401)
    check('unsolicited_callback', client.get('/auth/oidc/callback?code=invalid&state=invalid').status_code == 400)
    login = client.get('/auth/oidc/start')
    check('login_redirect', login.status_code == 302)
    location = login.headers['location']
    params = parse_qs(urlparse(location).query)
    check('pkce_S256', params['code_challenge_method'] == ['S256'] and len(params['code_challenge'][0]) >= 43)
    check('exact_callback', params['redirect_uri'] == [ORIGIN + '/auth/oidc/callback'])
    cookie = login.headers['set-cookie']
    check('secure_flow_cookie', all(flag in cookie for flag in ['Secure', 'HttpOnly', 'SameSite=lax', '__Host-bi_tenant_flow']))
    page = client.get(location)
    check('real_login_form', page.status_code == 200 and 'name="username"' in page.text and 'name="password"' in page.text)
    bad = {k: v[0] for k, v in params.items()}
    bad['redirect_uri'] = 'https://unapproved.invalid/callback'
    check('unapproved_redirect_denied', client.get(provider['authorization_endpoint'], params=bad).status_code == 400)
    query = '/v1/bi/tenants/' + str(uuid4()) + '/brands/' + str(uuid4()) + '/crm-brand-day/query'
    check('query_requires_login', client.post(query, json={}, headers={'Origin': ORIGIN}).status_code == 401)
    check('cross_origin_denied', client.post(query, json={}, headers={'Origin': 'https://unapproved.invalid'}).status_code == 403)
    old = '/v1/bi/tenants/' + str(uuid4()) + '/crm-brand-day/query'
    check('old_metrics_still_denies_anonymous', client.post(old, json={'brand_id': '1356675', 'date_from': '2026-07-15', 'date_to': '2026-10-13', 'metrics': ['订单量']}).status_code == 401)
print(json.dumps({'checks': checks, 'passed': len(checks), 'human_login_mfa': 'PENDING_USER', 'test_only': True}, ensure_ascii=False))
