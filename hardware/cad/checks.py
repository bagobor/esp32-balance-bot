"""Sanity checks: printable meshes, interference and clearances in the assembly."""
import itertools
import math

import numpy as np
import trimesh

import board
import lettering
import params as P
import parts

INTERFERENCE_EPS = 0.05     # mm^3 - below this two solids merely touch


# ---------------------------------------------------------------------------
# meshes
# ---------------------------------------------------------------------------
def mesh_report(stl_path, cad_volume_mm3):
    """Checks one exported STL.  Returns a dict; `ok` is the overall verdict."""
    m = trimesh.load_mesh(stl_path)
    size = m.bounds[1] - m.bounds[0]
    # faces that overhang by more than ~45 deg and are not lying on the bed
    down = m.face_normals[:, 2] < -0.72
    off_bed = m.triangles_center[:, 2] > 0.05
    r = {
        "watertight": bool(m.is_watertight),
        "winding": bool(m.is_winding_consistent),
        "bodies": int(m.body_count),
        "volume_cm3": float(m.volume) / 1000.0,
        "cad_volume_cm3": cad_volume_mm3 / 1000.0,
        "size": tuple(float(v) for v in size),
        "on_bed": abs(float(m.bounds[0][2])) < 1e-6,
        "triangles": int(len(m.faces)),
        "overhang_mm2": float(m.area_faces[down & off_bed].sum()),
    }
    r["fits_bed"] = sorted(r["size"][:2])[1] <= P.BED and min(r["size"][:2]) <= P.BED
    r["ok"] = (r["watertight"] and r["winding"] and r["bodies"] == 1 and r["volume_cm3"] > 0
               and r["on_bed"] and r["fits_bed"]
               and abs(r["volume_cm3"] - r["cad_volume_cm3"]) < 0.01 * r["cad_volume_cm3"] + 0.002)
    return r


# ---------------------------------------------------------------------------
# assembly
# ---------------------------------------------------------------------------
def _base(item):
    return item.name.split(".")[0]


def _threaded(a, b):
    """Pairs that overlap on purpose in the model: a screw in its thread."""
    if a.kind == "fastener" and b.kind == "fastener":
        return True
    for f, o in ((a, b), (b, a)):
        if f.kind == "fastener" and o.part == "motor" and f.name.startswith("motor_screw"):
            return True
    return False


def _boxes_overlap(a, b, margin=0.0):
    A, B = a.shape.BoundingBox(), b.shape.BoundingBox()
    return not (A.xmax + margin < B.xmin or B.xmax + margin < A.xmin or
                A.ymax + margin < B.ymin or B.ymax + margin < A.ymin or
                A.zmax + margin < B.zmin or B.zmax + margin < A.zmin)


def interference(items):
    """Boolean-intersects every pair of solids whose bounding boxes overlap.

    Returns (unexpected, intended): lists of (name_a, name_b, volume_mm3).
    The TPU tyre is modelled at its relaxed size, so it overlaps the rim seat
    by the stretch - that pair is reported separately as intended.
    """
    unexpected, intended = [], []
    pairs = 0
    for a, b in itertools.combinations(items, 2):
        if _base(a) == _base(b) or _threaded(a, b) or not _boxes_overlap(a, b):
            continue
        pairs += 1
        vol = a.shape.intersect(b.shape).Volume()
        if vol > INTERFERENCE_EPS:
            row = (a.name, b.name, vol)
            (intended if {a.part, b.part} == {"wheel", "tire"} else unexpected).append(row)
    return unexpected, intended, pairs


def _gap(items, sel_a, sel_b):
    """Smallest distance between any solid matching sel_a and any matching sel_b."""
    A = [i for i in items if sel_a(i)]
    B = [i for i in items if sel_b(i)]
    return min(a.shape.distance(b.shape) for a in A for b in B)


def clearances(items):
    """Named minimum gaps (mm) that matter for assembly."""
    name = lambda prefix: (lambda i: i.name.startswith(prefix))      # noqa: E731
    exact = lambda n: (lambda i: i.name == n)                        # noqa: E731
    rows = [
        ("motor body to electronics shelf", _gap(items, exact("motor_R"), exact("shelf_electronics"))),
        ("between the two motor bodies", _gap(items, exact("motor_R"), exact("motor_L"))),
        ("motor body to PCB screws/nuts", _gap(items, exact("motor_R"), name("pcb_"))),
        ("wheel hub to motor screw heads", _gap(items, exact("wheel_R"), name("motor_screw_R"))),
        ("wheel to side plate", _gap(items, exact("wheel_R"), exact("side_plate_R"))),
        ("tyre to side plate", _gap(items, exact("tire_R"), exact("side_plate_R"))),
        ("tyre to shelf screw heads", _gap(items, exact("tire_R"), name("shelf_"))),
        ("clamp screw head to side plate", _gap(items, exact("clamp_screw_R"), exact("side_plate_R"))),
        ("hex-key corridor between the plate's ribs and the rim", P.WHEEL_STANDOFF + P.HUB_BOSS - P.PLATE_RIB_H),
        ("electronics (tallest part) to battery shelf", _gap(items, name("perfboard"), exact("shelf_battery"))),
        ("battery to rocker switch terminals", _gap(items, name("battery"), name("switch"))),
        ("battery to DC jack", _gap(items, name("battery"), name("dc_jack"))),
        ("battery to top shelf", _gap(items, name("battery"), exact("shelf_top"))),
        ("LED strip to the switch's bezel", _gap(items, name("led_strip"), name("switch"))),
        ("LED strip to the DC jack's collar", _gap(items, name("led_strip"), name("dc_jack"))),
        ("battery to shelf flanges (each end)", (P.SHELF_L / 2 - P.FLANGE_T) - P.BATT_L / 2),
    ]
    if parts.strip_labels():
        # the labels lie in a band across the shelf, between the strip and these two
        behind = max(i.shape.BoundingBox().ymax for i in items if i.name.startswith(("switch", "dc_jack")))
        rows.append(("LED labels to the switch's bezel and the DC jack's collar",
                     P.STRIP_LABEL_Y - P.STRIP_LABEL_H / 2 - behind))
    return rows


def overall(items):
    """Bounding box of the finished robot (everything, incl. switch bezel)."""
    lo = np.array([math.inf] * 3)
    hi = -lo
    for i in items:
        b = i.shape.BoundingBox()
        lo = np.minimum(lo, (b.xmin, b.ymin, b.zmin))
        hi = np.maximum(hi, (b.xmax, b.ymax, b.zmax))
    return lo, hi


def design_rules():
    """Relations that must hold for the parts to go together.  (text, value, ok)"""
    wall = P.FLANGE_T - P.NUT_POCKET_DEPTH
    shelf_stack = P.PLATE_T + P.SHELF_GAP_TOTAL / 2 + wall + P.M3_NUT_H
    pcb_stack = P.PCB_T + P.PCB_POST_H + P.SHELF_T + P.M3_NUT_H
    post_end = P.PCB_HOLE_DX / 2 + P.PCB_SLOT_L / 2 + (P.PCB_POST_W - P.PCB_SLOT_W) / 2
    nut_room = P.SHELF_L / 2 - P.FLANGE_T - post_end      # to drop a shelf nut into its pocket
    motor_thread = P.MOTOR_SCREW_LENGTH - P.PLATE_T
    clamp_reach = P.CLAMP_SEAT_R - P.CLAMP_SCREW_LENGTH       # tip radius with the head seated
    flat = P.SHAFT_ACROSS_FLAT - P.SHAFT_D / 2
    clamp_from_tip = P.SHAFT_TIP_X - (P.WHEEL_HUB_END_X + P.CLAMP_FROM_END)
    strip_end = P.SHELF_L / 2 - (P.STRIP_X + P.STRIP_LEDS * P.STRIP_PITCH / 2)
    strip_land = (P.SHELF_DEPTH / 2 - P.SHELF_WALL_T) - (P.STRIP_Y + P.STRIP_CHANNEL_W / 2)
    strip_nut = (P.SHELF_HOLE_Z - P.NUT_POCKET_AF / 2) - (P.STRIP_RECESS + P.STRIP_FLOOR)
    labels = [(x, lettering.width(text, P.STRIP_LABEL_H, P.STRIP_LABEL_STROKE, P.STRIP_LABEL_LAND))
              for text, x in parts.strip_labels()]
    label_gap = min([b - wb / 2 - (a + wa / 2) for (a, wa), (b, wb) in zip(labels, labels[1:])], default=math.inf)
    label_end = min([P.SHELF_L / 2 - P.FLANGE_T - abs(x) - w / 2 for x, w in labels], default=math.inf)
    label_strip = (P.STRIP_Y - P.STRIP_CHANNEL_W / 2) - (P.STRIP_LABEL_Y + P.STRIP_LABEL_H / 2)
    label_rules = [
        ("LED labels: shelf left between two labels", label_gap, label_gap >= 2),
        ("LED labels: shelf left between a label and the flange", label_end, label_end >= 2),
        ("LED labels: shelf left between the labels and the strip's channel", label_strip, label_strip >= 1.5),
        ("LED labels: groove width (two passes of a 0.4 nozzle or more)", P.STRIP_LABEL_STROKE,
         P.STRIP_LABEL_STROKE >= 0.8),
        ("LED labels: shelf left between the grooves of two letters", P.STRIP_LABEL_LAND,
         P.STRIP_LABEL_LAND >= 0.8),
        ("LED labels: shelf left under the grooves", P.SHELF_T - P.STRIP_LABEL_DEPTH,
         P.SHELF_T - P.STRIP_LABEL_DEPTH >= 2),
    ] if labels else []
    return [
        ("side-plate shelf hole heights (z)", P.SHELF_HOLE_LEVELS, True),
        ("shelf flange hole heights (z): electronics / battery / top",
         (P.SHELF_ELEC_Z + P.SHELF_HOLE_Z, P.SHELF_BATT_Z + P.SHELF_HOLE_Z,
          P.PLATE_Z_MAX - P.SHELF_HOLE_Z), True),
        (f"shelf screw: plate + gap + flange wall + nut = {shelf_stack:g}, screw length",
         P.SHELF_SCREW_LENGTH, shelf_stack - 1.0 <= P.SHELF_SCREW_LENGTH <= shelf_stack + 0.3),
        (f"PCB screw: PCB + post + shelf + nut = {pcb_stack:g}, screw length",
         P.PCB_SCREW_LENGTH, pcb_stack <= P.PCB_SCREW_LENGTH <= pcb_stack + 6),
        ("room between the board posts and the flanges for the shelf nuts (nut %g thick)" % P.M3_NUT_H,
         nut_room, nut_room >= P.M3_NUT_H + 3),
        ("motor screw thread engagement (max usable %g)" % P.MOTOR_THREAD_DEPTH, motor_thread,
         2.5 <= motor_thread <= P.MOTOR_THREAD_DEPTH),
        ("shaft length inside the wheel hub", P.SHAFT_ENGAGEMENT, P.SHAFT_ENGAGEMENT >= 10),
        ("clamp screw axis, distance from the shaft tip (flat length %g)" % P.SHAFT_FLAT_LENGTH,
         clamp_from_tip, 2.0 <= clamp_from_tip <= P.SHAFT_FLAT_LENGTH - 2.0),
        ("clamp screw travel left when it touches the shaft flat", flat - clamp_reach,
         flat - clamp_reach >= 0.5),
        ("room for a %g mm motor: gap between motor backs" % P.MOTOR_LENGTH,
         P.INNER_WIDTH - 2 * P.MOTOR_LENGTH, P.INNER_WIDTH - 2 * P.MOTOR_LENGTH >= 2),
        ("ground clearance under the side plates", P.PLATE_Z_MIN - P.GROUND_Z,
         P.PLATE_Z_MIN - P.GROUND_Z >= 5),
        ("tyre stands proud of the rim lip", (P.TIRE_OD - P.RIM_SEAT_D) / 2 - P.LIP_H,
         (P.TIRE_OD - P.RIM_SEAT_D) / 2 - P.LIP_H >= 1),
        ("LED strip: its LEDs stay this far below the shelf's top face", P.STRIP_RECESS - P.STRIP_H,
         P.STRIP_RECESS - P.STRIP_H >= 0.3),
        ("LED strip: channel left over beyond its far end", strip_end, strip_end >= 1),
        ("LED strip: shelf left between its channel and the front wall", strip_land, strip_land >= 1),
        ("LED strip: shelf left under its channel", P.STRIP_FLOOR, P.STRIP_FLOOR >= 1.2),
        ("LED strip: the rib under its channel clears the shelf nuts by", strip_nut, strip_nut >= 0.2),
        ("LED strip: wire slot is wide enough for the tape's three pads", P.STRIP_SLOT_W,
         7 <= P.STRIP_SLOT_W <= P.STRIP_CHANNEL_W),
        *label_rules,
        ("board layout: holes used on the perfboard (none twice, none over a post)", len(board.occupied()), True),
    ]
