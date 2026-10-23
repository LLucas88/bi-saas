# P6 检查与隔离验收记录 · 2026-10-23

状态：本地及隔离验证已推进，**P6 正式上线未完成**。用户确认托管 PG、Redis、生产 OIDC、对象存储和镜像仓库尚未创建，先完成可验证部分，不采购云资源。

## 云上现状：已实际查询

- Workbench CLI v1.0.4，路径 `C:\Users\HUAWEI\AppData\Local\Programs\workbench\workbench.exe`。它不在当前 PATH，不能据此判断未安装。
- 杭州 ECS `i-bp1et31v0kx8yi7kdptt`，Running，公网 `115.29.232.180`，私网 `172.27.81.56`。
- Alibaba Cloud Linux 3.2104 U13.4，2 CPU，系统可见内存 3563 MiB；根盘 40G，检查时剩余约 33G；Docker 26.1.3、Compose 2.27.0。
- 仅发现一个 Docker 容器 `bi-v4-ip-edge-edge-1`，镜像 `caddy:2.11.7-alpine`，发布 80/443。
- Compose 项目 `bi-v4-ip-edge`，目录 `/opt/bi-v4-ip-edge`；配置 `/opt/bi-v4-ip-edge/Caddyfile` 只读挂载至 `/etc/caddy/Caddyfile`；证书与配置分别使用独立 Docker volume。
- 对挂载文件执行 `caddy adapt`：HTTPS 主机为该公网 IP，`/health/edge` 静态返回 200，fallback 静态返回 503；没有 reverse_proxy 上游。
- 从本机使用 curl 且不跳过证书验证：健康路径返回 `HTTPS edge ready; ingestion not deployed`，根路径返回 `Ingestion service not ready`，HTTP 分别为 200/503，`TLS_VERIFY=0`。
- 尝试读取容器内 2019 管理接口被拒绝连接，因此没有获得内存配置快照；以上结论依据挂载配置与实际公网响应。未启用或修改管理接口。
- 当前文件 SHA256 基线：Caddyfile `ba5e42ea526be8e3751dba24326d6997843be6a592ac4cd58dfad747493dfed5`；compose.yaml `2f61a8c6912dc51b3e9f7c0844b85206db1095bcaf227ff8049a8159680028c3`。这是本轮记录的单次基线，不是历史对比。

本轮没有修改、reload、重建该云端服务，没有上传仓库模板。该采集入口与本仓库 BI 应用尚未连接，不能称为 BI 已部署。原 Windows ECS 的当前状态和两机 VPC 互通仍未核实；没有自动改用 Linux 443 替代之前确认的入口方案。

## 代码与交付修复

1. `infra/python.Dockerfile` 补入生产参数检查脚本：修改前镜像中的 P6 测试为 6 passed / 1 failed（脚本缺失），修复后进入完整回归通过。恢复核验脚本仅加入 test 阶段。
2. `compose.sources-test.yaml` 允许通过 `BI_TEST_IMAGE` 指定隔离项目的测试镜像；不设置时仍保持原默认值。
3. `scripts/verify-p6-ingress.py` 在唯一命名的本地内部 Docker 网络运行真实 Caddy 和标记服务，验证路由与拒绝行为；不发布端口，退出只清理自身容器/网络。标记服务只证明代理选择，不代表业务 API 或真实数据接入。
4. `scripts/verify-p6-restore.py` 只允许源库名 `bi_v3_test`，比对同一隔离实例中新建的 `bi_p6_restore`；检查表数据哈希、RLS、策略、GRANT 和恢复后的普通 API 角色隔离。
5. GitHub Actions 工作流加入上述路由与逻辑恢复检查。本轮只在本地执行对应步骤，**未在 GitHub Actions 上触发运行**。

## 实际执行与结果

| 检查 | 结果与边界 |
|---|---|
| Windows 身份 HTTP 测试 | 7 passed，1 条 Starlette/httpx 弃用警告；此前停滞不再复现，不足以单独证明其根因 |
| PostgreSQL 实际迁移 + 全量 pytest | 199 passed，1 条弃用警告，155.76 秒；真实 PG17、Redis、独立 PG/MySQL TLS 合成源 |
| 首轮不完整 fixture 运行 | 115 passed / 2 errors：缺失 SOURCE_REGISTRY_PATH；补齐源库 Compose 后完整重跑通过，不隐藏初始错误 |
| 生产 Caddy 私网配置 | 本地同版本 2.11.7 `adapt --validate` 通过 |
| Windows edge fragment | 本地 2.11.7 `adapt` 通过；有冗余 forwarded header 提示；没有验证 Windows 端证书或公网 ACL |
| 真实私网 Caddy HTTP 路由 | 10 场景通过：缺失/无效标记 421、两类 auth/API 正确上游、跨入口 API 404、Web 路由；不等价于鉴权或可信边界网络验收 |
| 本地逻辑备份恢复 | pg_dump/pg_restore 成功，34 张表行数与 SHA256 一致，RLS 标志/策略/GRANT 一致；5 张关键表对 252 个租户及缺失上下文验证通过 |
| 恢复演练限制 | 同一临时 PG 实例的独立新库，角色预先存在；不是新集群角色恢复，不是云托管 PITR，也没有测量 RPO/RTO |
| Python lint | 新增验证脚本 Ruff 通过 |

收尾：最终重建镜像再次通过恢复核验与 7 项 P6 测试；工作流 YAML 解析、规范检查通过。
本轮 `bi-p6-audit` 容器、网络和合成源卷已清理，路由测试唯一命名资源也已清理。
云上原健康/根路径复查仍为 200/503，TLS 校验通过。

路由脚本初次运行遇到本地无已标记的 python:3.12-slim 镜像，改用已构建测试镜像；随后取消宿主机端口发布，将客户端置于内部网络，最终通过全部场景。这些是测试环境调整，未修改生产 Caddy 模板。

## 复现命令（本地 PowerShell）

以下项目名专用于临时测试；执行前确保它不是其他人的活动项目。不使用生产凭据或卷。

```powershell
$env:BI_TEST_IMAGE = 'bi-p6-audit-tests'
docker compose -p bi-p6-audit -f compose.test.yaml build tests
docker compose -p bi-p6-audit -f compose.test.yaml -f compose.sources-test.yaml run --rm tests

docker compose -p bi-p6-audit -f compose.test.yaml exec -T postgres sh -c 'pg_dump -U postgres -Fc -f /tmp/bi-p6-audit.dump bi_v3_test && createdb -U postgres bi_p6_restore && pg_restore -U postgres --exit-on-error -d bi_p6_restore /tmp/bi-p6-audit.dump'
docker compose -p bi-p6-audit -f compose.test.yaml -f compose.sources-test.yaml run --rm --no-deps tests python scripts/verify-p6-restore.py

# 本轮验证使用的本地 Caddy image ID；其他机器需先确认同版本已安装镜像的 ID。
.\.venv\Scripts\python.exe scripts/verify-p6-ingress.py --caddy-image sha256:d8542f48d34a9cf4e4c11a478865229840e87e4c96ea3f439101f31a5d35f75f --python-image bi-p6-audit-tests

docker compose -p bi-p6-audit -f compose.test.yaml -f compose.sources-test.yaml down -v
Remove-Item Env:BI_TEST_IMAGE
```

`createdb` 在目标已存在时应失败；不得为了重复演练删除未知数据库。重新演练使用重新创建的隔离测试项目。

## 仍未完成的 P6 门禁

- 托管 PostgreSQL/Redis 实例、TLS/ACL、Secret Manager 注入及对应角色能力验证。
- 生产 OIDC 双 Client/Origin、平台 MFA 与真实浏览器验收、VPN/CIDR 和云安全组负向测试。
- 独立镜像仓库、构建产物扫描/签名、真实发布和回滚演练。
- S3 导出适配及 IAM/撤权下载验收；目前仍是私有文件系统适配。
- Metrics/Alerts 的实际部署与告警触发验证；容量、p95、资源公平性压测。
- 托管备份/PITR、独立集群角色/权限恢复、RPO/RTO 验收。

2 核/约 3.5 GiB 可见内存尚未经过容量测试，不能据本轮健康响应承诺生产容量。下一步先准备这些依赖的非敏感参数和成本方案，在不改动 `/opt/bi-v4-ip-edge` 的前提下评审独立 BI 部署；门禁未完成不切流。
