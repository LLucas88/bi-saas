# P2：受控源连接与路由

本轮使用用户确认的独立 PostgreSQL/MySQL 容器及合成数据，不接入生产源库，不实现 P3 回填、增量调度、事实 UPSERT、checkpoint 或指标发布。

## 信任边界

平台 API 复用 P1 的独立 OIDC Client、MFA 和服务器会话。`platform_owner`、`data_integrator` 可登记连接；仅 `platform_owner` 可审批启用或删除。撤销平台身份立即失效。数据库操作使用单独 `bi_connector_admin_login`，普通 Tenant API 不持有该凭据或源库配置挂载。

连接创建后默认 disabled。登记表只存 endpoint_ref/secret_ref；地址和秘密由运维在被 Git 忽略的 `.local/sources/` 中维护，通过只读挂载提供给平台 API。配置变更需要重新审批；审批保存配置和精确 schema 指纹，包含精度、长度、可空性、主键。源账户密码轮换不改变配置指纹，但每次连接重新读取秘密、检查账户权限及 TLS。

当前本地 Secret Resolver 是文件实现，不是已接入云 Secret Manager。生产需替换为云秘密管理和固定私网出口，并独立验收。

连接器当前只支持批准的固定 IP 地址，要求 IP 同时在 allowed_ips 中、证书 SAN 包含该 IP。没有 DNS 解析与重绑定窗口；域名端点尚不支持。网络层仍需生产防火墙/私网出口策略；本地测试源网络 `internal: true`，没有宿主端口。源库禁止明文连接。

## 源配置格式

运行 `python scripts/init-env.py` 会保留既有秘密并创建空登记簿。生产或预发配置由获授权运维在本地填写，禁止通过 HTTP 提交 host、port、password 或 SQL。以下为结构说明，地址和列名不是客户业务假设：

```json
{
  "endpoints": {
    "approved-source": {
      "engine": "postgresql",
      "host": "192.0.2.10",
      "port": 5432,
      "database": "approved_database",
      "allowed_ips": ["192.0.2.10"],
      "ca_file": "/run/bi-sources/source-ca.pem",
      "secret_files": {"approved-reader": "/run/bi-sources/reader.json"},
      "relations": {"approved_schema.approved_relation": {
        "source_pk": "integer", "organization_key": "string",
        "store_key": "string", "changed_at": "timestamp"
      }}
    }
  }
}
```

`reader.json` 仅包含 username/password；不要提交 Git，不要在聊天或日志粘贴内容。部署账号需限制目录 ACL。上述 IP 为文档保留地址，不可直接启动业务连接。

真实源接入前需确认：引擎与版本、共享/独立模式、被批准的固定 IP/端口/库/schema/表或视图/列、CA/IP SAN、最小 SELECT 账号、组织和门店稳定键、实际主键、更新时间可靠性、删除语义、体量与只读副本。订单/日汇总粒度、字段含义和业务口径需单独确认。

## 只读与查询限制

- PG：verify-full；拒绝超级用户、CREATEROLE/CREATEDB/BYPASSRLS/REPLICATION、可切换角色成员、数据库 CREATE/TEMP、批准关系写权限或 schema CREATE。测试账号仅获批准列 SELECT。
- MySQL：验证 CA 与服务器身份、禁用 LOCAL INFILE；SHOW GRANTS 仅允许 USAGE 和登记关系内的列级 SELECT，无 GRANT OPTION/角色授权。
- 两个引擎均采用只读事务、3 秒连接/语句超时（MySQL 还限制读写 socket 超时）、每进程最多 2 个源连接、每端点最多约 10 次连接/秒。多副本全局配额未实现，生产负载验收未完成。
- 标识符来自批准关系/列，限制字符后使用引擎引用；值始终参数绑定。组织谓词必须存在。验证最多读取 100 行，属于有界预览，不是完整快照、不证明全量数据质量。
- discovery 只返回批准字段的逻辑类型；缺列或类型变化失败关闭。数据集必须引用真实单列主键。复合主键与无主键视图当前拒绝，需要独立设计后扩展。可靠 updated_at 由元数据显式声明，P2 不证明源系统每次更新都维护时间戳。

## 平台 HTTP API

基路径 `/api/platform/v1/source-connections`，所有写请求仍要求 Origin/CSRF：

| 方法/路径 | 功能 |
|---|---|
| GET /、POST / | 脱敏列表、登记 disabled 连接 |
| PATCH /{id} | 编辑名称与配置引用；清除审批并禁用 |
| POST /{id}/approve、/disable | 核验真实连接/schema 后启用；停用 |
| DELETE /{id} | 仅删除已禁用、无依赖连接；不级联删除租户数据 |
| POST /{id}/discover | 仅发现批准关系/列 |
| GET /{id}/routes、POST /{id}/routes | 维护唯一组织路由和逻辑数据源绑定 |
| POST /{id}/store-mappings | 添加映射；相同映射幂等，冲突隔离并停用已有映射 |
| GET /{id}/datasets?tenant_id=…、POST /{id}/datasets | 数据集元数据列表、创建 |
| PATCH /{id}/datasets/{dataset_id} | 校验元数据后递增版本；相关 pipeline 保持暂停 |
| POST /{id}/datasets/{dataset_id}/validate | 传 tenant_id，服务端从路由确定组织过滤；返回接受/隔离数量和 published=0 |
| GET /{id}/quarantine | 只返回隔离事件 ID、原因码和状态，不返回源原始值 |

生成契约位于 `packages/contracts/`。当前管理入口是 API，未新增平台连接管理可视化页面；P1 登录页保留。商户仅有 `GET /api/v1/tenants/{tenant_id}/data-sources`，需要 data_status.read，仅返回 id/name/status。这里的 status 是配置状态，不是同步成功时间或数据新鲜度。

## 路由、隔离与变更

Alembic v3005–v3008 增加 dedicated 跨表约束、配置审批指纹、数据集 contract 和不可变路由身份。所有租户配置写入仍使用事务局部 tenant context。连接模式/目标租户、组织路由归属、数据源绑定以及门店映射身份不能原位重分配；历史纠错/组织迁移需要未来显式流程，不用直接 UPDATE 覆盖。

读取先绑定已批准组织键，内部逐行复核数据库路由和门店复合外键。行中的 tenant_id 没有授权效力。未知组织、未知/停用门店、冲突映射仅记录摘要哈希/原因码；不写事实或指标。P2 复用平台 `unrouted_source_events` 记录预检隔离，避免伪造 P3 sync_run。原始行不通过 HTTP 返回，因此 masking 元数据当前用于后续处理合同，不代表已经实现 P3 转换器。

验证发现 schema drift 或连接失败时，将物理连接标记 error，关联数据源 error、数据集 disabled、现存 pipeline paused，并记录隔离事件及平台错误审计。这是持久告警记录；邮件/外部通知未接入。恢复必须修复源/config、重新审批，再显式更新数据集版本；不会自动恢复调度。

## 官方依据

- [PostgreSQL libpq 连接与固定 hostaddr](https://www.postgresql.org/docs/17/libpq-connect.html)
- [PostgreSQL TLS 校验](https://www.postgresql.org/docs/17/libpq-ssl.html)
- [PyMySQL TLS、超时与 LOCAL INFILE 参数](https://pymysql.readthedocs.io/en/latest/modules/connections.html)
- [MySQL 8.4 加密连接与 REQUIRE SSL](https://dev.mysql.com/doc/refman/8.4/en/using-encrypted-connections.html)
