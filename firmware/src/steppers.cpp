#include "steppers.h"

#include "config.h"
#include "soc/gpio_struct.h"

namespace steppers {

namespace {

const uint32_t kTickHz = 40000;
const int32_t kMaxStepRate = 18000;  // below kTickHz / 2, so pulses never merge
const float kStepsPerRad = (MOTOR_STEPS_PER_REV * MICROSTEPS) / (2.0f * PI);

static_assert(PIN_STEP_LEFT < 32 && PIN_DIR_LEFT < 32 && PIN_STEP_RIGHT < 32 && PIN_DIR_RIGHT < 32,
              "step and direction pins must be GPIO 0-31");

struct Motor {
  uint32_t step_mask;
  uint32_t dir_mask;
  bool invert;
  volatile int32_t rate;      // steps/s, signed; written by the control loop
  uint32_t phase;
  bool forward;
  volatile int32_t position;  // steps, signed
};

Motor g_motors[2] = {
    {1u << PIN_STEP_LEFT, 1u << PIN_DIR_LEFT, INVERT_LEFT_MOTOR, 0, 0, true, 0},
    {1u << PIN_STEP_RIGHT, 1u << PIN_DIR_RIGHT, INVERT_RIGHT_MOTOR, 0, 0, true, 0},
};

hw_timer_t* g_timer = nullptr;

void IRAM_ATTR setDirection(Motor& m, bool forward) {
  m.forward = forward;
  if (forward != m.invert) {
    GPIO.out_w1ts = m.dir_mask;
  } else {
    GPIO.out_w1tc = m.dir_mask;
  }
}

void IRAM_ATTR onTick() {
  // End the pulses started on the previous tick (25 us wide - every common
  // driver needs only a couple of microseconds).
  GPIO.out_w1tc = g_motors[0].step_mask | g_motors[1].step_mask;

  for (Motor& m : g_motors) {
    const int32_t rate = m.rate;
    if (rate == 0) continue;
    const bool forward = rate > 0;
    if (forward != m.forward) {
      // Change direction now and step from the next tick on, which gives the
      // driver its direction set-up time.
      setDirection(m, forward);
      continue;
    }
    m.phase += static_cast<uint32_t>(forward ? rate : -rate);
    if (m.phase >= kTickHz) {
      m.phase -= kTickHz;
      GPIO.out_w1ts = m.step_mask;
      m.position += forward ? 1 : -1;
    }
  }
}

int32_t toStepRate(float rad_per_s) {
  const float rate = rad_per_s * kStepsPerRad;
  if (rate > kMaxStepRate) return kMaxStepRate;
  if (rate < -kMaxStepRate) return -kMaxStepRate;
  return static_cast<int32_t>(lroundf(rate));
}

}  // namespace

void begin() {
  pinMode(PIN_MOTOR_ENABLE, OUTPUT);
  digitalWrite(PIN_MOTOR_ENABLE, HIGH);  // drivers off
  for (Motor& m : g_motors) {
    for (int pin = 0; pin < 32; ++pin) {
      if ((m.step_mask | m.dir_mask) & (1u << pin)) {
        pinMode(pin, OUTPUT);
        digitalWrite(pin, LOW);
      }
    }
    setDirection(m, true);
  }

#if ESP_ARDUINO_VERSION_MAJOR >= 3
  g_timer = timerBegin(1000000);
  timerAttachInterrupt(g_timer, &onTick);
  timerAlarm(g_timer, 1000000 / kTickHz, true, 0);
#else
  g_timer = timerBegin(0, 80, true);  // 80 MHz / 80 = 1 MHz
  timerAttachInterrupt(g_timer, &onTick, true);
  timerAlarmWrite(g_timer, 1000000 / kTickHz, true);
  timerAlarmEnable(g_timer);
#endif
}

void enable(bool on) { digitalWrite(PIN_MOTOR_ENABLE, on ? LOW : HIGH); }

void setSpeed(float left, float right) {
  g_motors[0].rate = toStepRate(left);
  g_motors[1].rate = toStepRate(right);
}

float meanAngle() {
  return 0.5f * (g_motors[0].position + g_motors[1].position) / kStepsPerRad;
}

float differenceAngle() { return (g_motors[1].position - g_motors[0].position) / kStepsPerRad; }

float maxSpeed() { return kMaxStepRate / kStepsPerRad; }

}  // namespace steppers
