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

## Unindexed fields and embedded key/value data

Fields displayed in a log (for example, `invoker_id`) may be extracted without a searchable index. If LTS reports that the field is unindexed, search an indexed container such as `kv_info` and post-filter the returned raw key/value data.

For `server_name` beginning with `AuthServerReader` and `invoker_id` matching `432` plus exactly three digits, `server_name:AuthServerReader* and kv_info:432*` retrieves candidates. It also matches unrelated UIDs, trace IDs, and other values; it is not the exact final filter. Parse the complete `invoker_id` entry and require `^432[0-9]{3}$` on its value. Do not treat `432*` as a six-digit constraint, or assume quoted wildcard text enforces a key/value relationship. Phrase search does not support wildcards.

Embedded control separators (such as `\u0002` between C++ key/value entries) can affect indexed token boundaries. A bare `kv_info:432001` or a phrase ending at that number can miss a raw `invoker_id=432001` entry that a prefix query returns. Validate a proposed narrower query against a known positive record before treating zero hits as an exclusion. Enumerating bare numeric terms is not a reliable substitute for retrieving prefix candidates and checking their raw keys and complete values. Strip `<HighLightTag>` markup before parsing; it may span a separator and the next key.

Observed for these member logs: `kv_info:"432*<ASCII 0x02>caller_ip"` returned candidates where the invoker entry precedes `caller_ip`. Replace the placeholder with the actual control character, not the literal characters `\\u0002`; encode the query through JSON. This is a format-dependent candidate query, not a universal exact filter. Check every returned `invoker_id`. Avoid adding a sample UID when investigating all affected users: even an indexed `uid` filter missed records found in the complete candidate export. Compare narrower searches against the exported raw fields before relying on their counts. A raw `uid=0` can be a request-context placeholder; locate the target in the request or a uniquely matching trace rather than counting it as an affected account.
