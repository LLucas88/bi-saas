# 公网 IP HTTPS 入口

> 后续状态：P2接收器已接通，/health/live返回200，/v1/ingest/*受鉴权保护；原503占位仅保留在其他路径。2026-10-23真实样本云端隔离验收见docs/P2-CLOUD-ACCEPTANCE-20261023.md。下面保留入口初次签发历史。

## 最新验收：2026-10-23 用户批准后

- 已确认安全组仅关联目标Linux实例，新增TCP80/443、来源0.0.0.0/0；既有规则未改，未开放数据库端口。
- AuthorizeSecurityGroup请求ID：80为01A16799-A2E7-516B-92E2-515DC4557CB2，443为01A16799-A4CE-5C2B-BEDE-32F246096E9B。
- 独立入口容器已重新启动，Let’s Encrypt正式IP证书签发成功，SAN为115.29.232.180，签发者YE2，有效期至2026-10-29 22:13:19 UTC（北京时间10月30日06:13:19）。自动续期已配置，实际未来续期尚未验收。
- 修复非SNI客户端握手失败：增加default_sni 115.29.232.180，参考https://caddyserver.com/docs/caddyfile/options 。保持客户端证书链与IP校验，不放宽TLS。
- Caddy配置校验PASS；Windows curl健康检查200且TLS_VERIFY=0；Python默认SSL上下文证书验证及TLS1.3握手PASS；httpx verify=True健康检查200。
- HTTP返回308并跳转HTTPS；POST /v1/batches返回503，明确接收器尚未部署。未发送真实数据，未运行数据库测试，不将入口通过称为P2全部通过。
- 本轮仅更新Caddyfile、本记录以及目标安全组规则/入口容器状态。Stable Cloud未操作。

以下为首次部署过程的历史记录；其中停止状态和待批准项已由上面的最新结果替代。

目标：杭州 i-bp1et31v0kx8yi7kdptt，115.29.232.180。
远端目录：/opt/bi-v4-ip-edge；独立Compose项目bi-v4-ip-edge。

使用Caddy 2.11.7和Let's Encrypt shortlived IP证书；证书数据持久化，Caddy运行期间自动管理续期。没有关闭TLS校验，没有使用自签证书冒充公网证书。

验收条件：公网GET /health/edge返回200且系统证书验证通过；HTTP跳转HTTPS；未部署的上传接口返回503。入口健康不等于接收器或数据入库成功。

2026-10-23实际结果：
- Workbench查询确认目标公网IP。
- Compose配置、Caddy配置校验通过；容器成功启动，主机80/443监听。
- Windows公网HTTPS测试超时，尚无可信证书验收。
- 云API查询目标安全组sg-bp1et31v0kx8yi7km5oa，仅有22、3389、ICMP入站，无80/443。
- 添加全网TCP80/443规则的执行被自动审批拒绝，未执行云端规则修改。仍需用户明确批准来源0.0.0.0/0和端口范围，执行时脚本将先确认安全组仅关联目标实例。
- 新入口容器已停止以避免证书申请重试，配置和卷保留；没有部署数据库或发送真实经营数据。

批准后：执行scripts/inspect-bi-security-group.ps1 -OpenWebPorts（只为固定目标检查成员并添加80/443），随后在远端此目录执行docker compose up -d，再执行完整HTTPS验收。禁止将此入口配置称为P2已完成。接收器、PG迁移和真实上传仍待验收。

回退：仅在此目录docker compose stop，保留卷。安全组回退仅撤销本次新增规则，不覆盖既有规则。

参考：https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability/ ，https://caddyserver.com/docs/caddyfile/directives/tls
