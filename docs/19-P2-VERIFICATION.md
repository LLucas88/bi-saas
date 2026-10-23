# P2 实际执行与交付（2026-10-22）

## 范围与结果

用户确认：独立 PG/MySQL 合成源；在 HTTP、真实源连接器、真实 BI PostgreSQL 路由三个边界先失败后实现。P2 实现止于审批、只读预检和隔离，没有 P3 同步、事实写入或 checkpoint。

使用 PostgreSQL **17.11**（BI 与测试源）、MySQL **8.4.13**、本地 Keycloak **26.7.3**。迁移头 v3008，仍为 31 张表、25 张 FORCE RLS 表。源只读账号不是 BI 数据库角色；两种引擎都由数据库自身拒绝写入/DDL/未授权关系和列。

已执行完整回归：**141 passed，0 failed，0 skipped，1 warning，31.99 秒**。唯一警告是既有 Starlette TestClient 使用 httpx 的弃用提示。最终日志：`.local/p2-final-tests.log`。

检查结果：Python Ruff、OpenAPI 导出/TS 类型生成、Web typecheck、Prettier、Docker API/Web 构建通过；本地 Compose 向前迁移后服务健康。静默浏览器真实 Keycloak/MFA、P2 API 会话边界、健康页面与会话网络隔离均通过。运行库已核验 v3008；旧 Atlas 六个容器仍运行，数据卷与旧账号未重置。

| 证据 | 内容 |
|---|---|
| `.local/p2-baseline-tests.log` | 开始前既有测试镜像：110 passed，1 warning |
| `.local/p2-final-tests.log` | 完整 Python/HTTP/真实双源/PG RLS 回归 |
| `.local/p2-final-test-build.log` | 验收测试镜像构建 |
| `.local/p2-final-app-build.log` | 本地 API 与 Next.js 生产构建 |
| `.local/p2-app-up.log` | 迁移及 Compose 健康启动 |
| `.local/p2-browser.log` | 真实 Keycloak 登录、错误 OTP 拒绝/正确 MFA、租户切换、邀请、退出，新增 P2 平台/租户 API 边界 |
| `.local/p2-health-browser.log` | 真实健康页面、五项依赖、拒绝未认证访问、移动布局 |
| `.local/p2-session-network.log` | Worker 到会话 Redis 的网络拒绝、双 API 会话网络隔离 |

HTTP 集成测试使用签名真实的 JWT 与外部 IdP HTTP fixture，未跳过会话/授权逻辑；真实 Keycloak 浏览器验收是独立的现场验证。源库测试实际连接 PG/MySQL，没有以 Mock API 伪装源接入。

## 失败到通过的证据

| 初始问题 | 失败日志 / 修复 |
|---|---|
| dedicated B 可绑定 A | `p2-red-routing.log`；v3005 跨表约束 |
| 连接器不存在 | `p2-red-reader.log`；TLS 白名单只读 reader |
| 平台审批 API 不存在 | `p2-red-http.log`；默认禁用、平台角色与审批 |
| 路由/数据集 API 不存在 | `p2-red-dataset.log`；受控元数据、双源预检 |
| 修改连接模式或无子记录路由可重归属 | `p2-red-reassignment.log`；v3008 不可变归属 |
| 连接编辑/删除不存在 | `p2-red-crud.log`；编辑后重新审批、安全删除 |
| 参数错误回显秘密、缺少商户摘要 | `p2-red-summary.log`；校验错误脱敏、受权摘要 |
| 高权源账号可被连接器使用 | `p2-red-privilege.log`；真实账号权限检查 |
| 无版本恢复流程、非主键列可声明主键 | `p2-red-recovery.log`；实际 PK 核验与版本变更 |
| 冲突映射仅返回 409 未持久隔离 | `p2-red-mapping-conflict.log`；隔离事件并停用映射 |
| PG 源服务器仍接受明文 | `p2-red-tls-enforcement.log`；hostnossl 拒绝规则 |
| discovery 错误未持久停用 | `p2-red-discovery-drift.log`；暂停及告警事务 |
| decimal 精度变化被逻辑类型映射忽略 | `p2-red-schema-precision.log`；精确结构指纹 |

完整回归曾出现 3 个 RLS 行数失败：新测试提交了共享 fixture 的额外记录，影响既有“一行”断言。修复方式是回滚新测试自己的数据，未放宽 RLS 断言。修复后全套通过。MySQL 首次启动健康检查也从 Unix socket 改为 TCP，避免初始化临时服务被误判就绪。

## 测试覆盖

- 所有既有迁移、运行账号最小权限、RLS 缺上下文/A-B-A/跨租户写入、组合外键与 P1 身份/撤销/作用域用例。
- 双源实际 TLS，拒绝错误 CA、错误证书主机名和明文；SELECT 批准列成功；INSERT/UPDATE/永久与临时 DDL、未批准表/列拒绝。
- 任意端点、字段、SQL 片段、空组织范围拒绝；组织值参数化；只发现批准字段。
- shared A/B 真实过滤，内部混合行按 DB 路由重新核验；源行伪造 tenant_id 无效；dedicated B 不能改投 A。
- 未知组织/门店隔离；冲突门店映射停用后，真实 B 源行仍被隔离；预检 published=0，测试租户事实表无新增。
- PG/MySQL 真实改列类型、重命名列、改变 numeric 精度后，数据集暂停、连接 error、隔离告警；恢复需要重新审批与显式版本更新。
- 商户不能创建连接或访问平台凭据；普通摘要仅 id/name/status，按当前 membership/RBAC/RLS 获取；平台 integrator 不能审批，身份撤销立即拒绝。

## 本地启动与验收

必须先进入项目目录，避免此前在用户主目录运行 Compose 的错误：

```powershell
Set-Location 'D:\BI开发'
.venv/Scripts/python.exe scripts/init-env.py
docker compose up --build -d --wait --wait-timeout 240
```

运行环境：商户 `https://localhost:19443/access`，平台 `https://127.0.0.1:19444/access`，健康页 `http://localhost:18080`。已有本地身份数据保持不变；首次环境的 Keycloak 初始化遵循 P1 文档。`.local/sources/registry.json` 默认空，不会擅自接入任何网络数据库。

重新跑完整 P2（与本地应用数据、旧 Atlas 数据隔离）：

```powershell
docker compose -f compose.test.yaml -f compose.sources-test.yaml build tests
docker compose -f compose.test.yaml -f compose.sources-test.yaml run --rm tests
```

要从完全空的测试数据目录重验，在上述命令之前仅清理该测试项目：

```powershell
docker compose -f compose.test.yaml -f compose.sources-test.yaml down -v
```

不要对运行应用执行 `down -v`。测试源无宿主端口，使用内部 `172.30.247.0/24`；若与已有网络冲突，需要同时修改测试 Compose 和 bootstrap 中的固定测试 IP。测试证书运行时生成、有效期 30 天，重新创建测试卷可更新。

本轮验收后已清理 `bi-v3-test` 的一次性容器、网络和凭据卷；V3 应用与旧 Atlas 保持运行。可用上述命令重新创建测试环境。

镜像依赖默认使用官方索引；本机因原有网络问题，构建实测使用 `--build-arg PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple`，保持 TLS 校验，未使用 trusted-host 或禁用验证。

验收顺序：确认迁移 v3008/ready → 重跑 141 项测试 → 静默运行 `node scripts/smoke-p1.cjs`（本机需设置 PLAYWRIGHT_EXECUTABLE_PATH 为 Edge 可执行文件）→ 检查上述日志 → 平台用户经真实 MFA 后访问连接列表，商户访问平台同一路径被拒绝。

## 修改范围、未完成项与下一阶段

新增核心模块 `core/sources/{reader,service,routes,tenant_routes}.py`；新增 v3005–v3008 Alembic；新增 P2 HTTP/源库/路由测试、测试源 bootstrap 和 Compose overlay；更新配置/安全错误响应、OpenAPI 契约、CI、健康说明及文档。

未验收：生产源库、云网络/密钥托管、PG18、负载与多副本全局限流、生产 HTTPS/备份恢复、远程 GitHub Actions。未开发平台源配置可视化页面，当前通过真实平台 API 管理；复合主键/无主键视图数据集拒绝；masking 是元数据合同，原始行不对外返回。

**未进入 P3**：无 scheduler 同步、全量/增量数据搬运、checkpoint、事实 UPSERT、指标与看板。下一阶段需用户发起 P3 后，再确认源更新时间/删除与一致性语义，按失败测试实施可靠同步。现有 Connector 有界预检不能作为完整回填使用。
