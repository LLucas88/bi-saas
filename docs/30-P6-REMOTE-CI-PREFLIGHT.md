# P6 远端 CI 前置检查

本页保留创建仓库前的历史状态。用户随后已批准建库/推送，完整远端 CI 实际通过，
最新证据见 [docs/31](31-P6-GITHUB-ACTIONS.md)。

日期：2026-10-23。状态：**BLOCKED，未触发远端完整 CI**。

## 当前证据

- `git remote -v` 无输出；本地 `master` 尚无提交，工程文件尚未跟踪。
- GitHub 连接器与宿主 `gh repo list` 均未找到明确的 BI 仓库。
  当前账号为 `LLucas88`；不能将其他项目仓库作为默认上传目标。
- 宿主 `gh auth status` 确认认证有效；沙箱内认证检查失败不能证明 token 失效。
- `.github/workflows/p0.yml` 使用 `ubuntu-latest`，由 push/PR 触发，覆盖静态检查、
  类型、单元、真实 PG/RLS、源连接器、恢复、入口隔离和有数据浏览器链路。
- `.github/workflows/rollback-compatibility.yml` 为手动触发，要求 current/previous/web
  三个 registry digest。上一轮本地镜像 ID 不是已上传的 registry digest。
- 两份 workflow 均未配置部署、SSH、生产凭据或 self-hosted runner。
  这仅是本地文件审查；目标仓库的 Actions 策略和远端 workflow 仍待读取。

## 本轮实际执行

```powershell
.venv/Scripts/python.exe -m pytest tests/test_p6_production_profile.py tests/test_p6_preflight.py tests/test_p6_allowlist.py tests/test_p6_observability.py tests/test_http.py tests/test_oidc.py tests/test_p1_routes.py tests/test_p6_release_gates.py tests/test_p6_data_gate.py -q -o faulthandler_timeout=45
.venv/Scripts/python.exe -m ruff check core apps scripts tests migrations
.venv/Scripts/python.exe tests/check_spec.py
npm run typecheck
npm run format:check
```

- 宿主 pytest：54 passed，6.22 秒，1 条既有 Starlette/httpx 弃用警告。
- Ruff、静态规格检查、TypeScript、Prettier：PASS。
- 沙箱 pytest 停滞后已终止，宿主同组测试通过；不将停滞计为产品断言失败。
- 本轮真实 PG/Redis/浏览器、完整镜像构建、远端 Actions：未运行。
  上一轮实际隔离验收仍见 docs/29，不重复计入当前通过数。
- 未修改、启动或重启已有本地/云端服务；未推送、创建仓库或改变远端配置。

## 待用户明确与下一步

1. 确认 BI 仓库 `owner/repo`；若不存在，明确是否创建私有仓库。
2. 确认允许首次上传到独立 `codex/*` 分支。上传前排除真实密钥、运行数据、
   本地凭据及不属于此次工程的历史附件，保留本地原文件。
3. 检查目标仓库 Actions 策略、现有 workflow 和分支状态，再上传和运行完整 CI，
   保留 commit SHA、run URL、失败步骤日志与修复后结果。
4. 单独回滚 workflow 需要可拉取的真实镜像 digest；不得伪造旧版镜像或冒充已执行。

上线仍需生产 PG/Redis/OIDC、受信任 TLS/ACL、对象存储适配、镜像扫描/签名、
PITR、告警、容量与切流验收，详见 docs/26。远端测试成功也不等于授权生产部署。
