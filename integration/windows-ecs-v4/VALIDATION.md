# 阶段验证记录（2026-10-22）

> P5最新：本机/云端各11项运维单元通过、云端P3/P4回归50通过；真实停止恢复Worker/DB/指标服务告警闭环通过；11表+Raw隔离恢复与RLS通过；用户批准的离机加密副本验证通过。发布门禁退出2继续拒绝生产。详见 [P5实际报告](../../docs/P5-OPS-ACCEPTANCE-20261023.md)，下文旧状态仅作历史记录。

> P4最新：P3/P4专用PG套件本机与ECS各50通过（P4新增27项）；公网API真实90行/1,980值一致，权限矩阵、查询服务重启、临时会话撤销均通过。详见 [P4实际验收](../../docs/P4-METRICS-ACCEPTANCE-20261023.md)。下文旧阶段状态为历史记录。P4本轮隔离API完成，正式身份与生产发布仍未验收。

> 2026-10-23最新：P3已完成隔离云端验收，90条当前及90条历史日汇总，1,980个源数值全部一致。本地/云端P3套件各23通过。见 [P3实际验收报告](../../docs/P3-WORKER-ACCEPTANCE-20261023.md)。下文P1/P2状态表为历史记录；正式发布门禁仍保留，P4/P5尚未验收。

## 当前阶段

| 阶段 | 实际状态 | 仍需完成 |
|---|---|---|
| P0 | 调查及用户规则确认，允许本地开发 | 新的正式样本发布验收仍保留 |
| P1 | 发送器与完成交接模块，本地验收通过 | Windows 实际安装/计划任务、交互采集无人值守验证未执行 |
| P2 | PG17 + 本地 HTTPS 隔离验收通过 | ECS 实机部署、域名证书、安全组、正式凭据与租户登记尚未执行 |
| P3 | 未开始 | 真实 sheet 映射、Worker 租约/事务、修订覆盖与对账 |
| P4 | 未开始 | 新 feed 接入既有 OIDC/RBAC/RLS/指标与看板 |
| P5 | 未开始 | 云端备份恢复、监控、上线验收 |

用户表示已有 ECS，将补充非敏感环境信息；当前尚无域名、SSH 连接名及目标部署目录。严格按阶段，P2 云端门禁未通过前不宣称 P3–P5 完成。尚未执行任何真实采集或云上传。

## 修改文件

- docs/SOURCE-AUDIT.md、docs/DECISIONS.md：记录后续用户确认与阶段状态。
- integration/windows-ecs-v4/agent.py：独立队列、hash、固定采集时间、HTTPS、退避、状态轮询、DPAPI、OS 锁。
- handoff.py：原程序成功完成后生成 receipt、不可变 spool；原采集源码未改变。
- receiver.py：授权优先、体积/并发/频率限制、文件持久化、受限角色检查、批次登记和查询。
- migrations/env.py、migrations/versions/v4001_ingest.py、migrate.py：独立 Alembic 迁移、RLS/FORCE、认证函数和最小列级授权。
- reconcile.py：专用只读角色的 Raw 文件对账。
- tests/test_agent.py、tests/test_receiver.py、pytest.ini：故障、安全、真实 HTTPS/PG 测试。
- requirements.txt、Dockerfile.test、compose.test.yaml、Caddyfile.test、test_bootstrap.py、.dockerignore、README.md：依赖、隔离验证和运行交接。

## 测试先行与实际结果

1. P1 先写测试，运行因 agent.py 不存在失败；实现后 Windows 本地最终 **25 PASS**。
2. P2 先写测试，运行因 receiver.py 不存在失败；实现后真实 PostgreSQL 17.11 容器完成迁移，并重复 upgrade head 验证可重跑。
3. 最终 Docker 测试 **35 PASS / 1 SKIP**。其中 Linux 跳过 DPAPI，Windows 对应测试已通过；这两组测试有重叠，不应相加作为独立用例数。
4. Ruff 对本模块及 P0 审计脚本 **PASS**。
5. 真实 Excel 本地隔离入队两次，SQLite 仅一个批次，重开后仍存在，test_only=true，源 SHA256 未变，未发网络请求：**PASS**。
6. 真实 Excel 经本地 Caddy HTTPS（校验证书及主机名）→ API → Raw 文件 → PostgreSQL 批次：**PASS**。重复提交同 batch_id，跨 collector GET 为 404，状态仍 received。没有任何经营事实表发布。

数据库实测：所有 ingest tenant-owned 表 RLS+FORCE；runtime 无 superuser/BYPASSRLS 且非 owner；缺 tenant context 返回零行，错误 tenant context 不可读；不能直接读 collectors，不能 UPDATE 批次为 succeeded，不能 INSERT succeeded，也不能跨 tenant 写入。参考包的宽授权没有照搬。

故障实测：网络/202 回包丢失、持久重试、不同内容版本、文件中途变化、失败/隔离状态留存、Windows 进程互斥与强杀释放锁、HTTP 401/403/422/429/502/503、云端批次消失后同 key 重放；API 并发四请求只创建一批次、磁盘写失败返回507、落文件后DB失败返回503并可重放、撤销凭据拒绝、损坏/宏文件拒绝、超大请求拒绝、缺文件/孤儿识别。

## 实际命令与日志

```powershell
.venv/Scripts/python.exe -m pytest integration/windows-ecs-v4/tests/test_agent.py -q --basetemp=.local/v4-test-run-04 --tb=short
.venv/Scripts/python.exe .local/v4-survey/real_enqueue.py
$env:V4_TEST_BASE='bi-v3-test-tests:latest'
docker compose -f integration/windows-ecs-v4/compose.test.yaml up --build --abort-on-container-exit --exit-code-from tests
.venv/Scripts/python.exe -m ruff check integration/windows-ecs-v4 scripts/audit_collector_workbook.py
```

最终容器日志：`.local/v4-survey/p2-docker-final.log`。仅测试项目启动，已自动停止，未向主机发布数据库或 HTTPS 端口。真实 Excel 为只读挂载。已有 V3 服务、数据库及 .env 未修改。

初次 pytest 受沙箱临时目录权限影响，改工作区独立 basetemp 后通过。进程强杀测试最初杀到 Windows venv launcher 而非实际持锁 Python 进程；改为读取测试子进程自身 PID 后杀止，验证锁释放通过。首次干净镜像网络下载慢，取消后复用核实过版本的现有测试镜像。仍有一条 Starlette TestClient 对 httpx 的弃用警告，未隐藏，不影响当前测试结果。

## 风险与边界

- 01:00 为用户批准计划，尚未登记系统任务。原采集程序有品牌选择/登录交互，不保证无人值守；不能以发送器成功推断采集成功。
- captured_at 是批准的本地完成观察时间，不是源平台版本。历史覆盖、时钟异常、同版本异值和缺行保留将在 P3 实现并验证。
- 测试凭据与正式凭据必须隔离。已知样本 hash 在客户端和服务端均禁止进入正式路径，不能以此替代服务端环境授权与新样本审核。
- 接收器仅支持单进程限流；没有压测、生产高可用或真实磁盘断电证明。HTTP/PG 局部故障模拟不是 ECS 灾备验收。
- Raw 与 PostgreSQL 不是跨系统原子事务，保留孤儿并对账；没有自动清理或丢失恢复功能。
- P2 尚未正式加入 V3 租户控制面审批界面；部署登记须核验已有租户UUID，不得让客户端创建可信路由。
- P3、P4、P5 的 Worker、经营事实、指标及云备份测试 **SKIP（未开发/未部署）**。不得将测试文件 received 称作 BI 已更新。

## 下一步

取得 ECS 的 SSH 配置名称、目标域名、系统/部署目录、已有服务与数据库布局（非敏感信息），先只读检查，完成 P2 独立环境部署与 HTTPS 实测。通过后进入 P3：仅解析已确认 CRM 品牌日表，按品牌/日期与批准覆盖规则在隔离库对账；新正式样本未验收前不发布正式经营指标。
# 2026-10-23 P3 状态更新

P3 Worker已在独立Linux ECS完成隔离真实样本验收：90条当前/历史日汇总、1,980个数值逐项一致，批次succeeded且test_only=true。P3本地和云端专用PG套件均23 passed；Windows Agent25 passed；综合回归44 passed/13 skipped（跳过项在专用套件覆盖）。详细证据、修改清单、SKIP原因、修订规则及限制见 `docs/P3-WORKER-ACCEPTANCE-20261023.md`。下文P1/P2原始记录是历史状态，P3未开发/云端未提供等表述已被本更新取代；P4/P5仍未验收。

