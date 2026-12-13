#!/usr/bin/env bash
set -uo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo"

fetched=false
for _ in $(seq 30); do
  if timeout 30 git fetch -q origin; then
    fetched=true
    break
  fi
  sleep 2
done
if ! $fetched; then
  echo "Update skipped: no network."
  exit 0
fi

before="$(git rev-parse HEAD)"
if ! git merge -q --ff-only '@{upstream}'; then
  echo "Update skipped: the Pi's copy has local changes."
  exit 0
fi
if [ "$(git rev-parse HEAD)" = "$before" ]; then
  echo "Already up to date."
  exit 0
fi

echo "Updated to $(git log -1 --format='%h %s'). Running the installer..."
if sudo -n true 2>/dev/null; then
  ./scripts/install-pi.sh
else
  echo "sudo needs a password, so only the Python package was reinstalled."
  "$HOME/admuter-venv/bin/pip" install --upgrade -e "$repo"
fi
