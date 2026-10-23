# P6 镜像发布、扫描、签名及远端回滚

日期：2026-10-23。用户已确认私有 GHCR、最小权限、公开签名元数据及旧镜像原样导入。
本轮实际远端验证已完成：候选发布/签名及行为兼容通过，漏洞门槛阻断生产批准。
既有完整 CI 成功记录见 docs/31；它不构成本轮供应链验收证据。

## 本轮开始时核实

- `LLucas88/bi-saas` 私有；默认分支 `codex/p6-ci-validation`。
- 仓库 workflow 默认权限为 read，不允许审批 PR；本轮没有调整默认权限。
- 当前回滚 workflow 只有 contents:read，未配置私有 registry 登录、签名验证或漏洞门槛。
- 宿主未发现 Trivy/Cosign 可执行命令。
- 本地旧 v3014 原镜像仍存在：
  `sha256:efa3cb44739465be594a3e14c5e00e748ed410e3de6af53e6219e0610ae085b3`。
- 旧 v3013 反例仍存在：
  `sha256:3fca1dd8bcdd850256ad07f8fd5b17e8ca4ce9766551d241bab2e3912ceaefb3`。
- 旧镜像没有可用于追溯源码的 Labels。导入签名只能证明导入者和所导入摘要，
  不能宣称它由当前仓库的受控构建流程产生。

## 已确认配置

1. 推荐私有 GHCR 包 `ghcr.io/llucas88/bi-saas-runtime`、`ghcr.io/llucas88/bi-saas-web`。
   发布 job: contents:read + packages:write；回滚 job: contents:read + packages:read。
   使用 GitHub 临时 GITHUB_TOKEN，不要求用户在聊天提供长期 PAT。
   初次创建后需核验包保持私有，并授予本仓库 Actions 访问权限；仓库默认只读不变。
2. 推荐 Cosign/GitHub OIDC 无密钥签名；仅签名 job 有 id-token:write。
   Sigstore 公共透明日志会公开签名身份/摘要等元数据，即使镜像私有；需用户接受。
   如改为私有 KMS/服务，提供服务/区域、key 标识和 CI 访问方式，不提供密钥内容。
3. 旧 v3014 候选建议原样导入，仅用于隔离回滚验收，并记录本地 image ID、
   归档校验值、registry digest 与导入身份。不得替换成当前构建后冒称旧版。
   若提供既有发行版，则使用实际 registry digest 和来源证据。

## 拟实施门槛

- 手动发布、固定代码提交；先失败测试再实现。仅对已通过 CI 的提交构建发布候选。
- 每个镜像生成 SBOM、漏洞报告；HIGH/CRITICAL 默认阻断，不静默忽略未修复漏洞。
  扫描失败/数据库不可用不是 PASS；旧镜像有漏洞也不得宣称生产可回滚。
- digest 绑定签名与扫描证据；验签固定预期 OIDC issuer、仓库/workflow/ref 身份。
  拒绝错身份、未签名、错误摘要及不完整扫描证据，禁止任意输入扩大信任范围。
- 在独立远端 runner 验证实际 current/previous/Web digest，使用新建 PG/Redis/源库；
  不降级数据库，不放宽健康/RLS，不部署或修改已有服务。
- 旧镜像的当前漏洞状态、签名可信性和应用兼容性分别报告；任一门槛失败不得称为发布成功。

## 操作与证据

- `image-candidates.yml` 只允许手动运行，source_sha 必须有成功的 P0-P6 CI。
  current/web 从该提交构建；previous/incompatible 从归档原样加载，不改 Labels。
- 工具固定为 Trivy v0.76.1、Cosign v3.1.4，下载后先核验固定 SHA256。
- 镜像只使用 `candidate-<run>-<role>` 标签；实际验签和回滚使用不可变 digest。
  候选可以被隔离保存和签名，但 HIGH/CRITICAL/UNKNOWN（含未修复）使最终发布门槛失败。
- 构建 job 无 OIDC 权限；签名 job 才有 id-token:write。
  回滚只有 packages:read，固定 issuer 与 workflow/ref 身份，验证来源 annotation。
- 每个候选附 JSON 漏洞报告和 CycloneDX SBOM；上传 artifact 保留失败证据。
  兼容性可在独立 runner 上诊断，但漏洞门槛不通过不得称生产回滚获准。
- 归档：私有仓库 `p6-image-import-20261023` 预发布附件（非生产发行版），
  `old-images.tar.gz` 90,585,724 bytes；SHA256
  `6a2a36e3b3c05686c8bb12203ec6c4a95a92cc8cfdaaa499edcce811bad02c00`。
- 原始 Desktop/containerd manifest digest 如上；Linux runner classic Docker 使用 config ID：
  v3014 `sha256:6c04fae3bad769232ab9fcc113e86da096b37af870c1f03bd062b64ba0dbcdc8`；
  v3013 `sha256:257136e7d35763ef0f1fc393db28f14a40714f983bacf87332674b09242cf5f1`。
  两者从同一原始归档独立计算确认；转换不修改 config/layers，不伪造源码来源。
- TDD：最初 9 项失败（缺实现），新增拒绝原因用例也先失败；实现后供应链 10 项、
  既有发布门槛 9 项共 **19 passed**，相关 Ruff 通过。
- 首次远端 run `39954109318`：草稿不被只读令牌发现；改为私有预发布附件后重试，
  暴露 config/manifest ID 差异。保留失败记录，修复后新 run `39954485525`。

## 后续重复运行

### 2026-10-23 已取得的供应链结果

- [实际发布/签名运行 39954485525](https://github.com/LLucas88/bi-saas/actions/runs/39954485525)：
  candidates job PASS；四份镜像签名、固定身份验签以及错误身份/issuer 拒绝 PASS。
  最终 gate **FAIL**：`HIGH_CRITICAL_OR_UNKNOWN_VULNERABILITIES_BLOCK_RELEASE`，不是签名故障。
- Trivy 检测项按包计数（不是独立 CVE 数）：current/previous/incompatible 各 HIGH 44、UNKNOWN 1
  （合计 9 个独立阻断 CVE）；Web HIGH 11（10 个独立 CVE）；CRITICAL 均 0。
  runtime 阻断来自 Debian 系统包，报告未给修复版本；Web 包括 npm 携带的依赖。
  不使用 ignore-unfixed，不创建忽略清单绕过门槛。
- 私有包 visibility 在 push 后通过 GitHub API 断言为 private；默认 workflow 权限未扩大。
- 已签名 registry digest（完整报告与 SBOM 在该运行的 signed-candidates artifact）：
  - current runtime: `ghcr.io/llucas88/bi-saas-runtime@sha256:129731e561526968281f7ed653ebe19c8ccdd73ae534d92c88a14beb2e9ce652`
  - Web: `ghcr.io/llucas88/bi-saas-web@sha256:5660129b32390bd5e16ae323cc37cf7c127590a0ebf8cca4374eb5fd3696614a`
  - 原 v3014: `ghcr.io/llucas88/bi-saas-runtime@sha256:70d324b32d4cecadf9751c4ffd3fe170e9620e2ca8783a11f3a88ecff1fc9d73`
  - 原 v3013: `ghcr.io/llucas88/bi-saas-runtime@sha256:a8e3b8b6127c9cefc8f6b9bf2526326a6ea8744d6c899c8d2906abd0313a46af`
- [远端回滚 39955106104](https://github.com/LLucas88/bi-saas/actions/runs/39955106104)：
  四个私有 digest 重新验签、拉取、扫描，原 config ID 核验通过。
  **compatibility PASS / negative_control PASS / security_clean false / production_approved false**。
  - current 两种源 `17.34 → 34.34`，切换原 v3014 后继续 `34.34 → 51.34`。
  - 真实 OIDC、健康/RLS、发布写入、Worker 同步/checkpoint、幂等重放、浏览器数值/新鲜度、
    CSV/XLSX 导出下载、撤权拒绝及跨租户拒绝全部通过。
  - v3013 返回 `MIGRATION_NOT_READY`，无行为运行；前后 schema 均为 v3014，未降级。
  - job 最终 **FAIL** 的原因为 `VULNERABILITIES_BLOCK_PRODUCTION_ROLLBACK`；
    不把兼容性通过冒称安全发布通过。真实报告在 rollback-compatibility-evidence artifact。
- [最新代码完整 CI 39954482438](https://github.com/LLucas88/bi-saas/actions/runs/39954482438) **SUCCESS**，
  提交 `39f5c18`。宿主测试分组 30、7、17 passed；容器 266 passed、10 skipped、1 warning。
  分组有重复，不相加为唯一测试数。9 项宿主浏览器门槛在 Python 容器跳过但已于宿主执行，
  1 项真实经营文件测试显式跳过（CI 只验证合成样本）。
  Lint/类型/格式/前端构建通过；PG17 migration/RLS、恢复34表/182租户、12项真实 Caddy 路由、
  实际 OIDC/MFA、双源更新到看板 `17.34 → 34.34`、导出及会话隔离通过。
- 本地 `check_spec.py` PASS；已跟踪 Python 全量 Ruff PASS。
  整个工作区 Ruff 另发现未跟踪 `tests/integration/test_crm_dashboard.py` E402（其他任务文件），未改动或提交。

先运行 `image-candidates.yml`，填写已通过完整 CI 的 source_sha、私有导入预发布 tag 和上述归档 SHA。
从 signed-candidates/manifest.json 获取四个角色的 digest，再调用 `rollback-compatibility.yml`。
禁止将签名成功或兼容性 PASS 单独解释为可上线；最终漏洞门槛及生产预检必须同时通过。

## 仍需生产配置

本次 CI 不需要长期 PAT 或用户在聊天发送密钥。生产服务器拉取私有 GHCR 的只读身份尚需配置，
不复用短期 CI token。生产 PG/Redis、OIDC/MFA、对象存储、Secret Manager、TLS/平台网络限制、
告警接收和托管备份/PITR 仍需就绪并做实际验收；本轮不部署、不修改已有服务。

## 修改范围与下一步

本轮修改：`.github/workflows/image-candidates.yml`、`.github/workflows/rollback-compatibility.yml`、
`scripts/install-supply-tools.py`、`scripts/supply_chain.py`、`tests/test_supply_chain.py`、
`infra/python.Dockerfile`（仅测试阶段复制校验脚本）及本文。
业务模型、数据库 schema、应用权限架构不变；本机未启动服务，未调用云部署工具。
工作区既有及并行身份服务改动保留，未纳入提交。

下一步应先处置当前 runtime 基础系统包与 Web 镜像携带的 npm 依赖漏洞，重新构建并全量验收；
原 v3014 不可通过修改后仍冒称原件，应另选受支持、安全的旧版本候选完成相同验收。
生产依赖配置就绪后，再单独开展生产网络、备份/PITR 和发布切换验收。

## 官方依据链接

- https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry
- https://docs.sigstore.dev/cosign/signing/overview/
- https://docs.sigstore.dev/quickstart/verification-cheat-sheet/
- https://trivy.dev/docs/latest/configuration/filtering/
