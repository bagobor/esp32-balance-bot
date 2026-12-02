#include "status_light.h"

#include <math.h>

namespace balance {

namespace {

struct Colour {
  float r, g, b;
};

const Colour kOff = {0.0f, 0.0f, 0.0f};
const Colour kWhite = {1.0f, 1.0f, 1.0f};
const Colour kRed = {1.0f, 0.0f, 0.0f};
const Colour kOrange = {1.0f, 0.35f, 0.0f};
const Colour kAmber = {1.0f, 0.75f, 0.0f};
const Colour kGreen = {0.0f, 1.0f, 0.0f};
const Colour kCyan = {0.0f, 1.0f, 0.7f};
const Colour kBlue = {0.0f, 0.1f, 1.0f};
const Colour kViolet = {0.6f, 0.0f, 1.0f};
const Colour kMagenta = {1.0f, 0.0f, 0.6f};

const float kDim = 0.22f;      // the part of the strip the meter has not reached
const float kFaint = 0.12f;    // a motor that is powered and holding still
const float kStill = 0.02f;    // share of the top speed below which a wheel counts as still
const float kHalfTurn = 1.5707963f;

float clamp01(float v) { return v < 0.0f ? 0.0f : v > 1.0f ? 1.0f : v; }

bool blinkOn(float time) { return fmodf(time, 0.5f) < 0.25f; }  // twice a second

Rgb scaled(const Colour& c, float level, uint8_t brightness) {
  const float k = clamp01(level) * brightness;
  Rgb out;
  out.r = static_cast<uint8_t>(lroundf(c.r * k));
  out.g = static_cast<uint8_t>(lroundf(c.g * k));
  out.b = static_cast<uint8_t>(lroundf(c.b * k));
  return out;
}

// The colour of the state and, for the states that have one, the meter.
struct Look {
  Colour colour = kOff;
  bool blinks = false;   // a fault: full brightness, on and off
  float meter = 0.0f;    // 0..1, share of the pixels lit fully
  Colour meter_colour = kOff;
};

Look lookOf(const StatusInput& in) {
  Look look;
  if (in.starting) {
    look.colour = kWhite;
  } else if (in.imu_fault) {
    look.colour = kRed;
    look.blinks = true;
  } else if (!in.armed || in.battery_empty) {
    look.colour = kOrange;
  } else if (in.state == State::Balancing) {
    look.colour = kGreen;
    look.meter = clamp01(in.speed_share);
    look.meter_colour = in.speed_share >= kStatusSpeedRed     ? kRed
                        : in.speed_share >= kStatusSpeedAmber ? kAmber
                                                              : kGreen;
  } else {
    look.colour = kViolet;
    look.meter = clamp01(1.0f - fabsf(in.pitch) / kHalfTurn);
    look.meter_colour = kViolet;
  }
  return look;
}

// One motor: which way it turns is the colour, how fast is the brightness.
Rgb motorPixel(bool on, float share, uint8_t brightness) {
  const float speed = fabsf(share);
  if (!on) return Rgb();
  if (speed < kStill) return scaled(kWhite, kFaint, brightness);
  if (speed >= kStatusSpeedRed) return scaled(kRed, 1.0f, brightness);
  return scaled(share > 0.0f ? kCyan : kMagenta, 0.25f + 0.75f * speed / kStatusSpeedRed, brightness);
}

}  // namespace

StatusInput statusOf(const Controller& controller) {
  StatusInput in;
  in.state = controller.state();
  in.armed = controller.armed();
  in.driving = controller.driving();
  in.pitch = controller.pitch();
  const Output& out = controller.output();
  const float top = controller.params.max_wheel_speed;
  in.motors_on = out.enable;
  if (top > 0.0f && out.enable) {
    in.left = out.left / top;
    in.right = out.right / top;
  }
  in.speed_share = clamp01(fmaxf(fabsf(in.left), fabsf(in.right)));
  return in;
}

void renderStatus(const StatusInput& in, Rgb* pixels, int count, uint8_t brightness) {
  if (count <= 0) return;
  const Look look = lookOf(in);

  if (count < kStatusFullLayout) {
    // One light: the state alone. An empty battery has no pixel of its own
    // here, so it blinks red like a missing IMU.
    const bool empty = in.battery_empty && !in.starting && !in.imu_fault;
    const bool lit = !(look.blinks || empty) || blinkOn(in.time);
    const Rgb one = scaled(empty ? kRed : look.colour, lit ? (in.starting ? kDim : 1.0f) : 0.0f, brightness);
    for (int i = 0; i < count; ++i) pixels[i] = one;
    return;
  }

  if (in.starting) {
    for (int i = 0; i < count; ++i) pixels[i] = scaled(kWhite, kDim, brightness);
    return;
  }

  const int span = count - 4;
  const float level = look.blinks ? (blinkOn(in.time) ? 1.0f : 0.0f) : kDim;
  for (int i = 0; i < span; ++i) {
    // Pixel i is lit by the part of the meter that reaches into it.
    const float lit = clamp01(look.meter * span - i);
    Rgb base = scaled(look.colour, level, brightness);
    const Rgb full = scaled(look.meter_colour, 1.0f, brightness);
    base.r = static_cast<uint8_t>(lroundf(base.r + (full.r - base.r) * lit));
    base.g = static_cast<uint8_t>(lroundf(base.g + (full.g - base.g) * lit));
    base.b = static_cast<uint8_t>(lroundf(base.b + (full.b - base.b) * lit));
    pixels[2 + i] = base;
  }

  pixels[0] = motorPixel(in.motors_on, in.left, brightness);
  pixels[count - 1] = motorPixel(in.motors_on, in.right, brightness);
  pixels[1] = in.remote ? scaled(kBlue, in.driving ? 1.0f : 0.3f, brightness) : Rgb();
  Rgb battery;
  if (in.battery_empty) {
    battery = scaled(kRed, blinkOn(in.time) ? 1.0f : 0.0f, brightness);
  } else if (in.battery_low) {
    battery = scaled(kAmber, 0.6f, brightness);
  } else if (in.battery_present) {
    battery = scaled(kGreen, 0.4f, brightness);
  }
  pixels[count - 2] = battery;
}

}  // namespace balance
