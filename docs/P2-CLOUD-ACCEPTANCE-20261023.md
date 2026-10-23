# P2 云端隔离验收：2026-10-23

结论：**接收器与PostgreSQL云端隔离验收通过**。这不等于正式经营数据发布、完整BI上线或P3完成。

## 实际部署

- 独立杭州Linux ECS：i-bp1et31v0kx8yi7kdptt，115.29.232.180。
- HTTPS存活检查：https://115.29.232.180/health/live；上传路径/v1/ingest/batches。
- 应用目录/opt/bi-v4-cloud/deploy/cloud，Compose项目bi-v4-cloud-isolated；入口目录/opt/bi-v4-ip-edge。
- PostgreSQL实测17.11，独立PG与Raw持久卷，数据库bi_v4_disposable仅供隔离验收，不是tmpfs。
- API用户10001:10001、根文件系统只读，单进程；API/PG/Caddy内存限制512/768/256MiB。即时占用约44/19/12MiB，不是容量压测。
- API与PG的PortBindings均为空；主机监听只有22/80/443，没有5432或8000主机监听。
- API仅挂载受限runtime连接串，不能挂载管理员密码。管理工具为独立profile。Windows测试令牌DPAPI加密，服务器只存令牌哈希。
- 服务器0700目录中的随机文件凭据仅用于隔离验收；生产Secret Manager尚未接入，不能宣称生产凭据门禁通过。

## 实际测试

| 检查 | 结果 |
|---|---|
| Windows发送器单测 | 25 passed |
| 云端PG迁移及重复upgrade head | PASS |
| 云端接收器集成测试 | 10 passed / 1 skipped / 1 warning |
| Windows公网HTTPS上传真实XLSX | 首次202，received |
| 重复及四请求并发重传 | 全部200，同一批次 |
| 跨租户查询 | 404 |
| 无凭据查询 | 401 |
| 测试凭据改test_only=false | 403 |
| 未批准feed | 403 |
| Raw长度及SHA256对账 | PASS |
| Raw缺失/孤儿/partial | 均为0 |
| 真正停止隔离PG后的API探针 | 503 authentication unavailable |
| 恢复PG并重启API后复核 | 原批次与Raw保留，重传及隔离测试PASS |
| Ruff | PASS |
| 最终BI健康 | HTTP200、TLS_VERIFY=0 |
| Stable Cloud登录页只读复查 | HTTP200、TLS_VERIFY=0 |

云端集成测试使用真实PG17验证RLS+FORCE、runtime非owner且无superuser/BYPASSRLS、缺失/错误tenant context不可读、collectors不可直接读、不能写succeeded或跨租户写入。还验证撤销令牌、并发幂等、损坏/宏文件、体积限制、磁盘失败和落文件后DB错误重放。构造ZIP及注入异常仅用于故障测试，不冒充经营数据。

SKIP是依赖本地Caddy测试CA路径的旧HTTPS用例，由Windows到真实公网IP的严格HTTPS测试补验，仍保留原SKIP记录。warning是Starlette TestClient关于httpx的弃用提示，未隐藏。

## 真实样本

源文件D:/HuaweiMoveData/Users/HUAWEI/Desktop/自动采集-20261013-110248-打杂陈.xlsx未修改。

- 大小640468字节。
- SHA256：b7a348aca3ac4f0a191a422e6a85a63fb1056ecdab34e3fcfbe20b0e2e13babc。
- 云端批次f48d198d-15a0-4c03-ad90-dff411b69e18。
- 最终批次数1，test_only=true，status=received；未发布经营事实，未标记succeeded。
- 90天/筛选刷新警告仍在，仅隔离验收。脚本中captured_at是固定重放测试元数据，不是新采集时间或源平台修订版本。

证据目录D:/BI开发/.local/p2-cloud-20261023：https-first.log、https-restart.log、cloud-audit-before.log、cloud-audit-after.log、final-runtime.log、云端原始部署日志。

## 问题与修复

1. 云端pip下载约15KB/s，取消首次构建，改用本机已验证Linux测试镜像缓存，固定依赖版本核验后导出，并核对传输哈希。
2. 初始构建上下文缺少secrets排除。构建在最终镜像完成前取消；最终镜像从无云端凭据的本机上下文生成并检查无secrets目录。初始化前轮换首次未使用的PG密码，补齐Docker/Git排除规则。
3. tmpfs逗号被YAML拆为第二个挂载项，首次API创建失败；加引号后启动和公网测试通过。
4. 额外语法检查首次默认GBK读UTF-8失败，改显式UTF-8后通过，Ruff通过。

API image config：sha256:c73d2f49e09fcae46fa968e202ac895607312b48a47b9eb3378555eb291c159e。
PG repo：postgres@sha256:eee6c6e1b0894fa4fe0075eb054af9fd1cf39a35321c2d4110626cfe506411fb。
上传镜像包：c4d23b33120c232ac78f7add278d3ba763e896d851777468bd8dea23b5a4c9fd。

## 变更及边界

新增integration/windows-ecs-v4/deploy/cloud下Dockerfile、compose.yaml、admin.py、verify_windows.py、安装/预构建启动脚本、README与.gitignore；修改模块.dockerignore和IP入口Caddyfile；更新验证文档。原采集逻辑未改，未执行真实采集或注册定时任务。

Stable Cloud主机、任务、配置、数据未修改，仅只读探测其登录页；不将登录页200视为模型全流程验收。

下一步P3：CRM品牌日表解析、Worker租约/事务、修订覆盖与对账，继续隔离测试。正式发布仍需新样本范围验收、可信租户登记、Secret Manager、P5备份恢复和监控。本轮未做主机整机重启、备份恢复、长期续期或压力测试。
