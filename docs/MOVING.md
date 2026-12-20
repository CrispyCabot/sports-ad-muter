# Moving the ad muter to another house

How to take a working ad muter to a new house, or bring it back up after the Wi-Fi, TV or sound bar changes. Commands marked **on the Pi** are typed after connecting with `ssh $env:ADMUTER_PI` ([setup step 4](SETUP.md#4-first-start-and-connecting-from-your-pc)) or through Raspberry Pi Connect. Text in angle brackets, like `<this>`, is something to replace.

## What moves with it and what doesn't

| Stays on the Pi, nothing to do | Has to be done again |
| --- | --- |
| Learned score bugs and the trained image model | The Pi's Wi-Fi |
| Sport, sensitivity, music files and settings | The BroadLink's Wi-Fi |
| The learned mute button, if the same remote model is used there | The mute button, if the TV or sound bar is different |
| Automatic updates | Google TV pairing, if the TV is different |
| The phone page's name, `http://<lastname>-admuter.local:8080` | Camera aim, and TV corners if they were set by hand |

## Before you leave

Do these while the Pi is still on your Wi-Fi.

1. **Find out about the new house:**
   - Wi-Fi name and password, exactly as written, including capitals. Use the main network, not a guest one, since guest networks often stop devices from reaching each other.
   - Whether it has a 2.4 GHz network. The BroadLink only works on 2.4 GHz.
   - The TV and sound bar brands, and which remote mutes the sound.
   - Where the camera will go, and whether there's power there.
2. **Add the new Wi-Fi**, on the Pi. Keep the single quotes:

   ```
   sudo nmcli connection add type wifi con-name new-house ifname wlan0 ssid '<Wi-Fi name>' wifi-sec.key-mgmt wpa-psk wifi-sec.psk '<Wi-Fi password>'
   ```

   Then read back what was saved and check every letter:

   ```
   sudo nmcli -s -g 802-11-wireless.ssid,802-11-wireless-security.psk connection show new-house
   ```

   The Pi keeps your Wi-Fi too, and joins whichever one is in range. To fix a mistake, run `sudo nmcli connection delete new-house` and add it again. If the name or password has a `'` in it, use the menus in `sudo nmtui` instead. For a hidden network, also run `sudo nmcli connection modify new-house 802-11-wireless.hidden yes`.
3. **Turn on remote access**, on the Pi, so you can fix things from home later:

   ```
   rpi-connect on
   rpi-connect signin
   ```

   Open the link it prints on your PC and sign in with a free Raspberry Pi ID. Then check that **Remote shell** works at <https://connect.raspberrypi.com>. If it says `command not found`, first run `sudo apt install -y rpi-connect-lite`.
4. **Clear any saved address**, on the Pi. A number address for the BroadLink or TV won't be right at the new house, and an empty setting finds it automatically:

   ```
   admuter config reset mute.host
   ```

5. **Check that it starts by itself**, on the Pi. This should print `enabled`; if not, see [setup step 12](SETUP.md#12-run-it-for-real-and-start-on-boot):

   ```
   systemctl --user is-enabled admuter
   ```

6. **Clear out your recordings.** Test recordings show your room, so don't leave them on a Pi you're giving away. With the upload key set up, each one uploads and is deleted from the Pi by itself, so **Test recordings** on the phone page should list none. Delete any left there after copying them to your PC ([RECORDINGS.md step 3](RECORDINGS.md#3-copy-new-recordings-to-the-pc)).
7. **Remove the BroadLink from your BroadLink app**, so it can be added to someone else's.
8. **Turn it off properly.** Make sure the TV is unmuted, tap **Turn off** at the bottom of the phone page and wait 30 seconds before unplugging.

**Pack:** the Pi in its case, its own power supply, the BroadLink with its cable and a USB power plug, the speaker and its cable or charger, whatever holds the camera in place, a network cable, and a laptop.

## At the new house

Go in this order, since each step needs the one before it.

### 1. Put the Pi on the Wi-Fi

1. Plug the Pi in and wait about 5 minutes. It needs the internet to start, and a first start with an update takes longer.
2. On a phone on the same Wi-Fi, open `http://<lastname>-admuter.local:8080`. Type all of it, including `http://`.
3. If the page doesn't open, look for `<lastname>-admuter` in the router's app and use its number address, like `http://192.168.1.37:8080`.

If the Pi isn't in the router's app either, it didn't join the Wi-Fi:

1. Connect it to the router with the network cable. It then shows up in the router's app, and the phone page works.
2. Connect from a laptop on the same network with `ssh pi@<number address>`.
3. Run `nmcli device wifi list` to check the Wi-Fi's name, delete the saved one with `sudo nmcli connection delete new-house`, and add it again with the command above.
4. Unplug the cable. After a minute, the phone page should open over Wi-Fi.

Connecting from your own PC works the same as at home, unless you had saved a number address for the Pi. In that case use `ssh pi@<lastname>-admuter.local` or the new number address.

### 2. Put the BroadLink on the Wi-Fi

Skip this if the TV is muted over Wi-Fi as a Google TV.

1. Plug in the BroadLink on or next to the sound bar, with a clear view of the TV's remote sensor (usually bottom center), or the sound bar's if that remote was taught.
2. Reset it so it forgets the old Wi-Fi: hold the small reset button with a pin for about 5 seconds, until the light's blinking changes. The exact time and blinking vary by model, so go by the BroadLink app if it says something different.
3. With the phone on the 2.4 GHz Wi-Fi, open the **BroadLink** app and add the device. There's no need to add any remotes.
4. In the device's settings in the app, make sure **Lock device** is **off**. The Pi can't control it when it's locked.
5. On the Pi, check that it's found:

   ```
   admuter ir find
   ```

If the app can't connect it, the usual cause is the phone being on 5 GHz. Move closer to the router, or turn 5 GHz off in the router's settings until it's added.

### 3. Set up muting

**With the BroadLink,** on the Pi, with the TV on and not muted:

```
admuter ir test
```

The sound should mute, then come back 4 seconds later. If nothing happens, first check the BroadLink's aim. If the TV or sound bar is a different one, teach it their mute button, pointing the remote at the BroadLink from about a foot away, then test again:

```
admuter ir learn mute
admuter ir test
systemctl --user restart admuter
```

If learning never sees a button, the remote probably isn't infrared. If the TV is a Google TV, use the next part instead.

**With a Google TV,** on the Pi, with the TV on:

```
admuter tv find
admuter tv pair
admuter tv test
admuter config set mute.backend googletv
systemctl --user restart admuter
```

`pair` shows a code on the TV to type in. It's needed once for each TV. If `find` lists more than one TV, first pick one with `admuter config set mute.host "<TV name>"`. The TV only has to be paired again if it's a different TV or was factory reset.

### 4. Aim the camera

1. Put the camera across the room, as straight on to the TV as you can, with the whole TV and a little wall around it in view. [Setup step 7](SETUP.md#7-aim-the-camera-at-the-tv) has more tips.
2. Fix it firmly in place, where nobody will bump it.
3. If it's mounted the other way up than before, change **Camera is upside down** under **Settings** on the phone page.
4. Put a game or any bright show on, not an ad. Under **TV corners**, tap **Find automatically** to drop any corners set at the old house.
5. Open **What it sees**. The flattened picture should be just the TV, square and straight. If it isn't, tap the corners by hand under **TV corners**.

### 5. Check the speaker

Connect the speaker. A cable needs no setup. A Bluetooth speaker that was paired before reconnects when it's turned on near the Pi; a new one has to be paired ([setup step 10](SETUP.md#10-add-music)). On the phone page, tap play under **Music**, check that it comes out of the speaker, then tap pause.

### 6. Try it with a game

1. Turn on a game with the score showing. In **What it sees**, the network's name should appear within about half a minute under **Score bug it's checking against**, matching above 50%.
2. If it stays at "None recognized yet", that network hasn't been taught, or the score looks too different on this TV. Check the flattened picture first, then learn it under **Settings** ([setup step 9](SETUP.md#9-teach-it-the-score-bug)).
3. Watch one whole ad break. The TV should mute and music should start within a few seconds, and both should switch back when the game returns.
4. Tap **This is an ad** and **This is the game** once each, to check muting by hand.

### 7. Hand it over

- Save the phone page to their phones' home screens (iPhone: **Share**, then **Add to Home Screen**; Android: menu, then **Add to Home screen**).
- Reserve the Pi's address in their router if they use the number address, so it doesn't change.
- Show them the **Ad muting** switch, the two correction buttons, and **Turn off** before unplugging.
- Tell them it's a camera in their room. It looks for the TV, and during games it records video of the camera's whole view, which can include the room and anyone in it, and uploads it to your private storage so you can improve the detector. Recording starts once a game is on and keeps going until someone taps **Stop recording** or **Turn off**, or the Pi runs low on space, even with ad muting off. **This is an ad** and **This is the game** each save one picture on the Pi. To stop the recordings, run `admuter config set recording.auto_start false` on the Pi.
- Check that the Pi is online at <https://connect.raspberrypi.com> before you leave.

## If something changes later

| What changed | What to do |
| --- | --- |
| New Wi-Fi name or password | Add it to the Pi while the old Wi-Fi still works, or with a network cable (step 1). Then reset the BroadLink (step 2). Keeping the same name and password on a new router avoids all of this. |
| New TV or sound bar | Set up muting (step 3), then aim the camera (step 4). |
| Camera moved | Tap **Find automatically** (step 4). |
| Network changed its score graphics | Learn it again under the same name ([setup step 9](SETUP.md#9-teach-it-the-score-bug)). |
| Mute is backwards | Press mute on the remote once. If it keeps happening, use volume mode ([setup step 11](SETUP.md#11-set-up-muting-ir-blaster-first-google-tv-wi-fi-if-that-fails)). |

For anything else, see [Troubleshooting](SETUP.md#14-troubleshooting).
