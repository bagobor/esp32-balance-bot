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
    out = [("board", board.val(), "pcb")]

    def add(shape, family, group="board"):
        out.append((group, shape.val(), family))

    def strip(col0, col1, row0, row1, z0, z1, family="socket"):
        """A row of pin sockets / headers over these holes."""
        h = B.PITCH / 2
        add(box(B.x(col0) - h, B.x(col1) + h, B.y(row0) - h, B.y(row1) + h, z0, z1), family)

    # ESP32-S3 devkit
    for row in (B.ESP_J1_ROW, B.ESP_J3_ROW):
        strip(*B.ESP_COLS, row, row, t, up)
    x0, x1, y0, y1 = B.esp_body()
    yc = (y0 + y1) / 2
    add(box(x0, x1, y0, y1, up, up + 1.6), "module", "esp32")
    ax0, ax1, ay0, ay1 = B.esp_antenna()                                                     # radio module: its can,
    add(box(ax1 - B.ESP_MODULE[0], ax0, ay0, ay1, up + 1.6, up + 4.8), "steel", "esp32")
    add(box(ax0, ax1, ay0, ay1, up + 1.6, up + 2.4), "black", "esp32")                       # and the antenna beyond the board
    for sy in (-1, 1):                                                                       # USB sockets
        yu = yc + sy * B.ESP_USB_OFFSET
        add(box(x0 - 1.0, x0 + 4.6, yu - 3.75, yu + 3.75, up + 1.6, up + 4.3), "steel", "esp32")
    # stepper drivers with heat sinks
    for side in B.DRIVER_COL:
        c = B.DRIVER_COL[side]
        for row in (B.DRIVER_SIGNAL_ROW, B.DRIVER_POWER_ROW):
            strip(c, c + 7, row, row, t, up)
        x0, x1, y0, y1 = B.driver_body(side)
        add(box(x0, x1, y0, y1, up, up + 1.6), "driver", f"driver_{side}")
        xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
        add(box(xc - 4.5, xc + 4.5, yc - 4.5, yc + 4.5, up + 1.6, up + 7.6), "steel", f"driver_{side}")
        cols = B.motor_cols(side)
        strip(cols[0], cols[-1], B.MOTOR_ROW, B.MOTOR_ROW, t, t + 8.5)     # motor header
    # IMU on its pin header, 5 V converter, LED strip header
    strip(B.IMU_COL, B.IMU_COL + 7, B.IMU_ROW, B.IMU_ROW, t, t + plug)
    x0, x1, y0, y1 = B.imu_body()
    add(box(x0, x1, y0, y1, t + plug, t + plug + 1.6), "blue")
    x0, x1, y0, y1 = B.CONVERTER
    add(box(x0, x1, y0, y1, t + 0.5, t + 2.1), "blue")
    add(box(x0 + 7, x0 + 14, y0 + 5, y0 + 12, t + 2.1, t + 5.5), "black")                    # its coil
    strip(B.STRIP_COL, B.STRIP_COL, B.STRIP_ROWS[0], B.STRIP_ROWS[-1], t, t + 8.5)
    # the two capacitors
    for ref, _value, _use, a, b, fit in B.SMALL:
        if fit == "can":
            at = ((B.x(a[0]) + B.x(b[0])) / 2, (B.y(a[1]) + B.y(b[1])) / 2, t)
            add(cyl(B.CAN_D, B.CAN_H, at, (0, 0, 1)), "black")
    if not fab:
        return out

    # Only on the circuit board: the parts a machine places, the DIP switch
    # under each driver, the terminal block, and the fuse in its holder.
    for ref in B.SMD:
        (x0, x1, y0, y1), high = B.smd_body(ref)
        add(box(x0, x1, y0, y1, t, t + high), "strip" if ref.startswith("C") else "black")
    for side in B.SWITCH_REF:
        x0, x1, y0, y1 = B.switch_body(side, B.SWITCH_PLASTIC)
        _cx, cy = B.switch_centre(side)
        top = t + B.SWITCH_BODY[2] - 0.6
        add(box(x0, x1, y0, y1, t + 0.4, top), "strap")
        for x, _y in B.switch_pins(side)[:len(B.SWITCH_WAYS)]:                               # its four slides
            add(box(x - 0.6, x + 0.6, cy - 0.2, cy + 1.9, top, top + 0.6), "strip")
    x0, x1, y0, y1 = B.terminal_body()
    wires = B.TERMINAL_WIRES
    body = box(x0, x1, y0, y1, t, t + B.TERMINAL_H).edges(("<X" if wires < 0 else ">X") + " and >Z").chamfer(2.2)
    face = sorted((B.terminal_face(), B.terminal_face(4.0)))
    for name in B.TERMINAL_PINS:
        px, py = B.POWER_PADS[name]
        xs = px - wires * 0.6
        body = body.cut(cyl(3.0, 2.5, (xs, py, t + B.TERMINAL_H - 2.5), (0, 0, 1)))          # the screw's well
        body = body.cut(box(*face, py - 1.25, py + 1.25, t + 1.2, t + 4.0))                  # the wire's opening
        add(cyl(2.6, 1.0, (xs, py, t + B.TERMINAL_H - 2.5), (0, 0, 1)), "steel")
    add(body, "terminal")
    x0, x1, y0, y1 = B.fuse_holder_body()
    add(box(x0, x1, y0, y1, t, t + B.FUSE_HOLDER[2]).edges("|Z").fillet(0.6), "socket")
    x0, x1, y0, y1 = B.fuse_body()
    z0 = t + B.FUSE_HOLDER[2]
    add(box(x0, x1, y0, y1, z0, z0 + B.FUSE_BODY[2]).edges("|X").fillet(1.0), "fuse", "fuse")
    return out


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
