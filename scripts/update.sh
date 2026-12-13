#!/usr/bin/env bash
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo"

nm-online -q --timeout=60
before="$(git rev-parse HEAD)"
git pull -q --ff-only
if [ "$(git rev-parse HEAD)" != "$before" ]; then
  ./scripts/install-pi.sh
fi
