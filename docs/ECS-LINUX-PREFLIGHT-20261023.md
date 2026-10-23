# Linux ECS 只读预检

2026-10-23 14:53 起，北京时间。通过本机已配置 Workbench CLI 实测；未修改云端服务或配置，未读取或输出凭据。

## 已验证

- 实例：i-bp1et31v0kx8yi7kdptt，cn-hangzhou。
- 主机名：iZbp1et31v0kx8yi7kdpttZ；Workbench远端身份root。
- 系统：Alibaba Cloud Linux 3.2104 U13.4，x86_64。
- 2逻辑CPU；内存3563 MiB，可用3147 MiB；无swap。这是瞬时快照，不是容量压测。
- 根盘ext4，40G，剩余33G。
- Docker Engine 26.1.3运行中，Compose v2.27.0；镜像、容器、卷、构建缓存均为空。
- TCP监听仅看到22；这不能证明云安全组已开放80/443，也不能排除其它协议服务。
- 内网地址172.27.81.56/20；时区Asia/Shanghai，NTPSynchronized=yes。
- 系统盘点与后续容器复核远端退出0，stderr为空。中间一次组合请求CLI非零，未取得可用错误详情，未计为通过；简化命令后成功复核Docker与Compose。

## 判断和未验收项

该主机与Stable Cloud的Windows ECS分离，已有Linux容器运行环境，可作为BI部署候选。此结论不代表生产容量、安全基线或P2云端验收通过。

下一步使用独立Compose项目、持久卷、服务身份与凭据；PG/Redis不发布公网端口，Windows采集器只走HTTPS。生产配置不得复用测试密码和tmpfs数据库。需核验镜像来源及运行时维护状态，制定内存/并发/日志限额，避免在此小规格主机上同时进行重型构建。

尚待确认：BI域名、公网入口和安全组、证书、备份目的地与恢复演练、生产Secret引用、真实PG迁移和租户隔离测试、Windows到HTTPS端到端上传。未拉镜像、未创建容器、未安装软件；本轮未操作Stable Cloud主机。
