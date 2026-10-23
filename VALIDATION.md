# V3 P0 实际验证记录

> 本文件保留 P0 历史证据。当前结果见 [P5 验证记录](docs/22-P5-VERIFICATION.md) 和 [P4 验证记录](docs/21-P4-VERIFICATION.md)，P3/P2/P1 历史结果见 [P3](docs/20-P3-VERIFICATION.md)、[P2](docs/19-P2-VERIFICATION.md) 与 [P1](docs/17-P1-VERIFICATION.md)。不得把下面历史的“尚未实现 OIDC”当作当前状态。

执行日期：2026-10-22。范围：00-bootstrap，仅本机 P0，不代表云发布或完整安全验收。

| 检查 | 实际结果 |
|---|---|
| 真实 PostgreSQL 17.11 + Alembic 3 次迁移 | PASS，head=v3003，31 张表 |
| pytest 完整 P0 测试 | **75 passed，0 failed，0 skipped，1 warning，1.76s** |
| 25 张保护表无上下文与 A→B→A 隔离 | PASS，普通运行 LOGIN 执行，不用 owner 验证替代 |
| 跨租户写入、UPDATE/DELETE、重绑 tenant、复合 FK | PASS，越权拒绝 |
| 8 种运行角色提权/所有权检查，平台表访问限制 | PASS |
| SQLAlchemy 单连接池提交/回滚后上下文清除 | PASS，同一 pg_backend_pid 复用 |
| 伪造 HTTP 身份、测试 Identity/MFA 边界 | PASS，生产身份默认拒绝 |
| python tests/check_spec.py | PASS，31 张表声明、23 张列表 + 独立策略、28 个引用、8 份阶段指令；仅静态检查 |
| python -m ruff check core apps scripts tests migrations | PASS |
| npm run typecheck / npm run format:check | PASS |
| OpenAPI 导出及 TypeScript 类型生成 | PASS |
| Linux Docker 中 npm ci / Next.js 生产构建 | PASS |
| docker compose config --quiet | PASS |
| docker compose up --build -d --wait --wait-timeout 240 | PASS，常驻服务启动；migrate 正常退出 |
| docker compose run --rm migrate 再运行 | PASS，已迁移数据库可重复启动 |
| npm run test:e2e，无界面 Edge，真实 HTTP | PASS，5 项探针、刷新、移动宽度无横向溢出、无页面异常、身份 503、平台路径 404 |
| node scripts/smoke-outage.cjs | PASS，真实停止 V3 Redis 后 HTTP 503/降级 UI，finally 恢复服务 |
| 故障恢复后 HTTP 查询 | PASS，5 项 ready，authentication=not_configured，business_data=not_connected |
| GitHub Actions 远端执行 | **未执行**：工作流已写入，无推送/远端运行授权和记录 |
| PostgreSQL 18、云服务器、TLS/OIDC/生产恢复与性能 | **未执行** |

pytest 唯一 warning 来自 Starlette TestClient/httpx 弃用提示，不是测试跳过。日志中的 RLS/权限/FK ERROR 来自预期负向断言，不是测试失败。

## 修复过的真实失败

1. 初始迁移因 psycopg 将静态 SQL 中 format('%I') 当作客户端占位符失败。改用同一 Alembic 事务中的无参数原生 cursor 后迁移通过。
2. 测试 fixture 参数 name 与表字段 name 冲突。改为 table_name 后全量测试可执行。
3. Linux Web 构建缺少 lightningcss musl 二进制。隔离目录重建跨平台 package-lock，Docker npm ci 和生产构建通过。

原始失败日志保留，最终通过日志为 `.local/v3-p0-database-final.log`、`.local/v3-p0-compose-final.log`。浏览器截图为 `.local/v3-p0-desktop.png`、`v3-p0-mobile.png`、`v3-p0-outage.png`。未把历史失败写为最终 PASS。

## 阶段交付与限制

启动命令、角色边界、P1 待写失败测试详见 [P0 交付说明](docs/15-P0-HANDOFF.md)。P0 的本地工程和数据库门禁已通过；远端 CI 尚待实际触发。未实现 OIDC 登录、完整品牌门店授权、源库连接、业务同步、指标和看板。未进行 PostgreSQL 降级或生产恢复演练，迁移主动禁止 downgrade。

原代码在 legacy/p1，原数据卷/容器保留。V3 使用独立 bi-saas-v3 项目和 localhost:18080。专用临时测试容器已清理，新旧本地应用保留运行。没有使用 SQLite 代替 PostgreSQL，没有用 Mock API 声称业务接入完成。

