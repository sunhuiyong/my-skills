#!/usr/bin/env bash
# Reports which LTS session fields a copied cURL provides. Never prints values.
# Usage: bash check-session.sh [--from-clipboard | --curl-file FILE|-]   (default: clipboard)
set -euo pipefail

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=lib-session.sh
source "$script_dir/lib-session.sh"

source_arg=clipboard
case "${1-}" in
  ''|--from-clipboard) ;;
  --curl-file) source_arg=${2:?--curl-file needs FILE or -} ;;
  *) printf 'Usage: bash check-session.sh [--from-clipboard | --curl-file FILE|-]\n' >&2; exit 2 ;;
esac

text=$(lts_read_curl "$source_arg") || exit 1
status=0
for field in cftk session_id session_region agency; do
  value=$(lts_curl_field "$text" "$field")
  if [[ -n "$value" ]]; then state=present; else state=missing; fi
  printf '%s=%s\n' "$field" "$state"
  if [[ -z "$value" && ( "$field" == cftk || "$field" == session_id ) ]]; then status=1; fi
done
exit "$status"
