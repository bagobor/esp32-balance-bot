"""The pictures for the assembly guide (docs/img/*.png)."""
import cadquery as cq

import params as P
import parts
from render import render

SIZE = (1600, 1200)


def _scene(items, upto=7, exploded=False):
    return [(i.shape, i.family, i.explode if exploded else (0, 0, 0)) for i in items if i.step <= upto]


def _shelf(items, group):
    """One shelf with all that is fitted to it on the bench."""
    return [(i.shape, i.family, (0, 0, 0)) for i in items if i.group == group]


def _anchor(items, name, at=(0.5, 0.5, 1.0)):
    """Point on an item's exploded bounding box: at = fractions along X, Y, Z."""
    it = next(i for i in items if i.name == name)
    b = it.shape.BoundingBox()
    lo, hi = (b.xmin, b.ymin, b.zmin), (b.xmax, b.ymax, b.zmax)
    return tuple(l + f * (h - l) + o for l, h, f, o in zip(lo, hi, at, it.explode))


def plate_scene():
    """Every printed part in print orientation on 180 x 180 build plates."""
    bed, gap = P.BED, 24.0
    scene, labels = [], []

    def plate(col, row):
        ox, oy = col * (bed + gap), row * (bed + gap)
        slab = cq.Workplane(obj=cq.Solid.makeBox(bed, bed, 1.5, cq.Vector(ox, oy, -1.5))).val()
        scene.append((slab, "bed", (0, 0, 0)))
        return ox, oy

    def put(shape, family, x, y, label=None, turn=0, dxy=(0, -70)):
        s = shape.val()
        if turn:
            s = s.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), turn)
        b = s.BoundingBox()
        s = s.translate(cq.Vector(x - (b.xmin + b.xmax) / 2, y - (b.ymin + b.ymax) / 2, 0))
        scene.append((s, family, (0, 0, 0)))
        if label:
            labels.append((label, (x, y, b.zmax), dxy))

    side, wheel, tire = parts.side_plate(), parts.wheel(), parts.tire()

    ox, oy = plate(0, 1)                                   # back left: side plates
    put(side, "printed", ox + 40, oy + 90, "side_plate  \u00d72", dxy=(0, -215))
    put(side, "printed", ox + 112, oy + 90)

    ox, oy = plate(1, 1)                                   # back right: the three shelves
    put(parts.shelf_electronics(), "printed", ox + 56, oy + 38, "shelf_electronics", dxy=(-40, 80))
    put(parts.shelf_battery(), "printed", ox + 56, oy + 108, "shelf_battery", dxy=(-60, -75))
    put(parts.shelf_top(), "printed", ox + 142, oy + 56, "shelf_top", turn=90, dxy=(150, 30))

    ox, oy = plate(0, 0)                                   # front left: wheels
    put(wheel, "printed", ox + 47, oy + 47, "wheel  \u00d72", dxy=(190, 60))
    put(wheel, "printed", ox + 133, oy + 133)

    ox, oy = plate(1, 0)                                   # front right: tyres (TPU)
    put(tire, "tire", ox + 49, oy + 49, "tire  \u00d72  (TPU)", dxy=(230, 60))
    put(tire, "tire", ox + 131, oy + 131)
    return scene, labels


def exploded_callouts(items):
    """Numbered balloons + legend for the exploded view."""
    counts = {n: q for n, (_, q, _, _) in parts.PRINTED.items()}
    p = P
    rows = [  # legend text, item to point at, point on its bounding box, balloon offset (px)
        (f"side_plate  \u00d7{counts['side_plate']}", "side_plate_L", (0.5, 1.0, 0.0), (20, 60)),
        ("NEMA 17 motor  \u00d72", "motor_R", (0.6, 1.0, 0.0), (-40, 75)),
        ("shelf_electronics", "shelf_electronics", (1.0, 1.0, 0.5), (-75, -5)),
        ("perfboard + electronics", "perfboard", (1.0, 1.0, 1.0), (-60, -20)),
        ("shelf_battery", "shelf_battery", (1.0, 1.0, 0.5), (-55, 30)),
        ("3S battery + 2 velcro straps", "battery", (1.0, 1.0, 0.6), (-60, -10)),
        ("shelf_top (flanges down)", "shelf_top", (1.0, 1.0, 0.5), (-55, 25)),
        ("rocker switch, DC jack", "switch", (1.0, 0.5, 1.0), (-70, -35)),
        (f"wheel  \u00d7{counts['wheel']}", "wheel_R", (0.5, 0.5, 1.0), (0, -60)),
        (f"tire, TPU  \u00d7{counts['tire']}", "tire_R", (0.5, 0.5, 1.0), (0, -60)),
        (f"M3\u00d7{p.MOTOR_SCREW_LENGTH:g} screw  \u00d78", "motor_screw_R1", (0.5, 0.5, 0.0), (10, 60)),
        (f"M3\u00d7{p.SHELF_SCREW_LENGTH:g} screw + nut  \u00d712", "shelf_battery_screw_R1", (1.0, 0.5, 1.0),
         (-45, -80)),
        (f"M3\u00d7{p.PCB_SCREW_LENGTH:g} screw + nut  \u00d74", "pcb_screw_1", (0.5, 0.5, 1.0), (45, -45)),
        (f"M3\u00d7{p.CLAMP_SCREW_LENGTH:g} clamp screw + nut  \u00d72", "clamp_screw_L", (0.5, 0.5, 1.0),
         (35, -60)),
    ]
    labels = [(str(n), _anchor(items, name, at), off) for n, (_, name, at, off) in enumerate(rows, 1)]
    legend = [(n, text) for n, (text, *_rest) in enumerate(rows, 1)]
    return labels, legend


def render_all(items, out_dir, log=print):
    out_dir.mkdir(parents=True, exist_ok=True)
    front = (0.80, 1.00, 0.45)        # 3/4 view from the front right, slightly above

    def shot(name, scene, direction, **kw):
        render(scene, str(out_dir / name), direction, **{"size": SIZE, **kw})
        log(f"  {name}")

    shot("assembly.png", _scene(items), front)
    labels, legend = exploded_callouts(items)
    shot("exploded.png", _scene(items, exploded=True), (0.55, 1.00, 0.40), labels=labels, legend=legend)
    shot("step2_electronics_shelf.png", _shelf(items, "electronics"), (0.55, 1.00, 0.70))    # step 1 is the board
    shot("step3_battery_shelf.png", _shelf(items, "battery"), (0.55, 1.00, 0.60))
    shot("step4_top_shelf.png", _shelf(items, "top"), (0.55, 1.00, 0.70))
    shot("step5_frame.png", _scene(items, 5), front)
    shot("step6_motors.png", _scene(items, 6), (0.70, 1.00, 0.18))
    shot("step7_wheels.png", _scene(items, 7), (1.00, 0.55, 0.50))

    if parts.strip_labels():
        top = [(i.shape, i.family, (0, 0, 0)) for i in items
               if i.name.startswith(("shelf_top", "led_strip", "switch", "dc_jack"))]
        shot("top_labels.png", top, (0.0, -0.55, 1.00), size=(1600, 900),
             caption="The top shelf from behind the robot.  Under each light: " + ",  ".join(
                 f"{text} {job}" for text, job in zip(P.STRIP_LABELS, parts.STRIP_LABEL_JOBS) if text) + ".")

    scene, labels = plate_scene()
    shot("parts_plate.png", scene, (0.18, -1.00, 1.15), labels=labels,
         caption=f"Print orientation.  Each grey square is a {P.BED:g} \u00d7 {P.BED:g} mm bed.")
