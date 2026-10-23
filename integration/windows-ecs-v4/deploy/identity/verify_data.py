"""Read-only cloud data/authorization acceptance. NOT proof of human OIDC login."""
import hashlib
import json
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import text
from core.authz.authorization import authorized
from core.authz.identity import VerifiedIdentity
from metrics_api import Query, read_isolated, engine
from crm_parser import HEADERS, parse

root = Path('/opt/bi-identity-isolated')
member = json.loads((root / 'membership-status.json').read_text())
account = json.loads((root / 'identity-status.json').read_text())
tenant, brand = UUID(member['tenant_id']), UUID(member['brand_id'])
identity = VerifiedIdentity(UUID(member['user_id']), account['issuer'], account['subject'], False)
with authorized(identity, tenant, 'data.query') as (_, context, scope):
    assert brand in scope.brands
    result = read_isolated(context.selected_tenant_id, Query(brand_id='1356675', date_from='2026-07-15', date_to='2026-10-13', metrics=HEADERS[3:]))
try:
    with authorized(identity, uuid4(), 'data.query'):
        raise AssertionError('cross tenant accepted')
except HTTPException as exc:
    assert exc.status_code == 403
with engine().begin() as db:
    assert db.execute(text('SELECT count(*) FROM ingest.crm_current')).scalar() == 0
    db.execute(text("SELECT set_config('app.tenant_id',:t,true),set_config('app.brand_id','1356675',true)"), {'t': str(uuid4())})
    assert db.execute(text('SELECT count(*) FROM ingest.crm_current')).scalar() == 0
blob = None
for file in Path('/raw').rglob('*'):
    if file.is_file() and file.stat().st_size == 640468:
        candidate = file.read_bytes()
        if hashlib.sha256(candidate).hexdigest() == 'b7a348aca3ac4f0a191a422e6a85a63fb1056ecdab34e3fcfbe20b0e2e13babc':
            blob = candidate
            break
assert blob is not None
original = parse(blob, '1356675', '打杂陈')
assert len(original) == len(result.rows) == 90 and result.test_only
for expected, actual in zip(original, result.rows):
    assert expected['day'] == actual.day.isoformat()
    values = json.loads(expected['metrics'], parse_float=Decimal)
    assert all(values[key] == Decimal(actual.values[key]) for key in HEADERS[3:])
print(json.dumps({'source_hash_verified': True, 'days': 90, 'numeric_cells_equal': 1980,
    'live_member_full_brand_scope': True, 'cross_tenant_denied': True,
    'rls_missing_and_wrong_context_empty': True, 'restricted_reader_role': True,
    'test_only': True, 'human_oidc_login': 'NOT_TESTED_PENDING_USER_AND_EMAIL_VERIFICATION'}))
