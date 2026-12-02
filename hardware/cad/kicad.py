#!/usr/bin/env python3
"""The circuit board of pcb.py as a KiCad project, for opening and changing it in KiCad.

    python hardware/cad/kicad.py              # writes hardware/kicad/
    python hardware/cad/kicad.py --out DIR

pcb.py stays the source of the board: it routes the tracks and writes the
Gerber files that go to the board house.  This file takes the same routed
layout (pcb.route_all()) and writes it out for KiCad 10:

  - balance-bot.kicad_pcb: every part as a footprint at its place, with the
    pads numbered as the parts list numbers them, every track and via with its
    net, the four mounting holes, the outline with its round corners and the
    two silkscreens of pcb.py, line for line, and its ground fill: the rows
    of 0.5 mm copper and the thermal spokes, as tracks in a group "ground fill"
  - balance-bot.kicad_sch: one sheet with a symbol for every part on the
    board, joined by net labels with the same names as the board's nets, so
    that KiCad's "Update PCB from schematic" and DRC's schematic parity check
    find nothing to change
  - balance-bot.pretty: the footprints, which the schematic names
  - balance-bot.kicad_pro, fp-lib-table: the design rules of pcb.py
    (pcbcheck.py checks the same numbers) and the footprint library

What is plugged into the board (the ESP32 board, the two drivers, the IMU
board) or pushed into it (the fuse) is not on it: the sockets, pins and holder
are.  The board has one ground, GND, which the motors' return and the logic
share (a track joins the converter's IN- and OUT-).  The ESP32 board's
other ground pin is copper of its own, GND_SENSE, for the battery reading:
the ESP32 board joins it to GND, so KiCad sees two ground nets.

The files are written in KiCad 8's format and, when kicad-cli is found,
upgraded to the format of the installed KiCad, so that KiCad does not ask to
save them in its own format the first time they are opened.
"""
import argparse
import math
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import board as B  # noqa: E402
import pcb  # noqa: E402
import pcbassembly as A  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
NAME = "balance-bot"
LIB = NAME                                      # the project's own footprint library
OX, OY = 150.0, 100.0                           # where the board's centre lies on KiCad's page
KICAD = Path("/Applications/KiCad/KiCad.app/Contents")
KICAD_CLI = [KICAD / "MacOS/kicad-cli", Path("/usr/bin/kicad-cli"), Path("/usr/local/bin/kicad-cli")]
SYMBOLS = [KICAD / "SharedSupport/symbols", Path("/usr/share/kicad/symbols")]
MODELS = "${KICAD10_3DMODEL_DIR}"


def uid(*parts):
    """The same id for the same thing on every run: the files stay the same when the board does."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "balance-bot/" + "/".join(map(str, parts))))


def f(v):
    """A number as KiCad writes it."""
    v = round(v, 6) + 0.0
    return f"{v:.6f}".rstrip("0").rstrip(".") or "0"


def kx(x):
    return OX + x


def ky(y):                                      # pcb.py has y towards the front, KiCad y down the page
    return OY - y


def q(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


# ---------------------------------------------------------------------------
# Nets: the copper of pcb.py, named
# ---------------------------------------------------------------------------
NET_RULES = [   # a net that has this pad gets this name; the first rule that matches wins
    ("battery +", "BAT+"),
    ("switch, from the fuse", "BAT+_FUSED"),
    ("switch, to the motor supply", "VMOT"),
    ("converter OUT-", "GND"),
    ("R4 b", "GND_SENSE"),
    ("ESP32 J1 5V", "+5V"),
    ("converter OUT+", "+5V_CONV"),
    ("left driver VDD", "+3V3"),
    ("R3 b", "VBAT_SENSE"),
    ("left driver EN", "DRV_EN"),
    ("IMU SCL", "SCL"),
    ("IMU SDA", "SDA"),
    ("strip DIN", "LED_DIN"),
    ("ESP32 J1 16", "LED_DATA"),
]
for _side, _s in (("left", "L"), ("right", "R")):
    NET_RULES += [(f"{_side} driver {pin}", f"{pin}_{_s}") for pin in ("STEP", "DIR", "MS1", "MS2", "MS3", "RST", "SLP")]
    NET_RULES += [(f"{_side} motor {pin}", f"MOTOR_{_s}_{pin}") for pin in B.DRIVER_POWER[2:6]]


def net_names(layout):
    """{index into layout.nets: name}; the nets nothing leads to ("nc") are left out."""
    out = {}
    for n, (kind, members) in enumerate(layout.nets):
        if kind == "nc":
            continue
        names = {layout.pads[k].name for k in members}
        name = next((net for pad, net in NET_RULES if pad in names), None)
        if name is None:
            raise ValueError(f"no name for the {kind} net of {sorted(names)}: add one to NET_RULES")
        if "/" + name in out.values():
            raise ValueError(f"two nets called {name}")
        out[n] = "/" + name                       # as KiCad names the net of a label on the root sheet
    return out


# ---------------------------------------------------------------------------
# Footprints
# ---------------------------------------------------------------------------
# kind of part: (footprint name, symbol, 3D model, how the model lies: "row" pins down the page from pin 1,
# "x" pins along x from pin 1, "x-last" along x from the last pin, a number: turned that far, origin at the centre)
FOOTPRINTS = {
    "socket22": ("PinSocket_1x22_P2.54mm_Vertical", "Connector_Generic:Conn_01x22",
                 "Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x22_P2.54mm_Vertical.step", "row"),
    "socket8": ("PinSocket_1x08_P2.54mm_Vertical", "Connector_Generic:Conn_01x08",
                "Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x08_P2.54mm_Vertical.step", "row"),
    "pins4": ("PinHeader_1x04_P2.54mm_Vertical", "Connector_Generic:Conn_01x04",
              "Connector_PinHeader_2.54mm.3dshapes/PinHeader_1x04_P2.54mm_Vertical.step", "row"),
    "pins3": ("PinHeader_1x03_P2.54mm_Vertical", "Connector_Generic:Conn_01x03",
              "Connector_PinHeader_2.54mm.3dshapes/PinHeader_1x03_P2.54mm_Vertical.step", "row"),
    "pins8": ("PinHeader_1x08_P2.54mm_Vertical", "Connector_Generic:Conn_01x08",
              "Connector_PinHeader_2.54mm.3dshapes/PinHeader_1x08_P2.54mm_Vertical.step", "row"),
    "can": ("CP_Radial_D6.3mm_P2.54mm", "Device:C_Polarized",
            "Capacitor_THT.3dshapes/CP_Radial_D6.3mm_P2.50mm.step", "x"),
    "terminal": ("TerminalBlock_Phoenix_PT-1,5-4-3.5-H_1x04_P3.50mm_Horizontal", "Connector:Screw_Terminal_01x04",
                 "TerminalBlock_Phoenix.3dshapes/TerminalBlock_Phoenix_PT-1,5-4-3.5-H_1x04_P3.50mm_Horizontal.step",
                 "x-last"),
    "fuseholder": ("Fuseholder_Blade_ATO_Keystone_3557-2", "Device:Fuse", None, 0),
    "converter": ("MP1584_Module_Pads", "Connector_Generic:Conn_01x04", None, 0),
    "0805R": ("R_0805_2012Metric", "Device:R", "Resistor_SMD.3dshapes/R_0805_2012Metric.step", 0),
    "0805C": ("C_0805_2012Metric", "Device:C", "Capacitor_SMD.3dshapes/C_0805_2012Metric.step", 0),
    "SOD-123": ("D_SOD-123", "Device:D_Schottky", "Diode_SMD.3dshapes/D_SOD-123.step", 0),
    "switch": ("SW_DIP_SPSTx04_SMD_P2.54mm_W8.89mm_YE_DSIC04LSGET", "Switch:SW_DIP_x04",
               "Button_Switch_SMD.3dshapes/SW_DIP_SPSTx04_Slide_6.7x11.72mm_W8.61mm_P2.54mm_LowProfile.step", 90),
    "hole": ("MountingHole_3.2mm_M3", "Mechanical:MountingHole", None, 0),
}


class Fp:
    """One part on the board: where it is, how far it is turned, its pads
    (number, Pad) in board millimetres."""

    def __init__(self, ref, kind, value, pads, note="", fields=None, smd=False):
        self.ref, self.kind, self.value, self.pads, self.note = ref, kind, value, pads, note
        self.fields = fields or {}
        self.smd = smd
        lie = FOOTPRINTS[kind][3]
        xy = [(kx(p.x), ky(p.y)) for _n, p in pads]
        if lie in ("row", "x", "x-last"):
            first, second = (xy[0], xy[1]) if lie != "x-last" else (xy[-1], xy[-2])
            dx, dy = second[0] - first[0], second[1] - first[1]
            # KiCad turns a part anticlockwise on the page: a vector (x, y) goes to (x cos + y sin, -x sin + y cos)
            turn = math.atan2(dx, dy) if lie == "row" else math.atan2(-dy, dx)
            self.at, self.rot = first, round(math.degrees(turn)) % 360
        else:
            self.at = (sum(p[0] for p in xy) / len(xy), sum(p[1] for p in xy) / len(xy)) if pads else (0, 0)
            self.rot = lie

    def local(self, x, y):
        """Board point (KiCad page) -> the footprint's own coordinates."""
        a = math.radians(self.rot)
        dx, dy = x - self.at[0], y - self.at[1]
        return dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)

    @property
    def footprint(self):
        return FOOTPRINTS[self.kind][0]


def footprints(layout):
    """Every part on the board as an Fp, the parts list's references and pad numbers."""
    by_pos = {pcb.key((p.x, p.y)): p for p in layout.pads.values()}

    def pad(pos):
        return by_pos[pcb.key(pos)]

    out = []
    values = {k: (kind.number, kind) for k, kind in A.KINDS.items()}
    for part in A.parts():
        kind = A.kind_of(part)
        fields = {"Manufacturer": kind.maker, "MPN": kind.number}
        if kind.lcsc:
            fields["LCSC"] = kind.lcsc
        if part.fit == "smd":
            ref = part.ref
            a, b, _size = B.smd_pads(ref)
            fp = "SOD-123" if ref.startswith("D") else "0805R" if ref.startswith("R") else "0805C"
            value = {"D1": "B5819W", "R1": "4.7k", "R2": "330", "R3": "100k", "R4": "22k", "C3": "100n"}[ref]
            out.append(Fp(ref, fp, value, [("1", pad(a)), ("2", pad(b))], part.note, fields, smd=True))
        elif part.fit == "switch":
            pins = B.switch_pins(A.side_of(part.ref))
            out.append(Fp(part.ref, "switch", "DSIC04LSGET", [(str(n), pad(p)) for n, p in enumerate(pins, 1)],
                          part.note, fields, smd=True))
        elif part.kind == "fuseholder":
            numbers = ["1", "1", "2", "2"]          # the two pins of a blade are one piece of metal
            out.append(Fp(part.ref, "fuseholder", f"{B.FUSE_RATING} ATO", list(zip(numbers, map(pad, part.holes))),
                          part.note, fields))
        else:
            value = {"socket22": "Socket 1x22", "socket8": "Socket 1x08", "pins4": "Motor", "pins3": "LED strip",
                     "pins8": "IMU", "can": "100u 25V", "terminal": "BAT+ SW SW BAT-"}[part.kind]
            holes = [pad(h) for h in part.holes]
            if holes[-1].shape == "r" and holes[0].shape != "r":
                holes.reverse()                     # pin 1 is the square pad: the ESP32's own pin 1
            out.append(Fp(part.ref, part.kind, value, [(str(n), h) for n, h in enumerate(holes, 1)],
                          part.note, fields))
    conv = [(str(n), pad(B.CONVERTER_PADS[name])) for n, name in enumerate(("IN+", "IN-", "OUT+", "OUT-"), 1)]
    out.append(Fp("U5", "converter", "5V step-down (MP1584)", conv,
                  "the converter board's IN+, IN-, OUT+, OUT- pads, soldered by the builder"))
    for n, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1)), 1):
        hole = Fp(f"H{n}", "hole", "M3", [], "on a printed post")
        hole.at = (kx(sx * pcb.HX), ky(sy * pcb.HY))
        out.append(hole)
    seen = {pcb.key((p.x, p.y)) for fp in out for _n, p in fp.pads}
    if seen != set(by_pos):
        raise ValueError(f"pads in no part: {sorted(by_pos[k].name for k in set(by_pos) - seen)}")
    return out


def pad_text(fp, number, p, net=None, on_board=True):
    """One pad, in the footprint's own coordinates; on the board KiCad keeps its angle as turned with the part."""
    lx, ly = fp.local(kx(p.x), ky(p.y))
    angle = fp.rot if on_board else 0
    if p.drill:
        shape = "circle" if p.shape == "c" else "rect"
        head = f'(pad {q(number)} thru_hole {shape} (at {f(lx)} {f(ly)} {f(angle)}) (size {f(p.w)} {f(p.h)}) ' \
               f'(drill {f(p.drill)}) (layers "*.Cu" "*.Mask") (remove_unused_layers no)'
    else:
        w, h = (p.w, p.h) if fp.rot % 180 == 0 else (p.h, p.w)     # a pad's size is its own, before turning
        layers = '"F.Cu" "F.Paste" "F.Mask"' if p.paste else '"F.Cu" "F.Mask"'
        head = f'(pad {q(number)} smd rect (at {f(lx)} {f(ly)} {f(angle)}) (size {f(w)} {f(h)}) (layers {layers})'
    tail = f' (net {net[0]} {q(net[1])})' if net else ""
    return f"{head}{tail} (uuid {uid(fp.ref, 'pad', number, f(lx), f(ly))}))"


def footprint_text(fp, nets=None, on_board=True):
    """A footprint, placed (on_board) or as it is in the library."""
    name, _symbol, model, _lie = FOOTPRINTS[fp.kind]
    lines = [f'(footprint {q(f"{LIB}:{name}" if on_board else name)}']
    if on_board:
        lines.append(f'(layer "F.Cu") (uuid {uid(fp.ref, "footprint")}) (at {f(fp.at[0])} {f(fp.at[1])} {f(fp.rot)})')
    else:
        lines.append('(version 20240108) (generator "balance-bot-kicad.py") (generator_version "8.0") (layer "F.Cu")')
    text_rot = f(fp.rot) if on_board else "0"

    def prop(key, value, dy, hide=False, layer="F.Fab"):
        h = " (hide yes)" if hide else ""
        return (f'(property {q(key)} {q(value)} (at 0 {f(dy)} {text_rot}) (layer {q(layer)}){h} '
                f'(uuid {uid(fp.ref if on_board else name, "prop", key)}) '
                f'(effects (font (size 0.8 0.8) (thickness 0.12))))')

    lines.append(prop("Reference", fp.ref if on_board else "REF**", -1.5))
    lines.append(prop("Value", fp.value if on_board else name, 1.5))
    lines.append(prop("Footprint", f"{LIB}:{name}", 0, hide=True))
    lines.append(prop("Datasheet", "", 0, hide=True))
    lines.append(prop("Description", fp.note if on_board else "", 0, hide=True))
    if on_board:
        for key, value in fp.fields.items():
            lines.append(prop(key, value, 0, hide=True))
    if fp.kind == "hole":
        lines.append('(attr exclude_from_pos_files exclude_from_bom)')
        lines.append(f'(pad "" np_thru_hole circle (at 0 0) (size {f(pcb.MOUNT_D)} {f(pcb.MOUNT_D)}) '
                     f'(drill {f(pcb.MOUNT_D)}) (layers "*.Cu" "*.Mask") '
                     f'(solder_mask_margin {f(pcb.MOUNT_MASK)}) (uuid {uid(fp.ref if on_board else name, "hole")}))')
    else:
        lines.append("(attr smd)" if fp.smd else "(attr through_hole)")
        for number, p in fp.pads:
            net = nets.get(pcb.key((p.x, p.y))) if nets else None
            lines.append(pad_text(fp, number, p, net, on_board))
    if model:
        lines.append(f'(model {q(MODELS + "/" + model)} (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) '
                     f'(rotate (xyz 0 0 0)))')
    return "\n\t".join(lines) + "\n)"


def library_footprint(fp):
    """The footprint as the library has it: unplaced, no nets.  The same pad numbers and places for every part
    of a kind, which the caller checks."""
    text = footprint_text(fp, on_board=False)
    return re.sub(r"\(uuid [0-9a-f-]+\)", lambda m: f"(uuid {uid(fp.kind, m.start())})", text)


# ---------------------------------------------------------------------------
# The board file
# ---------------------------------------------------------------------------
LAYERS = """(layers
	(0 "F.Cu" signal) (31 "B.Cu" signal) (32 "B.Adhes" user "B.Adhesive") (33 "F.Adhes" user "F.Adhesive")
	(34 "B.Paste" user) (35 "F.Paste" user) (36 "B.SilkS" user "B.Silkscreen") (37 "F.SilkS" user "F.Silkscreen")
	(38 "B.Mask" user) (39 "F.Mask" user) (40 "Dwgs.User" user "User.Drawings") (41 "Cmts.User" user "User.Comments")
	(42 "Eco1.User" user "User.Eco1") (43 "Eco2.User" user "User.Eco2") (44 "Edge.Cuts" user) (45 "Margin" user)
	(46 "B.CrtYd" user "B.Courtyard") (47 "F.CrtYd" user "F.Courtyard") (48 "B.Fab" user) (49 "F.Fab" user)
)"""


def board_text(layout, silk, parts, names, silk_bottom=()):
    ids = {name: n for n, name in enumerate(sorted(names.values()), 1)}
    net_of = {}                                             # pad position -> (number, name)
    for k, n in layout.net.items():
        if n in names:
            net_of[k] = (ids[names[n]], names[n])
    out = ['(kicad_pcb (version 20240108) (generator "balance-bot-kicad.py") (generator_version "8.0")',
           '(general (thickness 1.6) (legacy_teardrops no))', '(paper "A4")',
           f'(title_block (title "ESP32 balance bot") (rev "{pcb.REV}") (company "github.com/bagobor/esp32-balance-bot") '
           f'(comment 1 "Generated by hardware/cad/kicad.py from the routed layout of pcb.py"))',
           LAYERS,
           f'(setup (pad_to_mask_clearance {f(pcb.MASK)}) (allow_soldermask_bridges_in_footprints no) '
           f'(aux_axis_origin {f(kx(-pcb.L / 2))} {f(ky(-pcb.W / 2))}) (grid_origin {f(OX)} {f(OY)}) '   # plots from the bottom-left corner, as pcb.py's files do
           '(pcbplotparams (layerselection 0x00010fc_ffffffff) (plot_on_all_layers_selection 0x0000000_00000000) '
           '(disableapertmacros no) (usegerberextensions no) (usegerberattributes yes) '
           '(usegerberadvancedattributes yes) (creategerberjobfile yes) (svgprecision 4) (plotframeref no) '
           '(mode 1) (useauxorigin no) (outputformat 1) (mirror no) (drillshape 0) (scaleselection 1) '
           '(outputdirectory "gerbers/")))',
           '(net 0 "")']
    out += [f"(net {n} {q(name)})" for name, n in ids.items()]
    for fp in parts:
        out.append(footprint_text(fp, net_of))
    # the outline: four sides and four quarter circles
    L, W, R = pcb.L, pcb.W, pcb.CORNER_R
    for n, (a, b) in enumerate((((-L / 2 + R, -W / 2), (L / 2 - R, -W / 2)), ((L / 2, -W / 2 + R), (L / 2, W / 2 - R)),
                                ((L / 2 - R, W / 2), (-L / 2 + R, W / 2)), ((-L / 2, W / 2 - R), (-L / 2, -W / 2 + R)))):
        out.append(f'(gr_line (start {f(kx(a[0]))} {f(ky(a[1]))}) (end {f(kx(b[0]))} {f(ky(b[1]))}) '
                   f'(stroke (width 0.1) (type default)) (layer "Edge.Cuts") (uuid {uid("edge", n)}))')
    for n, (sx, sy) in enumerate(((1, -1), (1, 1), (-1, 1), (-1, -1))):
        cx, cy = sx * (L / 2 - R), sy * (W / 2 - R)
        start, end = (cx + sx * R, cy), (cx, cy + sy * R)
        mid = (cx + sx * R / math.sqrt(2), cy + sy * R / math.sqrt(2))
        out.append(f'(gr_arc (start {f(kx(start[0]))} {f(ky(start[1]))}) (mid {f(kx(mid[0]))} {f(ky(mid[1]))}) '
                   f'(end {f(kx(end[0]))} {f(ky(end[1]))}) (stroke (width 0.1) (type default)) '
                   f'(layer "Edge.Cuts") (uuid {uid("corner", n)}))')
    for n, (x0, y0, x1, y1) in enumerate(silk):
        out.append(f'(gr_line (start {f(kx(x0))} {f(ky(y0))}) (end {f(kx(x1))} {f(ky(y1))}) '
                   f'(stroke (width {f(pcb.SILK_W)}) (type solid)) (layer "F.SilkS") (uuid {uid("silk", n)}))')
    for n, (x0, y0, x1, y1) in enumerate(silk_bottom):
        out.append(f'(gr_line (start {f(kx(x0))} {f(ky(y0))}) (end {f(kx(x1))} {f(ky(y1))}) '
                   f'(stroke (width {f(pcb.SILK_W)}) (type solid)) (layer "B.SilkS") (uuid {uid("silk-bottom", n)}))')
    for n, t in enumerate(layout.tracks):
        out.append(f'(segment (start {f(kx(t.x0))} {f(ky(t.y0))}) (end {f(kx(t.x1))} {f(ky(t.y1))}) (width {f(t.w)}) '
                   f'(layer {q(("F.Cu", "B.Cu")[t.layer])}) (net {ids[names[t.net]]}) (uuid {uid("track", n)}))')
    for n, v in enumerate(layout.vias):
        out.append(f'(via (at {f(kx(v.x))} {f(ky(v.y))}) (size {f(v.pad)}) (drill {f(v.drill)}) '
                   f'(layers "F.Cu" "B.Cu") (net {ids[names[v.net]]}) (uuid {uid("via", n)}))')
    for n, t in enumerate(layout.fill):
        out.append(f'(segment (start {f(kx(t.x0))} {f(ky(t.y0))}) (end {f(kx(t.x1))} {f(ky(t.y1))}) (width {f(t.w)}) '
                   f'(layer {q(("F.Cu", "B.Cu")[t.layer])}) (net {ids[names[t.net]]}) (uuid {uid("fill", n)}))')
    for n, t in enumerate(layout.teardrops):
        out.append(f'(segment (start {f(kx(t.x0))} {f(ky(t.y0))}) (end {f(kx(t.x1))} {f(ky(t.y1))}) (width {f(t.w)}) '
                   f'(layer {q(("F.Cu", "B.Cu")[t.layer])}) (net {ids[names[t.net]]}) (uuid {uid("teardrop", n)}))')
    stitches = {(v.x, v.y) for v in layout.stitches}
    groups = [("ground fill", [uid("fill", n) for n in range(len(layout.fill))]),
              ("teardrops", [uid("teardrop", n) for n in range(len(layout.teardrops))]),
              ("stitching vias", [uid("via", n) for n, v in enumerate(layout.vias) if (v.x, v.y) in stitches])]
    for n, (title, members) in enumerate(g for g in groups if g[1]):
        out.append(f'(group "{title}" (uuid {uid("group", n)}) (members {" ".join(members)}))')
    return "\n".join(out) + "\n)\n"


# ---------------------------------------------------------------------------
# The schematic
# ---------------------------------------------------------------------------
def library_symbol(lib_id):
    """A symbol out of KiCad's own libraries, renamed as a schematic keeps its copy: "Lib:Name"."""
    lib, name = lib_id.split(":")
    for folder in SYMBOLS:
        path = folder / f"{lib}.kicad_sym"
        if path.exists():
            text = path.read_text(encoding="utf-8")
            break
    else:
        raise FileNotFoundError(f"KiCad's symbol library {lib} (looked in {', '.join(map(str, SYMBOLS))})")
    start = text.index(f"\n\t(symbol \"{name}\"\n") + 2
    depth = 0
    for end in range(start, len(text)):
        depth += {"(": 1, ")": -1}.get(text[end], 0)
        if depth == 0:
            break
    body = text[start:end + 1]
    if "(extends" in body:
        raise ValueError(f"{lib_id} extends another symbol; copy that one instead")
    pins = {}           # {number: [(x, y, angle, name)]}
    for m in re.finditer(r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)[\s\S]*?\(name "([^"]*)"'
                         r'[\s\S]*?\(number "([^"]*)"', body):
        pins.setdefault(m.group(5), []).append((float(m.group(1)), float(m.group(2)), int(float(m.group(3))),
                                                m.group(4)))
    return body.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1), pins


# Where each part's symbol stands on the A3 sheet (mm, on the 2.54 mm grid) and a heading for each group
PLACES = {
    "J1": (45.72, 48.26), "J2": (45.72, 129.54),
    "J3": (119.38, 43.18), "J4": (119.38, 71.12), "J5": (119.38, 109.22), "J6": (119.38, 137.16),
    "S1": (190.5, 45.72), "S2": (190.5, 111.76),
    "J7": (190.5, 68.58), "J8": (190.5, 134.62),
    "J9": (119.38, 175.26), "J10": (119.38, 205.74),
    "J11": (271.78, 40.64), "XF1": (271.78, 63.5), "U5": (271.78, 88.9),
    "C1": (256.54, 121.92), "C2": (287.02, 121.92),
    "D1": (342.9, 40.64), "R1": (342.9, 63.5), "R2": (342.9, 88.9),
    "R3": (330.2, 121.92), "R4": (355.6, 121.92), "C3": (381.0, 121.92),
    "H1": (264.16, 175.26), "H2": (279.4, 175.26), "H3": (294.64, 175.26), "H4": (309.88, 175.26),
}
NOTES = [         # beside the parts, at the foot of the sheet
    "U1 ESP32-S3-DevKitC-1 plugs into J1 (its header J1, same pin numbers) and J2 (its header J3)",
    "U2 left driver plugs into J3 + J4, U3 right driver into J5 + J6; J7, J8 motor plugs",
    "J9 LED strip plug; U4 IMU board (GY-521) is soldered onto J10",
    "S1, S2 under the drivers: A4988 all on; DRV8825 1 and 2 off; TMC2209 3 and 4 off",
    "Battery: J11 BAT+ -> fuse F1 (5 A ATO in XF1) -> J11 SW, SW (power switch) -> VMOT",
    "One ground GND (motor return and logic); GND_SENSE is joined to it by the ESP32 board",
    "R1-R4, C3, D1, S1, S2 are machine-placed (LCSC numbers in their fields)",
    "Generated by hardware/cad/kicad.py from board.py and pcb.py: change those and re-run, not this sheet",
]
NOTES_AT = (175.26, 193.04, 6.35)            # x, first line's y, line to line


def schematic_text(parts, names, layout):
    root = uid("schematic")
    pin_net = {}
    for k, n in layout.net.items():
        if n in names:
            pin_net[k] = names[n]
    used = {}
    for fp in parts:
        used.setdefault(FOOTPRINTS[fp.kind][1], None)
    symbols = {lib_id: library_symbol(lib_id) for lib_id in used}
    out = [f'(kicad_sch (version 20231120) (generator "balance-bot-kicad.py") (generator_version "8.0")',
           f'(uuid {root})', '(paper "A3")',
           f'(title_block (title "ESP32 balance bot: main board") (rev "{pcb.REV}") '
           f'(company "github.com/bagobor/esp32-balance-bot") '
           f'(comment 1 "Generated by hardware/cad/kicad.py from board.py and pcb.py"))',
           "(lib_symbols"]
    out += [body for body, _pins in symbols.values()]
    out.append(")")

    def text(s, x, y, size=1.27, angle=0, justify=None):
        j = f" (justify {justify})" if justify else ""
        return f"(effects (font (size {f(size)} {f(size)})){j})"

    for fp in parts:
        lib_id = FOOTPRINTS[fp.kind][1]
        _body, pins = symbols[lib_id]
        X, Y = PLACES[fp.ref]
        numbers = sorted({n for n, _p in fp.pads}, key=lambda s: int(s)) if fp.pads else []
        ys = [Y - py for plist in pins.values() for _px, py, _a, _n in plist] or [Y]
        props = [("Reference", fp.ref, (X + 2.54, min(ys) - 3.81), False),
                 ("Value", fp.value, (X + 2.54, max(ys) + 3.81), False),
                 ("Footprint", f"{LIB}:{fp.footprint}", (X, Y), True),
                 ("Datasheet", "", (X, Y), True),
                 ("Description", fp.note, (X, Y), True)]
        props += [(key, value, (X, Y), True) for key, value in fp.fields.items()]
        sym = [f'(symbol (lib_id {q(lib_id)}) (at {f(X)} {f(Y)} 0) (unit 1) (exclude_from_sim no) '
               f'(in_bom {"no" if fp.kind == "hole" else "yes"}) (on_board yes) (dnp no) (uuid {uid("sym", fp.ref)})']
        for key, value, (px, py), hide in props:
            h = " (hide yes)" if hide else ""
            sym.append(f'(property {q(key)} {q(value)} (at {f(px)} {f(py)} 0){h} '
                       f'{text(value, px, py, justify="left")})')
        for number in pins:
            sym.append(f'(pin {q(number)} (uuid {uid("sympin", fp.ref, number)}))')
        sym.append(f'(instances (project {q(NAME)} (path "/{root}" (reference {q(fp.ref)}) (unit 1))))')
        out.append(" ".join(sym) + ")")
        if set(numbers) - set(pins) or (fp.pads and set(pins) - set(numbers)):
            raise ValueError(f"{fp.ref}: pads {numbers} against the pins of {lib_id} {sorted(pins)}")
        nets = {}
        for number, p in fp.pads:
            net = pin_net.get(pcb.key((p.x, p.y)))
            if nets.get(number, net) != net:
                raise ValueError(f"{fp.ref} pin {number} is on two nets")
            nets[number] = net
        for number, plist in pins.items():
            for px, py, angle, _name in plist:
                x, y = X + px, Y - py
                net = nets.get(number)
                if net is None or not net.startswith("/"):          # left open: KiCad names that net itself
                    out.append(f"(no_connect (at {f(x)} {f(y)}) (uuid {uid('nc', fp.ref, number, px, py)}))")
                    continue
                side = (angle + 180) % 360               # the label points away from the symbol's body
                justify = "left bottom" if side in (0, 90) else "right bottom"
                net = net[1:]                           # the label is the name without the sheet's "/"
                out.append(f"(label {q(net)} (at {f(x)} {f(y)} {side}) (fields_autoplaced yes) "
                           f"{text(net, x, y, justify=justify)} (uuid {uid('label', fp.ref, number, px, py)}))")
    for n, note in enumerate(NOTES):
        x, y = NOTES_AT[0], NOTES_AT[1] + n * NOTES_AT[2]
        out.append(f'(text {q(note)} (exclude_from_sim no) (at {f(x)} {f(y)} 0) '
                   f'{text(note, x, y, 1.524, justify="left bottom")} (uuid {uid("note", n)}))')
    out.append('(sheet_instances (path "/" (page "1")))')
    return "\n".join(out) + "\n)\n"


def unconnected(layout, parts):
    """{net index: name} for the pads nothing leads to, named as KiCad names the net of a pin left open in the
    schematic, so that the schematic parity check of DRC finds the board as the schematic has it."""
    out = {}
    for fp in parts:
        _body, pins = library_symbol(FOOTPRINTS[fp.kind][1])
        for number, p in fp.pads:
            n = layout.net[pcb.key((p.x, p.y))]
            if layout.nets[n][0] == "nc":
                out[n] = f"unconnected-({fp.ref}-{pins[number][0][3]}-Pad{number})"
    return out


# ---------------------------------------------------------------------------
# The project
# ---------------------------------------------------------------------------
def project_text(names):
    import json
    rules = {
        "min_clearance": pcb.CLEAR_MIN, "min_track_width": pcb.TRACK_MIN, "min_copper_edge_clearance": pcb.EDGE,
        "min_hole_to_hole": pcb.WEB, "min_via_annular_width": pcb.RING_MIN, "min_via_diameter": pcb.VIA["signal"][0],
        "min_through_hole_diameter": pcb.VIA["signal"][1], "min_hole_clearance": 0.25,
        "min_silk_clearance": 0.0, "min_text_height": 0.8, "min_text_thickness": 0.08,
        "use_height_for_length_calcs": True, "allow_blind_buried_vias": False, "allow_microvias": False,
    }
    severities = {   # the footprints are the project's own and have no courtyards: KiCad's library checks do not apply
        "lib_footprint_issues": "ignore", "lib_footprint_mismatch": "warning", "missing_courtyard": "ignore",
        "silk_over_copper": "warning", "silk_overlap": "ignore", "text_height": "ignore", "text_thickness": "ignore",
    }
    project = {
        "board": {"design_settings": {
            "defaults": {"copper_line_width": 0.2, "silk_line_width": pcb.SILK_W, "edge_clearance": pcb.EDGE},
            "rules": rules, "rule_severities": severities,
            "track_widths": [0.0] + sorted(set(pcb.WIDTH.values())),
            "via_dimensions": [{"diameter": 0.0, "drill": 0.0}] + [{"diameter": d, "drill": h} for d, h in
                                                                   sorted(pcb.VIA.values())],
        }},
        "boards": [], "cvpcb": {"equivalence_files": []},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": f"{NAME}.kicad_pro", "version": 1},
        "net_settings": {"classes": [{"name": "Default", "clearance": pcb.CLEAR_MIN, "track_width": pcb.WIDTH["signal"],
                                      "via_diameter": pcb.VIA["signal"][0], "via_drill": pcb.VIA["signal"][1],
                                      "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_gap": 0.25,
                                      "diff_pair_width": 0.2, "wire_width": 6, "bus_width": 12,
                                      "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)",
                                      "schematic_color": "rgba(0, 0, 0, 0.000)", "priority": 2147483647}],
                         "meta": {"version": 3}, "net_colors": None, "netclass_assignments": None,
                         "netclass_patterns": []},
        "pcbnew": {"last_paths": {}, "page_layout_descr_file": ""},
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "sheets": [[uid("schematic"), "Root"]], "text_variables": {},
    }
    return json.dumps(project, indent=2) + "\n"


FP_LIB_TABLE = f"""(fp_lib_table
  (version 7)
  (lib (name "{LIB}")(type "KiCad")(uri "${{KIPRJMOD}}/{LIB}.pretty")(options "")(descr "Footprints of the balance bot's board, written by hardware/cad/kicad.py"))
)
"""


def kicad_cli():
    for path in KICAD_CLI:
        if path.exists():
            return str(path)
    return shutil.which("kicad-cli")


def write(out, log=print):
    """Routes the board (pcb.py) and writes the KiCad project into `out`."""
    layout = pcb.route_all()
    silk, _moved = pcb.silkscreen(layout)
    silk_bottom = pcb.silkscreen_bottom(layout)
    names = net_names(layout)
    parts = footprints(layout)
    names.update(unconnected(layout, parts))
    out.mkdir(parents=True, exist_ok=True)
    lib = out / f"{LIB}.pretty"
    lib.mkdir(exist_ok=True)
    library = {}
    for fp in parts:
        text = library_footprint(fp)
        if library.setdefault(fp.footprint, text) != text:
            raise ValueError(f"{fp.ref}: not the same footprint as the other {fp.footprint}")
    for old in lib.iterdir():
        if old.stem not in library:
            old.unlink()
    for name, text in library.items():
        (lib / f"{name}.kicad_mod").write_text(text + "\n", encoding="utf-8")
    pcb_path, sch_path = out / f"{NAME}.kicad_pcb", out / f"{NAME}.kicad_sch"
    pcb_path.write_text(board_text(layout, silk, parts, names, silk_bottom), encoding="utf-8")
    sch_path.write_text(schematic_text(parts, names, layout), encoding="utf-8")
    (out / f"{NAME}.kicad_pro").write_text(project_text(names), encoding="utf-8")
    (out / "fp-lib-table").write_text(FP_LIB_TABLE, encoding="utf-8")
    cli = kicad_cli()
    if cli:
        for kind, path in (("pcb", pcb_path), ("sch", sch_path)):
            subprocess.run([cli, kind, "upgrade", "--force", str(path)], check=True, capture_output=True)
        log(f"  upgraded to the format of {subprocess.run([cli, 'version'], capture_output=True, text=True).stdout.strip()}")
    else:
        log("  kicad-cli not found: files left in KiCad 8's format")
    log(f"  {len(parts)} footprints ({len(library)} kinds), {len(names)} nets, {len(layout.tracks)} track pieces, "
        f"{len(layout.vias)} vias ({len(layout.stitches)} stitching), {len(layout.teardrops)} teardrop lines, "
        f"{len(layout.fill)} pieces of ground fill, {len(silk)} + {len(silk_bottom)} silkscreen lines -> {out}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=REPO / "hardware/kicad", help="the project's folder")
    args = ap.parse_args()
    print("KiCad project")
    write(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
