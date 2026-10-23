# ECS SSH 排查与 BI 隔离部署前置检查

> 最新状态：2026-10-23 10:37 SSH已实测恢复，主机只读盘点完成。下文保留历史排查过程；历史待执行和旧IP不是当前结论。最新报告见 [ECS-BI-ISOLATION-20261023.md](ECS-BI-ISOLATION-20261023.md)。

日期：2026-10-23（北京时间）。范围：恢复既有管理连接、只读检查主机；不部署 BI、不修改 Stable Cloud。

## 已验证

- api.ipify.org 与 checkip.amazonaws.com 两次直连查询均返回公网出口 `38.207.136.152`。命令带 `--noproxy '*'`，但系统 VPN/透明路由仍可能影响出口。
- 现有本地接入文档与授权恢复脚本记录来源限制 `223.104.40.122/32`。出口与记录不同；服务器当前授权文件尚未读到。
- 116.62.83.85:22 TCP 与 SSH 握手成功，非简单端口不通。
- 实际服务为 OpenSSH_for_Windows_9.5；主机指纹 `SHA256:EyDEb0EjK1S0ADFFTi6IlnvAAPAZC/JmenrPSJY9bqw` 与固定 known_hosts 匹配。
- 客户端正常提交 ED25519 密钥，指纹 `SHA256:BZETgKPU/AOTZVRpBHdIal5FfExrZ/fXxB/f7lbH3Eg`；被服务器拒绝。现有 .pub 内容与恢复脚本中的公钥一致。
- 上轮公网 /login HTTP 200 且 TLS 校验通过；这不能证明后端模型、备份或资源容量正常。
- 本轮未找到 PATH 中的 aliyun/acs CLI、常见阿里云配置目录或相关命名环境变量，也没有可用的阿里云连接器。不能证明整台电脑不存在任何其它管理工具。

## 当前判断与反例

### 根因已获服务器日志确认

用户提供的 2026-10-23 10:29:38 +08:00 云助手输出包含：`Authentication tried for administrator with correct key but not from a permitted host (host=117.136.0.100, ip=117.136.0.100, required=38.207.136.152/32)`。之前 required=223.104.40.122/32 的两次失败同样来自117.136.0.100。故本次拒绝的直接原因已确认为该公钥的from来源限制，而非密钥错误、端口不通或主机指纹变化。

授权文件只有一条匹配公钥，Owner为BUILTIN\Administrators，ACL仅SYSTEM和Administrators完全控制；sshd为Running。HTTP出口38.207.136.152不能代表这条SSH的出口。恢复脚本现已更新为仅允许将38.207.136.152/32改为117.136.0.100/32，其它保护与备份保持不变，等待云助手应用后验证登录。

该附件在SSH_AUTH_CONFIG部分包含大量Get-Content附加的PowerShell Provider元数据，后续主机盘点未出现在收到的文件中。已将配置文件读取改为IO.File.ReadAllLines，避免序列化附加属性；不能把缺失的资源信息视为已检查。

### 2026-10-23 后续实测

用户已通过云助手执行恢复脚本，输出确认原来源 223.104.40.122/32 改为 38.207.136.152/32，sshd Running，备份为 `C:\ProgramData\ssh\administrators_authorized_keys.20261023-102353-eb71b57e5e8941caadbc07e24fdfbebc.bak`。随后严格指纹 SSH 重试仍然 Permission denied，因此不能将 IP 修改视为恢复成功。

本机 Find-NetRoute 实测到 116.62.83.85 的接口为 NexGen（Meta Tunnel），本地198.18.0.1、下一跳198.18.0.2。api.ipify.org 仍返回38.207.136.152；另一个出口探测TLS失败，未关闭证书校验。系统隧道可能对ECS与IP查询服务分流，必须以服务器SSH日志看到的来源为准。也需检查实际授权行、ACL和sshd认证配置。

新增 `scripts/diagnose-hangzhou-access-and-host.ps1`，将SSH日志/配置/ACL与主机只读盘点合并，显式输出JSON避免上次混合PowerShell对象导致字段隐藏。不改授权、不重启服务、不输出私钥或应用环境变量。等待云助手结果后再决定最小修复。

来源 IP 限制不匹配是强嫌疑，但尚未最终证实：公网 HTTPS 探测与 SSH 的路由可能不同，服务器公钥行也可能已变化，或存在账户/ACL/sshd策略问题。须取得服务器授权行/SSH日志，或最小修复后成功登录，才能确认原因。禁止把本地历史文档当作实时服务器状态。

## 已准备的最小恢复

`scripts/restore-hangzhou-ssh-source.ps1` 供用户通过阿里云云助手在该 ECS 上执行，默认应用修复：

1. 核对服务器固定主机指纹。
2. 要求恰好一条匹配公钥且当前来源仍为上述旧 /32；否则停止，不覆盖未知配置。
3. 保留其它密钥和 no-agent-forwarding/no-port-forwarding/no-X11-forwarding/no-pty 限制。
4. 创建同目录备份，通过文件替换保留 ACL；仅将该行 from 改为 `38.207.136.152/32`。
5. 不修改安全组、防火墙、sshd 服务、Caddy、Stable Cloud 任务/数据/配置。

备份路径由脚本输出。回退须在云助手中确认原文件此后没有其他更改，再恢复该密钥原来源；不能用旧备份覆盖别人新加的授权。公网出口再次改变时需重新核验，脚本不是动态放宽来源工具。

`scripts/inspect-hangzhou-bi-host.ps1` 是恢复后用的只读检查：系统/CPU/内存/磁盘、监听端口、相关服务/组件、Stable Cloud 任务、Caddy 配置位置及站点标签；不读取密钥、环境配置或业务库。

验证：恢复脚本和检查脚本 PowerShell 语法解析 PASS。服务器侧执行、SSH 恢复、主机盘点均 **待执行**。没有把语法检查当作恢复成功。

## BI 隔离方案需要的实证

目前仅历史记录指向 Windows Server 2022、C:\stable-cloud、Caddy 80/443、网关18880；未掌握实时资源、容器/虚拟化能力及其它服务。不能直接套用本地 Linux Compose，也不能安装 Hyper-V/重启服务器来试错。

连接恢复后再确定方案：独立目录和服务账户、独立数据库/凭据/网络边界、独立 BI 域名或路由、资源配额和备份目标。若共机，须先验证其隔离能力与资源余量，并明确共机故障影响；不占用现有18880，不覆盖现有Caddy配置。新增Linux实例是另一个待评估选项，涉及费用，当前未创建或授权购买。

下一步：用户在云助手运行最小恢复脚本并反馈输出 → 严格指纹 SSH 重试 → 无害命令证明身份与访问 → 只读主机盘点 → 给出基于实际主机条件的 BI 部署方案，随后才讨论执行部署。
