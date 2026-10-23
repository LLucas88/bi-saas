# P6 有数据浏览器与旧镜像行为兼容验收

日期：2026-10-23（北京时间）。本轮只操作唯一命名的临时 Compose 项目。
没有修改、重启既有本地或云端服务，没有执行生产迁移或切流。

## 验收链路与边界

独立 PostgreSQL/MySQL 源使用合成订单，TLS 校验证书和主机 IP，连接器使用仅允许列 SELECT 的账号。
测试辅助容器用源库管理员生成 fixture 和修改源记录；**不直接写 BI 事实表**。
初始和增量任务经受限 connector 身份写 durable run，再经 Redis 交给实际 Celery Sync Worker。
为避免调度竞态，fixture 把自动到期时间移至未来，并显式投递 durable run；
Scheduler 进程参与启动/健康检查，但本轮不把它计为自动定时触发验收。

每个源引擎都执行：

1. 真实 Keycloak 登录，通过 HTTP 创建/发布受控金额指标和看板，并编辑看板。
2. 核对原始源 SQL 与 BI 事实，再验证浏览器 KPI、趋势 API、可见 ECharts 画布和新鲜度。
3. 修改已有订单金额并插入新订单；同步后 checkpoint、data_as_of 必须推进。
4. 再同步一次相同源数据；事实行数、金额和 cursor 不变，禁止重复计数。
5. 浏览器重新读取已保存看板，显示更新后的金额；金额只用 `source.net_amount_sum`，保留 CNY。
6. 真实 Export Worker 分别生成 CSV/XLSX；下载后解析内容，核对唯一数据行和精确源金额。
7. 验证错租户看板/文件 404、外租户门店过滤 403、撤销导出权限后创建与下载 403。
8. 第二个真实 OIDC 用户有 PG 测试租户成员资格、无 MySQL 测试租户资格，分别验证 200/403。

主 CI 必须运行此有数据流程，不允许退回“无指标空状态也成功”。
`release_evidence.py` 要求两个引擎的全部验收字段为 true，缺失或失败即阻断。
未使用 Mock API、浏览器路由替换或假同步结果。

回滚时先用当前镜像完成上述链路，再保留同一个临时数据库、源数据、会话和导出卷，
仅把 API、平台 API、Scheduler、Sync Worker、Export Worker 换成实际旧镜像。
旧镜像必须继续完成写入、增量/重放、浏览器读取及两种导出格式和撤权检查。
旧应用的 core/apps 不挂载当前源码；fixture 辅助容器不是被测旧应用。
Web 镜像固定不变：这是后端/Worker 回滚兼容测试，不是旧 Web 发行版兼容证明。

仍先执行健康/RLS 读取探针；已知 v3013 镜像不能接受 v3014，必须拒绝，不能降级数据库或放宽检查。
这些结果不代表生产网络/TLS、云上切流、跨版本所有业务操作或生产容量已通过。

## 本轮真实故障及修复

- 新门槛先出现 6 failed，新增导出精确内容/双格式门槛再出现 2 failed，然后实现。
- Docker 无地址配置网络的 IPAM Config 为 null，已兼容读取。
- 临时 source 网段与 Docker 自动分配的 172.x 网段创建竞态导致启动失败；改为检查现有网络后选择
  独立 10.253.x.0/24，不删除/改动任何原网络。若没有可用网段则失败。
- 真实新导出卷 root 所有，UID10001 Worker 不可写，导出确实 failed。
  初始化仅针对 `bi-p6-browser-<随机值>_exports`，先校验卷名和两个项目标签，再设置测试目录所有权；
  API 只读挂载，Worker 可写。自动审批最初因潜在既有卷风险拒绝补丁；经只读归属证据、显式唯一命名
  和运行时校验收窄后重新执行。未修改开发持久导出卷。
- Windows GBK 输出掩盖子进程失败诊断；验收日志固定 UTF-8，行为子进程输出实时传递。
- 撤权检查结束后只恢复该测试角色权限，防止下一个引擎的错对象 404 验收被前一个撤权 403 干扰。
- 真实 OIDC 查看者访问指标目录返回 403：fixture 只有 `dashboard.read`，缺少 `metric.read`。
  按实际接口权限为合成查看者增加只读指标目录权限；未放宽服务端授权。
- 临时 Keycloak 冷启动约两分钟，原就绪等待不足；隔离 runner 使用 180 次就绪检查，
  仍要求发现端点返回 200。默认本地 setup 行为不变。

## 运行方式

下面是本轮使用的已有本地测试镜像，不是生产发布标签。

```powershell
.venv\Scripts\python.exe -m pytest tests/test_p6_data_gate.py tests/test_p6_release_gates.py tests/test_p6_preflight.py tests/test_p6_allowlist.py tests/test_p6_production_profile.py -q
$env:PLAYWRIGHT_EXECUTABLE_PATH='C:/Program Files/Google/Chrome/Application/chrome.exe'
.venv\Scripts\python.exe scripts/verify-p6-rollback.py --current-image bi-p6-gates-runtime --previous-image bi-p6-monitor-runtime --web-image bi-p6-gates-web --test-image bi-p6-gates-security-tests --report .local/p6-behavior-rollback.json
# 负向：必须退出 1，报告 MIGRATION_NOT_READY，不运行旧版本写入：
.venv\Scripts\python.exe scripts/verify-p6-rollback.py --current-image bi-p6-gates-runtime --previous-image bi-p6-audit-tests --web-image bi-p6-gates-web --test-image bi-p6-gates-security-tests --report .local/p6-behavior-incompatible.json
```

单独运行当前版本有数据浏览器：`verify-p6-browser.py --python-image ... --web-image ... --test-image ...`。
在 CI 构建当前 runtime/Web/test 镜像后执行；手动回滚 workflow 要求 current/previous/web 三个不可变
registry digest，安装浏览器并构建隔离 fixture 镜像。远端工作流尚未运行。

## 修改范围

- `scripts/verify-p6-browser.py`、`verify-p6-rollback.py`：独立数据场景、镜像切换与失败报告。
- `scripts/p6-data-browser.cjs`：真实浏览器、HTTP 写入、隔离及导出内容验收。
- `scripts/release_evidence.py`、`check-release-export.py`：证据完整性、CSV/XLSX 精确解析。
- `tests/release/scenario.py`：合成源、受控任务投递、checkpoint/幂等核验和测试权限故障注入。
- `tests/sources/bootstrap.py`：可注入独立测试 IP，默认原 fixture IP 保持。
- `scripts/setup-keycloak.py`：隔离环境可配置就绪等待次数。
- `tests/test_p6_data_gate.py`、`tests/test_p6_release_gates.py`、两份 CI workflow、测试镜像 Dockerfile、文档索引。

没有生产业务逻辑、授权策略、数据库迁移或指标口径变更。

## 实际结果

- 本地专项：43 passed；全仓 Ruff、TypeScript、Prettier、静态规格检查通过。
- v3013 负向：实际镜像 `3fca1dd8bcdd…` 被拒绝，退出 1，迁移版本前后仍为 v3014。
- 完整正向：退出 0，`status=PASS`、`reason=COMPATIBLE`；实际临时项目
  `bi-p6-browser-a4fdc649e803`，2026-10-23 执行完成。

| 阶段 | 源引擎 | 浏览器金额 CNY | 事实行数 | data_as_of | 结果 |
|---|---|---|---|---|---|
| 当前镜像 | PostgreSQL | 17.34 → 34.34 | 2 → 3 | 01-01 → 01-02（2026 UTC） | PASS |
| 当前镜像 | MySQL | 17.34 → 34.34 | 2 → 3 | 同上 | PASS |
| 旧 v3014 镜像 | PostgreSQL | 34.34 → 51.34 | 3 → 4 | 01-02 → 01-03（2026 UTC） | PASS |
| 旧 v3014 镜像 | MySQL | 34.34 → 51.34 | 3 → 4 | 同上 | PASS |

四个组合全部验证：看板创建/编辑/发布、精确源金额、浏览器数值与图表画布、健康新鲜度、
checkpoint 推进、重复投递不重复计数、CSV/XLSX 精确内容、跨租户拒绝、撤权后创建与下载拒绝。
两个阶段的第二个真实 OIDC 用户均通过有成员资格 200 / 无成员资格 403 检查。
临时数据库只读统计：10 次同步 succeeded、8 次导出 succeeded；迁移前后均 v3014。
健康探针还验证了无 tenant context 不可见、A/B RLS 隔离和事务结束 context 不泄漏。

实际镜像：
- 当前：`sha256:2f454a6d030bce8b08eb23f243ba3ce6b7c6dbbfcb50c616815c2845bbf04618`
- 旧 v3014：`sha256:efa3cb44739465be594a3e14c5e00e748ed410e3de6af53e6219e0610ae085b3`
- 固定 Web：`sha256:67042a5f9e3d666d2d39954642d6451e9fbec02180333ad70f2c2a3e1dd58673`

机器证据：`.local/p6-behavior-rollback.json`、`.local/p6-behavior-rollback.behavior.json`，
负向 `.local/p6-behavior-incompatible.json`。这些报告不含账号密码；临时凭据随环境删除。
结束后通过 Docker 只读清单核验：`bi-p6-browser-*`、`bi-p6-rollback-*` 容器、网络、卷均无残留。

SKIP：远端 GitHub Actions 实际执行、旧 Web 版本、自动定时触发、生产身份 MFA/TLS/网络、
对象存储、PITR、镜像签名扫描、生产负载和切流。本轮没有运行全量历史回归，
不把之前的 231 passed 等历史数字计入当前结果。生产依赖阻塞继续按 docs/26 跟踪。
