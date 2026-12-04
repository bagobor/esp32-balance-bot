"""The robot's wires, for the 3D assembly page (asmmesh.py) only.

They are drawn where they end up, without slack: the motor cables through
the notch in the electronics shelf, the LED strip's lead down through the
slot in the two upper shelves, the switch's wires and the battery connector's
leads through the battery shelf's window.  Nothing is printed or checked
from this file, and the pictures of the guide do not show wires.

A wire is a list of points in robot coordinates (millimetres), from the end
it is drawn from first; tube() rounds its corners and makes it a mesh.
pieces() returns what asmmesh.py adds to its pieces.
"""
import numpy as np

import board as B
import params as P
import simmesh
from parts import box

FRAME, WIRING, MOTORS = 5, 4, 6      # the steps of assembly.py that take wires, and the frame step's wiring stage
SIGNAL_R, POWER_R = 0.55, 0.75      # radius of a signal wire and of a battery wire with its insulation
STEP = 3.0                          # a ring of the tube at least this often, so that a wire can be drawn in part
T = P.PCB_T
HEADER_TOP = P.PCB_Z + T + 8.5      # the top of a pin header on the board, as vitamins.py draws it
PLUG_H = 8.0                        # the plug's housing above it
PLUG_TOP = HEADER_TOP + PLUG_H

# Beside the left end of the board, between it and the shelf's flange, there
# is room for two wires side by side.
LANE_IN, LANE_OUT = -42.2, -44.0
# The half of the battery connector that stays in the robot hangs under the
# battery shelf's window, where the battery's lead comes down: an XT60,
# 15.5 x 8.1 mm and 16 long, its two leads out of the lower end.
XT60 = (-44.65, -36.55, -10.75, 4.75, 54.0, 70.0)        # x0, x1, y0, y1, z0, z1
XT60_X, XT60_PLUS_Y, XT60_MINUS_Y = -40.6, -6.6, 0.6
# Method A's fuse holder hangs in the battery's + lead, upright beside the board.
INLINE_FUSE = (-44.5, -36.5, 8.5, 18.5, 38.0, 64.0)
WINDOW_Y = (6.6, 9.6)               # where the switch's two wires pass the battery shelf's window
SWITCH_LUG_Z = (P.PLATE_Z_MAX - 13.5, P.PLATE_Z_MAX - P.SWITCH_DEPTH)    # its solder lugs, top and bottom


def tube(points, radius, sides=8, bend=3.0):
    """A round wire along these points as (vertices, normals, triangles,
    edges), in the counts and the axes of simmesh._mesh.  The triangles run
    from the first point to the last, so the first n of them are the wire
    drawn that far."""
    corner = [np.array(p, dtype=float) for p in points]
    path = [corner[0]]
    for before, at, after in zip(corner, corner[1:], corner[2:]):        # round every corner
        a, c = before - at, after - at
        d = min(bend, np.linalg.norm(a) / 2, np.linalg.norm(c) / 2)
        p0, p1 = at + a / np.linalg.norm(a) * d, at + c / np.linalg.norm(c) * d
        path += [(1 - t) ** 2 * p0 + 2 * t * (1 - t) * at + t * t * p1 for t in np.linspace(0, 1, 6)]
    path.append(corner[-1])
    fine = [path[0]]
    for a, b in zip(path, path[1:]):                                     # and never a long step
        n = max(1, int(np.ceil(np.linalg.norm(b - a) / STEP)))
        fine += [a + (b - a) * k / n for k in range(1, n + 1)]
    path = np.array(fine)

    along = np.gradient(path, axis=0)
    along /= np.linalg.norm(along, axis=1)[:, None]
    side = np.cross(along[0], (0, 0, 1) if abs(along[0][2]) < 0.9 else (1, 0, 0))
    vertices, normals = [], []
    for at, t in zip(path, along):                                       # carry the cross-section along without twist
        side = side - t * (side @ t)
        side /= np.linalg.norm(side)
        other = np.cross(t, side)
        for k in range(sides):
            angle = 2 * np.pi * k / sides
            out = np.cos(angle) * side + np.sin(angle) * other
            vertices.append(at + radius * out)
            normals.append(out)
    rings = len(path)
    first, last = len(vertices), len(vertices) + 1
    vertices += [path[0], path[-1]]
    normals += [-along[0], along[-1]]
    triangles = [(first, (k + 1) % sides, k) for k in range(sides)]      # the cap at the start
    for r in range(rings - 1):
        for k in range(sides):
            a, b = r * sides + k, r * sides + (k + 1) % sides
            triangles += [(a, b, a + sides), (b, b + sides, a + sides)]
    end = (rings - 1) * sides
    triangles += [(last, end + k, end + (k + 1) % sides) for k in range(sides)]

    to_sim = lambda v: np.array(v)[:, (1, 2, 0)]                         # noqa: E731  CAD Y, Z, X
    return (np.round(to_sim(vertices) * (1e-3 / simmesh.UNIT)).astype(np.int64), np.round(to_sim(normals) * 127),
            np.array(triangles, dtype=np.int64), np.zeros((0, 2), dtype=np.int64))


def _block(x0, x1, y0, y1, z0, z1):
    return box(x0, x1, y0, y1, z0, z1).val()


def _plug(xs, ys):
    """The housing of a plug on the header pins at these places."""
    h = B.PITCH / 2
    return _block(min(xs) - h, max(xs) + h, min(ys) - h, max(ys) + h, HEADER_TOP, PLUG_TOP)


def _piece(name, label, step, grow, variant="", kind="wire", after=0.0):
    return dict(name=name, label=label, kind=kind, step=step, variant=variant, explode=(0, 0, 0), moves=[],
                pop=None, grow=grow, after=after, shapes=[], tubes=[])


def motor_cable(side):
    """Four wires from the top of a motor, forward under the electronics
    shelf, up through the notch in its front edge and back to the header in
    front of that motor's driver."""
    s = {"right": 1, "left": -1}[side]
    piece = _piece(f"motor_cable_{side}", "Motor cable", MOTORS, 5, after=0.9)
    pins = [B.x(col) for col in B.motor_cols(side)]
    y_pin = B.y(B.MOTOR_ROW)
    out_x = sorted(s * (P.PLATE_INNER_X - P.MOTOR_LENGTH + d) for d in (3, 5, 7, 9))    # where they leave the motor
    notch_x = sorted(s * d for d in (2.4, 4.4, 6.4, 8.4))
    top, gap = P.MOTOR_FACE / 2, (P.MOTOR_FACE / 2 + P.SHELF_ELEC_Z) / 2
    y_notch = P.SHELF_DEPTH / 2 - 2.4                                    # in front of either board's edge
    for xm, xn, xp, family in zip(out_x, notch_x, pins, ("wire_black", "wire_green", "wire_red", "wire_blue")):
        piece["tubes"].append(([(xm, 8, top), (xm, 8, gap), (xn, y_notch, gap), (xn, y_notch, P.PCB_Z + 7),
                                (xp, y_notch, PLUG_TOP + 3.4), (xp, y_pin, PLUG_TOP + 3.4), (xp, y_pin, PLUG_TOP)],
                               SIGNAL_R, family))
    piece["shapes"].append((_plug(pins, [y_pin]), "socket"))
    return piece


def strip_lead():
    """The LED strip's three wires, from their plug on the board up through
    the slot in the battery shelf and the top shelf to the strip's input end."""
    piece = _piece("strip_lead", "LED strip's lead, 3 wires", FRAME, WIRING)
    x_pin = B.x(B.STRIP_COL)
    ys = [B.y(row) for row in B.STRIP_ROWS]
    under = P.SHELF_BATT_Z - 6                                           # below the battery shelf, above the drivers
    on_strip = P.PLATE_Z_MAX - P.STRIP_RECESS + 0.3 + SIGNAL_R
    for y_pin, y_slot, family in zip(ys, (P.STRIP_Y - 2, P.STRIP_Y, P.STRIP_Y + 2),
                                     ("wire_red", "wire_green", "wire_black")):          # 5V, DIN, GND
        piece["tubes"].append(([(x_pin, y_pin, PLUG_TOP), (x_pin, y_pin, under), (P.STRIP_SLOT_X, y_slot, under),
                                (P.STRIP_SLOT_X, y_slot, on_strip), (P.STRIP_SLOT_X + 2.8, y_slot, on_strip)],
                               SIGNAL_R, family))
    piece["shapes"].append((_plug([x_pin], ys), "socket"))
    return piece


def _to_switch(start, y_window, lug):
    """From `start`, a list of points below the battery shelf, up through its
    window and past the battery's end to a lug of the switch: lug 0 is the
    one nearer the window, reached from the side; lug 1 from below."""
    x = P.SWITCH_X + (-5, 5)[lug]
    if lug == 0:
        z = sum(SWITCH_LUG_Z) / 2
        return start + [(LANE_IN, y_window, z), (x - 0.4 - POWER_R, 0, z)]
    z = SWITCH_LUG_Z[1] - 2.7                                            # under the other lug, over the straps
    return start + [(LANE_IN, y_window, z), (x, 0, z), (x, 0, SWITCH_LUG_Z[1] + 1.5)]


def power(variant):
    """The battery connector with its two leads, and the switch's two wires:
    method A's soldered to the perfboard with a fuse holder in the + lead,
    method B's screwed into the circuit board's terminal block."""
    lead = _piece(f"battery_lead_{variant}", "XT60 connector with leads", FRAME, WIRING, variant)
    switch = _piece(f"switch_wires_{variant}", "Switch wires", FRAME, WIRING, variant)
    lead["shapes"].append((_block(*XT60), "xt60"))
    plus, minus = (XT60_X, XT60_PLUS_Y, XT60[4]), (XT60_X, XT60_MINUS_Y, XT60[4])
    out = [lead, switch]
    if variant == "B":
        level = P.PCB_Z + T + 2.6                                        # the terminals' wire openings
        pad = {name: (B.terminal_face(2.0), y, level) for name, (_x, y) in B.POWER_PADS.items()
               if name in B.TERMINAL_PINS}

        def into(name, lane):
            """The last two points of a wire: beside the terminal, and in it."""
            return [(lane, pad[name][1], level), pad[name]]

        lead["tubes"] += [
            ([plus, (XT60_X, XT60_PLUS_Y, 50.5), (LANE_IN, XT60_PLUS_Y, 47), (LANE_IN, pad["BAT+"][1], 47)]
             + into("BAT+", LANE_IN), POWER_R, "wire_red"),
            ([minus, (XT60_X, XT60_MINUS_Y, 52.5), (LANE_OUT, XT60_MINUS_Y, 51), (LANE_OUT, pad["BAT-"][1], 51)]
             + into("BAT-", LANE_OUT), POWER_R, "wire_black"),
        ]
        for name, y_window, lug in (("SW1", WINDOW_Y[0], 1), ("SW2", WINDOW_Y[1], 0)):
            start = into(name, LANE_IN)[::-1] + [(LANE_IN, pad[name][1], 58), (LANE_IN, y_window, 62)]
            switch["tubes"].append((_to_switch(start, y_window, lug), POWER_R, "wire_red"))
        return out

    holder = _piece("fuse_inline", "Inline fuse holder with a 5 A fuse", FRAME, WIRING, "A", kind="vitamin")
    holder["shapes"].append((_block(*INLINE_FUSE), "socket"))
    hx, hy = (INLINE_FUSE[0] + INLINE_FUSE[1]) / 2, (INLINE_FUSE[2] + INLINE_FUSE[3]) / 2
    board_top = P.PCB_Z + T
    (px, py), (mx, my) = [(B.x(col), B.y(row)) for col, row in (B.BATTERY_PLUS[0], B.BATTERY_MINUS[0])]
    low = P.SHELF_ELEC_Z + P.SHELF_T + 2.4                               # over the shelf, under the holder
    lead["tubes"] += [
        ([plus, (XT60_X, XT60_PLUS_Y, low), (hx, hy, low), (hx, hy, INLINE_FUSE[4] + 0.5)], POWER_R, "wire_red"),
        ([minus, (XT60_X, XT60_MINUS_Y, 44.5), (-33, XT60_MINUS_Y, 44.5), (-33, my, 44.5), (mx, my, 44.5),
          (mx, my, board_top)], POWER_R, "wire_black"),
    ]
    switch["tubes"] += [
        (_to_switch([(hx, hy, INLINE_FUSE[5] - 0.5), (hx, hy, 67), (LANE_IN, WINDOW_Y[1], 70)], WINDOW_Y[1], 0),
         POWER_R, "wire_red"),
        (_to_switch([(px, py, board_top), (px, py, 47), (LANE_IN, py, 47), (LANE_IN, WINDOW_Y[0], 52)],
                    WINDOW_Y[0], 1), POWER_R, "wire_red"),
    ]
    return out + [holder]


def pieces():
    """Every wire as a piece for asmmesh.py: like its own, with "grow" (the
    stage of its step in which it is drawn, from its first point on),
    "tubes" [(points, radius, family)] and "after" (how much of the wires
    must be drawn before the piece's solids, a plug or a connector, show)."""
    return [motor_cable("left"), motor_cable("right"), strip_lead()] + power("A") + power("B")
