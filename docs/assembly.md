# Assembly guide

Allow an evening: about an hour for the mechanics, the rest for soldering
and the first start. Parts and tools are listed in
[hardware/BOM.md](../hardware/BOM.md).

The electronics can be built in two ways, and the guide splits where they
differ (step 1):

- **Method A, perfboard**: you solder every part and 39 wires onto a
  50 × 70 mm perfboard. Nothing has to be ordered and waited for.
- **Method B, circuit board**: you order the board from the files in
  [hardware/pcb](../hardware/pcb/README.md), with its small parts placed
  by machine, and solder in the sockets and connectors. No wires.

Each has its own [list of electronics](../hardware/BOM.md). The frame, the
motors, the wheels and the first start are the same for both.

The board comes first. Then each shelf gets its parts on the bench, where
you can reach every screw and joint. The shelves go between the side
plates, and the motors and wheels go on last.

The same seven steps can be played
[in 3D](https://bagobor.github.io/esp32-balance-bot/assembly3d/): every
part and wire goes on in turn, for either board, and the model can be
turned to look from any side.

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

## 1. The board

Build the board on the bench, by one of the two methods. Either way you
end up with a board that has four corner holes 66 × 46 mm apart, sockets
for the ESP32 board and the two drivers, and the 5 V converter and the IMU
under the ESP32 board. In both:

- The side of the board with the two drivers is the robot's **front**; the
  ESP32 board's USB sockets point to the robot's **left**. The frame is
  symmetric, so the board decides which long side is the front.
- Set the 5 V converter to 5.0 V before soldering it in.
- Mind the polarity of the two 100 µF capacitors.

### Method A: the perfboard

Solder the perfboard following [wiring.md](wiring.md#method-a-the-perfboard).
It shows where every part and every wire goes, and the order to solder
them in. The same order can be played
[in 3D](https://bagobor.github.io/esp32-balance-bot/assembly3d/board.html), wire by wire.

![Where every part goes on the perfboard](img/board_layout.png)

- The ESP32 board and the drivers plug into sockets. The 5 V converter and
  the IMU lie flat on the perfboard under the ESP32 board.
- Many perfboards have corner holes of about 2 mm. Drill them out to
  3.2 mm for the M3 screws.
- Keep solder joints and wires 6 mm away from the corner holes. The board
  rests on the posts there.
- Fit the two 100 µF capacitors right at the drivers' VMOT pins.
- Which wires you fit sets the driver type (A4988, DRV8825 or TMC2209):
  see [Stepper drivers](wiring.md#stepper-drivers) before soldering wires
  16 to 19, 30 and 35.

### Method B: the circuit board

![The circuit board with its parts soldered in](img/pcb_3d.png)

Order the board as described on [its page](../hardware/pcb/README.md#order-it-assembled).
Ordered with its surface-mount parts placed, it arrives with the four
resistors, the small capacitor, the diode and the two DIP switches on it.
Every part's place is printed on the board. Solder in, in this order
([in full](../hardware/pcb/README.md#soldering)):

1. the sockets and pin headers, with a driver or the ESP32 board plugged
   in while soldering so that they stand straight; the terminal block with
   its wire openings towards the board's edge; the fuse holder
2. the 5 V converter on four short wire legs, in the holes `IN+`, `IN-`,
   `OUT+` and `OUT-`
3. the two 100 µF capacitors, + lead in the square pad, and the IMU, flat
   on its pin header

Then set the DIP switch under each driver for your
[driver type](../hardware/pcb/README.md#switches-for-the-driver-type):
the drivers cover the switches once they are plugged in.

There are no wires to solder and no holes to drill: the corner holes are
already 3.2 mm. A bare board, ordered with nothing placed, needs its eight
surface-mount parts soldered first (step 1 of the
[full order](../hardware/pcb/README.md#soldering)).

### Power leads

Fit the wires that leave the board now: once the frame is built, the
battery shelf sits 32 mm above the board. In both methods the power path
runs battery + → fuse → switch → board, and battery − straight to the
board. The switch goes on the top shelf, so its two wires stay loose at
one end until step 5. Cut them about 160 mm long.

- **Method A**: solder the battery connector's − lead to the battery −
  pads, and its + lead to one lead of the inline fuse holder. The holder's
  other lead is the first switch wire; lengthen it if it is short. Solder
  the second switch wire to the battery + pads. Insulate every joint with
  heat-shrink.
- **Method B**: nothing is soldered. Screw the battery connector's + lead
  into the terminal `B+` and its − lead into `B-`, and a switch wire into
  each of the two `SW` terminals. Push the 5 A blade fuse into its holder
  when all four wires are in. The
  [fuse is on the board](../hardware/pcb/README.md#what-is-on-it),
  between `B+` and the switch.

A loose battery wire touching the frame's screws is the one dangerous
mistake in this build.

### Checks, then the drivers

Do checks 1 to 3 at the end of
[wiring.md](wiring.md#check-before-first-power) now. Check 2 needs the
battery: twist the free ends of the two switch wires together for it,
which stands in for the switch, then unplug the battery and part them.
Check 4 waits for the first start.

Take the ESP32 board out again after check 3, because it covers part of
the board's rear left screw. Then plug the two drivers into their sockets.

## 2. Electronics shelf

![The board on the posts of the electronics shelf](img/step2_electronics_shelf.png)

The electronics shelf is the one with four slotted posts and a notch in
its front and back wall. It lies on the bench like a tray, flanges up.

1. Fit an M3 nut in each of the four hex pockets on the inner side of the
   flanges. The posts end 6 mm in front of the pockets: lay the shelf on
   one flange, slide a nut flat under the end of each post into its pocket
   and press it home with a screwdriver tip, then turn the shelf over for
   the other two. A screw from the outside pulls a reluctant nut home.
2. Set the board on the four posts. Put an M3 × 16 screw through each
   corner of the board, down through the slot in the post, and a nut below
   the shelf. The slots let the board shift a few millimetres to match its
   holes.
3. Plug in the ESP32 board.

The picture shows the perfboard; the circuit board is a little larger and
goes on the same posts. The battery connector and the switch wires hang
off the board's left end for now.

## 3. Battery shelf

![The battery strapped to its shelf](img/step3_battery_shelf.png)

The battery shelf has four long strap slots, and a window and a small slot
at one end. It also lies flanges up.

1. Push an M3 nut into each of its four hex pockets.
2. Thread the two velcro straps through the slots.
3. Lay the battery on the shelf, centred, its lead at the end with the
   window, and close the straps over it. Do not connect it to anything
   yet.

## 4. Top shelf

![Switch, DC socket and LED strip on the top shelf](img/step4_top_shelf.png)

The top shelf sits in the robot with its smooth side up and its flanges
pointing down.

1. Push an M3 nut into each of its four hex pockets.
2. Snap the rocker switch into the rectangular cut-out from the smooth
   side, and fit the DC socket (if you use one) in the round hole with its
   nut. The socket gets its own battery-style plug and is never joined to
   the battery wires ([why](wiring.md#running-from-a-bench-supply)).
3. Fit the LED strip. Cut five LEDs off the strip at a cut mark and solder
   three wires of about 180 mm to its input end
   ([wiring.md](wiring.md#led-strip)). Lay it in the channel along the
   front edge of the smooth side, LEDs up, the end with the wires at the
   slot (the end lettered ML), and press it down on its adhesive back.
   Each LED then sits above its letters. Feed the wires through the slot.
   In the channel the LEDs lie half a millimetre below the surface, so a
   fall or a hand does not rub on them.

## 5. Frame

![The three shelves between the side plates](img/step5_frame.png)

Each shelf takes four M3 × 10 screws from the outside of the plates into
the nuts in its flanges. Leave them slightly loose until all three shelves
are in.

1. The **electronics shelf** goes on the lowest row of holes, flanges up,
   the drivers at the front.
2. The **battery shelf** goes on the middle row, flanges up, with the
   window at the robot's left and the small slot in the front left corner.
   Pass the two switch wires up through the window as the shelf goes in.
   The battery connector stays below the window: the battery's lead comes
   down to it there.
3. Hold the **top shelf** above the frame. Slide a piece of heat-shrink
   onto each switch wire, solder the wires to the switch's two lugs,
   either way round, and shrink the sleeves over the joints. Lead the
   strip's wires down through the battery shelf's small slot. Then lower
   the shelf onto the top row of holes, flanges down, so its surface is
   flush with the top of the plates.
4. Stand the frame on a flat table and tighten the twelve screws.
5. Plug the strip's wires onto the board's LED header: 5V, DIN, GND, with
   GND nearest the front. Long-nose pliers help under the battery shelf.

The ESP32 board's USB socket labelled UART sits behind the lower window of
the left side plate. Check that your cable's plug clears the window; if it
does not, flash the ESP32 out of its sockets.

## 6. Motors

![Motors under the electronics shelf](img/step6_motors.png)

The motors go in from the front, under the electronics shelf. A motor with
its shaft is 64 mm long. The first has the full 100 mm between the plates;
the second finds only 60 mm between its plate and the back of the first,
so it goes in at an angle.

1. Hold the left motor with its cable pointing **up**, put its shaft
   through the large hole of the left plate from the inside, and set the
   motor against the plate's flat side. The round boss on the motor
   centres itself in the hole.
2. Hold the right motor at about 40° to its plate, shaft towards the hole
   and body towards the front. Put the shaft into the hole and swing the
   body in past the back of the first motor. It clears by a millimetre or
   two.
3. Bolt each motor with four M3 × 8 screws from the ribbed side. Stop when
   they are snug: the motor's threads are only 4.5 mm deep and the plate
   is plastic.
4. Lead each motor's cable forward and up through the notch in the front
   wall of the electronics shelf, and plug it onto the header in front of
   its driver: left motor to the left driver.

Motors with 48 mm bodies cannot swing in. Bolt each of them to its side
plate before step 5 and build the frame around them.

## 7. Wheels

![Wheels on](img/step7_wheels.png)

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

## 8. First start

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
| Motors are 48 mm long | they fit, with 4 mm between their backs, but go on their side plates before the frame is built (step 6) |
| Perfboard holes do not match (method A) | set `PCB_HOLE_DX` / `PCB_HOLE_DY` and reprint the electronics shelf |
| Battery is taller than 26 mm | lower the battery shelf with `SHELF_BATT_Z` (the build checks the clearances) |
| LED strip stands proud of its channel (coated strips are taller) | peel the coating off. The channel can be only 0.2 mm deeper (`STRIP_RECESS=2.6` with `STRIP_FLOOR=1.2`, then reprint the top shelf): the shelf's nuts lie right under it |
