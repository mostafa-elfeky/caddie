#!/usr/bin/env bash

set -uo pipefail

api_base_url="${STORE_HUB_BASE_URL:-http://localhost:8080}"
stores=(
  AHW_EG
  ARIIKA_EG
  COTONIL_EG
  EMBRATOR_EG
  ENNAP_EG
  MORESHOPPING_EG
  RAHALA_EG
  TAWHEED_EG
  RAFEEQY_FIXTURE
)
scratch_dir=$(mktemp -d "${TMPDIR:-/tmp}/store-hub-sweep.XXXXXX")
trap 'rm -rf "$scratch_dir"' EXIT

printf '%-20s %-4s %-8s %-7s %-9s %-7s %s\n' \
  STORE LANGUAGE STATE THEME CATALOG TITLE_LANG FIRST_PRODUCT_TITLE

failures=0
for language in ar en; do
  for store in "${stores[@]}"; do
    store_row=$(docker exec basetah-postgres psql -At \
      -U trynbuy -d rafeeqy \
      -c "select store_status || E'\\t' || coalesce(preview_token, '') from app.config_store where provider_code = '$store'")
    store_status=${store_row%%$'\t'*}
    preview_token=${store_row#*$'\t'}
    theme_body="$scratch_dir/${store}-${language}-theme.json"
    catalog_body="$scratch_dir/${store}-${language}-catalog.json"
    common_args=(
      --silent
      --show-error
      --connect-timeout 10
      --max-time 90
      --header "Accept-Language: $language"
      --output
    )
    preview_args=(--get)
    if [[ "$store_status" == "PREVIEW" && -n "$preview_token" ]]; then
      preview_args+=(--data-urlencode "previewToken=$preview_token")
    fi

    # What the API owes this store. A DRAFT shop is one nobody has agreed to
    # show yet, so StoreHubService hides it from every public read — token or
    # no token. Expecting 404 there is not an excuse for a broken store: it is
    # the assertion, and a DRAFT shop that answers 200 is the leak this sweep
    # should catch. Anything LIVE or PREVIEW still owes a 200.
    if [[ "$store_status" == "DRAFT" ]]; then
      expected_status=404
    else
      expected_status=200
    fi

    if ! theme_status=$(curl "${common_args[@]}" "$theme_body" \
      --write-out '%{http_code}' \
      --header 'X-App-Version: 1.4.0' \
      "${preview_args[@]}" \
      "$api_base_url/api/store-hub/stores/$store/theme"); then
      theme_status=CURL
    fi
    if ! catalog_status=$(curl "${common_args[@]}" "$catalog_body" \
      --write-out '%{http_code}' \
      "${preview_args[@]}" \
      --data-urlencode 'page=1' \
      --data-urlencode 'limit=1' \
      "$api_base_url/api/store-hub/stores/$store/catalog"); then
      catalog_status=CURL
    fi

    title_result=$(python3 - "$catalog_body" <<'PY'
import json
import pathlib
import re
import sys

path = pathlib.Path(sys.argv[1])
try:
    payload = json.loads(path.read_text())
    title = payload[0].get("title", "") if isinstance(payload, list) and payload else ""
except (OSError, ValueError, TypeError):
    title = ""
title = str(title).replace("\t", " ").replace("\r", " ").replace("\n", " ")
language = "ar" if re.search(r"[\u0600-\u06ff]", title) else ("en" if title else "-")
print(f"{language}\t{title}")
PY
)
    title_language=${title_result%%$'\t'*}
    first_title=${title_result#*$'\t'}
    printf '%-20s %-4s %-8s %-7s %-9s %-7s %s\n' \
      "$store" "$language" "$store_status" "$theme_status" "$catalog_status" \
      "$title_language" "$first_title"
    if [[ "$theme_status" != "$expected_status" \
       || "$catalog_status" != "$expected_status" ]]; then
      printf '  ^ %s is %s: expected %s, got theme %s and catalog %s\n' \
        "$store" "$store_status" "$expected_status" \
        "$theme_status" "$catalog_status" >&2
      failures=$((failures + 1))
    fi
  done
done

if ((failures > 0)); then
  printf '\n%d Store Hub sweep request(s) failed.\n' "$failures" >&2
  exit 1
fi
