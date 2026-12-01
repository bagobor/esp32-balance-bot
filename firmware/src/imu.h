// Minimal MPU6050 driver (also works with the register-compatible MPU6500 /
// MPU9250): raw accelerometer and gyro at 1 kHz with the 44 Hz low-pass filter.
#pragma once

#include <Arduino.h>
#include <Wire.h>

#include "balance_core.h"

class Imu {
 public:
  // Returns false if no sensor answers on the bus.
  bool begin(TwoWire& wire, uint8_t address);

  // Measure the gyro offset. The robot must be still (any position is fine).
  // Returns false if it was moving; the previous offset is then kept.
  bool calibrateGyro();

  // Read one sample, rotated into the robot frame (see IMU_AXIS_* in config.h).
  bool read(balance::ImuSample& out);

  uint8_t whoAmI() const { return who_am_i_; }

 private:
  bool readRaw(float accel[3], float gyro[3]);
  bool writeRegister(uint8_t reg, uint8_t value);

  TwoWire* wire_ = nullptr;
  uint8_t address_ = 0x68;
  uint8_t who_am_i_ = 0;
  float gyro_offset_[3] = {0, 0, 0};
  float forward_[3] = {1, 0, 0};
  float up_[3] = {0, 0, 1};
  float left_[3] = {0, 1, 0};
};
