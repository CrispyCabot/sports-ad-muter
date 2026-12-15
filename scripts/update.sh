#!/usr/bin/env bash
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo"

before="$(git rev-parse HEAD)"
git pull -q --ff-only
if [ "$(git rev-parse HEAD)" != "$before" ]; then
  ./scripts/install-pi.sh
fi

if [ -d "$HOME/admuter-music" ]; then
  ./scripts/sync-music.sh
fi
