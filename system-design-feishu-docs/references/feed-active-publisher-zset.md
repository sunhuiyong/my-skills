# Feed active-publisher ZSET + batch mark-read pattern

适用场景：
- 未读统计窗口严格限制为最近 7 天
- 用户希望先做最小可上线版本
- 不想额外维护独立的发布者状态表/聚合表
- 同时需要“批量查询未读统计 + 批量标记已读”两类接口

## 1. 核心结构

### 动态事实表
- `post_id` / `feed_id`：动态唯一 ID
- `publisher_id`：目标 ID
- `create_time_ns`：动态创建纳秒时间
- 查询未读与标记已读都统一依赖 `create_time_ns`

### Redis 活跃目标集合
- key: `feed:active_publishers:7d`
- type: `ZSET`
- member: `publisher_id`
- score: `latest_create_time_ns`
- 用途：过滤最近 7 天没发动态的目标，避免无谓回查动态表

### Redis 已读进度
- key: `feed:read:v1:{uid}`
- type: `HASH`
- field: `target_id`
- value: `read_time_ns|mark_read_at`
- TTL: `7d`

### Redis 查询短缓存
- key: `feed:unread:v1:{uid}`
- type: `HASH`
- field: `target_id`
- value: `unread_count|latest_feed_id`
- TTL: `10s`

## 2. 查询路径
1. 请求入参：`uid + targets[]`
2. HMGET `feed:read:v1:{uid}`，拿到各目标 `read_time_ns`
3. 用活跃 ZSET 过滤最近 7 天有动态的目标
4. 对活跃目标批量查询动态事实表：
   - 查最新 `latest_feed_id`
   - 统计 `create_time_ns > effective_start_time_ns` 的未读数
5. 组装 `infos[target_id] = {unread_feed_count, latest_feed_id}`
6. 汇总 `updated_target_count`

## 3. 批量标记已读路径
1. 请求入参：`uid + items(target_id, latest_feed_id)[]`
2. 按 `latest_feed_id` 批量回查动态事实表，拿到 `publisher_id + create_time_ns`
3. 校验 `publisher_id == target_id`
4. 按目标执行：`read_time_ns = max(old_read_time_ns, create_time_ns)`
5. 删除或覆盖对应 `feed:unread:v1:{uid}` 短缓存
6. 返回 `marked_target_count`

## 4. 关键约束
- 不让调用方直接传时间戳，统一由服务端做 `feed_id -> create_time_ns` 转换
- `feed_id` 若被用户明确指定为字符串，则对外 proto 与文档必须统一用 `string`
- 已读边界必须单调推进，不能回退
- 目标归属必须校验，防止错误地把别的目标的动态推进到当前目标

## 5. 定时清理
```text
cron: every 10 min
cutoff_ns = now_ns - 7d
ZREMRANGEBYSCORE feed:active_publishers:7d -inf cutoff_ns
```

作用：
- 保持 ZSET 规模受控
- 保证活跃集合严格对应最近 7 天窗口
- 避免把窗口外目标带入查询主链路
