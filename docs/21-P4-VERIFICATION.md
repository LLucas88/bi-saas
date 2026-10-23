# P4 指标语义层验收记录（2026-10-22）

范围仅含固定指标版本、服务端受控查询和数据库不可变性；没有进入 P5 看板，也没有使用生产经营数据。

## P4 验收结果

| 检查 | 结果 |
|---|---|
| 真实 PostgreSQL 17 上 v3012 Alembic 迁移 | PASS；迁移 head=`v3012`，权限收窄、已发布版本保护触发器安装 |
| P4 HTTP/真实 PostgreSQL 集成测试（最终含独立基准 SQL 对账） | PASS：7 passed，1 条 Starlette/httpx 弃用 warning |
| 固定模板、版本发布/新草稿、current version | PASS |
| 已发布定义 runtime 直接改写 | PASS；API DB 登录受列权限拒绝，已发布状态回退由触发器拒绝 |
| 订单明细与门店日汇总事实粒度 | PASS；分别路由至 `fact_orders`、`fact_store_day` |
| 同租户重叠 pipeline 来源排除 | PASS；指标限定到版本绑定数据集的 pipeline |
| 币种、日期、过滤器、SQL/字段注入和行数上限 | PASS；金额要求币种分组或单币种筛选，范围最多 93 天，行数最多 1000 |
| A/B 租户、无查询权限及跨品牌过滤 | PASS；分别验证 HTTP 拒绝 |
| 无数据响应 | PASS；返回 `data_status=no_data` 与空 rows，不伪装为零 |
| OpenAPI 导出及 TypeScript 类型生成 | PASS |
| Web TypeScript 检查 | PASS：`npm run typecheck` |
| Ruff | PASS：`ruff check core apps scripts tests migrations` |
| 完整 P0–P4 PostgreSQL/MySQL/Redis 回归 | PASS：183 passed，0 failed，1 warning，129.58s |

## 实际查询语义

首版只实现 `source.record_count`（源事实行数，不等于有效订单数）和 `source.net_amount_sum`（源 `net_amount` 合计，不推导退款、净销售额或 AOV）。每个版本引用一个同租户数据集；SQL 同时限制 `tenant_id`、`data_source_id` 与该数据集的 pipeline ID，并限定用户获权 store 集合。真实 PostgreSQL 反例将同门店同日期第二 pipeline 的 100.00 金额注入，修复后查询仅返回绑定数据集的 17.34；最终 HTTP 金额还与直接从事实表按相同租户/来源/pipeline/store/日期计算的独立 SQL 基准一致。时间为 UTC 业务日期 `[from,to)`，上限 93 天。金额按 `currency` 分组或过滤到单一币种，不做换算。响应附版本、来源数据集、数据时间、同步 freshness、数据是否为空和 UTC 标记。

## 本阶段边界

目前不含缓存、AOV、有效订单口径、退款、趋势比较、排名、图表 UI、看板、导出、生产源库验收或云端部署。样例数据为合成测试 fixture；生产指标仍需业务字段与口径确认。P5 不在本阶段实现。
