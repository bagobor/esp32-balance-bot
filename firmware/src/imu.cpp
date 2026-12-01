#include "imu.h"

#include "config.h"

namespace {

const uint8_t kRegSampleRateDiv = 0x19;
const uint8_t kRegConfig = 0x1A;
const uint8_t kRegGyroConfig = 0x1B;
const uint8_t kRegAccelConfig = 0x1C;
const uint8_t kRegAccelOut = 0x3B;
const uint8_t kRegPowerMgmt1 = 0x6B;
const uint8_t kRegWhoAmI = 0x75;

const float kAccelScale = 1.0f / 8192.0f;                    // +/-4 g range -> g
const float kGyroScale = (1.0f / 65.5f) * (PI / 180.0f);     // +/-500 dps range -> rad/s

// Turn a signed axis number (1 = X, 2 = Y, 3 = Z) into a unit vector.
void axisVector(int axis, float out[3]) {
  out[0] = out[1] = out[2] = 0.0f;
  const int index = abs(axis) - 1;
  if (index >= 0 && index < 3) out[index] = axis > 0 ? 1.0f : -1.0f;
}

float dot(const float a[3], const float b[3]) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }

}  // namespace

bool Imu::writeRegister(uint8_t reg, uint8_t value) {
  wire_->beginTransmission(address_);
  wire_->write(reg);
  wire_->write(value);
  return wire_->endTransmission() == 0;
}

bool Imu::begin(TwoWire& wire, uint8_t address) {
  wire_ = &wire;
  address_ = address;

  axisVector(IMU_AXIS_FORWARD, forward_);
  axisVector(IMU_AXIS_UP, up_);
  // left = up x forward. Rotation about "left" is pitch, positive when the
  // robot tips forward.
  left_[0] = up_[1] * forward_[2] - up_[2] * forward_[1];
  left_[1] = up_[2] * forward_[0] - up_[0] * forward_[2];
  left_[2] = up_[0] * forward_[1] - up_[1] * forward_[0];

  wire_->beginTransmission(address_);
  wire_->write(kRegWhoAmI);
  if (wire_->endTransmission(false) != 0) return false;
  if (wire_->requestFrom(address_, static_cast<uint8_t>(1)) != 1) return false;
  who_am_i_ = wire_->read();

  bool ok = writeRegister(kRegPowerMgmt1, 0x80);  // reset
  delay(100);
  ok = writeRegister(kRegPowerMgmt1, 0x01) && ok;  // wake, clock from the X gyro
  delay(10);
  ok = writeRegister(kRegSampleRateDiv, 0x00) && ok;
  ok = writeRegister(kRegConfig, 0x03) && ok;       // 44 Hz low-pass
  ok = writeRegister(kRegGyroConfig, 0x08) && ok;   // +/-500 deg/s
  ok = writeRegister(kRegAccelConfig, 0x08) && ok;  // +/-4 g
  delay(50);
  return ok;
}

bool Imu::readRaw(float accel[3], float gyro[3]) {
  wire_->beginTransmission(address_);
  wire_->write(kRegAccelOut);
  if (wire_->endTransmission(false) != 0) return false;
  if (wire_->requestFrom(address_, static_cast<uint8_t>(14)) != 14) return false;
  int16_t raw[7];
  for (int i = 0; i < 7; ++i) {
    const uint8_t hi = wire_->read();
    const uint8_t lo = wire_->read();
    raw[i] = static_cast<int16_t>((hi << 8) | lo);
  }
  // raw[3] is the temperature.
  for (int i = 0; i < 3; ++i) {
    accel[i] = raw[i] * kAccelScale;
    gyro[i] = raw[4 + i] * kGyroScale;
  }
  return true;
}

bool Imu::calibrateGyro() {
  const int kSamples = 400;
  float sum[3] = {0, 0, 0};
  float lo[3] = {1e9f, 1e9f, 1e9f};
  float hi[3] = {-1e9f, -1e9f, -1e9f};
  for (int n = 0; n < kSamples; ++n) {
    float accel[3], gyro[3];
    if (!readRaw(accel, gyro)) return false;
    for (int i = 0; i < 3; ++i) {
      sum[i] += gyro[i];
      lo[i] = min(lo[i], gyro[i]);
      hi[i] = max(hi[i], gyro[i]);
    }
    delay(2);
  }
  // A robot that is being handled shows a far larger spread than sensor noise.
  for (int i = 0; i < 3; ++i) {
    if (hi[i] - lo[i] > 0.05f) return false;
  }
  for (int i = 0; i < 3; ++i) gyro_offset_[i] = sum[i] / kSamples;
  return true;
}

bool Imu::read(balance::ImuSample& out) {
  float accel[3], gyro[3];
  if (!readRaw(accel, gyro)) return false;
  for (int i = 0; i < 3; ++i) gyro[i] -= gyro_offset_[i];
  out.accel_fwd = dot(accel, forward_);
  out.accel_up = dot(accel, up_);
  out.gyro_pitch = dot(gyro, left_);
  out.gyro_yaw = dot(gyro, up_);
  return true;
}
