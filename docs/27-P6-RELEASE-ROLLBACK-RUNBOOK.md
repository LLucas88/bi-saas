# P6 发布与回滚手册（尚未执行生产发布）

本手册要求 [上线阻塞表](26-P6-RELEASE-BLOCKERS.md) 关闭相关门槛后，由明确批准的发布操作执行。
本轮没有执行下面的生产命令，没有修改已有 Stable Cloud 或 Linux Caddy 项目。

## 1. 发布包必须可追溯

保存源码 revision、Python/Web/Caddy 镜像 digest、依赖锁文件、测试结果、扫描结果、签名、
OpenAPI 合约、迁移目标版本（当前 v3014）、备份恢复证据和审批记录。
当前仓库文件尚未形成可审查的已提交发行版，不能把本地 latest 测试标签当作生产发布包。
生产与预发使用不同数据库、Redis、OIDC Client、密钥与存储；只读源也必须明确授权。

## 2. 预检和独立预发

1. 使用 Secret Manager 在保护目录注入配置；不得执行会把密钥展开到日志的 `docker compose config`。
2. 执行 `python scripts/check-production-config.py`，再执行
   `docker compose --env-file <protected-env> -p <approved-project> -f infra/compose/compose.production.yaml config --quiet`。
   两项通过只表示配置形状和 Compose 可解析，不能替代真实连通/身份/备份验收。
3. 在独立预发数据库运行角色初始化和迁移；检查普通 runtime 角色、FORCE RLS、租户负向测试。
4. 验证 PG/Redis TLS、ACL、双 OIDC Client、平台 MFA、租户/品牌/门店越权、导出下载撤权、
   告警投递、备份恢复、容量与混合负载。用生产同类组件，不依赖本地测试凭据。
5. 比对端口与挂载目录，确保不与现有项目碰撞。挂载源目录必须预先存在、UID/权限正确，
   API 对导出目录 RO、Worker RW。对象存储门槛未完成时不得以本地文件挂载替代正式验收。

## 3. 迁移和流量切换

- 变更前保存现有边缘配置、镜像 digest 与恢复点；备份成功还必须有恢复验证。
- 迁移是独立 one-shot 作业，不能随每个应用副本重复竞争执行。
- 只有在独立目标项目上执行批准的 `run --rm migrate`、应用 `up -d` 与健康/负向验证。
- 新旧应用互不覆盖；验证通过后才进行明确批准的入口变更。不得对既有 Caddy 直接覆盖文件。
- 对私网 18080 做入口来源限制；18443/19443 的证书与平台 ACL 应在真实网络上验收。
- 监控失败率、延迟、同步新鲜度、队列与授权拒绝，按已批准窗口决定继续或回退。

## 4. 回滚的可执行前提

后续已增加只操作临时 PG 的 `scripts/verify-p6-rollback.py` 及手动 CI；真实 v3014
前后镜像健康/RLS 读取兼容通过，旧 v3013 仍被拒绝。命令与边界见
[浏览器与回滚门槛](28-P6-BROWSER-ROLLBACK-GATES.md)。下表保留前一轮历史结果。
后续行为矩阵、双格式导出及运行命令见 [有数据与旧镜像验收](29-P6-DATA-BROWSER-ROLLBACK.md)，
以其中实际结果为准；健康探针通过本身不足以证明写入兼容。

**本轮实际验证：**

| 本地镜像 | 临时 PG v3014 数据库的健康检查 | 结论 |
|---|---|---|
| `bi-p6-monitor-runtime` | PASS | 当前版本可识别当前 schema |
| `bi-p6-audit-tests`（旧 API 代码） | `MIGRATION_NOT_READY` | 不能作为 v3014 的直接回滚目标 |

以上是在隔离 PostgreSQL 上执行 `core.health.check_database()` 得到，不是上线切流演练。
旧镜像仅用作兼容性反例，不应出现在生产发布列表。

可回滚候选必须在迁移后的隔离库通过健康检查、查询/授权/写入/同步/导出测试。
只在证明 schema 向后兼容时，把目标应用镜像切回已批准 digest；保留数据库状态和所有卷。
不得为了让旧镜像变绿而删除 Alembic 版本、放宽健康检查或撤销 RLS。

若不存在兼容的旧镜像：停止切流；优先前进修复。灾难恢复应恢复到独立新库，核验角色、RLS、
checkpoint、指标版本、路由映射与导出权限后，由明确授权的过程切换。
绝不把旧快照直接覆盖当前生产库来试错，也不以 `down -v` 实现回滚。

## 5. 当前不能自动执行的事项

实际目标项目、生产凭据、正式镜像 digest、受信任 TLS、生产 OIDC/MFA、
跨主机网络 ACL、PITR、对象存储与兼容回滚镜像尚未验收。
因此不提供会直接操作现有服务的自动发布/回滚脚本；待这些输入具备后再在独立预发演练。
