# Feed 红点方案沉淀

## 适用交互
适用于类似 B 站 / 微博关注流的两层红点：
- 首页入口红点显示“最近新增总数”
- 进入关注页后首页入口红点立即消失
- 关注页里每个目标仍保留自己的红点和未读数
- 进入某个目标后只清这个目标，不影响其他目标

## 关键语义
不要把两层红点混成一个 unread_count。

必须拆成：
1. **首页入口边界**：例如 `home_last_open_event_seq`
2. **目标级边界**：例如 `last_read_target_seq`

推荐序列：
- `publish_event_seq`：全局发布事件号，服务首页入口 badge
- `target_seq`：目标内部顺序号，服务目标级未读边界

## 推荐持久层角色分工
- `feed_target_post_xx`：事实表
- `feed_target_counter_xx`：目标聚合计数 / 最新时间 / 最新 seq
- `user_follow_target_xx`：关注关系
- `user_feed_home_state_xx`：首页入口状态
- `user_target_feed_state_xx`：用户对目标的已读边界
- `feed_outbox_event_xx`：异步 fanout / 补偿事件

## 推荐 Redis 结构
- `feed:badge:v1:{uid}`：HASH，首页入口 badge
- `feed:targets:z:v1:{uid}`：ZSET，有未读目标集合，score = latest_publish_at
- `feed:targets:cnt:v1:{uid}`：HASH，field = target_id，value = unread_count
- `feed:targets:snap:v1:{uid}`：HASH，field = target_id，value = latest_target_seq

## 读写路径建议
### 发布动态
1. 写事实表
2. 更新目标 counter
3. 写 outbox
4. 异步只 fanout 热用户 Redis
5. 冷用户访问时懒重建

### 用户进入关注页
1. GET unread targets，返回 `snapshot_event_seq`
2. POST open inbox，推进 `home_last_open_event_seq`
3. 清首页入口 badge
4. 不动任何目标级边界

### 用户进入目标详情
1. GET target items，返回 `snapshot_target_seq`
2. POST mark-read
3. 推进 `last_read_target_seq`
4. 删除该目标 Redis 未读缓存

## API 设计提醒
当用户要求 ToC API 时，至少给出：
- `GET /feed/inbox/badge`
- `GET /feed/inbox/targets`
- `POST /feed/inbox/open`
- `GET /feed/targets/{target_id}/items`
- `POST /feed/targets/{target_id}/mark-read`

每个接口都应写：
- 入参
- 返回字段
- 字段注释
- 幂等规则
- snapshot 边界的来源与推进方式

## 高并发策略
不要在 publish 时对所有 follower 做全量持久 fanout。

推荐：
- 热用户：异步 fanout 到 Redis
- 冷用户：读取时基于 MySQL counter + user state 懒重建
- 超大 V：只强推热用户缓存，其余读时合并

## 易错点
1. 把首页 badge 错当成“当前全量剩余未读总数”
2. 把进入关注页和进入目标详情混成同一次 read
3. 目标列表排序没有独立使用 `latest_publish_at`
4. 没有显式保存缓存快照上界，导致 badge 与详情不一致
