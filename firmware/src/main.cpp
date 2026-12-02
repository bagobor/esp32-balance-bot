// Balance bot firmware.
//
// The control law itself lives in ../core (balance_core), shared with the
// simulator. This file is the glue: read the IMU, run the controller at
// CONTROL_HZ, hand the wheel speeds to the step generator, and service the
// remote, the battery monitor and the serial console in between.
#include <Arduino.h>
#include <Wire.h>
#include <WiFi.h>

#include "balance_core.h"
#include "config.h"
#include "imu.h"
#include "leds.h"
#include "net.h"
#include "steppers.h"
#include "storage.h"

namespace {

enum Fault : uint8_t {
  kFaultImu = 1,          // IMU missing or not answering
  kFaultBatteryLow = 2,   // below the cut-off, motors disabled
  kFaultBatteryWarn = 4,  // getting low
};

balance::Controller g_controller;
Imu g_imu;
balance::ImuSample g_sample;
uint8_t g_faults = 0;
int g_imu_misses = 0;
float g_battery = 0.0f;  // volts, 0 = no reading
uint32_t g_battery_low_since = 0;
float g_loop_hz = CONTROL_HZ;

const float kRadToDeg = 180.0f / PI;

// ---------------------------------------------------------- status lights

// `starting`: the robot is busy measuring the gyro offset and must be left
// still (nothing else is known yet when this runs from setup()).
void showStatus(bool starting = false) {
  balance::StatusInput in = balance::statusOf(g_controller);
  in.starting = starting;
  in.imu_fault = g_faults & kFaultImu;
  in.battery_present = g_battery > 0.0f;
  in.battery_low = g_faults & kFaultBatteryWarn;
  in.battery_empty = g_faults & kFaultBatteryLow;
  in.remote = !starting && net::clientCount() > 0;
  in.time = (millis() % 60000u) * 0.001f;
  leds::show(in);
}

// ----------------------------------------------------------------- remote

void sendParam(size_t index) {
  const balance::Field<balance::Params>& f = balance::paramField(index);
  char text[128];
  snprintf(text, sizeof(text), "{\"t\":\"par\",\"n\":\"%s\",\"v\":%.5g,\"lo\":%.5g,\"hi\":%.5g}", f.name,
           balance::paramGet(g_controller.params, index), f.min, f.max);
  net::broadcast(text);
}

void sendAllParams() {
  for (size_t i = 0; i < balance::paramCount(); ++i) sendParam(i);
}

void sendMessage(const char* message) {
  char text[128];
  snprintf(text, sizeof(text), "{\"t\":\"msg\",\"text\":\"%s\"}", message);
  net::broadcast(text);
  Serial.println(message);
}

void sendTelemetry() {
  const float r = g_controller.params.wheel_radius;
  char text[256];
  snprintf(text, sizeof(text),
           "{\"t\":\"tel\",\"st\":%d,\"arm\":%d,\"flt\":%d,\"pitch\":%.2f,\"tgt\":%.2f,"
           "\"spd\":%.3f,\"spt\":%.3f,\"dist\":%.3f,\"bat\":%.2f,\"hz\":%.0f}",
           static_cast<int>(g_controller.state()), g_controller.armed() ? 1 : 0, g_faults,
           g_controller.pitch() * kRadToDeg, g_controller.targetPitch() * kRadToDeg,
           g_controller.speed(), g_controller.speedTarget(), steppers::meanAngle() * r, g_battery,
           g_loop_hz);
  net::broadcast(text);
}

// The step generator has a hard upper rate; keep the controller inside it.
void limitWheelSpeed() {
  const float limit = steppers::maxSpeed() * 0.95f;
  if (g_controller.params.max_wheel_speed > limit) g_controller.params.max_wheel_speed = limit;
}

void motorsOff() {
  steppers::setSpeed(0.0f, 0.0f);
  steppers::enable(false);
}

bool calibrateGyro() {
  if (g_controller.state() != balance::State::Idle) {
    sendMessage("Calibration needs the robot idle and lying still");
    return false;
  }
  motorsOff();
  showStatus(true);
  const bool ok = g_imu.calibrateGyro();
  sendMessage(ok ? "Gyro calibrated" : "Gyro calibration failed: keep the robot still");
  return ok;
}

// Spin both wheels forward for two seconds - an assembly check for wiring and
// the INVERT_*_MOTOR flags. Only runs while the robot is not balancing.
void motorTest() {
  if (g_controller.state() != balance::State::Idle) {
    Serial.println("Motor test needs the robot idle (lay it down first)");
    return;
  }
  const bool was_armed = g_controller.armed();
  g_controller.setArmed(false);
  Serial.println("Motor test: both wheels should turn FORWARD, one turn per second");
  steppers::enable(true);
  steppers::setSpeed(2.0f * PI, 2.0f * PI);
  delay(2000);
  motorsOff();
  g_controller.setArmed(was_armed);
  Serial.println("Motor test done");
}

void handleCommand(const net::Command& cmd) {
  switch (cmd.type) {
    case net::Command::Drive:
      g_controller.command(cmd.a, cmd.b);
      break;
    case net::Command::Arm:
      if (cmd.a != 0.0f && (g_faults & (kFaultImu | kFaultBatteryLow))) {
        sendMessage(g_faults & kFaultImu ? "Cannot start: no IMU" : "Cannot start: battery low");
      } else {
        g_controller.setArmed(cmd.a != 0.0f);
      }
      break;
    case net::Command::Set:
      balance::paramSet(g_controller.params, static_cast<size_t>(cmd.index), cmd.a);
      limitWheelSpeed();
      sendParam(static_cast<size_t>(cmd.index));
      break;
    case net::Command::Save:
      sendMessage(storage::save(g_controller.params) ? "Settings saved" : "Saving failed");
      break;
    case net::Command::Defaults:
      g_controller.params = balance::Params();
      limitWheelSpeed();
      storage::clear();
      sendAllParams();
      sendMessage("Defaults restored");
      break;
    case net::Command::Get:
      sendAllParams();
      break;
    case net::Command::Calibrate:
      calibrateGyro();
      break;
  }
}

// ---------------------------------------------------------------- console

void printStatus() {
  Serial.printf("state %s, %s, faults 0x%02X\n", balance::stateName(g_controller.state()),
                g_controller.armed() ? "armed" : "disarmed", g_faults);
  Serial.printf("pitch %.2f deg, gyro bias %.4f rad/s\n", g_controller.pitch() * kRadToDeg,
                g_controller.filter().gyroBias());
  Serial.printf("imu  fwd %.3f g  up %.3f g  pitch rate %.3f rad/s  yaw rate %.3f rad/s\n",
                g_sample.accel_fwd, g_sample.accel_up, g_sample.gyro_pitch, g_sample.gyro_yaw);
  Serial.printf("battery %.2f V, loop %.0f Hz, remotes connected %d\n", g_battery, g_loop_hz,
                net::clientCount());
  Serial.printf("WiFi \"%s\"  password %s  http://%s\n", net::accessPointName(), net::key(),
                WiFi.softAPIP().toString().c_str());
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("home network  http://%s  http://%s.local  (asks for the password above)\n",
                  WiFi.localIP().toString().c_str(), MDNS_NAME);
  }
}

void printHelp() {
  Serial.println("Commands:");
  Serial.println("  status            show state, IMU readings, battery");
  Serial.println("  test              spin both wheels forward for 2 s (robot must be idle)");
  Serial.println("  cal               re-measure the gyro offset (keep the robot still)");
  Serial.println("  arm 1 | arm 0     allow / stop balancing");
  Serial.println("  get               list tuning parameters");
  Serial.println("  set <name> <v>    change a parameter");
  Serial.println("  save | defaults   store parameters in flash / restore defaults");
  Serial.println("  newkey            make up a new WiFi password (used after a restart)");
}

void handleConsoleLine(char* line) {
  char copy[64];
  strlcpy(copy, line, sizeof(copy));
  if (strcmp(line, "help") == 0 || strcmp(line, "?") == 0) {
    printHelp();
  } else if (strcmp(line, "status") == 0) {
    printStatus();
  } else if (strcmp(line, "test") == 0) {
    motorTest();
  } else if (strcmp(line, "newkey") == 0) {
    if (net::newKey()) Serial.println("New WiFi password stored. Restart the robot, then type status to see it.");
    else Serial.println("The WiFi password is set by WIFI_AP_PASSWORD in secrets.h.");
  } else if (strcmp(line, "get") == 0) {
    for (size_t i = 0; i < balance::paramCount(); ++i) {
      Serial.printf("  %-18s %g\n", balance::paramField(i).name,
                    balance::paramGet(g_controller.params, i));
    }
  } else {
    net::Command cmd;
    if (net::parse(copy, cmd)) {
      handleCommand(cmd);
      Serial.println("ok");
    } else if (line[0] != '\0') {
      Serial.println("? (type help)");
    }
  }
}

void pollConsole() {
  static char line[64];
  static size_t length = 0;
  while (Serial.available() > 0) {
    const char c = static_cast<char>(Serial.read());
    if (c == '\n' || c == '\r') {
      line[length] = '\0';
      if (length > 0) handleConsoleLine(line);
      length = 0;
    } else if (length + 1 < sizeof(line)) {
      line[length++] = c;
    }
  }
}

// ---------------------------------------------------------------- battery

void readBattery() {
#if PIN_BATTERY >= 0
  const float volts = analogReadMilliVolts(PIN_BATTERY) * 0.001f * BATTERY_DIVIDER;
  if (volts < BATTERY_CELLS * BATTERY_PRESENT_PER_CELL) {
    // No battery on the divider (e.g. running from USB on the bench).
    g_battery = 0.0f;
    g_faults &= ~(kFaultBatteryWarn | kFaultBatteryLow);
    g_battery_low_since = 0;
    return;
  }
  g_battery = g_battery == 0.0f ? volts : g_battery + 0.1f * (volts - g_battery);

  if (g_battery < BATTERY_CELLS * BATTERY_WARN_PER_CELL) {
    g_faults |= kFaultBatteryWarn;
  } else {
    g_faults &= ~kFaultBatteryWarn;
  }

  // The motors pull the voltage down briefly, so require three seconds below
  // the cut-off before acting. The cut-off latches until the next power-up.
  if (g_battery < BATTERY_CELLS * BATTERY_CUTOFF_PER_CELL) {
    if (g_battery_low_since == 0) g_battery_low_since = millis() | 1;
    if (millis() - g_battery_low_since > 3000 && !(g_faults & kFaultBatteryLow)) {
      g_faults |= kFaultBatteryLow;
      g_controller.setArmed(false);
      sendMessage("Battery empty - motors off. Recharge now.");
    }
  } else {
    g_battery_low_since = 0;
  }
#endif
}

// ----------------------------------------------------------- control step

void controlStep(float dt) {
  balance::ImuSample sample;
  if (g_imu.read(sample)) {
    g_sample = sample;
    g_imu_misses = 0;
  } else if (++g_imu_misses > CONTROL_HZ / 20) {
    // 50 ms without the IMU: stop rather than balance blind. A single
    // missed read just reuses the previous sample.
    if (!(g_faults & kFaultImu)) {
      g_faults |= kFaultImu;
      g_controller.setArmed(false);
      sendMessage("IMU stopped answering - motors off");
    }
  }

  const balance::Output out = g_controller.update(g_sample, dt);
  if (out.enable) {
    steppers::setSpeed(out.left, out.right);
    steppers::enable(true);
  } else {
    motorsOff();
  }
}

}  // namespace

void setup() {
  Serial.begin(115200);
  steppers::begin();
  leds::begin();
  showStatus(true);
  delay(300);
  Serial.println();
  Serial.println("Balance bot starting");

  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, 400000);
  Wire.setTimeOut(20);
  if (g_imu.begin(Wire, IMU_I2C_ADDRESS)) {
    Serial.printf("IMU found (WHO_AM_I 0x%02X), calibrating gyro - keep the robot still\n",
                  g_imu.whoAmI());
    bool calibrated = false;
    for (int attempt = 0; attempt < 5 && !calibrated; ++attempt) calibrated = g_imu.calibrateGyro();
    Serial.println(calibrated ? "Gyro calibrated"
                              : "Robot was moving: starting without a gyro offset");
  } else {
    g_faults |= kFaultImu;
    Serial.println("IMU NOT FOUND - check SDA/SCL wiring and IMU_I2C_ADDRESS");
  }

  const int restored = storage::load(g_controller.params);
  Serial.printf("%d saved settings loaded\n", restored);
  limitWheelSpeed();
  g_controller.reset();
  if (g_faults & kFaultImu) g_controller.setArmed(false);

#if PIN_BATTERY >= 0
  analogSetPinAttenuation(PIN_BATTERY, ADC_11db);
#endif

  net::begin();
  printStatus();
  Serial.println("Type help for commands");
}

void loop() {
  const uint32_t period = 1000000UL / CONTROL_HZ;
  static uint32_t next_tick = micros();
  static uint32_t last_tick = micros() - period;
  static uint32_t tick_count = 0;

  const uint32_t now = micros();
  if (static_cast<int32_t>(now - next_tick) >= 0) {
    float dt = (now - last_tick) * 1e-6f;
    last_tick = now;
    dt = constrain(dt, 0.5e-6f * period, 4.0e-6f * period);
    next_tick += period;
    // Fell far behind (flash write, long calibration): do not try to catch up.
    if (static_cast<int32_t>(now - next_tick) > static_cast<int32_t>(4 * period)) {
      next_tick = now + period;
    }
    g_loop_hz += 0.02f * (1.0f / dt - g_loop_hz);

    controlStep(dt);
    ++tick_count;

    if (tick_count % (CONTROL_HZ / TELEMETRY_HZ) == 0) {
      readBattery();
      sendTelemetry();
    }
    if (tick_count % (CONTROL_HZ / STATUS_HZ) == 0) showStatus();
    if (tick_count % CONTROL_HZ == 0) net::tick();
    return;
  }

  net::Command cmd;
  while (net::poll(cmd)) handleCommand(cmd);
  pollConsole();

  // Let other tasks run while there is time before the next control step.
  if (static_cast<int32_t>(next_tick - micros()) > 1500) delay(1);
}
