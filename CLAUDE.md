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
| `admuter/version.py` | Version shown at the bottom of the phone page: commit count and short hash of the git checkout (the Pi install is editable, so it runs from the repo) |
| `admuter/camera.py` | Picamera2 wrapper (imported lazily so the PC needs no Picamera2) and video file frame reader |
| `admuter/screen.py` | TV corner finding, corner ordering, perspective flattening to 640x360 |
| `admuter/follow.py` | Measures camera movement from the still room around the TV |
| `admuter/learner.py` | `OverlayLearner`: rolling learning of the score bug plus corner logo, shared by the phone page and `evaluate` |
| `admuter/scorebug.py` | Overlay learning from one stretch of frames, template matching, `BugLibrary` on disk |
| `admuter/field.py` | Per-game field color model, field share, field line counting |
| `admuter/detector.py` | Combines the above into one `Signals` row per frame |
| `admuter/decider.py` | Presets and the game level that decides game or ad |
| `admuter/sports/` | Sport profiles (`football.toml`) and their loader |
| `admuter/evaluate.py` | Offline scoring against labeled ad breaks, timeline CSV and PNG |
| `admuter/labels.py` | Time parsing, label files, the record page's event log |
| `admuter/labeler.py`, `admuter/static/labels.html` | `admuter labels`: PC page to play recordings and edit their ad break marks. Remuxes each `.mkv` to an MP4 in `recordings/.label-previews/` (PyAV, no re-encode, time shifted to start at 0 as OpenCV reads it) so browsers can play and seek it. Saves `time,event` rows and keeps the first version as `<name>.labels.orig.csv`. |
| `admuter/mute.py`, `admuter/music.py` | BroadLink control and mpv playback |
| `scripts/install-pi.sh`, `deploy/admuter.service` | Pi install and systemd user service |
| `scripts/update.sh` | Run by the service before each start: fast-forwards to `origin/main` and reruns the installer when it changed. If it fails (no network yet at boot) the start fails and `Restart=on-failure` retries every 5 s. |
| `scripts/pull-recordings.ps1` | Run on the Windows PC: copies whatever in the Pi's `~/admuter-data/recordings` isn't in `$HOME\admuter-data\recordings` yet. Give Chris this instead of raw scp commands for recordings. |
| `case/admuter-case.scad`, `docs/CASE.md` | 3D printed case (base, lid with fan and tilt hinge ears, camera pod); STLs in `case/` are generated from the `.scad` and committed so printing needs only Bambu Studio |
| `tests/synthetic.py` | Generates fake "camera filming a TV" frames for tests |

## Detection details

- **Screen finding:** over 15 frames, `find_screen` thresholds three maps (mean brightness, mean color spread, temporal standard deviation) at several levels, so a bright wall or doorway touching the TV at one level is separate at another. Each outline becomes a quad with its sides refitted by line (`_straighten`, ignores plants and trim). Quads must not touch the frame edge, must fill their outline, and must change inside more than just outside; the best by size, fit, motion and closeness to 16:9 wins.
- **Screen tracking:** `ScreenTracker` (used by the live controller and by `evaluate`) takes the first find at once, then settles on the median of 3 looks, repeats every `screen.refind_minutes`, and pools up to 9 looks. A find that is elsewhere or clearly smaller is ignored until 24 looks in a row agree: NFL Network shrinks the picture during ads, and a PC monitor in view can look like a TV. Between finds, `RoomReference` phase-correlates the edges of the room with the TV masked out every 0.6 s and shifts the corners (translation only, error about 1 px; the 20261212 recording has a 35 px bump at 19:00). Tilt isn't modeled: the 20261213 recording drifts 30 px and 0.6 degrees, and the score bug stays within 3 px of its place in the flattened view through every bump. With a rotated real frame, overlays keep matching up to 1 degree of tilt and fail from about 1.5 until the next find; hand-set corners are never found again, so tilt adds up there. Manual corners from the phone page (stored in `state.json`) are pinned: never re-found, but they follow the same way.
- **Overlay learning:** over 30 s of flattened game frames, `learn_overlays` finds the score bug and at most one corner logo: pixels near their median in 60% of frames with strong edges in the median image are the static overlay. `_ticker_mask` removes a news ticker first: rows with static edges at both sides of the screen and good coverage, grown through neighboring rows and on to the screen edge, tried at several tilts because slightly wrong corners tilt it. The strongest remaining component becomes the score bug, the next strongest in a corner the logo (`<name>-logo`, `extra`). A corner candidate whose still pixels reach the left or right side of the picture is skipped, since that is something in front of the TV (a plant was learned as a logo and stayed up through ads). The top edge doesn't count: the CBS logo touches it. Stored per sport as `scorebugs/<sport>/<name>.npz` + `.json` (box) + `.png` (preview).
- **Rolling learning:** one 30 s stretch finds both overlays only about 2 times in 3, because either can be washed out by what's behind it. `OverlayLearner` looks at the last 30 s again every 10 s for 2 minutes and keeps the best version of each by `_clarity` (outline pixels squared over box area). That prefers a whole bug over a half-hidden one (under about 4000 outline pixels, bugs matched ads at 0.45 to 0.55) and a clean logo over one joined to the picture's border. Both corners' logos are kept, since the first one found can be a network logo that stays through ads. Stopping as soon as one bug and one logo were found left both of those problems. It skips a look when the overlays found so far are missing from most of the last 10 s, so an ad that starts meanwhile isn't learned. Treating edges with a steady direction as static was tried for the logo and made learning worse (the logo merges with the picture's border).
- **Logo trust:** a logo can also stay up through ads (NFL Network's does). While no score bug or field shows, `Detector._weigh_extras` times how long each extra is up versus gone; one up for 45 s and longer than it was gone stops counting (`BugTemplate.trusted`, saved in the overlay's json).
- **Score bug matching:** normalized correlation on directed edges (horizontal and vertical gradient, so light-on-dark differs from dark-on-light) over the template's supported pixels only, so the picture behind the bug doesn't count. Built from plain `TM_CCORR` calls rather than a `matchTemplate` mask, to stay compatible with older OpenCV on the Pi. Gradients are capped at 400. The bug is matched as 2 halves that shift independently (28 px margin each way, scales 0.95 to 1.05) and averaged, which absorbs corner errors; 3 or more pieces let ticker boxes match in ads. Overlays under 160 px wide are matched whole and need a better match for the same score, since small text resembles other text by chance (`SMALL_PENALTY`; at 1.35 a player's stat line learned as a logo matched ad text at 0.6, at 1.85 the 20261212 recording starts muting the game). The margin is the same both ways because corner errors are: score bugs saved on the Pi sat 18 px lower than in the recording made the same day, outside the earlier 16 px vertical margin.
- **Field:** HSV with the V channel scaled so the frame median is 128 (brightness evening). Once 20 frames with a confident score bug (>= 0.55) are seen, a decaying hue histogram fits the actual field hue range, always inside the profile's range. Grass filmed off the TV reads hue 76-100 with saturation above 150 (its middle was 84 in one recording and 95 in the other); ads are full of hue 92-115, so the profile's upper limit matters, and hue alone can't tell grass from cyan. Brightness before evening can: 90% of grass is under about 245, while half the same-hued ad area is above 248. `bright_max` is learned per game as the 90th percentile of the field color's brightness, and anything brighter isn't field. Without it, a hue limit of 102 cut conservative on the 20261212 recording from 97% to 78% of ad time muted. The field doesn't count until learned, so with no score bug everything is muted. Gray-world color balance was tried and removed because a mostly-green frame gets balanced toward gray.
- **Lines:** pixels brighter than their surroundings (top-hat) with saturation under 110, where the field mask closes over them (so field on both sides), then `HoughLinesP`, deduplicated by angle and horizontal position. Grass color bleeds into the lines, so a stricter saturation limit finds none.
- **Decider rules:** a level from 0 (ad) to 1 (game) fills and drains; the state flips only at the ends, so weak or brief evidence counts a little instead of resetting a timer. Bug evidence ramps from 0.42 to 0.65 score. Field evidence ramps from half of `min_share` to `strong_share` (preset `field_scale` multiplies both), and is full at `min_share` with enough lines. Combined evidence under 0.3 drains the level in up to `ad_after` seconds; above, it fills in `game_after`. While in an ad the field alone fills it over `field_after` (10 to 20 s), because ads with grass or football footage kept unmuting. Dark (mean gray < 25) for 20 s returns to game so a TV turned off mid-break unmutes. Phone buttons force a state: "ad" for 10 s, "game" for 60 s.

## Data folder (`~/admuter-data`)

`config.toml` (settings, from `config.example.toml`), `state.json` (phone page choices: enabled, sport, preset, manual corners, whether the TV is muted), `ir_codes.json`, `scorebugs/<sport>/`, `sports/` (local profiles), `recordings/<name>.mkv` + `<name>.labels.csv` (+ `<name>.labels.orig.csv` and `.label-previews/` on the PC after `admuter labels`), `examples/{ad,game}/` (frames saved by the phone buttons, for a future classifier), `snapshot-*.jpg`.

Recordings are `.mkv` (survives an unclean stop better than mp4) with wall-clock timestamps from Picamera2's `FfmpegOutput`, so `video_frames` takes times from `CAP_PROP_POS_MSEC`. Evaluate writes `<video>.signals.csv` (cache for `--reuse-signals`), `.timeline.csv` and `.timeline.png` next to the video.

## Pi specifics

- NumPy, OpenCV, Flask, Picamera2 and cryptography come from apt; the venv uses `--system-site-packages`. Don't pip-install NumPy or OpenCV on the Pi, since they would shadow the apt builds Picamera2 is compiled against. `opencv-python-headless` is only in the `desktop` and `dev` extras.
- The installer gives the Pi user passwordless sudo (`/etc/sudoers.d/admuter-nopasswd`) so the update before each start can rerun it unattended, and so the phone page's Turn off works.
- Runs as a systemd **user** service with lingering enabled, so PipeWire audio (headphone jack or Bluetooth) works without a desktop login.
- Picamera2 `RGB888` arrays are BGR order, which OpenCV expects.
- Only one process can hold the camera; `record` and `snapshot` need the service stopped.
- Mute state is persisted; on startup a persisted "muted" sends an unmute, which keeps toggle-mode mute in step after a crash.

## Status and next steps

- Tuned on two real recordings from the Pi: `clip-20261212-1952` (a CBS game replayed on NFL Network, 19 minutes, 2 ad breaks) and `clip-20261213-1337` (a Fox game, 44 minutes, 6 ad breaks, one of them a 30 s split screen, with closed captions on and the camera drifting).
- Results as ad time muted / game time muted, for conservative, balanced and aggressive. "Pi bugs" are the score bugs learned live on the Pi.

  | Recording | Conservative | Balanced | Aggressive |
  | --- | --- | --- | --- |
  | 20261212, 10 `--learn-bug-at` times | 97% / 0:00 | 98% / 0:00 | 99% / 0:00 |
  | 20261213, Pi bugs | 95% / 0:45 | 97% / 0:57 | 98% / 1:12 |
  | 20261213, 8 `--learn-bug-at` times | 92-95% / 0:39-0:45 | 95-97% / 0:52-0:59 | 97-98% / 1:07-1:18 |

- Learning at 38:30 of 20261213 finds only the corner logo, not the score bug, and balanced then mutes 1:52 of game.
- The game time still muted on 20261213 has no score bug, logo or field on screen: a promo (11:27), the announcers' booth (26:55), a studio segment (34:59, fine to mute), a full-screen graphic (37:29) and a player's stats (37:49). Nothing measured now tells these from an ad, and waiting them out would delay every mute by over 10 s.
- The labels on 20261212 are 1 to 2 s late. The switches read from the frames are 140.0 to 305.4 s and 849.6 to 1030.2 s.
- Except for the Pi bugs, overlays were learned from the game they were scored on, so a network without a corner logo, or a logo that stays through ads, will do worse.
- Player stat lines and closed captions in a corner can still be learned as logos.
- To tune, run `evaluate` with several `--learn-bug-at` times, since one learned score bug can look good by luck.
- Detection takes about 14 ms a frame on the PC with 3 overlays; not measured on the Pi, where the budget is 333 ms.
- Next: recordings from other networks, camera spots and live (not replayed) games, then the BroadLink and music.
- Signals not used yet: black frames between ads, loudness jumps. Later option: a small image classifier trained from `examples/` and the recordings.
- Spotify is not built in (raspotify would need Spotify Premium).

## Testing

`pytest` from the repo root after `pip install -e ".[dev]"`. Vision tests use `tests/synthetic.py`; `test_evaluate.py` writes a short MJPG video and runs the `evaluate` command end to end; `test_app.py` drives the controller and Flask API with a fake camera.
