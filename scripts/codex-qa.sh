#!/usr/bin/env bash
# Public Linux cycle. Sealed measurements stay private and are not counted here.
set -euo pipefail
cd "$(dirname "$0")/.."
export LINGUACHAT_PROVIDER=local OPENAI_ENABLED=false LINGUACHAT_AUTH_REQUIRED=false VITE_AUTH_SEND_TOKEN=false
export CI=true PYTHONDONTWRITEBYTECODE=1
unset OPENAI_API_KEY VITE_SUPABASE_URL VITE_SUPABASE_ANON_KEY VITE_API_URL QA_API_URL QA_API_ENABLE
node scripts/check-publication.mjs
node scripts/check-sealed-private.mjs
node scripts/secret-scan.mjs
node .github/scripts/check-linguachat-cloud-scope.mjs --self-test
node .github/scripts/check-linguachat-cloud-scope.test.mjs
node .github/scripts/check-linguachat-cloud-scope.mjs
node .github/scripts/check-foundry-automation.mjs
node linguachat-frontend/scripts/check-queue-recovery.mjs
(
  cd linguachat-frontend
  node scripts/check-persistent-chat.mjs
  node scripts/check-skill-profile.mjs
  node scripts/check-adaptive-curriculum.mjs
  node scripts/check-chat-plan.mjs
  npm run check:all
  npm run build
  npm run check:i18n
  npm run check:ledger-rollback -- --require
  npm run check:github-integration
)
(
  cd linguachat-backend
  .venv/bin/python -m compileall -q -x '\.venv' .
  .venv/bin/python -m pytest -q -rs -p no:cacheprovider
)
node docs/auth-email/check-templates.mjs
node scripts/product-guarantees.mjs
git diff --check
git diff --cached --check
echo 'Public checks complete. No private holdout attestation or live Auth QA.'
