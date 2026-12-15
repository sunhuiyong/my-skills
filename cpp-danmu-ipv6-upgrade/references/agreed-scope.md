# 本项目已确认的升级约束

后续变更以用户新要求为准；不得恢复已被后续决定替代的旧建议。源码行号用于定位，实施时重新验证。

## 范围与地址

- 点播纳入本项目，但改造范围表仅列已发现IP兼容断点、确需改造的业务模块。用户明确 dy_video_schedule、dy_video_manager 不属于点播，不能继续以“实际接口待确认”挂入点播，也不据此猜测它们属于直播弹幕。没有发现IP相关改造、仅需联调/业务回归或未取得源码的仓库，不列为点播改造项；必要核验记录与改造清单分开。已核实的核心断点在 dy_videogate、dy_videochat、dy_videorepeater、dy_videopermission、dy_videouserstatus，后续以当前源码和用户新确认重新核验。
- 用户已确认点播H5网关代理为 `git@git.dz11.com:cpp/gateserverwsproxy.git`；依赖为 `git@git.dz11.com:cpp/dycommon.git`、`git@git.dz11.com:cpp/commonbase.git`、`git@git.dz11.com:cpp/serverframe.git`，均指定 `master`，依赖位于代理仓库 `vendor/git.dz11.com/cpp/`。代理纳入点播H5接入改造；依赖仅按实际IP断点配套，不据vendor关系宣称三库都必改。代理仓库身份已确认，但源码、双栈监听、TLS/AAAA和可信ACL部署仍需核实；不与直播 `dy_gateserverwsproxy` 混为同一仓库。直播Session的IPv4 /24不可套到点播当前精确IP身份。
- 仅将现有H5 WebSocket网关代理升级为外网IPv4/IPv6双栈接入，同时覆盖Gate业务连接和MsgRepeater收弹幕连接。各端自行适配WebSocket IPv6，按端、版本陆续灰度；未适配端保留IPv4，不要求全端同时切换，也不把App/PC固定排除在后续灰度之外。
- dy_msgrepeater是收弹幕链路明确的改造仓库，保持IPv4监听和后端接入；改造真实IP透传、会话字段、连接计数、名单匹配及实际携带用户IP的登录、订阅和心跳路径。分别验证两条连接的外部双栈、内部IPv4、真实IP保真及重连，不以其中一条成功代表整体成功。
- dy_msgrepeaterproxy源码所见是内部广播分发代理，接收Repeater节点登录，不是已确认的外部H5 WebSocket网关代理。内部广播链路仍IPv4；图中代理是逻辑层，不据此断言业务连接与收弹幕连接由同一物理进程承接。
- 代理到Gate、MsgRepeater及内部TCP/RPC、广播分发保持IPv4；Gate和MsgRepeater不增加IPv6监听，但须完整处理用户真实IPv6。RPC invoker IP和服务注册地址全面双栈化不属于本期必改范围。
- 新逻辑以规范化字符串为地址身份；IPv4-mapped归一普通IPv4。通过地址解析判断类型，不按文本长度。
- 用户真实IP是纯地址。规则支持单地址和明确CIDR；单地址输入可省略后缀，内部归一到明确的规则身份，新IPv6单地址等价/128。
- 新IPv6禁言规则复用mute_ip_str，保存明确CIDR范围。旧整数列仅保留历史/协议兼容及原始复合主键定位用途，原生IPv6不转为整数地址。
- 既有IPv4通配符、隐式网段、阈值、匹配语义不变；不能将旧无后缀记录直接解释成单地址。若存在旧原生IPv6，兼容其旧语义，不静默重解释。
- 原有支持IPv4网段的功能/入口对等支持IPv6 CIDR，但Session IP封禁是已确认的单IP例外，按下文执行；原只支持单地址的入口不自动开放网段。操作角色、房间/全局作用域、身份豁免、权限校验不变，不增加只允许后台使用IPv6 CIDR的限制。

## 协议

- WSS 调度新增项：用户明确调度中心会增加 WSS 域名、ipv4、ipv6 配置；Web 调度的 `data.wss[]` 每项在现有 `domain`、`port` 同级新增 `ipv4`、`ipv6`。应以调度中心显式配置为字段来源，不默认让 cgateway-go 运行时通过 DNS 推导；不据此断言当前代码已实现。单地址/列表及缺省值等精确契约尚需在实施前明确。
- 弹幕调度除 HTTP 接口外，还必须覆盖用户确认的 LoginServer→DanmuSchedule RPC→LoginServer→Gate按session单推客户端链路；升级 WSS 入口地址需要同时检查调度响应、Login转换、客户端单推消息及默认/失败回退，不能只改 cgateway-go 返回值。
- 用户已选择客户端单推的兼容方式：在原消息中扩展字段，一条消息同时包含旧字段和新字段，统一下发；老端按旧字段处理，新端可以仅使用新字段。不双推不同消息，不按客户端版本裁剪新字段。原消息类型、旧字段及其语义保持不变；端/版本灰度用于控制实际启用新接入，不是决定是否附带新增字段。旧端忽略未知字段作为本方案的确认前提，不能据此伪称历史客户端测试已经执行。此决定覆盖此前助手提出的“仅给新版本加字段”的建议。
- real_ip保留旧整数ip，新增ip_str。IPv4兼容阶段双写，原生IPv6只发文本，不拿零或代理地址冒充用户地址。Gate有文本则校验使用，非法拒绝，不回退掩盖错误；无文本则兼容旧IPv4整数。
- 传输对端和用户IP分开保存；仅可信代理在登录前设置一次，过滤客户端伪造real_ip消息。
- 心跳保留MI_HeartbeatSetEx类型，新增明确布局版本，不改旧布局大小。消费者按版本、单条大小、实际长度严格解析旧/新格式；PostLogin转内部心跳同步升级。
- 名单接收端先兼容旧/新消息。安全服务只有一个进程实例，可一次切换只发新消息，不双发、不长期维护IPv4/IPv6两套同步通道。
- 新消息同时承载IPv4/IPv6规则，字符串优先，但保留IPv4旧通配语义。黑/白名单分别全量替换；合法空名单也要发送。新协议先解析校验成功再替换。
- 所有实际消费者必须闭环。Security源码发送组包含Gate、Gift、OuterPlatformManager、VideoGate、AliGate；部署及消费实现须核实，不按组名猜测。

## 保留的策略与新增匹配语义

- 不恢复Gift已注释的安全IP黑名单；正在运行的禁言查询仍适配双栈。
- Gift保留(uid, room_id)缓存键、TTL和命中复用；IP变化不额外重查。
- IPv4热度口径不变。原生IPv6按完整地址去重、单IP人数统计及分片，不统一裁为/64。
- IPv6单IP限额首期沿用对应现有单IP参数，不新增一套阈值；旧IPv4网段阈值不能未经判断套到IPv6单地址。
- Location失败不能跳过纯IP表达式；地区条件未知沿已确认的兼容性放行倾向并告警，不扩大成所有条件允许。
- 任一有效禁言规则命中即仍禁言。解禁仅取消指定规则，不自动创建允许例外。永久规则不被限时规则到期掩盖。保留原有角色、权限、白名单机制。
- Session IP封禁继续踢相关存量连接并沿用身份豁免。该功能的IPv6只按规范化后的完整单IP匹配，不支持IPv6网段/CIDR封禁，不按/64或其他前缀聚合；用户此项新决定覆盖此前Session支持IPv6 CIDR的建议。旧IPv4隐式/24行为保持不变。普通Permission禁言不自动变成断连。此限制仅明确用于本轮讨论的Session IP封禁，不能擅自扩大到其他服务已确认的CIDR规则。
- Session 当前 `IPBanTask` 处理 `CTID_GBM_IP_NOTIFY`：通知地址和会话插入/移除索引都调用 `get_ip_subnet()`。默认参数8表示清IPv4低8位，即固定/24，不是/8，也不是任意CIDR解析。IPv6处理分支注释，原始IPv6文本原样作为索引键；不等价于规范化或IPv6子网支持。`qw_kick_session_by_ip`按内存子网索引找集合并逐个踢存量，这条路径本身不是持久化IP名单或未来连接准入策略。现有索引排除owner会话及platform_group高于PRIMARY的会话，双栈改造保留既有纳入规则。
- 名单启动、加载及失败策略沿现有方式，不新增首轮名单未就绪阻断IPv6准入门槛，不扩大为故障策略优化。新协议必要的解析和兼容仍执行。

## 用户提供的DDL约束

- stt_member.mute_room_ip主键(room_id, mute_ip, mute_ip_str)，mute_ip为bigint unsigned。
- stt_member.mute_global_ip以id为主键，唯一键uniq_mute_ip_and_ipstr(mute_ip, mute_ip_str)，mute_ip为int unsigned。
- 两表mute_ip_str为varchar(65) NOT NULL DEFAULT ''；idx_mute_ip_str为普通索引，不是字符串单列唯一约束。
- 整数兼容值为零时不同IPv6文本可共存。不能据此忽略完整身份或文本规范化，也不能假定同文本不同整数值会被唯一约束挡住。
- 仅保存IPv6文本不需扩列/改主键；实施前核验真实生产DDL是否变化。
- mute_global_ip_journal及其他流水表、消费端的实际支持情况未因此得到证明。

## 源码审计定位点

以下是曾核实的静态断点，不是线上事故或永久未修复断言。

- 用户补充关注服务 `dy_socialcontact` 的客户端/上游 `client_ip` 必须支持IPv6，已纳入主方案、明细和测试范围。覆盖实际携带IP的关注、取关、特别关注、提醒及批量入口；复用已有文本参数，核对解析、日志、MQ/流水，不扩展为内部RPC网络双栈化。实际下游消费者和流水DDL尚待核验，不能宣称无须扩列或已通过联调。
- `stt_dy_common/proto/socialcontact_msg.proto` 的 `FollowOperationReq.client_ip`、`RemindOperationReq.client_ip`、`BatchFollowOperationReq.client_ip` 已是bytes文本。`dy_socialcontact/SocialContactServer/follow_room_rpc_task.cpp:78–80`、`follow_user_rpc_task.cpp:76–78` 仍将其 `string_to_ip` 后存入int32_t临时 `_ip`，但同步路径直接复制原文本到 `DBTaskInfo._ip`，由 `sync_mysql_task.cpp:85–93` 写入 `SocialMySQLPb.ip` 并发往 `CTID_SOCIAL_DATA`。先追踪整数临时变量实际用途，不能仅看到32位转换就断言MQ已丢失IPv6。

- 网关调度 HTTP 接口仓库已确认包含 `/Users/sunhuiyong/Documents/workspace/cgateway-go`。`app/http/server.go:17–25` 注册 `/lapi/live/gateway/web/:rid`（GET/POST）、`/gateway/client`（GET/POST）、`/gateway/client2`（GET）、`/gateway/clientRepeater`（GET），后三者同属 `/lapi/live` 前缀。`Client`/`Client2` 注释明确为移动端网关调度及版本2，`ClientRepeater` 为移动端 MsgRepeater 调度。不能仅凭服务端同时注册就断言线上某 App 版本一定使用其中一个，应补客户端调用或请求日志证据。
- `cgateway-go/app/http/handler/gateway/gateway.go` 中 Web 返回 `gateway` 和 `wss`，并将上游 `domain` 覆盖至 `wss[].domain`；Client/Client2 则分别返回地址数组和含 `iplist`/`appa`/缓存连接参数的对象，调用调度函数时用 `_` 丢弃返回的域名，当前没有 Web 的 `wss` 返回结构。各端迁移 WebSocket 时，不能只调整 Web 调度便宣称 App 已获得代理域名；还须明确 App 返回协议与客户端消费方式。

- `dy_login/LoginServer/task/login_task.cpp:565–657` 调用 `DanmuScheduleStub::get_danmu_node_info`，读取现有 `node_domain` 并将 `danmu_list` 编成 `msgiplist`。回调先要求旧 `danmu_list` 非空才读取域名；若扩展后允许只返回WSS地址，不可沿用此门槛丢弃新结果。`:1485–1537` H5 分支实际发送本地代理列表生成的 `msgrepeaterproxylist`，并对整段序列化文本替换默认域名；非H5有调度结果发送 `msgiplist`，无结果回退 `msgrepeaterlist`。新增IPv4/IPv6字段必须被结构化读取和编码，不能只增加RPC字段或继续仅替换域名。
- 实际被调用的公共协议是 `stt_dy_common/proto/danmu_schedule_msg.proto`：响应已有 `node_domain=3`，节点旧字段 `node_ip`/`node_port`；不要仅依据 `dy_danmuschedule/proto/danmu_schedule.proto` 的旧式定义判定当前响应没有域名。`stt_dy_common/netmsg/netmsg_room.h` 的 `MS_RoomMsgRepeaterProxyList` 当前仅编码旧 `ip`、`port` 等项，其载体 `MsgRepeaterStat::m_IP` 为32字节；新增IPv6/域名不得未经长度核验塞入该旧数组。WSS地址描述的是外部代理入口，不改变MsgRepeater内部IPv4监听边界。
- dy_permission/PermissionServer/mute_dao.cpp:1377–1381：房间清理曾按(room_id相同 AND mute_ip相同) OR mute_ip_str相同删除，可能扩大范围。仅加括号仍不能避免同房间IPv6零值误删。保留数据库原始主键，精确定位并做必要状态/版本保护；兼容转换后的mapped文本不能冒充原始键。
- 同文件:57–61：全局IP重载曾仅取invalid_timestamp大于当前时间，遗漏零值永久禁言。验收有效永久记录重载、失效记录不恢复。
- mute_operate_keygen.cpp：互斥曾按整数IP，原生IPv6争同一零键，需字符串身份。
- address_v6.cpp：曾清地址最后字节，IPv4隐式/24、原生IPv6隐式/120；新单地址/CIDR不能无条件裁剪。
- dy_gate/GateServerLib/GateSession.h:366和stt_dy_common/netmsg/netmsg_usercalculator.h：曾有32字节IP数组。心跳复制曾写字符'0'而非NUL，PostLogin转换有越界索引路径。
- dy_userbiz/UserBizServer/msg_task/new_black_user.cpp:203–226：从目标Session同时填dst_ip_int和dst_ip_str；dy_permission/PermissionServer/handle_permission_task.cpp:509–526曾只将整数传Writer。主动操作不能被被动查询改造遗漏。
- dy_login的认证/Token调用、Session建立、响应、PostLogin和所有消费端必须追踪。更长的下游字段不能证明上游没丢地址。
- dy_msgrepeater/MsgRepeaterLib/RepeaterSession.cpp:120–174 曾按整数解析 real_ip，转回IPv4点分字符串后再计数和保存；RepeaterSession.h:113–120,190 有 inet_addr 和 char[32]；RepeaterServerWorker.cpp:533–537,698–701 即使提供字符串计数入口也再调用 inet_addr。字符串函数签名不等于原生IPv6支持，释放连接计数路径也要一起检查。

## 灰度、回滚与验证

- 先提供代理双栈能力，再由各端完成WebSocket IPv6适配并按端、版本逐步放量。通过域名配置、AAAA记录和调度返回策略控制灰度；非灰度及未适配端保留IPv4入口。正常、备用、随机、数据库补齐路径需一致，验证客户端IPv4回退。
- 所有必经消费者先兼容，升级阶段仍用IPv4；上游切换、全链路验证后再开放IPv6。不建设IPv6请求只路由新版消费者的额外机制。
- 先形成放量关闭的双栈兼容基线。开启后最低可回滚版本须处理IPv6协议及历史数据，不能直接回原始IPv4-only版本。
- 灰度异常告警后人工关闭IPv6新入口/调度放量，存量自然排空。首期不建设自动关闭或自动二进制回滚。
- 监听、LB、路由、防火墙、DNS、WSS证书、地址族指标、新旧兼容、启动/重连、全量/空名单、重载/清理、存量踢人纳入验收；内网全面IPv6化仍排除。
- 生产事实需补证：旧原生IPv6记录用法、Location、风控写入方、外部消费者版本、流水DDL/MQ消费者、接入配置和灰度阈值/窗口/责任人。未核实不能写成已验证。
