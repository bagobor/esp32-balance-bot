// Optional settings that must not end up in git. Copy this file to secrets.h
// (same folder), keep the lines you need and flash again. Without secrets.h
// the robot runs its own access point with a password it made up itself,
// which is all you need to drive it.
//
// secrets.h is ignored by git.
#pragma once

// Home WiFi: the robot joins it as well, so your phone keeps its internet
// connection. Remotes that arrive this way are asked for the robot's key.
#define WIFI_STA_SSID "your-network-name"
#define WIFI_STA_PASSWORD "your-network-password"

// Your own password for the robot's access point, 8 to 63 characters. It is
// also the key asked for on the home network.
// #define WIFI_AP_PASSWORD "choose-your-own"
