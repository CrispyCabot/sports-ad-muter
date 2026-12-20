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

Recording is automatic. Once the ad muter is running ([setup step 12](SETUP.md#12-run-it-for-real-and-start-on-boot)) and ad muting is on, it starts a recording once it has seen the score bug or the network's corner logo for half of a minute (**Test recordings** shows how much of the last minute it has seen it), so turning it on during the pregame show records nothing yet. Ad muting keeps working while it records, and every switch it makes between game and ad is written into the recording's marks, so you only fix its mistakes in step 4.

A recording keeps going until you stop it, so one recording can cover a whole game, halftime show included. Turning ad muting off and back on doesn't stop it; the marks keep following the detector either way, and halftime, skips and low-importance stretches are yours to mark in step 4. A recording stops when:

- you tap **Stop recording** under **Test recordings** at the bottom of the phone page (it then waits until ad muting is turned off and back on before recording again),
- you tap **Turn off**: the recording is saved and uploaded, and then the Pi turns off. The phone page shows the upload's progress meanwhile. A full game is several GB, so this can take a while on a slow connection. Unplugging during the upload is safe, since a recording is only deleted from the Pi once it's uploaded, but the upload starts over the next time the Pi is on,
- less than 1 GB is free, or
- the ad muter stops or the Pi shuts down any other way (the recording is saved and uploads the next time it starts).

**Start recording** under **Test recordings** starts one by hand.

To stop recording by itself, run `admuter config set recording.auto_start false` on the Pi. `admuter config reset recording.auto_start` goes back to the default, which is on.

Once the Pi has its upload key (step 2), each finished recording is uploaded to a private storage bucket on AWS and then deleted from the Pi, so a Pi at someone else's house can still send recordings. Without the key they stay in `~/admuter-data/recordings/` on the Pi. An hour takes about 2 GB, and **Test recordings** shows how much space is left. It doesn't start recording by itself with less than 4 GB free, and a full game needs about 7 GB.

## 2. Set up the PC (once)

1. Install **Python** from <https://www.python.org/downloads/> (3.11 or newer). In the installer, tick **Add python.exe to PATH**.
2. Install **Git** from <https://git-scm.com/download/win> (if it isn't already installed).
3. In PowerShell:

   ```
   mkdir -Force $HOME\code\owned-apps\sports-ad-muter
   cd $HOME\code\owned-apps\sports-ad-muter
   git clone https://github.com/CrispyCabot/sports-ad-muter.git
   cd sports-ad-muter
   py -m venv .venv
   .venv\Scripts\activate
   pip install -e ".[desktop]"
   ```

   Next time, only `cd $HOME\code\owned-apps\sports-ad-muter\sports-ad-muter` and `.venv\Scripts\activate` are needed.

4. Install the AWS command line from <https://aws.amazon.com/cli/>, which the backup uses.
5. Give the Pi its upload key, with the Pi turned on at your house. This needs the ad muter's AWS stack, which is set up once with the steps in [infrastructure/README.md](../infrastructure/README.md). Sign in to AWS as yourself first:

   ```
   cd $HOME\code\owned-apps\sports-ad-muter\sports-ad-muter
   aws login
   powershell -ExecutionPolicy Bypass -File .\scripts\setup-pi-upload.ps1
   ```

   This makes a key for the AWS user `sports-ad-muter-pi`, which can only add files to the `incoming` folder of the recordings bucket, so the Pi can't read, change or delete anything. It sends the Pi its key and restarts the ad muter. Run it again for a second Pi, or to replace the key.

## 3. Copy new recordings to the PC

In PowerShell:

```
cd $HOME\code\owned-apps\sports-ad-muter\sports-ad-muter
.venv\Scripts\activate
git pull
aws login
powershell -ExecutionPolicy Bypass -File .\scripts\pull-recordings.ps1
```

`aws login` can be skipped while you're still signed in. The script downloads every recording the Pi has uploaded into `$HOME\admuter-data\recordings`, along with the Pi's learned score bugs. Then it backs everything up in the bucket and copies the marks and score bugs into this project's `data` folder. It ends with a list like this, then opens the label editor from step 4 when any recording still needs verifying:

```
New recordings: clip-20261220-1302
Need verifying (1):
  clip-20261220-1302
Opening the label editor. Press Ctrl+C here when you're done.
```

To copy a recording straight from a Pi at your house instead, for example one that has no upload key yet, use `scp` with its name, then run `pull-recordings.ps1` to back it up:

```
scp "${env:ADMUTER_PI}:admuter-data/recordings/clip-20261215-1036.*" $HOME\admuter-data\recordings\
```

## 4. Mark the ad breaks exactly

```
admuter labels
```

A page opens in your browser with every recording in `$HOME\admuter-data\recordings` listed down the side. Ones whose marks you haven't verified yet say **Needs verification**. The list updates by itself when the copy script brings new ones, and a click (or the up and down arrow keys) switches recordings. The first time you open a recording it takes a few seconds to get it ready to play.

The bar under the video shows ad breaks in red, low-importance game in yellow, the halftime show in purple, skipped footage in gray stripes and the rest of the game in green. Play the video (keys `1` to `5` set the speed to 1x, 2x, 4x, 8x or 16x), and wherever a mark is wrong:

- **A:** the ad starts here. Inside a break it moves that break's start; in the game it adds a break up to the next mark, or the end. If that next mark is an ad starting, the two become one break. Press G where it ends.
- **L:** low-importance game ends here. In the game it adds a section from the last mark before here (the end of a break or a low-importance section) up to here, joined into one if it was low-importance game. If it should start later, go to where it starts and press L again: inside a low-importance section, L moves its start. Pressed inside a break, it ends the break there and makes the rest of it low-importance game.
- **H:** the halftime show starts here. It works like A: inside the show it moves its start; in the game it adds the show up to the next mark. Press G where it ends, and mark its ads as ad breaks as usual. For now it isn't trained or scored on, the same as low-importance game; it's marked so halftime can be tried once there are enough examples.
- **S:** skip from here. It works like A. Use it for footage that isn't the usual feed, like a channel change or fast forwarding. Skipped footage is ignored completely: its frames are never read for training, the regression tests or `admuter evaluate`, so the detector carries on as if that stretch had never been recorded. Press G where the usual feed is back.
- **G:** normal game from here. It ends the section you're in, or moves the end of the last one before you.
- **X:** deletes the section you're in.
- **[** and **]:** jump to the previous or next mark, to check each one quickly.
- **Ctrl+Z:** undo.

Labels never overlap: the label you add or change wins, so a label it now covers is deleted and one it partly covers is trimmed. For example, pressing **End here** at 5:15 on a section that starts at 1:15 deletes an ad break marked from 2:30 to 2:45.

Mark booth shots and other game moments without a score bug as game, since it should learn those.

The page also shows where the TV is found, the same way training and the tests find it. The first time you open a recording it works this out in the background, which takes a few minutes for a long one; the text under the sections shows how far it has got.

- **Outline on the video:** green where the TV was found, blue where you set the corners by hand. If it sits on a painting, cuts off a corner, or is missing, the TV isn't being read right there.
- **Thin bar under the timeline:** red where the TV wasn't found, blue where you set the corners, orange ticks where the corners jumped.
- **Flattened picture:** pause to see the TV picture exactly as the detector reads it. Check the score bug isn't cut off at the edge.

When the outline is wrong, pause where it goes wrong and press **Set TV corners from here**, then click the TV's four corners. From there on, training, the tests and `admuter evaluate` use your corners, following small camera movements the way corners set on the phone page do. Press **Find the TV automatically from here** where it should go back to finding it, or delete a fix in its list. Esc cancels clicking corners. Fixes are saved as `<name>.corners.json` next to the recording and backed up with the marks. Changing them makes the next training and test run read that recording again. If the picture itself is unusable there, mark it skipped (S) instead.

**Low-importance game** is for rare, odd moments you wouldn't mind it getting wrong, like a slideshow of an old player right after a break. They aren't used for training, and muting there doesn't count as a mistake. Use it sparingly, or the results look better than they are. Every change saves at once. The first change keeps the marks from the Pi in `<name>.labels.orig.csv`, in case you want them back. To keep a recording but leave out a stretch of it, mark the stretch skipped (S). Changing what's skipped makes the next training and test run read that recording's video again. To drop a whole recording you don't want to train or test on, press **Delete recording**: it goes from the PC, the regression tests and the repo's label backups, and from S3 at the next backup. Retrain afterwards (step 5) so the shipped detector forgets it too. **Network** shows which network the recording is marked as. The Pi fills it in from the score bug it recognized, and the list on the left shows it too; pick another one if it's wrong or not set. Once you've checked every mark in a recording, press **Mark verified**; that saves a `verified` row in its marks file, and the list stops showing it as needing verification. Close the page and press Ctrl+C in PowerShell when you're done. Then back up the corrected marks:

```
powershell -ExecutionPolicy Bypass -File .\scripts\backup-data.ps1
git add data
git commit -m "Back up ad muter data"
git push
```

## 5. Test the detector on them

The usual way is to let Claude Code test it, tune the detector and retrain it. Start Claude Code in `$HOME\code\owned-apps\sports-ad-muter\sports-ad-muter` and say:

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
