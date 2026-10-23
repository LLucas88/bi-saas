"""Minimal isolated login landing page; existing OIDC and authorization remain authoritative."""
from fastapi import Depends, HTTPException
from fastapi.responses import HTMLResponse
from core.authz.identity import authenticated_identity
from oidc_metrics import create_app

app = create_app()

@app.get('/', response_class=HTMLResponse)
def welcome():
    return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>BI 隔离验收</title><h1>BI 隔离验收</h1><p>仅使用隔离测试样本，尚未发布正式经营数据。</p><p><a href="/auth/oidc/start">登录 BI</a></p><p><a href="/identity/realms/bi-isolated/account/">初始化账号、修改密码和绑定手机验证码</a></p></html>'

@app.get('/access', response_class=HTMLResponse)
def access(identity=Depends(authenticated_identity)):
    if not identity.mfa_verified:
        raise HTTPException(403, 'mfa_required')
    return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>BI 身份验收</title><h1>登录和双重验证已通过</h1><p>当前为隔离验收环境，未发布正式经营数据。</p><p>经营数据查询还需逐次验证租户、动作和完整品牌权限。</p></html>'
