# Wiring

Everything sits on one 50 × 70 mm perfboard on the electronics shelf: the
ESP32-S3 dev board, the two stepper drivers, the IMU and the 5 V converter.
Use pin headers for the modules so they can be swapped.

```
            3S LiPo (9.9 – 12.6 V)
                 │
               fuse 5 A
                 │
               switch ─────────────┬──────────────┬─────────────┐
                 │                 │              │             │
            100 kΩ            5 V converter    VMOT left     VMOT right
                 │                 │           driver         driver
   GPIO 1 ───────┤                5 V ──► ESP32 "5V" pin
                 │
             22 kΩ
                 │
                GND (shared by everything)
```

## Connections

| ESP32-S3 pin | Goes to | Notes |
|---|---|---|
| GPIO 4 | STEP, left driver | |
| GPIO 5 | DIR, left driver | |
| GPIO 6 | STEP, right driver | |
| GPIO 7 | DIR, right driver | |
| GPIO 15 | EN of both drivers | low = motors powered |
| GPIO 8 | SDA of the MPU6050 | |
| GPIO 9 | SCL of the MPU6050 | |
| GPIO 1 | middle of the battery divider | 100 kΩ to battery +, 22 kΩ to ground |
| 3V3 | VDD (logic supply) of both drivers, VCC of the MPU6050 | |
| 5V | output of the 5 V converter | |
| GND | driver grounds, IMU, converter, battery − | one common ground |

"Left" and "right" are as seen from behind the robot, looking the way it
drives. The front is the side the IMU's X arrow points to.

The pins are set in [`firmware/src/config.h`](../firmware/src/config.h). If
you move them, keep STEP and DIR on GPIO 0–31 (the step interrupt writes
those pins through the fast register) and stay away from the strapping pins
0, 3, 45 and 46, and from 35–37 on modules with octal memory (N8R8, N16R8).

## Stepper drivers

Any step/direction "StepStick" works. The firmware expects 1/16
microstepping, so set the jumpers or solder the pads accordingly:

| Driver | 1/16 step setting |
|---|---|
| A4988 | MS1, MS2, MS3 all to 3.3 V |
| DRV8825 | M0 low, M1 low, M2 to 3.3 V |
| TMC2209 (standalone) | MS1 and MS2 both to 3.3 V |

A different setting works too if you change `MICROSTEPS` in `config.h` to
match. 1/8 is noisier but leaves more torque at speed, 1/32 halves the top
speed the step generator can reach.

Per driver:

- **VMOT / GND**: battery voltage after the switch. Solder a 100 µF (25 V or
  more) electrolytic capacitor across VMOT and GND right at each driver.
  Without it, the voltage spikes from the motor leads can kill the driver.
- **VDD / GND**: 3.3 V from the ESP32, so the logic levels match.
- **A4988 only**: join RESET and SLEEP with a blob of solder or a jumper.
- **1A 1B 2A 2B**: the motor. Each coil is one pair of wires; a coil shows a
  few ohms between its two wires and no connection to the other pair. If a
  motor only buzzes, one pair is split across the two coils.
- Never plug or unplug a motor while the driver has power.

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

Clone boards vary, so check the seller's formula if the motors run hot or
skip steps. Put the small heat sinks on the driver chips.

## IMU

The MPU6050 board (GY-521) lies flat on the perfboard, component side up,
with the X arrow printed on it pointing to the front of the robot. Mount it
firmly: a wobbling IMU makes a wobbling robot.

If it has to be mounted another way round, set `IMU_AXIS_FORWARD` and
`IMU_AXIS_UP` in `config.h` instead of rewiring anything. Leave AD0
unconnected (address 0x68).

## Power

- **Battery**: 3S LiPo, 1300–1500 mAh, in the size the battery shelf is made
  for (about 75 × 35 × 26 mm). Never run a LiPo without the low-voltage
  cut-off that the divider on GPIO 1 provides, and charge it only with a
  balance charger, outside the robot.
- **Fuse**: an inline 5 A fuse right at the battery lead. A shorted LiPo
  delivers enough current to start a fire.
- **Switch**: the rocker switch in the top shelf switches battery +.
- **5 V converter**: a small adjustable or fixed step-down module (the MP1584
  kind), set to 5.0 V *before* connecting the ESP32. It feeds the board's
  5V pin. Do not power the board from the battery directly.
- **Battery divider**: 100 kΩ from battery + to GPIO 1 and 22 kΩ from GPIO 1
  to ground puts 2.3 V on the pin at a full 12.6 V. With other resistor
  values change `BATTERY_DIVIDER` in `config.h`. Leaving the divider out is
  possible (`PIN_BATTERY -1`), but then nothing protects the battery.

USB and the battery can be connected at the same time on DevKitC-1 boards
(they have a diode on the USB supply). With other boards check before you
do that.

## Check before first power

1. No motor, driver or ESP32 plugged in: switch on and measure 5.0 V at the
   converter output and battery voltage at both VMOT pins.
2. Switch off, plug in the ESP32 only, power from USB. The serial console
   should print `Balance bot starting` and find the IMU.
3. Plug in the drivers and motors, connect the battery, set the current
   limits, then run `test` in the serial console (see
   [firmware.md](firmware.md)). Both wheels must turn forward.
