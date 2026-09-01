#!/usr/bin/env bash
# Point production's AI policy at OpenRouter's free auto-router.
#
# The prod OpenRouter account carries no credit (is_free_tier), while V162+V163
# migrate every ai_model_* row onto a paid slug — gpt-5-nano, gemini-3.6-flash,
# gemini-3.5-flash-lite. Deployed as-is, every AI call answers 402 and chat,
# best-deal, compare, enrichment and product summaries all fail in the open.
#
# The obvious pick, openrouter/free, auto-routes across every free model and
# picks badly: a probe of the Arabic wizard came back
# "هتوزيع سماعةaina ستكون في جامينج،гляд wrong" — Cyrillic and kanji inside one
# Egyptian-Arabic sentence, and a question that read "هتستخدمها価 denominations
# Protocol". Unusable in public. gemma-4-26b answers the same prompt in clean
# Egyptian Arabic and declares structured_outputs, which the suggestion payload
# needs. Pass another slug as $1 to move; adding credit later makes this a
# backoffice edit, not a release.
#
# AiModelCatalog.requireModel rejects any model missing from app.ai_models, and
# the catalogue is a @PostConstruct snapshot — so the row goes in first and the
# service restarts after.
set -euo pipefail

HOST=rafeeqy-vm.me-central1-a.rafeeqy-beta-2026
MODEL="${1:-google/gemma-4-26b-a4b-it:free}"

SQL=$(cat <<SQL_EOF
INSERT INTO app.ai_models (provider, model_id, enabled, sort_order, notes)
VALUES ('openrouter', '$MODEL', TRUE, 5,
        'Zero-cost. Every area points here while the account has no credit.')
ON CONFLICT (provider, model_id) DO UPDATE SET enabled = TRUE;

UPDATE app.config_admin
SET value = 'openrouter:$MODEL', updated_at = NOW(), version = version + 1
WHERE key LIKE 'ai_model_%'
  AND key <> 'ai_model_prices_usd_per_1m'
  AND value <> 'openrouter:$MODEL';

SELECT key, value FROM app.config_admin WHERE key LIKE 'ai_model_%' ORDER BY 1;
SQL_EOF
)

echo "── pointing every area at $MODEL ──"
printf '%s\n' "$SQL" | ssh -o ConnectTimeout=20 "$HOST" \
  "docker exec -i rafeeqy-postgres psql -U trynbuy -d rafeeqy -v ON_ERROR_STOP=1"

echo "── restarting rafeeqy-service so the catalogue snapshot reloads ──"
ssh -o ConnectTimeout=20 "$HOST" "docker restart rafeeqy-service"

for i in $(seq 1 30); do
  state=$(ssh -o ConnectTimeout=20 "$HOST" \
    "docker inspect -f '{{.State.Health.Status}}' rafeeqy-service" 2>/dev/null || echo unknown)
  echo "  health: $state"
  [ "$state" = healthy ] && exit 0
  sleep 10
done
echo "rafeeqy-service did not come back healthy"
exit 1
