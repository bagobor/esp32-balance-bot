#!/usr/bin/env python3
"""The electronics as a two-layer circuit board that a board house can make.

    python hardware/cad/pcb.py              # writes hardware/pcb/ and the pictures
    python hardware/cad/pcb.py --out DIR

The board carries the same parts in the same places as the perfboard
(board.py) and joins them as board.links() says, with copper tracks in place
of the soldered wires.  What differs from the perfboard:

  - the outline is larger (params.FAB_PCB_L x FAB_PCB_W), so that the four
    M3 holes, which stay where the printed posts are, have board around them
  - the battery lead and the switch's two wires are screwed into a terminal
    block, and the fuse stands in a holder on the board, between the two:
    board.power_links() in place of the wires from the perfboard's battery
    holes.  The board is longer than the perfboard for them
  - the resistors, the small capacitor and the diode are surface-mount parts
    on the top side (board.SMD), which an assembler's machine places; the
    sockets, the pin headers, the two electrolytic capacitors, the terminal
    block and the fuse holder keep their holes
  - the step-size pins and the RESET-SLEEP link of each driver go through a
    four-way DIP switch under that driver (board.switch_pads()), so the
    three kinds of driver in docs/wiring.md are a matter of setting it instead of leaving a
    wire out.  The switches are surface-mount parts as well, placed by the same machine

There is no drawing behind this file: the tracks are routed here, on a
0.635 mm grid, each time it runs.  pcbcheck.py then reads the written files
back and checks them against the connections of board.py.

Layer 0 is the top (component side), layer 1 the bottom.
"""
import argparse
import heapq
import math
import sys
import zipfile
from collections import namedtuple
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402

import board as B  # noqa: E402
import params as P  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
NAME = "balance-bot"
REV = "6"

# -- the board (mm, origin at its centre, robot axes: +Y is the front) --------
L, W = P.FAB_PCB_L, P.FAB_PCB_W
CORNER_R = P.FAB_PCB_CORNER_R
HX, HY = P.PCB_HOLE_DX / 2, P.PCB_HOLE_DY / 2
MOUNT_D = 3.2
MOUNT_KEEP = 3.5        # no copper this near a mounting hole's centre: screw head above, printed post below

# -- design rules --------------------------------------------------------------
CLEAR = 0.25            # routed with this much between the copper of two nets ...
CLEAR_MIN = 0.20        # ... and checked against this
EDGE = 0.5              # copper to the board's edge
WEB = 0.5               # board left between two holes
RING_MIN = 0.2          # copper around a plated hole
TRACK_MIN = 0.3         # narrowest copper
MASK = 0.05             # solder mask opening beyond the pad, each side
SILK_W = 0.16           # silkscreen line: board houses ask for at least 0.15, some 0.16
WIDTH = {"motor": 2.0, "power": 1.0, "logic": 0.5, "signal": 0.4, "link": 1.2}
VIA = {"signal": (0.8, 0.4), "power": (1.2, 0.6)}        # pad, drill
VIA_TO_PAD = 0.2        # a via's copper to a surface-mount part's pad, also of its own net: its hole would draw
                        # the solder off the pad

# drill, pad
PAD_HEADER = (1.0, 1.6)
PAD_CAN = (0.8, 1.8)            # electrolytic capacitors
PAD_CONVERTER = (1.2, 2.4)
PAD_TERMINAL = (1.2, 2.4)       # the terminal block: 0.9 mm pins
PAD_FUSE = (1.8, 3.0)           # the fuse holder: flat pins 1.57 x 0.41.  Its maker draws 1.6 mm holes;
                                # larger here, so that a hole made small still takes the pin's corners

# -- routing grid ---------------------------------------------------------------
G = B.PITCH / 4                 # routing grid
H = G / 2                       # the clearance map is twice as fine
CX, CY = math.ceil(L / 2 / G), math.ceil(W / 2 / G)
NX, NY = 2 * CX + 1, 2 * CY + 1
NXF, NYF = 2 * NX - 1, 2 * NY - 1
XF = (np.arange(NXF) - 2 * CX) * H
YF = (np.arange(NYF) - 2 * CY) * H
FAR = 1e9
REACH = 2.6                     # how far around a piece of copper the clearance map is kept
SOFT, SOFT_COST = 0.3, 1.6      # a track this close to the limit costs this many times more
VIA_COST = 14.0                 # in grid steps
NECK_COST = 4.0                 # a step of a wide track at the width of a signal track costs this many
TURN_COST = (0.0, 0.25, 0.9)    # straight on, 45 degrees, 90 degrees
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
STEP = [1.0, math.sqrt(2.0)] * 4

Pad = namedtuple("Pad", "x y drill w h shape layers name paste")     # paste: a part is soldered onto it by machine
Track = namedtuple("Track", "layer x0 y0 x1 y1 w net")
Via = namedtuple("Via", "x y pad drill net")


def at(hole):
    return B.x(hole[0]), B.y(hole[1])


def key(pos):
    return round(pos[0], 4), round(pos[1], 4)


# ---------------------------------------------------------------------------
# Parts and connections
# ---------------------------------------------------------------------------
def switches():
    """The ways of the DIP switch under each driver: (way, side, the driver
    holes it serves, its pad joined to the first of them, its other pad).
    The other pin of a step-size way is on the driver's 3.3 V rail, that of
    RS is joined to the driver's SLEEP pin."""
    out = []
    for side in B.DRIVER_COL:
        for (way, a, b), pin in zip(B.switch_pads(side), B.SWITCH_PINS):
            holes = [B.driver_hole(side, pin)] + ([B.driver_hole(side, "SLP")] if way == "RS" else [])
            out.append((way, side, holes, B.place(a), B.place(b)))
    return out


def pads():
    """Every pad as {position: Pad}."""
    B.occupied()                                            # raises if the layout itself is wrong
    out = {}

    def add(pos, kind, name, square=False, layers=(0, 1), paste=False):
        if isinstance(kind[1], tuple):                      # a surface pad: (0, (w, h))
            drill, (w, h), shape = 0.0, kind[1], "r"
        else:
            drill, w, h, shape = kind[0], kind[1], kind[1], "r" if square else "c"
        if key(pos) in out:
            raise ValueError(f"two pads at {pos}: {out[key(pos)].name} and {name}")
        out[key(pos)] = Pad(pos[0], pos[1], drill, w, h, shape, layers, name, paste)

    for pins, row, tag in ((B.ESP_J1, B.ESP_J1_ROW, "J1"), (B.ESP_J3, B.ESP_J3_ROW, "J3")):
        for i, pin in enumerate(pins):
            add(at((B.ESP_COLS[1] - i, row)), PAD_HEADER, f"ESP32 {tag} {pin}", square=i == 0)
    for side in B.DRIVER_COL:
        for pins, row in ((B.DRIVER_SIGNAL, B.DRIVER_SIGNAL_ROW), (B.DRIVER_POWER, B.DRIVER_POWER_ROW)):
            for i, pin in enumerate(pins):
                add(at((B.DRIVER_COL[side] + i, row)), PAD_HEADER, f"{side} driver {pin}", square=i == 0)
        for i, (col, pin) in enumerate(zip(B.motor_cols(side), B.DRIVER_POWER[2:6])):
            add(at((col, B.MOTOR_ROW)), PAD_HEADER, f"{side} motor {pin}", square=i == 0)
    for i, pin in enumerate(B.IMU_PINS):
        add(at((B.IMU_COL + i, B.IMU_ROW)), PAD_HEADER, f"IMU {pin}", square=i == 0)
    for i, (row, pin) in enumerate(zip(B.STRIP_ROWS, B.STRIP_PINS)):
        add(at((B.STRIP_COL, row)), PAD_HEADER, f"strip {pin}", square=i == 0)
    for name, pos in B.POWER_PADS.items():
        add(pos, PAD_TERMINAL if name in B.TERMINAL_PINS else PAD_FUSE, B.POWER_NAMES[name],
            square=name == B.TERMINAL_PINS[0])
    for ref in B.SMD:
        a, b, size = B.smd_pads(ref)
        add(a, (0, size), f"{ref} a", layers=(0,), paste=True)
        add(b, (0, size), f"{ref} b", layers=(0,), paste=True)
    for ref, _value, _use, a, b, _fit in B.SMALL:
        if ref not in B.SMD:                                # the two electrolytic capacitors
            add(at(a), PAD_CAN, f"{ref} a", square=True)
            add(at(b), PAD_CAN, f"{ref} b")
    for name, pos in B.CONVERTER_PADS.items():
        add(pos, PAD_CONVERTER, f"converter {name}", square=name == "IN+")
    for way, side, _holes, pa, pb in switches():
        add(pa, (0, B.SWITCH_PAD), f"{side} switch {way} a", layers=(0,), paste=True)
        add(pb, (0, B.SWITCH_PAD), f"{side} switch {way} b", layers=(0,), paste=True)
    return out


def _part_hole(ref, first=True):
    for r, _value, _use, a, b, _fit in B.SMALL:
        if r == ref:
            return a if first else b
    raise KeyError(ref)


def _terminal(point):
    """The pads a wire of board.links() or board.power_links() ends on here:
    one, or the three of a driver's 3.3 V rail when the wire ends on one of
    its step-size pins."""
    for way, side, holes, _pa, _pb in switches():
        if way != "RS" and point in holes:
            return tuple(key(w[4]) for w in switches() if w[1] == side and w[0] != "RS")
    return (key(B.place(point)),)


def wires():
    """The tracks to route: (kind of net, width, pads at one end, pads at the
    other).  First the battery's way, board.power_links(), in its own order,
    then board.links() without the wires from the perfboard's battery holes,
    shortest first."""
    small = {hole for ref in ("R3", "R4", "C3") for hole in (_part_hole(ref), _part_hole(ref, False))}
    first, rest, seen = [], [], set()

    def ends(points):
        return tuple(k for point in points for k in _terminal(point))

    for cls, starts, goals, load in B.power_links():
        (first if load == "motor" else rest).append((cls, WIDTH[load], ends(starts), ends(goals)))
    seen.update((wire[2], wire[3]) for wire in first + rest)
    for cls, points in B.links():
        if cls == "link" or B.on_perfboard_only(points):    # the switches' and the motor links are fixed copper
            continue
        for n, (a, b) in enumerate(zip(points, points[1:])):
            if cls == "gnd":
                width = WIDTH["logic"] if a in small or b in small else WIDTH["power"]
            else:
                width = {"5v": WIDTH["power"], "3v3": WIDTH["logic"]}.get(cls, WIDTH["signal"])
            ta, tb = _terminal(a), _terminal(b)
            if ta == tb or (ta, tb) in seen or (tb, ta) in seen:
                continue
            seen.add((ta, tb))
            # a wire that leaves a surface-mount part's pad may as well leave the point before it on the
            # same wire, which that pad is joined to: the pad is on the top only and soon walled in
            if n and a in B.SMD_HOLES:
                ta += tuple(k for k in _terminal(points[n - 1]) if k not in ta + tb)
            rest.append((cls, width, ta, tb))

    def reach(wire):
        return min(math.hypot(a[0] - b[0], a[1] - b[1]) for a in wire[2] for b in wire[3])

    # after the motor supply the other wide tracks, which cannot pass between two pins, then the
    # signals, then the 3.3 V, which is as good by a long way round; of each the shortest first: a
    # short track has the fewest ways to go.  The IMU's supply goes with the signals: its pin lies
    # among the I2C and step tracks, which would wall it in
    imu = key(at(B.imu_hole("VCC")))

    def late(wire):
        return wire[0] == "3v3" and imu not in wire[2] + wire[3]

    cls, starts, goals, load = B.GROUND_JOIN
    return first + sorted(rest, key=lambda wire: (wire[1] < WIDTH["power"], late(wire), reach(wire))) + [
        (cls, WIDTH[load], ends(starts), ends(goals))]


def fixed_copper():
    """Copper that is not routed: from each driver's pins to its switch, the
    3.3 V rail along the switch's other side, the links to the motor plugs and
    the two pins of each end of the fuse holder.
    [(layer, x0, y0, x1, y1, width, a pad it belongs to)]"""
    out = []
    for a, b in B.FUSE_ENDS:
        for layer in (0, 1):
            out.append((layer, *B.POWER_PADS[a], *B.POWER_PADS[b], WIDTH["motor"], key(B.POWER_PADS[a])))
    for side in B.DRIVER_COL:
        mine = [w for w in switches() if w[1] == side]
        for way, _side, holes, pa, pb in mine:
            # straight down from the driver's pin to the pad right below it, on the top: the pad is there only
            out.append((0, *at(holes[0]), *pa, WIDTH["signal"], key(pa)))
            if way == "RS":                                 # back to SLEEP, the next column, beside the switch's last pins
                x, y = at(holes[1])
                turn = [pb, (x, pb[1] - (x - pb[0])), (x, y)]
                out += [(0, *a, *b, WIDTH["signal"], key(pb)) for a, b in zip(turn, turn[1:])]
        rail = [w[4] for w in mine if w[0] != "RS"]
        out.append((0, *rail[0], *rail[-1], WIDTH["logic"], key(rail[0])))
        for col in B.motor_cols(side):
            for layer in (0, 1):
                out.append((layer, *at((col, B.DRIVER_POWER_ROW)), *at((col, B.MOTOR_ROW)), WIDTH["link"],
                            key(at((col, B.MOTOR_ROW)))))
    return out


def nets(all_pads):
    """Which pads are joined: ({pad position: net number}, [(kind, [pad positions])]).
    A pad nothing leads to is a net of its own, of kind "nc".  The motors' ground and the
    logic's are two nets here, joined only by the last track: see Layout.merge()."""
    parent = {k: k for k in all_pads}
    kind = {}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    def join(a, b, cls):
        ra, rb = find(a), find(b)
        cls = kind.pop(ra, None) or kind.pop(rb, None) or cls
        parent[rb] = ra
        kind[ra] = cls

    for cls, _width, ta, tb in wires()[:-1]:
        for k in ta[1:] + tb:
            join(ta[0], k, cls)
    for way, _side, holes, pa, pb in switches():           # no copper across a switch: each side a net
        join(key(pa), key(at(holes[0])), "link")
        if way == "RS":
            join(key(pb), key(at(holes[1])), "link")
    for side in B.DRIVER_COL:
        for col in B.motor_cols(side):
            join(key(at((col, B.DRIVER_POWER_ROW))), key(at((col, B.MOTOR_ROW))), "link")
    groups = {}
    for k in sorted(all_pads):
        groups.setdefault(find(k), []).append(k)
    out, number = [], {}
    for root, members in sorted(groups.items(), key=lambda item: item[1][0]):
        for k in members:
            number[k] = len(out)
        out.append((kind.get(root, "nc"), members))
    return number, out


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------
class Clearance:
    """For every point of the fine grid and each layer: how far the nearest
    copper is, whose it is, and how far the nearest copper of anyone else."""

    def __init__(self):
        self.d1 = np.full((2, NYF, NXF), FAR)
        self.n1 = np.full((2, NYF, NXF), -1, dtype=np.int64)
        self.d2 = np.full((2, NYF, NXF), FAR)
        self.added = []                                     # what was added, to draw the map anew

    def add(self, layer, shape, net):
        """shape: ("c", x, y, r), ("r", x, y, half w, half h) or ("s", x0, y0, x1, y1, r)."""
        self.added.append((layer, shape, net))
        if shape[0] == "s":
            xs, ys, r = (shape[1], shape[3]), (shape[2], shape[4]), shape[5]
        elif shape[0] == "c":
            xs, ys, r = (shape[1],) * 2, (shape[2],) * 2, shape[3]
        else:
            xs, ys, r = (shape[1] - shape[3], shape[1] + shape[3]), (shape[2] - shape[4], shape[2] + shape[4]), 0.0
        i0 = max(0, int(math.floor((min(xs) - r - REACH) / H)) + 2 * CX)
        i1 = min(NXF, int(math.ceil((max(xs) + r + REACH) / H)) + 2 * CX + 1)
        j0 = max(0, int(math.floor((min(ys) - r - REACH) / H)) + 2 * CY)
        j1 = min(NYF, int(math.ceil((max(ys) + r + REACH) / H)) + 2 * CY + 1)
        if i0 >= i1 or j0 >= j1:
            return
        X, Y = np.meshgrid(XF[i0:i1], YF[j0:j1])
        if shape[0] == "c":
            d = np.hypot(X - shape[1], Y - shape[2]) - r
        elif shape[0] == "r":
            d = np.hypot(np.maximum(np.abs(X - shape[1]) - shape[3], 0), np.maximum(np.abs(Y - shape[2]) - shape[4], 0))
        else:
            x0, y0, x1, y1 = shape[1:5]
            dx, dy = x1 - x0, y1 - y0
            n = dx * dx + dy * dy
            t = np.clip(((X - x0) * dx + (Y - y0) * dy) / n, 0, 1) if n > 0 else 0.0
            d = np.hypot(X - (x0 + t * dx), Y - (y0 + t * dy)) - r
        d1, n1, d2 = (a[layer, j0:j1, i0:i1] for a in (self.d1, self.n1, self.d2))
        closer, same = d < d1, n1 == net
        takes_over, further = closer & ~same, ~closer & ~same
        d2[takes_over] = d1[takes_over]
        d2[further] = np.minimum(d2[further], d[further])
        d1[closer] = d[closer]
        n1[closer] = net

    def of_others(self, net):
        return np.where(self.n1 == net, self.d2, self.d1)


class Layout:
    def __init__(self):
        self.pads = pads()
        self.net, self.nets = nets(self.pads)
        self.tracks, self.vias, self.holes, self.fill = [], [], [], []
        self.teardrops, self.stitches = [], []
        self.clear = Clearance()
        for sx in (-1, 1):                                  # mounting holes and the corners beyond them
            for sy in (-1, 1):
                for layer in (0, 1):
                    self.clear.add(layer, ("c", sx * HX, sy * HY, MOUNT_KEEP), -2)
                    self.clear.add(layer, ("r", sx * (HX + L / 2) / 2, sy * (HY + W / 2) / 2,
                                           (L / 2 - HX) / 2, (W / 2 - HY) / 2), -2)
                self.holes.append((sx * HX, sy * HY, MOUNT_D / 2))
        x0, x1, y0, y1 = B.CONVERTER                        # the converter lies on the board: no copper under it
        self.clear.add(0, ("r", (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2), -2)
        for k, pad in self.pads.items():
            for layer in pad.layers:
                shape = ("c", pad.x, pad.y, pad.w / 2) if pad.shape == "c" else ("r", pad.x, pad.y, pad.w / 2, pad.h / 2)
                self.clear.add(layer, shape, self.net[k])
            if pad.drill:
                self.holes.append((pad.x, pad.y, pad.drill / 2))
        self.group = {k: k for k in self.pads}             # pads that copper already joins share a root
        spot = {(round(pad.x, 3), round(pad.y, 3)): k for k, pad in self.pads.items()}
        for layer, x0, y0, x1, y1, w, k in fixed_copper():
            self.track(layer, x0, y0, x1, y1, w, self.net[k])
            ends = [spot[p] for p in ((round(x0, 3), round(y0, 3)), (round(x1, 3), round(y1, 3))) if p in spot]
            self.join([k] + ends)                           # also a piece in the middle of a longer way

    def root(self, k):
        while self.group[k] != k:
            self.group[k] = k = self.group[self.group[k]]
        return k

    def join(self, keys):
        for k in keys[1:]:
            self.group[self.root(k)] = self.root(keys[0])

    def track(self, layer, x0, y0, x1, y1, w, net):
        self.tracks.append(Track(layer, x0, y0, x1, y1, w, net))
        self.clear.add(layer, ("s", x0, y0, x1, y1, w / 2), net)

    def via(self, x, y, pad, drill, net):
        self.vias.append(Via(x, y, pad, drill, net))
        self.holes.append((x, y, drill / 2))
        for layer in (0, 1):
            self.clear.add(layer, ("c", x, y, pad / 2), net)

    def merge(self, a, b):
        """Net b becomes part of net a: its pads, its copper and the clearance map.  The two grounds
        are routed as two nets, so that the logic's tracks leave from the converter's OUT- and not
        from the nearest copper of the motors' return, and are one net from the track that joins them."""
        _kind, members = self.nets[b]
        self.nets[a] = (self.nets[a][0], sorted(self.nets[a][1] + members))
        self.nets[b] = ("nc", [])
        for k in members:
            self.net[k] = a
        self.tracks = [t._replace(net=a) if t.net == b else t for t in self.tracks]
        self.vias = [v._replace(net=a) if v.net == b else v for v in self.vias]
        old, self.clear = self.clear, Clearance()
        for layer, shape, net in old.added:
            self.clear.add(layer, shape, a if net == b else net)

    def name(self, keys):
        return " / ".join(self.pads[k].name for k in keys)

    def route(self, cls, width, ta, tb, bias=(1.0, 1.0)):
        """One track from the pads `ta` to the pads `tb`, by A* over
        (grid point, layer, heading).  No copper is laid twice: nothing if
        an earlier track already joins the two ends, and a track that runs
        through a pad its start is already joined to begins at that pad.
        Returns whether it laid a track."""
        net = self.net[ta[0]]
        if {self.root(k) for k in ta} & {self.root(k) for k in tb}:
            return False
        need = width / 2 + CLEAR
        others = self.clear.of_others(net)
        inside = (np.abs(XF)[None, :] <= L / 2 - EDGE - width / 2 + 1e-9) & \
                 (np.abs(YF)[:, None] <= W / 2 - EDGE - width / 2 + 1e-9)
        wide = (others >= need - 1e-6) & inside[None]
        # a track too wide to pass between two pins of a header goes through as a short neck
        neck = WIDTH["signal"] if WIDTH["signal"] < width < WIDTH["motor"] else None
        if neck:
            narrow = (others >= neck / 2 + CLEAR - 1e-6) & \
                     ((np.abs(XF)[None, :] <= L / 2 - EDGE - neck / 2 + 1e-9) &
                      (np.abs(YF)[:, None] <= W / 2 - EDGE - neck / 2 + 1e-9))[None]
            free = (wide | narrow).tolist()
        else:
            free = wide.tolist()
        wide = wide.tolist()
        soft = (others < need + SOFT).tolist()
        via = None if width >= WIDTH["motor"] else VIA["power"] if width >= WIDTH["power"] else VIA["signal"]
        via_ok = None
        if via:
            ok = (others[0] >= via[0] / 2 + CLEAR - 1e-6) & (others[1] >= via[0] / 2 + CLEAR - 1e-6)
            ok &= (np.abs(XF)[None, :] <= L / 2 - EDGE - via[0] / 2) & (np.abs(YF)[:, None] <= W / 2 - EDGE - via[0] / 2)
            X, Y = np.meshgrid(XF, YF)
            for hx, hy, hr in self.holes:
                ok &= np.hypot(X - hx, Y - hy) >= hr + via[1] / 2 + WEB
            for pad in self.pads.values():
                if pad.paste:
                    ok &= np.hypot(np.maximum(np.abs(X - pad.x) - pad.w / 2, 0),
                                   np.maximum(np.abs(Y - pad.y) - pad.h / 2, 0)) >= via[0] / 2 + VIA_TO_PAD
            via_ok = ok.tolist()

        def node(k):
            pad = self.pads[k]
            return int(round(pad.x / G)) + CX, int(round(pad.y / G)) + CY

        # a plated hole of this net lets the track change sides for nothing
        mine = {k: node(k) for k, pad in self.pads.items()
                if self.net[k] == net and abs(pad.x / G - round(pad.x / G)) < 1e-6
                and abs(pad.y / G - round(pad.y / G)) < 1e-6}
        own = {n: k for k, n in mine.items() if self.pads[k].drill}
        on_top = {n: k for k, n in mine.items() if not self.pads[k].drill}      # surface pads: met on the top only

        def pad_at(p):
            return own.get(p[:2]) or (on_top.get(p[:2]) if p[2] == 0 else None)
        goals, goal_nodes = set(), []
        for k in tb:
            i, j = node(k)
            goal_nodes.append((i, j))
            goals.update((i, j, layer) for layer in self.pads[k].layers)
        low = min(bias)

        def ahead(i, j):
            best = FAR
            for gi, gj in goal_nodes:
                a, b = abs(gi - i), abs(gj - j)
                best = min(best, max(a, b) + 0.41421356 * min(a, b))
            return best * low

        heap, cost, came = [], {}, {}
        for k in ta:
            i, j = node(k)
            for layer in self.pads[k].layers:
                if free[layer][2 * j][2 * i]:
                    cost[(i, j, layer, 8)] = 0.0
                    heapq.heappush(heap, (ahead(i, j), 0.0, (i, j, layer, 8)))
        if not heap:
            raise RuntimeError(f"no room for a {width:g} mm track at {self.name(ta)}")
        end = None
        while heap:
            _f, g, state = heapq.heappop(heap)
            if g > cost[state]:
                continue
            i, j, layer, heading = state
            if (i, j, layer) in goals:
                end = state
                break
            row_free, row_soft = free[layer], soft[layer]
            for nd in range(8):
                if heading == 8:
                    turn = 0
                else:
                    turn = min((nd - heading) % 8, (heading - nd) % 8)
                    if turn > 2:
                        continue
                di, dj = DIRS[nd]
                ni, nj = i + di, j + dj
                if not (0 <= ni < NX and 0 <= nj < NY):
                    continue
                if not (row_free[2 * j + dj][2 * i + di] and row_free[2 * nj][2 * ni]):
                    continue
                weight = SOFT_COST if row_soft[2 * nj][2 * ni] else 1.0
                if neck and not (wide[layer][2 * nj][2 * ni] and wide[layer][2 * j + dj][2 * i + di]):
                    weight = NECK_COST
                ng = g + STEP[nd] * bias[layer] * weight + TURN_COST[turn]
                ns = (ni, nj, layer, nd)
                if ng < cost.get(ns, FAR):
                    cost[ns] = ng
                    came[ns] = state
                    heapq.heappush(heap, (ng + ahead(ni, nj), ng, ns))
            other = 1 - layer
            if free[other][2 * j][2 * i]:
                if (i, j) in own:
                    ng = g + 0.2
                elif via_ok and via_ok[2 * j][2 * i]:
                    ng = g + VIA_COST
                else:
                    continue
                ns = (i, j, other, 8)
                if ng < cost.get(ns, FAR):
                    cost[ns] = ng
                    came[ns] = state
                    heapq.heappush(heap, (ng + ahead(i, j), ng, ns))
        if end is None:
            raise RuntimeError(f"no way for the {width:g} mm {cls} track from {self.name(ta)} to {self.name(tb)}")

        path = [end[:3]]
        while end in came:
            end = came[end]
            if end[:3] != path[-1]:
                path.append(end[:3])
        path.reverse()

        def xy(i, j):
            return (i - CX) * G, (j - CY) * G

        def nearest_key(keys, node):
            x, y = xy(*node[:2])
            return min(keys, key=lambda k: math.hypot(self.pads[k].x - x, self.pads[k].y - y))

        # the pads of this net the track runs through; the last of them that its start is
        # joined to already is where it begins
        first = nearest_key(ta, path[0])
        through = [(n, pad_at(p)) for n, p in enumerate(path) if pad_at(p)]
        joined = [n for n, k in through if n and self.root(k) == self.root(first)]
        if joined:
            path = path[joined[-1]:]
            first = pad_at(path[0])
            ta = (first,)
            through = [(n - joined[-1], k) for n, k in through if n >= joined[-1]]
        self.join([first, nearest_key(tb, path[-1])] + [k for _n, k in through])

        def width_at(layer, i, j, i2=None, j2=None):
            if not neck:
                return width
            ok = wide[layer]
            if i2 is None:
                return width if ok[2 * j][2 * i] else neck
            return width if ok[2 * j][2 * i] and ok[2 * j2][2 * i2] and ok[j + j2][i + i2] else neck

        # the pads at the two ends may lie off the grid: start and end on the pad itself
        def nearest(keys, node):
            x, y = xy(*node[:2])
            k = min(keys, key=lambda k: math.hypot(self.pads[k].x - x, self.pads[k].y - y))
            return self.pads[k].x, self.pads[k].y

        segments = []                                        # (layer, start, end, width)
        i, j, layer = path[0]
        if nearest(ta, path[0]) != xy(i, j):
            segments.append((layer, nearest(ta, path[0]), xy(i, j), width_at(layer, i, j)))
        for ni, nj, nl in path[1:]:
            if nl != layer:
                if (i, j) not in own:
                    self.via(*xy(i, j), *via, net)
            else:
                segments.append((layer, xy(i, j), xy(ni, nj), width_at(layer, i, j, ni, nj)))
            i, j, layer = ni, nj, nl
        if nearest(tb, path[-1]) != xy(i, j):
            segments.append((layer, xy(i, j), nearest(tb, path[-1]), width_at(layer, i, j)))
        merged = []
        for layer, a, b, w in segments:
            if merged:
                l0, a0, b0, w0 = merged[-1]
                straight = abs((b0[0] - a0[0]) * (b[1] - a[1]) - (b0[1] - a0[1]) * (b[0] - a[0])) < 1e-9
                if l0 == layer and w0 == w and b0 == a and straight:
                    merged[-1] = (layer, a0, b, w)
                    continue
            merged.append((layer, a, b, w))
        for layer, a, b, w in merged:
            self.track(layer, *a, *b, w, net)
        return True


# (kind of net, width) or kind of net -> (cost of a step on top, on the bottom).  The battery's way to the
# fuse and back and the motors' ground run on the bottom, so that everything else can cross them on top.
# The motors' plus runs on top, over its ground: there is one way from the left driver to the right one
# along the front edge on each side, and a track that changed sides in a pin's hole would be as narrow
# as that pin's pad.
BIAS = {(cls, WIDTH["motor"]): (4.0, 1.0) for cls in ("bat", "fused", "gnd")}
BIAS[("vbat", WIDTH["motor"])] = (1.0, 4.0)


LAST = None     # the layout route_all() was working on, for a look at one it could not finish


# ---------------------------------------------------------------------------
# Ground fill
# ---------------------------------------------------------------------------
# After routing, the free board on both sides is filled with the copper of the ground, which the
# motors' return (from the battery's minus) and the logic share: one ground, not two that the
# drivers and the converter join anyway.  The fill is painted with round-ended lines, one per row of the
# fine grid, which the checks read like any other track.  It reaches the pads of its own net by four
# thin spokes across a gap, not as one piece of copper: a pin in a solid fill takes so much heat away
# that a beginner's iron makes a cold joint there.
FILL_W = 0.5            # the fill is painted with lines this wide, one row of the fine grid apart
FILL_CLEAR = 0.4        # the fill to the copper of another net
FILL_EDGE = 1.0         # the fill to the board's edge
THERMAL_GAP = 0.5       # the fill to a pad of its own net ...
SPOKE_W = 0.5           # ... which it reaches by spokes this wide
FILL_NET = "converter OUT-"     # a pad of the ground that gets the fill
ANTENNA_KEEP = 3.0      # no fill this near the outline of the ESP32's antenna (board.esp_antenna())


def _depth_grid():
    X, Y = np.meshgrid(XF, YF)
    qx, qy = np.abs(X) - (L / 2 - CORNER_R), np.abs(Y) - (W / 2 - CORNER_R)
    return CORNER_R - (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0)), X, Y


def fill(layout):
    """Adds the ground fill and its spokes to layout.fill: [Track]."""
    r, between = FILL_W / 2, H / 2 + 1e-6                   # between two grid points the distance can be H/2 less
    by_name = {pad.name: k for k, pad in layout.pads.items()}
    g = layout.net[by_name[FILL_NET]]
    depth, X, Y = _depth_grid()
    ax0, ax1, ay0, ay1 = B.esp_antenna()
    antenna = np.hypot(np.maximum(np.maximum(ax0 - X, X - ax1), 0), np.maximum(np.maximum(ay0 - Y, Y - ay1), 0))
    base = (depth >= FILL_EDGE + r) & (antenna >= ANTENNA_KEEP + r)
    layout.fill = []
    others = layout.clear.of_others(g)
    ok = (others >= FILL_CLEAR + r + between) & base[None]
    mine = [(k, pad) for k, pad in layout.pads.items() if layout.net[k] == g]
    for k, pad in mine:
        if pad.shape == "c":
            d = np.hypot(X - pad.x, Y - pad.y) - pad.w / 2
        else:
            d = np.hypot(np.maximum(np.abs(X - pad.x) - pad.w / 2, 0), np.maximum(np.abs(Y - pad.y) - pad.h / 2, 0))
        for layer in pad.layers:
            ok[layer] &= d >= THERMAL_GAP + r + between
    # rows of the fine grid into lines; a line of one point is left out
    lines = []                                          # (layer, row, first column, last column)
    for layer in (0, 1):
        for j in range(NYF):
            row = ok[layer, j]
            edges = np.flatnonzero(np.diff(np.concatenate(([0], row.astype(np.int8), [0]))))
            for i0, i1 in zip(edges[::2], edges[1::2] - 1):
                if i1 > i0:
                    lines.append((layer, j, int(i0), int(i1)))
    # pieces: lines of two neighbouring rows that overlap are one piece
    parent = list(range(len(lines)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    by_row = {}
    for idx, (layer, j, i0, i1) in enumerate(lines):
        by_row.setdefault((layer, j), []).append(idx)
    for idx, (layer, j, i0, i1) in enumerate(lines):
        for other in by_row.get((layer, j + 1), ()):
            _l, _j, k0, k1 = lines[other]
            if i0 <= k1 and k0 <= i1:
                parent[find(other)] = find(idx)
    # a piece counts when a line runs along the middle of its net's copper (a track or a via) or a spoke
    # reaches it; the rest would be copper joined to nothing
    inside = (layout.clear.n1 == g) & (layout.clear.d1 <= -r + 1e-6)
    live = set()
    for idx, (layer, j, i0, i1) in enumerate(lines):
        if inside[layer, j, i0:i1 + 1].any():
            live.add(find(idx))

    def line_at(layer, x, j):
        for idx in by_row.get((layer, j), ()):
            if XF[lines[idx][2]] - 1e-9 <= x <= XF[lines[idx][3]] + 1e-9:
                return idx
        return None
    # A spoke ends on the middle line of a row of the fill, which it meets square (up or down from
    # the pad) or runs along (left or right, only from a pad on a row of the grid)
    spokes = []
    for k, pad in mine:
        fi, fj = pad.x / H + 2 * CX, pad.y / H + 2 * CY
        on_row = abs(fj - round(fj)) < 1e-6
        for layer in pad.layers:
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if di and not on_row:
                    continue
                reach = (pad.w if di else pad.h) / 2
                step = math.floor((fi if di else fj) + (di or dj) * reach / H) + (1 if (di or dj) > 0 else 0)
                while True:
                    if di:
                        i, j, x, y = step, int(round(fj)), XF[step] if 0 <= step < NXF else 0.0, pad.y
                    else:
                        i, j, x, y = int(round(fi)), step, pad.x, YF[step] if 0 <= step < NYF else 0.0
                    if not (0 <= i < NXF and 0 <= j < NYF) or abs(x - pad.x) + abs(y - pad.y) > reach + THERMAL_GAP + FILL_W + 1.0:
                        break
                    off = abs(XF[i] - x) + abs(YF[j] - y)       # from the grid point the map is read at
                    if others[layer, j, i] - off < CLEAR + SPOKE_W / 2 + between or depth[j, i] - off < EDGE + SPOKE_W / 2:
                        break
                    idx = line_at(layer, x, j)
                    if idx is not None:
                        spokes.append((layer, pad.x, pad.y, x, y))
                        live.add(find(idx))
                        break
                    step += di or dj
    for idx, (layer, j, i0, i1) in enumerate(lines):
        if find(idx) in live:
            layout.fill.append(Track(layer, XF[i0], YF[j], XF[i1], YF[j], FILL_W, g))
    for layer, x0, y0, x1, y1 in spokes:
        layout.fill.append(Track(layer, x0, y0, x1, y1, SPOKE_W, g))
    for t in layout.fill:
        layout.clear.add(t.layer, ("s", t.x0, t.y0, t.x1, t.y1, t.w / 2), g)
    return layout.fill


# Teardrops: where a track meets a round pad or a via much wider than itself, a few more lines of
# its width fan out from the track onto the pad, so that the join is not a narrow neck at the pad's
# edge, where a drill a little off centre or a pad bent by a beginner's iron would break it.
TEARDROP_REACH = 0.5            # how far beyond the pad's edge, in the pad's radius
TEARDROP_ANGLES = (30, 55)      # where the lines meet the pad, in degrees either side of the track
TEARDROP_MIN = 1.3              # only where the pad is at least this many times as wide as the track


def teardrops(layout):
    """Adds the teardrops to layout.teardrops: [Track], and to the clearance map."""
    rounds = {key((pad.x, pad.y)): (pad.w / 2, pad.layers) for pad in layout.pads.values() if pad.shape == "c"}
    for v in layout.vias:
        rounds.setdefault(key((v.x, v.y)), (v.pad / 2, (0, 1)))
    others = {}
    layout.teardrops = []
    for t in layout.tracks:
        length = math.hypot(t.x1 - t.x0, t.y1 - t.y0)
        for (cx, cy), (fx, fy) in (((t.x0, t.y0), (t.x1, t.y1)), ((t.x1, t.y1), (t.x0, t.y0))):
            r, layers = rounds.get(key((cx, cy)), (0.0, ()))
            if t.layer not in layers or 2 * r < TEARDROP_MIN * t.w or length < r * (1 + TEARDROP_REACH):
                continue
            ux, uy = (fx - cx) / length, (fy - cy) / length
            tip = (cx + ux * r * (1 + TEARDROP_REACH), cy + uy * r * (1 + TEARDROP_REACH))
            if t.net not in others:
                others[t.net] = layout.clear.of_others(t.net)
            for angle in TEARDROP_ANGLES:
                for sign in (1, -1):
                    a = math.radians(sign * angle)
                    reach = r - t.w / 2
                    end = (cx + reach * (ux * math.cos(a) - uy * math.sin(a)), cy + reach * (ux * math.sin(a) + uy * math.cos(a)))
                    if all(others[t.net][t.layer, int(round(y / H)) + 2 * CY, int(round(x / H)) + 2 * CX] - H / 2
                           >= CLEAR + t.w / 2 and edge_depth(x, y) >= EDGE + t.w / 2
                           for x, y in _samples(*tip, *end)):
                        layout.teardrops.append(Track(t.layer, *tip, *end, t.w, t.net))
    for t in layout.teardrops:
        layout.clear.add(t.layer, ("s", t.x0, t.y0, t.x1, t.y1, t.w / 2), t.net)
    return layout.teardrops


# Stitching vias join the fill on the top to the fill on the bottom, every STITCH_PITCH or so: the
# ground's current then has both sides to flow in, and no piece of fill is joined by one spoke only.
# A via goes only where the fill of both sides surrounds it, away from holes and the silkscreen.
STITCH = VIA["signal"]          # pad, drill: the vias the router lays, covered by the mask
STITCH_PITCH = 8 * G            # 5.08 mm between them
STITCH_SHIFT = 3 * G            # how far from its place on the lattice a via may move to find room


def stitch(layout):
    """Adds the stitching vias to layout.vias and layout.stitches."""
    g = layout.net[next(k for k, pad in layout.pads.items() if pad.name == FILL_NET)]
    cov = np.zeros((2, NYF, NXF), dtype=bool)
    for t in layout.fill:
        if t.y0 == t.y1 and t.w == FILL_W:                  # the rows, not the spokes
            j = int(round(t.y0 / H)) + 2 * CY
            cov[t.layer, j, int(round(t.x0 / H)) + 2 * CX:int(round(t.x1 / H)) + 2 * CX + 1] = True
    n = int(math.ceil((STITCH[0] / 2 + H) / H))
    di, dj = np.meshgrid(np.arange(-n, n + 1), np.arange(-n, n + 1))
    disk = np.hypot(di, dj) * H <= STITCH[0] / 2 + H + 1e-9
    silk_lines = silkscreen(layout)[0] + silkscreen_bottom(layout)
    seg = np.array(silk_lines) if silk_lines else np.zeros((0, 4))
    holes = np.array(layout.holes)

    def fits(i, j):
        if not (n <= i < NXF - n and n <= j < NYF - n):
            return False
        if not all(cov[layer, j - n:j + n + 1, i - n:i + n + 1][disk].all() for layer in (0, 1)):
            return False
        x, y = XF[i], YF[j]
        if (np.hypot(holes[:, 0] - x, holes[:, 1] - y) - holes[:, 2] < STITCH[1] / 2 + WEB).any():
            return False
        if len(seg):
            dx, dy = seg[:, 2] - seg[:, 0], seg[:, 3] - seg[:, 1]
            t = np.clip(((x - seg[:, 0]) * dx + (y - seg[:, 1]) * dy) / np.maximum(dx * dx + dy * dy, 1e-12), 0, 1)
            if (np.hypot(seg[:, 0] + t * dx - x, seg[:, 1] + t * dy - y) < STITCH[1] / 2 + 0.2 + SILK_W / 2 + H).any():
                return False
        return True
    step, shift = int(round(STITCH_PITCH / H)), int(round(STITCH_SHIFT / H))
    # on the routing grid, whose places the drill file writes exactly (to the micrometre)
    tries = sorted(((a, b) for a in range(-shift, shift + 1, 2) for b in range(-shift, shift + 1, 2)),
                   key=lambda d: (math.hypot(*d), d))
    layout.stitches = []
    for j0 in range(step // 2, NYF, step):
        for i0 in range(step // 2, NXF, step):
            for a, b in tries:
                i, j = i0 + a, j0 + b
                if fits(i, j):
                    layout.via(XF[i], YF[j], *STITCH, g)
                    layout.stitches.append(layout.vias[-1])
                    holes = np.array(layout.holes)
                    break
    return layout.stitches


def route_all(log=None):
    global LAST
    layout = LAST = Layout()
    ways = wires()
    for n, (cls, width, ta, tb) in enumerate(ways):
        if n == len(ways) - 1:                              # the track that joins the two grounds
            layout.merge(layout.net[tb[0]], layout.net[ta[0]])
        if width < WIDTH["motor"]:
            # from wherever the copper laid so far has taken the start: the pad the wire names may be
            # walled in by now, and the 3.3 V of a driver is nearest at its switch
            roots = {layout.root(k) for k in ta}
            ta += tuple(k for k in sorted(layout.pads) if k not in ta and layout.root(k) in roots)
        before = len(layout.tracks), len(layout.vias)
        laid = layout.route(cls, width, ta, tb, BIAS.get((cls, width), BIAS.get(cls, (1.0, 1.0))))
        if log and not laid:
            log(f"  {cls:5s} {width:3.1f}  joined already      {layout.name(ta)} -> {layout.name(tb)}")
        elif log:
            new = layout.tracks[before[0]:]
            length = sum(math.hypot(t.x1 - t.x0, t.y1 - t.y0) for t in new)
            sides = "".join(sorted({"TB"[t.layer] for t in new}))
            log(f"  {cls:5s} {width:3.1f}  {length:6.1f} mm  {sides:2s} {len(layout.vias) - before[1]} vias  "
                f"{layout.name(ta)} -> {layout.name(tb)}")
    teardrops(layout)
    fill(layout)
    stitch(layout)
    return layout


# ---------------------------------------------------------------------------
# Silkscreen (top side only)
# ---------------------------------------------------------------------------
SILK_CLEAR = 0.15       # silkscreen to a solder mask opening
SILK_LAND = 0.2         # between two letters
SILK_VALUE = {"C1": "100U", "C2": "100U", "D1": "B5819W", "R1": "4K7", "R2": "330R",
              "R3": "100K", "R4": "22K", "C3": "100N"}
SILK_FRAME = 0.35       # from a surface-mount part's pads to the frame drawn around them
SILK_NAME = {"D1": (-1, 0), "R1": (1, 0), "R2": (1, 0), "R3": (0, -1), "R4": (-1, 0), "C3": (1, 0)}
                                                            # on which side of the part its name and value stand


def edge_depth(x, y):
    """How far inside the outline a point is; negative outside."""
    qx, qy = abs(x) - (L / 2 - CORNER_R), abs(y) - (W / 2 - CORNER_R)
    return CORNER_R - (math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0))


def _samples(x0, y0, x1, y1, step=0.1):
    n = max(1, int(math.ceil(math.hypot(x1 - x0, y1 - y0) / step)))
    return [(x0 + (x1 - x0) * t / n, y0 + (y1 - y0) * t / n) for t in range(n + 1)]


class Silk:
    """Outlines, which give way to the pads they cross, and texts, which are
    moved to the nearest free place."""

    def __init__(self, layout, layer=0):
        import lettering
        self.font, self.layer = lettering, layer
        keep = []                                           # x, y, half w, half h, radius
        for pad in layout.pads.values():
            if layer in pad.layers:
                g = MASK + SILK_CLEAR + SILK_W / 2
                keep.append((pad.x, pad.y, 0, 0, pad.w / 2 + g) if pad.shape == "c"
                            else (pad.x, pad.y, pad.w / 2 + g, pad.h / 2 + g, 0))
        for x, y, r in layout.holes[:4]:
            keep.append((x, y, 0, 0, r + MOUNT_MASK + SILK_CLEAR + SILK_W / 2))
        for via in layout.vias:                             # covered by the mask, but the hole would break a letter
            keep.append((via.x, via.y, 0, 0, via.drill / 2 + 0.2 + SILK_W / 2))
        self.keep = np.array(keep)
        self.lines = []                                     # (x0, y0, x1, y1)
        self.boxes = []                                     # texts placed: (x0, x1, y0, y1)
        self.moved = []

    def _free(self, points):
        pts = np.array(points)
        a = self.keep
        dx = np.abs(pts[:, :1] - a[:, 0]) - a[:, 2]
        dy = np.abs(pts[:, 1:] - a[:, 1]) - a[:, 3]
        return (np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) - a[:, 4]).min(axis=1) > 0

    def outline(self, x0, y0, x1, y1):
        """A line, without the parts of it that would lie on a pad."""
        pts = _samples(x0, y0, x1, y1)
        ok = self._free(pts)
        start = None
        for n, good in enumerate(list(ok) + [False]):
            if good and start is None:
                start = n
            elif not good and start is not None:
                a, b = pts[start], pts[n - 1]
                if math.hypot(b[0] - a[0], b[1] - a[1]) >= 0.4:
                    self.lines.append((*a, *b))
                start = None

    def rect(self, x0, x1, y0, y1):
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            self.outline(*a, *b)

    def corners(self, x0, x1, y0, y1, leg=3.0):
        for cx, sx in ((x0, 1), (x1, -1)):
            for cy, sy in ((y0, 1), (y1, -1)):
                self.outline(cx, cy, cx + sx * leg, cy)
                self.outline(cx, cy, cx, cy + sy * leg)

    def circle(self, cx, cy, r, n=48):
        pts = [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]
        for a, b in zip(pts, pts[1:]):
            self.outline(*a, *b)

    def text(self, text, height, x, y, turned=False, reach=6.0):
        """`text` centred on (x, y) or as near to it as there is room, within `reach`."""
        strokes = self.font.strokes(text, height, SILK_W, SILK_LAND)
        if turned:
            strokes = [((-ay, ax), (-by, bx)) for (ax, ay), (bx, by) in strokes]
        if self.layer == 1:                                 # read from below: mirrored as seen from above
            strokes = [((-ax, ay), (-bx, by)) for (ax, ay), (bx, by) in strokes]
        w, h = self.font.width(text, height, SILK_W, SILK_LAND), height
        if turned:
            w, h = h, w
        pts = [p for a, b in strokes for p in _samples(*a, *b, step=0.15)]
        others = np.array([p for line in self.lines for p in _samples(*line, step=0.2)] or [(1e9, 1e9)])
        n = int(reach / 0.25)
        shifts = sorted(((math.hypot(i, j), i * 0.25, j * 0.25) for i in range(-n, n + 1) for j in range(-n, n + 1)))
        for dist, dx, dy in shifts:
            if dist * 0.25 > reach + 1e-9:
                break
            cx, cy = x + dx, y + dy
            box = (cx - w / 2 - 0.25, cx + w / 2 + 0.25, cy - h / 2 - 0.25, cy + h / 2 + 0.25)
            if any(box[0] < b[1] and b[0] < box[1] and box[2] < b[3] and b[2] < box[3] for b in self.boxes):
                continue
            if ((others[:, 0] > box[0]) & (others[:, 0] < box[1]) & (others[:, 1] > box[2]) & (others[:, 1] < box[3])).any():
                continue
            if min(edge_depth(sx, sy) for sx in box[:2] for sy in box[2:]) < EDGE:
                continue
            if not self._free([(cx + px, cy + py) for px, py in pts]).all():
                continue
            self.boxes.append(box)
            self.lines += [(cx + ax, cy + ay, cx + bx, cy + by) for (ax, ay), (bx, by) in strokes]
            if dist:
                self.moved.append((text, round(dx, 2), round(dy, 2)))
            return
        raise RuntimeError(f"no room on the silkscreen for {text!r} within {reach:g} mm of ({x:.1f}, {y:.1f})")


MOUNT_MASK = 0.15       # solder mask opening beyond a mounting hole
TERMINAL_SILK = ["B+", "SW", "SW", "B-"]                    # beside the terminal block's pins, as board.TERMINAL_PINS


def silkscreen(layout):
    """The top silkscreen as [(x0, y0, x1, y1)], all lines SILK_W wide."""
    s = Silk(layout)
    ex0, ex1, ey0, ey1 = B.esp_body()
    s.corners(ex0, ex1, ey0, ey1)
    for sy in (-1, 1):                                      # the two USB sockets
        yu = (ey0 + ey1) / 2 + sy * B.ESP_USB_OFFSET
        s.rect(ex0, ex0 + 3.2, yu - 3.6, yu + 3.6)
    for side in B.DRIVER_COL:
        s.corners(*B.driver_body(side))
    s.corners(*B.imu_body())
    s.rect(*B.CONVERTER)
    tx0, tx1, ty0, ty1 = B.terminal_body()
    s.rect(tx0, tx1, ty0, ty1)
    s.outline(B.terminal_face(1.2), ty0, B.terminal_face(1.2), ty1)     # the side the wires go in
    fx0, fx1, fy0, fy1 = B.fuse_holder_body()
    s.rect(fx0, fx1, fy0, fy1)

    for side in B.DRIVER_COL:                               # the switches' plastic, between their two rows of pads
        s.rect(*B.switch_body(side, B.SWITCH_PLASTIC))
    for ref, _value, _use, a, b, _fit in B.SMALL:
        if ref not in B.SMD:                                # the two electrolytic capacitors
            (ax, ay), (bx, by) = at(a), at(b)
            s.circle((ax + bx) / 2, (ay + by) / 2, B.CAN_D / 2)

    frame = {}                                              # surface-mount part: what is drawn around it
    for ref in B.SMD:
        (ax, ay), (bx, by), (pw, ph) = B.smd_pads(ref)
        m = SILK_FRAME
        x0, x1 = min(ax, bx) - pw / 2 - m, max(ax, bx) + pw / 2 + m
        y0, y1 = min(ay, by) - ph / 2 - m, max(ay, by) + ph / 2 + m
        s.rect(x0, x1, y0, y1)
        if ref.startswith("D"):                             # a second line at the striped end
            if ay == by:
                bar = x0 - 0.3 if ax < bx else x1 + 0.3
                s.outline(bar, y0, bar, y1)
                x0, x1 = min(x0, bar), max(x1, bar)
            else:
                bar = y0 - 0.3 if ay < by else y1 + 0.3
                s.outline(x0, bar, x1, bar)
                y0, y1 = min(y0, bar), max(y1, bar)
        frame[ref] = (x0, x1, y0, y1)

    y12, y17 = B.y(B.DRIVER_SIGNAL_ROW), B.y(B.DRIVER_POWER_ROW)
    front = B.y(B.MOTOR_ROW) + 3.0
    # what has to be right before the board works, first
    for pin, label in zip(B.TERMINAL_PINS, TERMINAL_SILK):
        s.text(label, 1.2, B.terminal_face(-1.5), B.POWER_PADS[pin][1], turned=True, reach=1.0)    # where its wire comes in
    s.text(f"F1 {B.FUSE_RATING}", 1.0, B.FUSE_X, fy0 - 1.3, reach=1.0)
    ax0, ax1, ay0, ay1 = B.esp_antenna()                    # above the board here: nothing tall, no wires
    s.corners(ax0, ax1, ay0, ay1, leg=2.0)
    s.text("ANTENNA", 1.0, (ax0 + ax1) / 2, (ay0 + ay1) / 2, turned=True, reach=2.0)
    for side in B.DRIVER_COL:
        col = B.DRIVER_COL[side]
        s.text("EN", 1.0, B.x(col), y12 + 1.9, reach=1.5)
        s.text("DIR", 1.0, B.x(col + 7), y12 + 1.9, reach=1.5)
        s.text("VMOT", 1.0, B.x(col) + 0.9, y17 + 1.9, reach=1.5)     # beyond its socket: the switch's pin 8 inside
        s.text("GND", 1.0, B.x(col + 7) - 0.4, y17 - 1.9, reach=1.5)
        bx0, bx1, by0, by1 = B.switch_body(side, B.SWITCH_PLASTIC)
        for way, wside, _holes, pa, _pb in switches():      # under the switch, on the pictures of the board
            if wside == side:
                s.text(way, 1.0, pa[0], by0 + 1.2, reach=1.0)
        s.text("1", 1.2, bx0 - 1.2, (by0 + by1) / 2, reach=1.5)                # the end of the switch's pin 1
        s.text(side.upper(), 1.0, (bx0 + bx1) / 2, (by0 + by1) / 2 + 0.2, reach=1.5)    # in the switch's outline,
        s.text("DRIVER", 1.0, (bx0 + bx1) / 2, (by0 + by1) / 2 + 1.8, reach=1.5)        # on two lines: 1 mm letters
        s.text(f"{side.upper()} MOTOR", 1.1, B.x(B.motor_cols(side)[0] + 1.5), front, reach=2.0)
    s.text("FRONT", 1.3, B.x(B.STRIP_COL), front, reach=2.0)
    for (row, pin) in zip(B.STRIP_ROWS, B.STRIP_PINS):
        s.text(pin, 1.0, B.x(B.STRIP_COL) + 1.5 + len(pin) * 0.45, B.y(row), reach=2.5)
    s.text("LED", 1.0, B.x(B.STRIP_COL) - 2.6, B.y(B.STRIP_ROWS[1]), reach=3.0)
    for name, (px, py) in B.CONVERTER_PADS.items():
        sx = 1 if px < (B.CONVERTER[0] + B.CONVERTER[1]) / 2 else -1
        s.text(name, 1.0, px + sx * (2.0 + len(name) * 0.45), py, reach=2.5)
    cx, cy = (B.CONVERTER[0] + B.CONVERTER[1]) / 2, (B.CONVERTER[2] + B.CONVERTER[3]) / 2
    s.text("5V CONVERTER", 1.3, cx, cy + 1.2, reach=4.0)
    s.text("SET TO 5V FIRST", 1.0, cx, cy - 1.2, reach=4.0)
    s.text("3V3", 1.0, B.x(B.ESP_COLS[1]), B.y(B.ESP_J1_ROW) - 1.9, reach=2.0)
    s.text("5V", 1.0, B.x(B.ESP_COLS[0] + 1), B.y(B.ESP_J1_ROW) - 1.9, reach=2.0)
    s.text("USB", 1.2, ex0 - 3.0, (ey0 + ey1) / 2, turned=True, reach=3.0)
    ix0, ix1, iy0, iy1 = B.imu_body()
    s.text("VCC", 1.0, B.x(B.IMU_COL), B.y(B.IMU_ROW) - 1.9, reach=2.5)
    s.text("INT", 1.0, B.x(B.IMU_COL + 7), B.y(B.IMU_ROW) - 1.9, reach=2.5)
    s.text("MPU6050", 1.3, (ix0 + ix1) / 2, (iy0 + iy1) / 2 - 1.0, reach=5.0)
    s.text("ESP32-S3-DEVKITC-1", 1.3, ex1 - 12.0, (ey0 + ey1) / 2 - 8.0, reach=8.0)
    # the surface-mount parts' names and values, beside them
    for ref, (_footprint, (cx, cy), _turn) in B.SMD.items():
        x0, x1, y0, y1 = frame[ref]
        label = f"{ref} {SILK_VALUE[ref]}"
        sx, sy = SILK_NAME[ref]
        half = s.font.width(label, 1.0, SILK_W, SILK_LAND) / 2
        s.text(label, 1.0, cx + sx * ((x1 - x0) / 2 + 0.7 + half), cy + sy * ((y1 - y0) / 2 + 1.2), reach=6.0)
        bx0, bx1, by0, by1 = s.boxes[-1]                    # where it found room: still this part's name?

        def away(other):
            ox0, ox1, oy0, oy1 = frame[other]
            return math.hypot(max(ox0 - bx1, bx0 - ox1, 0), max(oy0 - by1, by0 - oy1, 0))
        if min(B.SMD, key=away) != ref:
            raise RuntimeError(f"the silkscreen's {label!r} stands nearer to {min(B.SMD, key=away)} than to {ref}")
    for ref, _value, _use, a, b, _fit in B.SMALL:
        if ref not in B.SMD:
            (ax, ay), (bx, by) = at(a), at(b)
            away = -1 if a[0] < 12 else 1                   # towards the nearer side of the board
            s.text("+", 1.2, ax + away * 2.2, ay + (ay - by) * 0.9, reach=3.0)
            try:                                            # beside it, else right under it
                s.text(f"{ref} {SILK_VALUE[ref]}", 1.0, (ax + bx) / 2 + away * 6.5, (ay + by) / 2, reach=3.0)
            except RuntimeError:
                s.text(f"{ref} {SILK_VALUE[ref]}", 1.0, (ax + bx) / 2, min(ay, by) - B.CAN_D / 2 + 0.2, reach=3.0)
    s.text(f"ESP32 BALANCE BOT   REV {REV}", 1.5, 0.0, B.y(B.ESP_J3_ROW) - 3.3, reach=1.5)
    return s.lines, s.moved


def silkscreen_bottom(layout):
    """The bottom silkscreen, [(x0, y0, x1, y1)]: the side the pins are
    soldered on.  Each part's outline and name are printed there as well,
    so that whoever solders sees which pins belong to what, and the +
    of the two capacitors."""
    s = Silk(layout, layer=1)
    ex0, ex1, ey0, ey1 = B.esp_body()
    s.corners(ex0, ex1, ey0, ey1)
    for side in B.DRIVER_COL:
        s.corners(*B.driver_body(side))
    s.corners(*B.imu_body())
    s.rect(*B.CONVERTER)
    s.rect(*B.terminal_body())
    s.rect(*B.fuse_holder_body())
    for ref, _value, _use, a, b, _fit in B.SMALL:
        if ref not in B.SMD:
            (ax, ay), (bx, by) = at(a), at(b)
            s.circle((ax + bx) / 2, (ay + by) / 2, B.CAN_D / 2)
    s.text("SOLDER SIDE", 1.5, 0.0, B.y(B.ESP_J3_ROW) - 3.3, reach=2.0)
    for pin, label in zip(B.TERMINAL_PINS, TERMINAL_SILK):
        s.text(label, 1.2, B.terminal_face(-1.5), B.POWER_PADS[pin][1], turned=True, reach=1.0)
    fx0, fx1, fy0, fy1 = B.fuse_holder_body()
    s.text("FUSE", 1.2, (fx0 + fx1) / 2, (fy0 + fy1) / 2, turned=True, reach=3.0)
    s.text("ESP32", 1.5, (ex0 + ex1) / 2, (ey0 + ey1) / 2, reach=8.0)
    y12, y17 = B.y(B.DRIVER_SIGNAL_ROW), B.y(B.DRIVER_POWER_ROW)
    for side in B.DRIVER_COL:
        dx0, dx1, _dy0, _dy1 = B.driver_body(side)
        s.text(f"{side.upper()} DRIVER", 1.2, (dx0 + dx1) / 2, (y12 + y17) / 2, reach=4.0)
        s.text(f"{side.upper()} MOTOR", 1.1, B.x(B.motor_cols(side)[0] + 1.5), B.y(B.MOTOR_ROW) + 2.2, reach=2.0)
    ix0, ix1, iy0, iy1 = B.imu_body()
    s.text("IMU", 1.3, (ix0 + ix1) / 2, (iy0 + iy1) / 2 - 1.0, reach=5.0)
    s.text("LED", 1.0, B.x(B.STRIP_COL) - 2.6, B.y(B.STRIP_ROWS[1]), reach=3.0)
    cx, cy = (B.CONVERTER[0] + B.CONVERTER[1]) / 2, (B.CONVERTER[2] + B.CONVERTER[3]) / 2
    s.text("5V CONVERTER", 1.3, cx, cy, reach=4.0)
    for ref, _value, _use, a, b, _fit in B.SMALL:
        if ref not in B.SMD:
            (ax, ay), (bx, by) = at(a), at(b)
            away = -1 if a[0] < 12 else 1
            s.text("+", 1.2, ax + away * 2.2, ay + (ay - by) * 0.9, reach=3.0)
            s.text(ref, 1.0, (ax + bx) / 2 - away * 4.5, (ay + by) / 2, reach=3.0)
    return s.lines


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------
class Gerber:
    """An RS-274X file of round and rectangular flashes and round-ended lines.
    Millimetres, six decimals, origin at the board's lower left corner."""

    def __init__(self, function, polarity="Positive"):
        self.function, self.polarity = function, polarity
        self.apertures, self.body, self.current = {}, [], None

    def _select(self, spec):
        code = self.apertures.setdefault(spec, 10 + len(self.apertures))
        if code != self.current:
            self.body.append(f"D{code}*")
            self.current = code

    @staticmethod
    def _xy(x, y):
        return f"X{int(round((x + L / 2) * 1e6))}Y{int(round((y + W / 2) * 1e6))}"

    def flash(self, x, y, w, h=None):
        self._select(("C", round(w, 4)) if h is None else ("R", round(w, 4), round(h, 4)))
        self.body.append(self._xy(x, y) + "D03*")

    def line(self, x0, y0, x1, y1, w):
        self._select(("C", round(w, 4)))
        self.body.append(self._xy(x0, y0) + "D02*")
        self.body.append(self._xy(x1, y1) + "D01*")

    def text(self):
        out = [f"G04 #@! TF.GenerationSoftware,esp32-balance-bot,pcb.py,{REV}*",
               f"G04 #@! TF.FileFunction,{self.function}*",
               f"G04 #@! TF.FilePolarity,{self.polarity}*",
               f"G04 {NAME} rev {REV}: {self.function}*",
               "%FSLAX46Y46*%", "%MOMM*%", "%LPD*%", "G01*"]
        for spec, code in sorted(self.apertures.items(), key=lambda item: item[1]):
            dims = "X".join(f"{v:.6f}" for v in spec[1:])
            out.append(f"%ADD{code}{spec[0]},{dims}*%")
        return "\n".join(out + self.body + ["M02*"]) + "\n"


def drill_file(holes, plated):
    """An Excellon file of [(x, y, diameter)]."""
    sizes = sorted({round(d, 3) for _x, _y, d in holes})
    kind = "Plated,1,2,PTH" if plated else "NonPlated,1,2,NPTH"
    out = ["M48", f"; {NAME} rev {REV}: {'plated' if plated else 'not plated'} holes, mm",
           f"; #@! TF.FileFunction,{kind}", "FMAT,2", "METRIC"]
    out += [f"T{n}C{d:.3f}" for n, d in enumerate(sizes, 1)]
    out += ["%", "G90", "G05"]
    for n, d in enumerate(sizes, 1):
        out.append(f"T{n}")
        for x, y, hd in sorted(holes, key=lambda hole: (hole[1], hole[0])):
            if round(hd, 3) == d:
                out.append(f"X{x + L / 2:.3f}Y{y + W / 2:.3f}")
    return "\n".join(out + ["T0", "M30"]) + "\n"


def outline_points(per_corner=24):
    out = []
    for k, (sx, sy) in enumerate(((1, -1), (1, 1), (-1, 1), (-1, -1))):
        cx, cy = sx * (L / 2 - CORNER_R), sy * (W / 2 - CORNER_R)
        for n in range(per_corner + 1):
            a = math.radians(-90 + 90 * k + 90 * n / per_corner)
            out.append((round(cx + CORNER_R * math.cos(a), 6), round(cy + CORNER_R * math.sin(a), 6)))
    return out + out[:1]


FILES = {       # what each file is, in the order of the list in hardware/pcb/README.md
    "F_Cu.gtl": "top copper", "B_Cu.gbl": "bottom copper",
    "F_Mask.gts": "top solder mask", "B_Mask.gbs": "bottom solder mask",
    "F_Paste.gtp": "top solder paste: the pads of the surface-mount parts, for the assembler's stencil",
    "F_Silkscreen.gto": "top silkscreen", "B_Silkscreen.gbo": "bottom silkscreen: the parts' names on the side their pins are soldered on",
    "Edge_Cuts.gm1": "board outline",
    "PTH.drl": "plated holes", "NPTH.drl": "holes without plating (the four M3 holes)",
}


def fabrication_files(layout, silk, silk_bottom):
    """{file name: text} for the board house."""
    copper = [Gerber("Copper,L1,Top"), Gerber("Copper,L2,Bot")]
    mask = [Gerber("Soldermask,Top", "Negative"), Gerber("Soldermask,Bot", "Negative")]
    paste = Gerber("Paste,Top")
    for pad in layout.pads.values():
        if pad.paste:                                       # the pad's own size: the assembler shrinks it for the stencil
            paste.flash(pad.x, pad.y, pad.w, pad.h)
        for layer in pad.layers:
            round_ = pad.shape == "c"
            copper[layer].flash(pad.x, pad.y, pad.w, None if round_ else pad.h)
            mask[layer].flash(pad.x, pad.y, pad.w + 2 * MASK, None if round_ else pad.h + 2 * MASK)
    for via in layout.vias:                                 # no mask opening: vias are covered
        for layer in (0, 1):
            copper[layer].flash(via.x, via.y, via.pad)
    for t in layout.tracks + layout.teardrops + layout.fill:
        copper[t.layer].line(t.x0, t.y0, t.x1, t.y1, t.w)
    mount = layout.holes[:4]
    for x, y, r in mount:
        for layer in (0, 1):
            mask[layer].flash(x, y, 2 * (r + MOUNT_MASK))
    legend, legend_bottom = Gerber("Legend,Top"), Gerber("Legend,Bot")
    for line in silk:
        legend.line(*line, SILK_W)
    for line in silk_bottom:
        legend_bottom.line(*line, SILK_W)
    edge = Gerber("Profile,NP")
    pts = outline_points()
    for a, b in zip(pts, pts[1:]):
        edge.line(*a, *b, 0.1)
    plated = [(p.x, p.y, p.drill) for p in layout.pads.values() if p.drill] + [(v.x, v.y, v.drill) for v in layout.vias]
    texts = [copper[0].text(), copper[1].text(), mask[0].text(), mask[1].text(), paste.text(), legend.text(), legend_bottom.text(), edge.text(),
             drill_file(plated, True), drill_file([(x, y, 2 * r) for x, y, r in mount], False)]
    return {f"{NAME}-{name}": text for name, text in zip(FILES, texts)}


def write(out, log=print):
    """Routes the board and writes the fabrication files into `out`/gerbers
    and as one archive for uploading.  Returns the layout."""
    layout = route_all()
    silk, moved = silkscreen(layout)
    silk_bottom = silkscreen_bottom(layout)
    files = fabrication_files(layout, silk, silk_bottom)
    folder = out / "gerbers"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        if old.name not in files:
            old.unlink()
    for name, text in files.items():
        (folder / name).write_text(text, encoding="ascii")
    archive = out / f"{NAME}-pcb-rev{REV}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():                    # fixed dates: the same board gives the same archive
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, text)
    length = sum(math.hypot(t.x1 - t.x0, t.y1 - t.y0) for t in layout.tracks)
    log(f"  {L:g} x {W:g} mm, 2 layers, {len(layout.pads)} pads, {len(layout.tracks)} track pieces "
        f"({length:.0f} mm), {len(layout.vias)} vias, {len(layout.fill)} pieces of ground fill, "
        f"{len(silk)} + {len(silk_bottom)} silkscreen lines")
    log(f"  {len(files)} files in {folder}, archive {archive.name} ({archive.stat().st_size / 1000:.0f} kB)")
    return layout


def build(root, render=True, log=print):
    """Writes the board under `root`/hardware/pcb, reads the files back and
    checks them, draws the two pictures into `root`/docs/img and writes the
    files for an assembled order (pcbassembly.py).  Returns the checks that
    failed, as text."""
    import pcbcheck
    write(root / "hardware/pcb", log)
    failed = []
    for text, value, ok in pcbcheck.check(root / "hardware/pcb/gerbers"):
        log(f"  {'ok  ' if ok else 'FAIL'} {text}: {value}")
        if not ok:
            failed.append(f"circuit board: {text} = {value}")
    if render:
        for path in pcbcheck.render(root / "hardware/pcb/gerbers", root / "docs/img"):
            log(f"  {path}")
    import pcbassembly                          # the parts list and drawing for an assembled order
    return failed + pcbassembly.build(root, render, log)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=REPO, help="write hardware/pcb and docs/img under this folder")
    ap.add_argument("--no-render", action="store_true", help="skip the two pictures")
    args = ap.parse_args()
    print("Circuit board")
    return 1 if build(args.out, not args.no_render) else 0


if __name__ == "__main__":
    sys.exit(main())
