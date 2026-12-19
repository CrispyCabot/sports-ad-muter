#!/usr/bin/env bash
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
venv="$HOME/admuter-venv"
data="$HOME/admuter-data"

echo "Installing system packages (this takes a few minutes)..."
sudo apt-get update
sudo apt-get install -y python3-venv python3-picamera2 python3-av python3-opencv python3-numpy python3-flask \
  python3-cryptography mpv ffmpeg git libspa-0.2-bluetooth

echo "Setting up the Python environment..."
if [ ! -d "$venv" ]; then
  python3 -m venv --system-site-packages "$venv"
fi
"$venv/bin/pip" install --upgrade -e "$repo"
"$venv/bin/pip" install --upgrade yt-dlp

mkdir -p "$data/recordings" "$data/music"

sudo systemctl set-default multi-user.target
mkdir -p "$HOME/.config/wireplumber/wireplumber.conf.d"
echo 'wireplumber.profiles = { main = { monitor.bluez.seat-monitoring = disabled } }' \
  > "$HOME/.config/wireplumber/wireplumber.conf.d/50-bluetooth.conf"
systemctl --user restart wireplumber
if [ ! -f "$data/config.toml" ]; then
  cp "$repo/config.example.toml" "$data/config.toml"
fi
sed -i -e '/^# A folder of songs/d' -e '/^source = /d' "$data/config.toml"

echo "Adding the score bugs learned on other ad muters..."
shipped="$data/scorebugs-shipped.txt"
touch "$shipped"
for meta in "$repo"/data/scorebugs/*/*.json; do
  sport="$(basename "$(dirname "$meta")")"
  bug="$sport/$(basename "$meta" .json)"
  if ! grep -qxF "$bug" "$shipped"; then
    mkdir -p "$data/scorebugs/$sport"
    if [ ! -e "$data/scorebugs/$bug.json" ]; then
      cp "${meta%.json}.npz" "${meta%.json}.png" "$meta" "$data/scorebugs/$sport/"
    fi
    echo "$bug" >> "$shipped"
  fi
done
for logo in "$repo"/data/scorebugs/*/logos/*.npz; do
  name="${logo#"$repo"/data/scorebugs/}"
  if ! grep -qxF "$name" "$shipped"; then
    mkdir -p "$(dirname "$data/scorebugs/$name")"
    if [ ! -e "$data/scorebugs/$name" ]; then
      cp "$logo" "$data/scorebugs/$name"
    fi
    echo "$name" >> "$shipped"
  fi
done

librespot="v0.10.8"
if [ "$(cat "$data/go-librespot-version" 2>/dev/null)" != "$librespot" ]; then
  echo "Installing the Spotify speaker (go-librespot $librespot)..."
  mkdir -p "$HOME/.local/bin"
  curl -fsSL "https://github.com/devgianlu/go-librespot/releases/download/$librespot/go-librespot_linux_arm64.tar.gz" \
    | tar -xz -C "$HOME/.local/bin" go-librespot
  echo "$librespot" > "$data/go-librespot-version"
fi

sudo ln -sf "$venv/bin/admuter" /usr/local/bin/admuter

echo "$USER ALL=(ALL) NOPASSWD: ALL" | sudo tee /etc/sudoers.d/admuter-nopasswd >/dev/null
sudo chmod 440 /etc/sudoers.d/admuter-nopasswd
sudo visudo -cf /etc/sudoers.d/admuter-nopasswd >/dev/null

mkdir -p "$HOME/.config/systemd/user"
sed "s|@REPO@|$repo|" "$repo/deploy/admuter.service" > "$HOME/.config/systemd/user/admuter.service"
sudo loginctl enable-linger "$USER"
systemctl --user daemon-reload

echo
echo "Done. Run: admuter --help"
echo "Settings live in $data/config.toml"
