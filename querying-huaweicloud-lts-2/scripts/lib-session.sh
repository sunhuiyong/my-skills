#!/usr/bin/env bash
# Sourced by query-lts.sh and check-session.sh.
# Parses a browser "Copy as cURL" command into LTS session values.
# Values are exported to HUAWEICLOUD_LTS_* and are never printed.

# lts_read_curl clipboard | - | FILE  -> cURL text on stdout
lts_read_curl() {
  case "$1" in
    clipboard)
      if command -v pbpaste >/dev/null 2>&1; then pbpaste
      elif command -v wl-paste >/dev/null 2>&1; then wl-paste
      elif command -v xclip >/dev/null 2>&1; then xclip -selection clipboard -o
      else printf '%s\n' 'no clipboard tool (pbpaste, wl-paste, xclip) found' >&2; return 1
      fi
      ;;
    -) cat ;;
    *) cat -- "$1" ;;
  esac
}

# lts_curl_field TEXT cftk|agency|session_id|session_region -> value (empty if absent)
# cftk and agency come from request headers only: the `cf2-cftk:` header (preceded by '-')
# and the `cftk=` / `console_cftk=` cookies never match.
lts_curl_field() {
  local text=$1 field=$2 flags re strip
  local hval="[^[:space:]'\"\\\\]+"
  local cval="[^;[:space:]'\"\\\\]+"
  case "$field" in
    cftk)           flags='-oiE'; re="(^|[[:space:]'\"])cftk:[[:space:]]*${hval}";     strip='s/^[^:]*:[[:space:]]*//' ;;
    agency)         flags='-oiE'; re="(^|[[:space:]'\"])agencyid:[[:space:]]*${hval}"; strip='s/^[^:]*:[[:space:]]*//' ;;
    session_id)     flags='-oE';  re="(^|[;[:space:]'\"])J_SESSION_ID=${cval}";        strip='s/^[^=]*=//' ;;
    session_region) flags='-oE';  re="(^|[;[:space:]'\"])J_SESSION_REGION=${cval}";    strip='s/^[^=]*=//' ;;
    *) return 2 ;;
  esac
  printf '%s\n' "$text" | { grep "$flags" "$re" || true; } | sed -n '1p' | sed -E "$strip"
}

# lts_load_session_from_curl clipboard|-|FILE
# Exports HUAWEICLOUD_LTS_{CFTK,J_SESSION_ID,J_SESSION_REGION,AGENCY_ID}; parsed values override the environment.
# Returns 2 when the required cftk header or J_SESSION_ID cookie is missing.
lts_load_session_from_curl() {
  local text cftk sid region agency missing=''
  text=$(lts_read_curl "$1") || return 1
  cftk=$(lts_curl_field "$text" cftk)
  sid=$(lts_curl_field "$text" session_id)
  region=$(lts_curl_field "$text" session_region)
  agency=$(lts_curl_field "$text" agency)
  [[ -n "$cftk" ]] || missing="$missing cftk-request-header"
  [[ -n "$sid" ]] || missing="$missing J_SESSION_ID-cookie"
  if [[ -n "$missing" ]]; then
    printf 'cURL source has no:%s. Ask the user to copy a fresh LTS request as cURL (the cftk header, not the cftk cookie).\n' "$missing" >&2
    return 2
  fi
  export HUAWEICLOUD_LTS_CFTK=$cftk HUAWEICLOUD_LTS_J_SESSION_ID=$sid
  [[ -z "$region" ]] || export HUAWEICLOUD_LTS_J_SESSION_REGION=$region
  [[ -z "$agency" ]] || export HUAWEICLOUD_LTS_AGENCY_ID=$agency
}
