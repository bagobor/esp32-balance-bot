# Tuning

The built-in values were found in the [simulator](simulator.md) for the
robot as drawn: 40 mm motors, a 3S 1300–1500 mAh battery on the middle
shelf, 90 mm wheels. A real robot differs a little (motor torque, tyre grip,
play in the wheel hubs), so expect to adjust two or three numbers.

Change them in the remote's **Tuning** screen while the robot balances, or
with `set <name> <value>` in the serial console. Changes apply at once and
are lost at power-off until you press **Save to robot** (`save`). **Restore
defaults** gets you back to a known state; it also erases what was saved
on the robot.

Try changes in the simulator first if you can. Its **Copy changes for the
real robot** button gives you the `set` lines to paste.

## How the controller works

Stepper motors go where they are told, so the controller commands wheel
*acceleration*, not torque. Two loops sit on top of each other:

```
 drive stick ─► speed limit ─► speed loop ─► target tilt ─► balance loop ─► wheel acceleration ─► step rate
                 max_speed      kp_speed                     kp_angle
                 accel_limit    ki_speed                     kd_angle
                                accel_ff
                                max_tilt
```

- The **balance loop** runs 200 times a second. When the robot leans
  further forward than the target tilt, it accelerates the wheels forward
  to drive back under the centre of mass.
- The **speed loop** decides the target tilt. To go forward the robot has
  to lean forward; to stop, lean back. Standing still, it leans against
  whatever pushes it and slowly returns to where it stood.
- Steering is added on top as a speed difference between the wheels.

The tilt comes from the gyro, corrected slowly by the accelerometer. The
accelerometer reading is first cleaned of the robot's own acceleration,
which the firmware knows because it commands it.

## A robot that does not balance at all

Check these before touching any gain:

| What happens | Likely cause |
|---|---|
| Wheels run away in the direction it falls, faster and faster, then it falls anyway | normal for a moment; if always, the wheels are slipping or the current limit is too low |
| Wheels drive *away* from the fall | a motor direction or the IMU's forward axis is reversed; redo the `test` and `status` checks in [firmware.md](firmware.md) |
| Motors whine or click and the robot drops | motors skipping steps: raise the current limit a little, lower `max_wheel_accel`, check the battery |
| Never starts | it must be held within 6° of upright and still; check the tilt reading in the remote |
| Stands, but drifts steadily one way | set `angle_trim` (below) |

## Step by step

1. **Trim.** Hold the robot at the point where it balances by itself with
   the motors off (press Stop) and read the tilt in the remote. If it is
   not within a degree of zero, put that angle, in radians (degrees ÷ 57),
   into `angle_trim`. The speed loop would hide the error, at the price of
   a slow start and a lean when standing.
2. **Balance stiffness, `kp_angle`.** Raise it until the robot starts a
   fast shiver, then go back by a third. Too low and it wanders in slow,
   wide swings; too high and it buzzes or the motors skip.
3. **Balance damping, `kd_angle`.** Raise it to calm overshoot after a
   push. Too high makes the wheels noisy and jittery, because it amplifies
   gyro noise.
4. **Speed hold, `kp_speed` and `ki_speed`.** Push the robot gently. It
   should give way, stop within about a hand's width, and roll back. If it
   rocks back and forth several times, lower `ki_speed`, then `kp_speed`.
   If it rolls a long way before reacting, raise `kp_speed`.
5. **Driving.** Raise `max_speed` and `accel_limit` once the above is
   calm. If the robot lags behind the stick and then lurches, raise
   `accel_ff` a little; if it dips its nose hard at every start, lower it.

## All parameters

Angles are in radians (0.1 rad ≈ 5.7°), distances in metres.

### Driving

| Name | Default | Meaning |
|---|---|---|
| `max_speed` | 0.6 | speed at full stick, m/s |
| `max_yaw_rate` | 3.0 | turning rate at full stick, rad/s |
| `accel_limit` | 1.2 | how fast the speed command may change, m/s² |
| `yaw_accel_limit` | 20 | how fast the turning command may change, rad/s² |

### Balance

| Name | Default | Meaning |
|---|---|---|
| `kp_angle` | 600 | wheel acceleration per radian of tilt error |
| `kd_angle` | 55 | wheel acceleration per rad/s of tilt rate |
| `angle_trim` | 0 | tilt reading at which the robot is really balanced |

### Speed hold

| Name | Default | Meaning |
|---|---|---|
| `kp_speed` | 0.35 | lean per m/s of speed error |
| `ki_speed` | 0.25 | lean per metre of accumulated error; this is what brings it back after a push |
| `accel_ff` | 0.20 | lean added while the speed command is changing |
| `max_tilt` | 0.26 | largest lean the speed loop may ask for (15°) |
| `speed_filter_tau` | 0.15 | smoothing of the speed measurement, s |

### Motors

| Name | Default | Meaning |
|---|---|---|
| `max_wheel_speed` | 28 | rad/s; above about 30, 1.8° steppers on 12 V lose most of their torque |
| `max_wheel_accel` | 400 | rad/s²; lower it if the motors skip |

### Sensing

| Name | Default | Meaning |
|---|---|---|
| `filter_tau` | 0.8 | how slowly the accelerometer corrects the gyro, s |
| `filter_bias_gain` | 0.05 | how fast gyro drift is learned; 0 switches it off |

### Safety

| Name | Default | Meaning |
|---|---|---|
| `fall_angle` | 0.80 | beyond this tilt the motors switch off |
| `start_angle` | 0.10 | how upright it must be held to start |
| `start_hold` | 0.4 | for how long, s |
| `cmd_timeout` | 0.5 | drive command is dropped after this silence, s |

### Geometry

| Name | Default | Meaning |
|---|---|---|
| `wheel_radius` | 0.045 | change it if you print another wheel size |
| `track_width` | 0.159 | distance between the tyre centres |

Change `wheel_radius` and the speeds and distances stay true. Nothing else
depends on the printed parts.
