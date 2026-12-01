// WiFi access point, the embedded remote-control page and its WebSocket.
//
// Who may drive: anyone who joined the robot's own network (they know its
// password), and anyone on the home network who proves they know that same
// password, without sending it. Web pages from elsewhere are turned away
// (docs/protocol.md).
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

// Send a text message to every remote that is allowed to drive.
void broadcast(const char* text);

// Housekeeping, call a few times per second.
void tick();

int clientCount();
const char* accessPointName();

// The access point's password, which is also the key asked for on the home
// network. Made up by the robot on its first start unless WIFI_AP_PASSWORD is
// defined in secrets.h.
const char* key();

// Makes up a new key and stores it; it takes effect at the next restart.
// False when the key is fixed by WIFI_AP_PASSWORD.
bool newKey();

}  // namespace net
