# ECS 实测与 BI 隔离建议

2026-10-23 北京时间。本轮服务器操作均为只读，没有安装或部署。

## 实测结果

- SSH 最初重试仍拒绝；随后严格指纹连接成功，返回 iZbiihatk7vnqfZ、izbiihatk7vnqfz\administrator、2026-10-23T10:37:11.1983870+08:00，退出0。后续短命令均成功。最初失败到成功之间的具体时序原因未知。
- 此前服务端日志确认正确公钥因from来源限制被拒绝。HTTP探测出口38.207.136.152与SSH来源117.136.0.100不同，不能用HTTP出口自动更新SSH白名单。
- Windows Server 2022 Datacenter，4逻辑处理器，约16 GB内存；即时可用内存约11.7 GiB；C盘剩余23527714816字节，约21.9 GiB。
- Hyper-V、WSL、Containers功能均为Available（未安装）。HypervisorPresent=true不能证明支持嵌套虚拟化。PATH未找到docker，存在wsl.exe不等于WSL功能可用。
- Stable-Cloud-Gateway、Stable-Cloud-HTTPS任务Running；Backup任务Ready，最近结果0，不代表恢复测试通过。
- Caddy路径C:\stable-cloud\https\caddy.exe，监听80/443及回环2019；Node路径C:\stable-cloud\runtime\node.exe，监听127.0.0.1:18880。
- 排查后HTTPS登录页HTTP=200、TLS_VERIFY=0；未验证付费模型和全部业务。
- 合并盘点脚本语法检查PASS，远端因命令过长执行失败；拆分短命令后盘点成功。已修正本地脚本配置文本的PowerShell附加属性序列化问题。

## 部署建议，尚未执行

优先使用独立Linux ECS或已有独立Linux主机。现有BI测试栈使用Linux容器，而生产Windows主机没有对应运行环境。独立主机可避免BI安装、升级、重启、磁盘增长直接影响Stable主机。

1. BI独立域名、Caddy、证书与HTTPS入口，不修改Stable的Caddy和18880端口。
2. 独立Compose项目、账户、凭据、持久卷和备份目的地。必须另建生产配置；不可使用测试Compose的tmpfs或测试密码。
3. PostgreSQL和Redis仅在BI内部网络，不发布公网数据库端口；Windows仅通过HTTPS发送。
4. 配置资源与日志限额、容量告警，执行备份恢复测试；容量依真实数据量和留存策略评估。
5. 保留RLS/FORCE、受限runtime角色、鉴权、幂等与审计；现有样本仅隔离测试。

共机仅独立文件夹不足以隔离重启、内核、磁盘或资源争用。启用虚拟化需验证嵌套虚拟化及重启要求；改成Windows原生部署需要重新验证数据库、Worker和服务管理兼容性。均未实施，不能宣称共机完全不影响Stable。

## 门禁与下一步

SSH恢复、只读盘点、登录页探测通过。BI云端安装、迁移、安全测试、端到端业务入库未执行；P2云端门禁仍未完成，不推进P3。下一步确定独立Linux目标及BI域名，准备生产配置与回滚方案，完成P2云端验收后继续P3–P5。未创建收费资源。
