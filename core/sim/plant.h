// Physics model of the robot, used by the host tests and the browser simulator.
// Not part of the firmware.
//
// The robot is a wheeled inverted pendulum whose wheels are driven by stepper
// motors. A stepper that keeps up with its step pulses fixes the wheel angle
// relative to the body, so the motor acts as a kinematic input (its
// acceleration), not as a torque source. The model tracks the torque that the
// commanded motion needs and lets the motor "stall" (lose sync and freewheel)
// when that torque exceeds what the motor can deliver at its current speed.
#pragma once

#include <stddef.h>
#include <stdint.h>

#include "balance_core.h"

namespace balance {

struct PlantParams {
  float body_mass = 0.92f;       // kg, everything except the wheels (motors included)
  float com_height = 0.028f;     // m, body centre of mass above the axle
  float body_inertia = 0.0017f;  // kg m^2, about the body's centre of mass
  float wheel_mass = 0.050f;     // kg, one wheel with tyre
  float wheel_inertia = 6.0e-5f; // kg m^2, one wheel plus motor rotor
  float wheel_radius = 0.045f;   // m
  float track_width = 0.159f;    // m
  float imu_height = 0.045f;     // m, IMU above the axle

  float motor_torque = 0.28f;       // N m, usable torque of one motor at low speed
  float motor_corner_speed = 40.0f; // rad/s, above this torque falls off as 1/speed
  float motor_lag = 0.004f;         // s, how quickly the rotor follows a speed change
  float resync_speed = 3.0f;        // rad/s, a stalled motor re-locks below this slip
  float free_friction = 2.0e-4f;    // N m s/rad, drag of an unpowered motor

  float gyro_noise = 0.002f;   // rad/s rms
  float accel_noise = 0.004f;  // g rms
  float gyro_bias = 0.0f;      // rad/s
  float floor_angle = 1.66f;   // rad, pitch at which the body rests on the floor
  float push_height = 0.12f;   // m above the axle, where pushes are applied
};

size_t plantParamCount();
const Field<PlantParams>& plantParamField(size_t index);
float plantParamGet(const PlantParams& p, size_t index);
bool plantParamSet(PlantParams& p, size_t index, float value);

struct PlantState {
  float pitch = 0.0f;       // rad
  float pitch_rate = 0.0f;  // rad/s
  float wheel_left = 0.0f;  // rad, motor angle relative to the body
  float wheel_right = 0.0f;
  float wheel_left_rate = 0.0f;  // rad/s
  float wheel_right_rate = 0.0f;
  float x = 0.0f;    // m, world position of the axle midpoint
  float y = 0.0f;
  float yaw = 0.0f;  // rad
  bool stalled = false;
  float torque_fraction = 0.0f;  // needed torque / available torque (peak since last read)
};

class Plant {
 public:
  PlantParams params;
  PlantState state;

  void reset(float pitch = 0.0f);

  // Advance the physics by `dt` with the given motor commands.
  void step(const Output& motors, float dt);

  // What the IMU reads right now (with noise and bias).
  ImuSample imu();

  // Apply a horizontal force (N, + = forward) at push_height for `duration` seconds.
  void push(float force, float duration);

  float groundSpeed() const;  // m/s along the heading

 private:
  void substep(const Output& motors, float h);
  float noise();

  float push_force_ = 0.0f;
  float push_time_ = 0.0f;
  float pitch_accel_ = 0.0f;
  float axle_accel_ = 0.0f;
  uint32_t rng_ = 0x1234567u;
};

// Plant and controller wired together the way the firmware wires the
// controller to the real robot.
class Sim {
 public:
  Plant plant;
  Controller controller;
  float loop_hz = 200.0f;
  double time = 0.0;

  void reset(float pitch = 0.0f);
  void advance(float seconds);

 private:
  Output last_;
  float carry_ = 0.0f;
};

}  // namespace balance
