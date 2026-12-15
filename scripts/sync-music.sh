#!/usr/bin/env bash
set -euo pipefail
shopt -s nullglob

songs="$HOME/admuter-music"
data="$HOME/admuter-data"
shipped="$data/music-shipped.txt"

git -C "$songs" pull -q --ff-only
touch "$shipped"
for song in "$songs"/songs/*; do
  name="$(basename "$song")"
  if ! grep -qxF "$name" "$shipped"; then
    if [ ! -e "$data/music/$name" ]; then
      cp "$song" "$data/music/"
    fi
    echo "$name" >> "$shipped"
  fi
done
