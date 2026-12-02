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
| 1 | Step-down (buck) converter module to 5 V, 1 A or more | MP1584 or LM2596 mini modules |
| 1 | Rocker switch KCD1, 21 × 15 mm, 2 pins | snaps into the 19.2 × 13 mm cut-out in the top shelf; rated 6 A |
| 1 | Panel-mount DC socket, 5.5 × 2.1 mm, 12 mm thread | optional: lets the robot run from a 12 V bench supply. A 12 mm panel voltmeter fits the same hole. |
| 1 | Inline fuse holder with 5 A fuse | |
| 1 | Perfboard 50 × 70 mm with corner holes on 46 × 66 mm | the common double-sided green one. Its corner holes are often 2 mm: drill them to 3.2 mm. |
| 2 | Electrolytic capacitor 100 µF, 25 V or more | one across each driver's motor supply |
| 1 | Resistor 100 kΩ | battery measurement |
| 1 | Resistor 22 kΩ | battery measurement |
| | Pin headers, female, 2.54 mm | to socket the ESP32, drivers and IMU: 2 × 22, 4 × 8, 1 × 8 |
| | Wire | 0.5 mm² (20 AWG) silicone for battery, switch and driver supply; thin hook-up wire for signals |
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
| 4 | M3 × 16 screw | perfboard to electronics shelf |
| 18 | M3 hex nut | 12 shelves, 4 perfboard, 2 wheel clamps |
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
| 1 | `shelf_top.stl` | PETG or PLA | printed flanges up like the other two, fitted flanges down |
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
- multimeter (for the 5 V converter and the driver current limit)
- small flat screwdriver for the driver potentiometers
- USB-C cable (some DevKitC-1 boards have micro-USB)
