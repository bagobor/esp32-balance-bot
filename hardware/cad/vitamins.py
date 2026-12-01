"""Bought parts ("vitamins") as simple solids.  Used for the renders and the
interference checks only - never exported for printing.

Each builder returns a list of (shape, family) so one vitamin can carry more
than one colour.  Local frames are documented per function.
"""
import math

import cadquery as cq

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
    """50 x 70 perfboard with a devkit and two stepper drivers.
    Origin = centre of the underside, robot axes."""
    hx, hy = P.PCB_HOLE_DX / 2, P.PCB_HOLE_DY / 2
    t = P.PCB_T
    board = box(-P.PCB_L / 2, P.PCB_L / 2, -P.PCB_W / 2, P.PCB_W / 2, 0, t)
    for sx in (-1, 1):
        for sy in (-1, 1):
            board = board.cut(cyl(3.2, t, (sx * hx, sy * hy, 0), (0, 0, 1)))
    out = [(board.val(), "pcb")]
    # ESP32-S3 devkit on pin sockets (about 63 x 25.4)
    yc = -6.5
    out.append((box(-29, 29, yc - 12.7, yc + 12.7, t, t + 8.5).val(), "socket"))
    out.append((box(-31.5, 31.5, yc - 12.7, yc + 12.7, t + 8.5, t + 10.1).val(), "module"))
    out.append((box(-30.5, -12.5, yc - 7.8, yc + 7.8, t + 10.1, t + 13.3).val(), "steel"))
    out.append((box(27.5, 32.5, yc - 4.5, yc + 4.5, t + 10.1, t + 13.3).val(), "steel"))   # USB
    # two stepper drivers (about 20.3 x 15.3) with heat sinks
    for sx in (-1, 1):
        xc, yd = sx * 12.0, 16.0
        out.append((box(xc - 10.15, xc + 10.15, yd - 7.65, yd + 7.65, t, t + 8.5).val(), "socket"))
        out.append((box(xc - 10.15, xc + 10.15, yd - 7.65, yd + 7.65, t + 8.5, t + 10.1).val(), "driver"))
        out.append((box(xc - 4.5, xc + 4.5, yd - 4.5, yd + 4.5, t + 10.1, t + 16.1).val(), "steel"))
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
