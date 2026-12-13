# 3D printed case

A case for the Pi 4 with the camera in a head on top that tilts up and down. It sits flat on a shelf or the back of a couch, with the camera facing over the side opposite the power and HDMI ports.

![Case preview](../case/preview.png)

## What you need

- The three files in `case/`: `base.stl`, `lid.stl` and `pod.stl`
- One M3 x 40 mm bolt and one M3 nut, for the tilt hinge
- The fan and its four screws from the CanaKit case

## Print

1. Open Bambu Studio, then **File**, **Import**, and pick the three `.stl` files. They come in the right way up: the base open side up, the lid with the hinge ears up, and the camera head with its front face down.
2. Use PLA, the 0.20 mm standard profile and 15% infill. No supports are needed.
3. Print `pod.stl` first. It's small, and it shows whether the camera fits before you print the rest.

## Put it together

1. Push the camera board onto the four pegs inside the camera head, lens through the square window and ribbon connector at the bottom. If it's loose, a dot of hot glue on one peg holds it.
2. Screw the fan to the underside of the lid, label facing the Pi, so it blows down onto the Pi.
3. Press the Pi onto the four pegs in the base, ports lined up with the openings. Push the fan wires onto pins 4 and 6, as in step 2 of the setup guide.
4. Feed the camera ribbon down through the slot between the lid's hinge ears and plug it into the Pi (step 2 of the setup guide).
5. Drop the lid into the base.
6. Put the camera head between the ears, push the bolt through the ears and the head, and thread the nut into the hex pocket on the right ear. Tilt the camera, then tighten the bolt until it holds the angle.

## Change the design

The design is the text file `case/admuter-case.scad`. Install OpenSCAD (openscad.org) to view and change it. To make new print files after a change, run this in the `case` folder:

```
openscad -D 'part="base"' -o base.stl admuter-case.scad
openscad -D 'part="lid"' -o lid.stl admuter-case.scad
openscad -D 'part="pod"' -o pod.stl admuter-case.scad
```
