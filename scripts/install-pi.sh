#!/usr/bin/env bash
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
venv="$HOME/admuter-venv"
data="$HOME/admuter-data"

echo "Installing system packages (this takes a few minutes)..."
sudo apt-get update
sudo apt-get install -y python3-venv python3-picamera2 python3-av python3-opencv python3-numpy python3-flask \
  python3-cryptography mpv ffmpeg git

echo "Setting up the Python environment..."
if [ ! -d "$venv" ]; then
  python3 -m venv --system-site-packages "$venv"
fi
"$venv/bin/pip" install --upgrade -e "$repo"

mkdir -p "$data/recordings" "$HOME/Music"
if [ ! -f "$data/config.toml" ]; then
  cp "$repo/config.example.toml" "$data/config.toml"
fi

sudo ln -sf "$venv/bin/admuter" /usr/local/bin/admuter

poweroff_rule="$USER ALL=(root) NOPASSWD: /usr/bin/systemctl poweroff"
echo "$poweroff_rule" | sudo tee /etc/sudoers.d/admuter-poweroff >/dev/null
sudo chmod 440 /etc/sudoers.d/admuter-poweroff
sudo visudo -cf /etc/sudoers.d/admuter-poweroff >/dev/null

mkdir -p "$HOME/.config/systemd/user"
sed "s|@REPO@|$repo|" "$repo/deploy/admuter.service" > "$HOME/.config/systemd/user/admuter.service"
sudo loginctl enable-linger "$USER"
systemctl --user daemon-reload

echo
echo "Done. Run: admuter --help"
echo "Settings live in $data/config.toml"
