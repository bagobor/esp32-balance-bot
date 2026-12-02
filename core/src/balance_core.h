// balance_core - the hardware-independent part of the balance bot.
//
// Everything in here is plain C++ with no Arduino or ESP-IDF dependency, so the
// exact same code runs in three places:
//   * the firmware (firmware/, built with PlatformIO),
//   * the host unit tests (core/tests, built with CMake),
//   * the browser simulator (compiled to WebAssembly, see core/wasm).
//
// Units are SI throughout: radians, seconds, metres. Pitch is positive when the
// robot leans forward. Wheel speeds are the motor shaft speed relative to the
// body in rad/s, positive when they drive the robot forward.
#pragma once

#include <stddef.h>
#include <stdint.h>

namespace balance {

// ---------------------------------------------------------------- parameters

struct Params {
  // Geometry
  float wheel_radius = 0.045f;  // m
  float track_width = 0.159f;   // m, distance between the two tyre centres

  // Attitude filter (accelerometer + gyro)
  float filter_tau = 0.8f;        // s, how slowly the accelerometer corrects the gyro
  float filter_bias_gain = 0.05f; // 1/s^2, gyro bias learning rate (0 = off)

  // Inner loop: pitch error -> wheel acceleration
  float kp_angle = 600.0f;  // rad/s^2 per rad
  float kd_angle = 55.0f;   // rad/s^2 per rad/s

  // Outer loop: speed error -> target pitch
  float kp_speed = 0.35f;        // rad per m/s
  float ki_speed = 0.25f;        // rad per m (acts as a position spring at standstill)
  float speed_filter_tau = 0.15f; // s, low-pass on the speed estimate
  float accel_ff = 0.20f;        // rad per m/s^2, lean added while the speed command ramps
  float max_tilt = 0.26f;        // rad, limit on the pitch the speed loop may ask for
  float angle_trim = 0.0f;       // rad, pitch reading when the robot is mechanically balanced

  // Driving
  float max_speed = 0.6f;        // m/s at full throttle
  float max_yaw_rate = 3.0f;     // rad/s at full steering
  float accel_limit = 1.2f;      // m/s^2, slew limit on the speed command
  float yaw_accel_limit = 20.0f; // rad/s^2, slew limit on the steering command

  // Motor limits
  float max_wheel_speed = 28.0f;  // rad/s (about 4.5 rev/s)
  float max_wheel_accel = 400.0f; // rad/s^2

  // Safety
  float fall_angle = 0.80f;   // rad, beyond this the motors are switched off
  float start_angle = 0.10f;  // rad, robot must be this upright to start balancing
  float start_hold = 0.4f;    // s, ... for this long
  float cmd_timeout = 0.5f;   // s, drive command is zeroed if not refreshed
};

// Named access to the float fields of a struct, used for the remote's tuning
// panel, NVS storage in the firmware and the sliders in the simulator.
template <typename T>
struct Field {
  const char* name;
  float T::*ptr;
  float min;
  float max;
};

size_t paramCount();
const Field<Params>& paramField(size_t index);
int paramFind(const char* name);  // -1 if unknown
float paramGet(const Params& p, size_t index);
// Sets a parameter, clamped to its allowed range. Returns false for a bad
// index or a non-finite value.
bool paramSet(Params& p, size_t index, float value);

// ------------------------------------------------------------------- sensors

// One IMU reading, already rotated into the robot frame by the caller.
struct ImuSample {
  float accel_fwd = 0.0f;   // g, specific force along the robot's forward axis
  float accel_up = 1.0f;    // g, specific force along the robot's up axis
  float gyro_pitch = 0.0f;  // rad/s, positive = tipping forward
  float gyro_yaw = 0.0f;    // rad/s, positive = turning left (counter-clockwise from above)
};

// Complementary filter with slow gyro-bias learning.
class AttitudeFilter {
 public:
  void reset();
  void update(const ImuSample& imu, float dt, float tau, float bias_gain);

  float pitch() const { return pitch_; }      // rad
  float rate() const { return rate_; }        // rad/s, bias-corrected gyro
  float gyroBias() const { return bias_; }    // rad/s
  bool initialised() const { return initialised_; }

  // Pitch implied by the accelerometer alone (valid only when not accelerating).
  static float accelPitch(const ImuSample& imu);

 private:
  float pitch_ = 0.0f;
  float rate_ = 0.0f;
  float bias_ = 0.0f;
  bool initialised_ = false;
};

// ---------------------------------------------------------------- controller

enum class State : uint8_t {
  Idle = 0,       // motors off, waiting to be stood upright
  Balancing = 1,  // motors on
};

struct Output {
  float left = 0.0f;    // rad/s
  float right = 0.0f;   // rad/s
  bool enable = false;  // false = release the motor drivers
};

class Controller {
 public:
  Params params;

  void reset();

  // Disarming switches the motors off immediately. Armed is the default.
  void setArmed(bool armed);
  bool armed() const { return armed_; }

  // Drive command from the remote, both in [-1, 1]. throttle > 0 = forward,
  // steer > 0 = turn right. Must be refreshed more often than cmd_timeout.
  void command(float throttle, float steer);

  // Run one control step. Call at a steady rate (the firmware uses 200 Hz).
  Output update(const ImuSample& imu, float dt);

  // Telemetry
  State state() const { return state_; }
  float pitch() const { return filter_.pitch() - params.angle_trim; }
  float pitchRate() const { return filter_.rate(); }
  float targetPitch() const { return target_pitch_; }
  float speed() const { return speed_filtered_; }        // m/s, estimated
  float speedTarget() const { return speed_target_; }    // m/s
  float yawRateTarget() const { return yaw_target_; }    // rad/s
  float wheelSpeed() const { return wheel_speed_; }      // rad/s, common part
  bool commandFresh() const { return cmd_age_ <= params.cmd_timeout; }
  bool driving() const { return throttle_ != 0.0f || steer_ != 0.0f; }  // the remote asks for movement
  const Output& output() const { return output_; }       // what the last update() returned
  const AttitudeFilter& filter() const { return filter_; }

 private:
  void enterIdle();
  Output step(const ImuSample& imu, float dt);

  AttitudeFilter filter_;
  Output output_;
  State state_ = State::Idle;
  bool armed_ = true;
  float throttle_ = 0.0f;
  float steer_ = 0.0f;
  float cmd_age_ = 1e9f;
  float upright_time_ = 0.0f;
  float speed_target_ = 0.0f;
  float yaw_target_ = 0.0f;
  float speed_filtered_ = 0.0f;
  float speed_integral_ = 0.0f;
  float target_pitch_ = 0.0f;
  float wheel_speed_ = 0.0f;
  float wheel_accel_ = 0.0f;
};

const char* stateName(State s);

}  // namespace balance
