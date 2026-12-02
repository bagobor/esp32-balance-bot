# Parts list

Everything for one robot. Nothing here is exotic; all of it is sold by the
usual electronics and 3D-printer part shops.

## Electronics

| Qty | Part | Notes |
|---|---|---|
| 1 | ESP32-S3-DevKitC-1 | any variant (N8, N8R2, N16R8). Other ESP32-S3 dev boards work after checking the pins. |
| 2 | Stepper driver module, "StepStick" size | A4988 is enough. DRV8825 or TMC2209 also fit; TMC2209 is much quieter. With heat sinks. |
| 2 | NEMA 17 stepper motor, 1.8°, 40 mm body, 5 mm D-shaft | about 1.5–1.7 A, 40–45 N·cm (for example 17HS4401). 34 and 48 mm bodies also fit. The shaft must have a flat at least 12 mm long. |
| 1 | MPU6050 module (GY-521) | |
| 1 | 3S LiPo battery, 1300–1500 mAh, at most 75 × 35 × 26 mm | with XT60 plug. Packs up to about 85 mm long fit if they are no taller. |
| 1 | XT60 connector, the half that mates with the battery, with leads | |
| 1 | Step-down (buck) converter module to 5 V, 1 A or more | MP1584 mini module, 22 × 17 mm: it lies on the perfboard under the ESP32 board. Fixed 5 V, or adjustable and set to 5.0 V before fitting. |
| 1 | Addressable LED strip, 5 V, WS2812B or SK6812 (RGB), 60 LEDs per metre, 10 mm wide | five LEDs (83 mm) are used. An uncoated strip, at most 2 mm high. A "USB" strip works with its controller cut off. Not RGBW. |
| 1 | Rocker switch KCD1, 21 × 15 mm, 2 pins | snaps into the 19.2 × 13 mm cut-out in the top shelf; rated 6 A |
| 1 | Panel-mount DC socket, 5.5 × 2.1 mm, 12 mm thread | optional: lets the robot run from a 12 V, 3 A bench supply. Needs a second XT60 of the battery's kind ([why](../docs/wiring.md#running-from-a-bench-supply)). A 12 mm panel voltmeter fits the same hole. |
| 1 | Inline fuse holder with 5 A fuse | for the perfboard. The circuit board made to order has a holder on it and takes a 5 A blade fuse instead, ATO/ATC size (for example Littelfuse 0287005.L). |
| 1 | Perfboard 50 × 70 mm, 24 × 18 holes, with corner holes on 46 × 66 mm | the common double-sided green one. Its corner holes are often 2 mm: drill them to 3.2 mm. Or, instead of it, the [circuit board made to order](pcb/README.md): no wires to solder, but not yet tried in a robot. It takes other small parts than this list: the four resistors, the 100 nF capacitor and the diode as surface-mount parts (size 0805; the diode a B5819W in SOD-123), which a board house can [place by machine](pcb/README.md#order-it-assembled) so that you need not buy them. Add a 4-way screw terminal block with 3.5 mm pitch (Phoenix Contact 1984633), a blade fuse holder Keystone 3557-2 and two 4-way DIP switches (CTS 208-4, or another no wider than 9.9 mm); the [full parts list](pcb/assembly/balance-bot-bom-rev3.csv) has every part number. |
| 2 | Electrolytic capacitor 100 µF, 25 V or more, up to 6.3 mm across | one across each driver's motor supply |
| 1 | Schottky diode 1N5819 | lets USB and battery be connected together. This and the five parts below are the wire-leaded kind for the perfboard. |
| 1 | Resistor 4.7 kΩ | keeps the motors off while the ESP32 starts |
| 1 | Resistor 330 Ω | LED strip data |
| 1 | Resistor 100 kΩ | battery measurement |
| 1 | Resistor 22 kΩ | battery measurement |
| 1 | Ceramic capacitor 100 nF | battery measurement |
| | Pin headers, female, 2.54 mm | sockets for the ESP32 board and the drivers: 2 × 22 pins, 4 × 8 pins |
| | Pin headers, male, 2.54 mm | 2 × 4 pins for the motor plugs, 1 × 3 pins for the LED strip |
| 1 | 3-pin plug with leads (Dupont or JST), about 180 mm | LED strip to the board |
| 1 | LiPo alarm for the balance plug | optional but cheap: it buzzes when a cell runs low |
| | Wire | 0.5 mm² (20 AWG) silicone for battery, switch and driver supply; thin hook-up wire for signals (not needed on the circuit board made to order) |
| 1 | LiPo balance charger | if you do not own one |

Motor cables: most NEMA 17 motors come with a 4-wire lead. About 15 cm is
needed from each motor to the board.

## Fasteners

All M3. Socket-head cap screws (DIN 912) are what the parts are drawn for;
button heads work everywhere too.

| Qty | Part | Where |
|---|---|---|
| 8 | M3 × 8 screw | motors to side plates |
| 14 | M3 × 10 screw | 12 for the shelves, 2 for the wheel clamps |
| 4 | M3 × 16 screw | perfboard or circuit board to electronics shelf |
| 18 | M3 hex nut | 12 shelves, 4 board, 2 wheel clamps |
| 2 | Hook-and-loop (velcro) strap, 20 mm wide, about 200 mm long | battery |

Buy a few spare of each. With motors whose threaded holes are shallower
than 4 mm, put a washer under the M3 × 8 heads.

## Printed parts

The files are in [`hardware/stl`](stl) (and as STEP in
[`hardware/step`](step)), already in print orientation. None of them needs
support material. The largest is 165 × 64 mm, so a 180 mm bed is enough.

| Qty | File | Material | Notes |
|---|---|---|---|
| 2 | `side_plate.stl` | PETG or PLA | flat side on the bed, ribs up. 4 walls, 30 % infill or more. These carry the motors. |
| 1 | `shelf_electronics.stl` | PETG or PLA | the four posts for the board are part of it |
| 1 | `shelf_battery.stl` | PETG or PLA | like all three shelves: plate on the bed, walls up |
| 1 | `shelf_top.stl` | PETG or PLA | printed flanges up like the other two, fitted flanges down. The LED strip's channel is on the bed side and is bridged (11 mm), no support. The lights' letters are grooves in the same face, 0.9 mm wide and 0.6 mm deep: a smooth bed sheet and a first layer that is not squashed keep them sharp. |
| 2 | `wheel.stl` | PETG or PLA | 4 walls so the hub around the shaft is solid |
| 2 | `tire.stl` | TPU 95A | 3 walls, no infill needed. Slow, 20–25 mm/s. |

0.2 mm layers and a 0.4 mm nozzle throughout. Roughly 280 g of PETG or PLA
and 40 g of TPU. PETG is the better choice for the side plates: stepper
motors get warm, and PLA creeps under the motor screws over time.

![The printed parts in print orientation](../docs/img/parts_plate.png)

If screws do not go through the printed holes, or the wheel will not go on
the shaft, do not drill: rebuild the parts with a hole allowance, as
described in [`cad/README.md`](cad/README.md).

No TPU? Print the tyres last and meanwhile run on the bare rims with a wide
rubber band or two stretched over each. Grip matters: on bare plastic the
robot slides instead of balancing.

## Tools

- 2.5 mm hex key (M3 cap screws), small pliers or a 5.5 mm wrench for nuts
- soldering iron, solder, side cutters
- multimeter (for the 5 V converter, the driver current limit and the checks before first power)
- small flat screwdriver for the driver potentiometers
- USB-C cable (some DevKitC-1 boards have micro-USB)
