// Tuning parameters in flash (NVS), so they survive a power cycle.
#pragma once

#include "balance_core.h"

namespace storage {

// Loads saved parameters over the defaults in `params`. Returns how many
// values were restored (0 on a fresh board).
int load(balance::Params& params);
bool save(const balance::Params& params);
void clear();

}  // namespace storage
