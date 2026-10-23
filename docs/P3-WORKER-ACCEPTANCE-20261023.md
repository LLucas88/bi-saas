# P3 Worker / CRM 品牌日汇总：隔离云端验收

时间：2026-10-23，北京时间。结论：P3 已在独立 Linux ECS 完成真实样本处理及隔离验收，未发布正式经营数据。P4 指标 API / mart / 看板未接入，P5 运维发布未验收。

## 真实样本结果

- 主机：115.29.232.180 / i-bp1et31v0kx8yi7kdptt；项目 bi-v4-cloud-isolated。Stable Cloud 位于另一台 Windows ECS，本轮没有对其执行命令或修改。
- 原 P2 批次 f48d198d-15a0-4c03-ad90-dff411b69e18：received → succeeded，始终 test_only=true。
- 输入 SHA256：b7a348aca3ac4f0a191a422e6a85a63fb1056ecdab34e3fcfbe20b0e2e13babc，640468 字节。原 XLSX 和采集源码未修改。
- 唯一业务 sheet：CRM-品牌近60天日维度。实际 90 天，2026-07-15 至 2026-10-12；筛选刷新未确认的限制继续保留。
- 经审批映射：XY 品牌 1356675 / 打杂陈 → 隔离租户；CRM ID 65380125 为另一命名空间，不能代替 sheet 的品牌 ID。
- ingest.crm_current 90 行、ingest.crm_history 90 行；逐日比较全部 22 个源数值字段，共 1,980 个数值，全部一致。没有编造订单明细、门店明细、币种或金额单位。
- Decimal 按 XLSX 数值保存，含源文件浮点展开值，不擅自舍入；客单、占比、会员月活未做相加或衍生指标。
- 源文件 → Raw SHA → parser → current/history 全量对账通过。mart 尚未实现，不能声称 mart 对账通过。

## 实际测试

| 检查 | 实际结果 |
|---|---|
| P3 本机 Linux 容器 / PostgreSQL 17.11 | 23 passed，4.89s |
| P3 新 ECS 独立临时 PG 测试库 | 23 passed，5.66s |
| P1/P2 综合回归容器 | 44 passed、13 skipped，8.82s；此时 P3 测试为前一版 21 项 |
| Windows Agent / DPAPI 回归 | 25 passed，3.95s |
| 公网严格 HTTPS | succeeded 查询、重复上传、4 并发重复、跨租户404、无凭据401、正式标记403、未批准feed403 全通过 |
| 实际 Worker 重启 | current/history 仍各90；checkpoint与所有源值仍一致，无重复入库 |
| 云端 RLS / FORCE | 全部 ingest 表启用；worker 缺租户0行、错误租户0行、正确租户90行 |
| 隔离运行 | worker 用户10001、只读根目录、Raw只读、仅内部数据库网络、无主机端口；API和PG沿用原容器 |

23 项 P3 覆盖：真实样本解析；严格字段/空值/比例/数量/日期校验；全行修订上调和下调、缺日保留、旧快照晚到、同版本异值隔离、同版本同值幂等；并发领取和并发修订；租约过期及旧持有者拒绝；事务异常回滚；真实子进程强杀后回滚和重新领取；未知映射及 A/B 两租户相同品牌冲突；Raw缺失重试三次耗尽和hash损坏；缺/错租户RLS、映射写入拒绝、正式标记CHECK拒绝；人工重放留审计且不绕过校验；超前采集时间/业务日期拒绝。

修订和故障测试使用明确标注的合成测试工作簿，真实样本只有一份，不能证明源平台实际历史退款修订行为。进程确实被强杀；为缩短测试，随后由测试管理员把租约置为过期，没有声称实际等满120秒。综合回归13个SKIP分别为Linux DPAPI、未配置真实样本解析路径、未配置专用Worker测试库的11项；Windows和专用P3套件分别覆盖这些项目，不将重叠测试数量相加。保留一条Starlette弃用警告。

## 实现与架构

- crm_parser.py：固定25列、品牌与名称核对、ZIP/XML安全边界、缺值拒绝、原数值保真。
- worker.py：PG持久队列，120秒租约、最多3次领取、SKIP LOCKED、claim fencing、退避；品牌route行锁串行化。完整日行按较新采集完成观察时间覆盖；不按接收时间排序。
- v4002_worker.py：feed定义、批准路由、当前/历史快照、审计表、受限worker/queue角色和FORCE RLS；迁移重复执行验证通过。
- worker_admin.py：仅维护身份可复核failed/quarantined并附原因重放，重新经过全部校验，不允许直接改Raw或绕过版本。
- deploy/cloud/p3_admin.py：隔离初始化、批准映射、审计、对账；未提供商户操作接口。
- deploy/cloud/compose.p3.yaml：新增worker/p3admin服务。p3admin为手动tools profile，worker不能读管理员凭据。
- deploy/cloud/Dockerfile.worker、install-p3-isolated.sh、compose.p3-test.yaml、worker_test_bootstrap.py、tests/test_crm_parser.py、tests/test_worker.py：构建、隔离部署和验证。
- verify_windows.py 增加p3验收模式；更新README、VALIDATION和DECISIONS。

V4隔离阶段采用PG直接领取，区别于V3默认Redis/Celery；理由与限制见ADR-WIN-005。当前快照保存在ingest内的受限测试表，未对既有V3事实表或指标API发布。正式部署的控制面MFA、Secret Manager与品牌/门店授权接入仍须后续门禁。

## 可复现与证据

Windows：设置 V4_REAL_SAMPLE_PATH 为用户原始样本绝对路径，再运行 `docker compose -f integration/windows-ecs-v4/compose.p3-test.yaml up --abort-on-container-exit --exit-code-from tests`。测试库固定bi_v4_worker_tests、tmpfs、无主机端口。

云端部署目录 `/opt/bi-v4-cloud/deploy/cloud`：`docker compose -f compose.yaml -f compose.p3.yaml run --rm p3admin audit`；人工隔离列表用 `review`；重放用 `replay BATCH_UUID "明确复核原因"`。不得用于正式数据，也不得把review当成自动批准。

本地证据 `.local/p3-cloud-20261023/`：local-tests-final.log、cloud-tests-final.json、regression.log、cloud-audit.json、cloud-restart.json、worker-isolation.json、https.log。云端 `/opt/bi-v4-p3-20261023/install.log`、tests-final.log。部署前已pg_dump到该目录backups，尚未做恢复演练，不能称作P5备份验收。

Worker镜像：sha256:77919b4874006dcc98271fe6ef8280952d1ea2281d6450d9d546060753c8fa11。复用核验过的P2依赖镜像，无联网构建安装；后续仅完善测试脚本，运行时代码未变。

开发时新增feed定义JSON触发SQLAlchemy将`:true`误判为参数，迁移失败；改用driver SQL执行固定迁移语句后重新建库验证通过，没有忽略失败或修改业务样本。部署中API/PG未重建；没有修改安全组或Stable Cloud。

## 剩余边界与下一步

正式范围已确认的新样本仍缺失；当前完成时间是固定测试重放元数据，不是新采集。没有执行真实采集或安装01:00计划任务。未做ECS整机重启、压力/长期运行、生产密钥托管和备份恢复验收。

下一阶段P4：将批准的品牌日粒度接入版本化受控指标API，明确品牌级与门店范围权限，不混加其他粒度；继续保持测试数据标识及跨租户拒绝。P5再做告警、备份恢复与正式发布门禁。
