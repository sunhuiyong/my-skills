#!/usr/bin/env bash
set -euo pipefail

readonly LTS_BASE_URL='https://console.huaweicloud.com/lts/rest/v2/059bbf48030026a72fedc01187c0ad8b/groups/2da134ce-ed72-4167-8bca-f3393e364098/streams'
readonly LTS_FLOW_STREAM_ID='8ce669a8-c805-4d2b-a1a3-41ca79ed7c12'
readonly LTS_ERROR_STREAM_ID='824fe037-0af0-4300-9889-b47f76a8bdef'
readonly LTS_RPC_STREAM_ID='566fe025-b5b1-4ed2-b945-5ad0dda8277e'
readonly LTS_MEMBER_FLOW_STREAM_ID='c265a5b9-636f-4471-bad5-bd26f1b4750e'
readonly LTS_MEMBER_ERROR_STREAM_ID='b6ea3e22-294f-46a0-a6e2-948e617fb19b'

usage() {
  printf 'Usage: HUAWEICLOUD_LTS_CFTK=... HUAWEICLOUD_LTS_J_SESSION_ID=... bash query-lts.sh --query QUERY [--stream flow|error|rpc|member-flow|member-error] [--minutes N] [--page-size N]\n'
}

query=''
minutes=15
page_size=200
stream='flow'

while (($#)); do
  case "$1" in
    --query)
      query=${2-}
      shift 2
      ;;
    --minutes)
      minutes=${2-}
      shift 2
      ;;
    --page-size)
      page_size=${2-}
      shift 2
      ;;
    --stream)
      stream=${2-}
      shift 2
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      printf 'Unknown argument: %s\n' "$1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

case "$stream" in
  flow|cpp-flow-log)
    stream_id=$LTS_FLOW_STREAM_ID
    ;;
  error|cpp-error-log)
    stream_id=$LTS_ERROR_STREAM_ID
    ;;
  rpc|cpp-rpc-log)
    stream_id=$LTS_RPC_STREAM_ID
    ;;
  member-flow|cpp-会员服务-flow)
    stream_id=$LTS_MEMBER_FLOW_STREAM_ID
    ;;
  member-error|cpp-会员服务-error)
    stream_id=$LTS_MEMBER_ERROR_STREAM_ID
    ;;
  *)
    printf '%s\n' '--stream must be flow, error, rpc, member-flow, member-error, or the corresponding full stream name' >&2
    exit 2
    ;;
esac

readonly lts_url="${LTS_BASE_URL}/${stream_id}/get-log"

: "${HUAWEICLOUD_LTS_CFTK:?HUAWEICLOUD_LTS_CFTK is required}"
: "${HUAWEICLOUD_LTS_J_SESSION_ID:?HUAWEICLOUD_LTS_J_SESSION_ID is required}"

if [[ -z "$query" ]]; then
  printf '%s\n' '--query is required' >&2
  exit 2
fi

if [[ ! "$minutes" =~ ^[1-9][0-9]*$ ]]; then
  printf '%s\n' '--minutes must be a positive integer' >&2
  exit 2
fi

if [[ ! "$page_size" =~ ^[1-9][0-9]*$ ]] || ((page_size > 200)); then
  printf '%s\n' '--page-size must be an integer from 1 to 200' >&2
  exit 2
fi

command -v curl >/dev/null || { printf '%s\n' 'curl is required' >&2; exit 127; }
command -v jq >/dev/null || { printf '%s\n' 'jq is required' >&2; exit 127; }

end_ms=$(( $(date +%s) * 1000 ))
start_ms=$(( end_ms - minutes * 60 * 1000 ))

payload=$(jq -nc \
  --arg query "$query" \
  --argjson start_time "$start_ms" \
  --argjson end_time "$end_ms" \
  --argjson page_size "$page_size" \
  '{
    isDesc: true,
    isIterative: true,
    pageIndex: 0,
    pageSize: $page_size,
    request_id: "",
    searchType: "init",
    query: $query,
    time_range: {start_time: $start_time, end_time: $end_time},
    user_role: "user",
    is_iterative_query: true,
    sql_timezone: "Asia/Shanghai"
  }')

curl -sS --compressed --fail-with-body \
  "$lts_url" \
  -H 'Content-Type: application/json' \
  -H "Cftk: ${HUAWEICLOUD_LTS_CFTK}" \
  -H "Cookie: J_SESSION_ID=${HUAWEICLOUD_LTS_J_SESSION_ID}" \
  --data-raw "$payload" \
| jq -e '
    if .errorCode != "SVCSTG.ALS.200200" then
      error("LTS query failed: " + ((.errorMessage // .message // .errorCode) | tostring))
    elif (.result | type) != "string" then
      error("LTS response did not contain the encoded result")
    else
      .result | fromjson
    end
  '
