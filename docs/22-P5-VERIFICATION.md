# P5 看板与经营工作台验收记录

日期：2026-10-23  
范围：`codex/prompts/05-dashboards.md`，不进入 P6。

## 已交付

- 商户工作台提供租户、日期、品牌和门店筛选，以及经营总览、品牌/门店视图、我的看板、成员和同步状态入口。品牌与门店候选由当前成员授权 API 返回；筛选值与资源归属由服务端再次验证。
- 所有指标值通过 P4 版本化指标查询 API 获取。趋势、对比和排名分别请求后端，前端不另算经营指标；仅使用已批准的 `source.record_count` 与 `source.net_amount_sum` 合成模板，不声明真实业务口径。
- 页面提供加载、空数据、陈旧数据、禁止访问和错误状态；图表用 ECharts 呈现。
- 看板支持创建、编辑、发布、归档和收藏。导出任务由专用 worker 异步生成 CSV/XLSX，创建与下载时均重新校验成员、权限、看板、品牌/门店范围及任务归属。
- 平台控制台使用独立 MFA 身份，可读取源连接、映射和同步运行记录，并提交获准操作；商户端不会暴露这些管理接口。
- 新迁移 `v3013` 新增收藏关系表，并为其启用 FORCE RLS 和最小授权。导出 worker 仅获得完成任务所需的表权限。

## 自动化验证

测试使用仓库隔离 Compose 配置创建临时 PostgreSQL、Redis、PostgreSQL/MySQL 合成源；不连接生产数据库。

| 检查 | 结果 |
|---|---|
| PostgreSQL Alembic 迁移、普通 runtime 角色、RLS 与授权测试 | 全量回归通过；迁移到 `v3013`，使用隔离真实 PostgreSQL，不使用 SQLite 代替 |
| P5 dashboard / export / sync / RLS 覆盖 | 最终完整测试 `192 passed, 1 warning`；覆盖真实 PG HTTP、跨租户拒绝、scope、发布权限、PG/MySQL 源更新→Celery sync worker→看板指标 API 刷新、导出队列及下载复核 |
| 首轮测试异常 | 曾有一轮全量 `186 passed, 4 failed`，4 项为 P2 HTTP 会话 401；单独重跑 9 项通过、下一轮完整 190 项通过。清理仅临时测试 Compose 栈并补充 P5 同步刷新用例后，最终完整回归 192 项通过；该瞬时失败未复现 |
| 前端 TypeScript | `npm run typecheck` 通过 |
| 前端格式 | `npm run format:check` 通过 |
| Python 静态检查 | `ruff check core apps scripts tests migrations` 通过 |
| OpenAPI 与 TypeScript 客户端 | `scripts/export-openapi.py` 与 `npm run contracts:types` 通过 |
| Next.js 生产构建 | `BI_NEXT_DIST_DIR=.next-p5-build npm run build` 通过，成功生成 `/`、`/access`、`/platform` 页面 |
| Keycloak 登录浏览器验收 | SKIP：本次没有提供 `BI_P5_EMAIL` / `BI_P5_PASSWORD`，脚本不会从文件读取凭据 |
| 未登录浏览器冒烟 | 未通过当前运行服务：浏览器打开的是旧 P0 工程状态页面，找不到 P5 预期的企业登录标题。Compose 状态显示服务已运行约 6 小时，故不能把它作为本次 P5 构建验收 |

## 尚未完成与边界

- 未进行真实 Keycloak 商户登录、平台 MFA 浏览器登录或品牌/门店交互 E2E；需要可用的本地验收账号并将 Compose 服务更新到本次工作树构建后才能完成。
- 未接入真实经营数据库，未声称合成数据代表经营表现。
- 未执行生产域名、云主机、对象存储或发布验证；这些属于 P6。

## 启动与验收

使用已有本地开发环境：

```powershell
Copy-Item .env.example .env
docker compose up -d --build
```

商户入口：`https://localhost:19443/access`；平台 MFA 入口：`https://127.0.0.1:19444/access`。完成本地 OIDC 登录后，在商户工作台选择组织、品牌、门店和日期；只能看到当前身份被授权的筛选项。没有已发布指标时应显示空状态，不能出现模拟图表。平台端可查看映射及运行记录；创建导出后应等待任务完成，再验证下载权限。自签 TLS 仅供本机验收。

自动化测试：

```powershell
docker compose -f compose.test.yaml -f compose.sources-test.yaml run --build --rm tests
npm run typecheck
npm run format:check
```
