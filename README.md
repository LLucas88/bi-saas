# 企业级多租户 BI SaaS｜Codex 最终交接包 V3.0

> V3 蓝图于 2026-10-22 定稿，当前实现 P0/P1、P2 受控源连接、P3 合成源同步、P4 固定模板指标 API 和 P5 多租户经营工作台。**没有接入生产经营数据；P6 云发布尚未实施。**

## 当前 P5 工程

P5 看板、导出与阶段验收结果见 `docs/22-P5-VERIFICATION.md`。P4 指标 API 与实测结果见 `docs/21-P4-VERIFICATION.md`。P2 连接器/API/配置边界见 `docs/18-P2-SOURCE-CONNECTORS.md`，P3 同步实现与测试结果见 `docs/20-P3-VERIFICATION.md`。P1/P2 历史验收保留在 `docs/16-P1-IDENTITY.md` 至 `docs/19-P2-VERIFICATION.md`。商户登录 https://localhost:19443/access ，平台 MFA 登录 https://127.0.0.1:19444/access ，工程状态 http://localhost:18080 。本地自签证书只用于验收，不代表生产 HTTPS。旧代码、账号与数据保留。

## 原始交接包使用说明

1. 解压此包到目标 Git 仓库根目录。如已有项目，先备份并检查同名文件，不要覆盖有效代码。
2. 让 Codex **先通读 `AGENTS.md`、`docs/00-FINAL-ARCHITECTURE.md`**；然后读取 `codex/prompts/00-bootstrap.md` 执行 P0。
3. 执行 `python tests/check_spec.py` 只检查规格静态一致性。**这不代表 SQL、RLS、应用或 Docker 已在生产通过。**
4. 按 `codex/prompts/01-tenant-security.md` → `02-source-connectors.md` → `03-reliable-sync.md` → `04-metrics.md` → `05-dashboards.md` → `06-cloud-release.md` 顺序，阶段通过后再继续。
5. 在没有真实源库模式和只读账户前，仅对受控的 PG/MySQL 测试数据库做可执行开发，不声称真实业务数据已经接入。

## 最终结论（已冻结）

- **产品**：多商户多品牌 SaaS；平台独立维护源库连接，商户只访问获权 BI 看板。
- **应用**：Next.js + FastAPI；模块化单体 + Celery Worker，云端 Docker Compose + Caddy。
- **数据库**：初期 PostgreSQL 17/18，普通商户共享表加 `tenant_id`/RLS，品牌门店业务授权由 API 层执行。
- **接入**：支持多商户共用一个 MySQL/PG 源库，以及商户各自独立源库；可靠路由后自动全量回填和增量同步。
- **指标**：统一口径/版本，先从可以验证的数据字段建设交易/门店指标，不伪造会员字段。
- **扩展**：达到规模后添加 ClickHouse、CDC；大客户独立数据库方案先留配置接口，不声称 MVP 已支持在线切库。

## 本包内容

| 文件 | 用途 |
|---|---|
| `docs/00-FINAL-ARCHITECTURE.md` | **首选阅读**：最终决策、数据流、MVP、上线与架构演进 |
| `docs/01-PRD.md` | 详细 PRD、角色流程、产品功能 |
| `docs/02-PERMISSIONS.md` | 租户、品牌/门店、功能授权和 RLS |
| `docs/03-DATA-MODEL.md` | 28 张业务/同步参考表与字段关系 |
| `docs/04-API-CONTRACT.md` | REST 请求/响应、权限、同步状态 |
| `docs/05-CODEX-ROADMAP.md` | P0–P7 研发路线 |
| `docs/06-SYNC-ARCHITECTURE.md` | 首次快照/增量/水位点/质量隔离 |
| `docs/07-DEPLOYMENT.md` | 云端初版部署、网络和运维 |
| `docs/08-ADR.md` | 架构决策与实际源库未决信息 |
| `docs/09-ENGINEERING-CONTRACTS.md` | 仓库结构、模块接口、安全会话与调度约束 |
| `docs/10-METRIC-SEMANTICS.md` | 准确的指标粒度与口径、指标版本和源优先级 |
| `docs/11-SECURITY-RELEASE-GATES.md` | 威胁模型与阻断上线的安全门槛 |
| `docs/12-DEPLOYMENT-OPS.md` | 运行资源、生产网络、监控、备份/RPO |
| `docs/13-EXTENSION-DECISIONS.md` | ClickHouse、CDC、大客户独立存储的进入标准 |
| `docs/14-PRODUCT-SCREENS.md` | 商户/平台页面树和端到端验收剧本 |
| `schema/001_core.sql` | 28 张原始核心表参考 DDL |
| `schema/002_rls_grants.sql` | RLS/GRANT 参考策略 |
| `schema/003_rls_audit.sql` | 数据库 RLS 审计辅助 SQL |
| `schema/004_platform_control.sql` | 3 张平台控制面补充表及内部分权角色 |
| `schema/005_rls_test_queries.sql` | RLS 手工测试指导 |
| `infra/compose/compose.template.yaml` | **仅模板**，待 Codex 建成镜像后才能部署 |
| `infra/caddy/Caddyfile.template` | HTTPS 反向代理模板 |
| `infra/compose/.env.example` | 环境变量名示例，真实密钥不入 Git |
| `tests/SECURITY-ACCEPTANCE.md` | 多租户和同步负向测试规格 |
| `tests/check_spec.py` | 包文件、建表和文档路径静态检查 |
| `AGENTS.md` | Codex 工程规则 |
| `codex/prompts/` | 可复制到 Codex 的逐阶段任务 |
| `VALIDATION.md` | 哪些已实际验证、哪些尚未验证 |

## 真实业务接入时必须补齐的事实

- 真实数据库引擎与版本、网络可访问性及只读账号；
- 是多个商户共用一套源库，还是每个商户独立源库；
- 实际字段清单、唯一订单键、稳定组织/门店键、`updated_at` 的可靠性；
- 订单删除与迟到退款的规则；
- 业务指标公式、时区、币种、数据量级和同步 SLA；
- 云服务商、域名、OIDC 身份服务和对象存储。

这些信息不影响开始工程 P0/P1，但会影响 P2/P3 的真实数据库实现与验收。没有真实信息时 Codex 必须显式记录待补充项。

