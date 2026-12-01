#include "storage.h"

#include <Preferences.h>

namespace storage {

namespace {

const char* kNamespace = "balance";
const char* kKey = "params";

// Values are stored with a hash of their name, so parameters can be added,
// removed or reordered in later firmware versions without mixing values up.
struct Entry {
  uint32_t name_hash;
  float value;
};

uint32_t hashName(const char* s) {
  uint32_t h = 2166136261u;  // FNV-1a
  while (*s) {
    h ^= static_cast<uint8_t>(*s++);
    h *= 16777619u;
  }
  return h;
}

const size_t kMaxEntries = 64;

}  // namespace

int load(balance::Params& params) {
  Preferences prefs;
  if (!prefs.begin(kNamespace, true)) return 0;
  Entry entries[kMaxEntries];
  const size_t bytes = prefs.getBytes(kKey, entries, sizeof(entries));
  prefs.end();

  int restored = 0;
  const size_t count = bytes / sizeof(Entry);
  for (size_t e = 0; e < count; ++e) {
    for (size_t i = 0; i < balance::paramCount(); ++i) {
      if (hashName(balance::paramField(i).name) == entries[e].name_hash) {
        if (balance::paramSet(params, i, entries[e].value)) ++restored;
        break;
      }
    }
  }
  return restored;
}

bool save(const balance::Params& params) {
  Entry entries[kMaxEntries];
  size_t count = 0;
  for (size_t i = 0; i < balance::paramCount() && count < kMaxEntries; ++i) {
    entries[count].name_hash = hashName(balance::paramField(i).name);
    entries[count].value = balance::paramGet(params, i);
    ++count;
  }
  Preferences prefs;
  if (!prefs.begin(kNamespace, false)) return false;
  const size_t written = prefs.putBytes(kKey, entries, count * sizeof(Entry));
  prefs.end();
  return written == count * sizeof(Entry);
}

void clear() {
  Preferences prefs;
  if (!prefs.begin(kNamespace, false)) return;
  prefs.remove(kKey);
  prefs.end();
}

}  // namespace storage
