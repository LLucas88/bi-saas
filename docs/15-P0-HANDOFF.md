# V3 P0 交付说明

本轮只执行 00-bootstrap。六个应用入口、共享 UI/OpenAPI 类型、FastAPI 健康检查、结构化日志、PostgreSQL 17/Alembic、Redis/Celery 和 Caddy 已实现。Web 只展示真实连接状态。Scheduler 仅调度健康探针，不是 P3 业务调度器。SourceReader/OIDC 只有接口抽象；无真实业务连接、登录或图表。

## 启动和验收

在 D:\BI开发 执行：

```powershell
python scripts/init-env.py
docker compose up --build -d --wait --wait-timeout 240
docker compose ps
Invoke-RestMethod http://localhost:18080/health
Invoke-RestMethod http://localhost:18080/api/v1/system/status
```

访问 http://localhost:18080 。P0 不提供管理员密码登录，P1 才接入 OIDC。旧 Atlas 服务仍使用 8080，与 V3 分离。

.env.example 只列占位值；不要复制占位密码，运行初始化脚本生成随机配置。脚本只补充缺失项，不显示凭据。停止 V3 使用 docker compose down，不加删除卷参数。

## 验证命令

```powershell
python -m pip install -c requirements.lock '.[test]'
npm ci
python -m ruff check core apps scripts tests migrations
python -m pytest tests/test_http.py -q
python tests/check_spec.py
python scripts/export-openapi.py
npm run contracts:types
npm run typecheck
npm run format:check
npm run build
docker compose -f compose.test.yaml up --build --abort-on-container-exit --exit-code-from tests
npx playwright install chromium
npm run test:e2e
```

测试库 bi_v3_test 为独立 tmpfs 容器，无主机端口，使用合成 A/B 数据。绝不能替换成真实业务 DSN。结束后 docker compose -f compose.test.yaml down。

## 数据库边界

3 次固定迁移，head=v3003；31 张表，25 张 ENABLE/FORCE RLS。其他表为全局身份/平台表，由专用角色授权。API、platform_admin、sync_worker、export_worker、connector_admin、identity、provisioner、scheduler 使用各自 LOGIN，无 superuser/BYPASSRLS/建库/建角色/复制权限，不拥有数据表。迁移管理员凭据只注入 migrate 容器。

identity 读取全局成员关系、平台连接管理的全局权限是专用服务边界，不可暴露给商户。TenantContext 是内部值，事务使用 SET LOCAL；类型不能代替 P1 成员校验。没有 HTTP 请求头到可信上下文的转换路径。测试身份只通过测试进程依赖覆盖注入，无运行环境后门。

迁移不导入 ORM 或使用 create_all。迁移仅向前升级；downgrade 主动拒绝，未宣称回滚演练完成。

## P1 待写的失败测试清单（尚未执行）

- OIDC issuer/audience/签名/过期、nonce/state/PKCE、回调重放拒绝。
- HttpOnly/Secure/SameSite 会话、CSRF、登出撤销、会话固定与权限版本失效。
- 成员校验后选择租户；伪造租户头、禁用成员、邀请重复消费拒绝。
- 同租户低权限、品牌/门店/action 作用域、跨租户 CRUD；RLS 不等于品牌门店授权。
- 平台真实 MFA、平台成员关系、商户与平台路由/凭据隔离。
- 可信 issuer/subject 绑定迁移，禁止使用旧 password_hash 自制登录。

按 P1→P2 连接器→P3 同步→P4 指标→P5 看板→P6 发布推进。真实源字段、指标口径、OIDC 供应商、域名、云资源仍待确认。

## 限制与保留

本地 Redis 是容器网络内 P0 broker，未做生产 ACL/TLS。生产秘密轮换、OIDC、备份/PITR、性能与云发布未验证。RLS 假设服务端可信，禁止商户自由 SQL。共享 UI 只有 Button/Card，完整表格图表留待 P5。

旧源码保留于 legacy/p1；源文件 ZIP 为 .local/pre-v3-20261022-143842.zip。原容器/数据卷保持独立。GitHub Actions 已编写，未推送触发远端 CI；本地验证不能称为远端 CI 成功。

