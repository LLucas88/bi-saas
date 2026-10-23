# P6 同步、队列与备份监控（隔离验证）

本轮仅使用本地 Docker 测试 PostgreSQL 17、Redis、PG/MySQL 合成源。
没有执行云端命令、购买资源、更新已有服务或修改云端 Caddy。

## 采集与权限设计

`apps/operations-monitor/main.py` 是同一 Python 镜像内的专用内部采集进程，
不是业务微服务，不增加业务 API。`/internal/metrics` 默认关闭（404），配置独立
`METRICS_TOKEN` 后必须持有 Bearer 令牌；不使用商户 Cookie 或平台 OIDC secret。
生产 Compose 的 `monitoring` profile 默认不启动，不发布监控端口。

Alembic `v3014` 新增 `bi_monitor` / 可选 `bi_monitor_login`：

- NO SUPERUSER / BYPASSRLS / CREATEDB / CREATEROLE；不能拥有业务表。
- 只可枚举 tenant ID、读取运行状态/时间列，不可读事实、用户、源凭据、checkpoint JSON、隔离载荷。
- 每个租户只读事务执行 `set_config('app.tenant_id', ..., true)`，RLS 不作旁路。
- 未归属租户的 `bi_platform.unrouted_source_events` 只授予 status 列。
- 不把监控账号或令牌注入商户 API；采集结果仅输出全局汇总，不带租户、流水线、源表名标签。

迁移没有新增业务表、修改指标口径或改变同步逻辑。未配置 `BI_MONITOR_PASSWORD`
时初始化脚本不创建监控登录。应用健康检查期望的迁移版本升至 v3014，升级时先运行迁移。
迁移 forward-only；回退应用镜像不应自动删除监控角色、策略或历史数据。

## 指标语义

| 指标 | 真实来源与限制 |
|---|---|
| `bi_pipelines_monitored` | 所有租户 active/error 流水线数量；paused/disabled 不参与新鲜度告警 |
| `bi_pipeline_last_success_oldest_timestamp_seconds` / `bi_pipeline_last_success_age_max_seconds` | 已提交 checkpoint 中最老成功时间及其年龄；未成功的数量单列，不填 0 时间 |
| `bi_pipeline_success_unknown` / `bi_pipeline_watermark_unknown` | 缺少有效成功时间 / data_as_of 的流水线数 |
| `bi_pipeline_success_overdue` | 成功时间超过 max(两倍配置周期, 30 分钟) 的数量 |
| `bi_source_data_lag_max_seconds` | 当前时间减最老有效 data_as_of；表示已证实扫描覆盖水位的年龄，不代表源记录本身更新时间 |
| `bi_pipeline_invalid_timestamps` | 未来时间戳计为未知并额外计数，不能伪装成低延迟 |
| `bi_quarantine_open_rows` / `bi_unrouted_open_events` | 租户内/未分配租户的 open 隔离记录数；不输出内容 |
| `bi_sync_failed_runs` | 当前保留的 failed 运行数，Gauge；不是跨保留周期的单调累计 Counter |
| `bi_jobs_queued` / `bi_jobs_running` | PostgreSQL 的 sync / exports 状态记录数量 |
| `bi_jobs_oldest_wait_seconds` | 最老 queued 记录创建时间的年龄，包含重试等待；无 queued 记录时省略 |
| `bi_redis_queue_messages` | 对 sync/exports 的四个默认 Kombu 优先级列表执行 LLEN 后求和；包含重复/过期未消费消息，不含 unacked/in-flight，不能与 PG 任务数相加 |
| `bi_monitor_source_up{source}` | 此次 PG、Redis、备份状态采集是否成功；失败返回 0，并省略该源全部业务值，避免旧样本伪装为当前值 |
| `bi_monitor_collected_timestamp_seconds{source}` | 此次源采集成功的时间，用于识别采集陈旧 |

PG 每条语句 timeout 2 秒、连接 timeout 2 秒、循环预算 8 秒，目录最多 10000 租户，
单租户最多 10000 被监控流水线；超过限制整个 PG 采集标记失败，不发布部分计数。
每租户事务独立，跨租户汇总是顺序采样，不是全库同一时刻快照。
Redis 连接/读取 timeout 2 秒。Kombu 的队列前缀、priority_steps 若变更必须同步更新采集器和测试。

生产 Redis 监控凭据须为独立只读 ACL：允许 LLEN、连接握手所需 AUTH/SELECT/CLIENT SETINFO，
key pattern 限定 sync、exports 及其 `\x06\x16` 优先级后缀；不授予 GET/LRANGE/写命令/会话 key。
抓取在受控 backend 网络内部进行；跨主机抓取需另行配置 TLS 与网络 ACL。

## 备份证据

`scripts/verify-p6-backup.py` 仅允许 `bi_v3_test`，运行真实 pg_dump，恢复到唯一的
`bi_p6_restore_<随机ID>`，比较所有表内容哈希、行数、RLS、策略、权限，再使用普通
API 登录验证 5 张表的无上下文及逐租户隔离。成功后删除本次恢复库。
权限比较同时包含表级和列级授权；真实撤销恢复库列权限的反例必须导致 verify 阶段失败。
备份管理员凭据只在该受控测试命令中使用，采集容器只有状态目录只读挂载。
临时 dump 在演练后清理；本脚本不是生产备份保留、自动调度或 PITR 实现。

状态文件通过同目录临时文件、fsync、原子替换发布；互斥 lock 拒绝并发执行。
若进程被终止，保留 running 状态和 lock，人工检查后才能解除，不能直接视为成功。
失败状态记录固定阶段（dump/restore/verify/cleanup），不写原始错误、DSN 或密码；
重试失败保留上次成功时间。

- `bi_backup_drill_status{state=running|failed|verified}`：本次状态。
- `bi_backup_drill_attempt_timestamp_seconds` / `attempt_age_seconds`：最近尝试及年龄。
- `bi_backup_drill_last_verified_timestamp_seconds` / `verification_age_seconds`：已实际验证成功的历史时间；从未成功则不输出。
- 文件缺失、损坏、超限或时间无效 → backup source_up=0，不输出虚假“备份正常”。

名称中的 drill 是强制语义：测试库演练通过不代表生产备份就绪，也不代表跨集群角色恢复或托管 PITR 通过。

## 告警与启动

`infra/monitoring/operations.rules.yaml` 覆盖采集失败/缺失、同步断档/未知水位、延迟、
队列等待、隔离记录、备份失败/陈旧/执行卡住。阈值为初始运维值：延迟 1 小时、
队列等待 30 分钟、验证过期 24 小时；须按实际合同调整，不能作为生产 SLA。
`prometheus.operations.yaml` 使用独立 credentials_file 抓取内部地址，未配置通知渠道。
规则验证按 [Prometheus 官方测试格式](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)。

隔离回归（仓库根目录 PowerShell）：

```powershell
docker compose -p bi-p6-monitor -f compose.test.yaml build tests
$env:BI_TEST_IMAGE='bi-p6-monitor-tests'
docker compose -p bi-p6-monitor -f compose.test.yaml -f compose.sources-test.yaml run --rm tests
```

单独运行备份演练（先完成上面的迁移和合成数据测试）：

```powershell
New-Item -ItemType Directory -Force .local/p6-monitor-evidence
docker compose -p bi-p6-monitor -f compose.test.yaml -f compose.sources-test.yaml run --rm --no-deps -v D:/BI开发/.local/p6-monitor-evidence:/evidence tests python scripts/verify-p6-backup.py --state-path /evidence/backup.json
```

该命令只挂载忽略目录，不允许把数据库 dump/凭据提交 Git。
生产 profile 准备好独立凭据和已有证据目录后才可启动：
`docker compose -f infra/compose/compose.production.yaml --profile monitoring up -d operations-monitor`。
本轮没有在云上执行此命令。liveness 仅证明进程存活，依赖健康看 source_up 和规则。

完成备份证据写入后，可启动临时 Prometheus 做端到端抓取验证：

```powershell
.venv\Scripts\python.exe scripts/verify-p6-monitor-live.py --python-image bi-p6-monitor-tests --evidence-dir D:/BI开发/.local/p6-monitor-evidence
```

该脚本仅连接 `bi-p6-monitor_default` 测试网络，使用合成测试凭据；临时容器不发布端口，
退出自动清理。它使用已下载的固定测试 Prometheus 镜像，首次运行需拉取
`prom/prometheus@sha256:29c1e0b48ad816750245dea3d65ac3ce57dda30547e67b1e9a5176e2953cc4dc`。
此版本仅用于测试工具，不构成生产监控产品选型或版本验收。

测试资源清理命令（只针对本轮临时项目）：
`docker compose -p bi-p6-monitor -f compose.test.yaml -f compose.sources-test.yaml down -v`。
不要把该命令套用到已有应用或云端项目。

## 文件范围与剩余门槛

新增：`core/observability/{operations,backup,restore}.py`、`apps/operations-monitor/main.py`、
`migrations/versions/v3014_monitor_role.py`、`scripts/verify-p6-backup.py`、
`tests/integration/test_p6_{operations,backup}.py`、`infra/monitoring/*`、`tests/monitoring/*`。
修改：迁移初始化、健康版本检查、Compose/env 模板、Python 测试镜像、旧恢复脚本入口、
现有迁移版本断言、运行角色安全测试及 CI。

剩余 P6 门槛：生产托管依赖、正式 OIDC/TLS/网络 ACL、对象存储、容量压测、
托管备份/PITR、告警接收渠道和远端 CI/CD 尚未验收；本轮不宣称完整 P6 上线。

## 2026-10-23 实际测试记录

1. 首轮监控角色/HTTP/Redis/缺失状态：5 failed（角色/实现不存在）；备份测试：2 failed。
2. PG/MySQL 同步与备份初版：9 passed；新增未归属隔离区反例：1 failed，随后补实现。
3. 从空 PG17 测试库执行 Alembic v3014，含监控普通登录与全部 RLS 回归：214 passed。
4. 增加真实恢复库列授权损坏反例：1 failed，发现旧恢复校验漏掉 column_privileges；
   补齐列授权比对后，备份/监控专项 11 passed。
5. 最终工作区源码以 core/tests 只读挂载到隔离镜像重跑完整测试：**215 passed，161.27 秒**。
   全程真实 PG17、Redis、PG/MySQL 合成源，无 SQLite 替代，无 Mock 数据接入。
6. 独立实际 pg_dump/pg_restore 校验通过：34 张表、168 个合成租户，比较行哈希、RLS、
   策略、表/列授权；普通 API 登录验证 5 张表的逐租户与无上下文隔离。
   证据保存在 Git 忽略目录 `.local/p6-monitor-evidence/backup.json`。
7. 实际临时 Prometheus 抓取独立 exporter：PG/Redis/backup source_up 全为 1，
   verified 状态为 1；无令牌返回 401；临时采集器和 Prometheus 容器自动清理。
8. Promtool：先失败 9 条预期告警，补实现后 6 组场景、13 条告警断言通过；
   规则语法校验通过（10 条规则）。未向外发送任何通知。
9. 全项目 Python Ruff 通过；本地 HTTP 监控/生产配置 11 passed；Compose/CI/抓取 YAML 解析通过。
10. 最终 runtime 镜像 `bi-p6-monitor-runtime:latest` 本地构建成功，未推送/部署；
    `bi-p6-monitor` 临时容器、网络、测试卷均已清理，容器名过滤复核为空。

测试有 1 条既有 Starlette/httpx 弃用警告。SKIP：浏览器 E2E、云端部署/网络验收、
远端 GitHub Actions 执行、生产负载与托管 PITR、真实通知投递。
备份演练不含跨集群角色/密钥重建；验证期间测试源库应静止，源库并发修改会安全地导致哈希不一致失败。
