#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=lib-session.sh
source "$script_dir/lib-session.sh"

readonly LTS_BASE_URL='https://console.huaweicloud.com/lts/rest/v2/059bbf48030026a72fedc01187c0ad8b/groups/2da134ce-ed72-4167-8bca-f3393e364098/streams'
readonly LTS_FLOW_STREAM_ID='8ce669a8-c805-4d2b-a1a3-41ca79ed7c12'
readonly LTS_ERROR_STREAM_ID='824fe037-0af0-4300-9889-b47f76a8bdef'
readonly LTS_RPC_STREAM_ID='566fe025-b5b1-4ed2-b945-5ad0dda8277e'
readonly LTS_MEMBER_FLOW_STREAM_ID='c265a5b9-636f-4471-bad5-bd26f1b4750e'
readonly LTS_MEMBER_ERROR_STREAM_ID='b6ea3e22-294f-46a0-a6e2-948e617fb19b'

usage() {
  cat <<'EOF'
Usage: bash query-lts.sh --query QUERY [options]

Credentials (one of):
  --from-clipboard          parse a copied browser cURL from the clipboard
  --curl-file FILE|-        parse a copied browser cURL from FILE or stdin
  env HUAWEICLOUD_LTS_CFTK, HUAWEICLOUD_LTS_J_SESSION_ID [, HUAWEICLOUD_LTS_J_SESSION_REGION, HUAWEICLOUD_LTS_AGENCY_ID]

Stream:  --stream flow|error|rpc|member-flow|member-error   (default flow)
Window (one of):
  --minutes N                          latest N minutes (default 15)
  --since 'YYYY-MM-DD HH:MM[:SS]' --until '...'   Asia/Shanghai wall-clock time
  --start-ms N --end-ms N              13-digit epoch milliseconds, start < end
Output:
  --page-size N             1..200 (default 200)
  --summary                 totalHits/returned/isComplete + compact samples (highlight tags stripped)
  --sample N                samples shown by --summary (default 3)
  --fields a,b,c            with --summary, keep only these log fields in samples
EOF
}

# to_epoch_ms 'YYYY-MM-DD HH:MM[:SS]' (Asia/Shanghai) -> epoch milliseconds
to_epoch_ms() {
  local s=$1 sec
  local re_min='^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}$'
  local re_sec='^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}$'
  if [[ "$s" =~ $re_min ]]; then s="${s}:00"; fi
  [[ "$s" =~ $re_sec ]] || return 1
  s=${s/T/ }
  sec=$(TZ=Asia/Shanghai date -j -f '%Y-%m-%d %H:%M:%S' "$s" +%s 2>/dev/null || TZ=Asia/Shanghai date -d "$s" +%s 2>/dev/null) || return 1
  printf '%s000' "$sec"
}

query=''
minutes=15
page_size=200
stream='flow'
start_ms=''
end_ms=''
since=''
until_time=''
minutes_explicit=false
curl_source=''
summary=false
sample=3
fields=''

while (($#)); do
  case "$1" in
    --query) query=${2-}; shift 2 ;;
    --minutes) minutes=${2-}; minutes_explicit=true; shift 2 ;;
    --start-ms) start_ms=${2-}; shift 2 ;;
    --end-ms) end_ms=${2-}; shift 2 ;;
    --since) since=${2-}; shift 2 ;;
    --until) until_time=${2-}; shift 2 ;;
    --page-size) page_size=${2-}; shift 2 ;;
    --stream) stream=${2-}; shift 2 ;;
    --from-clipboard) curl_source=clipboard; shift ;;
    --curl-file) curl_source=${2:?--curl-file needs FILE or -}; shift 2 ;;
    --summary) summary=true; shift ;;
    --sample) sample=${2-}; shift 2 ;;
    --fields) fields=${2-}; shift 2 ;;
    --help|-h) usage; exit 0 ;;
    *)
      printf 'Unknown argument: %s\n' "$1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

case "$stream" in
  flow|cpp-flow-log) stream_id=$LTS_FLOW_STREAM_ID ;;
  error|cpp-error-log) stream_id=$LTS_ERROR_STREAM_ID ;;
  rpc|cpp-rpc-log) stream_id=$LTS_RPC_STREAM_ID ;;
  member-flow|cpp-会员服务-flow) stream_id=$LTS_MEMBER_FLOW_STREAM_ID ;;
  member-error|cpp-会员服务-error) stream_id=$LTS_MEMBER_ERROR_STREAM_ID ;;
  *)
    printf '%s\n' '--stream must be flow, error, rpc, member-flow, member-error, or the corresponding full stream name' >&2
    exit 2
    ;;
esac

readonly lts_url="${LTS_BASE_URL}/${stream_id}/get-log"

if [[ -n "$curl_source" ]]; then
  lts_load_session_from_curl "$curl_source" || exit $?
fi

: "${HUAWEICLOUD_LTS_CFTK:?HUAWEICLOUD_LTS_CFTK is required (or pass --from-clipboard / --curl-file)}"
: "${HUAWEICLOUD_LTS_J_SESSION_ID:?HUAWEICLOUD_LTS_J_SESSION_ID is required (or pass --from-clipboard / --curl-file)}"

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

if [[ ! "$sample" =~ ^[0-9]+$ ]]; then
  printf '%s\n' '--sample must be a non-negative integer' >&2
  exit 2
fi

command -v curl >/dev/null || { printf '%s\n' 'curl is required' >&2; exit 127; }
command -v jq >/dev/null || { printf '%s\n' 'jq is required' >&2; exit 127; }

if [[ -n "$since" || -n "$until_time" ]]; then
  if [[ -z "$since" || -z "$until_time" || -n "$start_ms" || -n "$end_ms" ]] || $minutes_explicit; then
    printf '%s\n' 'Use --since and --until together, without --minutes, --start-ms or --end-ms' >&2
    exit 2
  fi
  start_ms=$(to_epoch_ms "$since") || { printf '%s\n' "--since must be 'YYYY-MM-DD HH:MM[:SS]' (Asia/Shanghai)" >&2; exit 2; }
  end_ms=$(to_epoch_ms "$until_time") || { printf '%s\n' "--until must be 'YYYY-MM-DD HH:MM[:SS]' (Asia/Shanghai)" >&2; exit 2; }
fi

if [[ -n "$start_ms" || -n "$end_ms" ]]; then
  if $minutes_explicit || [[ ! "$start_ms" =~ ^[1-9][0-9]{12}$ || ! "$end_ms" =~ ^[1-9][0-9]{12}$ ]] || ((start_ms >= end_ms)); then
    printf '%s\n' 'Use both --start-ms and --end-ms with 13-digit epoch milliseconds, start < end, and no --minutes' >&2
    exit 2
  fi
else
  end_ms=$(( $(date +%s) * 1000 ))
  start_ms=$(( end_ms - minutes * 60 * 1000 ))
fi

cookie="J_SESSION_ID=${HUAWEICLOUD_LTS_J_SESSION_ID}"
if [[ -n "${HUAWEICLOUD_LTS_J_SESSION_REGION:-}" ]]; then
  cookie="${cookie}; J_SESSION_REGION=${HUAWEICLOUD_LTS_J_SESSION_REGION}"
fi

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

if ! response=$(curl -sS --compressed --connect-timeout 10 --max-time 60 \
  "$lts_url" \
  -H 'Content-Type: application/json' \
  -H 'region: cn-north-4' \
  -H 'X-TARGET-SERVICES: lts-iam5' \
  -H "AgencyId: ${HUAWEICLOUD_LTS_AGENCY_ID:-d65b15a3387a42f280bc3c5f346f2cc5}" \
  -H "Cftk: ${HUAWEICLOUD_LTS_CFTK}" \
  -H "Cookie: ${cookie}" \
  --data-binary @- \
  --write-out '\n%{http_code}' <<< "$payload"); then
  printf '%s\n' 'LTS transport failure; check curl stderr and network connectivity' >&2
  exit 1
fi

http_status=${response##*$'\n'}
body=${response%$'\n'*}
case "$http_status" in
  2??) ;;
  401)
    printf '%s\n' 'LTS HTTP 401: check J_SESSION_REGION from the same browser request before refreshing credentials; login region can differ from log region' >&2
    exit 1
    ;;
  *)
    message=$(printf '%s' "$body" | jq -r '.errorMessage // .message // .error_code // .errorCode // "no JSON error detail"' 2>/dev/null) || message='non-JSON response'
    printf 'LTS HTTP %s: %s\n' "$http_status" "$message" >&2
    exit 1
    ;;
esac

decoded=$(printf '%s' "$body" | jq -e '
    if .errorCode != "SVCSTG.ALS.200200" then
      error("LTS query failed: " + ((.errorMessage // .message // .error_code // .errorCode) | tostring))
    elif (.result | type) != "string" then
      error("LTS response did not contain the encoded result")
    else
      .result | fromjson
    end
  ')

if ! $summary; then
  printf '%s\n' "$decoded"
  exit 0
fi

# Compact view: merge the JSON in `content` into each log, drop __* internals, strip highlight tags.
printf '%s' "$decoded" | jq \
  --argjson sample "$sample" \
  --arg fields "$fields" '
  def clean: if type == "string" then gsub("</?HighLightTag>"; "")
             elif type == "object" then with_entries(.value |= clean)
             elif type == "array" then map(clean)
             else . end;
  def flat:
    (.content? // "" | if type == "string" then (try fromjson catch {}) else {} end
                     | if type == "object" then . else {} end) as $c
    | (. + $c) | del(.content) | with_entries(select(.key | startswith("__") | not));
  def pick_fields($f): . as $o | reduce $f[] as $k ({}; .[$k] = $o[$k]);
  (.resultList // []) as $rows
  | {
      totalHits, totalSize, isComplete,
      returned: ($rows | length),
      sample: ($rows[:$sample] | map(flat | clean
        | if $fields == "" then . else pick_fields($fields | split(",")) end))
    }'
