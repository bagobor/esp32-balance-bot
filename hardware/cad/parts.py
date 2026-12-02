"""Printed parts.  Every function returns the part in its PRINT orientation
(Z up, sitting on the bed at z = 0) - exactly what is written to STL/STEP.
"""
import math

import cadquery as cq

import lettering
import params as P

C = P.PRINT_HOLE_COMP


# ---------------------------------------------------------------------------
# small solid helpers
# ---------------------------------------------------------------------------
def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane(obj=cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, cq.Vector(x0, y0, z0)))


def cyl(d, length, start, direction):
    """Cylinder of diameter d starting at `start`, running along `direction`."""
    return cq.Workplane(obj=cq.Solid.makeCylinder(d / 2, length, cq.Vector(*start), cq.Vector(*direction)))


def rounded_box(cx, cy, lx, ly, z0, z1, r):
    """Box centred on (cx, cy) with its vertical edges rounded."""
    return (cq.Workplane("XY").rect(lx, ly).extrude(z1 - z0)
            .edges("|Z").fillet(r).translate((cx, cy, z0)))


def hex_prism_x(af, x0, x1, y, z):
    """Hexagonal prism along X, flats horizontal (short bridge when printed)."""
    r = af / math.sqrt(3)
    pts = [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in range(0, 360, 60)]
    # "YZ" workplane: local x = Y, local y = Z, extrusion along +X
    return cq.Workplane("YZ").polyline(pts).close().extrude(x1 - x0).translate((x0, y, z))


# ---------------------------------------------------------------------------
# 1. side plate
# ---------------------------------------------------------------------------
def _plate_outline(inset, z0, z1):
    """The plate's outline, `inset` in from the edge: straight sides, rounded
    top corners, and a half circle about the axle at the bottom."""
    w, top = P.PLATE_W - 2 * inset, P.PLATE_Z_MAX - inset
    upper = (box(-w / 2, w / 2, 0, top, z0, z1)
             .edges("|Z").edges(">Y").fillet(max(P.PLATE_CORNER_R - inset, 0.5)))
    return upper.union(cyl(w, z1 - z0, (0, 0, z0), (0, 0, 1)))


def side_plate():
    """Inner face on the bed, ribs up.  Local X = robot Y, local Y = robot Z,
    origin = axle.

    The ribs on the outer face make the plate stiffer against bending
    sideways: one runs around the edge, one around each window, and rungs
    join the two.  The screw heads sit in the fields between them.
    """
    t, top, rung = P.PLATE_T, P.PLATE_T + P.PLATE_RIB_H, P.PLATE_RUNG_W
    plate = _plate_outline(0, 0, top).cut(_plate_outline(P.PLATE_RIB_W, t, top))
    reach = P.PLATE_W / 2 - P.PLATE_RIB_W / 2          # the rungs end inside the edge rib
    for z0, z1 in window_spans():
        plate = plate.union(rounded_box(0, (z0 + z1) / 2, P.WINDOW_W + 2 * rung, z1 - z0 + 2 * rung,
                                        t, top, P.WINDOW_R + rung))
        for a, b in ((z0 - rung, z0), (z1, z1 + rung)):
            plate = plate.union(box(-reach, reach, a, b, t, top))

    cuts = [cyl(P.MOTOR_BOSS_HOLE_D + C, top, (0, 0, 0), (0, 0, 1))]
    s = P.MOTOR_HOLE_SPACING / 2
    pts = [(sx * s, sy * s) for sx in (-1, 1) for sy in (-1, 1)]
    pts += [(sy * P.SHELF_HOLE_Y, z) for z in P.SHELF_HOLE_LEVELS for sy in (-1, 1)]
    cuts += [cyl(P.M3_CLEAR_D + C, top, (x, y, 0), (0, 0, 1)) for x, y in pts]

    for z0, z1 in window_spans():
        cuts.append(rounded_box(0, (z0 + z1) / 2, P.WINDOW_W, z1 - z0, 0, top, P.WINDOW_R))

    for c in cuts:
        plate = plate.cut(c)
    return plate


def window_spans():
    """(z0, z1) of the lightening windows: the free plate between two shelf
    flanges, minus a margin so the screw-hole areas stay solid."""
    m = P.WINDOW_MARGIN
    bays = [
        (P.SHELF_ELEC_Z + P.FLANGE_H + m, P.SHELF_BATT_Z - m),
        (P.SHELF_BATT_Z + P.FLANGE_H + m, P.PLATE_Z_MAX - P.FLANGE_H - m),
    ]
    return [(a, b) for a, b in bays if b - a >= 2 * P.WINDOW_R + 2]


# ---------------------------------------------------------------------------
# 2. shelves
# ---------------------------------------------------------------------------
def _shelf_base():
    """Tray: plate on the bed, a flange standing up at each X end and a wall
    along the front and the back.

    The walls turn the flat tray into a beam.  When the frame is pushed
    sideways a shelf bends most next to its flanges and not at all in the
    middle, so the walls are full height at the flanges and scooped low
    between them.
    """
    hl, hd = P.SHELF_L / 2, P.SHELF_DEPTH / 2
    xi = hl - P.FLANGE_T                      # inner face of the flanges
    s = box(-hl, hl, -hd, hd, 0, P.SHELF_T)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * xi, sx * hl))
        s = s.union(box(x0, x1, -hd, hd, 0, P.FLANGE_H))
    rise = P.FLANGE_H - P.SHELF_WALL_MIN
    r = (xi * xi + rise * rise) / (2 * rise)  # arc through the flange tops and the low middle
    scoop = cyl(2 * r, P.SHELF_DEPTH + 2, (0, -hd - 1, P.SHELF_WALL_MIN + r), (0, 1, 0))
    for sy in (-1, 1):
        y0, y1 = sorted((sy * hd, sy * (hd - P.SHELF_WALL_T)))
        s = s.union(box(-xi, xi, y0, y1, 0, P.FLANGE_H).cut(scoop))
    for sx in (-1, 1):
        for sy in (-1, 1):
            y, z = sy * P.SHELF_HOLE_Y, P.SHELF_HOLE_Z
            s = s.cut(cyl(P.M3_CLEAR_D + C, P.FLANGE_T + 2, (sx * (xi - 1), y, z), (sx, 0, 0)))
            x0, x1 = sorted((sx * xi, sx * (xi + P.NUT_POCKET_DEPTH)))
            s = s.cut(hex_prism_x(P.NUT_POCKET_AF + C, x0, x1, y, z))
    return s


def shelf_electronics():
    """The board stands on four posts.  Each has a slot through it and the
    tray, so the board can shift along X to match its holes."""
    s = _shelf_base()
    top = P.SHELF_T + P.PCB_POST_H
    wall = (P.PCB_POST_W - P.PCB_SLOT_W) / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            at = (sx * P.PCB_HOLE_DX / 2, sy * P.PCB_HOLE_DY / 2, 0)
            post = cq.Workplane("XY").slot2D(P.PCB_SLOT_L + 2 * wall, P.PCB_POST_W).extrude(top)
            slot = cq.Workplane("XY").slot2D(P.PCB_SLOT_L, P.PCB_SLOT_W + C).extrude(top)
            s = s.union(post.translate(at)).cut(slot.translate(at))
    # motor-cable notches, open to the front and back edges
    hd = P.SHELF_DEPTH / 2
    for sy in (-1, 1):
        s = s.cut(rounded_box(0, sy * hd, P.CABLE_CUT_L, 2 * P.CABLE_CUT_D, 0, P.FLANGE_H, P.CABLE_CUT_R))
    return s


def _strip_wire_slot(y):
    """Slot for the LED strip's three wires, against the -X flange."""
    return rounded_box(P.STRIP_SLOT_X, y, P.STRIP_SLOT_L, P.STRIP_SLOT_W, 0, P.FLANGE_H, 1.0)


def shelf_battery():
    s = _shelf_base()
    for sx in (-1, 1):
        for sy in (-1, 1):
            s = s.cut(rounded_box(sx * P.STRAP_X, sy * P.STRAP_Y, P.STRAP_SLOT_L, P.STRAP_SLOT_W,
                                  0, P.SHELF_T, 1.0))
    # cable window against the -X flange (a centred one would cut the strap slots)
    xi = P.SHELF_L / 2 - P.FLANGE_T
    s = s.cut(rounded_box(-(xi - P.CABLE_CUT_D / 2), 0, P.CABLE_CUT_D, P.CABLE_CUT_L,
                          0, P.SHELF_T, P.CABLE_CUT_R))
    # the LED strip's wires pass straight down, beside the end of the battery
    return s.cut(_strip_wire_slot(P.STRIP_Y))


STRIP_LABEL_JOBS = ("left motor", "remote", "state", "battery", "right motor")   # what P.STRIP_LABELS name


def strip_labels():
    """(text, robot x) of the label of each light.  The first two and the last
    two lights have one job each; the ones between them all show the state, so
    they share a label.  A strip too short for that layout gets none."""
    n = P.STRIP_LEDS
    if n < 5 or not P.STRIP_LABELS:
        return []
    if len(P.STRIP_LABELS) != 5:
        raise ValueError("STRIP_LABELS needs five texts: " + ", ".join(STRIP_LABEL_JOBS))
    at = lambda i: P.STRIP_X + (i - (n - 1) / 2) * P.STRIP_PITCH      # noqa: E731
    return [(text, x) for text, x in zip(P.STRIP_LABELS, (at(0), at(1), P.STRIP_X, at(n - 2), at(n - 1))) if text]


def shelf_top():
    """Printed like the others; mounted upside down (rotated about X), so the
    face on the bed is the robot's top and the part's Y is the robot's -Y.

    The LED strip lies in a channel in that face, with the LEDs below the
    surface.  The channel is deeper than the tray is thick, so a low rib on
    the other side carries its floor.  The printer bridges the channel.

    Each light's label is cut into the same face, on the side of the strip
    you see it from when you stand behind the robot.  It is laid out in robot
    coordinates and mirrored into the part's.
    """
    s = _shelf_base()
    hl, hd = P.SHELF_L / 2, P.SHELF_DEPTH / 2
    y0, y1 = -P.STRIP_Y - P.STRIP_CHANNEL_W / 2, -P.STRIP_Y + P.STRIP_CHANNEL_W / 2
    s = s.union(box(-(hl - P.FLANGE_T), hl - P.FLANGE_T, -(hd - P.SHELF_WALL_T), y1 + P.STRIP_RIB_MARGIN,
                    0, P.STRIP_RECESS + P.STRIP_FLOOR))
    s = s.cut(box(-hl, hl, y0, y1, 0, P.STRIP_RECESS))
    s = s.cut(_strip_wire_slot(-P.STRIP_Y))
    s = s.cut(box(P.SWITCH_X - (P.SWITCH_CUT_L + C) / 2, P.SWITCH_X + (P.SWITCH_CUT_L + C) / 2,
                  -(P.SWITCH_CUT_W + C) / 2, (P.SWITCH_CUT_W + C) / 2, 0, P.SHELF_T))
    s = s.cut(cyl(P.JACK_HOLE_D + C, P.SHELF_T, (P.JACK_X, 0, 0), (0, 0, 1)))
    for text, x in strip_labels():
        s = s.cut(lettering.solid(text, P.STRIP_LABEL_H, P.STRIP_LABEL_STROKE, P.STRIP_LABEL_LAND,
                                  P.STRIP_LABEL_DEPTH).translate((x, P.STRIP_LABEL_Y, 0)).mirror("XZ"))
    return s


# ---------------------------------------------------------------------------
# 3. wheel
# ---------------------------------------------------------------------------
def wheel():
    """Outboard face on the bed, axis = Z.  The hub boss with the clamp is on
    top.  The D flat of the bore faces +Y; the clamp screw comes in along -Y.
    """
    seat_r = P.RIM_SEAT_D / 2
    lip_r = seat_r + P.LIP_H
    in_r = seat_r - P.RIM_WALL
    w, lw = P.RIM_W, P.LIP_W
    hub_r = P.HUB_OD / 2

    # rim profile (r, z).  Bed-side lip is square; the upper lip has a 45 deg
    # underside so it prints without support.
    prof = [(in_r, 0), (lip_r, 0), (lip_r, lw), (seat_r, lw), (seat_r, w - lw),
            (lip_r, w - lw + P.LIP_H), (lip_r, w), (in_r, w)]
    body = cq.Workplane("XZ").polyline(prof).close().revolve(360, (0, 0, 0), (0, 1, 0))
    body = body.union(cyl(P.HUB_OD, P.HUB_L, (0, 0, 0), (0, 0, 1)))
    step = 360 / P.SPOKE_COUNT
    for i in range(P.SPOKE_COUNT):
        spoke = box(hub_r - 1, in_r + 0.5, -P.SPOKE_T / 2, P.SPOKE_T / 2, 0, w)
        body = body.union(spoke.rotate((0, 0, 0), (0, 0, 1), step / 2 + i * step))

    # D bore: circle minus everything beyond the flat
    bore = cyl(P.BORE_D + C, P.HUB_L, (0, 0, 0), (0, 0, 1)).intersect(
        box(-10, 10, -10, P.BORE_FLAT + C / 2, 0, P.HUB_L))
    body = body.cut(bore)

    zc = P.HUB_L - P.CLAMP_FROM_END           # clamp screw axis height
    top = P.HUB_L + 1

    # radial screw hole: teardrop (45 deg roof) so the horizontal hole needs no support
    r = (P.M3_CLOSE_D + C) / 2
    k = r / math.sqrt(2)
    hole = cyl(2 * r, hub_r + 1, (0, 0, zc), (0, 1, 0))
    roof = (cq.Workplane("XZ").polyline([(-k, k), (k, k), (0, 2 * k)]).close()
            .extrude(-(hub_r + 1)).translate((0, 0, zc)))
    body = body.cut(hole).cut(roof)

    # nut slot, open to the inboard end face: the nut drops in from the top
    sw = (P.NUT_POCKET_AF + C) / 2
    slot_floor = zc - (P.NUT_POCKET_AF + C) / math.sqrt(3)   # nut corner rests here
    body = body.cut(box(-sw, sw, P.CLAMP_SLOT_R, P.CLAMP_SLOT_R + P.CLAMP_SLOT_T, slot_floor, top))

    # spot face for the screw head, also open to the top
    sd = P.CLAMP_SEAT_D / 2
    body = body.cut(cyl(P.CLAMP_SEAT_D, hub_r, (0, P.CLAMP_SEAT_R, zc), (0, 1, 0)))
    body = body.cut(box(-sd, sd, P.CLAMP_SEAT_R, P.CLAMP_SEAT_R + hub_r, zc, top))
    return body


# ---------------------------------------------------------------------------
# 4. tyre (TPU)
# ---------------------------------------------------------------------------
def tire():
    ro, ri, w, c = P.TIRE_OD / 2, P.TIRE_ID / 2, P.TIRE_W, P.TIRE_CHAMFER
    prof = [(ri, 0), (ro - c, 0), (ro, c), (ro, w - c), (ro - c, w), (ri, w)]
    t = cq.Workplane("XZ").polyline(prof).close().revolve(360, (0, 0, 0), (0, 1, 0))
    groove = box(ro - P.TREAD_DEPTH, ro + 1, -P.TREAD_W / 2, P.TREAD_W / 2, -1, w + 1)
    cutter = None
    for i in range(P.TREAD_COUNT):
        g = groove.rotate((0, 0, 0), (0, 0, 1), i * 360 / P.TREAD_COUNT)
        cutter = g if cutter is None else cutter.union(g)
    return t.cut(cutter)


# name -> (builder, quantity, material, print note)
PRINTED = {
    "side_plate": (side_plate, 2, "PLA/PETG", "flat side on the bed, ribs up, no supports"),
    "shelf_electronics": (shelf_electronics, 1, "PLA/PETG", "plate on the bed, walls up, no supports"),
    "shelf_battery": (shelf_battery, 1, "PLA/PETG", "plate on the bed, walls up, no supports"),
    "shelf_top": (shelf_top, 1, "PLA/PETG", "plate on the bed, walls up, no supports: the strip channel is bridged, the labels face the bed"),
    "wheel": (wheel, 2, "PLA/PETG", "outboard face on the bed, hub boss up, no supports"),
    "tire": (tire, 2, "TPU 95A", "flat, no supports"),
}
