# WebSocket 直连 IP 与 TLS 身份分离

适用于弹幕、IM、推送等长连接系统：调度服务希望直接返回 IP，减少客户端 DNS 解析，同时后端节点会频繁扩缩容。

## 核心判断

把两件事分开：

- **网络寻址**：TCP 实际连接哪个 IP；
- **TLS 身份**：客户端用哪个稳定服务名验证证书。

如果 URL 真的是 `wss://203.0.113.10/ws`，客户端通常以该 IP 作为参考身份，证书 SAN 必须包含完全相同的 `iPAddress`；普通域名证书不能通过。RFC 9525 要求 IP-ID 与 `iPAddress subjectAltName` 按字节精确匹配。

截至 2026-01，Let's Encrypt 已全面提供 IPv4/IPv6 地址证书，但 IP 证书必须使用 160 小时的短期证书。它可以通过 ACME 自动化，却不适合作为频繁分配、释放动态公网 IP 的默认服务身份。

## 推荐：调度返回域名和候选 IP

```json
{
  "wss_url": "wss://danmu-ws.example.com/ws",
  "connect_ips": ["203.0.113.10", "203.0.113.11"],
  "ttl": 60,
  "route_token": "..."
}
```

原生客户端不要再做系统 DNS，而是：

```text
TCP destination = 调度返回的 IP
TLS SNI = danmu-ws.example.com
certificate reference identity = danmu-ws.example.com
WebSocket HTTP Host = danmu-ws.example.com
```

这样 IP 只负责寻址，域名继续负责 TLS 身份。新机器只需部署该服务域名证书并注册 IP，不必为每个动态 IP 申请证书。客户端网络库必须支持“连接 IP”和“SNI/证书校验域名”分离；标准浏览器 JavaScript WebSocket 一般不能指定这种连接覆盖，网页端仍走域名或统一接入层。

## 两种部署形态

### 首选：稳定区域接入层

```text
客户端 → 稳定域名/VIP/WSS 接入层 → 私网动态弹幕节点
```

证书只部署在少量接入层；业务节点动态扩缩容不影响客户端和公网证书。接入层还可以统一承担鉴权、限流、连接统计、DDoS 防护和连接排空。代价是多一次代理转发。

### 次选：客户端直连具体节点

调度返回 `connect_ip + tls_hostname`，客户端连接 IP 但保留域名 SNI、证书校验和 Host。所有节点可使用同一服务域名证书，或按地域拆为 `danmu-sh.example.com`、`danmu-bj.example.com` 等，降低共享私钥爆炸半径。该方案省去代理跳数，但证书私钥分发、节点暴露、DDoS 与下线排空更难。

## 扩缩容契约

- 调度结果带短 TTL、主备 IP 和连接路由票据；
- 扩容只影响新连接，已建立 WebSocket 不会自动迁移；
- 缩容先从调度摘除节点，再等待连接排空；必要时服务端通知重连，并让客户端加入随机抖动；
- 只有目标客户端完成迁移后，才把自定义解析设为强制；保留域名回退以处理调度不可用。

## 长连接接入层的分层抗耗尽设计

按以下顺序分析或设计，不把所有连接压力统称为 SYN Flood：

1. **先区分资源层。** 带宽/包速率在链路和网络设备上消耗；SYN Flood 的经典目标是监听 TCP 服务的半连接状态；完成握手后不登录或持续发消息，是另一阶段的连接/业务资源耗尽。没有监听不会形成该服务的半连接队列，但不保证链路与前置设备免受流量压力。
2. **画出现有公网路径并检查绕过。** 明确调度返回的是受保护 VIP 还是具体节点公网 IP、四层入口是透传还是终止/代理握手、源站是否可被直连。不要因为部署了负载均衡就宣称它自动吸收 SYN Flood；核实 SYN Proxy 能力及自身包处理和连接跟踪容量。
3. **先保护内核与前置入口。** 以 Linux 为例，读取 `sysctl net.ipv4.tcp_syncookies`，再结合内核文档确认配置；值 1 是半连接队列溢出时的兜底，不是全流量无状态处理。源站 SYN Cookies 不释放已占用的上游带宽；大流量需要上游抗 DDoS/清洗，SYN Proxy 则把握手筛选移到入口。不要把扩大 backlog 或 HTTP/UID 限流当作 SYN 防护的替代品。
4. **给完成握手的连接做分阶段准入。** 分别限制整体新建连接速率、TLS 握手并发、未鉴权连接数及鉴权等待时间。对首包大小和解析成本设置上限；身份验证后才按可信 UID 做连接额度与消息配额。阈值依据合法峰值、容量测量和有授权的测试制定，不复制通用秒数或连接数。
5. **隔离新接入与存量业务。** 过载时优先拒绝新连接、关闭超时未鉴权连接，为已鉴权连接的心跳和关键消息保留预算。已有连接不再占 SYN 半连接队列，但仍共享带宽、CPU、FD 和内存；不要声称 SYN Flood 对已有长连接绝无影响，也不要一键断开全部正常连接。
6. **约束存量连接的缓冲。** 用心跳/存活检测清理失效连接，用消息大小、消息速率、收发队列上限和背压避免内存耗尽。不要因用户不发业务消息就判断连接失活；处理正常长时间静默和慢消费者的业务语义。
7. **按阶段验证效果。** 对照链路 bps/pps、新建连接速率、SYN/半连接与 cookie 指标、TLS/未鉴权数量、鉴权失败率、FD/内存和存量用户消息延迟，确认瓶颈是否迁移。记录实测效果，不把一张推荐架构图当作已部署事实。

具体部署前还需核对代理长连接/空闲超时、真实客户端 IP 的可信传递方式、连接排空和重连抖动；否则入口改造可能掩盖用户来源或造成重连风暴。对 WebSocket 持续消息的保护应在消息处理侧验证，不假定 WAF 会检查升级后的每一帧。

机制参考：RFC 4987 §3.6/§3.8（SYN Cookies、代理握手）；Linux `networking/ip-sysctl` 的 `tcp_syncookies`；AWS DDoS Resiliency 的 Elastic Load Balancing 章节（TCP 入口与连接跟踪边界）；OWASP WebSocket Security Cheat Sheet 的 DoS Protection；Google SRE 的 Handling Overload。核对当前版本后再给提供商配置或内核调参建议。

## 不推荐

```text
调度返回动态公网 IP
→ 客户端使用 wss://IP
→ 每个 IP 单独申请公网证书
```

这把易变的网络位置错误地当成长期服务身份，增加证书签发、续期、IP 回收和故障切换复杂度。

## 一手来源

- Let's Encrypt，2026-01-15，IP Address Certificates Generally Available；IP 证书有效期 160 小时：<https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability>
- Let's Encrypt，IP 地址证书背景及动态 IP 限制：<https://letsencrypt.org/2025/07/01/issuing-our-first-ip-address-certificate.html>
- RFC 9525 §6.4，IP 地址身份与证书 iPAddress SAN 的匹配：<https://www.rfc-editor.org/rfc/rfc9525.html#name-matching-an-ip-address-port>
