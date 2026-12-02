# Simulator

[`simulator/`](../simulator) is a web page that balances a physics model of
the robot with the same controller source the firmware uses. Use it to see
what a gain does before trying it on hardware, to find out how hard a shove
the robot survives, or to check a design change (heavier battery, bigger
wheels, weaker motors) before printing anything.

## Run it

It is a handful of static files and needs no build step, but browsers
refuse to load WebAssembly from `file://`, so serve the folder:

```bash
python3 tools/serve.py
```

then open `http://localhost:8730/simulator/`. Any static file server shows
the simulator as well (`python3 -m http.server 8730`); this one also
connects it to a remote on another device. The project's site has it
running at <https://bagobor.github.io/esp32-balance-bot/simulator/>.

## Drive it with the remote

With `tools/serve.py` running, the remote at `/remote/` drives the robot in
the simulator the way it would drive the real one: stick, Stop and Start,
the live gauges, the Tuning screen. Open it in a second window, or on a
phone in the same WiFi network at the address the simulator page shows
under "Drive it with the remote" (`http://<this computer>:8730/remote/`).

- The remote's link label reads "Driving the simulator". When no simulator
  page is open it reads "Demo, no robot" and drives its built-in stand-in.
- Settings changed on either page show up on the other.
- Nobody can reach into the screen to pick the robot up, so after a fall
  the simulator stands it up when you move the remote's stick or press
  Start.
- With several simulator windows open, the remote drives the one you
  looked at last. The others say so, and a click on that line takes over.
- The simulator keeps running while its window is covered or in the
  background, as long as a remote is connected.

Without that server (on the project's site, or behind any static file
server) the remote still drives the simulator, as long as both are open in
the same browser: put the two windows side by side. A phone cannot reach a
simulator on another device that way, and the remote on its own drives its
stand-in.

The server listens on your whole local network so that a phone can reach
it and asks for no password: anyone in your network can drive the
simulator. Pages from other web sites cannot, and it serves the
`simulator/` and `remote/` folders only. `python3 tools/serve.py --bind
127.0.0.1` keeps it to this computer.

## Using it

| Do | With |
|---|---|
| Drive | the on-screen stick, **W A S D** or the arrow keys |
| Look around | drag the view, scroll or pinch to zoom |
| Shove it | **Space** from behind, **B** from the front; the slider sets how hard |
| Knock it over, stand it up | **K**, **U** |
| Motors off / on | **M** |
| Start over | **R** |
| Slow motion | the "Speed of time" buttons |

The three plots show the last few seconds: tilt (actual, sensed and
target), speed (actual and asked for), and how much of the motors' torque
is in use. When the effort plot hits the red band the motors are skipping
steps, which on the real robot is the click-and-fall failure.

**Status lights** shows the robot's LED strip, both on the robot in the 3D
view and as a row of five in the panel, with a line saying what they mean
right now. They are computed by the same code the firmware runs
([what the lights say](firmware.md#what-the-lights-say)). The robot in the
simulator has no real battery or sensor to fail, so "Show the lights for"
lets you see what starting up, a missing motion sensor, a low and an empty
battery look like.

**Controller** holds the same parameters as the remote's Tuning screen.
**Copy changes for the real robot** lists what you changed as `set` lines
for the serial console. **Robot** changes the thing being balanced: masses,
motor strength, sensor noise.

## What is being simulated

```
 core/src/balance_core.cpp   the controller, exactly as flashed
 core/src/status_light.cpp   the status lights, exactly as flashed
 core/sim/plant.cpp          the robot: a rigid body on two wheels
 core/wasm/api.cpp           a thin C interface over both
        │ Emscripten
        ▼
 simulator/balance_core.wasm (13 KB, no dependencies)
        ▲
 simulator/sim.js            user interface, plots, joystick
 simulator/gl.js             the 3D view (plain WebGL, no libraries)
 simulator/robot.bin         the robot it draws: the parts from hardware/cad
```

The robot on screen is the CAD assembly itself: the printed parts, motors,
board, battery and screws, placed as in the assembly guide.
`hardware/cad/build.py` writes them to `robot.bin`, so a change to a part
shows up in the simulator after a rebuild. The picture follows the Robot
sliders for wheel radius and track width; every other slider changes the
physics only, and the physics never reads the drawing. Without `robot.bin`
the page draws a stand-in made of boxes.

The model is a wheeled inverted pendulum in the forward plane plus a simple
turning model:

- body and wheel masses and inertias, centre-of-mass height, gravity
- stepper motors as stiff position servos with a torque limit that falls
  off with speed (flat up to `motor_corner_speed`, then proportional to
  1/speed), a short electrical lag, and loss of synchronism: asked for more
  torque than available, the motor lets go and only catches again once the
  wheel is back within `resync_speed` of the commanded speed
- the IMU at its real height above the axle, so it feels the robot's own
  acceleration, with noise and gyro drift
- the floor: once the body touches down it stops there
- pushes as a force at `push_height` for a tenth of a second

The physics runs at 4 kHz and the controller at its real 200 Hz.

## What you will find

The robot is bottom-heavy: the motors sit on the axle and the centre of
mass is only about 3 cm above it. A push near the top therefore tips it a
lot for the momentum it adds, and the wheels have to sprint to get back
under it. What decides whether it survives is top wheel speed, not motor
torque: standing still it takes a 4 N jab, at full speed forward only 2 N
from behind, because the wheels are already using half their speed. You
can watch this on the speed plot, and it is the reason `max_speed` is set
well below what the motors can do.

## What it leaves out

Treat the numbers as a starting point, not a promise.

- No tyre slip. On a smooth floor a hard push spins the wheels long before
  the motors skip.
- No backlash or flex in the wheel hubs and frame.
- No microstepping ripple or mid-band resonance.
- The floor is flat and level.
- The motor torque curve is a guess for a typical 40 mm NEMA 17 at 12 V
  and 1 A. Measure yours if it matters.

The masses come from the printed parts and a 1300 mAh battery. If your
robot is much heavier or taller, set the Robot sliders to match before you
trust the gains.

## Changing the code

The `.wasm` file is committed, so the page works from a fresh clone. After
changing anything under `core/`, rebuild it with
[Emscripten](https://emscripten.org) on the path:

```bash
core/wasm/build.sh
```

and run the tests, which exercise the same controller and model without a
browser (start-up, push recovery, driving, turning, falls, command
timeout, motor stall):

```bash
cmake -S core -B core/build && cmake --build core/build && ctest --test-dir core/build --output-on-failure
```

`core/build/trace` prints a response as CSV for plotting.

For automated checks of the page, `window.__sim` exposes the WebAssembly
exports, an `advance(seconds)` function and the current state.
