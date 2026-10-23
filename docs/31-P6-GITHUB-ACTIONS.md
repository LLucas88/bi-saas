# P6 GitHub Actions 实际运行

日期：2026-10-23。仓库：https://github.com/LLucas88/bi-saas （PRIVATE）。
用户已授权创建私有仓库、推送独立分支和执行 CI；没有授权生产部署。

## 上传边界

- 分支 `codex/p6-ci-validation`。新仓库没有 main，GitHub 将首个分支设为默认分支。
- 初次上传 313 个源码/文档文件；未上传 `.env`、`.local`、legacy 或经营样本。
- 上传前扫描候选文件，与本地长密码/secret/token 值比对，无匹配；未输出凭据内容。
- `.gitignore` 与 `.dockerignore` 增补 integration secrets、DPAPI、XLSX、注册文件排除。
- 测试运行在 GitHub 托管 ubuntu runner；无 SSH、部署或 self-hosted runner 操作。

## 实际失败与修复

1. `a47a546`，run https://github.com/LLucas88/bi-saas/actions/runs/39948574980 ：FAIL。
   依赖、静态检查、单元、OpenAPI 类型一致性、前端构建、测试镜像构建通过；真实 PG 迁移成功。
   测试收集因镜像缺少 `integration/windows-ecs-v4/oidc_metrics.py` 失败，未执行完整集成测试。
   提前失败的清理步骤又因 `.env` 未生成而报错。
2. `a25dd7e`：测试镜像包含集成模块；仅在 `.env` 存在时清理应用 Compose；
   workflow 限制为 `contents: read`。本地门槛回归 17 passed（4.50 秒）。
   run https://github.com/LLucas88/bi-saas/actions/runs/39949071970 ：FAIL，254 passed、1 failed、
   9 skipped（Python 容器无 Node 的宿主门槛，已在 runner 单独执行）、1 warning，133.87 秒。
   唯一失败为 `/input/sample.xlsx` 不存在；模块打包和清理修复已验证。
3. 用户明确批准合成 CI 样本与本地真实样本分开。新增合成工作簿合同测试先失败（模块缺失），
   实现后 1 passed、Ruff PASS。原真实样本保留固定 SHA256 与 90 天逐行金额核对；
   未提供时单独 SKIP，默认 synthetic-ci 参数必须走实际 Worker/PG/签名 OIDC 授权链路。

## 尚未关闭的阻塞

- 真实样本仅在本地显式挂载 `/input/sample.xlsx` 或设置容器内 `V4_REAL_SAMPLE` 路径执行，
  可用 `pytest tests/integration/test_crm_oidc_bridge.py -k real-local -q` 单独选择。
  显式指定路径不存在或 SHA256 不符时失败。CI 不上传经营数据、不声明真实样本已验证。
- 手动回滚 workflow 还需三个可拉取的 registry digest；本地镜像 ID 不等于远端镜像已发布。
- 生产依赖、对象存储适配、TLS/MFA/ACL、扫描签名、PITR、告警、容量与切流仍按 docs/26 跟踪。

本轮没有更改业务口径或数据库迁移，没有启动/重启/修改已有本地或云端服务。
