# Boolean State Truth Table

Use this when business status is derived from two boolean fields and readers might confuse a base flag with a submode flag.

## Pattern

Given:
- `is_live`: base live/open flag
- `is_video_live`: loop/rotation submode flag

Document with an explicit mapping:

| is_live | is_video_live | Business state | Notes |
|---|---|---|---|
| false | false | 未开播 | normal |
| true | false | 直播中 | base live without loop/rotation |
| true | true | 轮播 | submode of live |
| false | true | 异常数据 | violates expected implication |

## Comment-writing guidance

Prefer:
- `is_live`: 开播标记；true 表示已开播（包含普通直播和轮播），false 表示未开播
- `is_video_live`: 轮播标记；true 表示轮播中；正常情况下该值为 true 时，`is_live` 也应为 true

If there is a summary section, add a one-paragraph state rule above the field list so readers do not infer semantics from field names alone.

## Keep these synchronized
- message / struct summary comments
- field comments
- enum / bitmask comments that request or expose the same fields
- any higher-level API description that names the resulting business statuses
