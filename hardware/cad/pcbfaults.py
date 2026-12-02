#!/usr/bin/env python3
"""Proves that pcbcheck.py can fail: breaks the circuit board's fabrication
files one fault at a time and looks whether a check notices.

    python hardware/cad/pcbfaults.py        # about a minute; exit code 1 if a fault gets through

The faults: every track piece taken away in turn, a track across every pair
of neighbouring pins of two nets, a track stopping just short of the next
pin, tracks and pads made too thin, holes moved, missing, added or drilled
the wrong size, copper to the edge, a broken or resized outline, solder mask
opened or closed in the wrong place, silkscreen on a pad, files cut short;
and for the parts a machine places and the switches: a track across each
part's two pads and across each way of each switch, a pad of the wrong
size, missing or drilled through, solder paste missing, too large or where
no part goes.

A track piece whose removal changes nothing must be copper that is there
twice: drawn again by another connection of the same net, or on the other
side between the same two plated holes; or it closes a loop, its two ends
still joined by other copper of its net on the same side, or through the
plated holes and stitching vias by the copper of both sides (the one
ground, filled on both sides, joins many of its tracks' ends twice).  The script
checks that as well and counts the loops apart.
The ground fill's rows and the teardrops are not removed one by one: they
overlap other copper of their net, so each is there to spare by design.

The repository's files are not touched; the faults are made in a copy.
"""
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pcb  # noqa: E402
import pcbcheck  # noqa: E402

WORK = Path(tempfile.mkdtemp(prefix="pcbfaults-"))
LAYOUT = pcb.write(WORK / "made", log=lambda _text: None)
SRC = WORK / "made/gerbers"
TMP = WORK / "broken"
N = pcb.NAME + "-"
OX, OY = pcb.L / 2, pcb.W / 2                                # the files' origin is the board's corner
FILL = {(("F_Cu.gtl", "B_Cu.gbl")[t.layer], *(round((v + o) * 1e4) for v, o in ((t.x0, OX), (t.y0, OY), (t.x1, OX), (t.y1, OY))))
        for t in LAYOUT.fill + LAYOUT.teardrops}             # ground fill and teardrops: there to spare
FILL -= {(("F_Cu.gtl", "B_Cu.gbl")[t.layer], *(round((v + o) * 1e4) for v, o in ((t.x0, OX), (t.y0, OY), (t.x1, OX), (t.y1, OY))))
         for t in LAYOUT.tracks}                             # a spoke along a track: the track is still tested


def fresh():
    if TMP.exists():
        shutil.rmtree(TMP)
    shutil.copytree(SRC, TMP)


def lines(name):
    return (TMP / (N + name)).read_text().split("\n")


def put(name, ls):
    (TMP / (N + name)).write_text("\n".join(ls))


def failed():
    try:
        return [text for text, _value, ok in pcbcheck.check(TMP) if not ok]
    except Exception as e:  # a file the reader refuses counts as noticed
        return [f"refused: {e}"]


def um(v):
    return str(round(v * 1e6))


def add_copper(name, x0, y0, x1, y1, w):
    ls = lines(name)
    i = max(n for n, l in enumerate(ls) if l.startswith("%ADD"))
    ls.insert(i + 1, f"%ADD98C,{w:.6f}*%")
    end = ls.index("M02*")
    ls[end:end] = ["D98*", f"X{um(x0)}Y{um(y0)}D02*", f"X{um(x1)}Y{um(y1)}D01*"]
    put(name, ls)


def add_flash(name, x, y, d):
    ls = lines(name)
    i = max(n for n, l in enumerate(ls) if l.startswith("%ADD"))
    ls.insert(i + 1, f"%ADD98C,{d:.6f}*%")
    end = ls.index("M02*")
    ls[end:end] = ["D98*", f"X{um(x)}Y{um(y)}D03*"]
    put(name, ls)


def flashes(name, aperture=None):
    """(line number, x, y, aperture) of every flash."""
    out, cur = [], None
    for n, l in enumerate(lines(name)):
        m = re.fullmatch(r"D(\d+)\*", l)
        if m:
            cur = int(m[1])
        m = re.fullmatch(r"X(-?\d+)Y(-?\d+)D03\*", l)
        if m and (aperture is None or cur == aperture):
            out.append((n, int(m[1]) / 1e6, int(m[2]) / 1e6, cur))
    return out


def tracks(name):
    """(line number of the move, of the draw) of every drawn piece."""
    ls = lines(name)
    return [(n, n + 1) for n, l in enumerate(ls[:-1]) if l.endswith("D02*") and ls[n + 1].endswith("D01*")]


def holes(name):
    out, tool = [], None
    for n, l in enumerate(lines(name)):
        if re.fullmatch(r"T\d+", l):
            tool = l
        m = re.fullmatch(r"X([\d.]+)Y([\d.]+)", l)
        if m:
            out.append((n, float(m[1]), float(m[2]), tool))
    return out


results = []


def case(what, expect, mutate):
    fresh()
    mutate()
    bad = failed()
    hit = any(expect in b for b in bad)
    results.append((what, expect, hit, bad))
    print(("caught " if hit else "MISSED ") + what + "  ->  " + ("; ".join(b[:44] for b in bad) or "nothing failed"), flush=True)


# --- the files as made must pass -------------------------------------------------------------------------------
fresh()
assert failed() == [], failed()
print("the files as made pass every check")

# --- opens: take away each track piece in turn ----------------------------------------------------------------------
def joined_around(b, layer, q):
    """Whether the two ends of piece q are joined by the copper left on that side."""
    cu = b.copper[layer]
    sets = pcbcheck._Sets(len(cu))
    for i, j in pcbcheck._near(cu, cu, 0.02):
        if i < j and pcbcheck.gap(cu[i], cu[j]) <= 1e-6:
            sets.join(i, j)
    ends = [{sets.find(n) for n, s_ in enumerate(cu) if pcbcheck.gap(("c", x - OX, y - OY, 0.0), s_) <= 1e-6}
            for x, y in (q[:2], q[2:])]
    return bool(ends[0] & ends[1])


def joined_through(b, q):
    """Whether the two ends of piece q are joined by the copper left on both sides, through the
    plated holes (pins and vias): on one ground with a fill on both sides, a ground track may be."""
    cu = b.copper[0] + b.copper[1]
    n0 = len(b.copper[0])
    sets = pcbcheck._Sets(len(cu))
    for layer, off in ((0, 0), (1, n0)):
        for i, j in pcbcheck._near(b.copper[layer], b.copper[layer], 0.02):
            if i < j and pcbcheck.gap(b.copper[layer][i], b.copper[layer][j]) <= 1e-6:
                sets.join(off + i, off + j)
    for x, y, _d in b.plated:
        here = [n for n, s_ in enumerate(cu) if s_[0] != "s" and abs(s_[1] - x) < 1e-3 and abs(s_[2] - y) < 1e-3]
        for n in here[1:]:
            sets.join(here[0], n)
    ends = [{sets.find(n) for n, s_ in enumerate(cu) if pcbcheck.gap(("c", x - OX, y - OY, 0.0), s_) <= 1e-6}
            for x, y in (q[:2], q[2:])]
    return bool(ends[0] & ends[1])


def piece(ls, a):
    m, n = re.match(r"X(-?\d+)Y(-?\d+)", ls[a]), re.match(r"X(-?\d+)Y(-?\d+)", ls[a + 1])
    return (int(m[1]) / 1e6, int(m[2]) / 1e6, int(n[1]) / 1e6, int(n[2]) / 1e6)


for layer in ("F_Cu.gtl", "B_Cu.gbl"):
    fresh()
    base = lines(layer)
    all_tracks = [(a, b_) for a, b_ in tracks(layer) if (layer, *(round(v * 1e4) for v in piece(base, a))) not in FILL]
    quiet, doubled, loops = [], [], []
    for a, b_ in all_tracks:
        ls = list(base)
        del ls[a:b_ + 1]
        put(layer, ls)
        bad = failed()
        if not bad:
            # not noticed: is the piece's copper still there, drawn a second time or on the other side?
            q = piece(base, a)
            b2 = pcbcheck.Board(TMP)
            n = 9
            covered = 0
            for k in range(n + 1):
                x, y = q[0] + (q[2] - q[0]) * k / n - OX, q[1] + (q[3] - q[1]) * k / n - OY
                probe = ("c", x, y, 0.0)
                own = any(pcbcheck.gap(probe, s_) <= 1e-6 for s_ in b2.copper[0 if layer.startswith("F") else 1])
                other = any(pcbcheck.gap(probe, s_) <= 1e-6 for s_ in b2.copper[1 if layer.startswith("F") else 0])
                covered += own or (other and k in (0, n))
            if covered == n + 1:
                doubled.append(q)
            elif all(any(pcbcheck.gap(("c", x - OX, y - OY, 0.0), s_) <= 1e-6 for s_ in b2.copper[1 if layer.startswith("F") else 0])
                     for x, y in (q[:2], q[2:])):
                doubled.append(q)                            # both ends are plated holes joined on the other side too
            elif joined_around(b2, 0 if layer.startswith("F") else 1, q) or joined_through(b2, q):
                loops.append(q)
            else:
                quiet.append(q)
    put(layer, base)
    results.append((f"{layer}: each of {len(all_tracks)} track pieces removed in turn", "connections", not quiet, [str(q) for q in quiet]))
    print(("caught " if not quiet else "MISSED ") + f"{layer}: each of {len(all_tracks)} track pieces removed in turn: "
          f"{len(all_tracks) - len(quiet) - len(doubled) - len(loops)} noticed, {len(doubled)} are copper that is there twice, "
          f"{len(loops)} close a loop, {len(quiet)} not noticed")
    for q in loops:
        print("     loop:", q)
    for q in quiet:
        print("    ", q, f"length {((q[0]-q[2])**2 + (q[1]-q[3])**2) ** 0.5:.2f}")

# --- shorts and near misses: every pair of neighbouring pins of two different nets ------------------------------------
names, groups = pcbcheck.expected()
net = {k: n for n, g in enumerate(groups) for k in g}
ox, oy = OX, OY
surface = pcbcheck.surface_pads()
keys = sorted(k for k in names if k not in surface)        # the pins in holes; the parts on pads have their own faults below
pairs = [(p, q) for i, p in enumerate(keys) for q in keys[i + 1:]
         if abs(abs(p[0] - q[0]) + abs(p[1] - q[1]) - 2.54) < 0.01 and net[p] != net[q]]
print(f"{len(pairs)} pairs of neighbouring pins on different nets")
for layer in ("F_Cu.gtl", "B_Cu.gbl"):
    quiet = 0
    for p, q in pairs:
        fresh()
        add_copper(layer, p[0] + ox, p[1] + oy, q[0] + ox, q[1] + oy, 0.4)
        if not any("connections" in x for x in failed()):
            quiet += 1
            print("    short not noticed", layer, names[p], names[q])
    results.append((f"{layer}: a 0.4 mm track across each of {len(pairs)} pairs of neighbouring pins", "connections", quiet == 0, []))
    print(("caught " if not quiet else "MISSED ") + f"{layer}: a track across each of {len(pairs)} pairs of neighbouring pins, {quiet} not noticed")
    quiet = 0
    for p, q in pairs:
        fresh()
        ux, uy = (q[0] - p[0]) / 2.54, (q[1] - p[1]) / 2.54
        reach = 2.54 - 0.8 - 0.12 - 0.2                      # the stub's round end stops 0.12 mm from a 1.6 mm pad
        add_copper(layer, p[0] + ox, p[1] + oy, p[0] + ox + ux * reach, p[1] + oy + uy * reach, 0.4)
        bad = failed()
        if not any("copper of two nets apart" in x or "connections" in x for x in bad):
            quiet += 1
            print("    near miss not noticed", layer, names[p], names[q], bad)
    results.append((f"{layer}: a stub ending 0.12 mm (or less) from the next pin's pad, {len(pairs)} places", "apart", quiet == 0, []))
    print(("caught " if not quiet else "MISSED ") + f"{layer}: a stub ending 0.12 mm or less from the next pin's pad, {len(pairs)} places, {quiet} not noticed")
fresh()
fl = flashes("F_Cu.gtl")
pads = [(x, y) for _n, x, y, _a in fl]
sx, sy = pairs[0][0][0] + ox, pairs[0][0][1] + oy

# --- widths --------------------------------------------------------------------------------------------------------
def thin(name, old, new):
    ls = lines(name)
    hit = [n for n, l in enumerate(ls) if l.startswith("%ADD") and l.endswith(f"C,{old:.6f}*%")]
    assert hit, (name, old)
    ls[hit[0]] = ls[hit[0]].replace(f"{old:.6f}", f"{new:.6f}")
    put(name, ls)


case("the 0.4 mm tracks drawn 0.25 mm wide (top)", "narrowest track", lambda: thin("F_Cu.gtl", 0.4, 0.25))
case("the 0.4 mm tracks drawn 0.25 mm wide (bottom)", "narrowest track", lambda: thin("B_Cu.gbl", 0.4, 0.25))


def narrow_draws(name, d, w):
    """Lines drawn with the round aperture of diameter d get the width w; the pads flashed with it stay."""
    ls = lines(name)
    code = next(int(re.match(r"%ADD(\d+)", l)[1]) for l in ls if l.startswith("%ADD") and l.endswith(f"C,{d:.6f}*%"))
    i = max(n for n, l in enumerate(ls) if l.startswith("%ADD"))
    out, cur = [], None
    for n, l in enumerate(ls):
        m = re.fullmatch(r"D(\d+)\*", l)
        if m:
            cur = int(m[1])
        if cur == code and l.endswith("D02*"):
            out.append("D97*")
            out.append(l)
            continue
        if cur == code and l.endswith("D03*"):
            out.append(f"D{code}*")
        out.append(l)
        if n == i:
            out.append(f"%ADD97C,{w:.6f}*%")
    put(name, out)


case("the 2 mm motor supply tracks drawn 1.4 mm wide", "motor supply", lambda: narrow_draws("B_Cu.gbl", 2.0, 1.4))
case("the 1 mm power tracks drawn 0.3 mm wide (both layers)", "5 V supply",
     lambda: (narrow_draws("B_Cu.gbl", 1.0, 0.3), narrow_draws("F_Cu.gtl", 1.0, 0.3)))

# --- pads and holes ---------------------------------------------------------------------------------------------
case("the round 1.6 mm pads made 1.3 mm (top)", "copper around each plated hole", lambda: thin("F_Cu.gtl", 1.6, 1.3))


def move_hole(name, pick, dx, dy):
    ls = lines(name)
    hs = holes(name)
    n, x, y, _t = hs[pick % len(hs)]
    ls[n] = f"X{x + dx:.3f}Y{y + dy:.3f}"
    put(name, ls)


def drop_hole(name, pick):
    ls = lines(name)
    hs = holes(name)
    del ls[hs[pick % len(hs)][0]]
    put(name, ls)


case("one plated hole 0.35 mm off its pad", "copper around each plated hole", lambda: move_hole("PTH.drl", 40, 0.35, 0.0))
case("one plated hole missing", "a plated hole for every pin", lambda: drop_hole("PTH.drl", 60))
case("one via's hole missing", "copper", lambda: drop_hole("PTH.drl", 2))
case("one mounting hole 1 mm off", "mounting holes", lambda: move_hole("NPTH.drl", 1, 1.0, 0.0))
case("one mounting hole missing", "mounting holes", lambda: drop_hole("NPTH.drl", 2))


def retool(name, old, new):
    put(name, [l.replace(old, new) if l.startswith("T") else l for l in lines(name)])


case("mounting holes drilled 2.5 mm", "mounting holes", lambda: retool("NPTH.drl", "C3.200", "C2.500"))
case("via holes drilled 0.2 mm", "drill sizes", lambda: retool("PTH.drl", "T1C0.400", "T1C0.200"))
case("header holes drilled 1.4 mm", "copper around each plated hole", lambda: retool("PTH.drl", "C1.000", "C1.400"))


def add_hole(name, x, y):
    ls = lines(name)
    hs = holes(name)
    ls.insert(hs[0][0], f"X{x:.3f}Y{y:.3f}")
    put(name, ls)


fresh()
h0 = holes("PTH.drl")[50]
case("an extra 0.4 mm hole 1.1 mm beside a pin (0.4 mm of board between them)", "board left between two holes", lambda: add_hole("PTH.drl", h0[1] + 1.1, h0[2]))
fresh()
ta, tb = tracks("B_Cu.gbl")[len(tracks("B_Cu.gbl")) // 2]
la, lb = lines("B_Cu.gbl")[ta], lines("B_Cu.gbl")[tb]
ma, mb = re.match(r"X(-?\d+)Y(-?\d+)", la), re.match(r"X(-?\d+)Y(-?\d+)", lb)
mx, my = (int(ma[1]) + int(mb[1])) / 2e6, (int(ma[2]) + int(mb[2])) / 2e6
case("an extra plated hole through the middle of a track", "hole", lambda: add_hole("PTH.drl", mx, my))
case("an extra not plated hole through the middle of a track", "hole", lambda: add_hole("NPTH.drl", mx, my))

# --- the parts a machine places, and the switches -------------------------------------------------------------------
def across(what, ends, layers):
    """A 0.4 mm track between each pair of `ends` in turn: every one must be noticed as a wrong connection."""
    for layer in layers:
        quiet = 0
        for label, p, q in ends:
            fresh()
            add_copper(layer, p[0] + ox, p[1] + oy, q[0] + ox, q[1] + oy, 0.4)
            if not any("connections" in x for x in failed()):
                quiet += 1
                print("    short not noticed", layer, label)
        results.append((f"{layer}: {what}, {len(ends)} places", "connections", quiet == 0, []))
        print(("caught " if not quiet else "MISSED ") + f"{layer}: {what}, {len(ends)} places, {quiet} not noticed")


across("a track across the two pads of each surface-mount part",
       [(ref, *pcb.B.smd_pads(ref)[:2]) for ref in pcb.B.SMD], ("F_Cu.gtl",))
across("a track across each way of each switch (the way closed for good)",
       [(f"{side} {way}", pcb.B.place(a), pcb.B.place(b)) for side in pcb.B.DRIVER_COL
        for way, a, b in pcb.B.switch_pads(side)], ("F_Cu.gtl",))


def resize(name, old, new):
    """The rectangular aperture `old` (w, h) becomes `new`."""
    ls = lines(name)
    was, now = (f"R,{w:.6f}X{h:.6f}*%" for w, h in (old, new))
    hit = [n for n, l in enumerate(ls) if l.startswith("%ADD") and l.endswith(was)]
    assert hit, (name, old)
    ls[hit[0]] = ls[hit[0]].replace(was, now)
    put(name, ls)


def drop_at(name, x, y):
    ls = lines(name)
    hit = [n for n, fx, fy, _a in flashes(name) if abs(fx - x - ox) < 1e-3 and abs(fy - y - oy) < 1e-3]
    assert hit, (name, x, y)
    del ls[hit[0]]
    put(name, ls)


chip = pcb.B.smd_pads("R1")
(c0x, c0y), chip_size = chip[0], chip[2]
case("the chip resistors' pads 0.9 mm wide instead of 1.2", "surface-mount parts",
     lambda: resize("F_Cu.gtl", chip_size, (0.9, chip_size[1])))
case("one pad of R1 missing", "surface-mount parts", lambda: drop_at("F_Cu.gtl", c0x, c0y))
case("a pad of R1 on the bottom as well", "surface-mount parts", lambda: add_flash("B_Cu.gbl", c0x + ox, c0y + oy, 1.2))
case("a plated hole through a pad of R1", "surface-mount parts", lambda: add_hole("PTH.drl", c0x + ox, c0y + oy))
case("a via's hole 0.2 mm beside a pad of R1", "surface-mount parts",
     lambda: add_hole("PTH.drl", c0x + ox, c0y + oy + chip_size[1] / 2 + 0.2 + 0.2))
case("no solder paste on one pad of R1", "solder paste", lambda: drop_at("F_Paste.gtp", c0x, c0y))
case("solder paste on a pin's pad, where no part is placed", "solder paste", lambda: add_flash("F_Paste.gtp", sx, sy, 1.0))
case("solder paste openings larger than the chips' pads", "solder paste",
     lambda: resize("F_Paste.gtp", chip_size, (chip_size[0] + 0.3, chip_size[1] + 0.3)))

# --- edge and outline -----------------------------------------------------------------------------------------------
fresh()
edge_pad = min(pads, key=lambda p: p[1])
case("a stub from a pad to 0.2 mm from the edge", "copper to the board's edge",
     lambda: add_copper("F_Cu.gtl", edge_pad[0], edge_pad[1], edge_pad[0], 0.2 + 0.2, 0.4))


def drop_outline():
    ls = lines("Edge_Cuts.gm1")
    n = [i for i, l in enumerate(ls) if l.endswith("D01*")][10]
    ls[n] = ls[n].replace("D01*", "D02*")
    put("Edge_Cuts.gm1", ls)


def scale_outline(k):
    ls = lines("Edge_Cuts.gm1")
    out = []
    for l in ls:
        m = re.fullmatch(r"X(-?\d+)Y(-?\d+)(D0[12]\*)", l)
        out.append(f"X{round(int(m[1]) * k)}Y{m[2]}{m[3]}" if m else l)
    put("Edge_Cuts.gm1", out)


case("a gap in the outline", "outline", drop_outline)
case("the outline 3 % wider", "outline", lambda: scale_outline(1.03))

# --- solder mask -------------------------------------------------------------------------------------------------
fresh()
via = holes("PTH.drl")[0]
case("the mask opened over a via (top)", "solder mask", lambda: add_flash("F_Mask.gts", via[1], via[2], 0.9))
case("the mask opened over a via (bottom)", "solder mask", lambda: add_flash("B_Mask.gbs", via[1], via[2], 0.9))


def drop_flash(name, pick):
    ls = lines(name)
    fl_ = flashes(name)
    del ls[fl_[pick % len(fl_)][0]]
    put(name, ls)


case("one pad left covered by the mask (top)", "solder mask", lambda: drop_flash("F_Mask.gts", 30))
case("one pad left covered by the mask (bottom)", "solder mask", lambda: drop_flash("B_Mask.gbs", 77))
case("mask openings the pad's own size (no margin)", "solder mask", lambda: thin("F_Mask.gts", 1.7, 1.6))
case("the mask opened over a track", "solder mask", lambda: add_flash("B_Mask.gbs", mx, my, 1.5))

# --- silkscreen ----------------------------------------------------------------------------------------------------
case("a silkscreen line across a pad", "silkscreen", lambda: add_copper("F_Silkscreen.gto", sx - 2, sy, sx + 2, sy, pcb.SILK_W))
case("a silkscreen line off the board's edge", "silkscreen", lambda: add_copper("F_Silkscreen.gto", 30, 1.0, 30, -1.0, pcb.SILK_W))
case("silkscreen lines 0.1 mm wide", "silkscreen", lambda: thin("F_Silkscreen.gto", pcb.SILK_W, 0.10))
case("a solder-side silkscreen line across a pad", "bottom silkscreen",
     lambda: add_copper("B_Silkscreen.gbo", sx - 2, sy, sx + 2, sy, pcb.SILK_W))

# --- a file the fabricator could not read ---------------------------------------------------------------------------
case("a copper file cut short (no end mark)", "refused", lambda: put("F_Cu.gtl", lines("F_Cu.gtl")[:200]))


def lose(name):
    (TMP / (N + name)).unlink()


case("the bottom copper file missing", "refused", lambda: lose("B_Cu.gbl"))
case("the solder paste file missing", "refused", lambda: lose("F_Paste.gtp"))

print()
missed = [r for r in results if not r[2]]
print(f"{len(results)} faults, {len(results) - len(missed)} caught, {len(missed)} missed")
for what, expect, _hit, bad in missed:
    print(f"  MISSED {what}: wanted '{expect}', failed: {bad}")
shutil.rmtree(WORK)
sys.exit(1 if missed else 0)
