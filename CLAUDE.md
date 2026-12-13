# CLAUDE.md

Also follow the global rules in CrispyCabot/agent-rules `CLAUDE.md`.

## What this is

A Christmas gift device for a man cave: Raspberry Pi 4 (4GB) plus Camera Module 3 (standard lens) watching a 98 inch TCL TV with a sound bar, during football games. It mutes the TV through a BroadLink RM4C Mini IR blaster and plays music on a speaker during ad breaks. Built to be tuned at the builder's house and then work at the recipient's house without recalibration. Nothing deploys from this repo; commits go straight to `main`.

Beginner setup steps live in `docs/SETUP.md`; keep it accurate whenever commands, settings, file locations or the phone page change.

## Layout

| Path | Role |
| --- | --- |
| `admuter/cli.py` | All commands (`run`, `record`, `evaluate`, `learn-bug`, `snapshot`, `sports`, `ir`) |
| `admuter/app.py` | Live `Controller` (camera loop, state, phone page actions) and `Actuator` (mute and music on a worker thread) |
| `admuter/web.py`, `admuter/static/index.html` | Flask phone page and JSON API |
| `admuter/camera.py` | Picamera2 wrapper (imported lazily so the PC needs no Picamera2) and video file frame reader |
| `admuter/screen.py` | TV corner finding, corner ordering, perspective flattening to 640x360 |
| `admuter/scorebug.py` | Score bug learning, template matching, `BugLibrary` on disk |
| `admuter/field.py` | Per-game field color model, field share, field line counting |
| `admuter/detector.py` | Combines the above into one `Signals` row per frame |
| `admuter/decider.py` | Presets and the game/ad state machine |
| `admuter/sports/` | Sport profiles (`football.toml`) and their loader |
| `admuter/evaluate.py` | Offline scoring against labeled ad breaks, timeline CSV and PNG |
| `admuter/labels.py` | Time parsing, label files, the record page's event log |
| `admuter/mute.py`, `admuter/music.py` | BroadLink control and mpv playback |
| `scripts/install-pi.sh`, `deploy/admuter.service` | Pi install and systemd user service |
| `scripts/update.sh` | Run by the service before each start: waits up to 60 s for the network, fast-forwards to `origin/main` and reruns the installer when it changed. A failure here doesn't stop the start. |
| `tests/synthetic.py` | Generates fake "camera filming a TV" frames for tests |

## Detection details

- **Screen finding:** over 15 frames, `find_screen` thresholds three maps (mean brightness, mean color spread, temporal standard deviation) at several levels, so a bright wall or doorway touching the TV at one level is separate at another. Each outline becomes a quad with its sides refitted by line (`_straighten`, ignores plants and trim). Quads must not touch the frame edge, must fill their outline, and must change inside more than just outside; the best by size, fit, motion and closeness to 16:9 wins.
- **Screen tracking:** `ScreenTracker` (used by the live controller and by `evaluate`) takes the first find at once, then settles on the median of 3 looks, and repeats every `screen.refind_minutes`. A find that is elsewhere or clearly smaller is ignored until 24 looks in a row agree: NFL Network shrinks the picture during ads, and a PC monitor in view can look like a TV. Manual corners from the phone page (stored in `state.json`) disable tracking.
- **Score bug learning:** over ~30 s of flattened game frames, pixels near their median in 60% of frames with strong edges in the median image are the static overlay. `_ticker_mask` removes a news ticker first: rows with static edges at both sides of the screen and good coverage, grown through neighboring rows and on to the screen edge, tried at several tilts because slightly wrong corners tilt it. The strongest remaining component becomes the template (gradient magnitude of the median, non-static pixels zeroed). Stored per sport as `scorebugs/<sport>/<name>.npz` + `.json` (box) + `.png` (preview).
- **Score bug matching:** normalized correlation on gradient magnitude images over the template's nonzero pixels only, so the picture behind the bug doesn't count. Built from plain `TM_CCORR` calls rather than a `matchTemplate` mask, to stay compatible with older OpenCV on the Pi. Gradients are capped at 400. The bug is matched as 2 halves that shift independently (6% margin, scales 0.9 to 1.1) and averaged, which absorbs corner errors; 3 or more pieces let ticker boxes match in ads.
- **Field:** HSV with the V channel scaled so the frame median is 128 (brightness evening). Once 20 frames with a confident score bug (>= 0.55) are seen, a decaying hue histogram fits the actual field hue range, always inside the profile's range. Grass filmed off the TV reads hue 76-94 with saturation above 150; ads are full of hue 95-115, so the profile's upper limit matters. The field doesn't count until learned, so with no score bug everything is muted. Gray-world color balance was tried and removed because a mostly-green frame gets balanced toward gray.
- **Lines:** pixels brighter than their surroundings (top-hat) with saturation under 110, where the field mask closes over them (so field on both sides), then `HoughLinesP`, deduplicated by angle and horizontal position. Grass color bleeds into the lines, so a stricter saturation limit finds none.
- **Decider rules:** `game_like = (bug or field) and not dark`. Game to ad after `ad_after` seconds of not game-like; ad to game after `game_after` seconds of game-like. Field counts when share >= `strong_share`, or >= `min_share` with enough lines; preset `field_scale` multiplies both. Dark (mean gray < 25) for 20 s returns to game so a TV turned off mid-break unmutes. Phone buttons force a state: "ad" for 10 s, "game" for 60 s.

## Data folder (`~/admuter-data`)

`config.toml` (settings, from `config.example.toml`), `state.json` (phone page choices: enabled, sport, preset, manual corners, whether the TV is muted), `ir_codes.json`, `scorebugs/<sport>/`, `sports/` (local profiles), `recordings/<name>.mkv` + `<name>.labels.csv`, `examples/{ad,game}/` (frames saved by the phone buttons, for a future classifier), `snapshot-*.jpg`.

Recordings are `.mkv` (survives an unclean stop better than mp4) with wall-clock timestamps from Picamera2's `FfmpegOutput`, so `video_frames` takes times from `CAP_PROP_POS_MSEC`. Evaluate writes `<video>.signals.csv` (cache for `--reuse-signals`), `.timeline.csv` and `.timeline.png` next to the video.

## Pi specifics

- NumPy, OpenCV, Flask, Picamera2 and cryptography come from apt; the venv uses `--system-site-packages`. Don't pip-install NumPy or OpenCV on the Pi, since they would shadow the apt builds Picamera2 is compiled against. `opencv-python-headless` is only in the `desktop` and `dev` extras.
- The installer gives the Pi user passwordless sudo (`/etc/sudoers.d/admuter-nopasswd`) so the update before each start can rerun it unattended, and so the phone page's Turn off works.
- Runs as a systemd **user** service with lingering enabled, so PipeWire audio (headphone jack or Bluetooth) works without a desktop login.
- Picamera2 `RGB888` arrays are BGR order, which OpenCV expects.
- Only one process can hold the camera; `record` and `snapshot` need the service stopped.
- Mute state is persisted; on startup a persisted "muted" sends an unmute, which keeps toggle-mode mute in step after a crash.

## Status and next steps

- Tuned on one real recording from the Pi: `clip-20261212-1952` (a CBS game replayed on NFL Network, 19 minutes, 2 ad breaks). `admuter evaluate` on it with default settings: conservative 91% of ad time muted / 0:41 of game muted, balanced 99% / 1:09, aggressive 99% / 2:05, both breaks caught by all.
- The remaining wrong mutes are crowd shots, close-ups and full-screen stats with the score bug hidden and little grass. On that recording the faint "CBS SPORTS" corner logo stays up through those and is gone in ads; with it learned as a second score bug (`--learn-bug-at 1:30`), balanced gets 96% / 0:05. Learning several overlays at once is a possible next step.
- Learning was checked from 38 windows across that recording. Windows where the score bug is hidden much of the time learn the corner logo or nothing.
- To tune, run `evaluate` with several `--learn-bug-at` times, since one learned score bug can look good by luck.
- Next: recordings from other networks, camera spots and live (not replayed) games, then the BroadLink and music.
- Signals not used yet: black frames between ads, loudness jumps. Later option: a small image classifier trained from `examples/` and the recordings.
- Spotify is not built in (raspotify would need Spotify Premium).

## Testing

`pytest` from the repo root after `pip install -e ".[dev]"`. Vision tests use `tests/synthetic.py`; `test_evaluate.py` writes a short MJPG video and runs the `evaluate` command end to end; `test_app.py` drives the controller and Flask API with a fake camera.
