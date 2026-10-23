# P6 上线阻塞与生产输入清单

更新日期：2026-10-23（北京时间）。状态：**禁止据此直接切流，正式上线尚未通过**。
后续浏览器 CI 与回滚兼容门槛的更新、实际测试和剩余验收范围见 [docs/28](28-P6-BROWSER-ROLLBACK-GATES.md)。
有数据浏览器与旧镜像写入、同步、导出验证的最新记录见 [docs/29](29-P6-DATA-BROWSER-ROLLBACK.md)。
远端 CI 前置检查与仓库阻塞见 [docs/30](30-P6-REMOTE-CI-PREFLIGHT.md)。
仓库与完整远端 CI 阻塞现已关闭：私有 `LLucas88/bi-saas` 的实际成功运行、测试与跳过项见
[docs/31](31-P6-GITHUB-ACTIONS.md)。生产发布仍未验收。
本轮仅检查本地仓库、镜像及专属临时容器；未读取或改变云端状态。
云资源状态依据用户先前确认“生产依赖尚未创建”，不是本轮云资产扫描结论。

## 1. 需要用户配置或提供的非敏感输入

不要在聊天、Git、CI 日志中提交密码、私钥、token、Client Secret 或含凭据的 URL。
可填写 `infra/production-inputs.example.json` 的副本；密钥只提供批准的 Secret Manager 引用位置。

| 优先级 / 依赖 | 请提供或配置 | 完成后必须验收 |
|---|---|---|
| P0：网络拓扑 | Windows/Linux ECS 的实例 ID、区域、VPC/vSwitch ID、私网 IP；实际入口公网 IP；运维 VPN CIDR | 两机内网连通；18080 仅允许 Windows 入口；19443 仅允许批准 VPN；现有服务回归 |
| P0：PG | 托管实例 ID、实际支持的 PG17/18 版本、私网 endpoint、数据库名、CA 配置位置、管理员角色能力、PITR/保留策略 | 独立库执行角色初始化及 v3014；TLS 主机名校验；runtime 非 owner/BYPASSRLS；真实恢复演练 |
| P0：Redis | 实例/版本、私网 endpoint、TLS CA；broker、tenant session、platform session、monitor 的不同 ACL 身份及 Secret 引用 | LLEN 只读监控；会话跨端拒绝；Worker 无会话权限；断连、重投测试 |
| P0：OIDC | tenant/platform Issuer、内部访问 URL、两个 Client ID、两个精确 callback、平台 MFA 策略与测试账号标识 | 真实浏览器登录、MFA、回调、登出、撤销、跨端/跨租户拒绝 |
| P0：HTTPS/平台 ACL | 已批准的公网 IP 与证书方案/证书管理位置；VPN 可见源网段 | 18443/19443 均有受信任 TLS；外部网络访问平台拒绝；不得复用/覆盖已有 80/443 配置 |
| P0：导出存储 | 产品/API 类型（S3 兼容或原生 OSS）、区域、私有 bucket、endpoint、IAM 身份、保留/加密策略 | 当前只有文件系统适配；还需开发对象存储适配与真实存储授权/撤权下载测试 |
| P1：镜像仓库/CI | 仓库地址、namespace、CI 推送身份引用、发布审批人、生产/预发环境隔离 | digest 固定、SBOM/漏洞扫描/签名、镜像拉取与运行；不能只提供 latest 标签 |
| P1：监控与备份 | Prometheus/告警接收渠道、值班负责人、阈值、正式备份策略/RPO/RTO | 实际告警投递和确认；生产备份/PITR；本地 drill 指标不能冒充生产备份 |
| P1：真实数据 | 源库负责人授权、只读/TLS/网络批准、组织/门店映射、权威数据集、业务口径签字 | 源 SQL 对账、两粒度不混加、跨币种不混算；合成数据通过不等于业务口径通过 |

建议先收敛网络 + PG + Redis + OIDC 的标识与配置位置，再进行独立预发连接测试。
此清单不授权购买、开端口或修改任何已运行服务。

## 2. 必须保留的现有服务边界

- 已选计划：Windows Stable Cloud 80/443 保持原服务；BI 使用 18443/19443，转到 Linux 私网 18080。
- 先前只读证据：Linux `115.29.232.180` / `172.27.81.56` 的 `/opt/bi-v4-ip-edge`
  已有独立 Caddy 80/443 占用。这些是历史已验证值，本轮没有刷新，不能自动纳入 BI 发布。
- Windows 公网 IP 和两机同 VPC/私网路由仍需当前证据，不把历史笔记当生产配置。
- 默认 preflight 目前只支持 RFC1918 IPv4 VPN 网段。若实际使用公网办公出口，需要单独批准并
  扩展精确 IP/CIDR 校验，不能把公网地址伪装为私网或放宽到所有来源。
- 不同端口本身不能替代服务端身份隔离；当前代码另有 tenant/platform Cookie 名称和会话域。
  生产仍必须执行真实跨端拒绝验收。

## 3. 软件与验收阻塞：不能全部归因于缺少云资源

| 状态 | 门槛 | 证据 / 下一步 |
|---|---|---|
| 本轮修复 | 依赖预检缺失 | 默认检查 PG 角色/同库/TLS、Redis ACL 身份/TLS、OIDC HTTPS/双 Client，拒绝占位符；仍只是形状校验 |
| 本轮修复 | 导出 Worker/API 目录不共享 | 同一私有路径：Worker RW，API RO；真实容器 UID10001 验证读成功/写 EROFS；文件系统尚不能满足对象存储选型 |
| 已有本地证据 | RLS、同步、指标、看板导出后端 | 上轮 215 项通过；本轮结果见本文末尾。不代表生产服务配置相同 |
| 已有本地证据 | 同步/队列/本地恢复监控 | 真实 Prometheus、PG/Redis 和 pg_dump/restore 已验证；生产采集与通知仍待验收 |
| 软件缺口 | 对象存储适配及 IAM | 存储产品确定后实现接口；先用独立兼容测试容器验证，再验收生产 |
| 软件/发布缺口 | 镜像扫描、签名、来源证明 | CI 目前有测试和规则校验，尚无完整镜像扫描/签名/发布审批执行证据 |
| 实测阻塞 | 旧镜像回滚兼容性 | 旧镜像健康检查仅接受 v3013，当前数据库 v3014：实际返回 MIGRATION_NOT_READY；不能直接作为回滚目标 |
| 部分验证 | 应用回滚和发布切流 | 旧 v3014 本地实际镜像写入/同步/导出已通过 docs/29；远端镜像 digest 回滚及生产切流仍待验收；不降级 DB |
| 待验证 | 生产容量/资源公平性 | 尚无参考规模下 p95、CPU/内存、查询/同步混合负载证据；本机测试不能代替目标 ECS 压测 |
| 待补齐 | PG 连接数/连接池监控与生产备份适配 | 当前运维采集不覆盖这些完整指标；需实现及故障测试 |
| 远端已验证 | P5 浏览器 CI 强制验收 | 真实 OIDC、两种源更新到看板、CSV/XLSX 及权限在完整远端 CI 通过，见 docs/31；生产环境仍需独立验收 |
| 生产依赖阻塞 | TLS/OIDC/MFA/ACL/PITR/S3/告警 | 只有实际配置与负向验收可以关闭；人工勾选或合成参数不能替代 |

## 4. 本轮验证方法

```powershell
.venv\Scripts\python.exe -m pytest tests/test_p6_preflight.py tests/test_p6_allowlist.py tests/test_p6_production_profile.py -q
.venv\Scripts\python.exe scripts/verify-p6-export-mount.py --python-image bi-p6-monitor-runtime
.venv\Scripts\python.exe scripts/check-production-config.py
```

最后一条在生产配置未注入时应退出 1。只校验入口的旧行为需显式 `--ingress-only`，
它不能作为发布通过判据。脚本不打印实际值，不连接服务，不检查密码真实性、CA 挂载、MFA、ACL 或 PITR。
`sslrootcert=system` 只适用于受系统 CA 信任且客户端支持的服务；私有 CA 必须以只读文件正确挂载后实测。
Redis URL 要求显式 `rediss`、`ssl_cert_reqs=required`、`ssl_check_hostname=true`。

全量隔离回归使用独立 `bi-p6-releasecheck` 项目；现有本地与云端服务不启动、不停止、不重建。
所有测试源只含合成数据。浏览器生产验收和通知投递不在本轮离线结果中。

## 5. 2026-10-23 本轮实际结果

- 先失败：预检/挂载 16 failed；新增 VPN 特殊网段 3 failed。
- 实现后专项：26 passed，覆盖依赖缺失、弱 TLS、角色串用、会话 ACL 复用、占位符、特殊地址和挂载合同。
- 真实全量回归：231 passed，163.97 秒（PG17/Redis/PG 与 MySQL 源）；
  全量启动后补充的 3 个 VPN 网段测试不计入 231，已在上述专项独立通过。
- 新空库迁移到 v3014、runtime RLS/权限、真实同步及备份演练均由全量测试执行。
- 真实 Docker 卷：UID10001 Worker 写入、API 读取成功；API 写入得到 EROFS。此项是文件挂载验证，不冒称浏览器下载 E2E。
- 真实回滚兼容性：当前镜像对临时 v3014 PG 健康检查 PASS；旧镜像拒绝并返回 MIGRATION_NOT_READY，回滚目标仍 BLOCKED。
- 空配置 CLI 退出 1，未误报 PASS；native Compose `config --quiet` 用合成参数解析通过，未启动服务。
- 全项目 Python Ruff、前端 TypeScript、Prettier、Next.js production build 均通过。
- 临时 `bi-p6-releasecheck` 容器、网络、测试卷及导出测试卷均清理；已有服务未变更。

测试保留一条既有 Starlette/httpx 弃用警告。
SKIP：新浏览器登录 E2E、生产 TLS/ACL/OIDC/存储/备份/PITR、镜像漏洞扫描/签名、
远端 CI 执行、实际生产回滚/切流、生产压测、告警投递。未完成项保留在阻塞表，不按 PASS 填充。

本轮文件：`scripts/check-production-config.py`、`scripts/verify-p6-export-mount.py`、
`tests/test_p6_preflight.py`、`tests/test_p6_allowlist.py`、生产 Compose/env 模板、
`.github/workflows/p0.yml`、`infra/production-inputs.example.json`、本文及发布回滚手册、readiness 索引。
没有新数据库迁移或业务口径变更。
