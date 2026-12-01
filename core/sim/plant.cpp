#include "plant.h"

#include <math.h>

namespace balance {

namespace {

const float kGravity = 9.81f;
const float kSubstep = 0.00025f;  // s

float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }

const Field<PlantParams> kFields[] = {
    {"body_mass", &PlantParams::body_mass, 0.2f, 5.0f},
    {"com_height", &PlantParams::com_height, 0.005f, 0.30f},
    {"body_inertia", &PlantParams::body_inertia, 0.0002f, 0.05f},
    {"wheel_mass", &PlantParams::wheel_mass, 0.005f, 0.5f},
    {"wheel_inertia", &PlantParams::wheel_inertia, 5.0e-6f, 2.0e-3f},
    {"wheel_radius", &PlantParams::wheel_radius, 0.02f, 0.10f},
    {"track_width", &PlantParams::track_width, 0.05f, 0.40f},
    {"imu_height", &PlantParams::imu_height, 0.0f, 0.30f},
    {"motor_torque", &PlantParams::motor_torque, 0.02f, 1.0f},
    {"motor_corner_speed", &PlantParams::motor_corner_speed, 5.0f, 200.0f},
    {"motor_lag", &PlantParams::motor_lag, 0.001f, 0.05f},
    {"resync_speed", &PlantParams::resync_speed, 0.5f, 20.0f},
    {"free_friction", &PlantParams::free_friction, 0.0f, 0.01f},
    {"gyro_noise", &PlantParams::gyro_noise, 0.0f, 0.2f},
    {"accel_noise", &PlantParams::accel_noise, 0.0f, 0.2f},
    {"gyro_bias", &PlantParams::gyro_bias, -0.1f, 0.1f},
    {"floor_angle", &PlantParams::floor_angle, 1.0f, 2.0f},
    {"push_height", &PlantParams::push_height, 0.0f, 0.30f},
};

}  // namespace

size_t plantParamCount() { return sizeof(kFields) / sizeof(kFields[0]); }

const Field<PlantParams>& plantParamField(size_t index) {
  return kFields[index < plantParamCount() ? index : 0];
}

float plantParamGet(const PlantParams& p, size_t index) {
  if (index >= plantParamCount()) return 0.0f;
  return p.*(kFields[index].ptr);
}

bool plantParamSet(PlantParams& p, size_t index, float value) {
  if (index >= plantParamCount() || !isfinite(value)) return false;
  const Field<PlantParams>& f = kFields[index];
  p.*(f.ptr) = clampf(value, f.min, f.max);
  return true;
}

void Plant::reset(float pitch) {
  state = PlantState();
  state.pitch = pitch;
  push_force_ = 0.0f;
  push_time_ = 0.0f;
  pitch_accel_ = 0.0f;
  axle_accel_ = 0.0f;
  rng_ = 0x1234567u;
}

void Plant::push(float force, float duration) {
  push_force_ = force;
  push_time_ = duration;
}

float Plant::groundSpeed() const {
  const float wheel = 0.5f * (state.wheel_left_rate + state.wheel_right_rate);
  return params.wheel_radius * (state.pitch_rate + wheel);
}

// Roughly gaussian, unit variance (sum of uniforms).
float Plant::noise() {
  float sum = 0.0f;
  for (int i = 0; i < 4; ++i) {
    rng_ ^= rng_ << 13;
    rng_ ^= rng_ >> 17;
    rng_ ^= rng_ << 5;
    sum += static_cast<float>(rng_ & 0xFFFFFFu) / static_cast<float>(0x1000000u) - 0.5f;
  }
  return sum * 1.7320508f;  // variance of the sum is 4/12
}

ImuSample Plant::imu() {
  const PlantParams& p = params;
  const float s = sinf(state.pitch);
  const float c = cosf(state.pitch);
  const float w = state.pitch_rate;

  // Acceleration of the IMU, which sits imu_height above the axle.
  const float ax = axle_accel_ + p.imu_height * (c * pitch_accel_ - s * w * w);
  const float az = -p.imu_height * (s * pitch_accel_ + c * w * w);

  // Specific force (acceleration minus gravity) expressed in body axes.
  const float fx = ax;
  const float fz = az + kGravity;

  ImuSample out;
  out.accel_fwd = (fx * c - fz * s) / kGravity + p.accel_noise * noise();
  out.accel_up = (fx * s + fz * c) / kGravity + p.accel_noise * noise();
  out.gyro_pitch = w + p.gyro_bias + p.gyro_noise * noise();
  const float yaw_rate =
      p.wheel_radius * (state.wheel_right_rate - state.wheel_left_rate) / p.track_width;
  out.gyro_yaw = yaw_rate + p.gyro_noise * noise();
  return out;
}

void Plant::step(const Output& motors, float dt) {
  int n = static_cast<int>(ceilf(dt / kSubstep));
  if (n < 1) n = 1;
  const float h = dt / static_cast<float>(n);
  for (int i = 0; i < n; ++i) substep(motors, h);
}

// Equations of motion, from the Lagrangian with the pitch `th` as the free
// coordinate and the mean motor angle `phi` (wheel relative to body) as input:
//
//   A th'' = m g l sin(th) + D sin(th) th'^2 + F (r + h cos th) - B phi''
//   tau    = tau0 + k phi''          (total torque of both motors)
//
//   C = (Mw + m) r^2     D = m r l     J = m l^2 + I
//   A = C + 2 D cos(th) + J          B = C + D cos(th)
//   k = C - B^2 / A                  tau0 = B G / A - D sin(th) th'^2 - F r
//
// where Mw is the mass of both wheels plus their rotational inertia / r^2 and
// G is the right-hand side without the phi'' term.
void Plant::substep(const Output& motors, float h) {
  const PlantParams& p = params;
  PlantState& st = state;

  const float r = p.wheel_radius;
  const float m = p.body_mass;
  const float l = p.com_height;
  const float s = sinf(st.pitch);
  const float c = cosf(st.pitch);
  const float w = st.pitch_rate;

  float force = 0.0f;
  if (push_time_ > 0.0f) {
    force = push_force_;
    push_time_ -= h;
  }

  const float Mw = 2.0f * (p.wheel_mass + p.wheel_inertia / (r * r));
  const float C = (Mw + m) * r * r;
  const float D = m * r * l;
  const float J = m * l * l + p.body_inertia;
  const float A = C + 2.0f * D * c + J;
  const float B = C + D * c;
  const float G = m * kGravity * l * s + D * s * w * w + force * (r + p.push_height * c);
  const float k = C - B * B / A;
  const float tau0 = B * G / A - D * s * w * w - force * r;

  // Mean (drive) and half-difference (steering) of the two motors.
  float mean = 0.5f * (st.wheel_left_rate + st.wheel_right_rate);
  float diff = 0.5f * (st.wheel_right_rate - st.wheel_left_rate);
  const float mean_cmd = 0.5f * (motors.left + motors.right);
  const float diff_cmd = 0.5f * (motors.right - motors.left);

  if (!motors.enable) st.stalled = false;

  float mean_accel = 0.0f;
  bool driven = motors.enable && !st.stalled;
  if (driven) {
    mean_accel = (mean_cmd - mean) / p.motor_lag;
    const float tau = tau0 + k * mean_accel;
    const float speed = fabsf(mean);
    const float per_motor = p.motor_torque *
                            (speed > p.motor_corner_speed ? p.motor_corner_speed / speed : 1.0f);
    const float fraction = fabsf(tau) / (2.0f * per_motor);
    if (fraction > st.torque_fraction) st.torque_fraction = fraction;
    if (fraction > 1.0f) {
      st.stalled = true;
      driven = false;
    }
  }
  if (!driven) {
    // Unpowered or out of sync: the wheels coast, the body falls freely.
    const float tau = -2.0f * p.free_friction * mean;
    mean_accel = (tau - tau0) / k;
    if (motors.enable && st.stalled && fabsf(mean_cmd - mean) < p.resync_speed) {
      st.stalled = false;
    }
  }

  float pitch_accel = (G - B * mean_accel) / A;

  // Lying on the floor: the floor carries the body, so it stops rotating and
  // unpowered wheels just coast to a halt.
  const bool at_floor = fabsf(st.pitch) >= p.floor_angle;
  if (at_floor && st.pitch * pitch_accel > 0.0f) {
    pitch_accel = 0.0f;
    if (st.pitch * st.pitch_rate > 0.0f) st.pitch_rate = 0.0f;
    if (!driven) mean_accel = -8.0f * mean;
  }

  if (driven) {
    diff += (diff_cmd - diff) * (h / (p.motor_lag + h));
  } else {
    diff *= 1.0f - clampf(20.0f * h, 0.0f, 1.0f);
  }

  // Semi-implicit Euler.
  st.pitch_rate += pitch_accel * h;
  st.pitch += st.pitch_rate * h;
  mean += mean_accel * h;
  if (fabsf(st.pitch) > p.floor_angle) {
    st.pitch = st.pitch > 0.0f ? p.floor_angle : -p.floor_angle;
    st.pitch_rate = 0.0f;
  }

  st.wheel_left_rate = mean - diff;
  st.wheel_right_rate = mean + diff;
  st.wheel_left += st.wheel_left_rate * h;
  st.wheel_right += st.wheel_right_rate * h;

  const float v = r * (st.pitch_rate + mean);
  const float yaw_rate = 2.0f * r * diff / p.track_width;
  st.yaw += yaw_rate * h;
  st.x += v * cosf(st.yaw) * h;
  st.y += v * sinf(st.yaw) * h;

  pitch_accel_ = pitch_accel;
  axle_accel_ = r * (pitch_accel + mean_accel);
}

void Sim::reset(float pitch) {
  plant.reset(pitch);
  controller.reset();
  last_ = Output();
  carry_ = 0.0f;
  time = 0.0;
}

void Sim::advance(float seconds) {
  const float dt = 1.0f / loop_hz;
  carry_ += seconds;
  while (carry_ >= dt) {
    carry_ -= dt;
    last_ = controller.update(plant.imu(), dt);
    plant.step(last_, dt);
    time += dt;
  }
}

}  // namespace balance
