"""Reads the circuit board's fabrication files back and checks them.

pcb.py writes the Gerber and drill files; nothing here looks at how it
routed the board.  The files are parsed again, and what they describe is
compared with

  - the connections board.py lists (the same list the perfboard's wire
    table is drawn from): every net joined, no two nets touching, no
    copper joined to nothing, and no copper across a switch
  - the design rules a board house asks for: distance between the copper
    of two nets, copper around each hole, board between holes, copper and
    holes to the edge, solder mask openings, silkscreen off the pads
  - what an assembler's machine needs: the surface-mount parts' pads on
    top, no hole in them, solder paste on them and nowhere else
  - the robot: mounting holes on the shelf's posts, room to the shelf's walls

render() draws the two pictures in docs/img from the same parsed files.
"""
import math
import re
from pathlib import Path

import numpy as np

import board as B
import params as P
import pcb

EPS = 1e-6
SURFACE_HOLE = 0.3      # a hole this near a surface-mount pad would draw the solder off it


# ---------------------------------------------------------------------------
# Reading the files
# ---------------------------------------------------------------------------
def read_gerber(path):
    """The file as flashes ("c", x, y, r), ("r", x, y, half w, half h) and
    lines ("s", x0, y0, x1, y1, r), in the file's own millimetres."""
    apertures, out, current, x, y = {}, [], None, 0.0, 0.0
    seen = set()
    for cmd in path.read_text(encoding="ascii").replace("%", "").replace("\n", "").split("*"):
        if not cmd or cmd.startswith("G04"):
            continue
        if cmd in ("FSLAX46Y46", "MOMM", "LPD", "G01"):
            seen.add(cmd)
            continue
        if cmd == "M02":
            seen.add(cmd)
            break
        m = re.fullmatch(r"ADD(\d+)([CR]),([\d.]+)(?:X([\d.]+))?", cmd)
        if m:
            apertures[int(m[1])] = (m[2], float(m[3]), float(m[4] or m[3]))
            continue
        m = re.fullmatch(r"D(\d+)", cmd)
        if m and int(m[1]) >= 10:
            current = apertures[int(m[1])]
            continue
        m = re.fullmatch(r"(?:X(-?\d+))?(?:Y(-?\d+))?D0([123])", cmd)
        if not m:
            raise ValueError(f"{path.name}: {cmd!r} is not understood")
        nx = int(m[1]) / 1e6 if m[1] else x
        ny = int(m[2]) / 1e6 if m[2] else y
        if m[3] == "1":
            if current[0] != "C":
                raise ValueError(f"{path.name}: a line drawn with a rectangle")
            out.append(("s", x, y, nx, ny, current[1] / 2))
        elif m[3] == "3":
            out.append(("c", nx, ny, current[1] / 2) if current[0] == "C" else ("r", nx, ny, current[1] / 2, current[2] / 2))
        x, y = nx, ny
    missing = {"FSLAX46Y46", "MOMM", "M02"} - seen
    if missing:
        raise ValueError(f"{path.name}: no {', '.join(sorted(missing))}")
    return out


def read_drill(path):
    """The file as [(x, y, diameter)]."""
    tools, out, current, header, metric = {}, [], None, True, False
    for line in path.read_text(encoding="ascii").splitlines():
        line = line.strip()
        if not line or line.startswith(";"):
            continue
        if header:
            m = re.fullmatch(r"T(\d+)C([\d.]+)", line)
            if m:
                tools[int(m[1])] = float(m[2])
            elif line == "METRIC":
                metric = True
            elif line == "%":
                header = False
            elif line not in ("M48", "FMAT,2"):
                raise ValueError(f"{path.name}: {line!r} is not understood")
            continue
        m = re.fullmatch(r"T(\d+)", line)
        if m:
            current = tools.get(int(m[1]))
            continue
        m = re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)", line)
        if m:
            out.append((float(m[1]), float(m[2]), current))
        elif line not in ("G90", "G05", "M30"):
            raise ValueError(f"{path.name}: {line!r} is not understood")
    if not metric:
        raise ValueError(f"{path.name}: not in millimetres")
    return out


def _moved(shape, dx, dy):
    if shape[0] == "s":
        return ("s", shape[1] + dx, shape[2] + dy, shape[3] + dx, shape[4] + dy, shape[5])
    return (shape[0], shape[1] + dx, shape[2] + dy) + tuple(shape[3:])


class Board:
    """Everything in the files, moved so that the outline's centre is the origin."""

    def __init__(self, folder):
        def path(ending):
            found = sorted(folder.glob(f"*{ending}"))
            if len(found) != 1:
                raise ValueError(f"{folder}: {len(found)} files end in {ending}")
            return found[0]

        self.edge = read_gerber(path("Edge_Cuts.gm1"))
        xs = [v for s in self.edge for v in (s[1], s[3])]
        ys = [v for s in self.edge for v in (s[2], s[4])]
        self.size = (max(xs) - min(xs), max(ys) - min(ys))
        dx, dy = -(max(xs) + min(xs)) / 2, -(max(ys) + min(ys)) / 2
        self.edge = [_moved(s, dx, dy) for s in self.edge]
        self.copper = [[_moved(s, dx, dy) for s in read_gerber(path(e))] for e in ("F_Cu.gtl", "B_Cu.gbl")]
        self.mask = [[_moved(s, dx, dy) for s in read_gerber(path(e))] for e in ("F_Mask.gts", "B_Mask.gbs")]
        self.paste = [_moved(s, dx, dy) for s in read_gerber(path("F_Paste.gtp"))]
        self.silk = [[_moved(s, dx, dy) for s in read_gerber(path(e))] for e in ("F_Silkscreen.gto", "B_Silkscreen.gbo")]
        self.plated = [(x + dx, y + dy, d) for x, y, d in read_drill(path("-PTH.drl"))]
        self.unplated = [(x + dx, y + dy, d) for x, y, d in read_drill(path("NPTH.drl"))]


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------
def _point_segment(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    n = dx * dx + dy * dy
    t = 0.0 if n == 0 else min(1.0, max(0.0, ((px - ax) * dx + (py - ay) * dy) / n))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def _segments(a, b):
    """Distance between the segments a and b, each (x0, y0, x1, y1)."""
    ax, ay, bx, by = a
    cx, cy, dx, dy = b
    o1 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    o2 = (bx - ax) * (dy - ay) - (by - ay) * (dx - ax)
    o3 = (dx - cx) * (ay - cy) - (dy - cy) * (ax - cx)
    o4 = (dx - cx) * (by - cy) - (dy - cy) * (bx - cx)
    if o1 * o2 < 0 and o3 * o4 < 0:
        return 0.0
    return min(_point_segment(ax, ay, *b), _point_segment(bx, by, *b),
               _point_segment(cx, cy, *a), _point_segment(dx, dy, *a))


def _spine(shape):
    if shape[0] == "c":
        return (shape[1], shape[2], shape[1], shape[2]), shape[3]
    return shape[1:5], shape[5]


def gap(p, q):
    """Distance between two shapes; zero or less when they touch."""
    if p[0] == "r" and q[0] == "r":
        return math.hypot(max(abs(p[1] - q[1]) - p[3] - q[3], 0.0), max(abs(p[2] - q[2]) - p[4] - q[4], 0.0))
    if p[0] == "r":
        p, q = q, p
    seg, r = _spine(p)
    if q[0] != "r":
        other, r2 = _spine(q)
        return _segments(seg, other) - r - r2
    x0, x1, y0, y1 = q[1] - q[3], q[1] + q[3], q[2] - q[4], q[2] + q[4]
    if (x0 <= seg[0] <= x1 and y0 <= seg[1] <= y1) or (x0 <= seg[2] <= x1 and y0 <= seg[3] <= y1):
        return -r
    sides = ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0))
    return min(_segments(seg, side) for side in sides) - r


def _box(shape, grow=0.0):
    if shape[0] == "c":
        return shape[1] - shape[3] - grow, shape[1] + shape[3] + grow, shape[2] - shape[3] - grow, shape[2] + shape[3] + grow
    if shape[0] == "r":
        return shape[1] - shape[3] - grow, shape[1] + shape[3] + grow, shape[2] - shape[4] - grow, shape[2] + shape[4] + grow
    r = shape[5] + grow
    return min(shape[1], shape[3]) - r, max(shape[1], shape[3]) + r, min(shape[2], shape[4]) - r, max(shape[2], shape[4]) + r


def _near(shapes, others, reach):
    """Pairs (i, j) of shapes[i] and others[j] whose boxes come within `reach`."""
    a = np.array([_box(s, reach / 2) for s in shapes])
    b = np.array([_box(s, reach / 2) for s in others])
    for i in range(len(a)):
        hit = (a[i, 0] <= b[:, 1]) & (b[:, 0] <= a[i, 1]) & (a[i, 2] <= b[:, 3]) & (b[:, 2] <= a[i, 3])
        for j in np.nonzero(hit)[0]:
            yield i, int(j)


def _width(shape):
    return 2 * min(shape[3], shape[4]) if shape[0] == "r" else 2 * shape[-1]


def _waist(p, q):
    """How wide the copper is where two touching shapes join: the narrower of
    the two when one's centre line reaches the other's, less when only their
    round ends overlap."""
    w = min(_width(p), _width(q))
    if p[0] == "r" and q[0] == "r":
        return w
    if p[0] == "r":
        p, q = q, p
    seg, r = _spine(p)
    if q[0] == "r":
        if any(gap(("c", x, y, 0.0), q) <= EPS for x, y in (seg[:2], seg[2:])):
            return w
        h = -gap(p, q)                                       # how far the round end reaches into the rectangle
        return min(w, 2 * math.sqrt(max(0.0, r * r - (r - h) ** 2))) if h < r else w
    other, r2 = _spine(q)
    d = _segments(seg, other)
    if d <= EPS or d <= abs(r - r2):
        return w
    a = (d * d + r * r - r2 * r2) / (2 * d)
    return min(w, 2 * math.sqrt(max(0.0, r * r - a * a)))


def _reaches(shape, x, y, reach):
    x0, x1, y0, y1 = _box(shape, reach)
    return x0 <= x <= x1 and y0 <= y <= y1


def _depth(shape):
    """How far inside the outline the shape's outermost point is."""
    if shape[0] == "r":
        return min(pcb.edge_depth(shape[1] + sx * shape[3], shape[2] + sy * shape[4]) for sx in (-1, 1) for sy in (-1, 1))
    seg, r = _spine(shape)
    return min(pcb.edge_depth(seg[0], seg[1]), pcb.edge_depth(seg[2], seg[3])) - r


class _Sets:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, i):
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def join(self, i, j):
        self.parent[self.find(j)] = self.find(i)


# ---------------------------------------------------------------------------
# What board.py says
# ---------------------------------------------------------------------------
def _key(pos):
    return round(pos[0], 3), round(pos[1], 3)


def _pos(point):
    """Where a point of board.py is on this board: a pad's name, or a hole,
    which for a surface-mount part stands for the pad of that end."""
    return _key(B.place(point))


def surface_pads():
    """{pad position: (part, width, height)} of the surface-mount parts, the
    DIP switches among them."""
    out = {}
    for ref in B.SMD:
        a, b, (w, h) = B.smd_pads(ref)
        out[_key(a)] = out[_key(b)] = (ref, w, h)
    for side, ref in B.SWITCH_REF.items():
        for pos in B.switch_pins(side):
            out[_key(pos)] = (ref, *B.SWITCH_PAD)
    return out


def expected():
    """({pad position: name}, [positions that are one net]) from board.py:
    the perfboard's holes and wires, with the terminal block, the fuse holder
    and board.power_links() in place of the battery holes and their wires,
    and a switch in each wire to a driver's step-size pins and between its
    RESET and SLEEP: the two sides of each way are two nets."""
    battery = set(B.BATTERY_PLUS) | set(B.BATTERY_MINUS)
    pos = _pos
    names = {}
    for hole, label in B.occupied().items():
        if hole not in battery:
            names[pos(hole)] = label
    for ref, _value, _use, a, b, _fit in B.SMALL:           # R3's first leg stands in a battery hole there
        names.setdefault(pos(a), ref)
    for name in B.CONVERTER_PADS:
        names[pos(name)] = f"converter {name}"
    for name in B.POWER_PADS:
        names[pos(name)] = B.POWER_NAMES[name]
    wires, rail, reset = [], {}, []
    for side in B.DRIVER_COL:
        ways = B.switch_pads(side)
        for (way, a, b), pin in zip(ways, B.SWITCH_PINS):
            names[pos(a)], names[pos(b)] = f"{side} switch {way} a", f"{side} switch {way} b"
            wires.append([B.driver_hole(side, pin), a])                 # the driver's pin to its side of the switch
            if way == "RS":
                wires.append([b, B.driver_hole(side, "SLP")])
                reset.append([B.driver_hole(side, pin), B.driver_hole(side, "SLP")])
            else:
                rail[B.driver_hole(side, pin)] = b                      # what the perfboard wires to the pin ends here
        wires.append([b for way, _a, b in ways if way != "RS"])
    order = sorted(names)
    index = {k: n for n, k in enumerate(order)}
    sets = _Sets(len(order))
    for _net, points in B.links():
        if not B.on_perfboard_only(points) and points not in reset:
            wires.append([rail.get(point, point) for point in points])
    wires += [starts + goals for _net, starts, goals, _load in B.power_links() + [B.GROUND_JOIN]] + [list(end) for end in B.FUSE_ENDS]
    for points in wires:
        for a, b in zip(points, points[1:]):
            sets.join(index[pos(a)], index[pos(b)])
    groups = {}
    for k in order:
        groups.setdefault(sets.find(index[k]), []).append(k)
    return names, list(groups.values())


# ---------------------------------------------------------------------------
# The checks
# ---------------------------------------------------------------------------
def check(folder):
    """[(what, value found, whether it passes)]"""
    out = []

    def rule(text, value, ok):
        out.append((text, value, bool(ok)))

    b = Board(Path(folder))
    names, groups = expected()
    surface = surface_pads()

    # --- the outline, and the robot it has to fit ---
    off = max(abs(pcb.edge_depth(*p)) for s in b.edge for p in ((s[1], s[2]), (s[3], s[4])))
    closed = all(abs(s[3] - t[1]) < EPS and abs(s[4] - t[2]) < EPS for s, t in zip(b.edge, b.edge[1:] + b.edge[:1]))
    rule("outline: one closed line, the size in params.py", f"{b.size[0]:.2f} x {b.size[1]:.2f} mm",
         closed and off < 0.01 and abs(b.size[0] - P.FAB_PCB_L) < 0.01 and abs(b.size[1] - P.FAB_PCB_W) < 0.01)
    want = sorted((sx * P.PCB_HOLE_DX / 2, sy * P.PCB_HOLE_DY / 2) for sx in (-1, 1) for sy in (-1, 1))
    got = sorted((round(x, 3), round(y, 3)) for x, y, _d in b.unplated)
    rule("mounting holes: four, on the shelf's posts, for M3", ", ".join(sorted({f"{d:g} mm" for *_xy, d in b.unplated})),
         got == want and all(3.1 <= d <= 3.4 for *_xy, d in b.unplated))
    to_wall = P.SHELF_DEPTH / 2 - P.SHELF_WALL_T - b.size[1] / 2
    to_flange = P.SHELF_L / 2 - P.FLANGE_T - b.size[0] / 2
    rule("room between the board and the shelf's walls and flanges (>= 1 mm)",
         f"{to_wall:.1f} and {to_flange:.1f} mm", min(to_wall, to_flange) >= 1.0)

    # --- holes ---
    holes = [(x, y, d, True) for x, y, d in b.plated] + [(x, y, d, False) for x, y, d in b.unplated]
    at_hole = {_key((x, y)): d for x, y, d in b.plated}
    missing = [names[k] for k in names if k not in surface and at_hole.get(k, 0) < 0.8]
    sizes = {}
    for _x, _y, d, _plated in holes:
        sizes[d] = sizes.get(d, 0) + 1
    rule("a plated hole for every pin and lead of board.py", f"{len(names) - len(surface)} pads" if not missing
         else f"none for {missing[:3]}", not missing)
    rule("drill sizes (smallest >= 0.3 mm)", ", ".join(f"{n} x {d:g}" for d, n in sorted(sizes.items())), min(sizes) >= 0.3)
    web = min(math.hypot(p[0] - q[0], p[1] - q[1]) - p[2] / 2 - q[2] / 2
              for i, p in enumerate(holes) for q in holes[i + 1:])
    rule(f"board left between two holes (>= {pcb.WEB:g} mm)", f"{web:.2f} mm", web >= pcb.WEB - EPS)
    to_edge = min(pcb.edge_depth(x, y) - d / 2 for x, y, d, _plated in holes)
    rule("hole to the board's edge (>= 1 mm)", f"{to_edge:.2f} mm", to_edge >= 1.0)

    # --- copper: what is joined to what ---
    shapes = [(layer, s) for layer in (0, 1) for s in b.copper[layer]]
    start = [0, len(b.copper[0])]
    sets = _Sets(len(shapes))
    close, joint = [], {}                                   # joint: how wide two touching pieces meet
    for layer in (0, 1):
        cu = b.copper[layer]
        for i, j in _near(cu, cu, pcb.CLEAR_MIN + 0.02):
            if i < j:
                d = gap(cu[i], cu[j])
                if d <= EPS:
                    sets.join(start[layer] + i, start[layer] + j)
                    joint[(start[layer] + i, start[layer] + j)] = _waist(cu[i], cu[j])
                elif d < pcb.CLEAR_MIN - EPS:
                    close.append((d, start[layer] + i, start[layer] + j))

    def at_point(x, y):
        """The copper, on both sides, that covers a point."""
        probe = ("c", x, y, 0.0)
        return [n for n, (_layer, s) in enumerate(shapes) if _reaches(s, x, y, 0.0) and gap(probe, s) <= EPS]

    barrel = {}
    for x, y, d in b.plated:
        here = at_point(x, y)
        barrel[_key((x, y))] = here
        for n in here[1:]:
            sets.join(here[0], n)
            # through the hole's plating, and that on either side: a track that ends in the hole meets the pin itself
            joint[(min(here[0], n), max(here[0], n))] = 99.0
    for k in surface:                                       # a part's end sits on the top copper there, the pad first
        here = [n for n in at_point(*k) if shapes[n][0] == 0]
        barrel[k] = sorted(here, key=lambda n: shapes[n][1][0] != "r")

    # --- the pads of the parts a machine places ---
    wrong = []
    for k, (ref, w, h) in sorted(surface.items()):
        flat = [shapes[n][1] for n in barrel[k] if shapes[n][1][0] == "r" and _key(shapes[n][1][1:3]) == k]
        if not any(abs(2 * s[3] - w) < 1e-3 and abs(2 * s[4] - h) < 1e-3 for s in flat):
            wrong.append(f"{ref}: no {w:g} x {h:g} mm pad at {k}")
        if any(_key(s[1:3]) == k for s in b.copper[1] if s[0] != "s"):
            wrong.append(f"{ref}: a pad on the bottom at {k}")
        for x, y, d, _plated in holes:
            if gap(("c", x, y, d / 2), ("r", *k, w / 2, h / 2)) < SURFACE_HOLE - EPS:
                wrong.append(f"{ref}: a hole at ({x:.1f}, {y:.1f}) in or beside its pad")
    rule(f"surface-mount parts: their pads on the top, of the footprint's size, no hole within {SURFACE_HOLE:g} mm",
         f"{len(surface)} pads of {len(set(v[0] for v in surface.values()))} parts" if not wrong else "; ".join(wrong[:3]),
         not wrong)
    wrong = [f"none on {surface[k][0]} at {k}" for k in sorted(surface)
             if not any(s[0] == "r" and _key(s[1:3]) == k and 0.6 * surface[k][1] <= 2 * s[3] <= surface[k][1] + 1e-3
                        and 0.6 * surface[k][2] <= 2 * s[4] <= surface[k][2] + 1e-3 for s in b.paste)]
    wrong += [f"paste at ({s[1]:.1f}, {s[2]:.1f}), where no part is placed" for s in b.paste if _key(s[1:3]) not in surface]
    rule("solder paste: on every pad of a surface-mount part, no larger than the pad, and nowhere else",
         f"{len(b.paste)} openings" if not wrong else "; ".join(wrong[:3]), not wrong and len(b.paste) == len(surface))

    # Two pieces that only graze each other are a short between two nets, but
    # no connection within one: a net counts as joined through joints at
    # least as wide as the narrowest track allowed.
    solid = _Sets(len(shapes))
    for (i, j), w in joint.items():
        if w >= pcb.TRACK_MIN - EPS:
            solid.join(i, j)
    problems, net_of, owner = [], {}, {}
    for group in groups:
        found = {sets.find(barrel[k][0]) for k in group if barrel.get(k)}
        if len({solid.find(barrel[k][0]) for k in group if barrel.get(k)}) > 1 or any(not barrel.get(k) for k in group):
            first = solid.find(barrel[group[0]][0]) if barrel.get(group[0]) else None
            loose = [names[k] for k in group if not barrel.get(k) or solid.find(barrel[k][0]) != first]
            problems.append(f"{names[group[0]]} not joined to {', '.join(loose[:3])}")
        for root in found:
            if root in owner and owner[root] is not group:
                problems.append(f"{names[group[0]]} joined to {names[owner[root][0]]}")
            owner[root] = group
        for k in group:
            net_of[k] = group
    loose = {sets.find(n) for n in range(len(shapes))} - set(owner)
    if loose:
        s = shapes[sorted(loose)[0]][1]
        problems.append(f"{len(loose)} pieces of copper joined to no pin, one at ({s[1]:.1f}, {s[2]:.1f})")
    wired = sum(1 for g in groups if len(g) > 1)
    rule(f"connections: every net of board.py joined by >= {pcb.TRACK_MIN:g} mm of copper, none joined to another, none left over",
         f"{wired} nets, {len(groups) - wired} pins on their own" if not problems else "; ".join(problems[:4]), not problems)

    # --- copper: distances ---
    close = [(d, i, j) for d, i, j in close if sets.find(i) != sets.find(j)]
    worst = min((d for d, _i, _j in close), default=None)
    apart = min((gap(b.copper[layer][i], b.copper[layer][j])
                 for layer in (0, 1) for i, j in _near(b.copper[layer], b.copper[layer], 0.6)
                 if i < j and sets.find(start[layer] + i) != sets.find(start[layer] + j)), default=9.9)
    rule(f"copper of two nets apart (>= {pcb.CLEAR_MIN:g} mm)", f"{apart:.3f} mm" + (f", {len(close)} places closer" if close else ""),
         worst is None and apart >= pcb.CLEAR_MIN - EPS)
    lines = [s for _layer, s in shapes if s[0] == "s"]
    narrow = min(_width(s) for s in lines)
    rule(f"narrowest track (>= {pcb.TRACK_MIN:g} mm)", f"{narrow:.2f} mm", narrow >= pcb.TRACK_MIN - EPS)
    inside = min(_depth(s) for _layer, s in shapes)
    rule(f"copper to the board's edge (>= {pcb.EDGE:g} mm)", f"{inside:.2f} mm", inside >= pcb.EDGE - EPS)
    ring, off_centre = 9.9, 0
    for x, y, d in b.plated:
        for layer in (0, 1):
            pad = [shapes[n][1] for n in barrel[_key((x, y))]
                   if shapes[n][0] == layer and shapes[n][1][0] != "s" and abs(shapes[n][1][1] - x) < EPS and abs(shapes[n][1][2] - y) < EPS]
            if not pad:
                off_centre += 1
            else:
                ring = min(ring, (max(_width(s) for s in pad) - d) / 2)
    rule(f"copper around each plated hole, on both sides (>= {pcb.RING_MIN:g} mm)",
         f"{ring:.2f} mm" + (f", {off_centre} holes without a pad" if off_centre else ""), ring >= pcb.RING_MIN - EPS and not off_centre)
    stray = 9.9
    for x, y, d, plated in holes:
        here = barrel.get(_key((x, y))) if plated else None
        mine = sets.find(here[0]) if here else None
        probe = ("c", x, y, d / 2)
        for n, (_layer, s) in enumerate(shapes):
            if _reaches(s, x, y, d / 2 + 1.5) and (mine is None or sets.find(n) != mine):
                stray = min(stray, gap(probe, s) - (0.0 if plated else 0.75))
    rule("hole to the copper of another net (>= 0.25 mm; 1 mm around a mounting hole)", f"{stray:.2f} mm", stray >= 0.25 - EPS)

    # --- copper: how wide the supply is all the way ---
    def narrowest(a, b_):
        """The widest way from pad a to pad b: the width of its narrowest
        piece or joint.  The pads themselves do not count."""
        if not barrel.get(a) or not barrel.get(b_):
            return 0.0
        ends = set(barrel[a]) | set(barrel[b_])

        def wide(n):
            return 99.0 if n in ends else _width(shapes[n][1])

        s2 = _Sets(len(shapes))
        for w, i, j in sorted(((min(wide(i), wide(j), w), i, j) for (i, j), w in joint.items()), reverse=True):
            s2.join(i, j)
            if s2.find(barrel[a][0]) == s2.find(barrel[b_][0]):
                return w
        return 0.0

    pad = _pos
    d = B.driver_hole
    (bat_a, _bat_b), (sw_a, _sw_b) = B.FUSE_ENDS
    motor, where = min([(narrowest(pad("BAT+"), pad(bat_a)), "BAT+ to the fuse"),
                        (narrowest(pad(sw_a), pad("SW1")), "the fuse to SW1")] +
                       [(narrowest(pad(terminal), pad(d(side, pin))), f"{terminal} to the {side} driver's {pin}")
                        for side in B.DRIVER_COL for terminal, pin in (("SW2", "VMOT"), ("BAT-", "GND"))])
    rule("motor supply: narrowest copper from the battery's terminals through the fuse and the switch to a driver "
         f"(>= {pcb.WIDTH['motor']:g} mm)", f"{motor:.1f} mm" + ("" if motor >= pcb.WIDTH["motor"] - EPS else f", {where}"),
         motor >= pcb.WIDTH["motor"] - EPS)
    part = {ref: (a, b_) for ref, _value, _use, a, b_, _fit in B.SMALL}
    logic = min(narrowest(pad(a), pad(b_)) for a, b_ in (
        ("SW2", "IN+"), ("BAT-", "IN-"), ("OUT+", part["D1"][1]),
        (part["D1"][0], B.esp_hole("5V")), ("OUT-", B.esp_hole("GND")),
        (part["D1"][0], (B.STRIP_COL, B.STRIP_ROWS[0])), ("OUT-", (B.STRIP_COL, B.STRIP_ROWS[2]))))
    rule(f"5 V supply and its ground: narrowest copper (>= {pcb.WIDTH['signal']:g} mm, where it passes between two pins)",
         f"{logic:.1f} mm", logic >= pcb.WIDTH["signal"] - EPS)

    # --- solder mask ---
    wrong, opened, covered = [], 0, 0
    for layer in (0, 1):
        openings = {(_key((s[1], s[2])), s[0]): s for s in b.mask[layer]}
        used = set()
        for s in b.copper[layer]:
            if s[0] == "s":
                continue
            k = _key((s[1], s[2]))
            via = k in at_hole and k not in names
            o = openings.get((k, s[0]))
            if via:
                covered += 1
                if o:
                    wrong.append(f"via at {k} is open")
                continue
            opened += 1
            used.add((k, s[0]))
            if not o or any(abs(o[n] - s[n] - pcb.MASK) > 1e-3 for n in range(3, len(s))):
                wrong.append(f"pad at {k}")
        for k, kind in set(openings) - used:
            if not any(abs(k[0] - x) < EPS and abs(k[1] - y) < EPS and openings[(k, kind)][3] > d / 2 for x, y, d in b.unplated):
                wrong.append(f"opening at {k} over no pad")
    rule(f"solder mask: open {pcb.MASK:g} mm around every pad, closed over the vias",
         f"{opened} pads open, {covered // 2} vias covered" if not wrong else "; ".join(wrong[:3]), not wrong)

    # --- silkscreen ---
    for side, (silk, mask) in zip(("top", "bottom"), zip(b.silk, b.mask)):
        thin = min(_width(s) for s in silk)
        on_pad = min((gap(silk[i], mask[j]) for i, j in _near(silk, mask, 0.4)), default=9.9)
        in_board = min(_depth(s) for s in silk)
        rule(f"{side} silkscreen: lines >= {pcb.SILK_W:g} mm, >= 0.1 mm from every pad, >= 0.4 mm inside the edge",
             f"{thin:.2f}, {on_pad:.2f} and {in_board:.2f} mm", thin >= pcb.SILK_W - EPS and on_pad >= 0.1 - EPS and in_board >= 0.4)
    return out


# ---------------------------------------------------------------------------
# Pictures
# ---------------------------------------------------------------------------
PAGE = (255, 255, 255)
MASK_GREEN = (22, 92, 58)
TRACK_GREEN = (40, 128, 82)
GOLD = (214, 178, 92)
BARE = (196, 178, 128)
SILK = (244, 246, 240)
SCALE = 16              # pixels per millimetre in the picture; drawn at twice that
MARGIN = 3.0


def _draw(draw, shapes, px, fill, k):
    """k: pixels to the millimetre."""
    for s in shapes:
        if s[0] == "c":
            (x, y), r = px(s[1], s[2]), s[3] * k
            draw.ellipse([x - r, y - r, x + r, y + r], fill=fill)
        elif s[0] == "r":
            (x, y), w, h = px(s[1], s[2]), s[3] * k, s[4] * k
            draw.rectangle([x - w, y - h, x + w, y + h], fill=fill)
        else:
            a, b, r = px(s[1], s[2]), px(s[3], s[4]), s[5] * k
            draw.line([a, b], fill=fill, width=max(1, int(round(2 * r))))
            for x, y in (a, b):
                draw.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def picture(b, layer, scale=SCALE, margin=MARGIN, page=PAGE):
    """One side of the Board b as a picture, `scale` pixels to the millimetre:
    layer 0 the top, 1 the bottom as seen from below.  `page` is the colour
    around the board and in its holes."""
    from PIL import Image, ImageDraw

    k = 2 * scale
    size = (int(round((b.size[0] + 2 * margin) * k)), int(round((b.size[1] + 2 * margin) * k)))
    flip = -1 if layer else 1

    def px(x, y):
        return (flip * x + b.size[0] / 2 + margin) * k, (b.size[1] / 2 + margin - y) * k

    def layer_of(shapes):
        img = Image.new("L", size, 0)
        _draw(ImageDraw.Draw(img), shapes, px, 255, k)
        return img

    board = Image.new("L", size, 0)
    ImageDraw.Draw(board).polygon([px(s[1], s[2]) for s in b.edge], fill=255)
    copper, opening = layer_of(b.copper[layer]), layer_of(b.mask[layer])
    img = Image.new("RGB", size, page)
    img.paste(MASK_GREEN, mask=board)
    img.paste(TRACK_GREEN, mask=copper)
    img.paste(BARE, mask=opening)
    both = Image.new("L", size, 0)
    both.paste(copper, mask=opening)
    img.paste(GOLD, mask=both)
    silk = layer_of(b.silk[layer])
    silk.paste(0, mask=opening)
    img.paste(SILK, mask=silk)
    holes = layer_of([("c", x, y, d / 2) for x, y, d in b.plated + b.unplated])
    img.paste(page, mask=holes)
    outside = Image.eval(board, lambda v: 255 - v)
    img.paste(page, mask=outside)
    return img.resize((size[0] // 2, size[1] // 2), Image.LANCZOS)


def render(folder, img_dir):
    """Draws the top and the bottom of the board, as the files describe them."""
    b = Board(Path(folder))
    out = []
    for layer, name in ((0, "pcb_top.png"), (1, "pcb_bottom.png")):
        Path(img_dir).mkdir(parents=True, exist_ok=True)
        picture(b, layer).save(Path(img_dir) / name, optimize=True)
        out.append(Path(img_dir) / name)
    return out
