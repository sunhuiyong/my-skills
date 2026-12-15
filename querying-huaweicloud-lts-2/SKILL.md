---
name: querying-huaweicloud-lts
description: Use when querying Huawei Cloud LTS / 线上日志 / 查日志, including C++ process logs (cpp-all-log), per-UID or per-room log trails, slow RPCs, and 异常日志 defined as error types absent from yesterday's 24-hour baseline. Always query through scripts/query-lts.sh; never write ad-hoc LTS request code.
---

# Querying Huawei Cloud LTS

## Hard rules

1. Query LTS only with `scripts/query-lts.sh`. Do not write temporary scripts, wrappers, or inline `curl`/`python` that call the LTS endpoint or parse the cURL. If the script lacks a capability, extend `scripts/` (and its tests) instead.
2. Pass credentials with `--from-clipboard` or `--curl-file FILE|-`, never by pasting values into commands. Run `scripts/check-session.sh` first when the clipboard state is unknown; it reports field presence only.
3. Use `--since/--until` (Asia/Shanghai wall-clock) for fixed windows and `--summary` (optionally `--fields a,b,c`, `--sample N`) to keep output small. Do not hand-compute epoch milliseconds or hand-strip `<HighLightTag>`.
4. Query `flow` and `error` as separate streams when the question is about both ordinary behavior and failures.
5. Every answer cites the stream, window (Asia/Shanghai), exact query, `totalHits`, returned count, and `isComplete`.

Standard invocation (Zed's terminal forbids `$(...)`/`$VAR`, so no shell substitution is needed or allowed):

```bash
bash scripts/check-session.sh
bash scripts/query-lts.sh --from-clipboard --stream flow \
  --query 'server_name:FansBadgeServer* and give_user_extra_add_buf and 492274344' \
  --since '2026-11-07 19:40' --until '2026-11-07 20:00' \
  --summary --fields timestamp,server_name,msg
```

Query the configured `cpp-all-log` streams through the Huawei Cloud console endpoint. Stream IDs and routing headers are stored in `scripts/query-lts.sh`. Authentication uses the `cftk` request header, `J_SESSION_ID`, and the browser's `J_SESSION_REGION` when present. Login region can differ from the log service region.

## Execution mode

Use `scripts/query-lts.sh` as the default query path. When credentials are missing or rejected, identify the missing fields and ask the user for a current copied cURL or session values, then wait for that input. A log-query request or repository name does not authorize browser fallback: do not enumerate/open browser tabs, start Edge, invoke Computer Use, or attempt single sign-on to obtain a session automatically.

Read the clipboard only when the user explicitly says the request or credentials are there; use `scripts/check-session.sh` to report field presence rather than clipboard contents. Use browser search/download only when the user explicitly requests that method; then read [references/browser-query.md](references/browser-query.md).

For a repository address, name, or local path, first use local build targets and source entrypoints to identify the service/process-name prefix. For example, the `dy_login` build target is `LoginServer`, so `server_name:LoginServer*` is a candidate process filter. Verify returned process names and production log paths. Query ConfigCenter through its CLI only if service/process identity remains ambiguous or exact deployed process IDs are needed; missing ConfigCenter credentials alone need not block a log query whose service filter is already established.

## Session input

Accept session values directly or a browser **Copy as cURL** command. `--from-clipboard` / `--curl-file` (via `scripts/lib-session.sh`) already implement the extraction rules below and override any environment values; do not re-implement them. When a copied cURL is provided:

- Extract `cftk` from the `cftk:` request header case-insensitively. Do not substitute the `cftk` or `console_cftk` Cookie values, and ignore the empty `cf2-cftk` header.
- Extract `J_SESSION_ID` and `J_SESSION_REGION` from `-b`, `--cookie`, or a `Cookie:` header. Ignore other Cookies. Do not replace the login region with the `region:` header: the former selects the session context; the latter routes the log request. For example, login region `cn-south-1` and log region `cn-north-4` can both be correct.
- If the copied request has an `AgencyId` header, pass its value as `HUAWEICLOUD_LTS_AGENCY_ID` to override the saved default. This selects the current delegated account; a stale agency can cause 403 even with valid session values.
- Unwrap Markdown links such as `[https://…](https://…)` and remove presentation escaping before reading the URL. Use its project, group, and stream IDs to identify the matching saved stream alias when useful.
- Do not execute the pasted cURL verbatim. Reconstruct the request through `scripts/query-lts.sh`. Preserve timestamps when they express the requested investigation window; otherwise use the user's requested window or the default. If the URL identifies a project/group outside the saved configuration, report that mismatch instead of querying a different source silently.

Treat extracted session values as ephemeral secrets: use them only for the current investigation, never save them to files, and never repeat them in the final response. Do not use shell tracing or print request headers. Raw logs can also contain credentials; keep evidence excerpts limited to relevant fields.

## Workflow

1. Extract available session values from the user's input before asking for anything. Missing `cftk` or `J_SESSION_ID` requires those values. If only those two were supplied, a query can be attempted without login region; on 401, first request `J_SESSION_REGION` from the same browser request. If that context is already supplied, use it before concluding that credentials need refreshing.
2. Select the query mode and stream from the user's intent:
   - For “异常日志”, “新增错误”, or requests to exclude yesterday's error types, read [references/anomaly-query.md](references/anomaly-query.md) and follow its baseline-comparison workflow. Ordinary error-log requests remain unfiltered error queries.
   - For slow RPC or slow-query investigation across any service, use `--stream rpc`. It selects `cpp-rpc-log`.
   - For 会员服务, use `--stream member-error` for errors and `--stream member-flow` for ordinary runtime or flow logs. These select `cpp-会员服务-error` and `cpp-会员服务-flow`.
   - For other services, use `--stream error` for errors and `--stream flow` for ordinary runtime or flow logs. These select `cpp-error-log` and `cpp-flow-log`; `flow` is the default.
   Do not add `log_level:error` merely to compensate for querying the wrong stream.
3. Translate the requested log condition into LTS syntax:
   - For flow and error streams, start with `server_name:<process-name>`.
   - For `cpp-rpc-log`, filter a particular process with `server_id:<process-id>`. Interpret `SlowRPCResponse` as the slow RPC duration in milliseconds; larger values are slower. Do not assume `server_name` is available in this stream.
   Combine additional constraints with `and`. Read [references/query-syntax.md](references/query-syntax.md) before constructing anything beyond a simple field match. A field visible in results is not necessarily indexed. If `invoker_id` is unindexed, retrieve candidates through `kv_info`, then check the actual key and complete value in each returned log.
4. Resolve `scripts/query-lts.sh` relative to this file and invoke it. Preferred credential path is `--from-clipboard` (or `--curl-file FILE|-`); the script extracts the `cftk` header, `J_SESSION_ID`, `J_SESSION_REGION` and `AgencyId` internally and never prints them. Environment variables remain supported when the user supplies raw values:

```bash
bash scripts/query-lts.sh --from-clipboard \
  --stream error \
  --query 'server_name:MonitorWriterServer94' \
  --minutes 15 --summary

# raw values instead of a cURL
HUAWEICLOUD_LTS_CFTK='<cftk>' HUAWEICLOUD_LTS_J_SESSION_ID='<J_SESSION_ID>' \
HUAWEICLOUD_LTS_J_SESSION_REGION='<J_SESSION_REGION from Cookie>' \
bash scripts/query-lts.sh --stream error --query 'server_name:MonitorWriterServer94' --minutes 15
```

   For a fixed window use `--since 'YYYY-MM-DD HH:MM[:SS]' --until '...'` (Asia/Shanghai; both required, not combinable with `--minutes`/`--start-ms`). `--start-ms`/`--end-ms` (13-digit epoch milliseconds, start < end) remain available. When making multiple queries for one investigation, resolve a relative window such as “last 30 minutes” once and reuse the same explicit start/end for totals, error-code counts, and samples. The script supplies the saved `region`, `X-TARGET-SERVICES`, and `AgencyId` headers; omit irrelevant browser headers. It uses `--data-binary` and checks HTTP status directly for compatibility with older curl.

5. Bound terminal output. `--summary` prints `totalHits`, `totalSize`, `isComplete`, `returned` and `--sample N` (default 3) compact logs with the JSON in `content` merged in, `__*` internals dropped and highlight tags stripped; `--fields a,b,c` keeps only those fields. Without `--summary` the script emits the full decoded response (logs in `resultList`); trim it with `jq` if needed:

```bash
... | jq '{totalHits, totalSize, isComplete, sample: .resultList[:20]}'
```

6. Report the selected stream, searched time window and timezone, exact query, `totalHits`, returned count, and relevant log evidence. A successful request with an empty `resultList` means no returned matching logs; a failed query does not establish zero matches. If `isComplete` is false, the query is incomplete and cannot establish full coverage. When `totalHits` exceeds the returned count, state that the response is only the first page, even if `isComplete` is true; do not invent continuation behavior.

   For requests for all logs, use an observed pagination protocol or split the same fixed window into smaller time intervals and check counts for each interval. Deduplicate overlapping boundaries using log identity; if an interval still exceeds the page limit, disclose the unresolved gap. Candidate matches from a broad `kv_info` search need exact post-filtering. For user modification investigations, distinguish attempted requests, confirmed writes, cache population, and reads; report old/new values only where evidence records them.

## Defaults and failures

- Default stream: `cpp-flow-log`; default window: latest 15 minutes; default page size: 200.
- `401` can result from missing login-region context as well as invalid/expired credentials. Check `J_SESSION_REGION` first; if the complete request still fails, obtain refreshed values from one browser request. Repeating the same rejected request is not a new diagnostic.
- `400` with `Region service relation not found` or `region:null` is a routing failure; check the service-region and target-service headers. Diagnose other 400s from their error details instead of automatically blaming `cftk`.
- An unindexed-field error requires a query change, not renewed credentials. Transport failures and HTML error pages are not empty log results. The script reports HTTP status before decoding the JSON wrapper.
- The success wrapper uses `errorCode: SVCSTG.ALS.200200`; the script rejects other application-level results.

Run `bash scripts/test-query-lts.sh` after any change under `scripts/` for offline regression checks (it needs only bash, curl-mock, jq, grep; no real credentials). Validate real request behavior with a bounded read-only query when a current session is available; never place real credentials in tests.
