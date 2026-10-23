# Windows → ECS 独立接入模块

> P5最新：监控、真实故障告警/恢复、加密备份隔离恢复及发布阻断已验收。每分钟监控，每天北京时间02:00备份与恢复验证。详情见 [P5报告](../../docs/P5-OPS-ACCEPTANCE-20261023.md)。自动SMTP、自动异地备份/PITR和正式身份等仍阻止生产发布；Gmail验收邮件与一次性离机副本不能替代这些配置。

> P4最新：品牌日汇总受控查询已完成独立ECS隔离验收，租户/品牌/门店范围实测，90行1,980值一致。见 [P4报告](../../docs/P4-METRICS-ACCEPTANCE-20261023.md)。测试会话已撤销；正式OIDC登录、看板、导出和生产发布未验收。服务运行需在P3配置外叠加deploy/cloud/compose.p4.yaml。

> 2026-10-23：P3隔离云端验收已通过。接收器部署于https://115.29.232.180，真实样本现为test_only/succeeded，当前与历史日汇总各90条。详见 [P3实际报告](../../docs/P3-WORKER-ACCEPTANCE-20261023.md)。不代表正式经营发布。

当前已实现 P1 本地发送器、P2接收器与P3 Worker并完成独立ECS隔离验证。原采集逻辑未改，尚未注册采集计划任务。只接收显式完成交接，不扫描桌面文件。阶段证据见 VALIDATION.md。

## 已批准数据策略

- 首批 `crm_brand_day`：打杂陈品牌＋统计日期。饿品牌 1356675、CRM 品牌 65380125 为用户确认的同租户外部标识，最终 tenant UUID 由服务端登记。
- 北京时间每日 01:00 采集；源平台 24:00 更新为用户陈述，尚未经现场验证。
- 后一次成功采集的完整记录覆盖同日旧值，保留批次；缺行不删除。采集完成时间为本地观察版本，不声称是源平台版本。源端时钟异常、并行采集、同版本异值必须隔离。
- 20261013 样本只能进入隔离测试队列。正式发布需新样本验收；本模块写入 test_only 元数据，接收器还必须将凭据绑定测试环境，不能只信任客户端标志。

## Windows 安装和运行（尚未自动安装或登记任务）

使用 Python 3.12+，在独立虚拟环境安装 requirements.txt。保留 agent.py、handoff.py 在同一目录。state 目录仅允许运行采集的 Windows 用户和管理员访问；目录不得放共享盘。DPAPI 绑定该 Windows 用户，任务必须使用同一用户。

以下示例域名和 collector key 均为占位，必须用批准的真实登记信息替换。不要在命令参数、环境变量或日志写入 token。

```powershell
python agent.py set-token --state C:\BI\state\dazachen --api-url https://ingest.example.com --collector registered-collector
python agent.py run --state C:\BI\state\dazachen --api-url https://ingest.example.com --collector registered-collector
python agent.py status --state C:\BI\state\dazachen --api-url https://ingest.example.com --collector registered-collector
```

set-token 隐藏输入并用当前用户 DPAPI 加密落盘；轮换时先在服务端授权新 token，再重新运行该命令。队列固定 endpoint＋collector，不能换成其他租户继续发；更换租户需独立 state 目录及服务端重新登记。

采集交接使用 handoff.py：传 `--collector-root` 指向已安装采集程序、`--validation-report` 指向其 `runtime/verification/打杂陈/validation-report.json`，其余三个参数同上。包装器运行原始 Node main 入口，等待成功退出，拒绝旧验证报告和失败导出，然后生成带 hash/完成时间的独立 receipt，复制到 spool 并登记 SQLite。没有执行任何源平台 API 或浏览器工具。

**当前交互限制**：原 main 仍需选品牌、可能需登录/恢复选择。每天 01:00 是批准的调度时间，不能将此包装器声明为已验证无人值守。若要完全自动采集，需原程序提供可信的固定品牌/非交互入口，或人工保留现有采集流程并完成显式交接；不得靠模拟按键绕过。

## Task Scheduler 配置步骤

1. 检查 Windows 时区为 China Standard Time。此模块不擅自修改系统时区。
2. 采集任务：每天 01:00，使用已登录采集用户，程序选独立 Python 的绝对路径，参数为 handoff.py 的绝对路径及上述参数；起始目录为本模块。仅在用户登录时运行，以保留原交互流程。重叠实例选择“不启动新实例”。未完成人工输入时不能宣称按时采集成功。
3. 发送任务：同一用户，每 5 分钟执行 `agent.py run`，可在用户未登录时运行，但需该账户具备 DPAPI 解密权限。参数不含 token；可设置唤醒/错过后补运行，按现场电源策略确认。
4. 运行历史中关注返回码：0 本轮成功或另一进程持锁；1 配置/网络需重试；2 有 blocked/failed/quarantined 需处理。`status` 查看全队列状态。0 不代表全部已入库。
5. 不为设置任务提供明文账户密码，不开启最高权限。注册与现场重启/休眠恢复验收尚未执行。

## 恢复与边界

- SQLite FULL/WAL，先持久入队再 HTTP，OS 文件锁防重叠。崩溃释放锁；从上次状态恢复。
- POST 回包丢失重试同 feed/hash key，固定采集时间；202 仅 received。GET succeeded 才完成。上传前将 ≤50 MiB 的 spool 文件读入固定字节并核 hash，避免边读边变。
- 408/429/5xx/网络异常指数退避加 jitter，最大约一小时；401/403/协议错误转 blocked；failed/quarantined 保留文件和告警返回码。管理员排障后需要受审计的重放流程，不提供盲目无限重试命令。
- 原文件、spool 和已成功文件不自动删除。需监控磁盘空间；原子重命名后 DB 登记前崩溃可留下孤儿文件，同 receipt 再入队可恢复；孤儿清理和云侧对账属于后续阶段。
- 断网期间只能补传已有数据，不能保证关机期间未采集的数据可补采。已成功批次会停止轮询，长期云备份/丢失恢复需服务端对账。
- P1 网络测试使用 MockTransport，明确不是生产数据接入。测试构造的最小 ZIP 仅验证传输行为，不能用作业务解析样本。

## 本地验证

```powershell
.venv/Scripts/python.exe -m pytest integration/windows-ecs-v4/tests/test_agent.py -q --basetemp=.local/v4-test-unique-run
.venv/Scripts/python.exe -m ruff check integration/windows-ecs-v4
```

basetemp 每次使用独立的新测试目录，勿指向已有业务数据。真实 DPAPI 测试只在 Windows 运行；其他平台明确 SKIP。

P2 使用本模块 compose.test.yaml：独立 PG17 tmpfs，无主机数据库端口；Caddy 内部 CA 仅容器网络使用，无主机公网端口。测试只读挂载指定真实样本，路径在 compose 中明确可审查。默认从 python:3.12-slim 构建；若已有工作区 bi-v3-test-tests 镜像，可设置 V4_TEST_BASE=bi-v3-test-tests:latest 复用依赖。测试容器含 disposable 管理员凭据，仅用于迁移与夹具，不得作为生产部署文件。

receiver.py 使用 V4_INGRESS_DSN_FILE 和 V4_STAGING_DIR；生产连接必须专用非 owner、非 superuser、非 BYPASSRLS，代码会拒绝高权角色。迁移由独立维护身份运行 migrate.py，不在接收器启动时执行。SQL schema 名为 ingest，与现有 V3 分离；不创建或替换原有租户。生产登记 collector 前必须由可信控制面核对现有租户 UUID 和批准的品牌映射。

本次协议在 V4 multipart 契约上增加必填 test_only 布尔值；服务端必须与凭据登记值完全一致。只支持已调查的 XLSX，未实现 CSV/JSONL 的业务接入。公开返回仅批次 ID、状态、受控错误码；不返回路径、租户或原文。receiver 仅有 SELECT 和指定列 INSERT 权限，无 UPDATE 权限，也不能插入 succeeded；后续 Worker 将另设身份。

reconcile.py 用专用只读凭据盘点缺文件、孤儿和 partial 数量，退出码非零用于告警；不自动删除。生产周期任务、告警渠道、TLS 域名、安全组和备份需 ECS 配置后验收。Caddy 测试配置限制 51MB 请求和 2 分钟请求体读取；API 限制 50MiB 文件、4 个并发和每采集器每分钟 60 请求，当前为单进程限流，不能声称多副本全局限流。
# P3 隔离 Worker

运行服务需同时指定 `deploy/cloud/compose.yaml` 与 `compose.p3.yaml`；Worker仅内部PG网络和只读Raw，不接受公网连接。`V4_WORKER_DSN_FILE`须为受限bi_v4_worker身份。只处理已批准单品牌日汇总，所有事实强制test_only。用户确认的观察时间覆盖规则、缺日保留、同版本冲突隔离已实现。字段原名保留，不添加不存在的业务字段。

测试用 `compose.p3-test.yaml`，先配置V4_REAL_SAMPLE_PATH为原样本路径。云端维护工具p3admin支持bootstrap/audit/review/replay；重放必须指定原因，不能绕过解析或版本门禁。详见 `docs/P3-WORKER-ACCEPTANCE-20261023.md`，正式数据、P4指标API和P5运维不在本阶段发布范围。

