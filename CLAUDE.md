# CLAUDE.md

Also follow the global rules in CrispyCabot/agent-rules `CLAUDE.md`.

## What this is

A Christmas gift device for a man cave: Raspberry Pi 4 (4GB) plus Camera Module 3 (standard lens) watching a 98 inch TCL TV with a sound bar, during football games. It mutes the TV through a BroadLink RM4C Mini IR blaster, or over Wi-Fi on a Google TV, and plays music on a speaker during ad breaks. Built to be tuned at the builder's house and then work at the recipient's house without recalibration. Nothing deploys from this repo; commits go straight to `main`.

Beginner setup steps live in `docs/SETUP.md`; keep it accurate whenever commands, settings, file locations or the phone page change.

## Layout

| Path | Role |
| --- | --- |
| `admuter/cli.py` | All commands (`run`, `record`, `evaluate`, `learn-bug`, `snapshot`, `sports`, `ir`, `tv`, `labels`) |
| `admuter/app.py` | Live `Controller` (camera loop, state, phone page actions) and `Actuator` (mute and music on a worker thread) |
| `admuter/web.py`, `admuter/static/index.html` | Flask phone page and JSON API |
| `admuter/version.py` | Version shown at the bottom of the phone page: commit count and short hash of the git checkout (the Pi install is editable, so it runs from the repo) |
| `admuter/camera.py` | Picamera2 wrapper (imported lazily so the PC needs no Picamera2) and video file frame reader |
| `admuter/screen.py` | TV corner finding, corner ordering, perspective flattening to 640x360 |
| `admuter/follow.py` | Measures camera movement from the still room around the TV |
| `admuter/learner.py` | `OverlayLearner`: rolling learning of the score bug plus corner logo, shared by the phone page and `evaluate` |
| `admuter/scorebug.py` | Overlay learning from one stretch of frames, template matching, `BugLibrary` on disk |
| `admuter/picture.py`, `admuter/models/mobilenetv2-features.onnx`, `admuter/sports/football.npy` | Picture model: pretrained image network, and the football weights on top of its features (game or ad) |
| `admuter/field.py` | Per-game field color model, field share, field line counting |
| `admuter/detector.py` | Combines the above into one `Signals` row per frame |
| `admuter/decider.py` | Presets and the game level that evidence fills and drains |
| `admuter/sports/` | Sport profiles (`football.toml`) and their loader |
| `admuter/evaluate.py` | Offline scoring against labeled ad breaks, timeline CSV and PNG |
| `admuter/labels.py` | Time parsing, label files, the record page's event log |
| `admuter/labeler.py`, `admuter/static/labels.html` | `admuter labels`: PC page to play recordings and edit their ad break marks. Remuxes each `.mkv` to an MP4 in `recordings/.label-previews/` (PyAV, no re-encode, time shifted to start at 0 as OpenCV reads it) so browsers can play and seek it. Saves `time,event` rows and keeps the first version as `<name>.labels.orig.csv`. |
| `admuter/mute.py`, `admuter/music.py` | BroadLink control and mpv playback |
| `admuter/googletv.py` | Google TV mute over Wi-Fi with androidtvremote2 (the Google TV phone remote's protocol): zeroconf discovery (run off the asyncio loop, since zeroconf attaches to a running loop and the blocking browse then finds nothing), `mute.host` as an address or a TV name, and a muter that reads the TV's muted state and presses mute only when it differs, then waits for the TV to confirm |
| `scripts/install-pi.sh`, `deploy/admuter.service` | Pi install and systemd user service |
| `scripts/update.sh` | Run by the service before each start: fast-forwards to `origin/main` and reruns the installer when it changed. If it fails (no network yet at boot) the start fails and `Restart=on-failure` retries every 5 s. |
| `scripts/train-picture.py` | Run on the PC: trains `football.npy` on every labeled recording, plus `tests/real/<recording>.npy` trained without that recording |
| `tests/recordings.py`, `tests/test_recordings.py`, `tests/real/` | Regression tests on the real recordings: baseline, known moments, held-out weights |
| `scripts/pull-recordings.ps1` | Run on the Windows PC: copies whatever in the Pi's `~/admuter-data/recordings` isn't in `$HOME\admuter-data\recordings` yet. Give Chris this instead of raw scp commands for recordings. |
| `case/admuter-case.scad`, `docs/CASE.md` | 3D printed case (base, lid with fan and tilt hinge ears, camera pod); STLs in `case/` are generated from the `.scad` and committed so printing needs only Bambu Studio |
| `tests/synthetic.py` | Generates fake "camera filming a TV" frames for tests |

## Detection details

- **Screen finding:** over 15 frames, `find_screen` thresholds three maps (mean brightness, mean color spread, temporal standard deviation) at several levels, so a bright wall or doorway touching the TV at one level is separate at another. Each outline becomes a quad with its sides refitted by line (`_straighten`, ignores plants and trim). Quads must not touch the frame edge, must fill their outline, and must change inside more than just outside; the best by size, fit, motion and closeness to 16:9 wins.
- **Screen tracking:** `ScreenTracker` (used by the live controller and by `evaluate`) takes the first find at once, then settles on the median of 3 looks, repeats every `screen.refind_minutes`, and pools up to 9 looks. A find that is elsewhere or clearly smaller is ignored until 24 looks in a row agree: NFL Network shrinks the picture during ads, and a PC monitor in view can look like a TV. Between finds, `RoomReference` phase-correlates the edges of the room with the TV masked out every 0.6 s and shifts the corners (translation only, error about 1 px; the 20261212 recording has a 35 px bump at 19:00). Tilt isn't modeled: the 20261213 recording drifts 30 px and 0.6 degrees, and the score bug stays within 3 px of its place in the flattened view through every bump. With a rotated real frame, overlays keep matching up to 1 degree of tilt and fail from about 1.5 until the next find; hand-set corners are never found again, so tilt adds up there. Manual corners from the phone page (stored in `state.json`) are pinned: never re-found, but they follow the same way.
- **Picture model:** the flattened view at 160x160 goes through MobileNetV2 (ImageNet weights from the ONNX model zoo, Apache 2.0, cut after the global pooling) with `cv2.dnn`, and a logistic regression on the 1280 features gives log-odds of game over ad. It is the only signal found that knows the game without a score bug: in booths, replays, promos and the shots before and after a break, the corner logo leaves together with the score bug. Training adds 2 altered copies of every frame (hue, saturation, gains, gamma, crop) so another TV or exposure still works; 224x224 input was no better at about twice the cost. The `Clip` layers were rewritten to the opset 10 form, because OpenCV 4.6 (Bookworm) can't read the newer one; OpenCV 4.6, 4.10 and 5.1 give the same features. Takes about 1 ms on the PC; not measured on the Pi.
- **Corner logos:** not counted for a sport with picture weights (`Detector.counts`). With the picture model they only made results worse, mostly because the plant and stat lines get learned as logos. They are still learned, shown and matched, and still count for sports without picture weights.
- **Overlay learning:** over 30 s of flattened game frames, `learn_overlays` finds the score bug and at most one corner logo: pixels near their median in 60% of frames with strong edges in the median image are the static overlay. `_ticker_mask` removes a news ticker first: rows with static edges at both sides of the screen and good coverage, grown through neighboring rows and on to the screen edge, tried at several tilts because slightly wrong corners tilt it. The strongest remaining component becomes the score bug, the next strongest in a corner the logo (`<name>-logo`, `extra`). A corner candidate whose still pixels reach the left or right side of the picture is skipped, since that is something in front of the TV (a plant was learned as a logo and stayed up through ads). The top edge doesn't count: the CBS logo touches it. Stored per sport as `scorebugs/<sport>/<name>.npz` + `.json` (box) + `.png` (preview).
- **Rolling learning:** one 30 s stretch finds both overlays only about 2 times in 3, because either can be washed out by what's behind it. `OverlayLearner` looks at the last 30 s again every 10 s for 2 minutes and keeps the best version of each by `_clarity` (outline pixels squared over box area). That prefers a whole bug over a half-hidden one (under about 4000 outline pixels, bugs matched ads at 0.45 to 0.55) and a clean logo over one joined to the picture's border. Both corners' logos are kept, since the first one found can be a network logo that stays through ads. Stopping as soon as one bug and one logo were found left both of those problems. It skips a look when the overlays found so far are missing from most of the last 10 s, so an ad that starts meanwhile isn't learned. Treating edges with a steady direction as static was tried for the logo and made learning worse (the logo merges with the picture's border).
- **Logo trust:** a logo can also stay up through ads (NFL Network's does). While no score bug or field shows, `Detector._weigh_extras` times how long each extra is up versus gone; one up for 45 s and longer than it was gone stops counting (`BugTemplate.trusted`, saved in the overlay's json).
- **Score bug matching:** normalized correlation on directed edges (horizontal and vertical gradient, so light-on-dark differs from dark-on-light) over the template's supported pixels only, so the picture behind the bug doesn't count. Built from plain `TM_CCORR` calls rather than a `matchTemplate` mask, to stay compatible with older OpenCV on the Pi. Gradients are capped at 400. The bug is matched as 2 halves that shift independently (28 px margin each way, scales 0.95 to 1.05) and averaged, which absorbs corner errors; 3 or more pieces let ticker boxes match in ads. Overlays under 160 px wide are matched whole and need a better match for the same score, since small text resembles other text by chance (`SMALL_PENALTY`; at 1.35 a player's stat line learned as a logo matched ad text at 0.6, at 1.85 the 20261212 recording starts muting the game). The margin is the same both ways because corner errors are: score bugs saved on the Pi sat 18 px lower than in the recording made the same day, outside the earlier 16 px vertical margin.
- **Field:** decides only for sports without picture weights; otherwise it is just measured and shown. HSV with the V channel scaled so the frame median is 128 (brightness evening). Once 20 frames with a confident score bug (>= 0.55) are seen, a decaying hue histogram fits the actual field hue range, always inside the profile's range. Grass filmed off the TV reads hue 76-100 with saturation above 150 (its middle was 84 in one recording and 95 in the other); ads are full of hue 92-115, so the profile's upper limit matters, and hue alone can't tell grass from cyan. Brightness before evening can: 90% of grass is under about 245, while half the same-hued ad area is above 248. `bright_max` is learned per game as the 90th percentile of the field color's brightness, and anything brighter isn't field. Without it, a hue limit of 102 cut conservative on the 20261212 recording from 97% to 78% of ad time muted. The field doesn't count until learned, so without picture weights and a score bug everything is muted. Gray-world color balance was tried and removed because a mostly-green frame gets balanced toward gray.
- **Lines:** pixels brighter than their surroundings (top-hat) with saturation under 110, where the field mask closes over them (so field on both sides), then `HoughLinesP`, deduplicated by angle and horizontal position. Grass color bleeds into the lines, so a stricter saturation limit finds none.
- **Decider rules:** a level from 0 (ad) to 1 (game) is filled and drained by evidence in log-odds: +1 in favor of the game, up to +6 for the score bug (match 0.42 to 0.65), and the picture capped at 6 either way. A preset is how much evidence times seconds calls an ad (conservative 8, balanced 5, aggressive 3); the game needs 6. So a clear ad mutes in about a second while an unclear picture takes several. A sport without picture weights uses the field instead, scaled so that no field mutes in 2 to 5 seconds and the field alone unmutes in about 18. Dark (mean gray < 25) for 20 s returns to game so a TV turned off mid-break unmutes. Phone buttons force a state: "ad" for 10 s, "game" for 60 s.

## Data folder (`~/admuter-data`)

`config.toml` (settings, from `config.example.toml`), `state.json` (phone page choices: enabled, sport, preset, manual corners, whether the TV is muted), `ir_codes.json`, `googletv-cert.pem` + `googletv-key.pem` (Google TV pairing), `scorebugs/<sport>/`, `sports/` (local profiles), `recordings/<name>.mkv` + `<name>.labels.csv` (+ `<name>.labels.orig.csv` and `.label-previews/` on the PC after `admuter labels`), `examples/{ad,game}/` (frames saved by the phone buttons, not used yet), `snapshot-*.jpg`.

Recordings are `.mkv` (survives an unclean stop better than mp4) with wall-clock timestamps from Picamera2's `FfmpegOutput`, so `video_frames` takes times from `CAP_PROP_POS_MSEC`. Evaluate writes `<video>.signals.csv` (cache for `--reuse-signals`), `.timeline.csv` and `.timeline.png` next to the video.

## Pi specifics

- NumPy, OpenCV, Flask, Picamera2 and cryptography come from apt; the venv uses `--system-site-packages`. Don't pip-install NumPy or OpenCV on the Pi, since they would shadow the apt builds Picamera2 is compiled against. `opencv-python-headless` is only in the `desktop` and `dev` extras.
- The installer gives the Pi user passwordless sudo (`/etc/sudoers.d/admuter-nopasswd`) so the update before each start can rerun it unattended, and so the phone page's Turn off works.
- Runs as a systemd **user** service with lingering enabled, so PipeWire audio (headphone jack or Bluetooth) works without a desktop login.
- Picamera2 `RGB888` arrays are BGR order, which OpenCV expects.
- Only one process can hold the camera; `record` and `snapshot` need the service stopped.
- Mute state is persisted; on startup a persisted "muted" sends an unmute, which keeps toggle-mode mute in step after a crash.

## Status and next steps

- Tuned on three real recordings from the Pi, with labels reviewed in `admuter labels`: `clip-20261212-1952` (a CBS game replayed on NFL Network, 19 minutes, 2 breaks), `clip-20261213-1337` (a Fox game, 44 minutes, 6 breaks, closed captions on, camera drifting) and `clip-20261213-1451` (the same Fox game later on, 41 minutes, 5 breaks).
- Balanced preset, as ad time muted / game seconds muted / wrong mutes / wrong unmutes / mute delay / unmute delay. Each row is the average over the score bugs learned at 10, 14 and 11 different times (some of which learned nothing or the wrong thing). "Field and logos" is the detector before the picture model. "Held out" uses weights trained without that recording, "other game" only on the other game, "shipped" on all three, so it flatters.

  | Recording | Field and logos | Other game | Held out | Shipped |
  | --- | --- | --- | --- | --- |
  | 20261212 | 98.7% / 82 / 0.1 / 0 / 2.4 / 0.9 | same as held out | 99.6% / 8 / 1.1 / 0 / 0.8 / 2.1 | 99.1% / 2 / 0 / 0 / 1.7 / 1.3 |
  | 20261213-1337 | 93.3% / 196 / 5.8 / 2.6 / 4.1 / 2.7 | 95.9% / 35 / 2.9 / 2.2 / 1.5 / 1.2 | 93.9% / 3 / 0 / 2.2 / 2.3 / 0.6 | 98.6% / 3 / 0 / 0.2 / 1.7 / 0.7 |
  | 20261213-1451 | 93.2% / 403 / 11.7 / 2.1 / 0.9 / 24.5 | 96.8% / 20 / 1.0 / 3.0 / 2.6 / 1.4 | 96.3% / 4 / 0 / 1.0 / 3.9 / 1.1 | 98.3% / 5 / 0 / 0 / 2.5 / 1.2 |

  The "other game" column was measured with 224x224 input. The 0.9 s mute delay of 20261213-1451 before the picture model came from muting the game before the break.
- The two Fox clips are the same game, so "held out" there still knows its stadium, booth and network graphics. Expect a new network to land between "other game" and "held out" until it is recorded and trained on.
- Still wrong with held-out weights (`open = true` in `moments.toml`): football footage in an ad (20261213-1337 at 33:48), soccer footage in an ad (20261213-1451 at 22:44), and bench close-ups before the first break of 20261212 (2:15). An ad filmed on the Fox studio set (20261213-1451 at 9:52) mutes 14 s late.
- Aggressive mutes 0.8 to 1 s sooner than balanced, for about 1 more wrong mute in each Fox clip.
- Measured and left out: the corner logo, the field and smoothing beside the picture model (all made it worse), and dropping the lean toward the game during ads (no clear gain).
- Break length, measured and left out: every break is a multiple of 15 s within about 1.5 s (30, 135, 150, 165 or 180 s), but making a return without a score bug easier near those times and harder between them gave no gain on held-out weights. The start is only known as well as the mute was timed, returns got slower when it was off (up to 5 s later on 20261212), and ads inside a break start on the same 15 s steps. Even with the start known exactly the gain was small. A minimum break length left more game muted after wrong mutes.
- Black frames: in all three recordings the TV never went black (mean brightness under 35 of 255) during the game, but did about 12 times between ads. On 20261212 (NFL Network) all 4 switches into and out of breaks have 1 to 3 black frames at 15 fps; on Fox none of the 22 do. So black can confirm an ad break but its absence says nothing, and 3 frames a second would miss many of them.
- To tune, run the regression tests and compare several `--learn-bug-at` times, since one learned score bug can look good by luck. Compare picture changes with held-out weights only.
- Next: recordings from other networks, camera spots and live (not replayed) games, then the BroadLink and music. Check on the Pi that a frame, with the picture model, stays under the 333 ms budget.
- Signals not used yet: loudness jumps.
- Spotify is not built in (raspotify would need Spotify Premium).

## Testing

`pytest` from the repo root after `pip install -e ".[dev]"`. Vision tests use `tests/synthetic.py`; `test_evaluate.py` writes a short MJPG video and runs the `evaluate` command end to end; `test_recordings.py` runs on the labeled recordings in `~/admuter-data/recordings` and has nothing to run where there are none. It uses the Pi's score bugs from `~/admuter-data/scorebugs-20261213` (a frozen copy of `scorebugs`, so learning more doesn't change the results) and one learned at a fixed time into a temporary folder. Results may not be worse than `tests/real/baseline.json`; `--update-baseline` saves new ones. Signals are cached as `<recording>.<score bugs>.<hash of the detection code>.signals.csv` next to the recordings, so only a detection change makes it slow (about 5 minutes). After adding a recording, run `scripts/train-picture.py`, then `--update-baseline`. `test_app.py` drives the controller and Flask API with a fake camera.
