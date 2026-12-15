#!/usr/bin/env bash
set -euo pipefail

usage() {
  printf '%s\n' \
    'Usage: bash clouddba.sh --site live|online tables TABLE_NAME [PAGE [LIMIT]]' \
    '       bash clouddba.sh --site online tables TABLE_NAME PAGE LIMIT --db SCHEMA --instance-id ID' \
    '       SELECTED_ROW_JSON on stdin | bash clouddba.sh --site live|online ddl' \
    'Requires CLOUDDBA_X_TOKEN and CLOUDDBA_AUTHORIZATION environment variables.'
}

if [[ "${1-}" == --help || "${1-}" == -h ]]; then usage; exit 0; fi
[[ "${1-}" == --site && ( "${2-}" == live || "${2-}" == online ) ]] || { usage >&2; exit 2; }
site=$2
shift 2

case "${1-}" in
  --help|-h) usage; exit 0 ;;
  tables)
    [[ $# -ge 2 && ( $# -le 4 || $# -eq 8 ) && -n "$2" && "${3-1}" =~ ^[1-9][0-9]*$ && "${4-10}" =~ ^[1-9][0-9]*$ ]] || { usage >&2; exit 2; }
    [[ "${4-10}" -le 1000 ]] || { printf '%s\n' 'LIMIT must be at most 1000' >&2; exit 2; }
    if [[ "$site" == online ]]; then endpoint=getTableInfo; else endpoint=DBTestTable; fi
    if [[ "$site" == online ]]; then
      if [[ $# -eq 8 ]]; then
        [[ "$5" == --db && -n "$6" && "$7" == --instance-id && "$8" =~ ^[1-9][0-9]*$ ]] || { usage >&2; exit 2; }
        params=$(jq -nc --arg page "$3" --arg limit "$4" --arg name "$2" --arg db "$6" --arg id "$8" \
          '{page:$page,limit:($limit|tonumber),name:$name,db:$db,instance_id:$id}')
      else
        params=$(jq -nc --arg page "${3-1}" --arg limit "${4-10}" '{page:$page,limit:($limit|tonumber)}')
        printf '%s\n' 'Online list is unfiltered; match Name locally and paginate before claiming completeness.' >&2
      fi
    else
      [[ $# -le 4 ]] || { usage >&2; exit 2; }
      params=$(jq -nc --arg table "$2" --arg page "${3-1}" --arg limit "${4-10}" \
        '{page:$page,limit:($limit|tonumber),ip_dns:"",db_type:"mysql",table_name:$table,table_schema:""}')
    fi
    ;;

  ddl)
    [[ $# -eq 1 ]] || { usage >&2; exit 2; }
    if [[ "$site" == online ]]; then
      endpoint=getTableDdl
      selected=$(jq -ce -s '
        if length == 1 and (.[0] | type) == "object" then .[0]
        else error("Expected one selected table row") end
        | if all([.id,.instance_id,.db_host,.db_port,.db,.Name][]; . != null and (tostring | length) > 0)
          and (.id | tostring | test("^[1-9][0-9]*$"))
          then . else error("Selected row lacks online database/table identity") end')
      expected_table=$(printf '%s' "$selected" | jq -r '.Name')
      params=$(printf '%s' "$selected" | jq -c '{id:.id}')
    else
    endpoint=DBTestTableDDL2
    params=$(jq -ce -s '
      if length != 1 or (.[0] | type) != "object" then error("Expected one selected table row")
      else .[0] end
      | if all([.db_host,.db_port,.table_schema,.table_name][]; . != null and (tostring | length) > 0)
        then with_entries(select(.key as $key | ["create_time","data_length","db_host","db_port",
          "db_title","dns","index_length","table_comment","table_name","table_rows",
          "table_schema","table_type","update_time"] | index($key)))
        else error("Selected row lacks database/table identity") end')
    fi
    ;;
  *) usage >&2; exit 2 ;;
esac

: "${CLOUDDBA_X_TOKEN:?CLOUDDBA_X_TOKEN is required}"
: "${CLOUDDBA_AUTHORIZATION:?CLOUDDBA_AUTHORIZATION is required}"
for credential in "$CLOUDDBA_X_TOKEN" "$CLOUDDBA_AUTHORIZATION"; do
  [[ "$credential" != *$'\n'* && "$credential" != *$'\r'* ]] || {
    printf '%s\n' 'Credentials must be single-line values' >&2; exit 2;
  }
done

response=$({
  jq -nr '
    "header = " + (("x-token: " + env.CLOUDDBA_X_TOKEN) | @json),
    "cookie = " + (("Authorization=" + env.CLOUDDBA_AUTHORIZATION) | @json)'
  printf '%s' "$params" | jq -r 'to_entries[] | select(.value != null)
    | "data-urlencode = " + ((.key + "=" + (.value | tostring)) | @json)'
} | curl --config - --silent --show-error --fail-with-body \
  --connect-timeout 5 --max-time 30 --get \
  "https://clouddba.dz11.com/v1/instance/$endpoint" -H 'Accept: application/json')

printf '%s' "$response" | jq -e '
  if .code == 0 then . else error("CloudDBA request failed (code " + (.code | tostring) + ")") end
' >/dev/null

if [[ "$endpoint" == getTableDdl ]]; then
  printf '%s' "$response" | jq -er --arg table "$expected_table" '
    .data
    | if type != "string" then error("Missing online DDL string")
      elif (capture("^CREATE TABLE(?: IF NOT EXISTS)? `(?<table>[^`]+)`").table) == $table then .
      else error("Online DDL table name mismatch") end'
elif [[ "$endpoint" != DBTestTableDDL2 ]]; then
  printf '%s' "$response" | jq -e '
    if .data.items == null and .data.total == 0 then {items:[],total:0}
    elif (.data.items | type) == "array" and (.data.total | type) == "number"
    then .data | {items,total} else error("Unexpected table list response") end'
else
  expected_table=$(printf '%s' "$params" | jq -r '.table_name')
  printf '%s' "$response" | jq -er --arg table "$expected_table" '
    .data.items
    | if .Table != $table then error("DDL table name mismatch")
      else (.tbDDL // .["Create Table"])
      | if type != "string" then error("Missing CREATE TABLE DDL")
        elif (capture("^CREATE TABLE(?: IF NOT EXISTS)? `(?<table>[^`]+)`").table) == $table then .
        else error("DDL SQL table name mismatch") end
      end'
fi
