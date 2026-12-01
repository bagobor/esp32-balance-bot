// WiFi access point, the embedded remote-control page and its WebSocket.
//
// The web server runs in its own task, so nothing here touches the controller
// directly: incoming messages are parsed into Commands and queued for the
// control loop to pick up.
#pragma once

#include <Arduino.h>

namespace net {

struct Command {
  enum Type : uint8_t { Drive, Arm, Set, Save, Defaults, Get, Calibrate };
  Type type;
  int16_t index;  // parameter index for Set
  float a;        // Drive: throttle, Arm: 0/1, Set: value
  float b;        // Drive: steer
};

void begin();

// Parses one line of the text protocol (docs/protocol.md). Also used by the
// serial console. Modifies `text`.
bool parse(char* text, Command& out);

// Next queued command from the remote, if any.
bool poll(Command& out);

// Send a text message to every connected remote.
void broadcast(const char* text);

// Housekeeping, call a few times per second.
void tick();

int clientCount();
const char* accessPointName();

}  // namespace net
