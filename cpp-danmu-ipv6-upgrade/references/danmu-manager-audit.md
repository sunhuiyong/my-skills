# dy_danmu_manager IPv6 核查

实施前重新检查当前分支、调用关系及实际部署；下列是源码定位，不是线上已验证断言。

## 实际数据链

- 从 dy_msgrepeater 的 RepeaterSession.cpp 的 UserDelayInfo 生产点追到 RepeaterServerWorker::ReportDelayToDanmuMonitor，经 MonitorAgent 到 Manager 的 MsgHandleTask，再到 MetricsShardManager/MetricsCenter。
- stt_common/Monitor/proto/danmu_data.proto 的 UserDelayInfo.ip 已是 string，不默认增加 ip_str 或改变 protobuf 布局。源头仍可能来自短会话数组；Manager下游文本不能修复上游丢失的IPv6。
- 该样本由客户端ping/pong产生，proto注释也说明这一点。danmu_schedule_delay_seconds 的名字不是建连耗时语义的证据；不能据已完成会话的延迟样本计算建连失败率。

## 已见断点和最小改法

- msg_handle_task.cpp 的 MOT_MsgRepeaterConnData 分支把 udi.ip() 转uint32后按旧IP库查ISP；danmu_parse_base::get_isp_by_ip 接uint32，IplibInfo.ip_start亦uint32。需对IPv6另查支持的数据源，并保留旧IPv4省份+ISP口径，不强制重建全部旧IP库。
- include/utility.h 的 ipstring_to_ipint 用 inet_aton，却只检查res<0。非法地址/IPv6返回0，可能继续使用未初始化结果；应严格判断成功。必要时用无网络的本地libc调用验证返回值，而非运行生产服务。
- IpLocationDB/ipdb.cpp 已有AF_INET6解析代码，但配置IpDBFile和server初始化Open曾被注释，且FindCN未接入统计调用。代码存在不代表功能/IPv6数据已启用，须核数据文件、IPv6支持位、标签口径和未知/非法地址处理。
- 需要灰度分族观察时，在延迟指标增加由真实IP解析得到的有限address_family枚举，贯穿MsgHandleTask→MetricsShardManager→MetricsCenter；不使用内部传输地址族，不把原始IP作为Prometheus标签。无IP的聚合在线数/CPU上报不能在Manager中凭空拆成两族。

## 不自动扩大的范围

- danmu_network.cpp 的AF_INET/inet_addr用于内部Repeater节点的TCP登录拨测；代理外部双栈、后端IPv4时保留。外部WSS/TLS/IPv6拨测是另一个需求。
- MsgHandleTask中的InsertConnStatusInfo和BatchInsertConnDetailInfo曾在入口直接return，后续SQL不可达。不以死代码为依据强行恢复写库或要求扩表；真实启用时另核DDL。
- 节点在线数、CPU、负载调权和服务注册地址与用户IPv6分类分开。不要把监控配套改造扩大成自动IPv6关闭、重写调度或全内网双栈。
