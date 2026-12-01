#!/usr/bin/env python3
"""Serve this repository for trying the simulator and the remote together.

    python3 tools/serve.py            # then open http://localhost:8730/simulator/

Besides the two pages, it passes messages between the two pages, so the remote
(on this computer or on a phone in the same network, at /remote/) drives the
robot in the simulator instead of its built-in stand-in:

    remote page  --ws-->  /ws   [this server]   /sim  <--ws--  simulator page

/ws speaks the robot's own protocol (docs/protocol.md), so your own client
code can be tried against the simulator too.

Only the Python standard library is used. This is a tool for your desk: it
listens on every network interface so that a phone can reach it and asks for
no password, so anyone in your network can drive the simulator. Web pages
from elsewhere cannot: a browser's socket is accepted only from the pages
served here. It serves the simulator/ and remote/ folders and nothing else
of the repository.
"""
import argparse
import base64
import hashlib
import ipaddress
import json
import socket
import struct
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEBSOCKET_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_REMOTES = 16
MAX_FROM_REMOTE = 96        # the robot's own limit for one command
MAX_FROM_SIMULATOR = 4096
LOCAL_NAMES = (".local", ".localhost", ".lan", ".home.arpa", ".internal", ".test")


class Peer:
    """One WebSocket connection."""

    def __init__(self, connection):
        self.connection = connection
        self.lock = threading.Lock()
        self.buffer = bytearray()
        self.open = True

    def send(self, text):
        data = text.encode()
        if len(data) < 126:
            head = bytes([0x81, len(data)])
        elif len(data) < 65536:
            head = bytes([0x81, 126]) + struct.pack(">H", len(data))
        else:
            head = bytes([0x81, 127]) + struct.pack(">Q", len(data))
        self._write(head + data)

    def _write(self, frame):
        if not self.open:
            return
        try:
            with self.lock:
                self.connection.sendall(frame)
        except OSError:  # gone, or too slow to keep up: drop it
            self.close()

    def close(self):
        self.open = False
        try:
            self.connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def _take(self, count):
        while len(self.buffer) < count:
            try:
                chunk = self.connection.recv(4096)
            except socket.timeout:
                if not self.open:
                    return None
                continue  # a quiet connection is fine
            except OSError:
                return None
            if not chunk:
                return None
            self.buffer += chunk
        data = bytes(self.buffer[:count])
        del self.buffer[:count]
        return data

    def receive(self, limit):
        """The next text message, or None when the connection has ended."""
        while self.open:
            head = self._take(2)
            if head is None:
                return None
            final, opcode = head[0] & 0x80, head[0] & 0x0F
            masked, length = head[1] & 0x80, head[1] & 0x7F
            if length == 126:
                more = self._take(2)
                if more is None:
                    return None
                length = struct.unpack(">H", more)[0]
            elif length == 127:
                return None  # nothing in this protocol is that long
            if not masked or length > limit:
                return None
            mask = self._take(4)
            payload = self._take(length) if mask is not None else None
            if payload is None:
                return None
            payload = bytes(b ^ mask[i & 3] for i, b in enumerate(payload))
            if opcode == 0x8:
                return None
            if opcode == 0x9:
                self._write(bytes([0x8A, len(payload)]) + payload if len(payload) < 126 else b"\x8a\x00")
            elif opcode == 0x1 and final:
                try:
                    return payload.decode()
                except UnicodeDecodeError:
                    return None
            # pongs, binary and split messages are ignored
        return None


class Relay:
    """Who is connected, and what goes where."""

    def __init__(self):
        self.lock = threading.Lock()
        self.remotes = []
        self.simulators = []   # the last one in the list is the one being driven

    def _simulator(self):
        return self.simulators[-1] if self.simulators else None

    def status(self):
        with self.lock:
            return {"simulator": bool(self.simulators), "remotes": len(self.remotes)}

    def _announce(self):
        """Tell both sides who is there. Call with the lock held."""
        simulator = self._simulator()
        for remote in self.remotes:
            remote.send('{"t":"sim","on":%d}' % (1 if simulator else 0))
        for other in self.simulators[:-1]:
            other.send("remotes,-1")   # another simulator window is the one being driven
        if simulator:
            simulator.send("remotes,%d" % len(self.remotes))
            if self.remotes:
                simulator.send("get")   # a new remote needs the parameter values

    def serve_remote(self, peer):
        with self.lock:
            if len(self.remotes) >= MAX_REMOTES:
                peer.close()
                return
            self.remotes.append(peer)
            self._announce()
        try:
            while True:
                text = peer.receive(MAX_FROM_REMOTE)
                if text is None:
                    break
                with self.lock:
                    simulator = self._simulator()
                if simulator:
                    simulator.send(text)
        finally:
            peer.close()
            with self.lock:
                self.remotes.remove(peer)
                self._announce()

    def serve_simulator(self, peer):
        with self.lock:
            # Driven at once only when it is the only one. Otherwise it waits
            # until its window says that it is the one being looked at.
            self.simulators.insert(0, peer)
            self._announce()
        try:
            while True:
                text = peer.receive(MAX_FROM_SIMULATOR)
                if text is None:
                    break
                with self.lock:
                    if text == "front":   # its window is on screen: drive this one
                        if self._simulator() is not peer:
                            self.simulators.remove(peer)
                            self.simulators.append(peer)
                            self._announce()
                        continue
                    if self._simulator() is not peer:
                        continue   # another simulator window is the one being driven
                    remotes = list(self.remotes)
                for remote in remotes:
                    remote.send(text)
        finally:
            peer.close()
            with self.lock:
                self.simulators.remove(peer)
                self._announce()


def local_addresses():
    """This computer's address in the local network, for the phone's link."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))   # no packet is sent
            return [probe.getsockname()[0]]
    except OSError:
        return []


class Handler(SimpleHTTPRequestHandler):
    relay = None
    port = 0
    served = ()   # the folders whose files may be read

    def is_served(self):
        """True for files inside simulator/ and remote/, wherever links or '..' point."""
        target = Path(self.translate_path(self.path)).resolve()
        return any(target == folder or folder in target.parents for folder in self.served)

    def do_HEAD(self):
        if self.is_served():
            super().do_HEAD()
        else:
            self.send_error(404)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if self.headers.get("Upgrade", "").lower() == "websocket" and path in ("/ws", "/sim"):
            self.websocket(path)
        elif path == "/":
            self.send_response(302)
            self.send_header("Location", "/simulator/")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif path == "/link":
            body = json.dumps({"relay": 1, "addresses": local_addresses(), "port": self.port,
                               **self.relay.status()}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.is_served():
            super().do_GET()
        else:
            self.send_error(404)

    def own_page(self):
        """False for a socket opened by a web page that this server did not serve.

        A browser names the page's site in Origin, and it must be the address
        this server was reached at. That address must be a local one, which
        stops a site that points its own name at this computer. Programs
        that are not browsers send no Origin and are let in.
        """
        host = self.headers.get("Host", "").lower()
        name = host[1:host.index("]")] if host.startswith("[") and "]" in host else host.rsplit(":", 1)[0]
        try:
            ipaddress.ip_address(name)
        except ValueError:
            if not (name and ("." not in name or name.endswith(LOCAL_NAMES))):
                return False
        origin = self.headers.get("Origin")
        return origin is None or origin.lower() in ("http://" + host, "https://" + host)

    def websocket(self, path):
        if not self.own_page():
            self.send_error(403)
            return
        key = self.headers.get("Sec-WebSocket-Key")
        if not key:
            self.send_error(400)
            return
        accept = base64.b64encode(hashlib.sha1((key + WEBSOCKET_GUID).encode()).digest()).decode()
        self.wfile.write(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                          "Connection: Upgrade\r\nSec-WebSocket-Accept: %s\r\n\r\n" % accept).encode())
        self.wfile.flush()
        self.close_connection = True
        self.connection.settimeout(5)
        peer = Peer(self.connection)
        if path == "/sim":
            self.relay.serve_simulator(peer)
        else:
            self.relay.serve_remote(peer)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")   # edits show up on reload
        super().end_headers()

    def log_message(self, format, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--port", type=int, default=8730)
    parser.add_argument("--bind", default="0.0.0.0", help="address to listen on (127.0.0.1: this computer only)")
    args = parser.parse_args()

    Handler.relay = Relay()
    Handler.port = args.port
    root = Path(__file__).resolve().parent.parent
    Handler.served = (root / "simulator", root / "remote")
    server = ThreadingHTTPServer((args.bind, args.port), partial(Handler, directory=str(root)))
    server.daemon_threads = True
    print(f"Simulator       http://localhost:{args.port}/simulator/")
    for address in local_addresses() if args.bind == "0.0.0.0" else []:
        print(f"Remote (phone)  http://{address}:{args.port}/remote/")
    print("Ctrl+C stops it.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
