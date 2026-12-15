# dy_auth user-info cache invalidation

When explaining `update_member_baseinfo_with_unimportance` and similar UpdateUserInfoDataTask-based writes, distinguish invalidation from write-through cache updates.

- Verify the active branch in `AuthServer/user_info_data_task.cpp`. After a successful DB write, `on_update_user_info_to_db_result` invokes `qw_clear_user_info_to_redis`; ClearUserInfoRedisTask uses Redis DEL for the user's key. Privacy-enabled updates also clear the privacy user-info cache when `_is_modified_privacy_info` is set.
- Follow the read path separately: Redis miss causes a DB lookup, then successful UID-based reads invoke `qw_set_user_info_to_redis` to refill the cache. The mutation does not directly set the new city in Redis.
- Inspect error propagation before equating RPC success with cache success. `on_clear_user_info_to_redis_result` and its privacy counterpart log cache failures but do not replace `_result`; the callback may therefore return DB success even if invalidation failed. Check the `clear user info` FLOW or `clear user info error` ERROR and perform a filtered readback.
- Limit claims to the caches this service actually invalidates. A direct SQL edit bypasses this path; unrelated business/client caches and concurrent stale refills require separate investigation.
