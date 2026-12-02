// The status lights: the dev board's own RGB LED and a strip of addressable
// LEDs. What they show is worked out by status_light in ../core, the same
// code the simulator draws its lights with.
#pragma once

#include "status_light.h"

namespace leds {

void begin();

// Call regularly (STATUS_HZ). Returns at once; the strip is fed by the RMT
// peripheral in the background.
void show(const balance::StatusInput& status);

}  // namespace leds
