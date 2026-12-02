#include "balance_core.h"

#include <math.h>
#include <string.h>

namespace balance {

namespace {

const float kGravity = 9.81f;

float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }

// Move `value` toward `target` by at most `max_step`.
float approach(float value, float target, float max_step) {
  const float d = target - value;
  if (d > max_step) return value + max_step;
  if (d < -max_step) return value - max_step;
  return target;
}

const Field<Params> kFields[] = {
    {"wheel_radius", &Params::wheel_radius, 0.02f, 0.10f},
    {"track_width", &Params::track_width, 0.05f, 0.40f},
    {"filter_tau", &Params::filter_tau, 0.05f, 5.0f},
    {"filter_bias_gain", &Params::filter_bias_gain, 0.0f, 1.0f},
    {"kp_angle", &Params::kp_angle, 0.0f, 3000.0f},
    {"kd_angle", &Params::kd_angle, 0.0f, 300.0f},
    {"kp_speed", &Params::kp_speed, 0.0f, 2.0f},
    {"ki_speed", &Params::ki_speed, 0.0f, 2.0f},
    {"speed_filter_tau", &Params::speed_filter_tau, 0.01f, 1.0f},
    {"accel_ff", &Params::accel_ff, 0.0f, 1.0f},
    {"max_tilt", &Params::max_tilt, 0.02f, 0.6f},
    {"angle_trim", &Params::angle_trim, -0.3f, 0.3f},
    {"max_speed", &Params::max_speed, 0.05f, 2.0f},
    {"max_yaw_rate", &Params::max_yaw_rate, 0.2f, 10.0f},
    {"accel_limit", &Params::accel_limit, 0.1f, 10.0f},
    {"yaw_accel_limit", &Params::yaw_accel_limit, 1.0f, 100.0f},
    {"max_wheel_speed", &Params::max_wheel_speed, 2.0f, 80.0f},
    {"max_wheel_accel", &Params::max_wheel_accel, 20.0f, 2000.0f},
    {"fall_angle", &Params::fall_angle, 0.3f, 1.4f},
    {"start_angle", &Params::start_angle, 0.01f, 0.3f},
    {"start_hold", &Params::start_hold, 0.0f, 5.0f},
    {"cmd_timeout", &Params::cmd_timeout, 0.1f, 5.0f},
};

}  // namespace

size_t paramCount() { return sizeof(kFields) / sizeof(kFields[0]); }

const Field<Params>& paramField(size_t index) { return kFields[index < paramCount() ? index : 0]; }

int paramFind(const char* name) {
  for (size_t i = 0; i < paramCount(); ++i) {
    if (strcmp(kFields[i].name, name) == 0) return static_cast<int>(i);
  }
  return -1;
}

float paramGet(const Params& p, size_t index) {
  if (index >= paramCount()) return 0.0f;
  return p.*(kFields[index].ptr);
}

bool paramSet(Params& p, size_t index, float value) {
  if (index >= paramCount() || !isfinite(value)) return false;
  const Field<Params>& f = kFields[index];
  p.*(f.ptr) = clampf(value, f.min, f.max);
  return true;
}

const char* stateName(State s) {
  switch (s) {
    case State::Idle: return "idle";
    case State::Balancing: return "balancing";
  }
  return "?";
}

// ----------------------------------------------------------- AttitudeFilter

void AttitudeFilter::reset() {
  pitch_ = 0.0f;
  rate_ = 0.0f;
  bias_ = 0.0f;
  initialised_ = false;
}

float AttitudeFilter::accelPitch(const ImuSample& imu) {
  // At rest the accelerometer reads the reaction to gravity: leaning forward
  // by `pitch` gives accel_fwd = -sin(pitch), accel_up = cos(pitch).
  return atan2f(-imu.accel_fwd, imu.accel_up);
}

void AttitudeFilter::update(const ImuSample& imu, float dt, float tau, float bias_gain) {
  const float acc_pitch = accelPitch(imu);
  if (!initialised_) {
    pitch_ = acc_pitch;
    rate_ = imu.gyro_pitch;
    initialised_ = true;
    return;
  }

  rate_ = imu.gyro_pitch - bias_;
  pitch_ += rate_ * dt;

  // Only trust the accelerometer when it measures roughly 1 g, i.e. when the
  // robot is not being shaken or accelerating hard.
  const float mag2 = imu.accel_fwd * imu.accel_fwd + imu.accel_up * imu.accel_up;
  if (mag2 > 0.64f && mag2 < 1.44f && tau > 0.0f) {
    const float err = acc_pitch - pitch_;
    pitch_ += err * (dt / tau);
    bias_ -= err * bias_gain * dt;
    bias_ = clampf(bias_, -0.2f, 0.2f);
  }
}

// --------------------------------------------------------------- Controller

void Controller::reset() {
  filter_.reset();
  armed_ = true;
  throttle_ = 0.0f;
  steer_ = 0.0f;
  cmd_age_ = 1e9f;
  output_ = Output();
  enterIdle();
}

void Controller::enterIdle() {
  state_ = State::Idle;
  upright_time_ = 0.0f;
  speed_target_ = 0.0f;
  yaw_target_ = 0.0f;
  speed_filtered_ = 0.0f;
  speed_integral_ = 0.0f;
  target_pitch_ = 0.0f;
  wheel_speed_ = 0.0f;
  wheel_accel_ = 0.0f;
}

void Controller::setArmed(bool armed) {
  armed_ = armed;
  if (!armed_) enterIdle();
}

void Controller::command(float throttle, float steer) {
  if (!isfinite(throttle) || !isfinite(steer)) return;
  throttle_ = clampf(throttle, -1.0f, 1.0f);
  steer_ = clampf(steer, -1.0f, 1.0f);
  cmd_age_ = 0.0f;
}

Output Controller::update(const ImuSample& imu, float dt) {
  output_ = step(imu, dt);
  return output_;
}

Output Controller::step(const ImuSample& imu, float dt) {
  Output out;
  if (!(dt > 0.0f)) return out;

  // The accelerometer cannot tell leaning from accelerating. The controller
  // knows how hard it is accelerating the wheels, so take that part out
  // before the filter sees it.
  ImuSample corrected = imu;
  if (filter_.initialised()) {
    const float a = params.wheel_radius * wheel_accel_ / kGravity;  // in g
    corrected.accel_fwd -= a * cosf(filter_.pitch());
    corrected.accel_up -= a * sinf(filter_.pitch());
  }
  filter_.update(corrected, dt, params.filter_tau, params.filter_bias_gain);
  const float pitch = this->pitch();
  const float rate = filter_.rate();

  // Failsafe: a remote that went quiet must not leave the robot driving.
  if (cmd_age_ < 1e8f) cmd_age_ += dt;
  if (cmd_age_ > params.cmd_timeout) {
    throttle_ = 0.0f;
    steer_ = 0.0f;
  }

  if (state_ == State::Idle) {
    // Start only after the robot has been held upright for a moment.
    if (armed_ && fabsf(pitch) < params.start_angle) {
      upright_time_ += dt;
      if (upright_time_ >= params.start_hold) {
        enterIdle();
        state_ = State::Balancing;
      }
    } else {
      upright_time_ = 0.0f;
    }
    if (state_ == State::Idle) return out;
  }

  if (!armed_ || fabsf(pitch) > params.fall_angle) {
    enterIdle();
    return out;
  }

  // --- Outer loop: speed -> target pitch -----------------------------------
  const float previous_target = speed_target_;
  speed_target_ = approach(speed_target_, throttle_ * params.max_speed, params.accel_limit * dt);
  const float accel_command = (speed_target_ - previous_target) / dt;
  // steer > 0 means "turn right", which is a negative (clockwise) yaw rate.
  yaw_target_ = approach(yaw_target_, -steer_ * params.max_yaw_rate, params.yaw_accel_limit * dt);

  // The wheels turn relative to the body, so the ground speed is the motor
  // speed plus the body's own rotation.
  const float speed = params.wheel_radius * (wheel_speed_ + rate);
  const float a = dt / (params.speed_filter_tau + dt);
  speed_filtered_ += (speed - speed_filtered_) * a;

  const float speed_error = speed_target_ - speed_filtered_;
  // Integrate only while the speed command is steady. During a ramp the robot
  // necessarily lags its reference, and integrating that lag would make it
  // overshoot to "catch up" afterwards.
  if (accel_command == 0.0f) speed_integral_ += speed_error * dt;
  if (params.ki_speed > 1e-6f) {
    const float limit = params.max_tilt / params.ki_speed;
    speed_integral_ = clampf(speed_integral_, -limit, limit);
  } else {
    speed_integral_ = 0.0f;
  }
  // The feed-forward term leans the robot by what the commanded acceleration
  // needs, so the PI part only has to correct the remainder.
  target_pitch_ = clampf(params.kp_speed * speed_error + params.ki_speed * speed_integral_ +
                             params.accel_ff * accel_command,
                         -params.max_tilt, params.max_tilt);

  // --- Inner loop: pitch error -> wheel acceleration ------------------------
  // Leaning further forward than wanted: drive the wheels forward, under the
  // fall. Steppers are speed-commanded, so the acceleration is integrated.
  float accel = params.kp_angle * (pitch - target_pitch_) + params.kd_angle * rate;
  accel = clampf(accel, -params.max_wheel_accel, params.max_wheel_accel);
  const float previous_speed = wheel_speed_;
  wheel_speed_ = clampf(wheel_speed_ + accel * dt, -params.max_wheel_speed, params.max_wheel_speed);
  // Smoothed, because the rotor and tyre do not follow each step instantly.
  wheel_accel_ += ((wheel_speed_ - previous_speed) / dt - wheel_accel_) * 0.2f;

  // --- Steering: differential wheel speed ----------------------------------
  const float diff = yaw_target_ * params.track_width / (2.0f * params.wheel_radius);
  out.left = wheel_speed_ - diff;
  out.right = wheel_speed_ + diff;
  out.enable = true;
  return out;
}

}  // namespace balance
