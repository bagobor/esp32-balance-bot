#!/bin/sh
# Builds the controller + physics model into simulator/balance_core.wasm.
# Needs Emscripten (emcc) on the PATH. The result is committed, so you only
# need to run this after changing anything under core/.
set -eu
cd "$(dirname "$0")/.."
emcc -O2 -std=c++17 -fno-exceptions -fno-rtti \
  -I src -I sim \
  src/balance_core.cpp src/status_light.cpp sim/plant.cpp wasm/api.cpp \
  --no-entry -sSTANDALONE_WASM=1 -sALLOW_MEMORY_GROWTH=0 \
  -o ../simulator/balance_core.wasm
ls -l ../simulator/balance_core.wasm
