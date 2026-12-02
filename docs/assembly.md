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
- The **battery shelf** (four long strap slots, and a window and a small
  slot at one end) goes on the middle row, with the window at the robot's
  left and the small slot in the front left corner. The battery lead comes
  down through the window, the LED strip's wires through the slot.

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
[wiring.md](wiring.md#the-board). It shows where every part and every wire
goes. If you ordered the [circuit board](../hardware/pcb/README.md)
instead, the wires are already there and the sockets, the converter and
the IMU go in the same places; its page lists
[what is different](../hardware/pcb/README.md#what-is-on-it) and the
[order of soldering](../hardware/pcb/README.md#soldering):

![Where every part goes on the perfboard](img/board_layout.png)

- The side of the board with the two drivers is the robot's **front**; the
  ESP32 board's USB sockets point to the robot's **left**. The frame is
  symmetric, so decide now which long side is the front and keep to it.
- The ESP32 board and the drivers plug into sockets. The 5 V converter and
  the IMU lie flat on the perfboard under the ESP32 board. Set the
  converter to 5.0 V before soldering it in.
- Many perfboards have corner holes of about 2 mm. Drill them out to
  3.2 mm for the M3 screws.
- Keep solder joints and wires 6 mm away from the corner holes. The board
  rests on the posts there.
- Fit the two 100 µF capacitors right at the drivers' VMOT pins and mind
  their polarity.
- Leave the ESP32 board out of its sockets for now: it hangs over the two
  rear board screws.

Do the checks at the end of [wiring.md](wiring.md#check-before-first-power)
before the board goes into the frame.

![Perfboard on the posts of the electronics shelf](img/step3_electronics.png)

Then mount the board. It stands on the four posts of the shelf: an
M3 × 16 screw through each corner of the board, down through the slot in
the post, and a nut below the shelf. The slots let the board shift a few
millimetres to match its holes. Then plug in the drivers and the ESP32
board, and the motors, left motor to the left driver.

The ESP32 board's USB socket labelled UART sits behind the lower window of
the left side plate. Check that your cable's plug clears the window; if it
does not, flash the ESP32 out of its sockets.

## 4. Battery and top shelf

![Battery and top shelf](img/step4_battery_top.png)

1. Snap the rocker switch into the rectangular cut-out of the top shelf
   from the smooth side, and fit the DC socket (if you use one) in the
   round hole with its nut.
2. Fit the LED strip. Cut five LEDs off the strip at a cut mark and solder
   three wires of about 180 mm to its input end
   ([wiring.md](wiring.md#led-strip)). Lay it in the channel along the
   front edge of the top shelf's smooth side, LEDs up, the end with the
   wires at the slot (the end lettered ML), and press it down on its
   adhesive back. Each LED then sits above its letters. Feed the
   wires through the slot. In the channel the LEDs lie half a millimetre
   below the surface, so a fall or a hand does not rub on them.
3. Wire the power path: battery connector + → fuse → switch → the
   battery + pads on the board. Battery − goes straight to the battery −
   pads. Solder and insulate every joint with heat-shrink. A loose battery
   wire touching the frame's screws is the one dangerous mistake in this
   build. If you fitted the DC socket, it gets its own battery-style plug
   and is never joined to the battery wires
   ([why](wiring.md#running-from-a-bench-supply)).
   With the [circuit board made to order](../hardware/pcb/README.md#what-is-on-it)
   the fuse sits on the board and nothing is soldered here: the battery
   connector's two leads and the switch's two wires are screwed into the
   board's terminal block.
4. Fit the top shelf with its flanges pointing **down**, so its surface is
   flush with the top of the plates and the strip's slot is above the small
   slot of the battery shelf. Four M3 × 10 screws into its nuts. Lead the
   strip's wires down through the battery shelf's slot and plug them onto
   the board's LED header: 5V, DIN, GND, with GND nearest the front.
5. Lay the battery on the battery shelf, centred, and close the straps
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
| LED strip stands proud of its channel (coated strips are taller) | raise `STRIP_RECESS` and reprint the top shelf, or peel the coating off |
