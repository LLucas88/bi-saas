# P6 镜像漏洞修复验收（2026-10-23 至 26，北京时间）

## 目标与边界

用户要求分析实际扫描报告，修复后重跑完整 CI、扫描、签名和远端回滚，不忽略漏洞、不放宽门槛。
用户明确同意另建“v3014 安全修复候选”，保留原 v3014/v3013 镜像和既有证据，禁止部署/改动已有服务。
前次证据见 docs/32-P6-IMAGE-SUPPLY-CHAIN.md。

## 诊断及修复

- 前次 current/v3014/v3013 各 44 HIGH、1 UNKNOWN 均位于 Debian 系统包，Python 依赖没有 HIGH。
- Web 11 HIGH 全位于 `/usr/local/lib/node_modules/npm/` 下，而非 standalone 应用依赖。
- Python 基础改为 `python:3.12-alpine@sha256:b658b05ce9c4eb97ec6fc19424818a1f31993659c2b505a532f470e83807815d`。
- Node 构建与运行基础固定为 `node:22-alpine@sha256:fe4f6d74e20370acb04ad889077d14d0f64a9c8ea6a42bc60cddf1e844699914`；
  仅运行层移除无需运行的 npm/yarn 工具及其依赖，构建层正常 npm ci。
- 新 `infra/repaired-v3014.Dockerfile` 复用新 runtime，但完整应用目录来自原镜像。
  比较原依赖合同并验证原/修复目录 SHA256 一致，不修改 schema 或业务逻辑。
- 本地实际应用目录哈希均为 `f3ae67ff9ad070ea9d4d1f8aaa4e54997e16ca685083d2f3c4febe853d349ead`。
  原件 image ID/config digest/归档及旧签名仍保留；修复候选标注 `security-rebuild-of-original-v3014`。

## 前序测试与修复过程

- 新增应用目录不匹配拒绝与缺扫描/签名拒绝测试：先 2 failed / 10 passed，再实现。
- 本地相关测试 21 passed，Ruff PASS；新版 runtime 与 v3014 修复候选实际构建成功，依赖合同一致。
- 本地 Trivy 漏洞库下载过慢，停止本轮临时容器；该次扫描 **未完成**，不计 PASS。
  原计划转由 GitHub 独立 runner 使用真实漏洞库重新扫描，不启用 skip-db-update。
- 以下保留前序失败和修复过程；最终结果见2026-10-26验收记录。
- 首轮远端 CI `39980610822` 在有数据的独立浏览器项目中因 scheduler/worker 心跳不健康失败；
  保留失败，未放宽健康检查。增加仅异常类型、SQLSTATE、代码位置的临时项目诊断，不输出凭据。
- 本地首轮复现后台探针均通过，但因 Playwright 浏览器可执行文件缺失而停止，不计端到端 PASS。
- 第二轮本地使用同一 Alpine 测试基础和独立无界面 Edge，实际通过双源 `17.34 → 34.34`、
  checkpoint、幂等、浏览器、写入及导出授权。报告 `.local/remediation/local-alpine-browser.json`。
  此证据不替代远端 CI，远端心跳差异继续诊断。
- 远端诊断 `39983525174` 失败时四项后台依赖探针也均 ok，不能据此断言 Alpine 或数据库故障。
  CI 同时保留多套测试栈，资源竞争作为待验证假设；新增顺序测试先失败，再改为完成一套验收后释放
  该 runner 自建环境，然后运行下一套。未延长健康超时或删除验收步骤，相关测试 22 passed。
- 本地官方 GHCR 漏洞库下载重试遇到 unexpected EOF；没有生成有效扫描报告，不计 PASS。

## 完整 CI 实际结果

[39986337944](https://github.com/LLucas88/bi-saas/actions/runs/39986337944) SUCCESS，
固定提交 `f816ba4762b6081a2b39ece608059c677c48c0fc`。
容器 **268 passed、11 skipped、1 warning**；宿主分组 30、7、18 passed（有重复，不相加为唯一数量）。
10 项宿主门槛测试在 Python 容器中跳过但已在宿主执行；1 项真实经营文件验收显式跳过，CI 使用合成数据。
Lint、类型、格式和前端构建通过；PG17 迁移/RLS、恢复34表/182租户、12项 Caddy 路由通过。
真实 OIDC/MFA、会话隔离，以及 PG/MySQL `17.34 → 34.34` 的浏览器、写入、checkpoint、幂等、
CSV/XLSX 导出下载/撤权/越权验证通过。证据：real-data-browser-evidence artifact。

顺序释放前序 runner 测试栈后，原心跳故障未再出现，支持环境竞争假设；日志不足以证明具体 CPU/内存瓶颈。
健康检查、重试、超时均未放宽。不要把该结果推广为生产容量或负载验收。

候选扫描运行：[39988174212](https://github.com/LLucas88/bi-saas/actions/runs/39988174212) 在修复旧版构建时失败：
原 Windows 归档锁文件为 CRLF，GitHub checkout 为 LF。实际读原镜像与 Git blob，raw_equal=false、
仅 CRLF 规范化后 equal=true。依赖比较现仅规范化比较缓冲区中的 CRLF，不改写原文件；
原应用全目录仍执行原始字节哈希一致校验。新增回归测试先失败后通过，版本变化仍拒绝。

该轮实际扫描：Web **零发现**；current runtime HIGH/CRITICAL/UNKNOWN 为0，剩 pip 5 MEDIUM、1 LOW；
原 v3014/v3013 仍各44 HIGH、1 UNKNOWN，没有被忽略。为清理遗留项，pip 升级为26.2，官方 wheel SHA256
`931c303696af6fa3417112103b1cad26890e5a07eccb5b99783700e33f2b8aad`，通过 require-hashes 安装。
来源：https://pypi.org/pypi/pip/26.2.0/json 。应用依赖锁文件和 pyproject 不变。
本地相关测试23 passed，相关 Ruff PASS。该进一步修复的完整CI和扫描结果见下文。

## 2026-10-26 继续验收

完整 CI [39989407631](https://github.com/LLucas88/bi-saas/actions/runs/39989407631) SUCCESS，
提交 `bb24b479e7cfe842c0c8a2d8c2839ebd4b95ffde`：容器269 passed、11 skipped、1 warning；
宿主分组30/7/18 passed。实际浏览器报告双源17.34→34.34、checkpoint、幂等、导出/撤权/跨租户均通过。

镜像运行 [40262707762](https://github.com/LLucas88/bi-saas/actions/runs/40262707762) 最终 FAIL，
current/repaired 各1 CRITICAL、4 HIGH、2 MEDIUM、1 LOW；Web无发现。
原v3014/v3013各44 HIGH、1 UNKNOWN、63 MEDIUM、62 LOW；归档及原registry digest未改变。
远端原/修复应用哈希均为 `f3ae67ff9ad070ea9d4d1f8aaa4e54997e16ca685083d2f3c4febe853d349ead`。

检查官方pip26.2 wheel的`pip/_vendor/vendor.txt`证实阻断项属于pip内置certifi2026.6.17、
msgpack1.1.2、setuptools70.3.0和urllib3 2.7.0；应用certifi本身已是2026.10.19。
参考[certifi官方公告](https://github.com/certifi/python-certifi/security/advisories/GHSA-6q48-6c7w-9gw2)
和[msgpack官方公告](https://github.com/msgpack/msgpack-python/security/advisories/GHSA-6v7p-g79w-8964)。
先在旧运行镜像执行安装器缺失断言，实际失败`RUNTIME_INSTALLER_PRESENT`，再分离`runtime-tools`与`runtime`层：
最终运行层完整卸载pip并移除ensurepip及其bootstrap wheel；构建/测试层仍可安装包。
不是仅删SBOM或漏洞元数据；应用依赖/原应用目录均不变，Docker构建强制断言pip/ensurepip无法导入。
本地门槛测试重新执行23 passed。提交`71584ca`触发新完整CI，结果如下。

最终修复提交 `71584ca9db326dfc37f2f724355e9d6dda5b7e3f` 的完整CI
[40263484372](https://github.com/LLucas88/bi-saas/actions/runs/40263484372) **SUCCESS**。
容器269 passed、11 skipped、1 warning，宿主分组30/7/18 passed（不去重累加）。
本地新建运行镜像实际验证pip/ensurepip不存在，FastAPI/psycopg/PyMySQL/Celery/cryptography可导入。
新的镜像扫描与签名运行
[40264515022](https://github.com/LLucas88/bi-saas/actions/runs/40264515022) **SUCCESS**。
current、web、repaired真实Trivy JSON均无漏洞发现，五个镜像签名验证通过；错误identity与issuer反例
分别因SAN/issuer不匹配拒绝。原v3014/v3013仍各44 HIGH、1 UNKNOWN、63 MEDIUM、62 LOW。
`release_ready=true`仅表示指定三个安全候选通过供应链门槛，不批准生产部署或原件上线。

|角色|仓库|SHA256 registry digest|
|---|---|---|
|current|ghcr.io/llucas88/bi-saas-runtime|f6fae25ed4be0067c5b22883c7bcf94eb1b2005f218b137a52e6b6e04b4918c4|
|web|ghcr.io/llucas88/bi-saas-web|a9a5f81e332095649c62ec83955d5b862c0e19446888b1e8ce549438d17e1edf|
|repaired v3014|ghcr.io/llucas88/bi-saas-runtime|b71585c51de5d321fcb4a89336dab55595e7c564974bbe3c7160cc3d2c18385c|
|原v3014|ghcr.io/llucas88/bi-saas-runtime|70d324b32d4cecadf9751c4ffd3fe170e9620e2ca8783a11f3a88ecff1fc9d73|
|原v3013|ghcr.io/llucas88/bi-saas-runtime|a8e3b8b6127c9cefc8f6b9bf2526326a6ea8744d6c899c8d2906abd0313a46af|

原归档重新计算SHA256仍为`6a2a36e3b3c05686c8bb12203ec6c4a95a92cc8cfdaaa499edcce811bad02c00`。
远端原/修复应用哈希均为`f3ae67ff9ad070ea9d4d1f8aaa4e54997e16ca685083d2f3c4febe853d349ead`。
远端回滚验收
[40264970993](https://github.com/LLucas88/bi-saas/actions/runs/40264970993) **SUCCESS**，使用上表固定摘要。
重新验证五个镜像签名、原件ID及原/修复应用目录哈希，重新扫描current/web/repaired均无漏洞发现。
真实PG/MySQL链路current均17.34→34.34，回滚至修复v3014后均34.34→51.34；
受控发布写入、checkpoint推进、幂等、浏览器数值/新鲜度、CSV/XLSX导出下载、撤权和跨租户拒绝均通过。
数据库schema_before/schema_after均v3014。原v3013返回BLOCKED/MIGRATION_NOT_READY，
符合拒绝反例且没有降级数据库。汇总compatibility=PASS、negative_control=PASS、security_clean=true、
production_approved=false。

本轮完整CI、扫描、签名和远端回滚已完成；没有忽略漏洞、降低HIGH/CRITICAL/UNKNOWN门槛或延长健康超时。
原件仍有漏洞，不能上线；安全修复候选是独立制品，未冒称原件或可追溯旧源码发行版。

## 生产边界

ADR-013 记录基础系统更换和兼容性验证要求。业务架构、权限模型和数据库迁移未改变。
即使候选安全门槛通过，也不代表生产网络、托管服务、业务数据口径或备份/PITR 已验收。

## 修改范围及复核

- 镜像：`infra/python.Dockerfile`、`infra/pip-toolchain.lock`、`infra/repaired-v3014.Dockerfile`、`apps/web/Dockerfile`。
- 验收：`scripts/supply_chain.py`、`scripts/verify_dependency_contract.py`、`scripts/verify-p6-browser.py`、
  `tests/test_supply_chain.py`、`tests/test_p6_release_gates.py`。
- 工作流：`.github/workflows/p0.yml`、`.github/workflows/rollback-compatibility.yml`。
- 说明：本文及`docs/08-ADR.md`。其他既有/并行身份、CRM和运维修改不纳入本轮提交。

本地回归命令：
```powershell
.venv/Scripts/python.exe -m pytest tests/test_supply_chain.py tests/test_p6_release_gates.py -q
```

远端复核：查看上文Actions运行及其`real-data-browser-evidence`、`signed-candidates`、
`rollback-compatibility-evidence`报告。复跑镜像工作流必须提供已通过完整CI的完整source_sha、
导入tag `p6-image-import-20261023`和原归档SHA256；回滚的`previous_image`必须填
`images.repaired.ref`，不能填原件`images.previous.ref`。全部使用不可变digest。

本轮未连接或改动云端服务，没有部署。生产服务器私有镜像只读拉取身份、PG/Redis、OIDC/MFA、
对象存储、Secret Manager、TLS/平台网络限制、告警、托管备份/PITR的最新配置状态未在本轮核查。
下一步应先确认这些依赖及生产预检证据，再另行授权发布切换；隔离验收不构成生产批准。
