#include "net.h"

#include <ESPAsyncWebServer.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <WiFi.h>
#include <atomic>
#include <esp_random.h>
#include <mbedtls/md.h>

#include "balance_core.h"
#include "config.h"
#include "remote_page.h"

#if __has_include("secrets.h")
#include "secrets.h"
#endif

#ifdef WIFI_AP_PASSWORD
static_assert(sizeof(WIFI_AP_PASSWORD) - 1 >= 8 && sizeof(WIFI_AP_PASSWORD) - 1 <= 63,
              "WIFI_AP_PASSWORD must be 8 to 63 characters long");
#endif

namespace net {

namespace {

AsyncWebServer g_server(80);
AsyncWebSocket g_socket("/ws");
QueueHandle_t g_queue = nullptr;
char g_ap_name[40];

// The robot's key: the password of its access point, and what a remote that
// arrives over the home network has to prove it knows before it is listened
// to.
char g_key[64];
const char* kKeyNamespace = "balance-net";
const char* kKeyName = "key";

void makeKey(char* out, size_t length) {
  // No i, l, o, 0 or 1: the key is read off a screen and typed on a phone.
  static const char kAlphabet[] = "abcdefghjkmnpqrstuvwxyz23456789";
  const uint32_t count = sizeof(kAlphabet) - 1;
  for (size_t i = 0; i < length;) {
    const uint32_t r = esp_random() & 31;
    if (r < count) out[i++] = kAlphabet[r];  // skip values that would bias the choice
  }
  out[length] = '\0';
}

// Call with the radio on: esp_random() is only truly random then.
void loadKey(bool make_new) {
#ifdef WIFI_AP_PASSWORD
  strlcpy(g_key, WIFI_AP_PASSWORD, sizeof(g_key));
#else
  Preferences prefs;
  prefs.begin(kKeyNamespace, false);
  String stored = prefs.isKey(kKeyName) ? prefs.getString(kKeyName, "") : String();
  if (make_new || stored.length() < 8 || stored.length() >= sizeof(g_key)) {
    char fresh[11];
    makeKey(fresh, sizeof(fresh) - 1);
    prefs.putString(kKeyName, fresh);
    stored = fresh;
  }
  prefs.end();
  if (!make_new) strlcpy(g_key, stored.c_str(), sizeof(g_key));
#endif
}

// Remotes that are listened to and receive telemetry, by socket client id.
// Written by the web server task, read by the control loop.
const size_t kMaxRemotes = 8;
std::atomic<uint32_t> g_remotes[kMaxRemotes];

bool isRemote(uint32_t id) {
  for (const auto& slot : g_remotes) {
    if (slot.load() == id) return true;
  }
  return false;
}

void addRemote(uint32_t id) {
  if (isRemote(id)) return;
  for (auto& slot : g_remotes) {
    uint32_t empty = 0;
    if (slot.compare_exchange_strong(empty, id)) return;
  }
}

void removeRemote(uint32_t id) {
  for (auto& slot : g_remotes) {
    uint32_t expected = id;
    slot.compare_exchange_strong(expected, 0);
  }
}

void enqueue(const Command& cmd) {
  if (g_queue) xQueueSend(g_queue, &cmd, 0);  // dropped if the queue is full
}

void welcome(uint32_t id) {
  addRemote(id);
  // A new remote needs the current parameter values.
  Command cmd = {Command::Get, 0, 0.0f, 0.0f};
  enqueue(cmd);
}

// A phone that joined the robot's own network has already proved it knows
// the key. Both ends are checked: a computer on the home network can reach
// the access point's address through the robot, but not from an address
// inside the access point's network.
bool cameThroughAccessPoint(AsyncWebSocketClient* client) {
  const IPAddress ap = WiFi.softAPIP();
  const IPAddress mask = WiFi.softAPSubnetMask();
  const IPAddress remote = client->remoteIP();
  if (client->client()->localIP() != ap) return false;
  return (static_cast<uint32_t>(remote) & static_cast<uint32_t>(mask)) ==
         (static_cast<uint32_t>(ap) & static_cast<uint32_t>(mask));
}

// --------------------------------------------------- key on the home network
// The password itself never travels. Robot and remote both stretch it into a
// 32-byte remote key (PBKDF2-HMAC-SHA256, salted with the network name), the
// robot sends a fresh random number with every connection, and the remote
// answers with HMAC-SHA256(remote key, number). Listening in gives nothing
// that works a second time, and what the browser keeps is not the WiFi
// password.
const int kKeyRounds = 4096;
uint8_t g_remote_key[32];

void deriveRemoteKey() {
  const mbedtls_md_info_t* sha256 = mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
  mbedtls_md_context_t ctx;
  mbedtls_md_init(&ctx);
  mbedtls_md_setup(&ctx, sha256, 1);
  mbedtls_md_hmac_starts(&ctx, reinterpret_cast<const uint8_t*>(g_key), strlen(g_key));

  const uint8_t block_index[4] = {0, 0, 0, 1};
  uint8_t u[32];
  mbedtls_md_hmac_update(&ctx, reinterpret_cast<const uint8_t*>(g_ap_name), strlen(g_ap_name));
  mbedtls_md_hmac_update(&ctx, block_index, sizeof(block_index));
  mbedtls_md_hmac_finish(&ctx, u);
  memcpy(g_remote_key, u, sizeof(u));
  for (int round = 1; round < kKeyRounds; ++round) {
    mbedtls_md_hmac_reset(&ctx);
    mbedtls_md_hmac_update(&ctx, u, sizeof(u));
    mbedtls_md_hmac_finish(&ctx, u);
    for (size_t i = 0; i < sizeof(u); ++i) g_remote_key[i] ^= u[i];
  }
  mbedtls_md_free(&ctx);
}

// ------------------------------------------------------------ wrong answers
// Every wrong answer makes the address it came from wait before its next one
// is read: 1 s, then 2, 4 and so on up to 32 s, forgotten after ten quiet
// minutes. The wait belongs to the address, so somebody guessing holds up
// nobody else. When more addresses guess than the table holds, the ones that
// do not fit share the last entry: guessing stays slow however many addresses
// take part, and a remote with the right key is at worst delayed by 32 s,
// never shut out. Only the web server task touches this.
const size_t kStrikeSlots = 8;
const uint32_t kStrikeForgetMs = 10 * 60 * 1000;
const uint8_t kStrikeMax = 6;  // 1 s << 5 = 32 s
struct Strikes {
  uint32_t address;
  uint8_t count;
  uint32_t last_ms;
};
Strikes g_strikes[kStrikeSlots + 1];  // the last one is the shared entry

bool strikesLive(const Strikes& s, uint32_t now) {
  return s.count > 0 && now - s.last_ms < kStrikeForgetMs;
}

// The entry of this address; without one, a free entry (only if `create`),
// and with the table full the shared entry.
Strikes* strikesFor(uint32_t address, uint32_t now, bool create) {
  Strikes* unused = nullptr;
  for (size_t i = 0; i < kStrikeSlots; ++i) {
    Strikes& s = g_strikes[i];
    if (!strikesLive(s, now)) {
      if (!unused) unused = &s;
    } else if (s.address == address) {
      return &s;
    }
  }
  if (!unused) return &g_strikes[kStrikeSlots];
  if (!create) return nullptr;
  *unused = {address, 0, now};
  return unused;
}

// How long this address has to wait before its next answer is read. With
// `own_only`, only the wait this address earned itself, not the shared one.
uint32_t waitMs(uint32_t address, uint32_t now, bool own_only = false) {
  const Strikes* s = strikesFor(address, now, false);
  if (!s || !strikesLive(*s, now)) return 0;
  if (own_only && s == &g_strikes[kStrikeSlots]) return 0;
  const uint32_t pause = 1000u << (s->count - 1);
  const uint32_t passed = now - s->last_ms;
  return passed < pause ? pause - passed : 0;
}

void addStrike(uint32_t address, uint32_t now) {
  Strikes* s = strikesFor(address, now, true);
  if (!strikesLive(*s, now)) s->count = 0;
  if (s->count < kStrikeMax) ++s->count;
  s->last_ms = now;
}

// A right answer clears the address's own entry, never the shared one.
void clearStrikes(uint32_t address, uint32_t now) {
  Strikes* s = strikesFor(address, now, false);
  if (s && s != &g_strikes[kStrikeSlots]) s->count = 0;
}
// -------------------------------------------------------- end wrong answers

// Connections that have been sent a number and have not answered yet. Only
// the web server task touches this.
struct Challenge {
  uint32_t id;
  uint32_t ready_ms;  // an answer before this time is not read
  char number[33];    // 16 random bytes as hex
};
Challenge g_challenges[kMaxRemotes];
size_t g_next_challenge = 0;

void toHex(const uint8_t* bytes, size_t count, char* out) {
  static const char kDigits[] = "0123456789abcdef";
  for (size_t i = 0; i < count; ++i) {
    out[2 * i] = kDigits[bytes[i] >> 4];
    out[2 * i + 1] = kDigits[bytes[i] & 15];
  }
  out[2 * count] = '\0';
}

Challenge* findChallenge(uint32_t id) {
  for (auto& c : g_challenges) {
    if (c.id == id) return &c;
  }
  return nullptr;
}

void challenge(AsyncWebSocketClient* client) {
  Challenge* slot = findChallenge(0);
  if (!slot) {  // all taken by connections that never answered: reuse the oldest
    slot = &g_challenges[g_next_challenge];
    g_next_challenge = (g_next_challenge + 1) % kMaxRemotes;
  }
  uint8_t random[16];
  esp_fill_random(random, sizeof(random));
  toHex(random, sizeof(random), slot->number);
  slot->id = client->id();
  const uint32_t now = millis();
  const uint32_t wait = waitMs(static_cast<uint32_t>(client->remoteIP()), now);
  slot->ready_ms = now + wait;
  char text[176];
  snprintf(text, sizeof(text),
           "{\"t\":\"key\",\"need\":1,\"salt\":\"%s\",\"nonce\":\"%s\",\"wait\":%u}", g_ap_name,
           slot->number, static_cast<unsigned>(wait));
  client->text(text);
}

bool sameText(const char* a, const char* b) {
  const size_t la = strlen(a), lb = strlen(b);
  uint8_t diff = la == lb ? 0 : 1;
  for (size_t i = 0; i < lb; ++i) diff |= static_cast<uint8_t>(a[la ? i % la : 0] ^ b[i]);
  return diff == 0;
}

// One answer per connection. A wrong one closes it and makes the sender's
// address wait before the next (see "wrong answers" above), so guessing is
// slow even against a short password somebody chose themselves.
void checkAnswer(AsyncWebSocketClient* client, char* answer) {
  if (isRemote(client->id())) return;
  Challenge* c = findChallenge(client->id());
  if (!c) {
    client->close();
    return;
  }
  const uint32_t now = millis();
  const uint32_t address = static_cast<uint32_t>(client->remoteIP());
  // Too early is turned down unread. The address's own wait is looked at
  // again here: several connections opened at once would otherwise each get
  // a guess before the first wrong answer counted. (The shared wait is only
  // applied when the question is sent, or it could shut out a remote that has
  // waited its turn.)
  if (static_cast<int32_t>(now - c->ready_ms) < 0 || waitMs(address, now, true) > 0) {
    c->id = 0;
    client->text("{\"t\":\"key\",\"ok\":0,\"early\":1}");
    client->close();
    return;
  }
  for (size_t n = strlen(answer); n > 0 && isspace(static_cast<unsigned char>(answer[n - 1])); --n) {
    answer[n - 1] = '\0';
  }
  uint8_t mac[32];
  char expected[65];
  mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), g_remote_key, sizeof(g_remote_key),
                  reinterpret_cast<const uint8_t*>(c->number), strlen(c->number), mac);
  toHex(mac, sizeof(mac), expected);
  c->id = 0;
  if (sameText(answer, expected)) {
    clearStrikes(address, now);
    client->text("{\"t\":\"key\",\"ok\":1}");
    welcome(client->id());
    return;
  }
  addStrike(address, now);
  client->text("{\"t\":\"key\",\"ok\":0}");
  client->close();
}

// Any web page may open a WebSocket to any address, so without this check a
// page on the internet could drive a robot on its visitor's network. Such a
// request names the foreign page as its Origin, or (when the page's own name
// was pointed at the robot) asks for a Host that is not the robot.
bool isOwnHost(String host) {
  const int colon = host.lastIndexOf(':');
  if (colon > 0) host.remove(colon);
  if (host == WiFi.softAPIP().toString()) return true;
  if (WiFi.status() == WL_CONNECTED && host == WiFi.localIP().toString()) return true;
  String name = MDNS_NAME ".local";
  name.toLowerCase();
  return host == name;
}

bool acceptSocket(AsyncWebServerRequest* request) {
  String host = request->host();
  host.toLowerCase();
  if (!isOwnHost(host)) return false;
  if (request->hasHeader("Origin")) {
    String origin = request->getHeader("Origin")->value();
    origin.toLowerCase();
    if (origin != "http://" + host) return false;
  }
  return true;
}

void onSocketEvent(AsyncWebSocket*, AsyncWebSocketClient* client, AwsEventType type, void* arg,
                   uint8_t* data, size_t len) {
  if (type == WS_EVT_CONNECT) {
    if (cameThroughAccessPoint(client)) welcome(client->id());
    else challenge(client);
    return;
  }
  if (type == WS_EVT_DISCONNECT) {
    removeRemote(client->id());
    if (Challenge* c = findChallenge(client->id())) c->id = 0;
    return;
  }
  if (type != WS_EVT_DATA) return;
  const AwsFrameInfo* info = static_cast<const AwsFrameInfo*>(arg);
  // Every message of the protocol fits in one short text frame.
  if (!info->final || info->index != 0 || info->len != len || info->opcode != WS_TEXT) return;
  char text[96];
  if (len >= sizeof(text)) return;
  memcpy(text, data, len);
  text[len] = '\0';
  if (strncmp(text, "key,", 4) == 0) {
    checkAnswer(client, text + 4);
    return;
  }
  if (!isRemote(client->id())) return;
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
  loadKey(false);
  deriveRemoteKey();
  WiFi.softAP(g_ap_name, g_key);

#ifdef WIFI_STA_SSID
  WiFi.setSleep(false);  // lower latency
  WiFi.begin(WIFI_STA_SSID, WIFI_STA_PASSWORD);
#endif

  if (MDNS.begin(MDNS_NAME)) MDNS.addService("http", "tcp", 80);

  g_socket.handleHandshake(acceptSocket);
  g_socket.onEvent(onSocketEvent);
  g_server.addHandler(&g_socket);
  g_server.on("/", HTTP_GET, sendPage);
  // Phones probe odd URLs when they join an access point; send them home.
  g_server.onNotFound([](AsyncWebServerRequest* request) { request->redirect("/"); });
  g_server.begin();
}

bool poll(Command& out) { return g_queue && xQueueReceive(g_queue, &out, 0) == pdTRUE; }

void broadcast(const char* text) {
  for (const auto& slot : g_remotes) {
    const uint32_t id = slot.load();
    if (id != 0) g_socket.text(id, text);
  }
}

void tick() { g_socket.cleanupClients(4); }

int clientCount() {
  int count = 0;
  for (const auto& slot : g_remotes) count += slot.load() != 0 ? 1 : 0;
  return count;
}

const char* accessPointName() { return g_ap_name; }

const char* key() { return g_key; }

bool newKey() {
#ifdef WIFI_AP_PASSWORD
  return false;
#else
  loadKey(true);
  return true;
#endif
}

}  // namespace net
