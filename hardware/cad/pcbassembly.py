"""The circuit board, ordered with its parts soldered in.

Writes into hardware/pcb/assembly what an assembly house asks for besides the
fabrication files: the parts list as a table, in the columns of PCBWay's
sample, and a drawing that shows where each part goes and which way round.
There is no placement file: every part has wire leads, and those are placed
by hand.

Soldered in are the sockets, the pin headers, the resistors, the diode, the
capacitors, the terminal block and the fuse holder.  The boards that plug in
or have no maker's part number (the ESP32 board, the drivers, the IMU, the
5 V converter), the fuse and the wires in the terminal block are left to
whoever builds the robot.

    python pcbassembly.py [--out DIR]       # after pcb.py has written the board
"""
import argparse
import csv
import io
import math
import sys
from collections import namedtuple
from pathlib import Path

import board as B
import pcb

REPO = Path(__file__).resolve().parents[2]

# What a part is: maker, maker's part number, description, package, how wide
# its lead is (across the corners for a square pin), and for a part that lies
# flat the length of its body.  Dimensions from the makers' data.
Kind = namedtuple("Kind", "maker number text package lead body across")
SULLINS = "Sullins Connector Solutions"
PIN = 0.64 * math.sqrt(2)                       # a 0.64 mm square pin, corner to corner
KINDS = {
    "socket22": Kind(SULLINS, "PPTC221LFBN-RC", "Socket strip 1 x 22, 2.54 mm, straight, 8.5 mm high",
                     "1 x 22, 2.54 mm pitch", PIN, 0, 0),
    "socket8": Kind(SULLINS, "PPTC081LFBN-RC", "Socket strip 1 x 8, 2.54 mm, straight, 8.5 mm high",
                    "1 x 8, 2.54 mm pitch", PIN, 0, 0),
    "pins8": Kind(SULLINS, "PRPC008SAAN-RC", "Pin header 1 x 8, 2.54 mm, straight",
                  "1 x 8, 2.54 mm pitch", PIN, 0, 0),
    "pins4": Kind(SULLINS, "PRPC004SAAN-RC", "Pin header 1 x 4, 2.54 mm, straight",
                  "1 x 4, 2.54 mm pitch", PIN, 0, 0),
    "pins3": Kind(SULLINS, "PRPC003SAAN-RC", "Pin header 1 x 3, 2.54 mm, straight",
                  "1 x 3, 2.54 mm pitch", PIN, 0, 0),
    "can": Kind("Panasonic", "ECA-1EM101", "Aluminium electrolytic capacitor 100 uF 25 V",
                "Radial, 6.3 x 11.2 mm, 2.5 mm lead spacing", 0.5, 0, 6.3),
    "C3": Kind("KEMET", "C410C104K5R5TA", "Ceramic capacitor 100 nF 50 V X7R",
               "Axial, 4.3 x 2.5 mm", 0.51, 4.32, 2.5),
    "D1": Kind("onsemi", "1N5819G", "Schottky diode 1 A 40 V", "DO-41, axial", 0.86, 5.2, 2.7),
    "terminal": Kind("Phoenix Contact", "1984633", "Screw terminal block, 4 way, 3.5 mm pitch",
                     "1 x 4, 3.5 mm pitch, horizontal", 0.9, 0, 0),
    "fuseholder": Kind("Keystone Electronics", "3557-2", "Holder for an ATO/ATC blade fuse, 30 A",
                       "4 pins, 13.5 x 3.4 mm", math.hypot(1.57, 0.41), 0, 0),
}
RESISTOR = Kind("YAGEO", "MFR-12FTF52-{}", "Resistor {} 1 % 1/6 W, metal film",
                "Axial, 3.4 x 1.9 mm", 0.45, 3.4, 1.9)
BEND = 1.0                                      # from a flat part's body to the bend of its lead
FIT = 0.08                                      # a hole may come out this much smaller than drawn
CLEAR_BLOCK = 0.5                               # around the terminal block, the fuse holder and the fuse

Part = namedtuple("Part", "ref kind holes note fit")
Empty = namedtuple("Empty", "ref what holes box")


def kind_of(part):
    if part.kind in KINDS:
        return KINDS[part.kind]
    value = pcb.SILK_VALUE[part.ref]            # a resistor: 4K7, 330R, ...
    ohms = {"R": " ohm", "K": " kohm"}
    text = value.replace("R", ".").replace("K", ".").rstrip(".") + next(ohms[c] for c in "RK" if c in value)
    return RESISTOR._replace(number=RESISTOR.number.format(value), text=RESISTOR.text.format(text))


def parts():
    """Every part that is soldered in, with the holes its pins go in."""
    out = []

    def row(ref, kind, cols, row_, note):
        out.append(Part(ref, kind, [pcb.at((c, row_)) for c in cols], note, "row"))

    esp = range(B.ESP_COLS[0], B.ESP_COLS[1] + 1)
    row("J1", "socket22", esp, B.ESP_J1_ROW, "socket for the ESP32 board, its header J1")
    row("J2", "socket22", esp, B.ESP_J3_ROW, "socket for the ESP32 board, its header J3")
    n = 3
    for side in B.DRIVER_COL:
        cols = range(B.DRIVER_COL[side], B.DRIVER_COL[side] + 8)
        row(f"J{n}", "socket8", cols, B.DRIVER_SIGNAL_ROW, f"socket for the {side} driver, signal side")
        row(f"J{n + 1}", "socket8", cols, B.DRIVER_POWER_ROW, f"socket for the {side} driver, motor side")
        n += 2
    for side in B.DRIVER_COL:
        row(f"J{n}", "pins4", B.motor_cols(side), B.MOTOR_ROW, f"plug of the {side} motor")
        n += 1
    out.append(Part(f"J{n}", "pins3", [pcb.at((B.STRIP_COL, r)) for r in B.STRIP_ROWS], "plug of the LED strip", "row"))
    row(f"J{n + 1}", "pins8", range(B.IMU_COL, B.IMU_COL + 8), B.IMU_ROW,
        "long pins up: the IMU board is soldered onto them later")
    notes = {"can": "polarised: + lead in the square pad, marked + on the board",
             "D1": "polarised: stripe (cathode) at the square pad, as the bar on the board",
             "upright": "stands upright, body over the left one of its two pads"}
    for ref, _value, _use, a, b, fit in B.SMALL:
        kind = "can" if fit == "can" else ref if ref in KINDS else "resistor"
        note = notes.get(fit) or notes.get(ref) or ""
        out.append(Part(ref, kind, [pcb.at(a), pcb.at(b)], note, fit))
    out.append(Part(f"J{n + 2}", "terminal", [B.POWER_PADS[pin] for pin in B.TERMINAL_PINS],
                    "wire openings towards the board's edge", "block"))
    out.append(Part("XF1", "fuseholder", [B.POWER_PADS[pin] for end in B.FUSE_ENDS for pin in end],
                    "holder for the fuse F1; fits either way round", "block"))
    return out


def left_empty():
    """What is not soldered in: its holes stay open."""
    left, right = (B.driver_body(side) for side in B.DRIVER_COL)
    pads = B.CONVERTER_PADS
    return [
        Empty("U1", "ESP32-S3-DevKitC-1, plugs into J1 and J2", [], B.esp_body()),
        Empty("U2", "left stepper driver, plugs into J3 and J4", [], left),
        Empty("U3", "right stepper driver, plugs into J5 and J6", [], right),
        Empty("U4", "MPU6050 board (GY-521), soldered onto J10 by the builder", [], B.imu_body()),
        Empty("U5", "5 V converter: holes IN+, IN-, OUT+, OUT- stay open",
              [pads[n] for n in ("IN+", "IN-", "OUT+", "OUT-")], B.CONVERTER),
        Empty("F1", f"blade fuse ATO/ATC {B.FUSE_RATING[:-1]} A (Littelfuse 0287005.L), pushed into XF1 by the builder", [], None),
    ]


def lines(all_parts):
    """The parts list, one line for each maker's part number:
    (designators, quantity, Kind, note)."""
    order, grouped = [], {}
    for p in all_parts:
        k = kind_of(p)
        if k.number not in grouped:
            order.append(k.number)
            grouped[k.number] = [[], k, []]
        grouped[k.number][0].append(p.ref)
        if p.note and p.note not in grouped[k.number][2]:
            grouped[k.number][2].append(p.note)
    out = []
    for number in order:
        refs, k, notes = grouped[number]
        if len(notes) > 1:                      # the notes differ from part to part: say which
            notes = [f"{p.ref}: {p.note}" for p in all_parts if p.ref in refs and p.note]
        out.append((refs, len(refs), k, "; ".join(notes)))
    return out


HEAD = ["Item #", "Designator", "Qty", "Manufacturer", "Mfg Part #", "Description / Value",
        "Package/Footprint", "Type", "Your Instructions / Notes"]


def parts_list(all_parts):
    """The table as CSV text, plain ASCII so that any spreadsheet opens it."""
    text = io.StringIO()
    w = csv.writer(text, lineterminator="\r\n")
    w.writerow(HEAD)
    for i, (refs, qty, k, note) in enumerate(lines(all_parts), 1):
        w.writerow([i, ",".join(refs), qty, k.maker, k.number, k.text, k.package, "Thru-hole",
                    ("Top side. " + note[:1].upper() + note[1:]) if note else "Top side."])
    for e in left_empty():
        w.writerow(["", e.ref, 0, "", "", e.what, "", "", "DNS: do not supply, do not fit"])
    return text.getvalue()


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------
def check(gerbers, table):
    """Compares the parts with the holes in the written drill file and with
    the written table.  Returns [(rule, value, passed)]."""
    import pcbcheck

    all_parts, empty = parts(), left_empty()
    holes = {pcb.key((x, y)): d for x, y, d in pcbcheck.Board(Path(gerbers)).plated}
    pins = [(p, pcb.key(h)) for p in all_parts for h in p.holes]
    open_ = [pcb.key(h) for e in empty for h in e.holes]
    used = [k for _p, k in pins] + open_
    stray = [k for k, d in holes.items() if k not in used and d > max(v[1] for v in pcb.VIA.values())]
    missing = [k for k in used if k not in holes]
    out = [("every hole in the drill file is a pin of one part or is listed as left open",
            f"{len(pins)} pins of {len(all_parts)} parts, {len(open_)} holes left open"
            + (f", {len(stray)} holes without a part, {len(missing)} pins without a hole" if stray or missing else ""),
            not stray and not missing and len(set(used)) == len(used))]

    play = min((holes[k] - kind_of(p).lead, p.ref) for p, k in pins if k in holes)
    out.append((f"every lead fits its hole, also a hole made {FIT} mm small (play >= {FIT} mm)",
                f"{play[0]:.2f} mm at {play[1]}", play[0] >= FIT - 1e-9))

    room = []
    for p in all_parts:
        k, span = kind_of(p), math.dist(p.holes[0], p.holes[-1])
        if p.fit == "flat":
            room.append((span - k.body - 2 * BEND, p.ref))
        elif p.fit == "can":
            room.append((0.3 - abs(span - 2.5), p.ref))          # leads 2.5 mm apart, holes 2.54
    out.append((f"parts lying flat fit between their holes with {BEND:g} mm to each bend; "
                "capacitor leads meet their holes",
                f"{min(room)[0]:.2f} mm to spare at {min(room)[1]}", min(room)[0] >= 0))

    def apart(a, b):
        """Between two outlines seen from above, each (x0, x1, y0, y1) or
        (x, y, radius): the gap, negative where they overlap."""
        if len(a) == 3:
            a, b = b, a
        if len(b) == 3:
            dx = max(a[0] - b[0], b[0] - a[1], 0.0)
            dy = max(a[2] - b[1], b[1] - a[3], 0.0)
            return math.hypot(dx, dy) - b[2]
        dx, dy = max(a[0] - b[1], b[0] - a[1]), max(a[2] - b[3], b[2] - a[3])
        return math.hypot(max(dx, 0.0), max(dy, 0.0)) if max(dx, dy) > 0 else max(dx, dy)

    import params as P
    blocks = {"the terminal block": B.terminal_body(), "the fuse holder": B.fuse_holder_body(), "the fuse": B.fuse_body()}
    beside = {"the ESP32 board": B.esp_body(), "the ESP32 board's antenna": B.esp_antenna()}
    beside.update({f"the {side} driver": B.driver_body(side) for side in B.DRIVER_COL})
    beside.update({f"the screw's head at ({sx * P.PCB_HOLE_DX / 2:g}, {sy * P.PCB_HOLE_DY / 2:g})":
                   (sx * P.PCB_HOLE_DX / 2, sy * P.PCB_HOLE_DY / 2, P.M3_HEAD_D / 2) for sx in (-1, 1) for sy in (-1, 1)})
    for p in all_parts:
        if p.fit == "can":
            (ax, ay), (bx, by) = p.holes
            beside[p.ref] = ((ax + bx) / 2, (ay + by) / 2, kind_of(p).across / 2)
    gaps = [(apart(block, other), f"{name} to {what}")
            for name, block in blocks.items() for what, other in beside.items()]
    gaps.append((apart(blocks["the terminal block"], blocks["the fuse holder"]), "the terminal block to the fuse holder"))
    out.append((f"terminal block, fuse holder and fuse stand clear of the boards that plug in, of the ESP32 board's "
                f"antenna, the capacitors and the screws' heads (>= {CLEAR_BLOCK:g} mm, seen from above)",
                f"{min(gaps)[0]:.2f} mm, {min(gaps)[1]}", min(gaps)[0] >= CLEAR_BLOCK - 1e-9))

    rows = list(csv.DictReader(io.StringIO(table)))
    fitted = [r for r in rows if r["Item #"]]
    listed = sorted(ref for r in fitted for ref in r["Designator"].split(","))
    complete = all(r["Manufacturer"] and r["Mfg Part #"] and r["Package/Footprint"] for r in fitted)
    counted = all(int(r["Qty"]) == len(r["Designator"].split(",")) for r in fitted)
    out.append(("parts list: one entry for every part, with maker, part number and package",
                f"{len(fitted)} lines, {len(listed)} parts",
                listed == sorted(p.ref for p in all_parts) and complete and counted))
    return out


# ---------------------------------------------------------------------------
# The drawing
# ---------------------------------------------------------------------------
PAGE, INK, GREY, FAINT = (255, 255, 255), (28, 34, 40), (120, 128, 134), (226, 230, 228)
BOARD = (236, 242, 236)
COLOUR = {"socket22": (58, 88, 128), "socket8": (58, 88, 128), "pins8": (212, 148, 44), "pins4": (212, 148, 44),
          "pins3": (212, 148, 44), "can": (44, 120, 116), "C3": (226, 186, 70), "D1": (52, 56, 62),
          "resistor": (196, 160, 118), "terminal": (62, 128, 84), "fuseholder": (52, 56, 62)}
LIGHT_TEXT = {"socket22", "socket8", "can", "D1", "terminal", "fuseholder"}
K = 20                                          # pixels per millimetre; drawn at twice that
MARGIN = 5.0
LABEL_AT = {"R3": (0.5 * B.PITCH, -1.0 * B.PITCH)}      # from the part's first hole, where its name does not fit inside


def drawing(gerbers, all_parts):
    """The assembly drawing as an image: the board from above, the parts to
    fit in colour with their names, what stays empty dashed, and the list."""
    import pcbcheck
    from diagrams import _font
    from PIL import Image, ImageDraw

    b = pcbcheck.Board(Path(gerbers))
    k = 2 * K
    table = lines(all_parts)
    empty = left_empty()
    notes = ["All parts on this side, the top (the side with the printing). Nothing on the bottom.",
             "C1, C2: + lead in the square pad, marked + here and on the board.   "
             "D1: stripe at the square pad, to the left.",
             "R3 stands upright. J10: long pins up. J11: wire openings towards the board's edge.",
             "Dashed: not fitted. Leave the holes IN+, IN-, OUT+ and OUT- open. No fuse in XF1.",
             "Do not cut or bridge the solder jumpers M1, M2, M3 and RS between the driver sockets."]
    row_h = 3.3
    below = 9.0 + row_h * (len(table) + 1) + 5.0 + row_h * len(empty) + 5.0 + row_h * len(notes)
    width, height = 136.0, b.size[1] + 2 * MARGIN + 8.0 + below
    img = Image.new("RGB", (int(width * k), int(height * k)), PAGE)
    d = ImageDraw.Draw(img)
    x_mid, y_mid = width / 2, MARGIN + 8.0 + b.size[1] / 2

    def px(x, y):
        return (x_mid + x) * k, (y_mid - y) * k

    def box(x0, x1, y0, y1, **kw):
        (ax, ay), (bx, by) = px(x0, y1), px(x1, y0)
        d.rectangle([ax, ay, bx, by], **kw)

    def text(s, x, y, size, fill=INK, bold=False, anchor="mm", halo=None):
        d.text(px(x, y), s, font=_font(int(size * k), bold), fill=fill, anchor=anchor, align="center",
               stroke_width=int(0.5 * k) if halo else 0, stroke_fill=halo)

    def dashed(x0, y0, x1, y1, dash=1.2):
        n = max(1, int(math.dist((x0, y0), (x1, y1)) / dash))
        for i in range(0, n, 2):
            a, c = i / n, min(1.0, (i + 1) / n)
            d.line([px(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a), px(x0 + (x1 - x0) * c, y0 + (y1 - y0) * c)],
                   fill=GREY, width=int(0.2 * k))

    def hole(x, y, dia, fill=PAGE):
        (cx, cy), r = px(x, y), dia / 2 * k
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=INK, width=int(0.12 * k))

    text(f"ESP32 balance bot, circuit board rev {pcb.REV}: assembly drawing, seen from above",
         -width / 2 + MARGIN, b.size[1] / 2 + 6.5, 2.6, bold=True, anchor="lm")
    d.polygon([px(s[1], s[2]) for s in b.edge], fill=BOARD, outline=INK)
    for s in b.edge:
        d.line([px(s[1], s[2]), px(s[3], s[4])], fill=INK, width=int(0.25 * k))
    for x, y, dia in b.unplated:
        hole(x, y, dia)

    for e in empty:                                         # what stays empty, under the parts
        if e.box:
            x0, x1, y0, y1 = e.box
            for a in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
                dashed(*a)
    for x, y, dia in b.plated:
        if dia > 0.6:
            hole(x, y, dia)

    for p in all_parts:
        kind, colour = kind_of(p), COLOUR[p.kind]
        ink = PAGE if p.kind in LIGHT_TEXT else INK
        (ax, ay), (bx, by) = p.holes[0], p.holes[-1]
        cx, cy = (ax + bx) / 2, (ay + by) / 2
        if p.fit == "row":
            half = B.PITCH / 2
            box(min(ax, bx) - half, max(ax, bx) + half, min(ay, by) - half, max(ay, by) + half,
                fill=colour, outline=INK, width=int(0.12 * k))
            for x, y in p.holes:
                hole(x, y, 0.9, fill=FAINT)
            if len(p.holes) > 8:                            # the long sockets: the name at the left end
                text(p.ref, min(ax, bx) - half - 0.8, cy, 1.7, bold=True, anchor="rm", halo=BOARD)
            elif ay == by:                                  # above, or inside a driver's outline
                up = p.kind != "socket8" or ay < B.y((B.DRIVER_SIGNAL_ROW + B.DRIVER_POWER_ROW) / 2)
                text(p.ref, cx, cy + (2.6 if up else -2.6), 1.7, bold=True, halo=BOARD)
            else:
                text(p.ref, cx - 3.2, cy, 1.7, bold=True, halo=BOARD)
        elif p.fit == "block":
            x0, x1, y0, y1 = B.terminal_body() if p.kind == "terminal" else B.fuse_holder_body()
            box(x0, x1, y0, y1, fill=colour, outline=INK, width=int(0.12 * k))
            for x, y in p.holes:
                hole(x, y, 1.0, fill=FAINT)
            if p.kind == "terminal":                        # the side the wires go in, and the name beside the pins
                wx = B.terminal_face(1.2)
                d.line([px(wx, y0), px(wx, y1)], fill=INK, width=int(0.12 * k))
                text(p.ref, (ax + B.TERMINAL_WIRES * 1.0 + wx) / 2, cy, 1.4, fill=ink, bold=True)
            else:
                text(p.ref, cx, cy, 1.6, fill=ink, bold=True)
        elif p.fit == "can":
            (ox, oy), r = px(cx, cy), kind.across / 2 * k
            d.ellipse([ox - r, oy - r, ox + r, oy + r], fill=colour, outline=INK, width=int(0.12 * k))
            for x, y in p.holes:
                hole(x, y, 0.9, fill=FAINT)
            text("+", ax + 1.7, ay, 2.0, fill=ink, bold=True)
            text(p.ref, cx - 1.9, cy, 1.4, fill=ink, bold=True)
        elif p.fit == "upright":
            d.line([px(ax, ay), px(bx, by)], fill=INK, width=int(0.3 * k))
            hole(bx, by, 0.9, fill=FAINT)
            (ox, oy), r = px(ax, ay), (kind.across + 0.5) / 2 * k
            d.ellipse([ox - r, oy - r, ox + r, oy + r], fill=colour, outline=INK, width=int(0.12 * k))
        else:
            d.line([px(ax, ay), px(bx, by)], fill=INK, width=int(0.3 * k))
            for x, y in p.holes:
                hole(x, y, 0.9, fill=FAINT)
            box(cx - kind.body / 2, cx + kind.body / 2, cy - kind.across / 2, cy + kind.across / 2,
                fill=colour, outline=INK, width=int(0.12 * k))
            if p.ref.startswith("D"):                       # the stripe, at the first hole
                side = -1 if ax < bx else 1
                box(*sorted((cx + side * (kind.body / 2 - 0.5), cx + side * (kind.body / 2 - 1.3))),
                    cy - kind.across / 2, cy + kind.across / 2, fill=PAGE)
            text(p.ref, cx + (0.5 if p.ref.startswith("D") else 0), cy, 1.3, fill=ink, bold=True)
        if p.ref in LABEL_AT:
            text(p.ref, ax + LABEL_AT[p.ref][0], ay + LABEL_AT[p.ref][1], 1.4, bold=True, halo=BOARD)

    place = {"U1": (0.89, 0.58), "U2": (0.5, 0.5), "U3": (0.5, 0.5), "U4": (0.5, 0.45), "U5": (0.5, 0.5)}
    for e in empty:
        if e.box:
            x0, x1, y0, y1 = e.box
            fx, fy = place[e.ref]
            text(f"{e.ref}\nnot fitted", x0 + (x1 - x0) * fx, y0 + (y1 - y0) * fy, 1.5, fill=GREY)
        elif e.holes:
            x, y = e.holes[0]
            text(e.ref, x - 2.4, y, 1.4, fill=GREY, anchor="rm")
    for name, (x, y) in B.CONVERTER_PADS.items():
        text(name, x + (2.0 if x < -15 else -2.0), y, 1.2, fill=GREY, anchor="lm" if x < -15 else "rm")

    # the list
    left = -width / 2 + MARGIN
    cols = (0.0, 24.0, 31.0, 76.0)
    y = -b.size[1] / 2 - MARGIN - 4.0
    for x, head in zip(cols, ("Fit", "Qty", "Part", "Maker, part number")):
        text(head, left + x, y, 1.9, bold=True, anchor="lm")
    for refs, qty, kind, _note in table:
        y -= row_h
        for x, cell in zip(cols, (", ".join(refs), str(qty), kind.text, f"{kind.maker}  {kind.number}")):
            text(cell, left + x, y, 1.8, anchor="lm")
    y -= 5.0
    text("Not fitted", left, y, 1.9, bold=True, anchor="lm")
    for e in empty:
        y -= row_h
        text(e.ref, left, y, 1.8, fill=GREY, anchor="lm")
        text(e.what, left + cols[1], y, 1.8, fill=GREY, anchor="lm")
    y -= 5.0
    for note in notes:
        text(note, left, y, 1.8, anchor="lm")
        y -= row_h
    return img.resize((img.width // 2, img.height // 2), Image.LANCZOS)


def build(root, render=True, log=print):
    """Writes the parts list and the drawing under `root`/hardware/pcb/assembly,
    for the board whose files are in `root`/hardware/pcb/gerbers.  Returns the
    checks that failed, as text."""
    gerbers, out = root / "hardware/pcb/gerbers", root / "hardware/pcb/assembly"
    out.mkdir(parents=True, exist_ok=True)
    all_parts = parts()
    table = out / f"{pcb.NAME}-bom-rev{pcb.REV}.csv"
    table.write_text(parts_list(all_parts), encoding="ascii", newline="")
    log(f"  {table}")
    failed = []
    for text, value, ok in check(gerbers, table.read_text(encoding="ascii")):
        log(f"  {'ok  ' if ok else 'FAIL'} {text}: {value}")
        if not ok:
            failed.append(f"circuit board, assembled: {text} = {value}")
    if render:
        picture = out / f"{pcb.NAME}-assembly-rev{pcb.REV}.png"
        drawing(gerbers, all_parts).save(picture, optimize=True)
        log(f"  {picture}")
    return failed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=REPO, help="the folder that holds hardware/pcb")
    ap.add_argument("--no-render", action="store_true", help="skip the drawing")
    args = ap.parse_args()
    print("Circuit board, assembled")
    return 1 if build(args.out, not args.no_render) else 0


if __name__ == "__main__":
    sys.exit(main())
