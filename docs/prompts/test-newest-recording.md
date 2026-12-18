# Test the newest recording

Chris starts a Claude Code session in this repo on his PC and says: "Follow docs/prompts/test-newest-recording.md".

Before that, he downloads the Pi's uploaded recordings with `powershell -ExecutionPolicy Bypass -File .\scripts\pull-recordings.ps1` and checks and verifies its ad break marks in `admuter labels`.

## The task

1. Read `CLAUDE.md` in this repo and `CLAUDE.md` in CrispyCabot/agent-rules first, and follow them.
2. The newest recording is the last `clip-*.mkv` in `$HOME\admuter-data\recordings` when sorted by name, since names are `clip-YYYYMMDD-HHMM`. Say which one it is. If its `.labels.csv` has no `verified` row, stop and ask Chris to check its marks and press **Mark verified** in `admuter labels`.
3. Ask Chris which network and game it is and anything he noticed while recording, unless he already said.
4. Test it before training on it, so the result shows how the shipped detector does on footage it hasn't seen:
   - `admuter evaluate` with the shipped weights, both presets, with the Pi's score bugs (`tests/real/scorebugs`) and with score bugs learned at three or more `--learn-bug-at` times, since one learned score bug can look good by luck.
   - Report ad time muted, game seconds muted, wrong mutes, wrong unmutes and mute and unmute delays, as in the table in `CLAUDE.md`.
   - List each wrong mute and wrong unmute with its time in the video and what was on screen, so Chris can check it.
5. Add it to the regression tests:
   - Pick a `LEARN_AT` time for it in `tests/recordings.py`.
   - If the Pi learned score bugs for a network the frozen copy doesn't have, add them to `tests/real/scorebugs`.
   - Add the hard moments Chris points out, and the ones found in step 4, to `tests/real/moments.toml`.
   - Run `scripts/train-picture.py`, then the regression tests, and compare every recording with held-out weights before and after.
6. Tune where the results show a clear gain, judged with held-out weights on all recordings. Chris wants very quick switches, but a wrong mute or unmute in the middle of the game is worse than a slow one. Keep any change that makes another recording worse out, and write down what was tried and why it was left out.
7. Update the baseline with `--update-baseline` only once the results are final, and update the status section and table in `CLAUDE.md`.
8. Back up the data with `scripts/backup-data.ps1` and commit `data/`.
9. Run the whole test suite, then commit and push to main.
10. Tell Chris in a few plain sentences how the new recording did before and after, what changed, and anything he should check by watching the video.

## Coding rules (Chris's words)

- "Comments should be extremely minimal. Code should be self explaining. Comments should be used as a last resort."
- "Don't do catch all logic when you're coding, code for what is expected to happen. Every line of code should be intentional."
