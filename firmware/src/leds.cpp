#include "leds.h"

#include <Arduino.h>

#include "config.h"

namespace leds {

namespace {

#if STRIP_PIN >= 0

static_assert(STRIP_LEDS >= 1 && STRIP_LEDS <= 144, "STRIP_LEDS must be 1 to 144");

// One RMT item per bit: 100 ns ticks, the timing every WS2812-type LED takes.
const int kBits = STRIP_LEDS * 24;
rmt_data_t g_items[kBits];
balance::Rgb g_sent[STRIP_LEDS];
uint32_t g_sent_at = 0;
bool g_ready = false;

#if ESP_ARDUINO_VERSION_MAJOR >= 3
bool stripBegin() { return rmtInit(STRIP_PIN, RMT_TX_MODE, RMT_MEM_NUM_BLOCKS_1, 10000000); }
void stripSend() { rmtWriteAsync(STRIP_PIN, g_items, kBits); }
#else
rmt_obj_t* g_rmt = nullptr;
bool stripBegin() {
  g_rmt = rmtInit(STRIP_PIN, RMT_TX_MODE, RMT_MEM_192);
  if (g_rmt == nullptr) return false;
  rmtSetTick(g_rmt, 100.0f);
  return true;
}
void stripSend() { rmtWrite(g_rmt, g_items, kBits); }
#endif

void stripShow(const balance::Rgb* pixels) {
  // Send when something changed, and once a second regardless: a strip that
  // was plugged in late, or caught a glitch, then shows the right thing.
  const uint32_t now = millis();
  if (memcmp(pixels, g_sent, sizeof(g_sent)) == 0 && now - g_sent_at < 1000) return;
  memcpy(g_sent, pixels, sizeof(g_sent));
  g_sent_at = now;

  rmt_data_t* item = g_items;
  for (int i = 0; i < STRIP_LEDS; ++i) {
    const balance::Rgb& p = pixels[i];
    const uint32_t word = STRIP_ORDER_GRB ? (p.g << 16) | (p.r << 8) | p.b
                                          : (p.r << 16) | (p.g << 8) | p.b;
    for (int bit = 23; bit >= 0; --bit, ++item) {
      const bool one = (word >> bit) & 1;
      item->level0 = 1;
      item->duration0 = one ? 8 : 4;  // 0.8 / 0.4 us high
      item->level1 = 0;
      item->duration1 = one ? 4 : 8;  // 0.4 / 0.8 us low
    }
  }
  stripSend();
}

#endif  // STRIP_PIN >= 0

}  // namespace

void begin() {
#if STRIP_PIN >= 0
  g_ready = stripBegin();
  if (!g_ready) Serial.println("LED strip: no free RMT channel, strip stays dark");
#endif
}

void show(const balance::StatusInput& status) {
#if STRIP_PIN >= 0
  if (g_ready) {
    balance::Rgb pixels[STRIP_LEDS];
    balance::renderStatus(status, pixels, STRIP_LEDS, STRIP_BRIGHTNESS);
    stripShow(pixels);
  }
#endif
#if STATUS_LED_PIN >= 0
  static uint32_t shown = 0xFFFFFFFF;
  balance::Rgb led;
  balance::renderStatus(status, &led, 1, STATUS_LED_BRIGHTNESS);
  const uint32_t colour = (static_cast<uint32_t>(led.r) << 16) | (led.g << 8) | led.b;
  if (colour != shown) {
    shown = colour;
    neopixelWrite(STATUS_LED_PIN, led.r, led.g, led.b);
  }
#endif
}

}  // namespace leds
