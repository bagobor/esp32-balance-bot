// Step pulse generation for the two stepper drivers.
//
// A hardware timer interrupt runs at 40 kHz. Each motor has a phase
// accumulator that is advanced by the wanted step rate every tick and emits a
// step pulse when it overflows, so any rate from zero up to 18 kHz comes out
// evenly spaced with at most 25 us of jitter - no per-motor timers needed.
#pragma once

#include <Arduino.h>

namespace steppers {

void begin();

// Energise or release both motors.
void enable(bool on);

// Wheel speeds in rad/s, positive = robot drives forward.
void setSpeed(float left, float right);

// Distance travelled since power-up in wheel radians (mean of both wheels),
// and the difference right minus left.
float meanAngle();
float differenceAngle();

// Highest wheel speed the pulse generator can produce, rad/s.
float maxSpeed();

}  // namespace steppers
