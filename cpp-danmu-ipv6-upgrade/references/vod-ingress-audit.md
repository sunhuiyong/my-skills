# 点播入口/收弹幕及调度归属审计方法

用户已明确 dy_video_schedule、dy_video_manager 不属于点播。相关HTTP调度代码即使有IPv4断点，也不能列为点播工作量；按名称推业务归属、按候选仓库数凑改造范围均不成立。点播对外主表只列查明的IP相关改造，不列仅需联调/回归或源码未取得的仓库。

用户另外明确点播H5代理仓库为 `cpp/gateserverwsproxy`，master分支，配套vendor依赖 `cpp/dycommon`、`cpp/commonbase`、`cpp/serverframe`，也均master。此为用户明确纳入的接入模块；身份已确认不等于源码已审计或线上部署已验证，依赖改动按实际断点归并计量，不拆成三个无证据必改业务模块。

- 分别追VideoGate业务连接和VideoRepeater收弹幕连接的real_ip→会话→登录/心跳/分组；共享VideoLoginReq类型不证明两条登录实际都转发认证/权限RPC。
- 把real_ip处理中的用户IP准入与代理身份鉴别分开；检查原始peer是否保留、代理可信性、登录前一次设置标志，不能用check_wsproxy_real_ip函数名或成功日志代替调用实证。
- 区分框架g_ip_counts和服务业务计数；逐个核对替换前旧键逐连接减一还是整键erase、新键插入、拒绝、退出。不要把基类TODO推断成已运行的新策略或确定线上泄漏。
- 检查裸布局UserStatus心跳：_version存在不代表unpack按版本处理；追sizeof/reinterpret_cast/memcpy，禁止原地加字符串后宣称混跑。
- 按路由判断调度能力。Gate IPDB路径支持IPv6，不代表视频/CDN/XP2P路径未先走AF_INET/uint32；含冒号判断也不是地址合法性验证。
- 看到调度domain/h5_port时，确认它是否只是视频节点is_domain二选一模式；不要认作同项同时提供domain/ipv4/ipv6的WSS契约，更不能推导点播弹幕使用该调度服务。
- 追客户端单推的实际生产者和转发者：原文本按session转发可保留扩展字段，但不证明历史客户端未知字段容忍已测试；沿已确认方案在原消息统一携新旧字段，不裁剪版本、不双推。
- 把ip:port拼接追到最终用途。只用于日志/命令时报告表示歧义，不伪称客户端连接URL损坏；JSON地址/端口分字段不属于同一问题。
- 把服务登记16字节、数据库服务端点512字节和真实用户地址分开归类；本仓没有inet_addr时以实际atoi/address_v4/inet_aton断点报告，不照抄其他仓关键字。
- 代码只证明代理后STT协议时，把外部WebSocket/TLS终止仓库、双栈监听、AAAA、可信ACL和共享物理代理列待证；不能由proxy命名、RPC客户端/服务端称谓或DanmuManagerServer遗留日志推断部署。
- 输出按仓JSON并程序验证仓数、每项schema、主证据路径/行存在及git无变化；只读源码结论不冒充编译、业务测试或线上验证。

## 点播跨服务复核重点

- 沿 VideoGate→Master原文路由→VideoChat 登录/认证、权限、Session/IP索引、风控及流水追踪；Master透传原文不代表上游整数IP已能表示IPv6。VideoRepeater登录/换组/心跳独立，不给它虚构Gate同样的认证权限链。
- UserStatus不是旁支：Gate心跳产生IP→Chat索引，Permission四类通知经UserStatus转发。分别查消费者真实分发；Chat只有mute处理、unmute空或ban未接通时，列能力缺口，不自动恢复为IPv6优化。
- HeartBeatToUserStatus既用于网络裸布局也用于Redis二进制缓存。升级所有打包/解包和缓存读取者，校验版本/长度，保持TTL和失败策略；不能只改外层_version或原地扩大sizeof。
- 点播Permission需同时追公共整数协议、主动建立/解除、查询、Redis键、互斥、主表定位、流水和通知。不得把不同IPv6映为0，也不把队列稳定哈希误当业务IP身份。
- Writer已用文本生成SQL，不证明物理列/索引/SQL模式可承载IPv6。重点核vod_permission主表及流水、vod_collect.user_collect_detail、vod_subscribe.user_subscribe_detail、vod_updown.user_up_down_video_detail、vod_task.task_journal；不可套直播stt_member DDL或先给迁移SQL。
- Gift/Collect/UpDown/Task有些路径已有文本IP，有些入口本来不填IP或MQ整体被注释。按实际消息生产和消费链验收，不强添字段、不恢复闲置路径；Dynamic/Ranklist的UID业务不因服务登记短IP数组就变必改。
- 空仓或无HEAD时再核远端heads/tags；无可审计源码的旧PC内核列待补，不能计为源码审计通过或永久排除业务范围。

