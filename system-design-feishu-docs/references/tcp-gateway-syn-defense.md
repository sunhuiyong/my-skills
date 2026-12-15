# TCP 长连接网关 SYN 防护

用于解释 SYN Flood、Linux 源站配置与长连接网关的防护分层。默认先回答当前问题，不把一个配置问答扩展成整套基础设施改造。

## 概念与配置边界

- 区分 SYN 包速率、保存的半连接数量、已完成握手待 accept 的队列、已鉴权长连接数量；不要把它们统称为连接数。
- 区分允许 SYN Cookies 和所有连接强制 Cookies。Linux tcp_syncookies=1 是队列压力下的兜底，通常可长期保持；2 是无条件使用，官方文档用于测试影响。不要建议遇到攻击才打开 1。
- 用具体内核源码确认 TCP 选项兼容性。现代 Linux 可借 Timestamp 编码窗口扩大、SACK、ECN，不能把早期 RFC 的缺点说成所有现代版本必然丢失这些选项。服务端先发送首条消息的协议，要测试最终 ACK 丢失的恢复行为。
- tcp_max_syn_backlog 的官方说明是每 listener 保存的 SYN_RECV 请求限制，但不要据此承诺它是所有版本的严格生效上限。当前 Linux 主线的队列满判定还涉及 socket listen backlog；应对目标部署内核、应用 listen(backlog)、somaxconn 和 Cookies 行为一起核实。
- somaxconn 主要限制 listen backlog；应用已完成握手待 accept 的队列，与半连接队列语义不同。现代源码可能共享阈值，不能说 somaxconn 与 SYN 队列永远无关。
- 降低 tcp_synack_retries 是缩短无效半连接的保留时间，不是限制 SYN 包数量；过低会伤害丢包或高延迟客户端。不要盲目设为 0。
- 要限制入站 SYN 速率，用目标端口匹配 SYN=1/ACK=0 的 nftables/iptables 令牌桶规则，配置合理 burst，并考虑 IPv4/IPv6、现有规则和 hook 顺序。SYN 重传也算包，所以不能把包速率当成唯一新连接速率。
- per-IP 并发或 conntrack count 不是 SYN_RECV 数量；它可能包括合法已建立长连接。单 IP 阈值还可能误伤共享出口。SYN 源地址可伪造，per-IP 只能作为辅助防护。
- Cookies/SYN Proxy 保护半连接状态，不能防御无限带宽、包处理压力或真实完成握手后的连接占用。网关须独立限制未鉴权连接、鉴权超时、TLS 握手并发与消息/缓冲容量；拥塞时优先保护已鉴权存量业务。
- 不给未经测量的生产固定参数或直接改防火墙。先检查内核版本、sysctl、listen 参数、合法连接峰值和资源瓶颈，再给针对目标端口的变更。

## TCP 发送缓冲配置的两条路径

- 区分 SO_SNDBUF（应用设置单个 socket）、tcp_wmem（TCP 自动缓冲策略 min/default/max）、wmem_max（普通 SO_SNDBUF 请求值上限）。不要把三者描述为三个串联硬上限，也不要把 wmem_max 说成全机 socket 的总内存上限。
- 普通 SO_SNDBUF 请求先按 wmem_max 截断，随后 Linux 通常按截断值的两倍设置内部记账预算，getsockopt 返回该记账值。额外空间用于内核管理开销，不代表应用净数据容量，也不表示设置后立即预分配同等物理内存；特权 SO_SNDBUFFORCE 是另一条路径。
- 显式设置 SO_SNDBUF 会标记 SOCK_SNDBUF_LOCK，关闭该 socket 的 TCP 发送缓冲自动调节，tcp_wmem.max 不再作为该显式设置的限额。
- 当前 Linux 主线 tcp_sndbuf_expand 通过 tcp_wmem[2] 限制自动扩展，而 SO_SNDBUF 的显式设置路径在 net/core/sock.c 使用 wmem_max。核实两条实际路径后解释，不把文档中的简短措辞扩大成未验证的统一硬上限；主线不等于部署版本。
- 缓冲容量不等于当前排队字节，更不等于应用待发送消息队列的容量。诊断长连接积压时分别观测内核和用户态队列。

## 一手资料

- Linux IP sysctl: https://www.kernel.org/doc/html/latest/networking/ip-sysctl.html
- listen(2): https://man7.org/linux/man-pages/man2/listen.2.html
- RFC 4987: https://www.rfc-editor.org/rfc/rfc4987.html
- nftables manpage: https://netfilter.org/projects/nftables/manpage.html
- Linux tcp_input.c 与 inet_connection_sock.h：核实 tcp_conn_request 和 inet_csk_reqsk_queue_is_full；主线源码不代表用户部署版本。
- OWASP WebSocket Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html
