# Setup guide

This guide takes a Raspberry Pi from the box to muting ads. No Raspberry Pi experience is needed. Every command goes in exactly as written; text in angle brackets, like `<this>`, is something to replace.

The steps, in order:

1. [What you need](#1-what-you-need)
2. [Put the Pi together](#2-put-the-pi-together)
3. [Put Raspberry Pi OS on the memory card](#3-put-raspberry-pi-os-on-the-memory-card)
4. [First start and connecting from your PC](#4-first-start-and-connecting-from-your-pc)
5. [Check the camera](#5-check-the-camera)
6. [Install the ad muter](#6-install-the-ad-muter)
7. [Aim the camera at the TV](#7-aim-the-camera-at-the-tv)
8. [Choose the sport](#8-choose-the-sport)
9. [Teach it the score bug](#9-teach-it-the-score-bug)
10. [Record test footage](#10-record-test-footage)
11. [Test the detector on your PC](#11-test-the-detector-on-your-pc)
12. [Add music](#12-add-music)
13. [Set up muting: IR blaster first, Google TV Wi-Fi if that fails](#13-set-up-muting-ir-blaster-first-google-tv-wi-fi-if-that-fails)
14. [Run it for real and start on boot](#14-run-it-for-real-and-start-on-boot)
15. [Move it to its new home](#15-move-it-to-its-new-home)
16. [Troubleshooting](#16-troubleshooting)

---

## 1. What you need

- Raspberry Pi 4 kit (the CanaKit has the Pi, case, power supply, microSD card and a USB card reader)
- Raspberry Pi Camera Module 3 and its ribbon cable
- A Windows PC on the same Wi-Fi network (the PC commands below are for PowerShell on Windows; on a Mac, see the note in step 4)
- Your phone
- Later: the BroadLink RM4C Mini IR blaster, and a speaker with an aux cable or Bluetooth

The parts this was built and tested with, bought December 2026:

| Part | Price paid |
|---|---|
| [CanaKit Raspberry Pi 4 4GB starter kit](https://www.amazon.com/dp/B07V5JTMV9) | $170 |
| [Raspberry Pi Camera Module 3](https://www.amazon.com/dp/B0C9PYCV9S) | $36 |
| [BroadLink RM4C Mini IR blaster](https://www.amazon.com/dp/B0CNCKFZK9) (not needed for a Google TV, see step 13) | $21 |

A cheaper build that should work, not tried yet. Prices and stock checked December 13, 2026, before shipping:

| Part | Price |
|---|---|
| [Raspberry Pi 4 1GB, board only](https://www.canakit.com/raspberry-pi-4.html) (CanaKit) | $38.15 |
| [CanaKit 3.5A USB-C power supply](https://www.canakit.com/raspberry-pi-4.html) (on the same page as the board) | $9.95 |
| [CanaKit fan](https://www.canakit.com/raspberry-pi-fan.html), the one the printed case's lid is made for | $7.95 |
| [Raspberry Pi Camera Module 3](https://www.canakit.com/raspberry-pi-camera-module-3-standard.html) (CanaKit) | $26.95 |
| [SanDisk Ultra 32GB microSD](https://www.pishop.us/product/microsd-card-32-gb-class-10-blank/) (PiShop) | $13.95 |
| [Aluminum heat sinks for the Pi 4, 3-pack](https://www.pishop.us/product/aluminum-heatsink-for-raspberry-pi-4b-3-pack/) (PiShop) | $2.95 |
| The [printed case](CASE.md) instead of the kit's case | filament |

That's $99.90 instead of $227. The ad muter uses less than a full Pi 4's speed, so the 1GB board is only a question of memory: check it on a Pi that has run through a whole game while recording, with `grep -e VmHWM -e VmRSS /proc/$(systemctl --user show admuter -p MainPID --value)/status` (VmHWM is the ad muter's peak) and `free -h` (the whole Pi). If the peak stays well under 500 MB, 1GB should be enough. Leave out the IR blaster for a Google TV. A Pi Zero 2 W ($15) is about 3 times slower and would miss the 3 looks a second.

You don't need a monitor, keyboard or mouse for the Pi. Everything is done from the PC over Wi-Fi.

## 2. Put the Pi together

1. Unplug everything before touching the boards.
2. Hold the Pi flat with the two rows of metal pins (the GPIO header) along the far edge, away from you, and the USB and network ports on your right. The small HDMI ports and the USB-C power port face you. The directions below use this view.
3. Stick on the heat sinks if the kit has them. Kits with three small ones put each on a different chip, in a line from the middle of the board toward the USB ports:
   - **Biggest:** the shiny silver square chip in the middle (the processor). If two are the same size, use one of those here.
   - **Middle:** the black chip just to the right of the processor (the memory).
   - **Smallest:** the small black chip just before the USB ports (the USB controller).

   Peel off the backing tape and press each one straight down for about 10 seconds. They must not touch each other or the pins.
4. Plug in the fan if the kit has one. There is no separate fan socket on a Pi 4; the fan's two wires go on the GPIO pins. Pins are numbered from the left end (the end away from the USB ports). The row along the very edge of the board is 2, 4, 6 and so on, and the inner row is 1, 3, 5 and so on; on the kit's pin card, the edge row is the right-hand column.
   - **Red wire:** the 2nd pin from the left in the edge row (pin 4, 5V).
   - **Black wire:** the 3rd pin from the left in the edge row (pin 6, ground).

   The fan runs whenever the Pi is on. If it's too loud, move the red wire to the 1st pin of the inner row (pin 1, 3.3V) for a slower, quieter fan.
5. Connect the camera ribbon cable to the Pi before closing the case:
   - Find the connector labeled **CAMERA** on the Pi, between the two small HDMI ports and the round headphone jack.
   - Gently lift the black plastic latch on that connector about 1 mm. It slides up; it doesn't come off.
   - Slide the cable in with the **shiny metal contacts facing the HDMI ports** (the blue strip faces the headphone jack). Push it in evenly until it stops.
   - Press the latch back down. Tug the cable very lightly; it should stay put.
   - The other end is usually already attached to the camera. If it isn't, use the same latch trick there with the contacts facing the camera's circuit board.
6. Close the case. Feed the ribbon through the case's slot if it has one. If it has none, lay the ribbon flat over the edge so it comes out straight and snap the lid on over it; the ribbon handles a gentle squeeze. If the lid won't close easily, the ribbon is bunched, so lay it flat again. A gentle bend is fine, but never fold it into a hard crease, which can break the wires inside. The camera check in section 5 shows whether it still works.
7. Peel the protective film off the camera lens if there is one.

Don't plug in the power yet.

## 3. Put Raspberry Pi OS on the memory card

This wipes the microSD card and puts a fresh operating system on it.

1. On your PC, download and install **Raspberry Pi Imager** from <https://www.raspberrypi.com/software/>.
2. Put the microSD card in the PC (use the kit's USB card reader if the PC has no slot).
3. Open Raspberry Pi Imager and choose:
   - **Device:** Raspberry Pi 4
   - **Operating system:** Raspberry Pi OS (64-bit), the first one in the list
   - **Storage:** the microSD card. Double-check it's the card and not another drive.
4. Click **Next**. When it asks about OS customisation, choose **Edit settings** (newer versions of Imager show these as separate steps instead). Fill in:
   - **Hostname:** `<lastname>-admuter`, with the recipient's last name. Step 4 saves this name on your PC once, so the PC commands in this guide can be copied and pasted as they are.
   - **Username:** `pi`
   - **Password:** pick one that is not the hostname, and keep it somewhere private, like a password manager or a note on the case. Never put it in this repository, which is public.
   - **Wireless LAN / Wi-Fi:** your Wi-Fi name (SSID) and password. The Pi 4 works on 2.4 GHz and 5 GHz networks. This only needs to be the Wi-Fi where you're setting it up; their Wi-Fi is added later with one command ([MOVING.md](MOVING.md)), with no need to write the card again.
   - **Wireless LAN country:** US
   - **Locale / time zone:** America/New_York, keyboard `us`
   - **Services:** turn on **Enable SSH** and choose **Use password authentication**
   - **Raspberry Pi Connect** (newer Imager versions): worth turning on. It lets you open the Pi's command line from a web browser anywhere, which is how you can fix or update it after it's at their house. It needs a free Raspberry Pi ID account. If you skip it here, see "Turn on remote access" in [MOVING.md](MOVING.md).
5. Save, then click **Yes** to write the card. It takes 5 to 15 minutes and checks itself at the end.
6. When Imager says it's finished, take the card out.

## 4. First start and connecting from your PC

1. Put the microSD card into the slot on the underside of the Pi (contacts facing up toward the board).
2. Plug in the power supply. A red light comes on and a green light flickers.
3. Wait about **5 minutes**. The first start sets things up and restarts once by itself.
4. On the PC, open **PowerShell** (press the Windows key, type `powershell`, press Enter).
5. Save the Pi's address on the PC, so every PC command in this guide can be pasted without editing. Replace `<lastname>` in both lines, then paste them once:

   ```
   [Environment]::SetEnvironmentVariable("ADMUTER_PI", "pi@<lastname>-admuter.local", "User")
   $env:ADMUTER_PI = "pi@<lastname>-admuter.local"
   ```

   The first line keeps it for every PowerShell window you open from now on; the second sets it in this window. To check it, run `$env:ADMUTER_PI`; it prints the address.

   On a Mac, run `echo 'export ADMUTER_PI="pi@<lastname>-admuter.local"' >> ~/.zshrc` once and open a new Terminal window. Then wherever this guide writes `$env:ADMUTER_PI` or `${env:ADMUTER_PI}`, write `${ADMUTER_PI}`, with the braces.
6. Connect to the Pi:

   ```
   ssh $env:ADMUTER_PI
   ```

   - The first time, it asks `Are you sure you want to continue connecting?`. Type `yes` and press Enter.
   - Type the password you picked. Nothing shows on screen while you type it; that's normal. Press Enter.
   - When the prompt changes to `pi@<lastname>-admuter:~ $`, you're typing commands on the Pi.
   - If it says the host can't be found, wait two more minutes and try again. If it still fails, find the Pi's address in your router's app (it shows up as `<lastname>-admuter`) and save that instead, for example run the two lines above with `pi@192.168.1.37` in place of `pi@<lastname>-admuter.local`. Some PCs never find the Pi by name, and the number address always works. Reserve that address for the Pi in your router's settings so it doesn't change.
   - If the Pi isn't in your router's app at all after 10 minutes, it didn't join the Wi-Fi. See "If the Pi never joins the Wi-Fi" below.
7. Bring the Pi up to date (this takes a few minutes):

   ```
   sudo apt update && sudo apt full-upgrade -y
   sudo reboot
   ```

   The connection closes while it restarts. Wait a minute, then connect again with the same `ssh` command.
8. Stop the PC from asking for the Pi's password on every `ssh` and `scp`. Type `exit` to get back to the PC, then run these once:

   ```
   ssh-keygen -t ed25519
   Get-Content $HOME\.ssh\id_ed25519.pub | ssh $env:ADMUTER_PI "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
   ```

   Press Enter at each question `ssh-keygen` asks, which leaves the key without a passphrase. If it says the key already exists, answer `n` and keep the one you have. The second line asks for the Pi's password one last time. After that, `ssh $env:ADMUTER_PI` connects without asking.

### If the Pi never joins the Wi-Fi

Sometimes Imager's Wi-Fi setting doesn't take, even though the hostname and password did. With a monitor plugged in, the sign of it is the Pi's Wi-Fi list showing your network but asking for its password. To fix it without a keyboard:

1. Power the Pi off, take out the card and put it in the PC. Open the small drive named `bootfs`.
2. Open `user-data` in Notepad. At the very end of the file, paste these three lines, keeping the two spaces before each `-`. Put your Wi-Fi name and password in place of `YOUR-WIFI-NAME` and `YOUR-WIFI-PASSWORD`, keeping the single quotes around them:

   ```
     - [ sh, -c, "rfkill unblock wifi; nmcli radio wifi on || true" ]
     - [ sh, -c, "nmcli connection add type wifi con-name home-wifi ifname wlan0 ssid 'YOUR-WIFI-NAME' wifi-sec.key-mgmt wpa-psk wifi-sec.psk 'YOUR-WIFI-PASSWORD' connection.autoconnect yes" ]
     - [ sh, -c, "nmcli connection up home-wifi || true" ]
   ```

   If the Wi-Fi name or password has a `'`, `"` or `\` in it, this form won't work; plug the Pi into the router with a network cable instead.
3. Open `cmdline.txt`. It's one long line ending in something like `ds=nocloud;i=rpi-imager-1797025610776`. Add 1 to the last digit (`...776` becomes `...777`). That makes the Pi run its first-start setup again. Keep it all on one line.
4. Save both files, eject the card, put it back in the Pi and power on. After about 5 minutes it shows up in your router's app. A monitor shows a sign-in screen after this; that's normal, and you can leave it there.

To leave the Pi's command line at any time, type `exit`. To stop a running command, press **Ctrl+C**.

## 5. Check the camera

1. On the Pi (connected with `ssh`), run:

   ```
   rpicam-hello --list-cameras
   ```

   You should see a line with `imx708`, which is the Camera Module 3. If it says `No cameras available`, power the Pi off with `sudo poweroff`, unplug it, and reseat the ribbon cable at both ends (step 2).
2. Take a test photo:

   ```
   rpicam-still -o test.jpg
   ```

3. Copy the photo to your PC to look at it. Open a **second** PowerShell window (this one stays on your PC) and run:

   ```
   scp "${env:ADMUTER_PI}:test.jpg" .
   start test.jpg
   ```

   The photo opens. It doesn't matter what it shows yet; the point is that the camera works.

## 6. Install the ad muter

On the Pi:

```
git clone https://github.com/CrispyCabot/sports-ad-muter.git
cd sports-ad-muter
./scripts/install-pi.sh
admuter --help
```

The install script installs the camera, image and music libraries, sets up the program, and creates a settings folder at `/home/pi/admuter-data`. When `admuter --help` prints a list of commands, it's installed.

**Settings.** Change any setting from the command line:

| Command | What it does |
| --- | --- |
| `admuter config` | Lists every setting with its value, its default and the allowed choices |
| `admuter config get music.volume` | Shows one setting |
| `admuter config set music.volume 60` | Changes one setting. A wrong name or value is refused with what's allowed. |
| `admuter config reset music.volume` | Puts one setting back to its default |

When the ad muter is running on its own (step 14), `set` and `reset` restart it so the change takes effect. Values with spaces go in quotes, for example `admuter config set music.audio_device "pipewire/bluez_output.AA_BB_CC_DD_EE_FF.1"`.

The settings live in `~/admuter-data/config.toml`, which has a short note above each one. You can also edit it directly with `nano ~/admuter-data/config.toml` (**Ctrl+O**, **Enter** to save, **Ctrl+X** to leave).

To update to a newer version later:

```
cd ~/sports-ad-muter && git pull && ./scripts/install-pi.sh
```

Once it runs on its own (step 14), it updates itself every time it starts, so restarting the Pi or running `systemctl --user restart admuter` is enough.

## 7. Aim the camera at the TV

The camera has to stay perfectly still. A 3D printed case that holds it at a set tilt is in [CASE.md](CASE.md).

The Pi finds the TV's four corners by itself and straightens the picture, so the exact distance and angle mostly don't matter. A few things help a lot:

- Put the camera **across the room, facing the TV as straight on as you can**, roughly level with the middle of the screen. A shelf, the back of the couch, or a 3D printed bracket on the back wall all work.
- The **whole TV should be in view** with a little wall around it, and the TV should fill at least a third of the picture's width. A TV that touches the edge of the camera's picture isn't found.
- **Fix the camera firmly in place.** The Pi follows a slow sag or a small bump by watching the room around the TV, but not a camera that has been turned or moved to another spot.
- Avoid lamps or windows that reflect in the screen.
- Don't mount it right under or right over the TV; looking up or down at a steep angle makes the score hard to read.
- It can be mounted upside down if that's easier. Then turn on **Camera is upside down** under Settings on the phone page, and the picture is turned right side up (hand-set TV corners move with it).
- The camera focuses by itself.

To check the placement, turn the TV on with a game (or any show), then on the Pi run:

```
admuter run
```

It prints a line with the phone page address. On your phone (on the same Wi-Fi), open:

```
http://<lastname>-admuter.local:8080
```

Type the whole address, with `http://` at the start and `:8080` at the end. Chrome works best; Firefox's HTTPS-Only Mode blocks the page. If the phone can't open it, use the Pi's number address instead. Find it by running `hostname -I` on the Pi (the first number, for example `http://192.168.1.37:8080`).

On the phone page:

- Open **What it sees**. The flattened TV view should show just the TV picture, square and straight, with no wall around it.
- If it shows the wrong thing, open **TV corners**, tap the TV's corners in order (top left, top right, bottom right, bottom left) on the camera picture, then tap **Save corners**. **Find automatically** goes back to automatic.
- Use automatic when it works. Corners set by hand follow small camera movements, but not a move to another spot. After moving the camera, tap **Find automatically**, with the game on rather than an ad.

Press **Ctrl+C** in PowerShell to stop `admuter run` when you're done.

For a quick check without the phone, `admuter snapshot` saves two pictures in `~/admuter-data` (`snapshot-camera.jpg` with the found corners drawn on, and `snapshot-tv.jpg`, the flattened view). Copy them to the PC with `scp "${env:ADMUTER_PI}:admuter-data/snapshot-*.jpg" .`

Only one program can use the camera at a time. If something says the camera is busy, stop the other one first (Ctrl+C, or `systemctl --user stop admuter` once it runs on its own from step 14).

## 8. Choose the sport

The detector is built around sport profiles. Each profile says what the sport looks like on screen, and each sport keeps its own learned score bugs. Football is the first and the default.

- See the available sports: `admuter sports`
- Change it for good: `admuter config set detector.sport football`. This also clears a sport picked on the phone page.
- Change it from the phone: **Settings**, then **Sport**. The phone choice is remembered and overrides the config file.

A new sport is added with a new profile file; see "Adding a sport" in the README.

The **Sensitivity** setting next to it picks how eager it is:

- **Conservative:** mutes about 3 to 4 seconds into an ad break; fewest wrong mutes.
- **Balanced:** about 2 seconds. Start here.
- **Aggressive:** about 1 second; catches ads sooner but mutes by mistake more often.

## 9. Teach it the score bug

The score bug is the box with the score and clock that the network shows during play. The ad muter learns what each network's looks like by watching the screen while the game is on: the score bug stays put while everything behind it moves. While the score is hidden, as in replays, crowd shots and the announcers' booth, the ad muter goes by the whole picture instead, which it has been trained to tell apart from ads.

1. Turn on a game with the score showing and start `admuter run` on the Pi.
2. On the phone page, open **Settings**, type the network name (for example `CBS`) and tap **Learn score bug**.
3. Keep the game on screen. Learning takes 2 minutes, so start early in a stretch of normal play with the score showing most of the time. Replays and crowd shots in between are fine, and if a break starts early, the ads are skipped. To stop and start over, tap **Cancel learning**; nothing is saved.
4. The page lists what it learned with its picture, under the name you typed (`cbs`). Check that it's the score and clock, not a news ticker, and that it doesn't include a piece of one. If it's wrong, delete it and learn again. Network logos in the corner aren't used for football. **What it sees** then shows how well the score bug matches, which should be high (above 50%, usually 60% to 90%) while the score is showing and low (mostly under 40%) during ads.

**Without a score bug.** The picture alone still catches the ads, but with a few more mistakes, so learn one for each network.

**Bad learning.** Each learned score bug in **Settings** has a **Delete** button. When you tap **This is an ad** and a score bug still matches, it's counted next to that score bug ("matched during 2 ads"); that usually means it learned something that stays on screen during ads, like a ticker, so delete it and learn again. From the Pi's command line, `admuter bugs` lists them and `admuter bugs delete cbs` deletes one. Bars that run across the whole screen, like the NFL Network ticker, are skipped when learning, along with everything between them and the edge of the screen.

Do this once for each network they watch (CBS, FOX, NBC, ESPN, Prime Video and so on). If a network changes its graphics, learn it again with the same name; it is saved next to the old one.

**Groups.** Everything learned under one name is a group: `fox` and `fox-2` both belong to `fox`. When the ad muter starts, it tries one group at a time until it recognizes the score bug on screen, then uses only that group. **What it sees** shows that group's score bugs under **Score bug it's checking against**. If it says none is recognized while the score is showing, that network hasn't been taught yet. After a channel change it finds the new group by itself, usually within half a minute of the new score showing. Give each network its own name, and don't end a name with a dash and a number, like `espn-2`, since that counts as part of `espn`.

Learned score bugs are stored on the Pi in `~/admuter-data/scorebugs/football/`, so the ones you teach at your place come along to their house. A new ad muter starts with every score bug in the repo's `data/scorebugs` folder, and each update adds ones that are new there. `scripts\backup-data.ps1` (run by `pull-recordings.ps1`) copies the Pi's score bugs into that folder on the PC; commit and push it to share them. A score bug deleted on one ad muter doesn't come back with updates.

**Reset.** If it seems stuck on the wrong score bug or field color, for example after changing games, tap **Reset** at the bottom of **What it sees**. It forgets both and works them out again within a few seconds of the score showing, without a restart. The score bugs you taught stay saved; to remove one, use **Delete** in **Settings**.

**Why it decided.** **What it sees** lists every piece of evidence and how much it adds, where above 0 says game and below 0 says ad:

- **Image model:** whether the whole picture looks like the game or an ad, from -6 to +6.
- **Score bug:** up to +6 while the recognized score bug shows. When it's hidden it adds nothing, since replays hide it too.
- **Field:** only counted in a sport without an image model, so not for football.
- **Black screen:** networks often go black as a break starts or ends, so a switch is likelier just after: -3 for 5 seconds after a black during the game, +3 for 2 seconds after a longer one during an ad. It adds nothing the rest of the time.
- **Lean toward the game:** always +1, so unclear pictures don't mute.

The **game level** moves up or down with the total. At 0% it calls an ad and at 100% the game, and the line under the list says how many seconds until it switches.

**Field check.** Football is decided by the score bug and the picture. The field only decides in a sport without a trained picture, but it's always shown: **What it sees** has a second picture, where what it counts as field is tinted green, field lines it found are drawn in red, and the spot of the recognized score bug is outlined. The outlines show where each was learned, so the real one can sit a little off its outline and still match. If the field isn't mostly green during play, or no red lines show on a clear shot of the field, send a few of these pictures for tuning.

## 10. Record test footage

Real game footage is the best way to tune it before Christmas. The plan: record a game (for example the Bengals game) on your DVR or streaming service, play it back on your TV, and let the Pi film it while you mark the ad breaks on your phone.

1. Put the camera in the first spot (straight on). The ad muter must be running (`admuter run`, or the background service from step 14).
2. Open the phone page (`http://<lastname>-admuter.local:8080`) and open **Test recordings**.
3. Type a name, for example `bengals-spot1`, and tap **Start recording**. Ad muting pauses while it records, and the page shows **Recording** with a timer.
4. Start the game playback on the TV.
5. Each time an ad break starts, tap **Ad started**. When the game comes back, tap **Game back**. Being a second or two late is fine.
6. When you're done, tap **Stop and save recording**. Always stop it this way rather than unplugging the Pi.

Then film from two more spots, for example off to one side and farther back, named `bengals-spot2` and `bengals-spot3`. These can be shorter, 20 to 30 minutes each with at least two ad breaks.

**Test recordings** lists every recording with its size and how many ad breaks were marked, and each has a **Delete** button. It also shows how much space is left.

To record without the ad muter muting anything at all (for example before the IR blaster is set up), stop the background service with `systemctl --user stop admuter` and run `admuter record` instead of `admuter run`. The page works the same way.

Recordings are saved in `~/admuter-data/recordings/`: the video (`bengals-spot1.mkv`) and the ad break marks (`bengals-spot1.labels.csv`). An hour takes about 2 GB. Check free space with `df -h /` (look at the **Avail** column).

### Make a small copy to share

A full recording is large (about 300 MB for 20 minutes), too big to send to some tools. `admuter export` makes a small copy with only the TV, the way the detector sees it, at 3 frames a second. It's split into parts under 9 MB. On the Pi:

```
admuter export clip-20261212-1952
```

Use your recording's name. It takes a few minutes and makes a folder `~/admuter-data/recordings/clip-20261212-1952-tv` with the parts, a copy of the ad break marks and one camera photo showing where it found the TV. The copy script in step 11 brings it to the PC with everything else.

`admuter evaluate` works on a part directly and knows where in the recording it starts.

### Writing ad break times by hand instead

If you'd rather note the ad break times from the DVR's clock, write them in a text file, one break per line, as start and end times:

```
start,end
0:14:20,0:17:05
0:31:40,0:34:10
```

When a camera clip starts partway into the game recording, pass where it started with `--offset` when testing (step 11), and the times are shifted to match. For example, if spot 2's clip started at 0:30:00 on the DVR clock, use `--labels breaks.csv --offset 0:30:00`.

## 11. Test the detector on your PC

This runs the detector over a recording and compares its decisions with your ad break marks. It runs on the PC because it's faster there, but the same commands work on the Pi too.

### One-time PC setup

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

### Copy the recordings and score bugs to the PC

From the `sports-ad-muter` folder on the PC, after the recording has stopped:

```
git pull
aws login
powershell -ExecutionPolicy Bypass -File .\scripts\pull-recordings.ps1
```

The script copies every recording and folder in the Pi's `~/admuter-data/recordings` that isn't in `$HOME\admuter-data\recordings` on the PC yet, and skips the rest. A file copied while it was still recording stays cut short, so delete it on the PC and run the script again. It also copies the learned score bugs.

Then it backs everything up: the videos go to a private storage bucket on AWS (`sports-ad-muter-recordings`), and the ad break marks and score bugs also go into the `data` folder of this project. `aws login` signs the PC in for that; skip it if you're still signed in. The first upload of a recording takes a while.

### Check the ad break marks

The test is only as good as your marks, so check them before testing. In the same PowerShell window:

```
admuter labels
```

A page opens in your browser with every recording in `$HOME\admuter-data\recordings` listed down the side. The list updates by itself when the copy script brings new ones, and a click (or the up and down arrow keys) switches recordings. The first time you open a recording it takes a few seconds to get it ready to play.

The bar under the video shows ad breaks in red, low-importance game in yellow and the rest of the game in green. Play the video (keys `1` to `4` set the speed to 1x, 2x, 4x or 8x), and wherever a mark is wrong:

- **A:** the ad starts here. Inside a break it moves that break's start; in the game it adds a break up to the next mark, or the end. Press G where it ends.
- **L:** low-importance game ends here. In the game it adds a section from the end of the last break (or last low-importance section) up to here. If it should start later, go to where it starts and press L again: inside a low-importance section, L moves its start. Pressed inside a break, it ends the break there and makes the rest of it low-importance game.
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

### Run the test

```
admuter evaluate $HOME\admuter-data\recordings\bengals-spot1.mkv
```

If no score bug was learned yet, add `--learn-bug-at 5:00` with a time when the game is on with the score showing, at least 2 minutes before an ad break; it learns the score bug from the recording first. Without it, one is learned 30 seconds into the first stretch of game. If it can't find the TV in the recording, see `--corners` in `admuter evaluate --help`.

The score bug it learns is saved and used again in later runs. To start over, delete it with `admuter bugs delete <name>` (`admuter bugs` lists the names).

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

- `bengals-spot1.timeline.png`: a picture of the whole recording. Red is ad, green is game. The top row is your marks; the rows under it are each sensitivity setting; then the score bug match, the picture (above the line looks like the game) and the field share over time.
- `bengals-spot1.timeline.csv`: the same, second by second, for digging into a specific moment.

The football picture weights in this repo were trained on the recordings listed in `CLAUDE.md`, so results on those look better than on a new game.

Run it for each spot. To try the decisions again without re-analyzing the video (for example after changing sensitivity code), add `--reuse-signals`.

The results, the timeline pictures and the CSVs are what's needed to tune the detector, so keep them.

## 12. Add music

The Pi plays its own songs on a speaker during ad breaks, fades them in, and pauses them when the game comes back. Music started from the phone page pauses when the game comes back too.

1. Connect a speaker:
   - **Bluetooth (a surround system or Bluetooth speaker):** put the speaker in pairing mode, then on the Pi run `bluetoothctl` and type these one at a time (replace the address with the one that appears next to the speaker's name after `scan on`):

     ```
     power on
     scan on
     pair <AA:BB:CC:DD:EE:FF>
     trust <AA:BB:CC:DD:EE:FF>
     connect <AA:BB:CC:DD:EE:FF>
     exit
     ```

     If `power on` says `Failed to set power on`, Bluetooth is switched off on the Pi. Type `exit`, run `sudo rfkill unblock bluetooth`, then start again from `bluetoothctl`.

     Then run `wpctl status`. The speaker should be listed under **Audio**, then **Sinks**, with a `*` in front of it. If it's listed without the `*`, run `wpctl set-default` with the number next to it. `install-pi.sh` installs Bluetooth audio, lets it work with nobody signed in at a screen, and stops the Pi from starting the desktop, whose login screen would otherwise claim the speaker. If the speaker isn't listed at all, reboot once, and if it's still missing, rerun `./scripts/install-pi.sh` from `~/sports-ad-muter`, then `bluetoothctl connect` the speaker again.

     Once trusted, the speaker reconnects by itself when it's turned on near the Pi. Keep the Pi within about 5 to 10 meters of it with nothing big in between, because the Pi's antenna is small. The Pi's Wi-Fi shares that radio, so if songs skip, connect the Pi to the router's 5 GHz network.
   - **Aux cable:** plug it into the Pi's headphone jack. Then run `sudo raspi-config`, choose **System Options**, then **Audio**, pick **Headphones**, and finish.
2. Add songs (mp3, m4a, aac, flac, ogg, opus or wav):
   - **From a phone:** open **Music** on the phone page, then **Songs**, and tap **Add songs from this phone**.
   - **From a YouTube link:** under **Songs**, paste the link into **Add a song from a YouTube link** and tap **Add**. The Pi downloads it, cuts the silence off both ends and adds it to the list in a minute or so. It stays on that Pi only; to give a song to every ad muter, use the private songs repo below.
   - **From the PC:** copy a folder of songs into the Pi's music folder, then reload the phone page:

     ```
     scp (Get-ChildItem "$HOME\Music\Game Day").FullName "${env:ADMUTER_PI}:admuter-data/music/"
     ```

   - **From the private songs repo (Chris's ad muters):** the songs in CrispyCabot/admuter-music are added automatically. Its README covers adding songs from the PC. To set up a new ad muter for it, run this on the Pi:

     ```
     ssh-keygen -t ed25519 -f ~/.ssh/admuter-music -N "" -C "$(hostname) songs"
     cat ~/.ssh/admuter-music.pub
     ```

     On GitHub, open the admuter-music repo's **Settings**, then **Deploy keys**, then **Add deploy key**. Paste the line that `cat` printed, name it after the Pi, leave **Allow write access** off, and save. Then on the Pi:

     ```
     git clone -c core.sshCommand="ssh -i ~/.ssh/admuter-music -o StrictHostKeyChecking=accept-new" git@github.com:CrispyCabot/admuter-music.git ~/admuter-music
     ~/sports-ad-muter/scripts/sync-music.sh
     ```

     From then on, every start pulls new songs. A song removed on the phone page stays removed even if it's still in the repo.

   Songs stay on the Pi in `~/admuter-data/music` and never go in this repo, because it's public.
3. On the phone page, open **Music** and tap play. Drag the bar under the song's name to skip ahead or back within the song. Under **Songs**, tap a song's name to play it, use the arrows to change the order, **Play next** to put it right after the current song, and the shuffle button to mix up the order. The slider sets the volume.
4. If the sound comes out of the wrong place, run `mpv --audio-device=help` on the Pi, then pick one with `admuter config set music.audio_device <name>`. `admuter config set music.fade_seconds 3` sets how gradual the fades are.
5. Optional, if the house has **Spotify Premium**: the Pi can be a Spotify speaker instead of playing its own songs. Free Spotify accounts can't pick it.

   ```
   admuter config set music.player spotify
   systemctl --user restart admuter
   ```

   Then in the Spotify app, on a phone on the same Wi-Fi, start a playlist, tap the speaker icon and pick **Ad Muter**. Pause it right away; from then on it plays during ad breaks and pauses when the game comes back, the same as the Pi's own songs. The phone page's play, skip and volume controls work on it too. The Pi remembers the account, so this is only needed once. To go back to the Pi's own songs, run `admuter config set music.player songs` and restart.

## 13. Set up muting: IR blaster first, Google TV Wi-Fi if that fails

Try the BroadLink first. If `admuter ir learn mute` keeps saying no remote button was seen even from close up, the remote probably isn't infrared (many Google TV remotes use Bluetooth). Then, if the TV is a Google TV, use [Google TV over Wi-Fi](#if-the-ir-blaster-doesnt-work-mute-a-google-tv-over-wi-fi) below instead.

### The IR blaster (BroadLink)

The BroadLink RM4C Mini sends the TV remote's mute button over infrared, and the Pi talks to it over Wi-Fi. This can wait until the blaster arrives; everything else works without it (the app then just logs "Would mute the TV").

1. Install the **BroadLink** app on your phone and add the RM4C Mini by following the app (it joins your Wi-Fi; it needs a 2.4 GHz network). You don't need to add any remotes in the app.
2. In the app, open the device's settings and make sure **Lock device** is **off**. The Pi can't control it when it's locked.
3. On the Pi, check that it can be found:

   ```
   admuter ir find
   ```

   It prints the BroadLink's address. You can leave `mute.host` empty and it finds the BroadLink by itself each time, or set it with `admuter config set mute.host <address>` to skip the search.
4. Teach it the mute button. First decide which remote mutes the sound: if the sound bar is connected to the TV with HDMI ARC, the TV remote's mute usually mutes the sound bar too. Try that by hand first. If it doesn't, use the sound bar's remote instead.

   ```
   admuter ir learn mute
   ```

   Within 30 seconds, point the remote at the BroadLink from about a foot away and press **Mute** once.
5. Test it:

   ```
   admuter ir test
   ```

   The TV should mute, then unmute 4 seconds later.
6. Turn it on: `admuter config set mute.backend broadlink`.

**Toggle or volume mode.** Most mute buttons toggle, so a missed signal (someone walking in front of the blaster) can leave it backwards. The app remembers whether it muted, and unmutes on restart, which keeps this rare. If it keeps getting out of step, switch to volume mode: learn the volume buttons with `admuter ir learn volume_down` and `admuter ir learn volume_up`, then run `admuter config set mute.mode volume` and `admuter config set mute.volume_steps 10` (how many presses down and back up).

**Placement.** Put the BroadLink on or next to the sound bar, aimed at the TV's IR sensor (usually bottom center of the TV), or at the sound bar's sensor if you taught the sound bar remote.

### If the IR blaster doesn't work: mute a Google TV over Wi-Fi

A Google TV (Hisense, TCL, Sony and others) can be muted over Wi-Fi the same way the Google TV phone remote does it, so no BroadLink is needed. The TV also reports whether it's muted, so it can't end up backwards. If a sound bar is connected with HDMI ARC, muting the TV usually mutes the sound bar too.

1. Turn the TV on. It has to be on the same Wi-Fi network as the Pi.
2. Check that the Pi can find it:

   ```
   admuter tv find
   ```

   It prints each TV's name and address. If it finds only one, you can leave `mute.host` empty. If the house has more than one, set the right one by name, in quotes, for example `admuter config set mute.host "Living Room TV"`. A name keeps working if the router gives the TV a new address; an address works too.
3. Pair the Pi with the TV (once per TV):

   ```
   admuter tv pair
   ```

   A code shows on the TV. Type it in and press Enter. The pairing is saved in `~/admuter-data` (`googletv-cert.pem` and `googletv-key.pem`).
4. Test it:

   ```
   admuter tv test
   ```

   The TV should mute, then unmute 4 seconds later.
5. Turn it on: `admuter config set mute.backend googletv`.

## 14. Run it for real and start on boot

1. Make the program start by itself whenever the Pi is powered on:

   ```
   systemctl --user enable --now admuter
   ```

   Stop any copy you started with `admuter run` first (Ctrl+C in its window), since only one can use the camera.

   Each time it starts, it first gets the latest version from GitHub and reruns the installer if anything changed. Updating can add a few minutes to that start. It needs the internet to start: without it, it keeps retrying every few seconds. The installer turns off sudo's password prompt for your Pi user so this can run with nobody there, which is how Raspberry Pi OS used to come set up. To see what the update did, run `sudo journalctl --user-unit admuter -b`.

2. On the phone, open `http://<lastname>-admuter.local:8080` and add it to the home screen (iPhone: Share, then **Add to Home Screen**; Android: menu, then **Add to Home screen**).

The phone page has:

- **Ad muting switch:** turns the whole thing on or off.
- **This is an ad:** mutes now. It unmutes when the game is back.
- **This is the game:** unmutes now and won't mute again for a minute.
- **Turn off** (at the bottom): shuts the Pi down properly. After 30 seconds it's safe to unplug. To turn it back on, unplug it and plug it back in.
- **Version** (at the very bottom): goes up with every update, so after a restart it shows whether the update arrived.
- Each of those two buttons also saves the current picture as a labeled example (in `~/admuter-data/examples/`) for tuning later.

Useful commands:

| Command | What it does |
| --- | --- |
| `systemctl --user status admuter` | Shows whether it's running |
| `sudo journalctl --user-unit admuter -f` | Shows its log live (Ctrl+C to stop watching). Each mute and unmute is logged with the reason. |
| `systemctl --user restart admuter` | Restarts it, for example after editing `config.toml` by hand |
| `systemctl --user stop admuter` | Stops it, for example before recording or `admuter snapshot` |
| `systemctl --user disable admuter` | Stops it from starting on boot |

To turn the Pi off safely, tap **Turn off** on the phone page or run `sudo poweroff`, then wait 30 seconds and unplug it. Unplugging it without that is usually fine, but it can damage a file the Pi was saving at that moment.

## 15. Move it to its new home

Follow [MOVING.md](MOVING.md). It covers what to do before you leave (adding their Wi-Fi, remote access, deleting your recordings) and at their house (the BroadLink's Wi-Fi, muting, camera, speaker). The score bugs and settings come along on the Pi.

## 16. Troubleshooting

| Problem | What to try |
| --- | --- |
| `ssh: Could not resolve hostname <lastname>-admuter.local` | Wait a few minutes after power on. If the Pi is in your router's app, save its number address instead (step 4). If it isn't, see "If the Pi never joins the Wi-Fi" (step 4). |
| `No cameras available` | Power off, unplug, reseat the ribbon cable with the contacts facing the right way (step 2). |
| Camera is busy / `Device or resource busy` | Another `admuter` is using the camera. Stop it first (step 7). |
| Phone page won't open | Phone must be on the same Wi-Fi. Try the number address from `hostname -I`. Check `admuter run` or the service is running. |
| Phone page opens on the PC but not the phone | The browser may be forcing `https://`. Try Chrome, or turn off Firefox's HTTPS-Only Mode. Also turn off any VPN on the phone. |
| "Looking for the TV" stays up | Make sure the TV is on with a bright picture and fully in view, or tap the corners on the phone page. |
| A recording saves only the `.labels.csv`, with no `.mkv` video | The phone page shows **Video problem** while recording when the video isn't being written. Stop the ad muter (Ctrl+C, or `systemctl --user stop admuter`), then run `python3 ~/sports-ad-muter/scripts/check-recording.py`. It records 5 seconds and prints any error. |
| Score bug match stays low during the game | Check the flattened view is straight (step 7), then delete the score bug and learn it again for that network (step 9). |
| Ads never get muted | Look at the score bug's picture in **Settings**. If it isn't the score and clock, delete it and learn again (step 9). |
| Everything gets muted, even the game | Check in **What it sees** that the flattened picture is the whole TV, then learn the score bug (step 9). |
| Mutes during replays or close-ups | Short wrong mutes can happen when the score is hidden and the picture looks like an ad, like a promo for another show. Try **Conservative** sensitivity, and send the test results so the detector can be tuned. |
| TV mute ends up backwards | Use volume mode (step 13), or Google TV over Wi-Fi, which checks whether the TV is muted. |
| No music | Check that **Music** on the phone page lists songs and plays when you tap play. If it says playing but nothing comes out, check `wpctl status` from step 12. |
| `admuter: command not found` | Run `cd ~/sports-ad-muter && git pull && ./scripts/install-pi.sh` again. |
