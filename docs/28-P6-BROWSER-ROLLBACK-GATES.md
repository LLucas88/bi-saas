# P6 浏览器强制验收与回滚兼容门槛

日期：2026-10-23（北京时间）。仅本地与独立临时容器验证，未操作云端或既有服务。

## 实现边界

- `p5-browser.e2e.cjs` 缺邮箱或密码直接非零退出，不再把 SKIP 当成功；缺浏览器同样失败。
- 修复指标响应 Promise 未 await。真实浏览器的空工作区验证不作为有数据指标分支的覆盖证据。
- 主 CI 必须执行 `verify-p6-browser.py`，不设置条件或 continue-on-error。
- 浏览器 runner 使用唯一 Compose 项目、随机本机端口、新卷、临时密钥和账号文件；实际运行
  PG17、Redis、Keycloak、API、Web、Caddy 和三个 Worker，结束后只清理自己的项目。
  不读取或覆盖开发 `.env` / 已有账号，不使用开发/生产数据库；截图放临时目录。
- Keycloak 初始化脚本增加独立 fixture 配置入口；内部 provisioning CLI 支持传入该隔离环境
  的 OIDC issuer，默认开发行为保持。没有新公开 API、迁移或授权策略变更。
- `verify-p6-rollback.py` 只能创建新临时 PG，没有指定现有数据库的参数。
  先用当前镜像迁移，再用两个不同的实际镜像做健康检查、无上下文拒绝、A/B 隔离和事务上下文重置。
  解析本地 image ID，拒绝同一镜像自比，记录迁移前后版本及结果；失败不能沿用旧 PASS 报告。
- `rollback-compatibility.yml` 手动触发，只接受两个 `repository@sha256:...` 引用，
  执行同一兼容检查并保存报告。尚未运行远端工作流；私有仓库认证仍待生产配置。

这不是自动生产回滚：兼容探针只覆盖健康与 RLS 读取，不证明写入、同步、导出、平台登录、
生产压力或入口切流兼容。不能放宽健康版本检查，也不能降级数据库让旧镜像通过。

## 可复现命令

```powershell
.venv\Scripts\python.exe -m pytest tests/test_p6_release_gates.py tests/test_p6_preflight.py tests/test_p6_allowlist.py tests/test_p6_production_profile.py -q
docker build --target runtime -f infra/python.Dockerfile -t bi-p6-gates-runtime .
docker build -f apps/web/Dockerfile -t bi-p6-gates-web .
# CI 使用 npx playwright install --with-deps chromium。
# 本机实际使用已安装 Chrome，无界面、独立 browser context。
$env:PLAYWRIGHT_EXECUTABLE_PATH='C:/Program Files/Google/Chrome/Application/chrome.exe'
.venv\Scripts\python.exe scripts/verify-p6-browser.py --python-image bi-p6-gates-runtime --web-image bi-p6-gates-web
.venv\Scripts\python.exe scripts/verify-p6-rollback.py --current-image bi-p6-gates-runtime --previous-image bi-p6-monitor-runtime --report .local/p6-rollback-compatible.json
.venv\Scripts\python.exe scripts/verify-p6-rollback.py --current-image bi-p6-gates-runtime --previous-image bi-p6-audit-tests --report .local/p6-rollback-incompatible.json
```

最后一条预期退出 1：它是已知不兼容真实旧镜像的负向验收，不是发布成功。
这些本地标签不是正式发布凭证；实际测试 image ID 保存在报告中，正式环境必须使用已批准 digest。

## 实际结果

- 首批 7 个测试失败（包含原脚本缺账号返回 0），实现后通过；新增手动回滚工作流测试先失败再通过。
- 最终发布/生产预检专项 35 passed；缺浏览器执行文件负向测试也通过。
- 独立真实 PG17 身份权限与 RLS 回归 104 passed / 45.35s，保留一条 Starlette/httpx 弃用警告。
- 当前镜像 `2f454a6d030b…` 对比上一轮 v3014 镜像 `efa3cb447394…`：健康/RLS 兼容 PASS。
- 当前镜像对比 v3013 旧镜像 `3fca1dd8bcdd…`：BLOCKED，退出 1，`MIGRATION_NOT_READY`。
  两种情况数据库前后均为 v3014。
- 首轮浏览器环境漏起 Worker，真实系统状态接口返回 503，脚本失败；补齐 Worker，没有降低断言。
- 真实 Keycloak 又暴露密码输入框/显示密码按钮定位歧义，以及租户列表异步加载竞态；
  分别收窄到密码 input、等待至少两个工作区，并等待所选租户的真实指标目录 200 响应。
- 同镜像自比实际 CLI 退出失败，并把预置旧 PASS 报告覆写为 BLOCKED。
- API/Web 镜像构建、TypeScript、Prettier、本轮修改的 Python 文件 Ruff 通过。
- 全仓 Ruff 初次发现 `tests/integration/test_crm_oidc_bridge.py` 两处 F811；该文件随后在工作区
  发生更新（本轮未编辑），最终重新运行全仓 Ruff **通过**。没有跳过检查。
- 最终真实浏览器 **通过**：未登录页面/系统健康、未登录租户接口 401、平台路由 404，
  Keycloak 登录与回调、两个获权租户加载及切换、所选租户指标目录 HTTP 200、品牌/门店筛选、
  空指标状态、移动端无横向溢出、无 pageerror。使用当前构建的 API/Web 镜像和独立真实服务。
  此次只覆盖合成 A/B 空工作区；不计作有数据指标查询、源更新链路或平台 MFA 浏览器验收。
- 本轮临时浏览器、回滚、权限回归的容器/网络/卷均已清理；新构建测试镜像保留供复现。

Python-only 测试容器没有 Node，本文件的宿主发布测试明确 SKIP；主 CI 在 npm ci 后强制运行这些
测试及真实浏览器验收。没有将容器内 SKIP 计入宿主通过数。

## 文件与后续门槛

本轮文件：两份 workflow、`test_p6_release_gates.py`、浏览器/回滚 runner、
P5 浏览器及 smoke 脚本、Keycloak setup、provision CLI，以及本文和阻塞/回滚文档索引。

后续补充实现及实际结果见 [有数据浏览器与旧镜像行为验收](29-P6-DATA-BROWSER-ROLLBACK.md)。
以下为本次历史验收结束时的剩余项：浏览器有指标数据及源更新完整链路的强制 CI 覆盖、
完整旧版本读写/同步/导出兼容矩阵、远端 CI 实际运行，以及生产依赖/TLS/MFA/PITR/切流。
对象存储、镜像签名扫描、生产负载与告警门槛仍按 docs/26 保留，不由本轮结果关闭。
