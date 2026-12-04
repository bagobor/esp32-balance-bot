"""Bought parts ("vitamins") as simple solids.  Used for the renders and the
interference checks only - never exported for printing.

Each builder returns a list of (shape, family) so one vitamin can carry more
than one colour.  Local frames are documented per function.
"""
import math

import cadquery as cq

import board as B
import params as P
from parts import box, cyl


def _hex(af, h, hole_d=0.0):
    r = af / math.sqrt(3)
    pts = [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in range(0, 360, 60)]
    s = cq.Workplane("XY").polyline(pts).close().extrude(h)
    if hole_d:
        s = s.cut(cyl(hole_d, h, (0, 0, 0), (0, 0, 1)))
    return s


def motor():
    """NEMA 17.  Mounting face at z = 0, shaft along +Z, D flat facing +Y."""
    f, s = P.MOTOR_FACE / 2, P.MOTOR_HOLE_SPACING / 2
    body = (cq.Workplane("XY").rect(P.MOTOR_FACE, P.MOTOR_FACE).extrude(-P.MOTOR_LENGTH)
            .edges("|Z").chamfer(4.0))
    body = body.union(cyl(P.MOTOR_BOSS_D, P.MOTOR_BOSS_H, (0, 0, 0), (0, 0, 1)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            body = body.cut(cyl(3.0, P.MOTOR_THREAD_DEPTH, (sx * s, sy * s, 0), (0, 0, -1)))
    flat_y = P.SHAFT_ACROSS_FLAT - P.SHAFT_D / 2
    shaft = cyl(P.SHAFT_D, P.SHAFT_LENGTH - P.MOTOR_BOSS_H, (0, 0, P.MOTOR_BOSS_H), (0, 0, 1))
    shaft = shaft.cut(box(-f, f, flat_y, f, P.SHAFT_LENGTH - P.SHAFT_FLAT_LENGTH, P.SHAFT_LENGTH + 1))
    return [(body.val(), "motor"), (shaft.val(), "steel")]


def screw(length):
    """M3 socket head cap screw.  Head underside at z = 0, head towards +Z."""
    s = cyl(P.M3_HEAD_D, P.M3_HEAD_H, (0, 0, 0), (0, 0, 1))
    s = s.union(cyl(3.0, length, (0, 0, 0), (0, 0, -1)))
    s = s.cut(_hex(2.5, 1.6).translate((0, 0, P.M3_HEAD_H - 1.6)))
    return [(s.val(), "steel")]


def nut():
    """M3 hex nut, axis Z, z = 0 .. M3_NUT_H, corners on the X axis."""
    return [(_hex(P.M3_NUT_AF, P.M3_NUT_H, 3.0).val(), "steel")]


def perfboard():
    """50 x 70 perfboard with everything on it, laid out as board.py says.
    Origin = centre of the underside, robot axes."""
    return [(shape, family) for _group, shape, family in board_groups()]


def circuit_board():
    """The circuit board made to order (hardware/kicad) with everything on
    it, the fuse too.  Origin and axes as perfboard(): it stands on the same
    posts."""
    return [(shape, family) for _group, shape, family in board_groups(fab=True)]


def board_groups(fab=False):
    """Either board as [(group, shape, family)].  The group says what the
    builder handles as one piece: "board" (the board with all that is
    soldered to it), "esp32", "driver_left", "driver_right", and on the
    circuit board "fuse".  Stand-in blocks, laid out as board.py says."""
    return [(group, shape, family) for _part, group, shape, family in board_parts(fab)]


def board_parts(fab=False):
    """board_groups() with, first, the name of the part each shape belongs
    to: what is soldered in as one thing ("esp_socket_J1", "converter",
    "C1", "terminal").  The board itself is "pcb", and what a machine places
    on the circuit board "smd" and "switch_left", "switch_right"."""
    hx, hy = P.PCB_HOLE_DX / 2, P.PCB_HOLE_DY / 2
    t = P.PCB_T
    socket, plug = B.SOCKET_H, B.PLUG_H     # pin socket, and the plastic of the pins that go into it
    up = t + socket + plug                  # underside of a plugged-in module
    if fab:
        board = (cq.Workplane("XY").box(P.FAB_PCB_L, P.FAB_PCB_W, t, centered=(True, True, False))
                 .edges("|Z").fillet(P.FAB_PCB_CORNER_R))
    else:
        board = box(-P.PCB_L / 2, P.PCB_L / 2, -P.PCB_W / 2, P.PCB_W / 2, 0, t)
    for sx in (-1, 1):
        for sy in (-1, 1):
            board = board.cut(cyl(3.2, t, (sx * hx, sy * hy, 0), (0, 0, 1)))
    out = [("pcb", "board", board.val(), "pcb")]

    def add(part, shape, family, group="board"):
        out.append((part, group, shape.val(), family))

    def strip(part, col0, col1, row0, row1, z0, z1, family="socket"):
        """A row of pin sockets / headers over these holes."""
        h = B.PITCH / 2
        add(part, box(B.x(col0) - h, B.x(col1) + h, B.y(row0) - h, B.y(row1) + h, z0, z1), family)

    # ESP32-S3 devkit
    for name, row in (("J1", B.ESP_J1_ROW), ("J3", B.ESP_J3_ROW)):
        strip(f"esp_socket_{name}", *B.ESP_COLS, row, row, t, up)
    x0, x1, y0, y1 = B.esp_body()
    yc = (y0 + y1) / 2
    add("esp32", box(x0, x1, y0, y1, up, up + 1.6), "module", "esp32")
    ax0, ax1, ay0, ay1 = B.esp_antenna()                                                     # radio module: its can,
    add("esp32", box(ax1 - B.ESP_MODULE[0], ax0, ay0, ay1, up + 1.6, up + 4.8), "steel", "esp32")
    add("esp32", box(ax0, ax1, ay0, ay1, up + 1.6, up + 2.4), "black", "esp32")                       # and the antenna beyond the board
    for sy in (-1, 1):                                                                       # USB sockets
        yu = yc + sy * B.ESP_USB_OFFSET
        add("esp32", box(x0 - 1.0, x0 + 4.6, yu - 3.75, yu + 3.75, up + 1.6, up + 4.3), "steel", "esp32")
    # stepper drivers with heat sinks
    for side in B.DRIVER_COL:
        c = B.DRIVER_COL[side]
        for name, row in (("signal", B.DRIVER_SIGNAL_ROW), ("power", B.DRIVER_POWER_ROW)):
            strip(f"driver_socket_{side}_{name}", c, c + 7, row, row, t, up)
        x0, x1, y0, y1 = B.driver_body(side)
        add(f"driver_{side}", box(x0, x1, y0, y1, up, up + 1.6), "driver", f"driver_{side}")
        xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
        add(f"driver_{side}", box(xc - 4.5, xc + 4.5, yc - 4.5, yc + 4.5, up + 1.6, up + 7.6), "steel", f"driver_{side}")
        cols = B.motor_cols(side)
        strip(f"motor_header_{side}", cols[0], cols[-1], B.MOTOR_ROW, B.MOTOR_ROW, t, t + 8.5)
    # IMU on its pin header, 5 V converter, LED strip header
    strip("imu", B.IMU_COL, B.IMU_COL + 7, B.IMU_ROW, B.IMU_ROW, t, t + plug)
    x0, x1, y0, y1 = B.imu_body()
    add("imu", box(x0, x1, y0, y1, t + plug, t + plug + 1.6), "blue")
    x0, x1, y0, y1 = B.CONVERTER
    add("converter", box(x0, x1, y0, y1, t + 0.5, t + 2.1), "blue")
    add("converter", box(x0 + 7, x0 + 14, y0 + 5, y0 + 12, t + 2.1, t + 5.5), "black")                    # its coil
    strip("strip_header", B.STRIP_COL, B.STRIP_COL, B.STRIP_ROWS[0], B.STRIP_ROWS[-1], t, t + 8.5)
    # the two capacitors
    for ref, _value, _use, a, b, fit in B.SMALL:
        if fit == "can":
            at = ((B.x(a[0]) + B.x(b[0])) / 2, (B.y(a[1]) + B.y(b[1])) / 2, t)
            add(ref, cyl(B.CAN_D, B.CAN_H, at, (0, 0, 1)), "black")
    if not fab:
        return out

    # Only on the circuit board: the parts a machine places, the DIP switch
    # under each driver, the terminal block, and the fuse in its holder.
    for ref in B.SMD:
        (x0, x1, y0, y1), high = B.smd_body(ref)
        add("smd", box(x0, x1, y0, y1, t, t + high), "strip" if ref.startswith("C") else "black")
    for side in B.SWITCH_REF:
        x0, x1, y0, y1 = B.switch_body(side, B.SWITCH_PLASTIC)
        _cx, cy = B.switch_centre(side)
        top = t + B.SWITCH_BODY[2] - 0.6
        add(f"switch_{side}", box(x0, x1, y0, y1, t + 0.4, top), "strap")
        for x, _y in B.switch_pins(side)[:len(B.SWITCH_WAYS)]:                               # its four slides
            add(f"switch_{side}", box(x - 0.6, x + 0.6, cy - 0.2, cy + 1.9, top, top + 0.6), "strip")
    x0, x1, y0, y1 = B.terminal_body()
    wires = B.TERMINAL_WIRES
    body = box(x0, x1, y0, y1, t, t + B.TERMINAL_H).edges(("<X" if wires < 0 else ">X") + " and >Z").chamfer(2.2)
    face = sorted((B.terminal_face(), B.terminal_face(4.0)))
    for name in B.TERMINAL_PINS:
        px, py = B.POWER_PADS[name]
        xs = px - wires * 0.6
        body = body.cut(cyl(3.0, 2.5, (xs, py, t + B.TERMINAL_H - 2.5), (0, 0, 1)))          # the screw's well
        body = body.cut(box(*face, py - 1.25, py + 1.25, t + 1.2, t + 4.0))                  # the wire's opening
        add("terminal", cyl(2.6, 1.0, (xs, py, t + B.TERMINAL_H - 2.5), (0, 0, 1)), "steel")
    add("terminal", body, "terminal")
    x0, x1, y0, y1 = B.fuse_holder_body()
    add("fuse_holder", box(x0, x1, y0, y1, t, t + B.FUSE_HOLDER[2]).edges("|Z").fillet(0.6), "socket")
    x0, x1, y0, y1 = B.fuse_body()
    z0 = t + B.FUSE_HOLDER[2]
    add("fuse", box(x0, x1, y0, y1, z0, z0 + B.FUSE_BODY[2]).edges("|X").fillet(1.0), "fuse", "fuse")
    return out


def can_marks(ref):
    """What tells the two leads of a large capacitor apart, as [(shape,
    family)] in the board's own frame: a + on the can's top, over its plus
    lead, and the pale stripe a real can carries down its side at the minus
    lead.  Not in board_parts(): the two 3D pages draw them, the simulator's
    model does without."""
    _value, _use, a, b, _fit = next(row[1:] for row in B.SMALL if row[0] == ref)
    (px, py), (mx, my) = (B.x(a[0]), B.y(a[1])), (B.x(b[0]), B.y(b[1]))        # first hole = plus
    cx, cy = (px + mx) / 2, (py + my) / 2
    turn = math.degrees(math.atan2(py - my, px - mx))                          # the plus lead lies this way
    r, top = B.CAN_D / 2, P.PCB_T + B.CAN_H
    arm, wide, high = 1.45, 0.65, 0.3
    plus = box(-arm, arm, -wide / 2, wide / 2, top, top + high).union(box(-wide / 2, wide / 2, -arm, arm, top, top + high))
    stripe = (cq.Workplane("XY").circle(r + 0.15).circle(r).extrude(B.CAN_H - 2.0).translate((0, 0, P.PCB_T + 1.0))
              .intersect(box(-r - 1, -r * math.cos(math.radians(38)), -r, r, P.PCB_T, top)))

    def placed(shape, dx):
        return (shape.val().translate(cq.Vector(dx, 0, 0)).rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), turn)
                .translate(cq.Vector(cx, cy, 0)))

    return [(placed(plus, r - arm - 0.25), "strip"), (placed(stripe, 0), "strip")]


def small_part(ref):
    """A resistor, the diode or the small capacitor as it stands on the
    perfboard, as [(shape, family)] in the board's own frame (underside at
    z = 0).  The two large capacitors are in board_parts()."""
    _value, _use, a, b, fit = next(row[1:] for row in B.SMALL if row[0] == ref)
    t, wire = P.PCB_T, 0.6
    (ax, ay), (bx, by) = (B.x(a[0]), B.y(a[1])), (B.x(b[0]), B.y(b[1]))
    span = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
    along = ((bx - ax) / span, (by - ay) / span, 0)
    mid = ((ax + bx) / 2, (ay + by) / 2)

    def at(d, z):
        """The point d along the part from its middle, at height z."""
        return (mid[0] + along[0] * d, mid[1] + along[1] * d, z)

    if fit == "upright":                                    # stands on its first hole, its lead bent over to the second
        top = t + 8.3
        return [(cyl(2.3, 6.0, (ax, ay, t + 0.8), (0, 0, 1)).val(), "resistor"),
                (cyl(wire, top - t, (ax, ay, t), (0, 0, 1)).val(), "steel"),
                (cyl(wire, span, (ax, ay, top), along).val(), "steel"),
                (cyl(wire, top - t, (bx, by, t), (0, 0, 1)).val(), "steel")]
    high = t + 1.5
    legs = [(cyl(wire, span, (ax, ay, high), along).val(), "steel")]
    legs += [(cyl(wire, high - t, (x, y, t), (0, 0, 1)).val(), "steel") for x, y in ((ax, ay), (bx, by))]
    if ref.startswith("C"):                                 # a ceramic disc, on edge
        return [(box(-2.5, 2.5, -1.2, 1.2, high - 0.4, high + 3.6).val()
                 .rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), 90 if abs(along[1]) > 0.5 else 0)
                 .translate(cq.Vector(mid[0], mid[1], 0)), "fuse")] + legs
    if ref.startswith("D"):                                 # its stripe at the first hole
        return [(cyl(2.6, 5.0, at(-2.5, high), along).val(), "black"),
                (cyl(2.7, 0.9, at(-2.1, high), along).val(), "strip")] + legs
    return [(cyl(2.3, 6.0, at(-3.0, high), along).val(), "resistor")] + legs


def led_strip():
    """Addressable LED strip.  Origin = middle of the sticky side, strip along
    X with its first LED (the input end) at -X, LEDs facing +Z."""
    half = P.STRIP_LEDS * P.STRIP_PITCH / 2
    out = [(box(-half, half, -P.STRIP_W / 2, P.STRIP_W / 2, 0, 0.3).val(), "strip")]
    for i in range(P.STRIP_LEDS):
        xc = -half + (i + 0.5) * P.STRIP_PITCH
        out.append((box(xc - 2.5, xc + 2.5, -2.5, 2.5, 0.3, P.STRIP_H).val(), "led"))
    return out


def battery():
    """3S pack.  Origin = centre of the underside, long side along X."""
    b = (cq.Workplane("XY").rect(P.BATT_L, P.BATT_W).extrude(P.BATT_H)
         .edges("|X").fillet(3.0))
    return [(b.val(), "battery")]


def strap():
    """Velcro strap looped over the battery and under the battery shelf.
    Origin = centre of the shelf's bottom face, strap centred on x = 0."""
    y_s = P.STRAP_Y
    top = P.SHELF_T + P.BATT_H
    hb = P.BATT_W / 2
    outer = [(-y_s - 0.6, -1), (y_s + 0.6, -1), (y_s + 0.6, P.SHELF_T), (hb + 1, top + 1),
             (-hb - 1, top + 1), (-y_s - 0.6, P.SHELF_T)]
    inner = [(-y_s + 0.6, 0), (y_s - 0.6, 0), (y_s - 0.6, P.SHELF_T + 0.4), (hb, top),
             (-hb, top), (-y_s + 0.6, P.SHELF_T + 0.4)]
    s = cq.Workplane("YZ").polyline(outer).close().extrude(P.STRAP_W)
    s = s.cut(cq.Workplane("YZ").polyline(inner).close().extrude(P.STRAP_W))
    return [(s.translate((-P.STRAP_W / 2, 0, 0)).val(), "strap")]


def rocker_switch():
    """KCD1 rocker switch (21 x 15 bezel).  Panel face at z = 0, +Z = outside."""
    body_h = 13.5
    out = [(box(-10.5, 10.5, -7.5, 7.5, 0, 2).val(), "black"),
           (box(-9.5, 9.5, -6.4, 6.4, -body_h, 0).val(), "black"),
           (box(-7.5, 7.5, -5, 5, 2, 3.4).val(), "strap")]
    for sx in (-1, 1):
        out.append((box(sx * 5 - 0.4, sx * 5 + 0.4, -2.4, 2.4, -P.SWITCH_DEPTH, -body_h).val(), "steel"))
    return out


def dc_jack():
    """Panel-mount DC barrel jack.  Panel face at z = 0, +Z = outside."""
    body = cyl(14.5, 2, (0, 0, 0), (0, 0, 1)).union(cyl(12.0, 15, (0, 0, 0), (0, 0, -1)))
    body = body.cut(cyl(6.0, 10, (0, 0, 2), (0, 0, -1)))
    lugs = box(-3, 3, -0.4, 0.4, -P.JACK_DEPTH, -15)
    ring = _hex(14.0, 2.0, 12.0).translate((0, 0, -P.SHELF_T - 2.0))
    return [(body.val(), "black"), (lugs.val(), "steel"), (ring.val(), "steel")]
