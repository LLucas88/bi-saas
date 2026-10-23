# P1 身份与授权实施合同

## 已确认配置

用户确认先用本地 Keycloak 验证真实 OIDC 和平台 MFA，生产配置后续替换。不开放自助注册；邀请由管理员手动交付，不发送邮件。平台管理员通过内部 CLI 初始化。测试边界为登录/会话 HTTP、租户授权 HTTP、真实 PostgreSQL RLS，加无界面浏览器验收。

本地 Issuer 为 `http://localhost:18081/realms/bi-local`，仅开发模式；后端通过固定内网地址连接同一发行方。商户 Client `bi-tenant`，回调 `https://localhost:19443/auth/oidc/callback`；平台 Client `bi-platform`，回调 `https://127.0.0.1:19444/auth/oidc/callback`。Client Secret 与 Keycloak 初始管理员密码只在被忽略的 .env，不在本文件。

生产需确认 HTTPS Issuer、两个 Client ID/Secret 的密钥注入方式、两个 HTTPS Origin/精确回调、发行方 AMR 的 MFA 语义、用户目录与禁用策略。供应商替换必须重跑登录和撤销测试，不能仅更改 URL 就声称通过。

## 安全决策

- Authorization Code + S256 PKCE，state/nonce/浏览器 HttpOnly flow-cookie 绑定；一次性 state 存 Redis，5 分钟过期。RS256 标准库验签，检查 issuer/audience/azp/nonce/iat/exp；不接受请求头用户或任意 Bearer 身份。
- Cookie 使用不同名称 `__Host-bi_tenant` / `__Host-bi_platform`，Secure/HttpOnly/SameSite=Lax、host-only、Path=/。随机会话仅以哈希键保存服务器端；浏览器不持有 access/refresh token。
- 商户与平台分别使用独立密码、独立内部网络的 Session Redis。Worker 不加入这些网络，两个 API 也不能互访另一侧 Session Redis。任务 broker 不保存登录会话。Session Redis 不持久化；重启会要求重新登录。
- 写请求精确 Origin + 会话 CSRF token。每次请求检查账号状态、auth_version、IdP introspection；成员与租户状态实时读取。会话不超过 ID/access token 有效期和 15 分钟，当前不做自动刷新。
- 平台要求真实认证流程执行完成后的 `amr` 同时含 pwd/otp，另查有效 platform_admin；MFA 不代替平台成员关系。不同客户端、Origin、Cookie 命名空间和数据库运行角色分离。
- user_accounts 新增 issuer/subject 唯一绑定。邮箱相同不自动合并旧账号；旧数据保留。迁移 v3004 不改历史迁移。
- 动作范围独立计算；角色权限并集不能拿 read 权限扩大 export。租户资源先实时成员校验再设置事务局部 RLS；缺上下文无数据。
- 管理变更锁定租户行；防超权委派、保留最后 Owner。邀请仅保存哈希、短期一次性、接受时重新检查邮箱和邀请人的当前权限。
- 权限变化由数据库 trigger 推进 permission_version。本轮不缓存业务查询或授权结果，从根源避免旧 scope 缓存继续放行；未来缓存必须带租户/动作/scope/version。

## 实施边界

本阶段管理身份、租户/成员、品牌门店、角色和授权。没有同步、经营指标、看板引擎或导出文件任务。涉及这些对象的权限门槛应单独验证，不以模拟图表冒充后续功能。

Keycloak 本地 start-dev 使用独立持久卷，属于开发身份服务，不是生产 IdP 部署。Caddy 自签本地 CA 不自动修改操作系统信任；浏览器验收只对本地地址显式允许该证书。生产必须换受信任 HTTPS。

## 官方依据

[Keycloak AMR 与认证流程](https://www.keycloak.org/docs/latest/server_admin/index.html)：AMR 来自成功完成的认证 execution reference；本项目不使用固定 claim 模拟 MFA。

[Keycloak 前后端主机配置](https://www.keycloak.org/server/hostname)：前台固定 Issuer 与受控内部通信地址分离。

具体执行结果将在 P1 验证报告记录。远端 CI、生产域名和真实企业账号接入均不能以本地结果替代。

