# P6 HTTP 监控增量（预生产）

API 与平台 API 使用独立的进程内 Prometheus registry。`GET /internal/metrics`
默认返回 404；由密钥注入器配置 `BI_TENANT_METRICS_TOKEN` /
`BI_PLATFORM_METRICS_TOKEN` 后，抓取端必须携带对应的 `Authorization: Bearer ...`。
不复用 OIDC client secret 或用户会话。令牌不得提交 Git。

抓取只能从受控 backend 网络直达 api:8000 / platform-api:8000；不发布这两个端口。
生产 Caddy 对两个入口的 `/internal/*` 均显式返回 404。
当前没有部署 Prometheus、Alertmanager，也没有声称告警已发送。

指标：
- `bi_http_requests_total{method,route,status}`：请求次数；未匹配路径聚合为 unmatched。
- `bi_http_duration_seconds{method,route}`：ASGI 调用完成或异常退出的时长直方图，
  包括流式响应及后台任务等待；不等于浏览器端延迟。响应已发送后发生异常仍保留实际响应状态。
- `bi_http_rejections_total{status}`：401/403 响应次数，包含 Origin 拒绝；不等于独立用户数。

不包含用户、租户、原始 URL、查询参数、异常内容；抓取自身不计入业务 HTTP 指标。
默认进程/Python GC collectors 未启用。计数在重启后归零，查询须使用 rate。
只支持当前每个容器单 Uvicorn 进程；扩容时按抓取 instance 聚合，不能直接使用多个
Uvicorn workers 共用一个抓取地址而假设计数完整。

后续监控端可使用以下查询（尚未接入告警渠道）：

```promql
histogram_quantile(0.95, sum by (job, le) (rate(bi_http_duration_seconds_bucket[5m])))
sum by (job) (rate(bi_http_requests_total{status=~"5.."}[5m]))
sum by (job) (rate(bi_http_rejections_total[5m]))
```

官方语义参考：[Prometheus Python histogram](https://prometheus.github.io/client_python/instrumenting/histogram/)。
此增量没有增加业务表或数据库迁移。同步延迟、队列、隔离区、PG 连接数、备份状态采集仍待实现，
缺失指标不填充虚假零值。生产资源与完整安全发布门禁仍未就绪。

## 复验命令

在仓库根目录运行（Docker Desktop Linux 引擎）：

```powershell
docker build -f infra/python.Dockerfile --target test -t bi-p6-audit-tests .
docker run --rm --network none bi-p6-audit-tests python -m pytest tests/test_p6_observability.py tests/test_http.py tests/test_p6_production_profile.py -q
$env:BI_TEST_IMAGE='bi-p6-audit-tests'
docker compose -p bi-p6-audit -f compose.test.yaml -f compose.sources-test.yaml run --rm tests
```

真实 Caddy 测试：`scripts/verify-p6-ingress.py --caddy-image <本地Caddy镜像ID> --python-image bi-p6-audit-tests`。
脚本自动清理本次创建的临时容器及网络；完整数据库测试项目应在验收结束后用同一 project 名
执行 `docker compose -p bi-p6-audit -f compose.test.yaml -f compose.sources-test.yaml down -v`。
该命令只适用于此临时测试项目，不能用于已有服务项目。

## 本轮文件范围

新增 `core/observability/metrics.py`、`tests/test_p6_observability.py` 与本文档；
修改 `core/config.py`、`core/http.py`、`pyproject.toml`、`requirements.lock`、
`infra/compose/compose.production.yaml`、`infra/compose/.env.example`、
`infra/caddy/Caddyfile.production`、`scripts/verify-p6-ingress.py`、`.github/workflows/p0.yml`。
不修改数据库 schema、业务指标口径或云端运行配置。

## 2026-10-23 实际验证结果

- 先失败：新增 HTTP 验收 1 passed / 3 failed（端点未实现，实际返回 404）。
- 实现后 Windows 与无网络 Docker 容器分别运行监控、HTTP、生产配置测试：各 16 passed。
- 完整隔离测试栈：Alembic head 与独立 runtime 登录创建成功；203 passed，耗时 146.60 秒。
  包含真实 PostgreSQL 17 RLS/越权、Redis、PG/MySQL 合成源及既有同步、指标、导出回归。
- 真实本地 Caddy：12 路由用例通过，其中两个入口 `/internal/metrics` 都返回 404。
- 全项目 Python Ruff：PASS；生产 Compose 与 CI YAML 解析：PASS。
- 测试存在 1 条 Starlette/httpx 弃用警告，未更换 HTTP 测试栈。
- SKIP：本轮浏览器 E2E、GitHub Actions 远端运行、云端部署、真实生产 OIDC、
  托管数据库 PITR、告警投递与生产负载测试。本轮未重复上一轮逻辑恢复演练。

API 监控属于 P6 部分交付，不能据此宣布完整 P6 或生产上线通过。

后续同步、队列及本地备份演练监控已增补，见 [P6 运维监控](25-P6-OPERATIONS-MONITORING.md)。
本文上面的测试数字为 HTTP 增量当轮记录，不应当作后续全量测试结果。
