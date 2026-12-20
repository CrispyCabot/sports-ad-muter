# Test the newest recording

Chris starts a Claude Code session in this repo on his PC and says: "Follow docs/prompts/test-newest-recording.md".

Before that, he downloads the Pi's uploaded recordings with `powershell -ExecutionPolicy Bypass -File .\scripts\pull-recordings.ps1` and checks and verifies its ad break marks in `admuter labels`.

## The task

1. Read `CLAUDE.md` in this repo and `CLAUDE.md` in CrispyCabot/agent-rules first, and follow them.
2. The newest recording is the last `clip-*.mkv` in `$HOME\admuter-data\recordings` when sorted by name, since names are `clip-YYYYMMDD-HHMM`. Say which one it is. If its `.labels.csv` has no `verified` row, stop and ask Chris to check its marks and press **Mark verified** in `admuter labels`. Say which network it is marked as (its `network:` row), and ask him to set it there if there is none.
3. Ask Chris which network and game it is and anything he noticed while recording, unless he already said.
4. Test it before training on it, so the result shows how the shipped detector does on footage it hasn't seen:
   - `admuter evaluate` with the shipped weights, both presets, with the Pi's score bugs (`tests/real/scorebugs`) and with score bugs learned at three or more `--learn-bug-at` times, since one learned score bug can look good by luck.
   - Report ad time muted, game seconds muted, wrong mutes, wrong unmutes and mute and unmute delays, as in the table in `CLAUDE.md`.
   - List each wrong mute and wrong unmute with its time in the video and what was on screen, so Chris can check it.
5. Add it to the regression tests:
   - Pick a time for it in `tests/real/learn-at.toml`.
   - If it shows the same game as another recording, give both the same game in `tests/real/games.toml`.
   - If the Pi learned score bugs for a network the frozen copy doesn't have, add them to `tests/real/scorebugs`, and its corner logo to `tests/real/scorebugs/football/logos`. List the recordings that show the same game as each in `tests/real/learned-from.toml`, so the `other-games` tests leave them out.
   - Add the hard moments Chris points out, and the ones found in step 4, to `tests/real/moments.toml`.
   - Run `scripts/train-picture.py`, then the regression tests, and compare every recording with held-out weights before and after. The `other-games` results matter most, since they show what the Pi does on a game it has never seen.
   - If training on it makes other recordings worse, add it to `LEFT_OUT` in `scripts/train-picture.py`. Its network's own weights (step 6) still train on it.
6. Compare the shared picture weights with weights per network:
   - Run `scripts/compare-networks.py` after step 5's training and tests. For every network with at least two games, it leaves out one whole game at a time and compares the shared weights with ones trained further on that network's other games. It prints the averages and a verdict for each network.
   - Follow the verdict, and don't change its limits or `PULL_TO_SHARED` to get another one. A network gets its own weights only with at least 3 games, fewer mistakes in at least 2 of them and more in none. All other networks, and the time before a network is recognized, use the shared weights.
   - The first time a verdict says to use the network weights, build the switch: `scripts/train-picture.py` also writes `admuter/sports/football-<network>.npy` (trained further from the shared weights on all of that network's recordings) and a version without each game for the regression tests, and the detector uses a network's weights while its score bug group is recognized (`network_of`) and the shared ones otherwise. Check that every recording of that network does in the regression tests what the comparison showed.
   - If a network already has its own weights and the verdict no longer supports them, remove them.
   - Update the per-network results in `CLAUDE.md`, also when nothing changes.
7. Tune where the results show a clear gain, judged with held-out weights on all recordings. Chris wants very quick switches, but a wrong mute or unmute in the middle of the game is worse than a slow one. Keep any change that makes another recording worse out, and write down what was tried and why it was left out.
8. Update the baseline with `--update-baseline` only once the results are final, and update the status section and table in `CLAUDE.md`.
9. Back up the data with `scripts/backup-data.ps1` and commit `data/`.
10. Run the whole test suite, then commit and push to main.
11. Tell Chris in a few plain sentences how the new recording did before and after, what changed, which networks have or are close to having their own weights, and anything he should check by watching the video.

## Coding rules (Chris's words)

- "Comments should be extremely minimal. Code should be self explaining. Comments should be used as a last resort."
- "Don't do catch all logic when you're coding, code for what is expected to happen. Every line of code should be intentional."
