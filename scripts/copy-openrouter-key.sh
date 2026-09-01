#!/usr/bin/env bash
# Put an OpenRouter key into the beta VM's deploy/.env, where compose reads it
# as OPENROUTER_API_KEY. Without it `docker compose` refuses to interpolate and
# the deploy stops before it ever swaps the stack.
#
# The key is taken from wherever it already lives — secrets.local.properties
# (gitignored, and where this repo's other credentials are), the environment
# (ops-console tasks inherit the console's), or a hidden prompt when run in a
# terminal. It is checked against OpenRouter and piped straight into ssh —
# never printed, never in argv, never in the run log.
#
# The prod key is a different key from the local one: local runs free models,
# prod runs the paid set V163 maps the ai_model_* values onto.
set -euo pipefail

HOST=rafeeqy-vm.me-central1-a.rafeeqy-beta-2026
NAME="${1:-INGESTION_OPENROUTER_PROD_API_KEY}"
SECRETS="$(dirname "$0")/../../secrets.local.properties"

# $NAME only, in both places — never fall back to the local-dev key, which is
# funded differently and points at the free models.
KEY="$(eval "printf '%s' \"\${$NAME:-}\"")"

if [ -z "$KEY" ] && [ -f "$SECRETS" ]; then
  KEY=$(awk -v n="$NAME" -F= \
    '$1==n {v=substr($0,index($0,"=")+1); sub(/[ \r]+$/,"",v); print v; exit}' "$SECRETS")
  [ -n "$KEY" ] && echo "read $NAME from secrets.local.properties"
fi

if [ -z "$KEY" ] && [ -t 0 ]; then
  # Run by hand in a terminal: take it by prompt instead. -s keeps it off the
  # screen, and a prompt keeps it out of shell history the way an argument would not.
  printf 'Paste the OpenRouter key (input hidden), then Enter: ' >&2
  read -rs KEY
  printf '\n' >&2
fi

if [ -z "$KEY" ]; then
  echo "No OpenRouter key available."
  echo "Looked for $NAME in the environment and in secrets.local.properties."
  exit 1
fi

case "$KEY" in
  sk-or-*) echo "found an OpenRouter-shaped key (${#KEY} chars)" ;;
  *) echo "found a ${#KEY}-char key that is not sk-or-* — refusing to copy"; exit 1 ;;
esac

# -K - keeps the key out of the process argv that `ps` would show.
code=$(printf 'header = "Authorization: Bearer %s"\nurl = "https://openrouter.ai/api/v1/key"\n' "$KEY" \
  | curl -s -o /dev/null -w '%{http_code}' -m 20 -K -)
echo "openrouter auth check -> HTTP $code"
[ "$code" = "200" ] || { echo "OpenRouter rejected the key; nothing copied"; exit 1; }

printf 'OPENROUTER_API_KEY=%s\n' "$KEY" | ssh -o ConnectTimeout=20 "$HOST" \
  "sed -i '/^OPENROUTER_API_KEY=/d' rafeeqy/deploy/.env && cat >> rafeeqy/deploy/.env"
echo "copied into the VM's deploy/.env (value not printed)"
