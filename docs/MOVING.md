# Moving the ad muter to another house

How to take a working ad muter to a new house, or bring it back up after the Wi-Fi, TV or sound bar changes. Commands marked **on the Pi** are typed after connecting with `ssh $env:ADMUTER_PI` ([setup step 4](SETUP.md#4-first-start-and-connecting-from-your-pc)) or through Raspberry Pi Connect. Text in angle brackets, like `<this>`, is something to replace.

## What moves with it and what doesn't

| Stays on the Pi, nothing to do | Has to be done again |
| --- | --- |
| Learned score bugs and the trained image model | The Pi's Wi-Fi |
| Sport, sensitivity, music files and settings | The BroadLink's Wi-Fi |
| Speakers it was paired with before | Bluetooth pairing, if the speaker is different |
| The learned mute button, if the same remote model is used there | The mute button, if the TV or sound bar is different |
| Automatic updates | Google TV pairing, if the TV is different |
| The phone page's name, `http://<lastname>-admuter.local:8080` | Camera aim, and TV corners if they were set by hand |

## Before you leave

Do these while the Pi is still on your Wi-Fi.

1. **Find out about the new house:**
   - Wi-Fi name and password, exactly as written, including capitals. Use the main network, not a guest one, since guest networks often stop devices from reaching each other. The network has to allow WPA2, which nearly all do; one set to WPA3 only may not let the Pi in.
   - Whether it has a 2.4 GHz network. The BroadLink only works on 2.4 GHz.
   - The TV and sound bar brands, and which remote mutes the sound.
   - Where the camera will go, and whether there's power there.
2. **Get the latest version.** Turn the Pi off and on while it still has your Wi-Fi, wait about 5 minutes, and check that **Version** at the bottom of the phone page (in advanced mode) went up if there was an update. That way the first start at the new house is a short one.
3. **Add the new Wi-Fi**, on the Pi. Keep the single quotes:

   ```
   sudo nmcli connection add type wifi con-name new-house ifname wlan0 ssid '<Wi-Fi name>' wifi-sec.key-mgmt wpa-psk wifi-sec.psk '<Wi-Fi password>'
   ```

   Then read back what was saved and check every letter:

   ```
   sudo nmcli -s -g 802-11-wireless.ssid,802-11-wireless-security.psk connection show new-house
   ```

   The Pi keeps your Wi-Fi too, and joins whichever one is in range. It joins yours again by itself if it comes back. To fix a mistake, run `sudo nmcli connection delete new-house` and add it again. If the name or password has a `'` in it, use the menus in `sudo nmtui` instead. For a hidden network, also run `sudo nmcli connection modify new-house 802-11-wireless.hidden yes`.
4. **Add your phone's hotspot as a backup**, on the Pi. If the new Wi-Fi doesn't work, turning the hotspot on gets you into the Pi without a screen, keyboard or network cable:

   ```
   sudo nmcli connection add type wifi con-name phone-hotspot ifname wlan0 ssid '<hotspot name>' wifi-sec.key-mgmt wpa-psk wifi-sec.psk '<hotspot password>' connection.autoconnect-priority -1
   ```

   The low priority makes it the last choice when several networks are in range. An iPhone's hotspot is named after the phone, often with a curly apostrophe (`Sam’s iPhone`). Rename it to something without one first, under **Settings**, **General**, **About**, **Name**.

   Try it once at home: turn the hotspot on, keep its settings screen open, and run `sudo nmcli connection up phone-hotspot`. The `ssh` window freezes, since the Pi has changed networks, and the phone shows one more connected device. Turn the hotspot off again and the Pi goes back to your Wi-Fi within a few minutes, or right away after a restart.
5. **Turn on remote access**, on the Pi, so you can fix things from home later:

   ```
   rpi-connect on
   rpi-connect signin
   ```

   Open the link it prints on your PC and sign in with a free Raspberry Pi ID. Then check that **Remote shell** works at <https://connect.raspberrypi.com>. It works from a phone's browser too, so at the new house every command marked **on the Pi** can be typed there, as long as the Pi is online. If it says `command not found`, first run `sudo apt install -y rpi-connect-lite`. If `rpi-connect on` says `Cannot start Raspberry Pi Connect: exit status 1`, run `rpi-connect vnc off`, which turns off screen sharing. That part needs a desktop, which this Pi doesn't have, and Remote shell works without it. `rpi-connect status` should say `Signed in: yes` and `Remote shell: allowed`.
6. **Clear any saved address**, on the Pi. A number address for the BroadLink or TV won't be right at the new house, and an empty setting finds it automatically. The same goes for a sound output that was picked by hand:

   ```
   admuter config reset mute.host
   admuter config reset music.audio_device
   ```

7. **Check that it starts by itself**, on the Pi. This should print `enabled`; if not, see [setup step 12](SETUP.md#12-run-it-for-real-and-start-on-boot):

   ```
   systemctl --user is-enabled admuter
   ```

8. **Clear out your recordings.** Test recordings show your room, so don't leave them on a Pi you're giving away. With the upload key set up, each one uploads and is deleted from the Pi by itself, so **Test recordings** on the phone page should list none. Delete any left there after copying them to your PC ([RECORDINGS.md step 3](RECORDINGS.md#3-copy-new-recordings-to-the-pc)).
9. **Remove the BroadLink from your BroadLink app**, so it can be added to someone else's.
10. **Turn it off properly.** Make sure the TV is unmuted, tap **Turn off** at the bottom of the phone page and wait 30 seconds before unplugging.

**Pack:** the Pi in its case, its own power supply, the BroadLink with its cable and a USB power plug, the speaker and its cable or charger, whatever holds the camera in place, a network cable, and a laptop. Know the Pi's password, which a laptop that has never connected to it will ask for.

**A screen and keyboard are only a last resort.** The Pi 4 has micro HDMI sockets, so a normal HDMI cable needs a micro HDMI adapter. Plug the screen into the socket next to the power before turning the Pi on. It shows a text sign-in with no desktop, so a mouse does nothing: type `pi`, then the password (nothing shows while you type it). Then `sudo nmtui` has menus for the Wi-Fi, and every command in this guide works.

## At the new house

Go in this order, since each step needs the one before it.

### 1. Put the Pi on the Wi-Fi

1. Plug the Pi in and wait about 5 minutes. It needs the internet to start, and a first start with an update takes longer.
2. On a phone on the same Wi-Fi, open `http://<lastname>-admuter.local:8080`. Type all of it, including `http://`.
3. If the page doesn't open, look for `<lastname>-admuter` in the router's app and use its number address, like `http://192.168.1.37:8080`.

If the Pi isn't in the router's app either, it didn't join the Wi-Fi:

1. Get it online another way:
   - **Your phone's hotspot**, if you added it before leaving. Turn it on, keep its settings screen open, and wait until it shows a connected device. If nothing connects in a few minutes, unplug the Pi and plug it back in.
   - **The network cable**, from the Pi to the router.
2. Open the Pi's command line: **Remote shell** at <https://connect.raspberrypi.com>, or from a laptop on the same hotspot or router, `ssh pi@<lastname>-admuter.local`. With the cable, the number address from the router's app works too.
3. Run `nmcli device wifi list` to check the Wi-Fi's name, delete the saved one with `sudo nmcli connection delete new-house`, and add it again with the command from [Before you leave](#before-you-leave).
4. Run `sudo reboot`, then turn the hotspot off or unplug the cable right away. After about 5 minutes, the phone page should open over Wi-Fi. Don't leave the Pi on the hotspot during a game, since it uploads its recordings, which are several GB.

A PC that has a number address saved for the Pi (check with `$env:ADMUTER_PI`) won't find it at the new house. Use `ssh pi@<lastname>-admuter.local` or the new number address instead.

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
3. If it's mounted the other way up than before, change **Camera is upside down** under **Settings** on the phone page, in advanced mode.
4. Put a game or any bright show on, not an ad. When the TV outline check shows, tap **Try again** to drop the corners from the old house, then **Yes, that's the TV** once the outline fits.
5. In advanced mode, open **What it sees**. The flattened picture should be just the TV, square and straight. If it isn't, tap the corners by hand under **TV corners**.

### 5. Check the speaker

A speaker on a cable needs no setup if you used a cable before; if not, see [setup step 10](SETUP.md#10-add-music). A Bluetooth speaker that was paired before reconnects when it's turned on near the Pi. A new one has to be paired once:

1. Turn the speaker on close to the Pi, make sure no phone or TV is connected to it, and put it in pairing mode (usually holding its Bluetooth button until a light blinks).
2. On the Pi, run `bluetoothctl`, then type:

   ```
   power on
   scan on
   ```

   Wait for a line with the speaker's name. The address next to it looks like `AA:BB:CC:DD:EE:FF`. If `power on` fails, type `exit`, run `sudo rfkill unblock bluetooth` and start again.
3. Type these one at a time, with that address:

   ```
   pair <AA:BB:CC:DD:EE:FF>
   trust <AA:BB:CC:DD:EE:FF>
   connect <AA:BB:CC:DD:EE:FF>
   scan off
   exit
   ```

   `trust` is what makes it reconnect by itself from then on.
4. Run `wpctl status`. The speaker should be under **Audio**, then **Sinks**, with a `*` in front of it. If it has no `*`, run `wpctl set-default <the number next to it>`. If it isn't listed, turn the speaker off and on, then see [setup step 10](SETUP.md#10-add-music).

Then, with either kind, tap play under **Music** on the phone page, check that it comes out of the speaker, and tap pause. With Bluetooth, also turn the speaker off and on once and check that it plays again after a minute.

### 6. Try it with a game

1. Turn on a game with the score showing. In **What it sees** (advanced mode), the network's name should appear within about a minute under **Score bug it's checking against**. With teams it hasn't seen before, the score bug may only match around 40% to 50%. That's fine as long as **Corner logo** or **Score bug** adds to the evidence most of the time.
2. If it stays at "None recognized yet", that network hasn't been taught, or it looks too different on this TV. Check the flattened picture first, then learn it under **Settings** ([setup step 9](SETUP.md#9-teach-it-the-score-bug)).
3. Watch one whole ad break. The TV should mute and music should start within a few seconds, and both should switch back when the game returns.
4. Tap **It's a commercial** and **It's the game** once each, to check muting by hand.

### 7. Hand it over

- Save the phone page to their phones' home screens (iPhone: **Share**, then **Add to Home Screen**; Android: menu, then **Add to Home screen**), and leave **Advanced mode** off on them.
- Reserve the Pi's address in their router if they use the number address, so it doesn't change.
- Show them the **Ad muting** switch, the two correction buttons, and **Turn off** before unplugging.
- Tell them it's a camera in their room. It looks for the TV, and during games it records video of the camera's whole view, which can include the room and anyone in it, and uploads it to your private storage so you can improve the detector. Recording starts once a game is on and keeps going until someone taps **Stop recording** or **Turn off**, or the Pi runs low on space, even with ad muting off. **It's a commercial** and **It's the game** each save one picture on the Pi. To stop the recordings, run `admuter config set recording.auto_start false` on the Pi.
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
