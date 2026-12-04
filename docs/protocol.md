# Remote protocol

The remote talks to the robot over one WebSocket at `ws://<robot>/ws`. The
page the robot serves at `/` is one client; anything else that can open a
WebSocket (a script, a phone app, a game controller bridge) can drive the
robot the same way. Several clients may be connected at once.

Messages are short text frames.

## Who is let in

- Open the socket at the robot's IP address or its `.local` name. The robot
  refuses (HTTP 401) a request whose `Host` is anything else, and a request
  from a browser page that the robot did not serve itself (its `Origin`
  must match the `Host`). Programs that are not browsers send no `Origin`
  and are not affected.
- A client on the robot's own WiFi network is listened to at once.
- A client that comes in over the home network has to prove it knows the
  password of the robot's WiFi network, without sending it. Until it has,
  the robot ignores its commands and sends it no telemetry.

### The key exchange

The robot opens with a fresh random number for this connection:

```json
{"t":"key","need":1,"salt":"BalanceBot-3FA2","nonce":"00112233445566778899aabbccddeeff","wait":0}
```

`wait` is how many milliseconds the robot will let pass before it reads an
answer on this connection. It is 0 unless a wrong answer came from your
address a moment ago.

The client computes

```
remote key = PBKDF2-HMAC-SHA256(password, salt, 4096 rounds, 32 bytes)
answer     = HMAC-SHA256(remote key, nonce)      the nonce as the 32 characters received
```

and sends `key,<answer as 64 hex digits>`. The robot replies
`{"t":"key","ok":1}` and from then on behaves as described below, or
`{"t":"key","ok":0}` and closes the connection; connect again for another
try. The remote key depends only on the password and the robot's name, so a
client can keep it instead of the password.

Each wrong answer makes the robot wait longer before it reads the next one
from the same address: 1 s, 2 s, 4 s and so on up to 32 s, forgotten after
ten minutes without a wrong answer or after a right one. An answer sent
before `wait` has passed, or while the address is waiting because of a
wrong answer on another connection, is not read; the robot replies
`{"t":"key","ok":0,"early":1}` and closes the connection. Other addresses
are not held up. Only when more than eight addresses are answering wrongly
do the rest share one wait, and a client with the right key is then delayed
by at most 32 s.

In Python:

```python
import hashlib, hmac
remote_key = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 4096)
answer = hmac.new(remote_key, nonce.encode(), 'sha256').hexdigest()
```

With password `k7m2xq9dab` and the message above, the answer is
`a700e24d276c2eb7c0a53284b1716511e07c3ddbe6cabb504f62151737cf0870`.

## Client to robot

Comma-separated, one command per frame.

| Message | Meaning |
|---|---|
| `d,<throttle>,<steer>` | Drive. Both values from −1 to 1. Throttle 1 is `max_speed` forward, steer 1 is `max_yaw_rate` to the right. Send it several times a second while driving: after `cmd_timeout` (0.5 s) without one the robot stops and holds its place. The stock remote sends 20 per second. |
| `arm,1` / `arm,0` | Allow balancing / switch the motors off. `arm,0` works at any time and is what the Stop button sends. |
| `set,<name>,<value>` | Change a tuning parameter. The value is clamped to the parameter's range, and the robot answers with a `par` message holding the value it now uses. |
| `get` | Ask for all parameters (one `par` message each). |
| `save` | Store the current parameters in flash so they survive a restart. |
| `defaults` | Go back to the built-in parameters and erase the ones saved in flash. It cannot be undone. |
| `cal` | Measure the gyro offset again. The robot must be lying still with the motors off. |

Example, from the browser console of the remote page (`http://192.168.4.1`)
on a computer connected to the robot's WiFi:

```js
const ws = new WebSocket('ws://192.168.4.1/ws');
ws.onmessage = (e) => console.log(e.data);
ws.onopen = () => setInterval(() => ws.send('d,0.3,0'), 100);  // creep forward
```

No robot yet? `python3 tools/serve.py` offers the same socket at
`ws://localhost:8730/ws`, with the [simulator](simulator.md#drive-it-with-the-remote)
on the other end. It asks for no key, `save` and `cal` only answer with a
message, and it adds one message of its own, `{"t":"sim","on":1}`, which
says whether a simulator page is open.

## Robot to client

JSON, one object per frame. `t` tells the kind.

### Telemetry, ten times a second

```json
{"t":"tel","st":1,"arm":1,"flt":0,"pitch":-1.42,"tgt":-0.80,"spd":0.212,"spt":0.250,"dist":3.41,"bat":11.62,"hz":200}
```

| Field | Meaning |
|---|---|
| `st` | 0 idle (motors off, waiting to be stood up), 1 balancing |
| `arm` | 1 if balancing is allowed, 0 after Stop |
| `flt` | fault bits: 1 IMU not answering, 2 battery empty (motors disabled), 4 battery low (warning) |
| `pitch` | tilt in degrees, positive = leaning forward |
| `tgt` | tilt the controller is aiming for, degrees |
| `spd` | speed in m/s, from the wheel steps |
| `spt` | speed being asked for, m/s, after the acceleration limit |
| `dist` | distance travelled since power-on, m |
| `bat` | battery voltage, 0 if no divider is fitted or no battery is connected |
| `hz` | measured rate of the control loop |

### Parameter

```json
{"t":"par","n":"kp_angle","v":600,"lo":0,"hi":3000}
```

Sent for every parameter when a client connects, after `get` and
`defaults`, and for the one parameter after each `set`. `lo` and `hi` are
the allowed range.

### Message for the person driving

```json
{"t":"msg","text":"Battery empty - motors off. Recharge now."}
```

## Parameters

Names and ranges live in one table in
[`core/src/balance_core.cpp`](../core/src/balance_core.cpp), the defaults
in the `Params` struct in
[`core/src/balance_core.h`](../core/src/balance_core.h); the remote, the
serial console and the simulator all read that table, so a parameter added
there shows up everywhere. What each one does is described in
[tuning.md](tuning.md).

## Serial console

The same commands are available over USB at 115200 baud, with spaces
instead of commas (`set kp_angle 650`, `arm 0`), plus `status`, `test` and `newkey`.
Type `help` for the list.
