# P3 自动同步验收记录（2026-10-22）

## 范围

使用独立 PostgreSQL 17、MySQL 8.4、BI PostgreSQL 17 与 Redis 测试容器及合成数据。实现范围止于平台配置的同步流水线、调度、源端快照/增量读取、BI 事实表发布、检查点、隔离与同步状态。未接生产源库或真实经营数据；未实现 P4 指标服务、P5 看板和 P6 云发布。

用户确认的合成合同：订单明细和门店日汇总分别保存；金额、退款和状态仅映射源字段，不推导业务口径；业务日期取源字段，时间戳按 UTC 解释；源主键及组织/门店身份不可变；同主键同更新时间不同内容时隔离失败；默认每 15 分钟调度、重叠读取 5 分钟。源必须提供显式软删除字段，或等待对账推断硬删除。

软删除在 BI 中保留事实并设置 `is_deleted`，不物理删除。每日对账扫描最近 7 天，差异只在此范围逻辑删除；每周完整一致扫描后才允许全流水线差异删除。源断连、映射/字段异常或不完整扫描会失败且不推进检查点，不推断删除。对账成功写入、删除标记、检查点和 run 成功状态在一个 BI PostgreSQL 事务提交。

## 运行结构与边界

- PostgreSQL 是任务真相源；调度器按租户 RLS 上下文领取到期流水线并创建唯一 `sync_runs`。Redis/Celery 只投递可信 `run_id`，投递失败时数据库中的 queued run 可重新投递。
- Worker 从仅含 `run_id -> tenant_id` 的受控 dispatch 索引定位租户，再以 `bi_sync_worker_login` 读取 RLS 保护的任务、连接路由和配置。队列消息不携带可信 tenant；Worker 重新验证连接、数据集、流水线状态及路由。
- 每次源读取使用 PG Repeatable Read 或 MySQL 一致性快照、UTC 时间设置和稳定 `(updated_at, primary_key)` 排序，逐页临时暂存。源事务断开后整次读取重启；只有完整扫描成功后才会在目标数据库发布。
- Worker 发布前对配置变化加共享 advisory fence 并重读配置，使用租约 token 防止过期 Worker 提交。事实幂等写入、软删除、checkpoint、data watermark 与 run 状态一起提交。
- 时间戳游标无法发现硬删除或未推进更新时间的源端修改；每日和每周对账可发现扫描范围内的硬删除。已经超过每周完整核对范围且未更新游标的旧修改仍无法由增量扫描保证捕获。
- 临时 staging 使用 Worker 私有文件；单次 run 限制 100,000 行。超限失败并可重跑，不代表适合生产大表或高并发负载。

## 失败测试后修复

完整回归第一次运行时 174 项通过。复核删除语义后新增一项跨 PG/MySQL 参数化测试：在扫描窗口中硬删除一条源记录，同时保留一条窗口外旧记录。两种引擎均先失败，因为每日对账尚未标记窗口内的缺失事实。实现随后只对最近 7 天内的目标事实应用差异删除，再次执行时两项参数化测试通过；窗口外事实保持未删除。这是本轮实际记录到的红→绿修复。

## 实际验证

完整验证命令（Compose 的 PostgreSQL、MySQL、Redis 测试服务使用临时数据，不连接 V3 运行卷或 legacy 容器）：

```powershell
docker compose -f compose.test.yaml -f compose.sources-test.yaml run --build --rm tests
.venv/Scripts/ruff.exe check core apps migrations tests
```

结果：真实 BI PostgreSQL **17.11** 执行 Alembic 迁移，迁移头为 **v3010**；查询确认 25 张表启用 FORCE RLS。静态仓库检查通过；`pytest` **176 passed, 1 warning, 108.04s**；`ruff` 全部通过；`npm run typecheck` 通过。唯一 pytest warning 是 Starlette `TestClient` 对 `httpx` 的弃用提示。

测试覆盖真实 PG/MySQL 源读取与 TLS、初次回填、同一 run 重投/新 run 重放、同秒排序跨页、源更新时间倒退、同版本冲突、软删除、每日窗口硬删除、每周完整硬删除、独立门店日粒度、未知映射全事务回滚与修复重跑、源端断连和退避、Redis 不可达时 queued run 持久化、真实 Celery Worker 重复消息、多 run 并发、Worker 在 checkpoint 事务前后被真实 kill 及提交后 kill、平台运行接口与租户状态接口权限。

源码与状态 HTTP 边界已在测试中验证；未运行部署 Compose 的 P3 整体重建，也未做网页浏览器验收或生产/公网验收。P3 同步以 API 配置和独立测试容器验收，前端尚无同步流水线管理界面。

## 本地启动与验收

```powershell
.venv/Scripts/python.exe scripts/init-env.py
docker compose build --build-arg PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple api platform-api scheduler sync-worker
docker compose up -d --wait --wait-timeout 180
```

在平台 MFA API 中登记并审批真实源连接、建立已验证数据集和不变的组织/门店映射后，平台管理员/数据集成者通过 `POST /api/platform/v1/pipelines` 创建流水线，`POST /api/platform/v1/pipelines/{pipeline_id}/runs` 触发回填；商户授权用户通过 `GET /api/v1/tenants/{tenant_id}/sync-status` 查看状态和 freshness。当前部署的源登记簿默认无真实连接，合成测试数据只存在于临时测试容器；这些命令不创建经营数据或自动配置生产源。

## 未完成

- 无生产源配置、秘密管理器接入、云网络白名单和生产容量/限流验收。
- 无生产源端字段审核、指标定义或业务基准 SQL；综合金额仍不代表获批经营口径。
- 未验证多 scheduler、多主机、长时间任务续租及超过单次 100,000 行任务；长任务租约续期与扫描实现需要基于目标数据规模做容量验收。
- 失败状态/退避信息在 API 暴露为有限错误码；没有运维告警渠道或租户看板。
- 没有进入 P4 指标口径实现。
