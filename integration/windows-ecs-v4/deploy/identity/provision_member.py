"""Audited explicit bootstrap for the requested human; existing isolated facts remain untouched."""
import json
from pathlib import Path
from uuid import UUID

from sqlalchemy import create_engine, text
from core.authz.authorization import PERMISSIONS

ROOT = Path('/opt/bi-identity-isolated')

def main():
    status = json.loads((ROOT / 'identity-status.json').read_text())
    # The retained sample tenant is supplied from a read-only cloud database inspection.
    tenant = UUID((ROOT / 'sample-tenant-id').read_text().strip())
    env = dict(line.split('=', 1) for line in (ROOT / 'secrets/migration.env').read_text().splitlines() if '=' in line)
    host = 'bi-identity-isolated-postgres-1'
    identity = create_engine('postgresql+psycopg://bi_identity_login:' + env['BI_IDENTITY_PASSWORD'] + '@' + host + '/bi_identity', hide_parameters=True)
    provision = create_engine('postgresql+psycopg://bi_provisioner_login:' + env['BI_PROVISIONER_PASSWORD'] + '@' + host + '/bi_identity', hide_parameters=True)
    with identity.begin() as db:
        user = db.execute(text('SELECT id FROM bi.user_accounts WHERE oidc_issuer=:issuer AND oidc_subject=:subject'), status).scalar()
        if not user:
            user = db.execute(text("INSERT INTO bi.user_accounts(email,display_name,oidc_issuer,oidc_subject) VALUES(:email,'BI 隔离验收管理员',:issuer,:subject) RETURNING id"), status).scalar_one()
    with provision.begin() as db:
        db.execute(text("SELECT set_config('app.tenant_id',:tenant,true)"), {'tenant': str(tenant)})
        db.execute(text("INSERT INTO bi.tenants(id,slug,display_name) VALUES(:tenant,'dazachen-isolated','打杂陈（隔离验收）') ON CONFLICT(id) DO NOTHING"), {'tenant': tenant})
        member = db.execute(text('SELECT id FROM bi.tenant_memberships WHERE tenant_id=:tenant AND user_id=:user'), {'tenant': tenant, 'user': user}).scalar()
        if not member:
            member = db.execute(text('INSERT INTO bi.tenant_memberships(tenant_id,user_id,joined_at) VALUES(:tenant,:user,now()) RETURNING id'), {'tenant': tenant, 'user': user}).scalar_one()
        role = db.execute(text("SELECT id FROM bi.roles WHERE tenant_id=:tenant AND role_key='owner'"), {'tenant': tenant}).scalar()
        if not role:
            role = db.execute(text("INSERT INTO bi.roles(tenant_id,role_key,label,is_system) VALUES(:tenant,'owner','隔离工作区管理员',true) RETURNING id"), {'tenant': tenant}).scalar_one()
        for action in PERMISSIONS:
            db.execute(text('INSERT INTO bi.role_permissions VALUES(:tenant,:role,:action) ON CONFLICT DO NOTHING'), {'tenant': tenant, 'role': role, 'action': action})
        if not db.execute(text("SELECT id FROM bi.role_assignments WHERE tenant_id=:tenant AND membership_id=:member AND role_id=:role AND scope_type='tenant'"), {'tenant': tenant, 'member': member, 'role': role}).scalar():
            db.execute(text("INSERT INTO bi.role_assignments(tenant_id,membership_id,role_id,scope_type) VALUES(:tenant,:member,:role,'tenant')"), {'tenant': tenant, 'member': member, 'role': role})
        brand = db.execute(text("SELECT id FROM bi.brands WHERE tenant_id=:tenant AND brand_code='xy-1356675'"), {'tenant': tenant}).scalar()
        if not brand:
            brand = db.execute(text("INSERT INTO bi.brands(tenant_id,brand_code,name) VALUES(:tenant,'xy-1356675','打杂陈') RETURNING id"), {'tenant': tenant}).scalar_one()
        db.execute(text("INSERT INTO bi_platform.platform_audit_events(actor_user_id,tenant_id,action,resource_type,outcome) VALUES(:user,:tenant,'identity.isolated.bootstrap','tenant','allowed')"), {'user': user, 'tenant': tenant})
    binding = {'tenant_id': str(tenant), 'brand_id': str(brand), 'source_brand_id': '1356675',
               'approved_by': 'explicit-user-2026-10-23', 'reason': 'Existing real sample isolation only; no production publication'}
    (ROOT / 'bindings.json').write_text(json.dumps({'version': 1, 'bindings': [binding]}))
    (ROOT / 'membership-status.json').write_text(json.dumps({'user_id': str(user), 'tenant_id': str(tenant), 'brand_id': str(brand), 'test_only': True}))
    print('PASS: issuer+subject bound, isolated tenant/brand owner provisioned, audit recorded; no email verification bypass')

if __name__ == '__main__':
    main()
