"""Real workbook over public HTTPS; local tokens protected with Windows DPAPI."""
import hashlib
import json
import secrets
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import agent

state = Path('.local/p2-cloud-20261023')
state.mkdir(parents=True, exist_ok=True)
mode = sys.argv[1]
expected_status = 'succeeded' if mode == 'p3' else 'received'
if mode == 'prepare':
    assert not (state / 'registration.json').exists(), 'Registration already prepared'
    rows = []
    for index in range(2):
        token = secrets.token_urlsafe(48)
        agent.save_token(state / f'token-{index}.dpapi', token)
        rows.append({'collector_id': str(uuid.uuid4()), 'tenant_id': str(uuid.uuid4()),
                     'token_hash': hashlib.sha256(token.encode()).hexdigest()})
    (state / 'registration.json').write_text(json.dumps(rows))
    print('Prepared two isolated test identities; tokens DPAPI encrypted')
    raise SystemExit(0)

blob = Path('D:/HuaweiMoveData/Users/HUAWEI/Desktop/自动采集-20261013-110248-打杂陈.xlsx').read_bytes()
digest = hashlib.sha256(blob).hexdigest()
assert digest == agent.ISOLATED_SAMPLE
tokens = [agent.read_token(state / f'token-{i}.dpapi') for i in range(2)]
base = 'https://115.29.232.180'
with httpx.Client(base_url=base, verify=True, trust_env=False, timeout=120) as client:
    def post(token, test_only='true', feed='crm_brand_day'):
        return client.post('/v1/ingest/batches', headers={'Authorization': 'Bearer ' + token,
                           'X-File-SHA256': digest},
                           data={'feed_code': feed, 'client_batch_key': hashlib.sha256(f'{feed}:{digest}'.encode()).hexdigest(),
                                 'captured_at_utc': '2026-10-13T03:02:30Z', 'test_only': test_only},
                           files={'file': ('isolated-real-sample.xlsx', blob)})
    assert client.get('/health/live').status_code == 200
    if mode == 'verify':
        first = post(tokens[0])
        assert first.status_code == 202, first.text
        batch = first.json()['batch_id']
        assert first.json()['status'] == 'received'
        (state / 'batch.json').write_text(json.dumps({'batch_id': batch, 'digest': digest}))
    else:
        batch = json.loads((state / 'batch.json').read_text())['batch_id']
    duplicate = post(tokens[0])
    assert duplicate.status_code == 200 and duplicate.json()['batch_id'] == batch
    with ThreadPoolExecutor(max_workers=4) as pool:
        replies = list(pool.map(lambda _: post(tokens[0]), range(4)))
    assert all(r.status_code == 200 and r.json()['batch_id'] == batch for r in replies)
    path = '/v1/ingest/batches/' + batch
    assert client.get(path, headers={'Authorization': 'Bearer ' + tokens[0]}).json()['status'] == expected_status
    assert client.get(path, headers={'Authorization': 'Bearer ' + tokens[1]}).status_code == 404
    assert client.get(path).status_code == 401
    assert post(tokens[0], test_only='false').status_code == 403
    assert post(tokens[0], feed='unapproved_feed').status_code == 403
    print(json.dumps({'mode': mode, 'batch_id': batch, 'sha256': digest, 'bytes': len(blob),
                      'strict_https': 'PASS', 'idempotency': 'PASS', 'concurrent_duplicate': 'PASS',
                      'cross_tenant_404': 'PASS', 'no_auth_401': 'PASS',
                      'production_flag_403': 'PASS', 'unapproved_feed_403': 'PASS',
                      'status': expected_status, 'business_published': False}))
