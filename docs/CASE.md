# 3D printed case

A Bengals case for the Pi 4 that hangs on a wall: a black base and camera head, and an orange lid with WHO DEY on it in black. The base screws to the wall by two tabs on its top edge, and the lid screws onto the base at its four corners. The camera head sits on the lid beside the fan and looks out from the wall, the same way the fan faces, and tilts up and down on a bolt. Hung the right way up, the USB and Ethernet ports face right, the power, HDMI and audio ports face down, and the microSD card faces left.

![Case preview](../case/preview.png)

## What you need

- The four files in `case/`: `base.stl`, `lid.stl`, `lid-text.stl` (the WHO DEY letters) and `pod.stl`, or `admuter-case.3mf`, which holds all of them laid out on one plate
- Black PLA and orange PLA
- One M3 x 40 mm bolt and one M3 nut, for the tilt hinge
- Four M3 x 10 mm screws, for the lid. Plain machine screws work: they cut their own thread in the plastic.
- Two flat head (countersunk) wood screws, #6 or #8, about 1 inch long, for the wall, with drywall anchors unless they go into a stud
- The fan and its four screws from the CanaKit case

## Print

Use PLA, the 0.20 mm standard profile and 15% infill. No supports are needed. The parts come in the right way up: the base open side up, the lid with the hinge ears up, and the camera head with its front face down.

`admuter-case.3mf` opens in Bambu Studio (**File**, **Open Project**) with every piece on one plate, the lid and its letters already joined as one object. It is handy for looking the parts over, and it prints in one go with the AMS lite after setting each part's filament in the object list on the left (the letters black, the lid orange, the base and camera head black). Without the AMS lite, print the pieces one at a time:

1. **Camera head, black.** Open Bambu Studio, **File**, **Import**, pick `pod.stl`, set its filament to black and print it. It's small, and it shows whether the camera fits before you print the rest.
2. **Base, black.** Import `base.stl` and print it in black the same way.
3. **Lid, orange with black letters.** Start a new project and import `lid.stl` and `lid-text.stl` together. When Bambu Studio asks whether to load them as a single object with multiple parts, choose **Yes**, so the letters stay in place on the lid. Then one of these:
   - **With the AMS lite** (the four-spool holder that sits beside the A1): load orange and black in it. In the object list on the left, set the lid part's filament to orange and the `lid-text` part's to black, then print.
   - **Without the AMS lite**: load orange. Press **Slice**, then in the preview drag the layer slider on the right to 2.2 mm, the first layer of the letters. Right-click the slider's **+** and choose **Add color change**. Print; when the printer stops at that layer, follow its screen to swap in black. Everything above that layer comes out black, which is the letters and the hinge ears.

## Put it together

1. Push the camera board onto the four pegs inside the camera head, lens through the square window and ribbon connector toward the side with the notch. If it's loose, a dot of hot glue on one peg holds it.
2. Screw the fan to the underside of the lid, label facing the Pi, so it blows down onto the Pi.
3. Press the Pi onto the four pegs in the base, ports lined up with the openings. Push the fan wires onto pins 4 and 6, as in step 2 of the setup guide.
4. Plug the camera ribbon into the Pi (step 2 of the setup guide) and feed its other end up through the slot under the lid's hinge ears.
5. Set the lid on the base and screw it down with the four M3 x 10 mm screws at the corners.
6. Plug the ribbon into the camera, then put the camera head between the ears with the notch at the bottom, next to the slot. Push the bolt through the ears and the head, and thread the nut into the hex pocket on the right ear.

## Hang it

1. Hold the case against the wall where the camera sees the whole TV, with the WHO DEY letters the right way up. Mark the middle of both slots in the top tabs, using a level along the top edge.
2. Drill the two marks and put in the anchors, unless they hit a stud.
3. Drive both screws until the tabs sit flat against the wall. The slots are long side to side, so the case can slide a little left or right to level it before you tighten them.
4. To aim the camera left or right, back one screw out a few turns, so that side of the case stands off the wall and the case turns toward the other side. To aim it up or down, tilt the camera head, then tighten the bolt until it holds the angle.

Cables hang straight down from the power and audio ports on the bottom edge.

## Change the design

The design is the text file `case/admuter-case.scad`. Install OpenSCAD (openscad.org) to view and change it. The words and colors are at the top (`label`, `orange`, `black`). `turn_right` builds the camera head turned that many degrees to the right, as seen looking out from the wall (a negative number turns it left), for a fixed aim without backing out a wall screw. To make new print files after a change, run this in the `case` folder in PowerShell (OpenSCAD's folder must be on your PATH, and Python for the last line):

```
openscad --% -D part=\"base\" -o base.stl admuter-case.scad
openscad --% -D part=\"lid\" -o lid.stl admuter-case.scad
openscad --% -D part=\"lid_text\" -o lid-text.stl admuter-case.scad
openscad --% -D part=\"pod\" -o pod.stl admuter-case.scad
python make-3mf.py admuter-case.3mf
```
