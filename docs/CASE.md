# 3D printed case

A Bengals case for the Pi 4 that hangs upright on a wall: a black base and camera head, and an orange lid with WHO DEY on it in black. The base stands tall, screws to the wall by two tabs on its sides near the top, and the lid snaps onto the base with five clips, no screws. The camera head sits above the top of the case between two arms, looks out from the wall the same way the fan faces, and tilts up and down on a bolt, from 50 degrees up to 50 degrees down. Hung the right way up, the USB and Ethernet ports face down, the power, HDMI and audio ports face left, and the microSD card faces up, under the camera head.

![Case from the front, as it hangs](../case/preview.png)

![Case from an angle](../case/preview-angle.png)

## What you need

- The four files in `case/`: `base.stl`, `lid.stl`, `lid-text.stl` (the WHO DEY letters) and `pod.stl`, or `admuter-case.3mf`, which holds all of them laid out on one plate
- Black PLA and orange PLA
- One M3 x 40 mm bolt and one M3 nut, for the tilt hinge
- Two flat head (countersunk) wood screws, #6 or #8, about 1 inch long, for the wall, with drywall anchors unless they go into a stud
- The fan from the CanaKit case (no screws: it presses onto four pegs)

## Print

Use PLA and the 0.20 mm Standard profile, with these changes:

| Setting | Value | Why |
| --- | --- | --- |
| Build plate | the plate on the printer | first layer adhesion |
| Wall loops | 3 | the clips, wall tabs and camera arms flex and carry the case |
| Sparse infill | 20%, gyroid | strength in every direction |
| Supports | off | every overhang and bridge prints without them |
| Scale | 100% | the pins, clips and fan pegs are sized to grip |

The parts come in the right way up: the base open side up (its hinge arms and wall tabs sit on the plate beside it), the lid flat with the letters up, and the camera head with its front face down.

`admuter-case.3mf` opens in Bambu Studio (**File**, **Open Project**) with every piece on one plate, the lid and its letters already joined as one object. It is handy for looking the parts over, and it prints in one go with the AMS lite after setting each part's filament in the object list on the left (the letters black, the lid orange, the base and camera head black). Without the AMS lite, print the pieces one at a time:

`fan-test.stl` is a small square with the four fan pegs on it. Print it first to check that the fan presses on firmly before printing the lid.

1. **Camera head, black.** Open Bambu Studio, **File**, **Import**, pick `pod.stl`, set its filament to black and print it. It's small, and it shows whether the camera fits before you print the rest.
2. **Base, black.** Import `base.stl` and print it in black the same way.
3. **Lid, orange with black letters.** Start a new project and import `lid.stl` and `lid-text.stl` together. When Bambu Studio asks whether to load them as a single object with multiple parts, choose **Yes**, so the letters stay in place on the lid. Then one of these:
   - **With the AMS lite** (the four-spool holder that sits beside the A1): load orange and black in it. In the object list on the left, set the lid part's filament to orange and the `lid-text` part's to black, then print.
   - **Without the AMS lite**: load orange. Press **Slice**, then in the preview drag the layer slider on the right to 2.2 mm, the first layer of the letters. Right-click the slider's **+** and choose **Add color change**. Print; when the printer stops at that layer, follow its screen to swap in black. Everything above that layer is the letters and the four fan pegs.

## Put it together

1. Push the camera board onto the four pegs inside the camera head, lens through the square window and ribbon connector toward the side with the notch. If it's loose, a dot of hot glue on one peg holds it.
2. Press the Pi onto the four pegs in the base, ports lined up with the openings. Push the fan wires onto pins 4 and 6, as in step 2 of the setup guide.
3. Press the fan onto the four pegs on the front of the lid, label side down against the lid so it blows in onto the Pi, turned so its wires leave from the corner nearest the rectangular slot by the lid's edge. Push until the fan sits flat on the lid.
4. Plug the camera ribbon into the Pi (step 2 of the setup guide) and feed its other end out through the slot in the top end of the base, between the two hinge arms.
5. Set the lid on the base with its corner holes over the four pins on the corner posts and the fan plugs standing up through the rectangular slot, and press it straight down until the five clips on the sides click over its edge. To take it off again, pull the clips outward one at a time with a fingernail or a small flat screwdriver and lift the lid.
6. Plug the ribbon into the camera, then put the camera head between the arms with its notch toward the case, next to the slot. Push the bolt through the arms and the head, and thread the nut into the hex pocket on the right arm.

## Hang it

1. Hold the case against the wall where the camera sees the whole TV, standing tall with the camera head on top and the WHO DEY letters the right way up. Mark the middle of both slots in the side tabs, using a level across the two tabs.
2. Drill the two marks and put in the anchors, unless they hit a stud.
3. Drive both screws until the tabs sit flat against the wall. The slots run up and down, so if the two screws aren't quite level, slide one side of the case up or down until it is, then tighten them.
4. To aim the camera left or right, back one screw out a few turns, so that side of the case stands off the wall and the case turns toward the other side. To aim it up or down, tilt the camera head, then tighten the bolt until it holds the angle.

USB cables hang straight down from the bottom, and the power and audio cables leave from the left side. To reach the microSD card, tilt the camera head up.

## Change the design

The design is the text file `case/admuter-case.scad`. Install OpenSCAD (openscad.org) to view and change it. The words and colors are at the top (`label`, `orange`, `black`). `turn_right` builds the camera head turned that many degrees to the right, as seen looking out from the wall (a negative number turns it left), for a fixed aim without backing out a wall screw. To make new print files after a change, run this in the `case` folder in PowerShell (OpenSCAD's folder must be on your PATH, and Python for the last line):

```
openscad --% -D part=\"base\" -o base.stl admuter-case.scad
openscad --% -D part=\"lid\" -o lid.stl admuter-case.scad
openscad --% -D part=\"lid_text\" -o lid-text.stl admuter-case.scad
openscad --% -D part=\"pod\" -o pod.stl admuter-case.scad
openscad --% -D part=\"fan_test\" -o fan-test.stl admuter-case.scad
python make-3mf.py admuter-case.3mf
```
