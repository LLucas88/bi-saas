# P1 交付与实测记录

日期：2026-10-22。本轮仅 P1，不进入 P2。

## 启动与登录

首次本地初始化（仓库根目录，先安装 Python/Node 依赖）：

```powershell
cd D:\BI开发
.venv/Scripts/python.exe scripts/init-env.py
docker compose up --build -d --wait --wait-timeout 240
.venv/Scripts/python.exe scripts/setup-keycloak.py
.venv/Scripts/python.exe scripts/provision-local.py
```

已经初始化后只需 `docker compose up -d --wait`。初始化命令不会重置既有账号密码；本地合成租户 UUID 稳定，可重复执行。迁移由独立 migrate 容器执行，不用运行 API 身份建表。

- 商户：https://localhost:19443/access
- 平台：https://127.0.0.1:19444/access
- 工程状态：http://localhost:18080
- 本地 Keycloak：http://localhost:18081

Keycloak 使用开发模式，仅绑定本机；Caddy 使用本地 CA。未自动导入 Windows 信任库，普通浏览器可能提示证书未受信任。不要将此开发配置当作公网发布配置。

初始化账号为 p1-owner、p1-viewer、p1-platform、p1-invitee。随机密码只在被忽略的 `.local/p1-accounts.json`，不在本文或聊天中。平台账号的 `authenticator_base32` 可导入 TOTP 应用；`otp_secret` 是 Keycloak 凭据原始编码，仅供本地自动化。生产平台账号须自行安全绑定 MFA，不能照搬测试凭据。

Owner 有合成 A/B 两工作区；Viewer 仅 A 的第一个品牌；Invitee 最初无工作区，需接受邀请。浏览器验收会给 Invitee 分配 A 的品牌范围，不含真实经营数据。

管理角色、权限、品牌门店和成员的接口来自实际 OpenAPI，生成到 packages/contracts。最小 UI 提供登录、切换、门店列表、成员启停、创建/接受邀请、平台审计。角色与组织高级管理当前通过受控 API 完成，未实现完整后台表单。邀请 URL 用 fragment 携带一次性令牌，避免令牌进入 HTTP URL 日志；未登录的收件人需先登录再重新打开邀请链接。

## 实际测试结果

| 检查 | 实际结果 |
|---|---|
| 开始实施前完整 P0 基线 | 75 passed，1 warning |
| 首轮 P1 PG/Redis/HTTP | 99 passed，1 warning |
| 最终独立测试镜像，真实 PG17/Redis，全部测试 | **110 passed，0 failed，0 skipped，1 warning，22.71s** |
| Ruff、TS 类型、Prettier | PASS |
| OpenAPI 导出与 TS 自动生成 | PASS |
| Linux Next.js 生产构建及 Python 运行镜像 | PASS |
| 实际 Keycloak 浏览器登录/错误 OTP/正确 MFA/A-B-A/范围隔离/审计/退出 | PASS |
| 最终邀请链接 UI 验收 | PASS，创建→真实收件人登录→链接接受→门店范围→重放拒绝 |
| 独立 Session Redis 网络实测 | PASS，Worker/另一侧 API 无法连接，自己的认证连接正常 |
| 远端 GitHub Actions | 未执行；工作流已扩展为 P0/P1 门禁 |
| 生产 OIDC、PG18、云发布、生产证书/备份/压测 | 未执行 |

唯一 warning 为 Starlette TestClient/httpx 弃用提示。API/签名用例使用外部 IdP HTTP fixture 和真实 RSA 验签，不是实际 Keycloak 的替代验收；另外执行的浏览器测试才验证真实 IdP。所有数据库用例都连接真实 PostgreSQL 普通运行 LOGIN，没有 SQLite 降级或 owner 身份替代。

## 失败到通过的证据

- 租户品牌接口未实现：404 导致失败，接入身份和授权后通过。`.local/p1-red-authorization.log`。
- 动作范围检查未实现：1 failed/99 passed；实现动作独立的范围并集和显式未授权筛选拒绝。`.local/p1-scope-red.log`。
- 品牌修改接口未实现：1 failed；实现权限和对象 tenant 归属校验。`.local/p1-red-organization.log`。
- 品牌停用仍能看到门店：1 failed/27 passed；品牌和门店有效状态共同收敛范围后通过。`.local/p1-scope-next.log`。
- 对象归属检查未实现：3 failed，覆盖 dashboard/export/member；加入受限资源查找和 owner/scope 门槛后通过。`.local/p1-red-resources.log`。
- 多 audience 且缺少 azp 的 ID token 被接受：1 failed；补充 authorized party 要求后通过。`.local/p1-red-audience.log`。
- Keycloak introspection 拒绝 token audience：补充每个客户端的精确 access-token audience mapper，没有降低验签或 introspection。
- Keycloak 测试 OTP 编码不一致：依据实际凭据原始 UTF-8 编码修正验收生成器；错误 OTP 仍拒绝，正确 OTP 登录通过。
- 旧 Atlas 占用 18443：V3 改用 19443/19444，未修改旧容器。IP TLS 无 SNI：使用 Caddy 全局 default_sni 后握手通过。
- PyPI TLS EOF 和 Docker Hub 连接 EOF：保留证书检查，使用 HTTPS 镜像和重试。未通过放宽依赖版本解决。

最终数据库日志 `.local/p1-final-tests.log`，构建 `.local/p1-final-build.log`，启动 `.local/p1-final-up.log`。本地日志未入 Git。

## 数据库与安全边界

v3004 基于原 v3001→v3003 升级，增加 issuer/subject 唯一绑定并收紧身份表列权限，权限变更 trigger 更新 permission_version。仍是 31 张表、25 张 ENABLE/FORCE RLS。8 种运行身份非 owner、非 superuser、无 BYPASSRLS/建角色/建库权限。已有迁移不变；不支持自动 downgrade 删除安全状态。

覆盖缺上下文零行、跨租户读写/复合 FK、连接池提交与回滚清理、A/B/A 切换、动作范围隔离、伪造身份头、签名/issuer/audience/nonce/过期拒绝、Cookie/CSRF、登出/账号/成员/租户撤销、平台 Cookie 隔离与 MFA、最后 Owner、邀请重放及邀请人撤权后的拒绝。

本轮没有业务或授权结果缓存；请求每次重新鉴权，因此不存在可继续复用的旧业务缓存。未来引入缓存须使用 permission_version 与 scope。对象归属检查是授权能力，不代表看板查询或导出文件已经实现。排行榜、趋势、真实导出执行/下载仍属 P4/P5，不伪称已做端到端业务测试。

## 验证命令

```powershell
docker compose -f compose.test.yaml up --build --abort-on-container-exit --exit-code-from tests
.venv/Scripts/python.exe -m ruff check core apps scripts tests migrations
.venv/Scripts/python.exe tests/check_spec.py
.venv/Scripts/python.exe scripts/export-openapi.py
npm run contracts:types
npm run typecheck
npm run format:check
npx playwright install chromium
node scripts/smoke-p1.cjs
```

Windows 可为无界面验收设置 PLAYWRIGHT_EXECUTABLE_PATH 为本机 Edge 路径。测试上下文只对本地自签 HTTPS 允许证书例外；没有关闭 OIDC 后端 TLS 校验。

若 PyPI 直连中断，本轮实际构建使用 `docker compose build --build-arg PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple api web`；版本仍由 requirements.lock 固定。CI 默认仍使用 PyPI。

内部开通命令（先由 OIDC 登录建立受信任 user_id）：

```text
docker compose run --rm provision python scripts/provision.py tenant --user-id <UUID> --slug <slug> --name <name>
docker compose run --rm provision python scripts/provision.py platform-admin --user-id <UUID>
```

这些命令有审计，并使用专用 provisioner；普通商户 API 没有该凭据。平台管理员不自动获得商户数据权限。

## 未实施和下一阶段

没有 P2 源库连接器、P3 同步、P4 指标、P5 看板、P6 云发布。OIDC 生产替换配置列在 docs/16-P1-IDENTITY.md。下一轮只有用户授权进入 P2 后才实现受控只读连接器；本轮不提前开始。


## 修改文件清单与补充证据

- 身份/会话：core/authz/oidc.py、identity.py、core/config.py、core/http.py。
- 动作范围/管理/平台审计：core/authz/authorization.py、routes.py、platform.py。
- 迁移：migrations/versions/v3004_identity.py；原始三次迁移未改。
- UI/契约：apps/web/src/app/access/page.tsx、page.tsx、packages/contracts/*.openapi.json 与 *.ts。
- 部署：compose.yaml、compose.test.yaml、infra/python.Dockerfile、infra/caddy/Caddyfile、.env.example、requirements.lock、pyproject.toml。
- 初始化/验收：scripts/setup-keycloak.py、provision.py、provision-local.py、init-env.py、smoke-p1.cjs、check-session-isolation.py；GitHub Actions P0/P1 工作流。
- 测试：tests/test_oidc.py、test_p1_routes.py、integration/test_p1_security.py；保留 P0 RLS/池复用测试并更新当前 head/stage 断言。

邀请撤销先记录 1 failed，再实现撤销并通过完整回归，证据为 .local/p1-red-invitation-revoke.log。浏览器发现同页 fragment 导航不触发初始 effect，新增 hashchange 处理后真实邀请接受通过。

最终浏览器日志 .local/p1-browser-final.log；网络隔离日志 .local/p1-session-network.log。截图 .local/p1-owner.png、p1-viewer-mobile.png、p1-platform.png。网络测试直接探测 Redis IP，不只检查 DNS 或 Compose 文本；运行身份无法连接不属于自己的会话网段。

Session Redis 不持久化，重启会使登录失效，这是有意的安全行为。任务 broker 仍独立存在；缓存、导出、同步的实际业务验收留给后续阶段。平台界面没有源库配置按钮或隐藏 P2 实现。
