#include "net.h"

#include <ESPAsyncWebServer.h>
#include <ESPmDNS.h>
#include <WiFi.h>

#include "balance_core.h"
#include "config.h"
#include "remote_page.h"

#if __has_include("secrets.h")
#include "secrets.h"
#endif

namespace net {

namespace {

AsyncWebServer g_server(80);
AsyncWebSocket g_socket("/ws");
QueueHandle_t g_queue = nullptr;
char g_ap_name[40];

void enqueue(const Command& cmd) {
  if (g_queue) xQueueSend(g_queue, &cmd, 0);  // dropped if the queue is full
}

void onSocketEvent(AsyncWebSocket*, AsyncWebSocketClient* client, AwsEventType type, void* arg,
                   uint8_t* data, size_t len) {
  if (type == WS_EVT_CONNECT) {
    // A new remote needs the current parameter values.
    Command cmd = {Command::Get, 0, 0.0f, 0.0f};
    enqueue(cmd);
    return;
  }
  if (type != WS_EVT_DATA) return;
  const AwsFrameInfo* info = static_cast<const AwsFrameInfo*>(arg);
  // Every message of the protocol fits in one short text frame.
  if (!info->final || info->index != 0 || info->len != len || info->opcode != WS_TEXT) return;
  char text[64];
  if (len >= sizeof(text)) return;
  memcpy(text, data, len);
  text[len] = '\0';
  Command cmd;
  if (parse(text, cmd)) enqueue(cmd);
}

void sendPage(AsyncWebServerRequest* request) {
  AsyncWebServerResponse* response =
      request->beginResponse(200, "text/html", kRemotePage, kRemotePageSize);
  response->addHeader("Content-Encoding", "gzip");
  response->addHeader("Cache-Control", "no-cache");
  request->send(response);
}

}  // namespace

bool parse(char* text, Command& out) {
  char* rest = nullptr;
  const char* verb = strtok_r(text, ", \t\r\n", &rest);
  if (!verb) return false;
  const char* arg1 = strtok_r(nullptr, ", \t\r\n", &rest);
  const char* arg2 = strtok_r(nullptr, ", \t\r\n", &rest);
  out.index = 0;
  out.a = 0.0f;
  out.b = 0.0f;

  if (strcmp(verb, "d") == 0) {
    if (!arg1 || !arg2) return false;
    out.type = Command::Drive;
    out.a = strtof(arg1, nullptr);
    out.b = strtof(arg2, nullptr);
    return true;
  }
  if (strcmp(verb, "arm") == 0) {
    if (!arg1) return false;
    out.type = Command::Arm;
    out.a = atoi(arg1) != 0 ? 1.0f : 0.0f;
    return true;
  }
  if (strcmp(verb, "set") == 0) {
    if (!arg1 || !arg2) return false;
    const int index = balance::paramFind(arg1);
    if (index < 0) return false;
    out.type = Command::Set;
    out.index = static_cast<int16_t>(index);
    out.a = strtof(arg2, nullptr);
    return true;
  }
  if (strcmp(verb, "save") == 0) {
    out.type = Command::Save;
    return true;
  }
  if (strcmp(verb, "defaults") == 0) {
    out.type = Command::Defaults;
    return true;
  }
  if (strcmp(verb, "get") == 0) {
    out.type = Command::Get;
    return true;
  }
  if (strcmp(verb, "cal") == 0) {
    out.type = Command::Calibrate;
    return true;
  }
  return false;
}

void begin() {
  g_queue = xQueueCreate(32, sizeof(Command));

#ifdef WIFI_STA_SSID
  WiFi.mode(WIFI_AP_STA);
#else
  WiFi.mode(WIFI_AP);
#endif

  uint8_t mac[6];
  WiFi.softAPmacAddress(mac);
  snprintf(g_ap_name, sizeof(g_ap_name), "%s-%02X%02X", WIFI_AP_NAME, mac[4], mac[5]);
  WiFi.softAP(g_ap_name, WIFI_AP_PASSWORD);

#ifdef WIFI_STA_SSID
  WiFi.setSleep(false);  // lower latency
  WiFi.begin(WIFI_STA_SSID, WIFI_STA_PASSWORD);
#endif

  if (MDNS.begin(MDNS_NAME)) MDNS.addService("http", "tcp", 80);

  g_socket.onEvent(onSocketEvent);
  g_server.addHandler(&g_socket);
  g_server.on("/", HTTP_GET, sendPage);
  // Phones probe odd URLs when they join an access point; send them home.
  g_server.onNotFound([](AsyncWebServerRequest* request) { request->redirect("/"); });
  g_server.begin();
}

bool poll(Command& out) { return g_queue && xQueueReceive(g_queue, &out, 0) == pdTRUE; }

void broadcast(const char* text) {
  if (g_socket.count() > 0) g_socket.textAll(text);
}

void tick() { g_socket.cleanupClients(4); }

int clientCount() { return static_cast<int>(g_socket.count()); }

const char* accessPointName() { return g_ap_name; }

}  // namespace net
