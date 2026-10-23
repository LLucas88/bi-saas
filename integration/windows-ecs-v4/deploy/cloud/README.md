# P2 云端隔离验收部署

实际结果：2026-10-23云端PG17.11集成测试10通过/1跳过；Windows真实样本上传、幂等、越权拒绝、停库503、重启持久化及Raw对账通过。完整证据见docs/P2-CLOUD-ACCEPTANCE-20261023.md。

本次采用本机构建的镜像导出，经SHA256核对后执行start-prebuilt.sh导入，避免ECS缓慢下载依赖。Dockerfile的BASE参数默认为python:3.12-slim；本次使用已验证的bi-v4-ingress-isolated-tests:latest作为依赖缓存。管理工具admin.py通过只读挂载保持可审计源文件与执行版本一致。

目标仅为 i-bp1et31v0kx8yi7kdptt（115.29.232.180），与 Stable Cloud Windows 主机分离。

应用位于 /opt/bi-v4-cloud；在 deploy/cloud 下使用 Compose 项目 bi-v4-cloud-isolated。PG17 与 Raw 使用独立持久卷；数据库网络 internal，PG/API 均无主机端口，仅由独立 HTTPS Caddy 访问 API。API以10001用户运行、只读根文件系统，单进程以保持限流语义。配置含内存、CPU和日志限额。

数据库名 bi_v4_disposable 是既有集成测试的防误操作约束，本次使用持久卷并保留真实样本批次，不是tmpfs。只登记两个随机隔离租户与test_only=true采集器，不接入正式租户。合成fixture仅验证错误处理；真实XLSX由Windows经公网HTTPS独立上传。

隔离验收凭据：PG随机密码只在服务器0700目录生成；API仅挂载受限runtime连接串，不挂载管理员密码。管理工具独立profile挂载管理员文件，用于迁移与验收。测试令牌在Windows .local/p2-cloud-20261023下以DPAPI保存，服务器只登记其SHA256。没有生产Secret Manager集成，此部署不得转为正式环境而省略该门禁。

## 可复现检查

- 本地：python deploy/cloud/verify_windows.py verify（首次真实上传），recheck（已有批次重启后复核）；工作目录为D:/BI开发，需已有DPAPI测试凭据。
- 云端：docker compose run --rm admin test；运行真实PG安全与故障测试，不将合成fixture称为真实经营数据。
- 云端：docker compose run --rm admin audit；核对批次、状态、test_only、Raw长度及SHA256、RLS/FORCE。
- 重启：docker compose restart postgres api；等待PG恢复后从Windows执行recheck。

P2仅保证接收和保存原始数据，状态received；不应返回succeeded。Worker和经营事实属于P3。不注册采集计划任务、不运行真实采集、不发布经营指标。

回退：先恢复IP入口的503响应配置，再docker compose stop api postgres；保留PG/Raw/Caddy卷。禁止down -v或删除证据。后续部署需检查此目录现有状态，不能覆盖凭据和已有批次。

上线前仍需：生产Secret Manager、可信租户登记、新样本范围验收、实际备份恢复、监控及续期验收。见云端验收报告中的实际结果，不能仅凭配置文件声明通过。
