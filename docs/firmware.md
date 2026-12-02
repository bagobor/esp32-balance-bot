# Firmware

The firmware is a [PlatformIO](https://platformio.org) project in
[`firmware/`](../firmware). It targets the ESP32-S3-DevKitC-1; any ESP32-S3
dev board works after checking the pins in
[`src/config.h`](../firmware/src/config.h).

## Build and flash

Install PlatformIO (the VS Code extension, or `pip install platformio`),
connect the board with a USB cable to the port labelled **UART**, then:

```bash
cd firmware
pio run -t upload
pio device monitor
```

The first build downloads the ESP32 toolchain and takes a few minutes. If
the upload cannot find the board, hold **BOOT**, tap **RESET**, release
**BOOT** and try again.

The remote-control page ([`remote/index.html`](../remote/index.html)) is
packed into the firmware at build time, so there is no separate file system
to upload.

## Settings to check first

All of them are in `src/config.h`:

| Setting | Change it when |
|---|---|
| `PIN_…` | your wiring differs from [wiring.md](wiring.md) |
| `MICROSTEPS` | the drivers are not wired or switched for 1/16 |
| `INVERT_LEFT_MOTOR`, `INVERT_RIGHT_MOTOR` | a wheel turns backwards in the `test` command |
| `IMU_AXIS_FORWARD`, `IMU_AXIS_UP` | the IMU is not lying flat with X pointing forward |
| `BATTERY_CELLS`, `BATTERY_DIVIDER` | you use another battery or other divider resistors |
| `WIFI_AP_NAME` | the network name; each robot adds four characters of its own |
| `STATUS_LED_PIN` | the board's own LED: 48 on DevKitC-1 v1.0, 38 on v1.1, −1 for none |
| `STRIP_PIN`, `STRIP_LEDS` | the LED strip's data pin (−1 for no strip) and how many LEDs it has |
| `STRIP_BRIGHTNESS`, `STRIP_ORDER_GRB` | the strip is too bright or too dim; red and green are swapped |

Gains and speed limits are not compiled in. They are changed while the
robot runs and stored in flash (see [tuning.md](tuning.md)).

## First start, step by step

Do this with the robot lying on its back and the wheels free.

1. **Console.** Open `pio device monitor`. After a reset the robot prints
   `Balance bot starting`, then `Gyro calibrated`. Keep it still for those
   two seconds. `IMU NOT FOUND` means SDA/SCL or the IMU's supply is wrong.
2. **Sensors.** Type `status`. Lying on its back, the tilt reads about −90°;
   standing upright about 0°; leaning forward positive. If the sign or axis
   is wrong, fix `IMU_AXIS_FORWARD` / `IMU_AXIS_UP`.
3. **Motors.** Type `test`. Both wheels must turn in the direction that
   would drive the robot **forward**, one turn per second for two seconds,
   smoothly. A wheel going backwards: flip its `INVERT_…` flag and flash
   again. A wheel that buzzes or stutters: check the coil pairs and the
   current limit.
4. **WiFi.** `status` also shows the robot's network name
   (`BalanceBot-XXXX`) and its password. Each robot makes up its own
   password the first time it starts, so write it on the robot. Join the
   network with your phone and open `http://192.168.4.1`. The remote shows
   the tilt gauge following the robot as you move it.
5. **Balance.** Put the robot on the floor, hold it upright and still for
   half a second. The wheels take over; let go.

## What the lights say

![What each light of the strip shows](img/status_lights.png)

The strip in the top shelf has five lights, each with one job. Seen from
behind the robot, from left to right, with the letters cut into the shelf
under each light:

![The letters under the lights](img/top_labels.png)

| Light | Shows |
|---|---|
| ML, left motor | off: not powered. Faint white: powered, holding still. Cyan: turning forward. Magenta: turning backward. Brighter means faster; red means it is at the top of its speed. |
| RC, remote | off: nobody connected. Faint blue: a remote is connected. Bright blue: it is steering the robot. |
| ST, state | see below |
| BAT, battery | off: no reading (running from USB). Green: fine. Amber: getting low. Blinking red: empty, the motors are off. |
| MR, right motor | as the left one |

| State light | Meaning |
|---|---|
| Dim white, all five | starting up: keep the robot still |
| Blinking red | no IMU found |
| Orange | motors switched off: stopped from the remote (press Start), or the battery is empty |
| Violet | waiting to be stood upright |
| Green | balancing |
| Yellow | balancing, using over 60 % of the wheels' top speed |
| Red | over 85 %: about to run out of speed and fall |

Two motor lights of different colours mean the robot is turning on the
spot; both red in a hard push is the robot at its limit.

A longer strip gives the state more lights, which fill up like a meter:
how upright the robot is while it waits, how much of its top speed it uses
while it balances. With fewer than five lights they all show the state.
That is also what the single LED on the ESP32 board does; having no battery
light of its own, it blinks red for an empty battery as well.

The strip is wired as described in [wiring.md](wiring.md#led-strip).

## Safety behaviour

- The motors only switch on when the robot has been held within 6° of
  upright for 0.4 s, and switch off when it tilts past 46°. Picking it up
  and laying it down is the normal way to stop it.
- **Stop motors** on the remote (or the space bar, or `arm 0`) cuts the
  motors immediately. It stays stopped until **Start**.
- If the remote goes quiet for half a second (phone locked, out of range),
  the robot stops driving and balances on the spot.
- Below 3.5 V per cell the remote shows a battery warning. Below 3.3 V per
  cell for three seconds the motors switch off and stay off.

## Joining your home WiFi

The robot always runs its own access point. To make it join your network as
well (so your phone keeps its internet connection), copy
`include/secrets.example.h` to `include/secrets.h`, fill in the network name
and password, and flash again. The remote is then also reachable at
`http://balancebot.local` or at the address `status` prints.
`secrets.h` is ignored by git.

## Who can drive it

Anyone who can open the remote can start the motors, so the robot checks
who is asking.

- **Its own network** is protected by the password. Every robot has a
  different one, made up on the first start and kept in flash. `status`
  shows it and `newkey` makes up a new one (used after a restart). To pick
  your own, define `WIFI_AP_PASSWORD` in `secrets.h`.
- **Over your home network** the remote asks for the robot's key, which is
  that same password. You type it once per device. The password itself is
  not sent and not kept: the remote proves it knows it by signing a random
  number from the robot, and the browser stores only a value derived from
  the password that is of no use for joining the robot's network.
  After a wrong key the robot makes that device wait before the next try,
  1 s at first and up to 32 s, so the key cannot be found by trying.
- **Other web pages** cannot drive the robot from your browser: the robot
  only accepts a connection from the page it served itself, opened at its
  IP address or its `.local` name.

The page and the commands travel unencrypted inside those networks, so
this keeps out other people's devices and web pages, not someone who
already controls your network. Do not forward the robot's port to the
internet.

## Serial console

| Command | Does |
|---|---|
| `help` | list the commands |
| `status` | state, tilt, IMU readings, battery, loop rate, WiFi name, password and addresses |
| `test` | turn both wheels forward for 2 s (robot must be idle) |
| `cal` | measure the gyro offset again (keep the robot still) |
| `arm 1`, `arm 0` | allow / stop balancing |
| `get` | list the tuning parameters |
| `set <name> <value>` | change one |
| `save`, `defaults` | store the parameters in flash / restore the built-in ones |
| `newkey` | make up a new WiFi password; it is used after the next restart |

## How it is put together

| File | Job |
|---|---|
| `src/main.cpp` | 200 Hz control loop, remote commands, battery, console |
| `src/leds.cpp` | sends the status lights to the LED strip and the board's LED |
| `src/steppers.cpp` | step pulses for both motors from a 40 kHz timer interrupt |
| `src/imu.cpp` | MPU6050 over I2C, axis mapping, gyro calibration |
| `src/net.cpp` | WiFi, web server, WebSocket, who may drive |
| `src/storage.cpp` | parameters in flash (NVS) |
| [`core/`](../core) | the balance controller itself, and what the status lights show (`status_light.cpp`), shared with the tests and the simulator |

The controller has no ESP32 code in it. It takes one IMU reading and the
drive command, and returns two wheel speeds. That is why the same source
runs in the [simulator](simulator.md) and under the tests:

```bash
cmake -S core -B core/build
cmake --build core/build
ctest --test-dir core/build --output-on-failure
```
