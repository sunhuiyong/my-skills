# Huawei Cloud LTS query syntax

Official reference: https://support.huaweicloud.com/usermanual-lts/lts_05_0111.html

Use this reference when translating a user's conditions into the request payload's `query` value.

## Common forms

| Intent | Syntax |
|---|---|
| Match a field | `key:value` |
| Match a C++ process | `server_name:AliGateServerWsProxy159` |
| Require both | `server_name:AliGateServerWsProxy159 and module_name:OnClose` |
| Either value | `server_name:ProcessA or server_name:ProcessB` |
| Exclude a value | `not log_level:debug` |
| Preserve phrase order | `msg:#"websocket net handle close"` |
| Prefix wildcard | `server_name:AliGateServerWsProxy*` |
| Numeric comparison | `cost_time_ms>=100` |
| Numeric interval | `cost_time_ms in [100 500]` |
| Empty field | `request_id:""` |
| Missing field | `not request_id:*` |

Multiple bare terms default to `and`. Use parentheses to make mixed `and`/`or` intent explicit.

Quote field names or values containing spaces, colons, or reserved keywords. `and`, `or`, and `not` require surrounding spaces. `in` must be lowercase. Wildcards `*` and `?` cannot begin a term; `?` only acts as a wildcard when it is not configured as a tokenizer. Phrase search `#"..."` preserves token order and does not support wildcard matching.

Field search requires the field to be indexed. For C++ logs, prefer `server_name` for the process name and add `module_name`, `log_level`, `tid`, `uid`, or a `msg` condition only when the user needs narrower results.
