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

## 最终实际结果：PASS

测试提交：`e9fead2d726467ebeb0da6757c01a2ab7ed1ce49`。
完整运行：https://github.com/LLucas88/bi-saas/actions/runs/39950419263 。
GitHub 返回 `status=completed`、`conclusion=success`；后续文档提交不改变被测代码。

- 宿主三组：30 passed、7 passed、17 passed（部分与容器重复，不合并成唯一测试数）。
- 真实 PG17/Redis/PG+MySQL 源容器：256 passed、10 skipped、1 warning，132.53 秒。
  其中 9 个宿主门槛已在 runner 上通过，1 个真实经营样本明确未执行；合成 CRM 链路已通过。
- Lint、TypeScript、Prettier、OpenAPI 生成一致性、Next.js production build：通过。
- 真实 Alembic 迁移、RLS/授权、同步断连/重试/并发/回滚、指标和导出测试通过。
- 导出挂载：Worker UID10001 写、API 读通过；API 写被 EROFS 拒绝。
- 告警规则通过；实际逻辑备份恢复核对 34 张表、182 个租户的 RLS；非生产 PITR。
- 实际 Caddy 12 个路由/隔离用例通过。
- 真实 OIDC 浏览器：两个源金额均 17.34 → 34.34 CNY，事实 2 → 3 行，
  data_as_of 从 2026-01-01 推进至 01-02 UTC；checkpoint、幂等、CSV/XLSX 内容、撤权、跨租户全部通过。
- 实际 Keycloak 密码登录、错误 OTP 拒绝/正确 MFA、Cookie、A/B/A 切换、邀请接受、
  scoped viewer、平台隔离、审计、登出与移动端检查通过；独立会话隔离步骤通过。
- runner 清理步骤通过。没有部署、更改已有 ECS 或本地服务。

产物 `real-data-browser-evidence`，artifact ID `12499889813`，已下载核对为 PASS。
本地副本：`.local/github-ci-39950419263/p6-data-browser-report.json`。
这是当前镜像的远端浏览器结果，`previous_image=null`；不冒称远端旧镜像回滚通过。

## 尚未关闭的阻塞

- 真实样本仅在本地显式挂载 `/input/sample.xlsx` 或设置容器内 `V4_REAL_SAMPLE` 路径执行，
  可用 `pytest tests/integration/test_crm_oidc_bridge.py -k real-local -q` 单独选择。
  显式指定路径不存在或 SHA256 不符时失败。CI 不上传经营数据、不声明真实样本已验证。
- 手动回滚 workflow 还需三个可拉取的 registry digest；本地镜像 ID 不等于远端镜像已发布。
- 生产依赖、对象存储适配、TLS/MFA/ACL、扫描签名、PITR、告警、容量与切流仍按 docs/26 跟踪。

本轮没有更改业务口径或数据库迁移，没有启动/重启/修改已有本地或云端服务。

修改文件：`.github/workflows/p0.yml`、`infra/python.Dockerfile`、`.gitignore`、`.dockerignore`、
`tests/crm_fixture.py`、`tests/test_crm_ci_fixture.py`、`tests/integration/test_crm_oidc_bridge.py`，
以及本报告、docs/26 和 docs/30。无架构选型变化。
