# Assembly guide

Allow an evening: about an hour for the mechanics, the rest for soldering
and the first start. Parts and tools are listed in
[hardware/BOM.md](../hardware/BOM.md).

![All parts, exploded](img/exploded.png)

The frame is two identical side plates joined by three shelves. The motors
bolt to the plates at the bottom, the electronics sit above them, the
battery above that, and the switch on top. The heavy motors stay low, which
makes the robot easy to balance and hard to hurt when it falls.

Each side plate has a flat side and a ribbed side. The flat side faces in,
towards the motors and shelves; the ribs face out, towards the wheel. The
ribs, and the curved walls along the front and back of each shelf, are what
keep the frame from leaning sideways.

## Before you start

- Print the parts ([print settings](../hardware/BOM.md#printed-parts)).
- Check the fits on the first printed plate: an M3 screw should drop
  through the holes, and a nut should press into a shelf's hex pocket with
  a firm push. If they are too tight, rebuild the parts with a hole
  allowance ([hardware/cad/README.md](../hardware/cad/README.md)) rather
  than drilling.
- Push an M3 nut into each of the four hex pockets of every shelf (twelve
  in all). They sit on the inner side of the flanges. A screw from the
  other side pulls a reluctant nut home.

## 1. Motors

![Motors on the side plates](img/step1_motors.png)

Bolt one motor to the flat side of each side plate with four M3 × 8 screws
from the ribbed side. The round boss on the motor centres itself in the
large hole. Turn each motor so its cable points **up**, towards the shelves.

Tighten the screws firmly but stop when they are snug: the motor's threads
are only 4.5 mm deep and the plate is plastic.

## 2. Electronics shelf and battery shelf

![Lower two shelves fitted](img/step2_shelves.png)

Both lower shelves go in with their flanges pointing **up**, like trays.

- The **electronics shelf** (the one with four slotted posts and a notch
  in its front and back wall) goes on the lowest row of holes, just above
  the motors. Lead the motor cables up through the notches.
- The **battery shelf** (four long strap slots and a window at one end)
  goes on the middle row. Put the window on the side where your battery
  lead will come down.

Each shelf takes four M3 × 10 screws from the outside of the plates into
the nuts in its flanges. Leave them slightly loose until both plates and
both shelves are in, stand the frame on a flat table, then tighten.

On the electronics shelf the posts end 6 mm in front of the nut pockets.
Lay the shelf on one flange, slide a nut flat under the end of each post
into its pocket and press it home with a screwdriver tip, then turn the
shelf over for the other two. A nut that will not stay put can be pulled
in with a screw from the outside.

Before fitting the battery shelf, thread the two velcro straps through its
slots. It is fiddly afterwards.

If the board is already soldered, screw it to the electronics shelf now
(step 3) and fit the shelf with the board on it. Once the battery shelf is
in, only 32 mm of headroom is left above the board: enough for the short
arm of the hex key, but slow going.

## 3. Electronics

Solder the perfboard first, on the bench, following
[wiring.md](wiring.md). A layout that fits the 50 × 70 mm board:

```
        ┌──────────────────────────────────────────┐
        │ o                                      o │   o = mounting hole
        │  ┌────────────────────────────────────┐  │
 USB ◄──┤  │        ESP32-S3-DevKitC-1          │  │
        │  └────────────────────────────────────┘  │
        │  ┌────────┐ ┌────────┐ ┌───────┐         │
        │  │ driver │ │ driver │ │  IMU  │►front   │
        │  │  left  │ │ right  │ │ X ──► │         │
        │  └────────┘ └────────┘ └───────┘         │
        │ o                                      o │
        └──────────────────────────────────────────┘
```

- Use female pin headers for the ESP32, the drivers and the IMU.
- Keep the USB socket at a short edge of the board, pointing at a side
  plate, so a cable reaches it through the lower window. Hold the socketed
  ESP32 in the frame before soldering to check that your cable's plug
  clears the window; if it does not, flash the ESP32 out of its socket.
- Many perfboards have corner holes of about 2 mm. Drill them out to
  3.2 mm for the M3 screws.
- Keep solder joints and wires 6 mm away from the corner holes. The board
  rests on the posts there.
- The IMU lies flat. Decide now which way is the robot's front and point
  the IMU's X arrow that way. The frame is symmetric, so either long side
  will do.
- The 5 V converter does not need to be on the board. Set it to 5.0 V,
  wrap it in heat-shrink or tape and stick it under the battery shelf.
- Fit the two 100 µF capacitors right at the drivers' VMOT pins and mind
  their polarity.

Do the three checks at the end of [wiring.md](wiring.md) before the board
goes into the frame.

![Perfboard on the posts of the electronics shelf](img/step3_electronics.png)

Then mount the board. It stands on the four posts of the shelf: an
M3 × 16 screw through each corner of the board, down through the slot in
the post, and a nut below the shelf. The slots let the board shift a few
millimetres to match its holes. Plug in the motors, left motor to the left
driver.

## 4. Battery and top shelf

![Battery and top shelf](img/step4_battery_top.png)

1. Snap the rocker switch into the rectangular cut-out of the top shelf
   from the smooth side, and fit the DC socket (if you use one) in the
   round hole with its nut.
2. Wire the power path: battery connector + → fuse → switch → board
   (driver VMOT and converter input). Battery − goes straight to the
   board's ground. Solder and insulate every joint with heat-shrink. A
   loose battery wire touching the frame's screws is the one dangerous
   mistake in this build.
3. Fit the top shelf with its flanges pointing **down**, so its surface is
   flush with the top of the plates. Four M3 × 10 screws into its nuts.
4. Lay the battery on the battery shelf, centred, and close the straps
   over it. Do not connect it yet.

## 5. Wheels

![Wheels on](img/step5_wheels.png)

1. Stretch a tyre over each rim. It is a snug fit and sits between the two
   lips of the rim. Warming the tyre in your hands or in warm water helps.
2. Drop an M3 nut into the slot in the end of each hub boss (the end that
   will face the robot) and start an M3 × 10 screw into it through the
   hole in the side of the boss, just a turn or two.
3. Turn the motor shaft so its flat faces the screw and slide the wheel
   on, hub boss towards the robot. Stop when the end of the hub stands
   just clear of the plate's ribs, by about the thickness of a business
   card: look along the plate from the front. That leaves 4.5 mm between
   the hub and the plate itself.
4. Tighten the clamp screw onto the shaft's flat with the short end of the
   hex key, reaching in between the rim and the plate. Firm, not brutal:
   the screw bears on steel but the nut sits in plastic.

Spin each wheel by hand. It must turn the motor without rubbing the
plate's ribs or the screw heads, and without wobble.

## 6. First start

Lay the robot on its back and continue with
[firmware.md](firmware.md#first-start-step-by-step): flash the firmware,
check the sensors, run the motor test, then stand it up.

![The finished robot](img/assembly.png)

Finished size: 181 mm wide, 90 mm deep, 181 mm tall, about 1 kg.

## If something does not fit

| Problem | Fix |
|---|---|
| Screws will not pass the printed holes, nuts will not enter their pockets | rebuild with `PRINT_HOLE_COMP=0.2` |
| Wheel will not go on the shaft | same, or enlarge `BORE_D` slightly; do not hammer it on, the motor bearings do not like it |
| Wheel slips round on the shaft | the clamp screw is not on the flat; loosen, turn the wheel until the screw finds it, tighten |
| Tyre creeps off the rim | raise `TIRE_STRETCH` to 1.0 and reprint the tyre |
| Motors are 48 mm long | they fit as they are, with 4 mm between their backs |
| Perfboard holes do not match | set `PCB_HOLE_DX` / `PCB_HOLE_DY` and reprint the electronics shelf |
| Battery is taller than 26 mm | lower the battery shelf with `SHELF_BATT_Z` (the build checks the clearances) |
