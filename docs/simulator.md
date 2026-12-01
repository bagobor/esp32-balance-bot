# Simulator

[`simulator/`](../simulator) is a web page that balances a physics model of
the robot with the same controller source the firmware uses. Use it to see
what a gain does before trying it on hardware, to find out how hard a shove
the robot survives, or to check a design change (heavier battery, bigger
wheels, weaker motors) before printing anything.

## Run it

It is three static files and needs no build step, but browsers refuse to
load WebAssembly from `file://`, so serve the folder:

```bash
python3 -m http.server 8730
```

then open `http://localhost:8730/simulator/`. The same server shows a demo
of the remote at `/remote/`.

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

**Controller** holds the same parameters as the remote's Tuning screen.
**Copy changes for the real robot** lists what you changed as `set` lines
for the serial console. **Robot** changes the thing being balanced: masses,
motor strength, sensor noise.

## What is being simulated

```
 core/src/balance_core.cpp   the controller, exactly as flashed
 core/sim/plant.cpp          the robot: a rigid body on two wheels
 core/wasm/api.cpp           a thin C interface over both
        │ Emscripten
        ▼
 simulator/balance_core.wasm (13 KB, no dependencies)
        ▲
 simulator/sim.js            user interface, plots, joystick
 simulator/gl.js             the 3D view (plain WebGL, no libraries)
```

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
