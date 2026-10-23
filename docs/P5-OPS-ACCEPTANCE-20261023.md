# P5 监控、恢复与发布门禁：隔离验收

时间：2026-10-23，北京时间。结论：本轮隔离运维功能及实测完成；正式发布被门禁阻断。未发布正式经营数据，未操作Stable Cloud。操作范围仅Linux ECS i-bp1et31v0kx8yi7kdptt / 115.29.232.180及用户批准的本地离机副本目录。

## 已实际运行

| 项目 | 结果与边界 |
|---|---|
| 监控 | systemd每分钟执行一次，持久保存state.json和告警事件；进程间读取既有状态，不重复产生同一告警 |
| 真实故障 | 分别短暂停止Worker、PostgreSQL、指标服务；每项均检测告警、抑制重复事件、启动后记录resolved；finally负责启动原容器 |
| 原业务数据 | 故障后重新审计：当前90行、历史90行，1,980个源数值一致；原批次仍succeeded/test_only |
| 数据库+Raw加密备份 | AES-256-CBC/PBKDF2 200000次，独立HMAC-SHA256验证后才解密；备份密钥0600，不放入备份包 |
| 真正恢复 | 两次恢复到新建、无主机端口、内部网络、tmpfs的PG17临时容器；11张ingest表内容摘要一致，Raw文件SHA一致，当前/历史各90行 |
| 恢复后权限 | FORCE RLS仍在；非superuser/BYPASSRLS的指标角色，无上下文0行、正确租户/品牌90行、事务后0行；第二次还验证错误租户0行 |
| 恢复耗时 | 首次成功9.62秒，最终增强验证9.82秒；仅本次小样本演练用时，不是生产RTO承诺 |
| 篡改拒绝 | 对真实加密备份副本修改一字节，HMAC校验拒绝；原备份未修改 |
| 离机副本 | 用户明确批准后复制到D:/BI开发/.local/p5-cloud-20261023；密文SHA及HMAC一致；公钥封装密钥传输、Windows DPAPI保存；内存解密Raw哈希与真实样本一致，无本地明文文件落盘 |
| 邮件验收 | Gmail返回两封SENT，收件人2570256532@qq.com；分别为测试告警和恢复通知。未确认QQ收件箱送达；不是ECS自动SMTP验收 |
| 发布门禁 | ops_gate.py实际退出2，production_allowed=false；即使伪造全部检查布尔值也不会提供生产放行路径 |

云端每日北京时间02:00执行加密备份并恢复验证；下次在2026-10-24 02:00。monitor和backup两个timer均已enable；监控已观察到多次周期执行成功。没有等到次日定时触发，不能将手动启动的备份服务称为次日触发实测。测试备份暂不自动删除，生产留存期及容量策略待批准。

## 监控口径

分开记录source_age（采集完成观察时间）、upload_age（云端接收时间）、processed_age（Worker成功时间）。阈值暂为36小时；当前旧样本source_stale保持告警，这是预期，不修改采集时间制造新鲜数据。

另检查：队列超过10批或最旧等待超过15分钟、failed/quarantined、过期租约、Worker心跳超过120秒/容器不可读、磁盘可用低于15%、Raw缺失/孤儿/partial/哈希不符、备份超过26小时或失败、HTTPS存活、未认证指标请求应返回401、证书有效期不足24小时。未知检查不清除上次告警；数据库不可用时保留尚未重新核验的状态。

本次真实中断覆盖Worker/DB/指标服务；磁盘不足、队列积压、Raw异常、过期阈值等通过明确的合成输入验证，未填满真实磁盘或损坏原Raw。不是全部故障均在真实主机实施。当前告警只剩source_stale；其他检测项正常。

操作平面运行在主机root管理的systemd服务，通过Docker执行只读查询时SET SESSION AUTHORIZATION bi_v4_reconciler；备份维护操作需要主机Docker管理员权限。应用容器没有获得Docker socket、备份密钥、root或管理员数据库凭据。告警日志仅含状态/时间/数量，不写经营值或密钥；未启用公开运维HTTP入口。

## 测试证据

- P5本机单元：11 passed，0.34s。
- P5云端单元：11 passed，0.19s；关闭pytest cache插件后既有cache_dir配置产生1条提示，未隐藏。
- 云端P3/P4真实PG回归：50 passed，14.57s，保留1条Starlette弃用警告。
- 真实云端故障脚本：worker_missing、database_down、metrics_down各REAL_FAULT_RECOVERED；REAL_BACKUP_TAMPER_REJECTED=PASS；P5_FAULT_ACCEPTANCE=PASS。
- 公网接收链路复验：严格TLS、重复与4并发重复、跨租户404、无凭据401、正式标记403、未知feed403均通过。
- Ruff全模块通过。没有修改前端或接口类型；本轮未运行UI E2E、压力/长期运行或整机重启。

首轮主机Python3.6不支持subprocess的capture_output参数，备份服务明确failed；改用stdout/stderr PIPE后重跑通过。系统tarfile有供应商安全提取提示；脚本另行拒绝绝对/父级路径及符号链接。未把失败隐藏为PASS。恢复容器使用一次性内部网络且不发布端口，采用本地可信维护连接；恢复验证完成即删除临时容器和网络，原数据库未覆盖。

第一次尝试复制离机副本被自动审批拒绝；用户随后明确批准目录，才重新执行。传输私钥没有离开Windows；只上传公钥，下载RSA-OAEP封装后的备份密钥。Windows还实测DPAPI取回密钥及内存解密。此为一次性人工离机副本，**自动OSS/RDS异地备份仍未配置**。

Gmail发送记录：告警1a168124972884b4、恢复1a16812a2b1dea84；均SENT。已明确告知收件人是主动隔离演练、服务已恢复、SMTP尚未配置，没有冒称真实生产事故。

本地证据目录 `.local/p5-cloud-20261023`：unit-final.log、cloud-unit-final.json、final-audit.json、restore-final.json、fault-result.json、state.json、acceptance.log、ingress-after-faults.log、email-evidence.json、offhost-verification.json、release-gate.json。该目录已被Git忽略，勿提交其中备份或DPAPI文件。

离机备份20261023_091948.tar.enc：SHA256 15172bf708139fa8c635a5a46f7598fce3bd59e2fb267cfc917167edbe0bed86；云端最终增强恢复生成20261023_092905.tar.enc：SHA256 11ef3a3a31bb2dddb779c86ef31912aece6c805eaba97d8d17b061311be86d31。离机副本对应首次成功版本；两次均是相同90天隔离事实，第二次增加错误租户验证。备份时间戳文件名为UTC，服务调度及本报告为北京时间。

## 正式身份缺项：代码与云端检查结论

1. **本地存在实现，云端未部署**：core/authz/oidc.py已有PKCE、state/nonce、issuer/audience、会话/撤销、CSRF、token introspection；compose.yaml指向http://localhost:18081/realms/bi-local及keycloak:8080。云端只有接收器/Worker/指标/PG/Caddy，没有Keycloak、会话Redis、V3身份控制面。不能把本地开发配置当成正式IdP。
2. **需明确正式IdP与客户端**：可信issuer、client ID、Secret Manager引用、允许回调/logout地址、租户与平台两个客户端/入口、稳定APP_ORIGIN。目前已有IP HTTPS，尚无正式域名；是否接受IP回调要由选定IdP确认。
3. **不是只填几个变量即可**：当前OIDC端点拼接为Keycloak的/protocol/openid-connect路径；若选其他供应商需适配。平台MFA当前要求amr包含pwd和otp，需与真实提供方的可信MFA声明对齐，不能简单放宽判断。
4. **需部署正式成员控制面**：正式用户issuer+sub绑定、tenant membership、RBAC、品牌/门店分配及撤销审计。不能按邮箱自动绑定用户，也不能把P4测试UUID/会话自动升格为生产用户。
5. **需接入指标服务**：当前metrics_api仅接受__Host-bi_v4_test；必须对接V3已验证身份和成员上下文、CSRF及会话失效。V3品牌是内部UUID，当前源品牌键为XY 1356675，需批准的命名空间映射。不得沿用通用门店查询中“从store推导可见brand”的逻辑授予完整品牌汇总权；用户确认的部分门店拒绝规则必须继续通过测试。
6. **正式凭据与运维隔离**：本地开发OIDC/Redis配置键非空，但未复制、输出或宣称有效；云端仅有隔离runtime文件，没有正式身份或SMTP配置。正式环境需受限凭据、Secret Manager、MFA管理员、轮换和恢复流程。

## 发布阻塞与下一步

发布门禁实际列出：正式身份、平台MFA、已确认范围的新样本、签字的指标单位/口径、自动异地备份、PITR或批准RPO、Secret Manager、无人值守采集、自动邮件、生产环境恢复演练、生产安全复核。本次隔离恢复不能冒称PITR或生产灾备完成。离机副本和两封Gmail邮件不能替代自动OSS备份与SMTP通知。

下一步首先确定正式IdP/域名与可信成员映射，配置SMTP Secret和私有备份目的地，再进行正式环境恢复与RPO/RTO验收。原Windows采集仍有登录/交互依赖，01:00无人值守采集未实测、未新增计划任务。没有新鲜范围已确认样本前继续禁止正式经营发布。

## 修改清单与运行交接

- ops_monitor.py：只读监控、阈值、原子状态/事件、HTTPS与证书检查。
- ops_backup.py：加密备份、HMAC、一次性隔离恢复、表摘要/Raw/RLS校验与失败状态。
- ops_gate.py：失败关闭的隔离发布门禁；ops_acceptance.py：显式触发且finally恢复的故障演练，**不加入周期任务**。
- worker.py：领取成功后写/tmp/bi-worker-heartbeat，不修改采集或数据覆盖逻辑。
- tests/test_ops.py：11项状态、阈值、未知状态保留、目标拒绝、篡改拒绝与门禁测试。
- deploy/cloud：compose.p5.yaml、install-p5-isolated.sh、monitor/backup的service及timer。
- 本报告、模块README/VALIDATION与DECISIONS：验收及架构边界。

Worker镜像sha256:a24223a674c73ab7874b05f4114bc9a1e5f5b3c3654053310ddf9e87d2447370。运维脚本独立部署于/opt/bi-v4-ops，后续兼容修复已同步到/opt/bi-v4-p5-20261023；不依赖镜像中旧的未使用运维副本。

查看监控：`systemctl status bi-v4-monitor.timer`、`/opt/bi-v4-ops/latest.json`与state.json。手动复核：`systemctl start bi-v4-monitor.service`。备份：`systemctl start bi-v4-backup.service`，必须检查backup-status.json为verified，不只看任务是否启动。查看发布门禁：`python3 /opt/bi-v4-ops/ops_gate.py`，退出2为预期阻止正式发布。

仅需回滚Worker时，停止monitor timer避免无心跳告警，并使用P3 compose配置将Worker恢复为p3镜像；不回滚数据库或删除持久卷。P5未增加数据库DDL。本次没有对Stable Cloud做任何读取、改动或重启。
