// Runs a scenario in the simulator and prints a CSV time series.
//
//   trace [scenario] [name=value ...]
//
// Scenarios: tilt (start 4.6 degrees off), drive (full throttle for 3 s, then
// stop), push (shove at t = 2 s), spin (full steering). Any controller or
// plant parameter can be overridden by name, e.g. `trace drive kp_speed=0.5`.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "plant.h"

using namespace balance;

int main(int argc, char** argv) {
  const char* scenario = argc > 1 ? argv[1] : "tilt";
  Sim sim;
  sim.reset(strcmp(scenario, "tilt") == 0 ? 0.08f : 0.0f);
  if (strcmp(scenario, "tilt") == 0) sim.controller.params.start_hold = 0.0f;

  for (int i = 2; i < argc; ++i) {
    char name[64];
    float value = 0.0f;
    if (sscanf(argv[i], "%63[^=]=%f", name, &value) != 2) {
      fprintf(stderr, "bad override: %s\n", argv[i]);
      return 2;
    }
    const int ci = paramFind(name);
    if (ci >= 0) {
      paramSet(sim.controller.params, static_cast<size_t>(ci), value);
      continue;
    }
    bool found = false;
    for (size_t pi = 0; pi < plantParamCount(); ++pi) {
      if (strcmp(plantParamField(pi).name, name) == 0) {
        plantParamSet(sim.plant.params, pi, value);
        found = true;
      }
    }
    if (strcmp(name, "loop_hz") == 0) {
      sim.loop_hz = value;
      found = true;
    }
    if (!found) {
      fprintf(stderr, "unknown parameter: %s\n", name);
      return 2;
    }
  }

  printf("t,pitch_deg,est_deg,target_deg,speed,speed_target,x,yaw_deg,wheel,stalled,torque,state\n");
  const float step = 0.02f;
  bool pushed = false;
  for (float t = 0.0f; t < 10.0f; t += step) {
    float throttle = 0.0f, steer = 0.0f;
    if (strcmp(scenario, "drive") == 0 && t > 1.5f && t < 4.5f) throttle = 1.0f;
    if (strcmp(scenario, "spin") == 0 && t > 1.5f && t < 4.5f) steer = 1.0f;
    if (strcmp(scenario, "push") == 0 && t > 2.0f && !pushed) {
      sim.plant.push(3.0f, 0.1f);
      pushed = true;
    }
    sim.controller.command(throttle, steer);
    sim.advance(step);
    const PlantState& st = sim.plant.state;
    printf("%.2f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.1f,%.2f,%d,%.2f,%s\n", t + step,
           st.pitch * 57.29578f, sim.controller.pitch() * 57.29578f,
           sim.controller.targetPitch() * 57.29578f, sim.plant.groundSpeed(),
           sim.controller.speedTarget(), st.x, st.yaw * 57.29578f, sim.controller.wheelSpeed(),
           st.stalled ? 1 : 0, st.torque_fraction, stateName(sim.controller.state()));
    sim.plant.state.torque_fraction = 0.0f;
  }
  return 0;
}
