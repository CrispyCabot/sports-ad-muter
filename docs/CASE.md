# 3D printed case

A Bengals case for the Pi 4: a black base and camera head, and an orange lid with WHO DEY on it in black. The camera sits in a head on top that tilts up and down. It sits flat on a shelf or the back of a couch, with the camera facing over the side opposite the power and HDMI ports.

![Case preview](../case/preview.png)

## What you need

- The four files in `case/`: `base.stl`, `lid.stl`, `lid-text.stl` (the WHO DEY letters) and `pod.stl`
- Black PLA and orange PLA
- One M3 x 40 mm bolt and one M3 nut, for the tilt hinge
- The fan and its four screws from the CanaKit case

## Print

Use PLA, the 0.20 mm standard profile and 15% infill. No supports are needed. The parts come in the right way up: the base open side up, the lid with the hinge ears up, and the camera head with its front face down.

1. **Camera head, black.** Open Bambu Studio, **File**, **Import**, pick `pod.stl`, set its filament to black and print it. It's small, and it shows whether the camera fits before you print the rest.
2. **Base, black.** Import `base.stl` and print it in black the same way.
3. **Lid, orange with black letters.** Start a new project and import `lid.stl` and `lid-text.stl` together. When Bambu Studio asks whether to load them as a single object with multiple parts, choose **Yes**, so the letters stay in place on the lid. Then one of these:
   - **With the AMS lite** (the four-spool holder that sits beside the A1): load orange and black in it. In the object list on the left, set the lid part's filament to orange and the `lid-text` part's to black, then print.
   - **Without the AMS lite**: load orange. Press **Slice**, then in the preview drag the layer slider on the right to 2.2 mm, the first layer of the letters. Right-click the slider's **+** and choose **Add color change**. Print; when the printer stops at that layer, follow its screen to swap in black. Everything above that layer comes out black, which is the letters and the hinge ears.

## Put it together

1. Push the camera board onto the four pegs inside the camera head, lens through the square window and ribbon connector at the bottom. If it's loose, a dot of hot glue on one peg holds it.
2. Screw the fan to the underside of the lid, label facing the Pi, so it blows down onto the Pi.
3. Press the Pi onto the four pegs in the base, ports lined up with the openings. Push the fan wires onto pins 4 and 6, as in step 2 of the setup guide.
4. Feed the camera ribbon down through the slot between the lid's hinge ears and plug it into the Pi (step 2 of the setup guide).
5. Drop the lid into the base.
6. Put the camera head between the ears, push the bolt through the ears and the head, and thread the nut into the hex pocket on the right ear. Tilt the camera, then tighten the bolt until it holds the angle.

## Change the design

The design is the text file `case/admuter-case.scad`. Install OpenSCAD (openscad.org) to view and change it. The words and colors are at the top (`label`, `orange`, `black`). To make new print files after a change, run this in the `case` folder:

```
openscad -D 'part="base"' -o base.stl admuter-case.scad
openscad -D 'part="lid"' -o lid.stl admuter-case.scad
openscad -D 'part="lid_text"' -o lid-text.stl admuter-case.scad
openscad -D 'part="pod"' -o pod.stl admuter-case.scad
```
