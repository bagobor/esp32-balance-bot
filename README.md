# ESP32 balance bot

A two-wheeled self-balancing robot you can print, build in an evening and
drive from your phone. An ESP32-S3 reads an MPU6050 and drives two NEMA 17
stepper motors through ordinary step/direction drivers.

<p>
  <img src="docs/img/assembly.png" alt="The robot: two side plates, three shelves, two printed wheels" width="56%">
  <img src="docs/img/remote.png" alt="The phone remote: tilt gauge, joystick, stop button" width="24%">
</p>

**[bagobor.github.io/esp32-balance-bot](https://bagobor.github.io/esp32-balance-bot/)**
has the simulator and the remote to try in the browser, and every guide
below as a web page.

The repository holds everything:

| | |
|---|---|
| [Parts list](hardware/BOM.md) | what to buy and what to print, with a list of electronics for each of the two ways to build the board |
| [3D models](hardware/stl) | six printable parts, no supports, fit a 180 mm bed; [STEP](hardware/step) and the [CadQuery source](hardware/cad) included |
| [Assembly guide](docs/assembly.md) | seven illustrated steps, for either board |
| [Assembly in 3D](https://bagobor.github.io/esp32-balance-bot/assembly3d/) | the same seven steps in the browser: every part and wire goes on in turn, on a model you can turn |
| [Soldering in 3D](https://bagobor.github.io/esp32-balance-bot/assembly3d/board.html) | the soldering order of either board in the browser: part by part, then the perfboard's 39 wires on its solder side |
| [Wiring](docs/wiring.md) | power and signal diagrams, driver settings, and method A: the perfboard hole by hole |
| [Circuit board](hardware/pcb/README.md) | method B: the same board to order instead of a perfboard: a [KiCad 10 project](hardware/kicad), Gerbers, and the files to have the small parts soldered on |
| [Firmware](docs/firmware.md) | flashing, first start, safety behaviour |
| [Remote control](remote/index.html) | a web page served by the robot itself; nothing to install on the phone |
| [Simulator](docs/simulator.md) | the robot's real control code balancing a physics model in the browser |
| [Tuning](docs/tuning.md) | how the controller works and which number to change when |
| [Protocol](docs/protocol.md) | drive the robot from your own code over a WebSocket |

## What it does

- Balances on the spot, holds its position against pushes, drives at up to
  0.6 m/s and turns in place.
- Opens its own WiFi network. Join it with a phone, open `192.168.4.1`,
  and you get a joystick, a live tilt gauge, battery voltage and a big
  Stop button. Keyboards and game controllers work too.
- Every robot makes up its own WiFi password, and other web pages cannot
  take the controls ([who can drive it](docs/firmware.md#who-can-drive-it)).
- All gains are adjustable from the remote while it balances, and stored
  on the robot.
- Starts only when held upright, switches the motors off when it falls,
  stops driving when the remote goes quiet, and protects the battery.
- Five status lights on top show what it is doing: each motor's direction
  and speed, the remote, the state and the battery
  ([what they say](docs/firmware.md#what-the-lights-say)).

## Try it before building

![The simulator](docs/img/simulator.png)

The simulator runs the same controller source as the firmware, compiled to
WebAssembly, against a model of this robot: its masses, the stepper
motors' torque limit, sensor noise. Drive it, shove it, weaken the motors,
change the gains, and copy the ones you like to the real robot.

```bash
python3 tools/serve.py
```

then open `http://localhost:8730/simulator/`. Open `/remote/` in a second
window, or on a phone in the same WiFi network, and the remote drives the
simulated robot ([how](docs/simulator.md#drive-it-with-the-remote)). Both also run on the
project's site, with nothing to install:
[simulator](https://bagobor.github.io/esp32-balance-bot/simulator/),
[remote](https://bagobor.github.io/esp32-balance-bot/remote/).

## Build one

1. Choose how to build the board. Both ways carry the same circuit:
   - **Method A, perfboard**: solder every part and 39 wires onto a
     50 × 70 mm perfboard, hole by hole after
     [docs/wiring.md](docs/wiring.md#method-a-the-perfboard). Nothing to
     order and wait for.
   - **Method B, circuit board**: order the [circuit board](hardware/pcb/README.md)
     from the files in `hardware/pcb/` with its small parts placed by
     machine, and solder in the sockets and connectors. No wires.
2. Order the parts and print the models: [hardware/BOM.md](hardware/BOM.md)
   has a list of electronics for each method
3. Solder the board, then put the robot together:
   [docs/assembly.md](docs/assembly.md)
4. Flash and start it: [docs/firmware.md](docs/firmware.md)

```bash
cd firmware
pio run -t upload
```

### The circuit board

![The circuit board, revision 7, as KiCad renders it](docs/img/pcb_3d.png)

Revision 7, 82 × 54 mm, two layers: method B of the two ways to build the
board. The ESP32-S3 board and the two stepper drivers plug into its
sockets and the MPU6050 is soldered onto a pin header; the resistors, the
diode, a capacitor and the two DIP switches are surface-mount parts a
board house can solder on. JLCPCB quoted 5 boards with all 5 assembled at 21.44 USD
before shipping (December 2026), and that order is placed. [hardware/pcb](hardware/pcb/README.md)
has the files to upload and the settings to choose;
[hardware/kicad](hardware/kicad) is the source.

## How it is organised

```
core/        the balance controller, plain C++ with no ESP32 code in it
  src/         controller, tilt filter, parameter table
  sim/         physics model of the robot
  tests/       tests that run the controller against the model
  wasm/        builds both into simulator/balance_core.wasm
firmware/    PlatformIO project: sensors, step pulses, WiFi, the control loop
remote/      the remote-control page (one HTML file, packed into the firmware)
simulator/   the browser simulator
assembly3d/  the assembly guide in 3D: every part, fitted step by step,
             and the soldering of the board
hardware/    parts list, STL and STEP files, CadQuery source,
             kicad/: the circuit board's KiCad project,
             pcb/: its fabrication and assembly files
tools/       serve.py: local server that connects the simulator and the remote
             site.py: builds the web site from site/, the guides and the three pages
site/        the site's front page, page template and stylesheet
docs/        guides and pictures
```

One controller, three places: `core/` is linked into the firmware, into the
host tests and into the simulator, so what you tune in the browser is what
runs on the robot.

```bash
cmake -S core -B core/build && cmake --build core/build && ctest --test-dir core/build
```

The web site is built from this repository as well, and the build fails on
a link that leads nowhere:

```bash
pip install markdown-it-py && python3 tools/site.py
```

## Status

The firmware builds, the controller passes its tests against the physics
model, and the printed parts pass the CAD checks (watertight, no
collisions, screw lengths). The circuit board passes KiCad's design
rule check and its check against the schematic. The design has **not yet been built and driven
as hardware**: the default gains come from the simulator and the parts
have not been test-printed. The circuit board was ordered from JLCPCB on
3 December 2026, with its surface-mount parts placed, and has not arrived
yet.
Expect to trim a gain or a hole size on the first build, and please open
an issue with what you find.

## Safety

A 3S LiPo can deliver enough current to start a fire. Fit the fuse, never
leave a charging battery unattended, and keep the low-voltage cut-off
enabled. The robot is light, but it moves on its own: first tests belong
on the floor, away from stairs and table edges.

## License

[MIT](LICENSE)
