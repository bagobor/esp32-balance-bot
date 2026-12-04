# Wiring

Everything sits on one board on the electronics shelf: the ESP32-S3 dev
board, the two stepper drivers, the IMU and the 5 V converter. The ESP32
board and the drivers plug into sockets so they can be swapped. Only the
battery lead, the switch, the two motor cables and the LED strip come to
the board from outside.

That board can be built in two ways, with the same circuit:

- [Method A](#method-a-the-perfboard): a 50 × 70 mm perfboard, with every
  part and 39 wires soldered by hand.
- [Method B](#method-b-the-circuit-board): a circuit board made to order,
  with tracks in place of the wires.

[Power](#power) and [Signals](#signals) describe the circuit and hold for
both. The sections after the two methods (drivers, IMU, LED strip, the
checks) hold for both too, and say where the methods differ. Each method
has its own [list of parts](../hardware/BOM.md).

"Left" and "right" are as seen from behind the robot, looking the way it
drives.

## Power

![Power wiring: battery, fuse, switch, drivers, 5 V converter, ESP32, LED strip](img/wiring_power.png)

- **Battery**: 3S LiPo, 1300–1500 mAh (9.9–12.6 V), in the size the battery
  shelf is made for (about 75 × 35 × 26 mm). Charge it only with a balance
  charger, outside the robot.
- **Fuse**: 5 A, right at the battery lead, before anything else. A
  shorted LiPo delivers enough current to start a fire. The robot draws
  well under 3 A, so 5 A never blows in normal use. In method A it is an
  inline fuse in the battery's + lead; the
  [circuit board](#method-b-the-circuit-board) of method B has a holder
  for a 5 A blade fuse on it.
- **Switch**: the rocker switch in the top shelf switches battery +. These
  switches are rated for mains AC, not for DC; at 12 V and a few amps that
  is fine, but switch on and off with the robot at rest, not while it
  drives.
- **Motor supply**: each driver gets its own pair of thick wires
  (0.5 mm², 20 AWG) straight from the battery pads on the board (on the
  circuit board, 2 mm tracks), and its
  own 100 µF capacitor (25 V or more) across VMOT and GND right at its
  pins. Do not chain one driver's supply from the other, and do not leave
  the capacitors out: without them the voltage spikes from the motor leads
  can kill a driver. Mind their polarity.
- **5 V converter**: a small step-down module (the MP1584 kind). An
  adjustable one can leave the shop set to anything up to the battery
  voltage, so set it to 5.0 V on the bench **before** it is soldered to the
  board, and put a drop of nail varnish on its trimmer. A fixed 5 V module
  saves the step.
- **D1** (a 1N5819; on the circuit board its surface-mount kind, B5819W)
  sits between the converter and the board's 5 V rail. It
  lets the USB cable and the battery be connected at the same time: without
  it, USB power could run backwards through the converter to the drivers
  and the battery reading whenever the battery is switched off. The ESP32
  board has such a diode on each of its own USB sockets, but none on its
  5V pin. Behind D1 the rail carries about 4.7 V, which is what the board
  and the LEDs get.
- **Battery reading**: 100 kΩ (R3) from battery + to GPIO 1 and 22 kΩ (R4)
  from GPIO 1 to ground put 2.3 V on the pin at a full 12.6 V. C3 (100 nF)
  across R4 steadies the reading. With other resistor values change
  `BATTERY_DIVIDER` in `config.h`. Leaving the divider out is possible
  (`PIN_BATTERY -1`), but then nothing watches the battery.
- **Ground**: one common ground. The thick motor returns go to the battery −
  pads on their own; the electronics' ground branches off at the converter.

### What protects the battery, and what does not

Below 3.5 V per cell the remote shows a warning and the battery light turns
amber. Below 3.3 V per cell for three seconds the motors switch off and the
battery light blinks red. That cut-off stops the motors only: the ESP32, the
converter and the LEDs keep drawing about 0.1 A and will empty the pack
within hours. **Switch the robot off when the light blinks red**, and unplug
the battery when you put the robot away. A LiPo alarm on the balance plug
(a buzzer that sounds below a set cell voltage) costs little and catches the
day you forget.

With no battery connected (below 2 V per cell on the divider) the firmware
knows it runs from USB: the battery light stays off and nothing is reported
as empty.

### Running from a bench supply

The optional DC socket in the top shelf must never be wired in parallel with
the battery: a supply plugged in beside a LiPo would charge it with no
balancing and no limit. Solder the socket's two leads to an XT60 plug of the
same kind the battery has (centre pin of the socket = +). To run from the
bench, unplug the battery and plug that XT60 into the robot instead. The
supply then passes the same fuse and switch. Use 12 V, 3 A or more.

## Signals

![Signal wiring: ESP32 pins to drivers, IMU and LED strip](img/wiring_signals.png)

| ESP32-S3 pin | Goes to | Notes |
|---|---|---|
| GPIO 4 | STEP, left driver | |
| GPIO 5 | DIR, left driver | |
| GPIO 6 | STEP, right driver | |
| GPIO 7 | DIR, right driver | |
| GPIO 15 | EN of both drivers, and R1 (4.7 kΩ) to 3.3 V | low = motors powered |
| GPIO 8 | SDA of the MPU6050 | |
| GPIO 9 | SCL of the MPU6050 | |
| GPIO 16 | R2 (330 Ω), then DIN of the LED strip | |
| GPIO 1 | middle of the battery divider | R3 to battery +, R4 and C3 to ground |
| 3V3 | VDD (logic supply) of both drivers, their step-size pins, VCC of the MPU6050, R1 | |
| 5V | D1's striped end, 5 V of the LED strip | |
| GND | converter output −, driver logic grounds, IMU, LED strip | |

**R1 matters.** The drivers' EN pin switches the motors on when it is low,
and the modules pull it low themselves. Until the firmware takes over
GPIO 15 (during a reset, while flashing, with the ESP32 unplugged) nothing
would hold it high, and both motors would sit powered at full holding
current. R1 keeps them off for that time.

The pins are set in [`firmware/src/config.h`](../firmware/src/config.h). If
you move them, keep STEP and DIR on GPIO 0–31 (the step interrupt writes
those pins through the fast register) and stay away from the strapping pins
0, 3, 45 and 46, and from 35–37 on modules with octal memory (N8R8, N16R8).

## Method A: the perfboard

![Where every part goes on the perfboard](img/board_layout.png)

The board is drawn from above, as it lies in the robot, front of the robot
at the top. It is 24 × 18 holes. The ESP32 board stands on its sockets
across the rear half, USB sockets to the robot's left, and covers the 5 V
converter and the IMU, which lie flat on the perfboard underneath it. The
two drivers stand along the front, each with its motor plug in front of it
and its capacitor beside it.

| Part | Value | Job |
|---|---|---|
| C1, C2 | 100 µF, 25 V or more | motor supply of the left and the right driver; + as marked in the picture |
| C3 | 100 nF | steadies the battery reading |
| D1 | 1N5819 | 5 V from the converter; stripe towards the ESP32's 5V pin (to the left) |
| R1 | 4.7 kΩ | keeps the drivers off until the ESP32 runs |
| R2 | 330 Ω | LED strip data |
| R3 | 100 kΩ | battery reading, from battery +; stands upright |
| R4 | 22 kΩ | battery reading, to ground |

Sockets (female headers): two of 22 pins for the ESP32 board, four of 8 pins
for the drivers. Pin headers (male): two of 4 pins for the motor plugs, one
of 3 pins for the LED strip. The IMU is soldered on by the pin header it
comes with.

Solder in this order:

1. the sockets and pin headers (plug a driver or the ESP32 board into its
   pair of sockets while soldering, so they stand straight and parallel)
2. the 5 V converter, already set to 5.0 V, on four short wire legs
3. resistors, diode and capacitors
4. the IMU
5. the wires on the solder side
6. screw the board to its posts in the robot
7. plug in the drivers, then the ESP32 board

Steps 1 to 5 can be played [in 3D](https://bagobor.github.io/esp32-balance-bot/assembly3d/board.html): each part goes on in turn, the
board turns over for the wires, and pointing at a wire names the pads it
joins.

The ESP32 board covers part of the rear left board screw, which is why it
goes in last. Many perfboards have corner holes of about 2 mm: drill them out to
3.2 mm, and keep solder and wires 6 mm away from them, because the board
rests on the printed posts there.

The battery + pads are four holes at the left edge. R3 stands in one of
them, and its other leg is in the hole right beside it: that leg is the
battery reading, which leads to GPIO 1. Battery voltage on a logic pin
would destroy the ESP32, so keep those two joints apart, with no solder
between them. The hole behind R3's second leg, beside the other
battery + pad, stays empty for the same reason.

![The board's wires](img/board_wires.png)

The wires run on the solder side. The picture shows them from the component
side, as if the board were glass, so left and right match the picture
above. A wire is joined only where it has a dot.

| | Wire | Joins |
|---|---|---|
| 1 | battery + | the 4 battery + pads |
| 2 | battery + | battery + → C1 + → left driver VMOT |
| 3 | battery + | battery + → C2 + → right driver VMOT |
| 4 | battery + | battery + → converter IN+ |
| 5 | ground | the 2 battery − pads |
| 6 | ground | battery − → C1 − → left driver GND |
| 7 | ground | battery − → C2 − → right driver GND |
| 8 | ground | battery − → converter IN− |
| 9 | ground | converter OUT− → ESP32 GND |
| 10 | ground | converter OUT− → IMU GND → LED strip header GND → left driver GND |
| 11 | ground | LED strip header GND → right driver GND |
| 12 | ground | ESP32 GND → R4, right leg → C3, right leg |
| 13 | 5 V | converter OUT+ → D1, plain end |
| 14 | 5 V | ESP32 5V → D1, striped end → LED strip header 5V |
| 15 | 3.3 V | ESP32 3V3 → ESP32 3V3 → R1, right leg → right driver VDD |
| 16 | 3.3 V | R1, right leg → right driver MS3 → right driver MS2 → right driver MS1 |
| 17 | 3.3 V | right driver MS1 → IMU VCC |
| 18 | 3.3 V | IMU VCC → left driver MS3 → left driver MS2 → left driver MS1 |
| 19 | 3.3 V | left driver MS3 → left driver VDD |
| 20 | driver enable | R1, left leg → ESP32 GPIO 15 → right driver EN → left driver EN |
| 21 | step | ESP32 GPIO 4 → left driver STEP |
| 22 | direction | ESP32 GPIO 5 → left driver DIR |
| 23 | step | ESP32 GPIO 6 → right driver STEP |
| 24 | direction | ESP32 GPIO 7 → right driver DIR |
| 25 | sensor (I2C) | ESP32 GPIO 8 → IMU SDA |
| 26 | sensor (I2C) | ESP32 GPIO 9 → IMU SCL |
| 27 | LED strip data | ESP32 GPIO 16 → R2, right leg |
| 28 | LED strip data | R2, left leg → LED strip header DIN |
| 29 | battery reading | R3 → C3, left leg → R4, left leg → ESP32 GPIO 1 |
| 30 | short link | left driver RST → left driver SLP |
| 31–34 | short links | left driver 2B, 2A, 1A, 1B → the left motor plug's pin in front of each |
| 35 | short link | right driver RST → right driver SLP |
| 36–39 | short links | right driver 2B, 2A, 1A, 1B → the right motor plug's pin in front of each |

Wires 1 to 3 and 5 to 7 carry the motor current: use the thick wire for
them. The short links join neighbouring holes and can be a blob of solder. The table is for A4988 drivers; with others,
wires 16 to 19, 30 and 35 change as described below.
`hardware/cad/.venv/bin/python hardware/cad/diagrams.py --list` prints this
table from the layout in [`board.py`](../hardware/cad/board.py), which also
draws all the pictures on this page.

The two thick wires from the switch (battery +) and from the battery plug
(battery −) are soldered to their pads from the component side and leave
the board to the left.

## Method B: the circuit board

![The circuit board from above](img/pcb_top.png)

![The circuit board as a 3D model, rendered by KiCad](img/pcb_3d.png)

Instead of wiring a perfboard you can have the board made: two layers,
82 × 54 mm, the same circuit, the sockets, the converter and the IMU in
the same places, and no wires to solder. The
[circuit board page](../hardware/pcb/README.md) has the files to upload,
the settings to choose and what has been checked, the parts lists, the
placement file and the drawing for
[ordering it with parts soldered in](../hardware/pcb/README.md#order-it-assembled),
and the [order of soldering](../hardware/pcb/README.md#soldering).
Five things differ from method A:

- The 39 wires are tracks: there is nothing to wire on the solder side.
- The four resistors, the 100 nF capacitor and the diode are small
  surface-mount parts (size 0805 and SOD-123) and sit elsewhere than on
  the perfboard. A board house's machine can place them for you; by hand
  they go in first. The [circuit board page](../hardware/pcb/README.md#soldering)
  has the order of soldering.
- The driver type is set with a 4-way DIP switch under each driver, as
  listed [below](#stepper-drivers), not by which wires are fitted. The
  switches are surface-mount too and go in with the small parts.
- The battery and the switch are screwed into a terminal block at the
  front left: battery + into `B+`, the switch's two wires into the two
  `SW` terminals, battery − into `B-`. Nothing is soldered to the board's
  edge.
- The fuse is a 5 A blade fuse (ATO/ATC, the common car fuse) in a holder
  at the front right, between `B+` and the switch. There is no inline
  fuse holder. The corner holes are already 3.2 mm.

The board is on order (JLCPCB, 3 December 2026) and has not been soldered
or powered yet. The perfboard asks for more soldering but nothing has to
be ordered and waited for.

## Stepper drivers

Any step/direction "StepStick" works. The firmware expects 1/16
microstepping. The three kinds use the same socket, but three pins differ.
On the perfboard (method A) the wires you fit set the driver type:

| | A4988 | DRV8825 | TMC2209 (standalone) |
|---|---|---|---|
| Step-size pins for 1/16 (wires 16 and 18) | all three to 3.3 V | only the third (M2) to 3.3 V | the first two (MS1, MS2) to 3.3 V |
| RESET–SLEEP link (wires 30 and 35) | fit it | fit it | **leave it out** |
| 3.3 V on the pin beside GND (wires 15 and 19) | VDD, needed | fit it (see below) | VIO, needed |

Where a step-size pin is to stay open, let the wire pass its hole insulated
instead of soldering it there.

On the [circuit board](#method-b-the-circuit-board) (method B) these
connections go through a DIP switch with four slides under each driver.
Set it before the driver is plugged in over it:

| | A4988 | DRV8825 | TMC2209 (standalone) |
|---|---|---|---|
| Slides ON | all four | 3 and 4 | 1 and 2 |
| Slides off | none | 1 and 2 | 3 and 4 |

Slides 1 to 3 (`M1` to `M3` on the board) are the first to the third
step-size pin, slide 4 (`RS`) is the RESET–SLEEP link.

- **DRV8825**: with all three step-size pins at 3.3 V it would run at 1/32.
  Either wire it as in the table, or leave the wiring as for an A4988 and
  set `MICROSTEPS 32` in `config.h` (this halves the top speed the step
  generator can reach). The pin that is VDD on an A4988 is FAULT here. On
  carriers that follow the Pololu layout, which nearly all do, 3.3 V on
  that pin is harmless and is what wakes the driver up through the
  RESET–SLEEP link. If your carrier's notes say otherwise, leave wires 15
  and 19 off that pin and join RESET and SLEEP to 3.3 V instead.
- **TMC2209**: the two pins that are RESET and SLEEP on the others are PDN
  and CLK here, and the third step-size pin is PDN too. None of them wants
  a connection in this robot, so leave those three out.
- A different step size works if you change `MICROSTEPS` to match. 1/8 is
  noisier but leaves more torque at speed.
- **1A 1B 2A 2B**: the motor. Each coil is one pair of wires; a coil shows a
  few ohms between its two wires and no connection to the other pair. If a
  motor only buzzes, one pair is split across the two coils.
- Never plug or unplug a motor while its driver has power.

### Current limit

Set it before the first drive, with the battery connected and the motors
plugged in, by turning the small potentiometer on each driver and measuring
the voltage between its metal top and ground.

Aim for about 1.0 A with common 1.5–1.7 A motors. That is plenty for a robot
this light and keeps the drivers and motors cool.

| Driver | Reference voltage for 1.0 A |
|---|---|
| A4988 with 0.1 Ω sense resistors (marked R100) | 0.80 V |
| A4988 with 0.068 Ω (Pololu original, R068) | 0.54 V |
| DRV8825 | 0.50 V |
| TMC2209 (typical 0.11 Ω boards) | about 1.4 V for 1.0 A RMS |

The A4988 and DRV8825 figures set the peak coil current, the TMC2209 figure
the RMS current, which is 1.4 times more peak for the same number. If
TMC2209 motors run hot, go down to about 1.0 V.

Clone boards vary, so check the seller's formula if the motors run hot or
skip steps. Put the small heat sinks on the driver chips.

## IMU

The MPU6050 board (GY-521) lies flat on the board, component side up,
soldered on by its pin header, under the ESP32 board. Its pin row runs
across the robot. Its supply is 3.3 V, which these modules accept on VCC.
Leave AD0 unconnected (address 0x68).

Look at the arrows printed on the module before the ESP32 board covers it.
The firmware assumes the X arrow points to the front of the robot. If on
your module it is the Y arrow, or the arrow points backwards, set
`IMU_AXIS_FORWARD` in `config.h` (2 for Y, negative for backwards) rather
than turning the module. The `status` check in
[firmware.md](firmware.md#first-start-step-by-step) shows whether it is
right.

## LED strip

![What each light of the strip shows](img/status_lights.png)

Five lights in the top shelf show what the robot is doing: each motor, the
remote, the state and the battery. What the colours mean is in
[firmware.md](firmware.md#what-the-lights-say).

- **Which strip**: an addressable 5 V strip of the WS2812B or SK6812 kind
  (RGB, three wires), 60 LEDs per metre, 10 mm wide. A "USB" strip is the
  same tape with a small controller in its USB lead. Cut five LEDs off at
  a cut mark (83 mm) and leave the controller out: the ESP32 does its job.
  RGBW strips (four colours per LED) are not supported.
- **Wires**: three, about 180 mm long, soldered to the pads at the tape's
  input end (the arrows on the tape point away from it): 5V, DIN, GND. They
  end in a 3-pin plug for the board's LED header, whose pins are in the
  same order, GND nearest the front of the robot.
- **Power**: 5 V from behind D1, so the strip also lights from USB alone.
  At the brightness the firmware uses (`STRIP_BRIGHTNESS 48`) five LEDs
  take at most 60 mA. At full brightness it would be 0.3 A, still within
  the converter's 1 A but not something to feed through a USB port
  together with WiFi.
- **Data**: GPIO 16 through R2. The ESP32's 3.3 V signal is at the lower
  edge of what these LEDs accept as "high" on a 5 V supply. It works with
  nearly all strips, helped by the 4.7 V the rail carries behind D1. If the
  first LED flickers or shows wrong colours, put a 74AHCT125 level shifter
  between R2 and the strip.
- **Other lengths**: `STRIP_LEDS` in `config.h`. More than five lights give
  the state a row that fills up like a meter. The channel in the top shelf
  holds about 85 mm of tape: five LEDs at 60 per metre, or twelve at 144
  per metre.
- If red and green are swapped, set `STRIP_ORDER_GRB false`. `STRIP_PIN -1`
  runs the robot without a strip; the ESP32 board's own LED still shows the
  state.

## USB

The ESP32 board's two USB sockets face the robot's left side plate. The one
labelled UART, the one used for flashing, lines up with the plate's lower
window. The other one is partly behind the plate. If your cable's plug does
not clear the window, flash the board out of its sockets.

## Check before first power

Have a multimeter at hand. Nothing is plugged into the sockets yet.

On the circuit board (method B), "a battery + pad" below is the `SW`
terminal next to `B-`: that is the board's side of the fuse and the
switch, where the drivers and the converter are fed from. Battery − is
`B-`.

1. **Shorts.** With the battery unplugged, measure resistance: battery + to
   battery −, 5 V to ground and 3.3 V to ground must not read a short (the
   first climbs as the capacitors charge). Then put one probe on a battery +
   pad and touch every pin of both driver sockets and both ends of D1: only
   the two VMOT pins may connect.
2. **Voltages.** Connect the battery and switch on. On the bench, before
   the switch is wired, twist its two wires together instead. Measure
   battery voltage at both VMOT pins, 4.6–5.0 V between the 5V and GND
   socket pins of the ESP32, and 2.0–2.3 V (never more than 3.3 V) at the
   GPIO 1 socket pin.
3. **ESP32 alone.** Switch off, plug in the ESP32 board only and power it
   from USB. The serial console should print `Balance bot starting` and
   find the IMU; the board's own LED shows dim white, then violet.
4. **Everything.** Plug in the drivers and motors, connect the battery, set
   the current limits, then run `test` in the serial console (see
   [firmware.md](firmware.md)). Both wheels must turn forward.
