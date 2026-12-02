// Host tests for the balance controller, run against the physics model.
// No test framework: each CHECK prints on failure and the process exit code
// is the number of failed checks.
#include <initializer_list>
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "plant.h"
#include "status_light.h"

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

static bool same(const Rgb& a, const Rgb& b) { return a.r == b.r && a.g == b.g && a.b == b.b; }
static bool dark(const Rgb& p) { return p.r == 0 && p.g == 0 && p.b == 0; }
static int lightOf(const Rgb& p) { return p.r + p.g + p.b; }

static bool violet(const Rgb& p) { return p.b > p.r && p.r > 0 && p.g == 0; }
static bool cyan(const Rgb& p) { return p.r == 0 && p.g > p.b && p.b > 0; }
static bool magenta(const Rgb& p) { return p.g == 0 && p.r > p.b && p.b > 0; }

static void test_status_light() {
  printf("status light\n");
  // Five pixels: left motor, remote, state, battery, right motor.
  const int n = 5;
  Rgb px[n];

  // Waiting, lying down: violet state, everything else dark.
  StatusInput in;
  in.pitch = 1.5707963f;
  renderStatus(in, px, n);
  CHECK(dark(px[0]) && dark(px[1]) && dark(px[3]) && dark(px[4]));
  CHECK(violet(px[2]));
  const int lying = lightOf(px[2]);
  // Standing it up makes the state brighter.
  in.pitch = 0.7853982f;
  renderStatus(in, px, n);
  CHECK(violet(px[2]) && lightOf(px[2]) > lying);
  in.pitch = 0.0f;
  renderStatus(in, px, n);
  CHECK(px[2].b == 255 && violet(px[2]));

  // Balancing: green, then yellow and red as the wheels run out of speed.
  in.state = State::Balancing;
  in.motors_on = true;
  renderStatus(in, px, n);
  CHECK(px[2].g > 0 && px[2].r == 0 && px[2].b == 0);
  in.speed_share = 0.7f;
  renderStatus(in, px, n);
  CHECK(px[2].r > 100 && px[2].g > 100 && px[2].b == 0);
  in.speed_share = 0.95f;
  renderStatus(in, px, n);
  CHECK(px[2].r > 200 && px[2].g < 30);
  in.speed_share = 0.0f;

  // The motors: faint white holding still, cyan forward, magenta backward,
  // brighter with speed, red at the top; each wheel has its own pixel.
  renderStatus(in, px, n);
  CHECK(same(px[0], px[4]) && px[0].r == px[0].g && px[0].g == px[0].b && px[0].r > 0 && px[0].r < 64);
  in.left = 0.2f;
  in.right = -0.2f;
  renderStatus(in, px, n);
  CHECK(cyan(px[0]) && magenta(px[4]));
  const int slow = lightOf(px[0]);
  in.left = in.right = 0.6f;
  renderStatus(in, px, n);
  CHECK(cyan(px[0]) && same(px[0], px[4]) && lightOf(px[0]) > slow);
  in.left = -0.9f;
  renderStatus(in, px, n);
  CHECK(px[0].r == 255 && px[0].g == 0 && px[0].b == 0 && cyan(px[4]));
  in.motors_on = false;
  renderStatus(in, px, n);
  CHECK(dark(px[0]) && dark(px[4]));
  in.left = in.right = 0.0f;

  // Remote and battery have a pixel each.
  in.remote = true;
  in.battery_present = true;
  renderStatus(in, px, n);
  CHECK(px[1].b > 0 && px[1].r == 0 && px[1].b > px[1].g);
  CHECK(px[3].g > 0 && px[3].r == 0);
  const int listening = lightOf(px[1]);
  in.driving = true;
  renderStatus(in, px, n);
  CHECK(px[1].b == 255 && lightOf(px[1]) > listening);
  in.battery_low = true;
  renderStatus(in, px, n);
  CHECK(px[3].r > 0 && px[3].g > 0);
  in.battery_empty = true;
  in.armed = false;
  in.state = State::Idle;
  in.time = 0.1f;
  renderStatus(in, px, n);
  CHECK(px[3].r == 255 && px[3].g == 0);
  CHECK(px[2].r > px[2].g && px[2].g > 0 && px[2].b == 0);  // orange: stopped
  in.time = 0.3f;
  renderStatus(in, px, n);
  CHECK(dark(px[3]));

  // No IMU: the state blinks red twice a second.
  in = StatusInput();
  in.imu_fault = true;
  in.time = 0.1f;
  renderStatus(in, px, n);
  CHECK(px[2].r == 255 && px[2].g == 0 && px[2].b == 0);
  in.time = 0.3f;
  renderStatus(in, px, n);
  CHECK(dark(px[2]));

  // Starting up: every pixel the same dim white.
  in = StatusInput();
  in.starting = true;
  in.remote = true;
  in.motors_on = true;
  in.left = 0.5f;
  renderStatus(in, px, n);
  for (int i = 0; i < n; ++i) CHECK(same(px[i], px[0]) && px[i].r == px[i].b && px[i].r > 0 && px[i].r < 128);

  // A longer strip: the state's pixels are a meter that fills from the
  // remote's end.
  const int m = 8;
  Rgb bar[m];
  in = StatusInput();
  in.pitch = 0.7853982f;
  renderStatus(in, bar, m);
  CHECK(dark(bar[0]) && dark(bar[1]) && dark(bar[m - 2]) && dark(bar[m - 1]));
  for (int i = 2; i < m - 2; ++i) CHECK(violet(bar[i]));
  CHECK(lightOf(bar[2]) > lightOf(bar[m - 3]) && lightOf(bar[3]) > lightOf(bar[4]));
  in.state = State::Balancing;
  in.motors_on = true;
  in.pitch = 0.0f;
  renderStatus(in, bar, m);
  const int calm = lightOf(bar[2]);
  in.speed_share = in.left = in.right = 0.5f;
  renderStatus(in, bar, m);
  CHECK(bar[2].g == 255 && bar[3].g == 255 && lightOf(bar[4]) == calm && lightOf(bar[5]) == calm);
  CHECK(cyan(bar[0]) && cyan(bar[m - 1]));

  // The brightness limit holds for every pattern, and zero means dark.
  for (int pattern = 0; pattern < 128; ++pattern) {
    StatusInput any;
    any.starting = pattern & 1;
    any.imu_fault = pattern & 2;
    any.armed = !(pattern & 4);
    any.state = pattern & 8 ? State::Balancing : State::Idle;
    any.battery_empty = pattern & 16;
    any.remote = any.battery_present = any.driving = pattern & 32;
    any.motors_on = pattern & 64;
    any.left = 0.5f;
    any.right = -0.9f;
    any.speed_share = 0.9f;
    renderStatus(any, px, n, 40);
    for (int i = 0; i < n; ++i) CHECK(px[i].r <= 40 && px[i].g <= 40 && px[i].b <= 40);
    renderStatus(any, px, n, 0);
    for (int i = 0; i < n; ++i) CHECK(dark(px[i]));
  }

  // One light (the dev board's LED): the state colour alone.
  Rgb one[1];
  in = StatusInput();
  renderStatus(in, one, 1);
  CHECK(violet(one[0]));
  Rgb four[4];
  renderStatus(in, four, 4);   // too short for the full layout: all the state
  for (int i = 0; i < 4; ++i) CHECK(same(four[i], one[0]));
  in.state = State::Balancing;
  renderStatus(in, one, 1);
  CHECK(one[0].g > 0 && one[0].r == 0 && one[0].b == 0);
  in.armed = false;
  renderStatus(in, one, 1);
  CHECK(one[0].r > one[0].g && one[0].g > 0);
  in.battery_empty = true;
  in.time = 0.1f;
  renderStatus(in, one, 1);
  CHECK(one[0].r == 255 && one[0].g == 0);
  renderStatus(in, one, 0);   // no pixels: nothing written, no crash

  // The controller's part of the input.
  Sim sim;
  settle(sim);
  StatusInput live = statusOf(sim.controller);
  CHECK(live.state == State::Balancing && live.armed);
  CHECK(live.speed_share < 0.1f && fabsf(live.pitch) < 0.05f);
  CHECK(live.motors_on && !live.driving);
  drive(sim, 1.0f, 0.0f, 2.0f);
  live = statusOf(sim.controller);
  CHECK(live.speed_share > 0.2f && live.speed_share <= 1.0f);
  CHECK(live.driving && live.left > 0.2f && live.right > 0.2f);
  drive(sim, 0.0f, 0.0f, 3.0f);
  drive(sim, 0.0f, 1.0f, 1.0f);   // turning right on the spot: the left wheel leads
  live = statusOf(sim.controller);
  CHECK(live.left > 0.02f && live.right < -0.02f);
  sim.controller.setArmed(false);
  sim.advance(0.05f);
  live = statusOf(sim.controller);
  CHECK(!live.armed && !live.motors_on && live.left == 0.0f && live.right == 0.0f);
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
  test_status_light();
  printf("%d checks, %d failed\n", g_checks, g_failed);
  return g_failed;
}
