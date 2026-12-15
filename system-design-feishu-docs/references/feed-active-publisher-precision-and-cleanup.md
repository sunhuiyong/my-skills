# Feed active-publisher precision + stable-boundary cleanup

适用场景：
- follow unread / 关注流未读统计类设计
- 活跃目标集合只需要秒级索引即可
- 查询阶段仍需要精确 `latest_feed_time_ns`
- 统计窗口不要求“严格最近 7×24 小时”，而接受“按自然日稳定边界”的近 7 天
- 用户明确希望降低清理频率，例如改成每天一次

## 1. 设计结论

当用户要求：
- `score` 继续用秒，不必提升到微秒
- 7 天边界改成“当天 0 点前推 7 天”

推荐结构为：

### 活跃发布者索引
- key: `feed:active_publishers`
- type: `ZSET`
- member: `publisher_id`
- score: `latest_feed_time_sec`

### 活跃发布者精确真值
- key: `feed:active_publishers:meta`
- type: `HASH`
- field: `publisher_id`
- value: `latest_feed_time_ns`

含义：
- `ZSET` 只承担候选过滤与过期扫描
- `HASH` 才是查询与短路判断使用的精确时间真值

## 2. 为什么不能只存一个秒级 ZSET

如果查询侧要做：

```text
if readProgressNs >= latestActiveTimeNs => 直接判定无未读
```

那就必须拿到精确 `latestActiveTimeNs`。秒级 score 不足以支撑这个判断。

所以正确拆法是：
- ZSET: 秒级索引
- HASH: 纳秒真值

## 3. 查询边界：自然日稳定边界

不要每次查询使用滚动 `now - 7d`。

统一改成：

```text
cutoff = 当天 0 点前推 7 天
```

例如：
- 当前时间：`2026-06-09 15:04`
- cutoff：`2026-06-02 00:00:00`

好处：
- 边界稳定，不会随每次请求抖动
- 查询与清理共享同一套 cutoff 规则
- 清理任务可以降频到每天一次

代价：
- 语义从“严格最近 7×24 小时”变成“自然日近 7 天”
- 实际窗口会比滚动 7 天最多多接近 24 小时

## 4. 更新策略：只前进，不回退

MQ 发布事件更新活跃时间时，不能直接盲写。

应使用 Lua 原子 upsert：

输入：
- `publisher_id`
- `latest_feed_time_ns`
- `latest_feed_time_sec`

逻辑：
1. 从 `feed:active_publishers:meta` 读取旧 `old_ns`
2. 若 `old_ns >= new_ns`，直接忽略
3. 否则原子执行：
   - `HSET meta[publisher_id] = new_ns`
   - `ZADD zset new_sec publisher_id`

目的：
- 处理 MQ 乱序
- 处理重复投递
- 避免新值被旧事件覆盖回退

## 5. 清理策略：不能盲删，必须条件删除

如果清理流程只是：
1. 扫描过期 member
2. `ZREM`
3. `HDEL`

那么并发更新时会有竞态：
- 清理线程基于旧快照判断过期
- 更新线程写入了新的活跃时间
- 清理线程再把新写入的数据删掉

所以清理必须改成 compare-and-delete。

### 推荐流程
1. `ZRANGEBYSCORE zset -inf (cutoffSec LIMIT 0 batchSize)` 找过期候选
2. `HMGET meta candidates...` 读取每个候选当前 `expected_old_ns`
3. 对每个候选执行 Lua 条件删除：
   - 若当前 `meta` 中的值已经变化，跳过
   - 若当前值对应秒级时间已不早于 cutoff，跳过
   - 仅当“值仍是旧值且仍过期”时，执行 `HDEL + ZREM`

### 设计原则
- 宁可晚删，不可误删
- 清理在并发下允许“本轮没删掉，后续再删”
- 但不能把刚更新的新活跃状态删掉

## 6. 查询路径建议

查询活跃目标时：
1. 先按 `cutoffSec` 从 `ZSET` 取活跃 publisher 列表
2. 再从 `HASH` 批量取 `latest_feed_time_ns`
3. 返回 `target_id -> latest_feed_time_ns`

在 unread rebuild 阶段先做：

```text
if readProgressNs >= latestActiveTimeNs:
    skip target
```

然后再计算：

```text
thresholdNs = max(
  followTimeNs,
  featureOnlineTimeNs,
  readProgressNs,
  cutoffNs,
)
```

## 7. TTL 调整

当窗口改成“自然日稳定边界”后，`readProgress` TTL 不能机械保持 7×24 小时。

原因：
- 查询窗口在一天内可能覆盖接近 8 天
- 若 `readProgressTTL = 7d`，会出现窗口内数据仍参与统计，但已读边界先过期的问题

推荐：
- `ReadProgressTTL = 8d`

其他：
- `UnreadCacheTTL` 可继续短 TTL（例如 30s）
- 活跃发布者两个共享 key 不适合设置整 key TTL，应使用定时 member 级清理

## 8. 定时任务频率

当使用稳定自然日边界时：
- 清理任务改成每天一次即可
- 典型触发时间：`00:05`

避免卡在 `00:00:00`，给任务调度和系统抖动留余量。

## 9. 落地提示

如果功能尚未上线：
- 不需要考虑旧 key 迁移
- 不需要兼容历史秒级结构
- 可以直接按双结构上线

如果用户明确说“先简单落地”，这是一个很好的折中：
- 不引入独立状态表
- 不把 zset score 提到微秒
- 用秒级索引 + ns 真值 + Lua 保证正确性
- 复杂度和正确性比较平衡
