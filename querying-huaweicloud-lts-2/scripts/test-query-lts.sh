#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd "$(dirname "$0")" && pwd)
test_dir=$(mktemp -d)
trap 'rm -rf "$test_dir"' EXIT
mkdir "$test_dir/bin"
export PATH="$test_dir/bin:$PATH"
export HUAWEICLOUD_LTS_CFTK='test-header-token'
export HUAWEICLOUD_LTS_J_SESSION_ID='test-session'
export HUAWEICLOUD_LTS_J_SESSION_REGION='cn-south-1'
export LTS_TEST_CAPTURE="$test_dir/payload.json"

cat > "$test_dir/bin/curl" <<'SH'
#!/usr/bin/env bash
set -eu
headers=''
payload=''
write_out=false
while (($#)); do
  case "$1" in
    -H) headers="$headers|$2"; shift 2 ;;
    --data-binary) payload=$2; shift 2 ;;
    -w|--write-out) write_out=true; shift 2 ;;
    --max-time|--connect-timeout) shift 2 ;;
    --data-raw|--fail-with-body) printf 'unsupported curl option\n' >&2; exit 2 ;;
    *) shift ;;
  esac
done
for required in 'region: cn-north-4' 'X-TARGET-SERVICES: lts-iam5' "AgencyId: ${HUAWEICLOUD_LTS_AGENCY_ID:-d65b15a3387a42f280bc3c5f346f2cc5}" 'J_SESSION_REGION=cn-south-1'; do
  case "$headers" in *"$required"*) ;; *) printf 'missing request context: %s\n' "$required" >&2; exit 2 ;; esac
done
printf '%s' "$headers" > "${LTS_TEST_HEADERS:-/dev/null}"
if [[ "$payload" == '@-' ]]; then payload=$(cat); fi
printf '%s' "$payload" > "$LTS_TEST_CAPTURE"
case "${LTS_TEST_MODE:-success}" in
  success) printf '%s' '{"errorCode":"SVCSTG.ALS.200200","result":"{\"totalHits\":72,\"resultList\":[{\"uid\":204389}]}"}'; status=200 ;;
  unauthorized) printf '<html>test-session secret must not be echoed</html>'; status=401 ;;
  routing) printf '%s' '{"message":"Region service relation not found.region:null"}'; status=400 ;;
  application) printf '%s' '{"errorCode":"LTS.TEST.FAILURE","errorMessage":"field not indexed"}'; status=200 ;;
  summary) jq -nj '{errorCode:"SVCSTG.ALS.200200",result:({totalHits:5,isComplete:true,resultList:[{__shard_id__:1,content:({msg:"<HighLightTag>real_add_factor</HighLightTag>:200",uid:"42"}|tojson)}]}|tojson)}'; status=200 ;;
  transport) exit 28 ;;
esac
if $write_out; then printf '\n%s' "$status"; fi
SH
chmod +x "$test_dir/bin/curl"

run_query() {
  bash "$script_dir/query-lts.sh" --stream member-flow --query 'server_name:AuthServerReader*' "$@" > "$test_dir/out" 2> "$test_dir/err"
}

run_query --start-ms 1790784000000 --end-ms 1791516951772 --page-size 1
jq -e '.totalHits == 72 and (.resultList | length) == 1' "$test_dir/out" >/dev/null
jq -e '.time_range == {start_time:1790784000000,end_time:1791516951772} and .pageSize == 1' "$LTS_TEST_CAPTURE" >/dev/null
printf 'PASS historical window, routing, login region, decoded response, old curl compatibility\n'

run_query --minutes 15
jq -e '(.time_range.end_time - .time_range.start_time) == 900000' "$LTS_TEST_CAPTURE" >/dev/null
printf 'PASS relative window\n'

HUAWEICLOUD_LTS_AGENCY_ID='test-current-agency' run_query --minutes 15
printf 'PASS current delegated account override\n'

for mode in unauthorized routing application transport; do
  export LTS_TEST_MODE=$mode
  if run_query; then printf 'FAIL expected rejection: %s\n' "$mode" >&2; exit 1; fi
  [[ ! -s "$test_dir/out" ]]
  case "$mode" in
    unauthorized) grep -Eq 'HTTP 401' "$test_dir/err"; ! grep -Eq 'test-session|<html>' "$test_dir/err" ;;
    routing) grep -Eq 'HTTP 400.*Region service relation' "$test_dir/err" ;;
    application) grep -Eq 'field not indexed' "$test_dir/err" ;;
    transport) grep -Eq 'transport' "$test_dir/err" ;;
  esac
  printf 'PASS %s failure\n' "$mode"
done
unset LTS_TEST_MODE

for args in '--start-ms 1790784000000' '--start-ms 1791516951772 --end-ms 1790784000000' '--start-ms 1790784000000 --end-ms 1791516951772 --minutes 15' '--page-size 201'; do
  read -r -a options <<< "$args"
  if run_query "${options[@]}"; then printf 'FAIL accepted invalid arguments\n' >&2; exit 1; fi
done
printf 'PASS invalid windows, conflicting options, oversized page\n'

# --- cURL credential parsing (fake values only) ---
refute() { if grep -q "$@"; then printf 'FAIL unexpected match: %s\n' "$*" >&2; exit 1; fi; }
fixture="$test_dir/copied.curl"
cat > "$fixture" <<'CURL'
curl 'https://console.huaweicloud.com/lts/rest/v2/x/streams/y/get-log' \
  -H 'cf2-cftk: ' \
  -H 'Cftk: header-real-cftk' \
  -H 'AgencyId: agency-from-curl' \
  -H 'region: cn-north-4' \
  -b 'cftk=cookie-decoy; console_cftk=console-decoy; J_SESSION_ID=session-from-curl; J_SESSION_REGION=cn-south-1; other=1' \
  --data-raw '{}'
CURL

status_out=$(bash "$script_dir/check-session.sh" --curl-file "$fixture")
[[ "$status_out" == $'cftk=present\nsession_id=present\nsession_region=present\nagency=present' ]]
refute -e 'header-real-cftk' -e 'session-from-curl' -e 'agency-from-curl' <<< "$status_out"
printf 'PASS check-session reports presence without values\n'

printf "curl 'u' -H 'Cftk: only-header'\n" > "$test_dir/partial.curl"
if bash "$script_dir/check-session.sh" --curl-file "$test_dir/partial.curl" > "$test_dir/out"; then printf 'FAIL partial session accepted\n' >&2; exit 1; fi
grep -q 'session_id=missing' "$test_dir/out"
printf 'PASS check-session fails when required fields are missing\n'

LTS_TEST_HEADERS="$test_dir/headers.txt" \
  bash "$script_dir/query-lts.sh" --curl-file "$fixture" --query 'x' --minutes 1 > "$test_dir/out" 2> "$test_dir/err"
grep -q 'Cftk: header-real-cftk' "$test_dir/headers.txt"
grep -q 'AgencyId: agency-from-curl' "$test_dir/headers.txt"
refute -e 'cookie-decoy' -e 'console-decoy' -e 'test-header-token' "$test_dir/headers.txt"
grep -q 'J_SESSION_ID=session-from-curl' "$test_dir/headers.txt"
refute -e 'header-real-cftk' -e 'session-from-curl' "$test_dir/err"
printf 'PASS --curl-file uses header cftk, session cookie and agency; overrides env; prints no secrets\n'

if bash "$script_dir/query-lts.sh" --curl-file "$test_dir/partial.curl" --query x > "$test_dir/out" 2> "$test_dir/err"; then printf 'FAIL\n' >&2; exit 1; fi
grep -q 'J_SESSION_ID-cookie' "$test_dir/err"
printf 'PASS --curl-file reports missing fields\n'

# --- Asia/Shanghai wall-clock window ---
run_query --since '2026-11-07 19:40' --until '2026-11-07 20:00:30'
expected_start=$(jq -n '("2026-11-07T11:40:00Z" | fromdate) * 1000')
expected_end=$(jq -n '("2026-11-07T12:00:30Z" | fromdate) * 1000')
jq -e --argjson s "$expected_start" --argjson e "$expected_end" '.time_range == {start_time:$s,end_time:$e}' "$LTS_TEST_CAPTURE" >/dev/null
printf 'PASS --since/--until convert Asia/Shanghai time\n'

for args in '--since 2026-11-07 --until 2026-11-08' '--since 2026-11-07T19:40' '--since 2026-11-07T20:00 --until 2026-11-07T19:40' '--since 2026-11-07T19:40 --until 2026-11-07T20:00 --minutes 5' '--since 2026-11-07T19:40 --until 2026-11-07T20:00 --start-ms 1790784000000 --end-ms 1791516951772'; do
  read -r -a options <<< "$args"
  if run_query "${options[@]}"; then printf 'FAIL accepted invalid --since/--until: %s\n' "$args" >&2; exit 1; fi
done
printf 'PASS invalid --since/--until combinations\n'

# --- --summary ---
LTS_TEST_MODE=summary run_query --minutes 5 --summary --sample 1
jq -e '.totalHits == 5 and .returned == 1 and .isComplete == true and .sample[0].msg == "real_add_factor:200" and (.sample[0] | has("__shard_id__") | not) and (.sample[0] | has("content") | not)' "$test_dir/out" >/dev/null
LTS_TEST_MODE=summary run_query --minutes 5 --summary --fields uid
jq -e '.sample[0] == {uid:"42"}' "$test_dir/out" >/dev/null
printf 'PASS --summary strips highlight tags/internals and honors --fields\n'
