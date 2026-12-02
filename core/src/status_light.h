// status_light - what the robot's status lights show.
//
// The firmware feeds the result to a strip of addressable LEDs (WS2812B and
// the like) and to the dev board's own LED; the simulator draws the same
// pixels on the robot on screen. Like the controller it is plain C++.
//
// A strip of five or more pixels, seen from behind the robot. Each pixel has
// one job and its own colours:
//
//     [left motor] [remote] [ state ... ] [battery] [right motor]
//
//   motors    off = not powered, faint white = powered and holding still,
//             cyan = turning forward, magenta = turning backward, brighter
//             with speed, red = at the top of its speed
//   remote    off = nobody connected, faint blue = a remote is connected,
//             bright blue = it is asking the robot to move
//   battery   off = no reading (running from USB), green = fine,
//             amber = getting low, blinking red = empty, motors switched off
//   state     white             starting up, keep the robot still
//             blinking red      no IMU
//             orange            motors switched off from the remote, or the
//                               battery is empty
//             violet            waiting to be stood up; brighter as the robot
//                               comes upright
//             green             balancing; turns yellow, then red, as the
//                               wheels run out of speed
//             With more than five pixels the state has several, and they
//             light up one after the other from the remote's end as a meter
//             of the same thing: how upright, how much of the top speed.
//
// Fewer than five pixels all show the state, which is what the dev board's
// single LED does.
#pragma once

#include <stdint.h>

#include "balance_core.h"

namespace balance {

struct StatusInput {
  State state = State::Idle;
  bool armed = true;
  bool starting = false;         // booting, measuring the gyro offset
  bool imu_fault = false;
  bool battery_present = false;  // false = no reading, the battery pixel stays off
  bool battery_low = false;      // warning level
  bool battery_empty = false;    // cut-off, motors are off
  bool remote = false;           // a remote is connected
  bool driving = false;          // ...and it asks the robot to move
  bool motors_on = false;        // the motor drivers are powered
  float left = 0.0f;             // -1..1, the left wheel's share of its top speed, forward positive
  float right = 0.0f;            // the same for the right wheel
  float pitch = 0.0f;            // rad
  float speed_share = 0.0f;      // 0..1 of the top speed, the faster wheel
  float time = 0.0f;             // s, any steadily running clock (for blinking)
};

struct Rgb {
  uint8_t r = 0, g = 0, b = 0;
};

// The controller's part of the input: state, armed, driving, motors, pitch.
StatusInput statusOf(const Controller& controller);

// Fills pixels[0..count). `brightness` is the highest value any colour
// channel gets (255 = everything the LEDs have).
void renderStatus(const StatusInput& in, Rgb* pixels, int count, uint8_t brightness = 255);

// Pixels a strip needs before each job gets its own.
const int kStatusFullLayout = 5;

// Wheel speed shares above which the state turns yellow and red. A motor's
// own pixel turns red at the second one.
const float kStatusSpeedAmber = 0.60f;
const float kStatusSpeedRed = 0.85f;

}  // namespace balance
