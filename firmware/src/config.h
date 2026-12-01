// Hardware configuration. Everything you might need to change to match your
// build is in this file; tuning values (gains, speeds) are changed at run time
// from the remote and stored in flash.
#pragma once

#include <Arduino.h>

// ----------------------------------------------------------------- pins
// Step and direction pins must be GPIO 0-31 (they are written from an
// interrupt through the fast GPIO register).
#define PIN_STEP_LEFT 4
#define PIN_DIR_LEFT 5
#define PIN_STEP_RIGHT 6
#define PIN_DIR_RIGHT 7
#define PIN_MOTOR_ENABLE 15     // EN of both drivers, active low
#define PIN_I2C_SDA 8
#define PIN_I2C_SCL 9
#define PIN_BATTERY 1           // ADC, through the voltage divider; -1 = not fitted

// ----------------------------------------------------------------- motors
#define MOTOR_STEPS_PER_REV 200 // 1.8 degree motors
#define MICROSTEPS 16           // must match the jumpers on the drivers
// The two motors face opposite ways, so one of them has to run "backwards".
// If a wheel turns the wrong way in the `test` console command, flip its flag.
#define INVERT_LEFT_MOTOR false
#define INVERT_RIGHT_MOTOR true

// ----------------------------------------------------------------- IMU
// How the MPU6050 board is mounted: which of its axes points forward and
// which points up. 1 = X, 2 = Y, 3 = Z, negative = the opposite direction.
// Default: board lying flat, component side up, X arrow pointing forward.
#define IMU_AXIS_FORWARD 1
#define IMU_AXIS_UP 3
#define IMU_I2C_ADDRESS 0x68    // 0x69 if AD0 is pulled high

// ----------------------------------------------------------------- battery
// Divider from the battery to PIN_BATTERY: 100k on top, 22k to ground.
#define BATTERY_DIVIDER ((100.0f + 22.0f) / 22.0f)
#define BATTERY_CELLS 3
#define BATTERY_WARN_PER_CELL 3.5f    // volts, remote shows a warning
#define BATTERY_CUTOFF_PER_CELL 3.3f  // volts, motors are switched off

// ----------------------------------------------------------------- WiFi
// The robot opens its own access point. The name gets the last four hex
// digits of the chip's MAC address appended, e.g. "BalanceBot-3FA2".
// Its password is made up by each robot on its first start and shown by the
// serial console's "status" command. To choose your own, define
// WIFI_AP_PASSWORD in include/secrets.h.
#define WIFI_AP_NAME "BalanceBot"
#define MDNS_NAME "balancebot"  // http://balancebot.local

// ----------------------------------------------------------------- timing
#define CONTROL_HZ 200
#define TELEMETRY_HZ 10

// ----------------------------------------------------------------- status LED
// The dev board's RGB LED: GPIO 48 on ESP32-S3-DevKitC-1 v1.0, 38 on v1.1.
// -1 = no LED.
#define STATUS_LED_PIN 48
