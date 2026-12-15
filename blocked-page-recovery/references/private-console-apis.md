# Private console API recovery and verification

## When to Use

Use when testing or recovering an authenticated console API request, especially private log queries that public fetchers cannot access.

## Safety boundary

- Treat authenticated console/log APIs as private, not public webpages. Skip archives, public renderers, generic proxies, and search engines for authenticated requests; otherwise private credentials or logs could reach unrelated services.
- Call only the exact authorized HTTPS origin. Do not follow authenticated redirects to a different host.
- Keep session cookies and CSRF values out of saved scripts, reports, debug output, and skills. Prefer an existing authorized browser session; if using credentials supplied for the request, keep them in process memory and never repeat them in reports.
- Preserve the user's target stream, region, query, page size, and time range for a connectivity test. Do not broaden the query or change the environment silently. A log-query POST can be read-only; do not confuse it with account-recovery or other business mutation RPCs.
- Inspect response structure and counts before printing log text. Log payloads may contain passwords, session cookies, bearer tokens, phone numbers, and other sensitive fields. Prefer whitelisted metadata or sanitized excerpts.

## Huawei Cloud LTS console get-log

The console request may use a path shaped as:
`https://console.huaweicloud.com/lts/rest/v2/<project>/groups/<group>/streams/<stream>/get-log`

Reuse a user-provided current request contract rather than assuming the public LTS API has the same headers or body. Console requests may include CSRF/session authentication, agency ID, region/projectname, referer, and x-target-services. Do not invent session values.

A captured query body uses `isDesc`, `isIterative`, `pageIndex`, `pageSize`, `request_id`, `searchType`, `query`, `time_range.start_time`, `time_range.end_time`, `user_role`, `is_iterative_query`, and `sql_timezone`. Convert epoch milliseconds with tools and preserve the requested timezone.

Verification steps:
1. Send the authorized read-only query with a timeout and without printing request credentials.
2. Check HTTP status and content type, then decode outer JSON. HTTP 200 alone does not prove log retrieval succeeded.
3. Inspect `errorCode`, `isQueryComplete`, `remainIterationCount`, and `result`.
4. If `result` is a string, JSON-decode it again. The decoded result may contain `resultList`, `resultStream`, `scrollId`, `totalHits`, `totalSize`, `isComplete`, and `remainIterationCount`.
5. Count `resultList` programmatically. Distinguish fetched page size from `totalHits`; do not call one page all matching logs. A zero keyword-match count on an unfiltered page does not prove the keyword never occurs in the whole time range.
6. Save only sanitized verification metadata and report real returned counts. For a targeted investigation, obtain the UID/time range and filter server-side rather than assuming a small unfiltered page represents the entire stream.

C++ member-service log investigation: `update_member_nickname` is the business log label for nickname changes. Relevant result-log fields include UID, new nickname, result, caller_ip, invoker_id, appid, req_src, and RPC sequence ID. Entry logs can use a top-level UID of 0, so a UID-only metadata filter may miss the entry; examine the actual logging code before choosing filters.
