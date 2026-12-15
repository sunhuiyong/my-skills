---
name: querying-huaweicloud-lts
description: Use when 查询华为云 LTS 日志、账号修改恢复记录或慢 RPC。
---

# Querying Huawei Cloud LTS

Query the configured `cpp-all-log` streams through the Huawei Cloud console endpoint. The stream IDs are stored in `scripts/query-lts.sh`. The bundled script uses the `cftk` request header and `J_SESSION_ID` cookie as a minimal request, but some authorized console contexts also require other Cookies and routing headers. A minimal request returning 400/401 does not prove the user's original cURL has expired; verify the original authorized request context before requesting new credentials. See [references/console-context-and-audits.md](references/console-context-and-audits.md).

## When to Use

Use for authorized Huawei Cloud LTS console log queries, including C++ FLOW/ERROR logs, account-change and recovery audits, and slow RPC investigations. Prefer this skill when the user supplies a browser cURL or asks to verify service behavior from logs.

## Session input

Accept either the two session values directly or a browser **Copy as cURL** command. When a copied cURL is provided:

- Extract `cftk` from the `cftk:` request header case-insensitively. Do not substitute the `cftk` or `console_cftk` Cookie values, and ignore the empty `cf2-cftk` header.
- Extract `J_SESSION_ID` from `-b` or `--cookie` for the minimal script request. Retain the original Cookie/header context only in process memory until verification is complete; do not permanently discard other context before the minimal request succeeds.
- Unwrap Markdown links such as `[https://…](https://…)` and remove presentation escaping before reading the URL. Use its project, group, and stream IDs to identify the matching saved stream alias when useful.
- Do not execute the pasted cURL verbatim. Reconstruct a read-only request to the exact authorized HTTPS origin. Prefer the bundled minimal script; if it fails but the user supplied a previously working full request, test that full context in memory with its original stream/query/time range before changing the investigation range. Preserve necessary console routing headers and Cookies, without writing credentials to scripts, reports, or skills.

Treat extracted session values as ephemeral secrets: use them only for the current query, never save them to files, and never repeat them in the final response.

## Workflow

1. Obtain `cftk` and `J_SESSION_ID` directly or extract them from the supplied copied cURL. Ask for fresh values only when required values are unavailable or the full authorized request context is rejected; a failed stripped-down request alone is insufficient.
2. Select the stream from the user's intent:
   - For slow RPC or slow-query investigation across any service, use `--stream rpc`. It selects `cpp-rpc-log`.
   - For 会员服务, use `--stream member-error` for errors and `--stream member-flow` for ordinary runtime or flow logs. These select `cpp-会员服务-error` and `cpp-会员服务-flow`.
   - For other services, use `--stream error` for errors and `--stream flow` for ordinary runtime or flow logs. These select `cpp-error-log` and `cpp-flow-log`; `flow` is the default.
   Do not add `log_level:error` merely to compensate for querying the wrong stream.
3. Translate the requested log condition into LTS syntax:
   - For flow and error streams, start with `server_name:<process-name>`.
   - For `cpp-rpc-log`, filter a particular process with `server_id:<process-id>`. Interpret `SlowRPCResponse` as the slow RPC duration in milliseconds; larger values are slower. Do not assume `server_name` is available in this stream.
   Combine additional constraints with `and`. Read [references/query-syntax.md](references/query-syntax.md) before constructing anything beyond a simple field match.
4. Resolve `scripts/query-lts.sh` relative to this file and invoke it with the credentials in environment variables:

```bash
HUAWEICLOUD_LTS_CFTK='<cftk>' \
HUAWEICLOUD_LTS_J_SESSION_ID='<J_SESSION_ID>' \
bash scripts/query-lts.sh \
  --stream error \
  --query 'server_name:MonitorWriterServer94' \
  --minutes 15
```

5. Bound terminal output while inspecting results. The script emits the decoded inner response, where logs are in `resultList`:

```bash
... | jq '{totalHits, totalSize, isComplete, sample: .resultList[:20]}'
```

6. Report the selected stream, searched time window, exact query, `totalHits`, returned count, and relevant log evidence. A successful request with an empty `resultList` means no matching logs. When `totalHits` exceeds the returned count, state that the response is only the first page; do not invent continuation behavior.

For phone-change investigations, also read [references/phone-flow-audits.md](references/phone-flow-audits.md) before interpreting `pphone` or claiming an old phone was recorded.

## Defaults and failures

- Default stream: `cpp-flow-log`; default window: latest 15 minutes; default page size: 200.
- `401` means that particular request was not authenticated. First verify full original context if available. Only after that also fails should fresh session values be requested.
- `400` with the minimum request commonly means `cftk` is absent, stale, or incorrect.
- The success wrapper uses `errorCode: SVCSTG.ALS.200200`; the script rejects other application-level results.
