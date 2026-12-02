// C interface to the simulator for the browser (see simulator/).
// Built by core/wasm/build.sh into simulator/balance_core.wasm.
#include <stddef.h>
#include <stdint.h>

#include "plant.h"
#include "status_light.h"

#define EXPORT extern "C" __attribute__((used, visibility("default")))

using namespace balance;

namespace {

Sim& sim() {
  static Sim instance;
  return instance;
}

float g_state[24];

const int kMaxPixels = 64;
uint8_t g_pixels[kMaxPixels * 3];
StatusInput g_status;   // the parts the controller does not know about

}  // namespace

EXPORT void bb_reset(float pitch) { sim().reset(pitch); }

EXPORT void bb_advance(float seconds) { sim().advance(seconds); }

EXPORT void bb_command(float throttle, float steer) { sim().controller.command(throttle, steer); }

EXPORT void bb_arm(int armed) { sim().controller.setArmed(armed != 0); }

EXPORT void bb_push(float force, float duration) { sim().plant.push(force, duration); }

// A hand moves the robot: set its pitch and how fast it is being turned
// (which the gyro then sees), keeping its place on the floor.
EXPORT void bb_place(float pitch, float pitch_rate) {
  PlantState& st = sim().plant.state;
  st.pitch = pitch;
  st.pitch_rate = pitch_rate;
  st.wheel_left_rate = 0.0f;
  st.wheel_right_rate = 0.0f;
  st.stalled = false;
}

EXPORT void bb_set_loop_hz(float hz) {
  if (hz >= 20.0f && hz <= 2000.0f) sim().loop_hz = hz;
}

EXPORT float bb_loop_hz() { return sim().loop_hz; }

// Controller parameters.
EXPORT int bb_param_count() { return static_cast<int>(paramCount()); }
EXPORT const char* bb_param_name(int i) { return paramField(static_cast<size_t>(i)).name; }
EXPORT float bb_param_min(int i) { return paramField(static_cast<size_t>(i)).min; }
EXPORT float bb_param_max(int i) { return paramField(static_cast<size_t>(i)).max; }
EXPORT float bb_param_default(int i) { return paramGet(Params(), static_cast<size_t>(i)); }
EXPORT float bb_param_get(int i) { return paramGet(sim().controller.params, static_cast<size_t>(i)); }
EXPORT void bb_param_set(int i, float v) {
  paramSet(sim().controller.params, static_cast<size_t>(i), v);
}

// Robot (physics) parameters.
EXPORT int bb_plant_param_count() { return static_cast<int>(plantParamCount()); }
EXPORT const char* bb_plant_param_name(int i) { return plantParamField(static_cast<size_t>(i)).name; }
EXPORT float bb_plant_param_min(int i) { return plantParamField(static_cast<size_t>(i)).min; }
EXPORT float bb_plant_param_max(int i) { return plantParamField(static_cast<size_t>(i)).max; }
EXPORT float bb_plant_param_default(int i) {
  return plantParamGet(PlantParams(), static_cast<size_t>(i));
}
EXPORT float bb_plant_param_get(int i) {
  return plantParamGet(sim().plant.params, static_cast<size_t>(i));
}
EXPORT void bb_plant_param_set(int i, float v) {
  plantParamSet(sim().plant.params, static_cast<size_t>(i), v);
}

// Snapshot of the simulation as an array of floats. The index of each value
// is mirrored in simulator/sim.js (STATE).
EXPORT const float* bb_state() {
  Sim& s = sim();
  const PlantState& st = s.plant.state;
  const Controller& c = s.controller;
  float* o = g_state;
  o[0] = static_cast<float>(s.time);
  o[1] = st.pitch;
  o[2] = st.pitch_rate;
  o[3] = st.x;
  o[4] = st.y;
  o[5] = st.yaw;
  o[6] = st.wheel_left;
  o[7] = st.wheel_right;
  o[8] = st.wheel_left_rate;
  o[9] = st.wheel_right_rate;
  o[10] = st.stalled ? 1.0f : 0.0f;
  o[11] = st.torque_fraction;
  o[12] = c.pitch();
  o[13] = c.targetPitch();
  o[14] = c.speed();
  o[15] = c.speedTarget();
  o[16] = static_cast<float>(c.state());
  o[17] = s.plant.groundSpeed();
  o[18] = c.armed() ? 1.0f : 0.0f;
  o[19] = c.filter().gyroBias();
  o[20] = c.yawRateTarget();
  s.plant.state.torque_fraction = 0.0f;  // peak-hold, cleared on read
  return o;
}

// The status lights. The simulator has no battery, IMU fault or boot, so the
// page says which of those to show; the rest comes from the controller.
EXPORT void bb_status_set(int remote, int battery, int imu_fault, int starting) {
  g_status.remote = remote != 0;
  g_status.battery_present = battery > 0;   // 0 none, 1 fine, 2 low, 3 empty
  g_status.battery_low = battery >= 2;
  g_status.battery_empty = battery >= 3;
  g_status.imu_fault = imu_fault != 0;
  g_status.starting = starting != 0;
}

// `count` pixels as r, g, b bytes at full brightness; `clock` (seconds) drives
// the blinking, so it keeps going while the simulation is paused.
EXPORT const uint8_t* bb_status(int count, float clock) {
  if (count > kMaxPixels) count = kMaxPixels;
  StatusInput in = statusOf(sim().controller);
  in.remote = g_status.remote;
  in.battery_present = g_status.battery_present;
  in.battery_low = g_status.battery_low;
  in.battery_empty = g_status.battery_empty;
  in.imu_fault = g_status.imu_fault;
  in.starting = g_status.starting;
  if (in.imu_fault || in.battery_empty) {   // a real robot has its motors off then
    in.motors_on = false;
    in.left = in.right = in.speed_share = 0.0f;
  }
  in.time = clock;
  Rgb pixels[kMaxPixels];
  renderStatus(in, pixels, count);
  for (int i = 0; i < count; ++i) {
    g_pixels[3 * i] = pixels[i].r;
    g_pixels[3 * i + 1] = pixels[i].g;
    g_pixels[3 * i + 2] = pixels[i].b;
  }
  return g_pixels;
}
