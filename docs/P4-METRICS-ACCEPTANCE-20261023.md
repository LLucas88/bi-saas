# P4 受控指标 API / CRM 品牌日汇总隔离验收

日期：2026-10-23，北京时间。完成本轮要求的隔离查询 API 与权限验收，未发布正式经营数据。新 ECS 为 115.29.232.180（i-bp1et31v0kx8yi7kdptt），没有访问或修改 Stable Cloud 主机。

## API 与真实数据

`POST /v1/bi/tenants/{tenant_id}/crm-brand-day/query`

请求只接受：brand_id、date_from、date_to、metrics、version=1。日期为北京时间业务日，区间 `[date_from,date_to)`，最多93天；metrics必须来自真实工作表的22个数值列，不接受SQL、表名、任意过滤器、store_ids、未知版本或聚合表达式。

返回固定品牌日粒度，保留原字段名；数值用十进制字符串传输，避免浏览器浮点二次损失。包含指标版本、映射版本、来源工作表、每行batch_id及采集观察时间、data_as_of、数据新鲜度、缺失天数、test_only和isolated_only标记。data_as_of为返回行中最新观察时间，不代表所有行均同样新鲜；每行时间可独立检查。空范围返回no_data、空rows与null时间，不补零。

净G未改称“净销售额”，不推断币种/金额单位；会员、占比、客单、月活保留源值，不跨日相加或平均。不提供门店数据，不虚构店铺明细。不提供正式经营指标、看板、导出和下载能力。

云端保留的真实样本，经Worker读取的90条当前日汇总，通过公网严格HTTPS返回90行；2026-07-15至2026-10-12，22列共1,980个数值与用户原始Excel逐值相等。源文件SHA256仍为b7a348aca3ac4f0a191a422e6a85a63fb1056ecdab34e3fcfbe20b0e2e13babc。历史记录仍90条，未产生额外经营记录。

## 授权决策与边界

用户明确确认：只允许具有租户查询权限及完整品牌权限的身份查询品牌总汇；部分门店权限一律拒绝，即使门店属于该品牌。

新ECS没有部署V3 OIDC登录/Redis会话/成员控制面。为不冒充正式登录，本阶段单独建立短期、服务端登记、可撤销的测试会话及测试授权表；没有匿名自助开户或从请求头生成用户的路径。会话随机令牌只在Windows DPAPI文件保存，云端仅保存SHA256；API只识别专用Cookie，不识别上传Bearer凭据。管理员工具发行的一小时会话仅用于本轮隔离验收，结束后全部撤销。此机制不声明完成企业SSO/OIDC验收；正式登录接入是明确发布阻塞，不能直接将测试会话作为生产身份。

每次请求在数据库校验有效会话、活跃租户、活跃成员、未过期data.query授权、完整品牌或租户范围以及路由品牌的租户归属；store范围不提升为brand范围。即使请求伪造tenant/user头也无效。授权后才设置事务局部tenant和brand上下文。

专用bi_v4_metrics角色非owner、非superuser、非BYPASSRLS；只读事务、SELECT权限和tenant+brand的FORCE RLS三层约束，不能直接读认证表、Raw批次、历史表或修改事实。认证函数为NOLOGIN专用角色拥有、固定search_path、PUBLIC执行撤销。API没有管理员凭据、Raw挂载或生产事实写权限。

当前不建立查询缓存，所有响应no-store/private，授权每次重验；不存在导出任务或下载对象，相关请求404。没有把“未实现导出”宣称为“已完成导出授权”。跨站Origin请求拒绝；本阶段仅脚本验收，不提供浏览器登录/前端页面。

## 实际测试结果

| 项目 | 实际结果 |
|---|---|
| 本机PG17.11，P3+P4专用套件 | 50 passed，1 warning，15.84s；其中P3 23项、P4 27项 |
| ECS独立tmpfs PG测试库，同套件 | 50 passed，1 warning，14.48s |
| P1/P2综合回归容器 | 44 passed、42 skipped、1 warning，5.47s |
| Windows Agent/DPAPI回归 | 25 passed，3.69s |
| Ruff | 全模块通过 |
| OpenAPI生成TypeScript + tsc --noEmit --skipLibCheck | 通过 |
| 公网真实样本查询 | 严格TLS验证，90行/1,980数值全部一致 |
| 公网权限矩阵 | 完整品牌/租户范围200；store、错误品牌、其他租户、仅metric.read均403；无会话、上传token、过期/撤销会话401 |
| 公网输入与并发 | SQL/门店过滤/超长范围422；A/B并发结果分别200/403，没有串用 |
| 查询服务实际重启 | 完整HTTPS矩阵和真实样本对账再次通过 |
| 撤销临时会话 | 原先成功的会话立即401；可用测试会话数0 |
| 原P2接收链路 | 严格HTTPS、幂等、4并发重复、跨租户404、正式标记403均保持通过，原批次仍succeeded |

27项P4测试覆盖：全品牌/租户授权；仅门店、错误品牌、缺action和外租户；路径IDOR和用户头伪造；会话撤销、过期、成员/租户禁用、授权过期实时生效；12类非法受控查询；结束日排除、空数据不补零；池化连接事务上下文清除；RLS错误品牌零行；事实写入及认证/历史/Raw读取拒绝；多租户并发；跨站与超大请求；不可访问导出/公开OpenAPI；真实样本全部值对账。

42个综合回归SKIP是专用Worker/指标测试库未配置时的40项，加Linux DPAPI和未指定专用解析样本各1项；这些由P3/P4专用套件及Windows测试分别覆盖。各组测试重叠，不能相加当成独立用例总数。保留Starlette TestClient弃用警告。Caddy验证有格式提示但配置有效；未将警告掩盖为零警告。

没有运行真实企业OIDC登录、前端E2E、导出下载、性能/长稳压测、整机重启和P5备份恢复；全部明确未验收。测试身份和门店scope字符串是授权负例夹具，未插入虚构经营门店或业务数值。

## 修改清单与部署

- integration/windows-ecs-v4/metrics_api.py：受控查询、响应语义、授权、限制和安全错误。
- migrations/versions/v4003_metrics.py：只读指标角色、隔离会话/租户/成员/授权及RLS、限定认证函数；迁移重复执行通过。
- tests/test_metrics.py、metrics_test_bootstrap.py、compose.p4-test.yaml：27项P4实测和P3回归。
- metrics.openapi.json、metrics-api.ts：从FastAPI OpenAPI生成的接口契约，不手工伪造类型。
- deploy/cloud/p4_admin.py、verify_p4.py、Dockerfile.metrics、compose.p4.yaml、install-p4-isolated.sh：独立部署、会话登记/撤销与真实HTTPS验收。
- deploy/ip-edge/Caddyfile：仅BI入口新增/v1/bi/*反代与8KB请求上限；保留已有接收路径及TLS配置。
- docs/DECISIONS.md、模块README/VALIDATION、本报告：记录ADR和实际边界。

查询容器bi-v4-cloud-isolated-metrics-1：用户10001、只读根目录、256MiB内存、0.5CPU、无主机端口，连接既有BI数据库内部网络和BI反代网络；连接池2，无溢出，语句3秒超时、并发上限16。不对数据库新增公网端口，不改安全组。

迁移前pg_dump到/opt/bi-v4-p4-20261023/backups；没有恢复演练，不计为P5通过。仅BI Caddy因admin关闭而短暂重启应用新路由；API、Worker、PG原容器未重建。Stable Cloud位于另一Windows ECS，本轮无对其操作。

运行目录/opt/bi-v4-cloud/deploy/cloud，启动配置需同时指定compose.yaml、compose.p3.yaml和compose.p4.yaml。工具p4admin位于tools profile；audit检查隔离事实数和会话状态，revoke撤销本轮全部会话。bootstrap不会重新激活已撤销令牌。

镜像sha256:9d69bcf509772326394fc5230fbfc3a8b97cafd813c5bada1206e813f7e80bbd；源包传输SHA256：0f31f534bfc0525bbf182316bb30108137e4e4b8e2e8da8cfff316e56c971451。依赖复用已核验P2镜像，构建禁用网络。

证据目录：D:/BI开发/.local/p4-cloud-20261023，含local-tests-final.log、regression.log、cloud-audit.json、https-first.log、https-after-restart.log、ingress-regression.log、restart.json、revocation.json、https-revoked.log。不输出会话密钥或数据库密码。

## 后续门禁

本轮隔离API任务完成，不能升级为正式生产P4全范围完成。正式上线前需对接可信OIDC/企业会话和现有成员授权控制面、新样本范围验收、金额单位/指标口径确认、正式Secret Manager，再进行P5监控与备份恢复。若继续开发看板或导出，应先复用同一完整品牌范围规则；不能向门店用户降级返回全品牌数值。
