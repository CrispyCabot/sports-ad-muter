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
| `tests/synthetic.py` | Generates fake "camera filming a TV" frames for tests |

## Detection details

- **Screen finding:** over ~15 frames, a score map of normalized mean brightness plus temporal standard deviation (the screen changes, the wall doesn't), Otsu threshold, morphology, largest convex quad that fills its contour and has an aspect ratio of 1.0 to 2.6. Re-run every `screen.refind_minutes`; manual corners from the phone page (stored in `state.json`) disable auto-finding.
- **Score bug learning:** over ~30 s of flattened game frames, pixels with low temporal spread and strong edges in the median image are the static overlay. Components are grouped with a wide dilation; the strongest one becomes the template (gradient magnitude of the median, non-static pixels zeroed). Stored per sport as `scorebugs/<sport>/<name>.npz` + `.json` (box) + `.png` (preview).
- **Score bug matching:** `TM_CCOEFF_NORMED` on gradient magnitude images, searched within the box plus a 6% margin, at scales 0.9/1.0/1.1. No `matchTemplate` mask is used, to stay compatible with older OpenCV on the Pi.
- **Field:** HSV with the V channel scaled so the frame median is 128 (brightness evening). Starts from the profile's hue range; once 20 frames with a confident score bug (>= 0.6) are seen, a decaying hue histogram fits the actual field hue range. Gray-world color balance was tried and removed because a mostly-green frame gets balanced toward gray.
- **Lines:** low-saturation, bright pixels near the field mask, `HoughLinesP`, deduplicated by angle and horizontal position.
- **Decider rules:** `game_like = (bug or field) and not dark`. Game to ad after `ad_after` seconds of not game-like; ad to game after `game_after` seconds of game-like. Field counts when share >= `strong_share`, or >= `min_share` with enough lines; preset `field_scale` multiplies both. Dark (mean gray < 25) for 20 s returns to game so a TV turned off mid-break unmutes. Phone buttons force a state: "ad" for 10 s, "game" for 60 s.

## Data folder (`~/admuter-data`)

`config.toml` (settings, from `config.example.toml`), `state.json` (phone page choices: enabled, sport, preset, manual corners, whether the TV is muted), `ir_codes.json`, `scorebugs/<sport>/`, `sports/` (local profiles), `recordings/<name>.mkv` + `<name>.labels.csv`, `examples/{ad,game}/` (frames saved by the phone buttons, for a future classifier), `snapshot-*.jpg`.

Recordings are `.mkv` (survives an unclean stop better than mp4) with wall-clock timestamps from Picamera2's `FfmpegOutput`, so `video_frames` takes times from `CAP_PROP_POS_MSEC`. Evaluate writes `<video>.signals.csv` (cache for `--reuse-signals`), `.timeline.csv` and `.timeline.png` next to the video.

## Pi specifics

- NumPy, OpenCV, Flask, Picamera2 and cryptography come from apt; the venv uses `--system-site-packages`. Don't pip-install NumPy or OpenCV on the Pi, since they would shadow the apt builds Picamera2 is compiled against. `opencv-python-headless` is only in the `desktop` and `dev` extras.
- Runs as a systemd **user** service with lingering enabled, so PipeWire audio (headphone jack or Bluetooth) works without a desktop login.
- Picamera2 `RGB888` arrays are BGR order, which OpenCV expects.
- Only one process can hold the camera; `record` and `snapshot` need the service stopped.
- Mute state is persisted; on startup a persisted "muted" sends an unmute, which keeps toggle-mode mute in step after a crash.

## Status and next steps

- Written and tested on synthetic footage only (`pytest`, 16 tests). Not yet run on the Pi, the real camera, the BroadLink or mpv.
- Next: Chris records a real game from two or three camera spots with marked ad breaks, runs `admuter evaluate`, and the thresholds and presets get tuned from the timelines.
- Signals deferred until after the first test game: black frames between ads, loudness jumps. Later option: a small image classifier trained from `examples/` and the recordings.
- Spotify is not built in (raspotify would need Spotify Premium).

## Testing

`pytest` from the repo root after `pip install -e ".[dev]"`. Vision tests use `tests/synthetic.py`; `test_evaluate.py` writes a short MJPG video and runs the `evaluate` command end to end; `test_app.py` drives the controller and Flask API with a fake camera.
