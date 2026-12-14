#!/usr/bin/env bash
# Codex setup and maintenance. Run from a trusted checkout, without credentials.
set -euo pipefail
cd "$(dirname "$0")/.."
for bin in git node npm python3.12 jq; do
  command -v "$bin" >/dev/null || { echo "Missing $bin in the Linux image" >&2; exit 1; }
done
node -e "if (+process.versions.node.split('.')[0] < 22) throw Error('Use Node 22 or later')"
# Never check out a different ref, change a remote or create a branch.
if [[ "$(git rev-parse --is-shallow-repository)" == true ]]; then
  git fetch --no-tags --unshallow https://github.com/Interwtk/LinguaChat.git main
fi
git merge-base --is-ancestor 6c5b04644e7b6cf0c99191d323278a5fe58c231f HEAD || {
  echo 'Full public history with P3 is required. Check the checkout and fetch depth.' >&2
  exit 1
}
test "$(git rev-parse 6c5b04644e7b6cf0c99191d323278a5fe58c231f:linguachat-frontend/src)" = 299133bc60e49160902337d4d07b58f0a4e2f7a8
(cd linguachat-frontend && npm ci --no-audit --no-fund)
cd linguachat-backend
python3.12 -m venv .venv
py=.venv/bin/python
"$py" -c 'import sys; assert sys.version_info[:2] == (3, 12)'
"$py" -m pip install --disable-pip-version-check -r requirements.txt -c constraints-qa.txt
"$py" -m pip check
