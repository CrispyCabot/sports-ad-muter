# Sports ad muter

A Raspberry Pi with a camera pointed at the TV that spots commercial breaks during games, mutes the TV through an IR blaster, and plays music until the game comes back. A phone page has on/off and "this is an ad" / "this is the game" buttons.

New to Raspberry Pi? Follow [docs/SETUP.md](docs/SETUP.md) from start to finish.

Recording games to test and improve the detector? Follow [docs/RECORDINGS.md](docs/RECORDINGS.md).

Taking it to another house, or changing the Wi-Fi or TV? Follow [docs/MOVING.md](docs/MOVING.md).

## How it works

1. **See:** the Pi 4 and Camera Module 3 grab about 3 frames a second, find the TV's four corners (or use corners tapped on the phone page), follow small camera movements, and flatten the screen to a straight-on 640x360 view.
2. **Signals:** on the flattened view it measures how well the learned score bugs match (only the current network's, once recognized), and a small image network judges whether the whole picture looks like the game or an ad.
3. **Decide:** it adds that evidence up over time. A picture that is clearly an ad mutes in 1 to 2 seconds, an unclear one takes longer, and a visible score bug outweighs the picture. While the score bug is gone, as in replays, the network's corner logo takes its place; it's learned by itself while the score bug shows. Black frames, which many networks show around a break, make a switch likelier for a few seconds. A sport without trained picture weights goes by its field color and field lines instead.
4. **Act:** mutes through a BroadLink RM4C Mini (mute toggle or volume steps), then fades in music with mpv. When the game returns, the music fades out and the TV unmutes.

The detector is organized by sport. Football is the first profile.

## Commands

| Command | Purpose |
| --- | --- |
| `admuter run` | Live mode with the phone page on port 8080 |
| `admuter evaluate NAME` | Run the detector on a recording, score it against the marks, write a timeline |
| `admuter learn-bug VIDEO --at 12:30` | Learn a score bug from a recording |
| `admuter snapshot` | Save the camera view and the flattened TV view |
| `admuter sports` | List sport profiles |
| `admuter ir find / learn / send / test` | Set up the BroadLink |

Data (settings, learned score bugs, recordings, IR codes) lives in `~/admuter-data`; pass `--data` to use another folder. See [config.example.toml](config.example.toml) for every setting.

## Development

Runs on a PC for offline work (no camera needed):

```
python -m venv .venv
.venv/bin/pip install -e ".[dev]"     # Windows: .venv\Scripts\pip
.venv/bin/pytest
```

`tests/test_recordings.py` also checks every labeled recording in `~/admuter-data/recordings` against `tests/real/baseline.json` and `tests/real/moments.toml`, and is skipped where there are none. Save new results as the baseline with `pytest tests/test_recordings.py --update-baseline`. Retrain the picture weights after adding or relabeling recordings with `python scripts/train-picture.py`.

Recordings live in the private S3 bucket `sports-ad-muter-recordings`; `data/` holds copies of the ad break marks and score bugs. The Pi uploads finished recordings to the bucket's `incoming/` folder (`scripts/setup-pi-upload.ps1` gives it a key that can only do that). The bucket and the Pi's user are this repo's AWS stack, in `infrastructure/`. `scripts/pull-recordings.ps1` downloads them, backs it all up and lists the recordings whose marks aren't verified yet, then opens the label editor, and `scripts/backup-data.ps1` does only the backup. Both need `aws login`.

The tests build synthetic "camera filming a TV" footage, so the whole pipeline runs without hardware. On the Pi, `scripts/install-pi.sh` installs OpenCV, NumPy, Flask and Picamera2 from apt and the package into a venv that sees them.

## Adding a sport

Sport profiles are TOML files: built in under `admuter/sports/`, or local ones in `~/admuter-data/sports/` (a local file with the same name replaces the built-in one). Copy `admuter/sports/football.toml`, rename it (the file name is the sport's key) and adjust the settings below. The field and line settings decide only when the sport has no trained picture weights (`admuter/sports/<sport>.npy`), which local profiles never have.

| Setting | Meaning |
| --- | --- |
| `name` | Name shown on the phone page |
| `field.hue` | Widest hue range the playing surface can have as filmed off the TV, OpenCV scale 0-180 (grass 35-100, hardwood about 5-25). The learned color stays inside it. |
| `field.sat_min` | Minimum color saturation counted as field |
| `field.learn` | Learn the exact field color during each game |
| `field.min_share` / `field.strong_share` | Share of the screen that counts as the field showing (with lines / on its own) |
| `lines.enabled` | Look for bright field lines (yard lines, court lines) as extra evidence |
| `lines.min_length` / `lines.min_count` | Shortest line as a share of screen width, and how many lines count |

Each sport keeps its own learned score bugs in `~/admuter-data/scorebugs/<sport>/`.

## Consoles and accounts

No cloud services. The only outside account is the BroadLink phone app, used once to join the IR blaster to Wi-Fi (its "Lock device" setting must stay off).
