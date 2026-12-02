"""Pictures of the circuit board in 3D.

    python pcb3d.py [--out DIR]

The board itself comes from the fabrication files in hardware/pcb/gerbers:
its outline, every drilled hole, and the top side's copper, mask and printing
laid over it as a picture.  On it stand simple solids for the parts of the
parts list (pcbassembly.py), at their holes or pads and at their makers'
sizes (the DIP switches at the largest size their pads take), and the fuse.  A second picture adds the boards that plug in.

Writes docs/img/pcb_3d.png and docs/img/pcb_3d_fitted.png.  The solids are
for looking at: they are blocks and cylinders, not the makers' models.
"""
import argparse
import math
from pathlib import Path

import cadquery as cq

import board as B
import params as P
import pcbassembly
import pcbcheck
import render
from parts import box, cyl

REPO = Path(__file__).resolve().parents[2]
T = P.PCB_T                     # the board's top; its underside is z = 0
SOCKET_H, PLUG_H = B.SOCKET_H, B.PLUG_H     # a pin socket, and the plastic of a pin header
PIN, PIN_UP, TAIL = 0.64, 8.6, 2.6      # a header's pin, its length above the board, and what shows below
TEXTURE_SCALE = 40              # pixels to the millimetre in the picture on the board


def board_solid(b):
    """The bare board with its holes, from the fabrication files."""
    solid = (cq.Workplane("XY").box(b.size[0], b.size[1], T, centered=(True, True, False))
             .edges("|Z").fillet(P.FAB_PCB_CORNER_R))
    by_size = {}
    for x, y, d in b.plated + b.unplated:
        by_size.setdefault(round(d, 3), []).append((x, y))
    for d, points in by_size.items():
        solid = solid.cut(cq.Workplane("XY").pushPoints(points).circle(d / 2).extrude(T))
    return solid.val()


def _lead(a, b, d):
    """A round wire from a to b."""
    v = [q - p for p, q in zip(a, b)]
    return cyl(d, math.sqrt(sum(c * c for c in v)), a, v).val()


def fitted_parts():
    """[(shape, family)] for every part of the parts list."""
    out = []

    def add(shape, family):
        out.append((shape.val() if hasattr(shape, "val") else shape, family))

    for p in pcbassembly.parts():
        kind = pcbassembly.kind_of(p)
        if p.fit == "smd":                                  # a chip with its two metal ends, or the diode with its bar
            (x0, x1, y0, y1), high = B.smd_body(p.ref)
            (ax, ay), (bx, by), _size = B.smd_pads(p.ref)
            flat = ay == by
            add(box(x0, x1, y0, y1, T, T + high), "resistor" if p.ref.startswith("C") else "black")
            if p.ref.startswith("D"):
                lo = (x0 if flat else y0) + 0.3 if (ax, ay) < (bx, by) else (x1 if flat else y1) - 0.8
                add(box(*((lo, lo + 0.5, y0, y1) if flat else (x0, x1, lo, lo + 0.5)), T + high, T + high + 0.03), "steel")
                for ex, ey in ((ax, ay), (bx, by)):         # its leads, flat on the pads
                    add(box(ex - 0.5, ex + 0.5, ey - 0.3, ey + 0.3, T, T + 0.15), "steel")
            else:
                for lo in ((x0, x1 - 0.4) if flat else (y0, y1 - 0.4)):
                    add(box(*((lo - 0.02, lo + 0.42, y0 - 0.02, y1 + 0.02) if flat else (x0 - 0.02, x1 + 0.02, lo - 0.02, lo + 0.42)),
                            T, T + high + 0.02), "steel")
            continue
        if p.fit == "switch":                               # the largest body that fits, its slides at OFF and ON,
            side = pcbassembly.side_of(p.ref)               # its gull-wing leads down onto the pads
            x0, x1, y0, y1 = B.switch_body(side, B.SWITCH_PLASTIC)
            cx, cy = B.switch_centre(side)
            top = T + B.SWITCH_BODY[2] - 0.6
            body = box(x0, x1, y0, y1, T + 0.4, top)
            for x, y in B.switch_pins(side):
                way = 1 if y > cy else -1                   # outwards
                edge, toe = cy + way * B.SWITCH_PLASTIC / 2, y + way * 0.4
                add(box(x - 0.3, x + 0.3, *sorted((edge - way * 0.3, edge + way * 0.5)), T + 1.2, T + 1.45), "steel")
                add(box(x - 0.3, x + 0.3, *sorted((edge + way * 0.25, edge + way * 0.5)), T, T + 1.45), "steel")
                add(box(x - 0.3, x + 0.3, *sorted((edge + way * 0.25, toe)), T, T + 0.25), "steel")
            for x, _y in B.switch_pins(side)[:len(B.SWITCH_WAYS)]:
                body = body.cut(box(x - 0.7, x + 0.7, cy - 2.0, cy + 2.0, top - 1.0, top))
                add(box(x - 0.6, x + 0.6, cy - 0.2, cy + 1.9, top - 1.0, top + 0.6), "led")
            add(body, "strap")
            continue
        xs, ys = [h[0] for h in p.holes], [h[1] for h in p.holes]
        cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        h = B.PITCH / 2
        if p.kind.startswith("socket"):
            body = box(min(xs) - h, max(xs) + h, min(ys) - h, max(ys) + h, T, T + SOCKET_H)
            body = body.cut(cq.Workplane("XY").workplane(offset=T + SOCKET_H - 3.0).pushPoints(p.holes).rect(1.1, 1.1).extrude(3.0))
            add(body, "socket")
            for x, y in p.holes:
                add(box(x - PIN / 2, x + PIN / 2, y - PIN / 2, y + PIN / 2, -TAIL, T), "gold")
        elif p.kind.startswith("pins"):
            add(box(min(xs) - h, max(xs) + h, min(ys) - h, max(ys) + h, T, T + PLUG_H), "socket")
            for x, y in p.holes:
                add(box(x - PIN / 2, x + PIN / 2, y - PIN / 2, y + PIN / 2, -TAIL, T + PIN_UP), "gold")
        elif p.fit == "can":
            add(cyl(B.CAN_D, B.CAN_H, (cx, cy, T), (0, 0, 1)).edges(">Z").fillet(0.5), "black")
            add(cyl(B.CAN_D - 1.6, 0.05, (cx, cy, T + B.CAN_H), (0, 0, 1)), "steel")
            for x, y in p.holes:
                add(_lead((x, y, -TAIL), (x, y, T), kind.lead), "steel")
        elif p.kind == "terminal":
            x0, x1, y0, y1 = B.terminal_body()
            w = B.TERMINAL_WIRES
            body = box(x0, x1, y0, y1, T, T + B.TERMINAL_H).edges(("<X" if w < 0 else ">X") + " and >Z").chamfer(2.2)
            face, deep, clamp = sorted((B.terminal_face(), B.terminal_face(4.0))), B.terminal_face(4.0), B.terminal_face(3.4)
            for x, y in p.holes:
                xs = x - w * 0.6
                body = body.cut(cyl(3.0, 2.5, (xs, y, T + B.TERMINAL_H - 2.5), (0, 0, 1)))         # the screw's well
                body = body.cut(box(*face, y - 1.25, y + 1.25, T + 1.2, T + 4.0))                  # the wire's opening
                add(cyl(2.6, 1.0, (xs, y, T + B.TERMINAL_H - 2.5), (0, 0, 1)), "steel")
                add(box(*sorted((deep, clamp)), y - 1.25, y + 1.25, T + 1.2, T + 4.0), "steel")    # the clamp behind it
                add(_lead((x, y, -TAIL), (x, y, T), kind.lead), "steel")
            add(body, "terminal")
        elif p.kind == "fuseholder":
            x0, x1, y0, y1 = B.fuse_holder_body()
            body = box(x0, x1, y0, y1, T, T + B.FUSE_HOLDER[2]).edges("|Z").fillet(0.6)
            for (x, y) in p.holes[::2]:                     # one slot for each blade
                body = body.cut(box(x0 + 0.8, x1 - 0.8, y - 0.6, y + 0.6, T + 2.0, T + B.FUSE_HOLDER[2]))
            add(body, "socket")
            for x, y in p.holes:
                add(box(x - 0.785, x + 0.785, y - 0.205, y + 0.205, -TAIL, T), "steel")
    return out


def fuse():
    """The blade fuse standing in its holder."""
    x0, x1, y0, y1 = B.fuse_body()
    z0, z1 = T + B.FUSE_HOLDER[2], T + B.FUSE_HOLDER[2] + B.FUSE_BODY[2]
    body = box(x0, x1, y0, y1, z0, z1).edges("|X").fillet(1.0)
    body = body.cut(box(x0 - 1, x0 + 0.5, y0 + 2.0, y1 - 2.0, z0 + 2.5, z1 - 2.5))                  # the window on each side
    body = body.cut(box(x1 - 0.5, x1 + 1, y0 + 2.0, y1 - 2.0, z0 + 2.5, z1 - 2.5))
    out = [(body.val(), "fuse")]
    yc = (y0 + y1) / 2
    for sy in (-1, 1):                                      # the blades, and their test points on top
        y = yc + sy * B.FUSE_PIN_DY / 2
        out.append((box(B.FUSE_X - 0.4, B.FUSE_X + 0.4, y - 1.0, y + 1.0, z1 - 0.05, z1 + 0.05).val(), "steel"))
    return out


def plugged_in():
    """The boards the builder adds: ESP32 board, drivers, IMU, 5 V converter."""
    out = []
    up = T + SOCKET_H + PLUG_H                              # underside of a board in its sockets
    h = B.PITCH / 2

    def strip(col0, col1, row, z0, z1):
        out.append((box(B.x(col0) - h, B.x(col1) + h, B.y(row) - h, B.y(row) + h, z0, z1).val(), "socket"))

    for row in (B.ESP_J1_ROW, B.ESP_J3_ROW):
        strip(*B.ESP_COLS, row, T + SOCKET_H, up)
    x0, x1, y0, y1 = B.esp_body()
    yc = (y0 + y1) / 2
    out.append((box(x0, x1, y0, y1, up, up + 1.6).val(), "module"))
    ax0, ax1, ay0, ay1 = B.esp_antenna()
    mx0 = ax1 - B.ESP_MODULE[0]
    out.append((box(mx0, ax1, ay0, ay1, up + 1.6, up + 2.4).val(), "black"))                        # the radio module
    out.append((box(mx0 + 1.0, ax0 - 0.4, ay0 + 1.0, ay1 - 1.0, up + 2.4, up + 4.8).val(), "steel"))    # its can
    for n in range(4):                                                                              # its antenna, a zigzag
        xa = ax0 + 0.9 + n * 1.4
        out.append((box(xa, xa + 0.5, ay0 + 1.6 + (n % 2), ay1 - 2.6 + (n % 2), up + 2.4, up + 2.45).val(), "gold"))
    for sy in (-1, 1):
        yu = yc + sy * B.ESP_USB_OFFSET
        out.append((box(x0 - 1.0, x0 + 4.6, yu - 3.75, yu + 3.75, up + 1.6, up + 4.3).val(), "steel"))
    for side in B.DRIVER_COL:
        c = B.DRIVER_COL[side]
        for row in (B.DRIVER_SIGNAL_ROW, B.DRIVER_POWER_ROW):
            strip(c, c + 7, row, T + SOCKET_H, up)
        x0, x1, y0, y1 = B.driver_body(side)
        out.append((box(x0, x1, y0, y1, up, up + 1.6).val(), "driver"))
        xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
        sink = box(xc - 4.5, xc + 4.5, yc - 4.5, yc + 4.5, up + 1.6, up + 7.6)
        for n in range(4):                                  # the heat sink's fins
            xf = xc - 3.45 + n * 2.0
            sink = sink.cut(box(xf, xf + 0.9, yc - 4.5, yc + 4.5, up + 3.2, up + 7.6))
        out.append((sink.val(), "steel"))
    x0, x1, y0, y1 = B.imu_body()
    out.append((box(x0, x1, y0, y1, T + PLUG_H, T + PLUG_H + 1.6).val(), "blue"))
    out.append((box((x0 + x1) / 2 - 2, (x0 + x1) / 2 + 2, (y0 + y1) / 2 - 2, (y0 + y1) / 2 + 2,
                    T + PLUG_H + 1.6, T + PLUG_H + 2.5).val(), "black"))
    x0, x1, y0, y1 = B.CONVERTER
    out.append((box(x0, x1, y0, y1, T + 0.5, T + 2.1).val(), "blue"))
    out.append((box(x0 + 7, x0 + 14, y0 + 5, y0 + 12, T + 2.1, T + 5.5).val(), "black"))            # its coil
    out.append((cyl(3.0, 1.6, (x1 - 5.0, y1 - 4.0, T + 2.1), (0, 0, 1)).val(), "gold"))             # its trimmer
    return out


def build(out_dir=REPO):
    gerbers = Path(out_dir) / "hardware/pcb/gerbers"                # a trial board written there by pcb.py --out
    b = pcbcheck.Board(gerbers if gerbers.is_dir() else REPO / "hardware/pcb/gerbers")
    top = pcbcheck.picture(b, 0, scale=TEXTURE_SCALE, margin=0.0, page=pcbcheck.MASK_GREEN)   # green on its edges too
    textures = {"pcb": (top, (-b.size[0] / 2, b.size[0] / 2, -b.size[1] / 2, b.size[1] / 2))}
    bare = [(board_solid(b), "pcb")] + fitted_parts() + fuse()
    img = Path(out_dir) / "docs/img"
    img.mkdir(parents=True, exist_ok=True)
    top_of_fuse = T + B.FUSE_HOLDER[2] + B.FUSE_BODY[2]
    ty = B.TERMINAL_Y + 1.5 * B.TERMINAL_PITCH
    written = []
    for name, extra, caption, labels in (
        ("pcb_3d.png", [], "The board with all its parts soldered in and the fuse pushed in",
         [("fuse, 5 A", (B.FUSE_X, B.FUSE_Y, top_of_fuse), (-120, -140)),
          ("battery and switch", (B.TERMINAL_X, ty, T + B.TERMINAL_H), (-10, -150))]),
        ("pcb_3d_fitted.png", plugged_in(), "With the ESP32 board, the drivers, the IMU and the 5 V converter", []),
    ):
        scene = [(shape, family, (0, 0, 0)) for shape, family in bare + extra]
        written.append(render.render(scene, img / name, (0.55, -1.0, 0.95), size=(1600, 1150), caption=caption,
                                     labels=labels, textures=textures))
    return written


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(REPO), help="write under this folder instead of the repository")
    for path in build(ap.parse_args().out):
        print(path)
