# Recording games

The detector gets better with every recording it's tested and trained on. This guide covers recording a game on the Pi, copying it to your PC, marking the ad breaks exactly and testing the detector on it. The Pi needs to be set up first ([SETUP.md](SETUP.md)), and the PC needs `ADMUTER_PI` from [setup step 4](SETUP.md#4-first-start-and-connecting-from-your-pc).

The steps, in order:

1. [Record a game on the Pi](#1-record-a-game-on-the-pi)
2. [Set up the PC (once)](#2-set-up-the-pc-once)
3. [Copy new recordings to the PC](#3-copy-new-recordings-to-the-pc)
4. [Mark the ad breaks exactly](#4-mark-the-ad-breaks-exactly)
5. [Test the detector on them](#5-test-the-detector-on-them)

Each time after that, it's steps 1, 3, 4 and 5.

---

## 1. Record a game on the Pi

The more recordings the better. Each one is more footage to test and train the detector on. Different networks (CBS, Fox, NBC, ESPN, NFL Network, Amazon), day and night games, and a few different camera spots help most. Each recording needs at least two ad breaks, so aim for 20 minutes or more.

1. Make sure the ad muter is running (it starts on its own once [setup step 12](SETUP.md#12-run-it-for-real-and-start-on-boot) is done). To record without it muting anything, for example before muting is set up, run `systemctl --user stop admuter` and then `admuter record`.
2. On the phone page, open **Test recordings**. The name is filled in from the date and time, like `clip-20261215-1036`. Tap **Start recording**. Ad muting pauses while it records.
3. Play the game on the TV, live or recorded.
4. Tap **Ad started** when an ad break starts and **Game back** when the game returns. These only need to be close, since you fix them on the PC in [step 4](#4-mark-the-ad-breaks-exactly).
5. Tap **Stop and save recording**. Always stop it this way rather than unplugging the Pi.

Recordings are saved on the Pi in `~/admuter-data/recordings/`: the video (`.mkv`) and the ad break marks (`.labels.csv`). An hour takes about 2 GB, and **Test recordings** shows how much space is left. Delete a recording there once it's on the PC and backed up.

## 2. Set up the PC (once)

1. Install **Python** from <https://www.python.org/downloads/> (3.11 or newer). In the installer, tick **Add python.exe to PATH**.
2. Install **Git** from <https://git-scm.com/download/win> (if it isn't already installed).
3. In PowerShell:

   ```
   cd $HOME
   git clone https://github.com/CrispyCabot/sports-ad-muter.git
   cd sports-ad-muter
   py -m venv .venv
   .venv\Scripts\activate
   pip install -e ".[desktop]"
   ```

   Next time, only `cd $HOME\sports-ad-muter` and `.venv\Scripts\activate` are needed.

4. Install the AWS command line from <https://aws.amazon.com/cli/>, which the backup uses.

## 3. Copy new recordings to the PC

In PowerShell:

```
cd $HOME\sports-ad-muter
.venv\Scripts\activate
git pull
aws login
powershell -ExecutionPolicy Bypass -File .\scripts\pull-recordings.ps1
```

`aws login` can be skipped while you're still signed in. The script copies every recording on the Pi that isn't on the PC yet into `$HOME\admuter-data\recordings`, along with the Pi's learned score bugs. Then it backs them up to a private storage bucket on AWS (`sports-ad-muter-recordings`) and copies the marks and score bugs into this project's `data` folder. The first upload of a big recording takes a while.

To copy just one recording without the backup, use `scp` with its name:

```
scp "${env:ADMUTER_PI}:admuter-data/recordings/clip-20261215-1036.*" $HOME\admuter-data\recordings\
```

Run `pull-recordings.ps1` later so it gets backed up.

Only copy a recording once it has been stopped. A copy made while it was still recording stays cut short: delete it on the PC and run the script again.

## 4. Mark the ad breaks exactly

```
admuter labels
```

A page opens in your browser with every recording in `$HOME\admuter-data\recordings` listed down the side. The list updates by itself when the copy script brings new ones, and a click (or the up and down arrow keys) switches recordings. The first time you open a recording it takes a few seconds to get it ready to play.

The bar under the video shows ad breaks in red, low-importance game in yellow and the rest of the game in green. Play the video (keys `1` to `4` set the speed to 1x, 2x, 4x or 8x), and wherever a mark is wrong:

- **A:** the ad starts here. Inside a break it moves that break's start; in the game it adds a break up to the next mark, or the end. If that next mark is an ad starting, the two become one break. Press G where it ends.
- **L:** low-importance game ends here. In the game it adds a section from the last mark before here (the end of a break or a low-importance section) up to here, joined into one if it was low-importance game. If it should start later, go to where it starts and press L again: inside a low-importance section, L moves its start. Pressed inside a break, it ends the break there and makes the rest of it low-importance game.
- **G:** normal game from here. It ends the section you're in, or moves the end of the last one before you.
- **X:** deletes the section you're in.
- **[** and **]:** jump to the previous or next mark, to check each one quickly.
- **Ctrl+Z:** undo.

Mark booth shots and other game moments without a score bug as game, since it should learn those.

**Low-importance game** is for rare, odd moments you wouldn't mind it getting wrong, like a slideshow of an old player right after a break. They aren't used for training, and muting there doesn't count as a mistake. Use it sparingly, or the results look better than they are. Every change saves at once. The first change keeps the marks from the Pi in `<name>.labels.orig.csv`, in case you want them back. Close the page and press Ctrl+C in PowerShell when you're done. Then back up the corrected marks:

```
powershell -ExecutionPolicy Bypass -File .\scripts\backup-data.ps1
git add data
git commit -m "Back up ad muter data"
git push
```

## 5. Test the detector on them

The usual way is to let Claude Code test it, tune the detector and retrain it. Start Claude Code in `$HOME\sports-ad-muter` and say:

```
Follow docs/prompts/test-newest-recording.md
```

To run the test yourself instead:

```
admuter evaluate clip-20261215-1036
```

Use the recording's name. If no score bug was learned yet, add `--learn-bug-at 5:00` with a time when the game is on with the score showing, at least 2 minutes before an ad break. If it can't find the TV in the recording, see `--corners` in `admuter evaluate --help`. A score bug it learns is saved for later runs; `admuter bugs` lists them and `admuter bugs delete <name>` removes one.

It prints a table with a row for each sensitivity setting:

| Column | Meaning |
| --- | --- |
| ad time muted | Share of the ad time it had the TV muted. Higher is better. |
| game time muted | Game time it muted by mistake. Lower is better. |
| wrong mutes | Times it muted during the game, including early, over a second before the break. Lower is better. |
| wrong unmutes | Times it unmuted in the middle of a break. Lower is better. |
| breaks caught | Ad breaks it muted at some point, out of all marked breaks. |
| mute delay | Average seconds from the ad starting to muting. |
| unmute delay | Average seconds from the game coming back to unmuting. |

It also writes two files next to the video:

- `clip-20261215-1036.timeline.png`: a picture of the whole recording. Red is ad, green is game. The top row is your marks; the rows under it are each sensitivity setting; then the score bug match, the picture (above the line looks like the game) and the field share over time.
- `clip-20261215-1036.timeline.csv`: the same, second by second, for digging into a specific moment.

The football picture weights in this repo were trained on the recordings listed in `CLAUDE.md`, so results on those look better than on a new game.

To redo only the decisions without analyzing the video again, for example after changing sensitivity code, add `--reuse-signals`.
