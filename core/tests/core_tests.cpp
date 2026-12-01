// Host tests for the balance controller, run against the physics model.
// No test framework: each CHECK prints on failure and the process exit code
// is the number of failed checks.
#include <initializer_list>
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "plant.h"

using namespace balance;

static int g_failed = 0;
static int g_checks = 0;

#define CHECK(cond)                                                    \
  do {                                                                 \
    ++g_checks;                                                        \
    if (!(cond)) {                                                     \
      ++g_failed;                                                      \
      printf("  FAIL %s:%d  %s\n", __FILE__, __LINE__, #cond);         \
    }                                                                  \
  } while (0)

static const float kDeg = 57.29578f;

// Stand the robot up and let it settle.
static void settle(Sim& sim) {
  sim.reset(0.0f);
  sim.advance(2.0f);
}

static void drive(Sim& sim, float throttle, float steer, float seconds) {
  for (float t = 0.0f; t < seconds; t += 0.05f) {
    sim.controller.command(throttle, steer);
    sim.advance(0.05f);
  }
}

static void test_params() {
  printf("params\n");
  Params p;
  const int kp = paramFind("kp_angle");
  CHECK(kp >= 0);
  CHECK(paramFind("no_such_param") == -1);
  CHECK(paramSet(p, static_cast<size_t>(kp), 750.0f));
  CHECK(p.kp_angle == 750.0f);
  CHECK(paramGet(p, static_cast<size_t>(kp)) == 750.0f);
  // Out-of-range values are clamped, garbage is rejected.
  CHECK(paramSet(p, static_cast<size_t>(kp), 1e9f));
  CHECK(p.kp_angle == paramField(static_cast<size_t>(kp)).max);
  CHECK(!paramSet(p, static_cast<size_t>(kp), NAN));
  CHECK(!paramSet(p, paramCount(), 1.0f));
  // Every default lies inside its own range.
  const Params defaults;
  for (size_t i = 0; i < paramCount(); ++i) {
    const float v = paramGet(defaults, i);
    CHECK(v >= paramField(i).min && v <= paramField(i).max);
  }
}

static void test_filter() {
  printf("attitude filter\n");
  // A stationary robot leaning 10 degrees, with a biased gyro.
  AttitudeFilter f;
  ImuSample s;
  const float pitch = 10.0f / kDeg;
  s.accel_fwd = -sinf(pitch);
  s.accel_up = cosf(pitch);
  s.gyro_pitch = 0.02f;
  for (int i = 0; i < 200 * 60; ++i) f.update(s, 0.005f, 0.8f, 0.05f);
  CHECK(fabsf(f.pitch() - pitch) * kDeg < 0.2f);
  CHECK(fabsf(f.gyroBias() - 0.02f) < 0.004f);

  // The first sample initialises the estimate straight from the accelerometer.
  AttitudeFilter g;
  g.update(s, 0.005f, 0.8f, 0.05f);
  CHECK(fabsf(g.pitch() - pitch) < 1e-4f);

  // Readings far from 1 g are ignored: the gyro alone drives the estimate.
  AttitudeFilter h;
  ImuSample level;
  h.update(level, 0.005f, 0.8f, 0.0f);
  ImuSample shaken;
  shaken.accel_fwd = 2.0f;
  shaken.accel_up = 2.0f;
  shaken.gyro_pitch = 0.1f;
  for (int i = 0; i < 200; ++i) h.update(shaken, 0.005f, 0.8f, 0.0f);
  CHECK(fabsf(h.pitch() - 0.1f) < 0.005f);
}

static void test_stays_idle_until_upright() {
  printf("idle until upright\n");
  Sim sim;
  sim.reset(1.2f);  // lying down
  sim.advance(2.0f);
  CHECK(sim.controller.state() == State::Idle);
  CHECK(sim.plant.state.wheel_left_rate == 0.0f || fabsf(sim.plant.state.wheel_left_rate) < 0.5f);
}

static void test_balances() {
  printf("balances\n");
  Sim sim;
  settle(sim);
  CHECK(sim.controller.state() == State::Balancing);
  sim.advance(8.0f);
  CHECK(sim.controller.state() == State::Balancing);
  CHECK(fabsf(sim.plant.state.pitch) * kDeg < 1.5f);
  CHECK(fabsf(sim.plant.state.x) < 0.05f);
  CHECK(fabsf(sim.plant.groundSpeed()) < 0.05f);
  CHECK(!sim.plant.state.stalled);
}

static void test_recovers_from_tilt() {
  printf("recovers from tilt\n");
  Sim sim;
  sim.reset(0.09f);
  sim.controller.params.start_hold = 0.0f;
  sim.advance(4.0f);
  CHECK(sim.controller.state() == State::Balancing);
  CHECK(fabsf(sim.plant.state.pitch) * kDeg < 2.0f);
}

static void test_recovers_from_push() {
  printf("recovers from push\n");
  for (float force : {3.0f, -3.0f}) {
    Sim sim;
    settle(sim);
    sim.plant.push(force, 0.1f);
    sim.advance(6.0f);
    CHECK(sim.controller.state() == State::Balancing);
    CHECK(fabsf(sim.plant.state.pitch) * kDeg < 2.0f);
    // The speed integral acts as a position spring: it comes back.
    CHECK(fabsf(sim.plant.state.x) < 0.08f);
  }
}

static void test_drives() {
  printf("drives forward and stops\n");
  Sim sim;
  settle(sim);
  const float target = sim.controller.params.max_speed;
  drive(sim, 1.0f, 0.0f, 3.0f);
  CHECK(sim.controller.state() == State::Balancing);
  CHECK(fabsf(sim.plant.groundSpeed() - target) < 0.15f * target);
  CHECK(sim.plant.state.x > 1.0f);
  CHECK(fabsf(sim.plant.state.yaw) < 0.01f);
  drive(sim, 0.0f, 0.0f, 4.0f);
  CHECK(sim.controller.state() == State::Balancing);
  CHECK(fabsf(sim.plant.groundSpeed()) < 0.05f);

  // And the same in reverse.
  settle(sim);
  drive(sim, -1.0f, 0.0f, 3.0f);
  CHECK(fabsf(sim.plant.groundSpeed() + target) < 0.15f * target);
  CHECK(sim.plant.state.x < -1.0f);
}

static void test_steers() {
  printf("steers\n");
  Sim sim;
  settle(sim);
  drive(sim, 0.0f, 1.0f, 2.0f);  // steer right = clockwise = negative yaw
  CHECK(sim.controller.state() == State::Balancing);
  CHECK(sim.plant.state.yaw < -3.0f);
  const float yaw_rate = sim.plant.imu().gyro_yaw;
  CHECK(fabsf(yaw_rate + sim.controller.params.max_yaw_rate) < 0.3f);
  // Spinning on the spot should not make it wander off.
  CHECK(hypotf(sim.plant.state.x, sim.plant.state.y) < 0.10f);
}

static void test_command_timeout() {
  printf("command timeout\n");
  Sim sim;
  settle(sim);
  drive(sim, 1.0f, 0.0f, 2.0f);
  CHECK(sim.plant.groundSpeed() > 0.3f);
  // The remote goes silent: no more command() calls.
  sim.advance(4.0f);
  CHECK(!sim.controller.commandFresh());
  CHECK(sim.controller.state() == State::Balancing);
  CHECK(fabsf(sim.plant.groundSpeed()) < 0.05f);
  CHECK(sim.controller.speedTarget() == 0.0f);
}

static void test_fall_and_disarm() {
  printf("fall detection and disarm\n");
  Sim sim;
  settle(sim);
  sim.plant.push(25.0f, 0.2f);  // far too hard to catch
  sim.advance(3.0f);
  CHECK(sim.controller.state() == State::Idle);
  CHECK(fabsf(sim.plant.state.pitch) > 1.0f);

  // Disarming cuts the motors at once, and it does not restart by itself.
  settle(sim);
  sim.controller.setArmed(false);
  const Output out = sim.controller.update(sim.plant.imu(), 0.005f);
  CHECK(!out.enable);
  CHECK(out.left == 0.0f && out.right == 0.0f);
  sim.reset(0.0f);
  sim.controller.setArmed(false);
  // Hold it upright by hand (no gravity torque in this window) - still idle.
  for (int i = 0; i < 400; ++i) {
    ImuSample level;
    CHECK(!sim.controller.update(level, 0.005f).enable);
  }
}

static void test_robustness() {
  printf("robust to build variations\n");
  struct Variation {
    const char* name;
    void (*apply)(Sim&);
  };
  const Variation variations[] = {
      {"noisy, biased IMU",
       [](Sim& s) {
         s.plant.params.gyro_bias = 0.03f;
         s.plant.params.gyro_noise = 0.01f;
         s.plant.params.accel_noise = 0.02f;
       }},
      {"heavy, tall body",
       [](Sim& s) {
         s.plant.params.body_mass = 1.5f;
         s.plant.params.com_height = 0.07f;
         s.plant.params.body_inertia = 0.005f;
       }},
      {"light, low body",
       [](Sim& s) {
         s.plant.params.body_mass = 0.85f;
         s.plant.params.com_height = 0.022f;
       }},
      {"100 Hz control loop", [](Sim& s) { s.loop_hz = 100.0f; }},
      {"weak motors", [](Sim& s) { s.plant.params.motor_torque = 0.12f; }},
  };
  for (const Variation& v : variations) {
    Sim sim;
    sim.reset(0.0f);
    v.apply(sim);
    sim.advance(2.0f);
    drive(sim, 1.0f, 0.3f, 2.5f);
    drive(sim, 0.0f, 0.0f, 3.0f);
    sim.plant.push(2.0f, 0.1f);
    sim.advance(4.0f);
    const bool ok = sim.controller.state() == State::Balancing &&
                    fabsf(sim.plant.state.pitch) * kDeg < 3.0f && !sim.plant.state.stalled;
    if (!ok) printf("  variation failed: %s\n", v.name);
    CHECK(ok);
  }
}

static void test_stall_model() {
  printf("motor stall model\n");
  // With hopelessly weak motors a hard shove must lose sync, and the body
  // must then fall rather than be held up by a motor that cannot do it.
  Sim sim;
  settle(sim);
  sim.plant.params.motor_torque = 0.02f;
  sim.plant.push(4.0f, 0.1f);
  bool stalled = false;
  for (int i = 0; i < 300; ++i) {
    sim.advance(0.01f);
    stalled = stalled || sim.plant.state.stalled;
  }
  CHECK(stalled);
  CHECK(sim.controller.state() == State::Idle);
}

int main() {
  test_params();
  test_filter();
  test_stays_idle_until_upright();
  test_balances();
  test_recovers_from_tilt();
  test_recovers_from_push();
  test_drives();
  test_steers();
  test_command_timeout();
  test_fall_and_disarm();
  test_robustness();
  test_stall_model();
  printf("%d checks, %d failed\n", g_checks, g_failed);
  return g_failed;
}
