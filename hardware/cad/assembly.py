"""Places every printed part, vitamin and fastener in robot coordinates
(X = right, Y = forward, Z = up, origin = middle of the wheel axle).
"""
from dataclasses import dataclass

import cadquery as cq

import params as P
import parts
import vitamins as V


@dataclass
class Item:
    name: str        # unique instance name, e.g. "side_plate_R"
    part: str        # part type, e.g. "side_plate", "motor", "M3x10 screw"
    shape: cq.Shape  # solid in robot coordinates
    family: str      # colour family (see render.COLOURS)
    kind: str        # "printed" | "vitamin" | "fastener"
    step: int        # assembly step in which it is added (1..5)
    explode: tuple   # (dx, dy, dz) offset in the exploded view


def place(shape, origin=(0, 0, 0), z=(0, 0, 1), x=(1, 0, 0)):
    """Move a shape so its local origin/Z/X land on the given robot ones."""
    return shape.moved(cq.Location(cq.Plane(origin=origin, xDir=x, normal=z)))


def build():
    items = []

    def add(name, part, built, kind, step, explode, **frame):
        """`built` is a Workplane (printed part) or a vitamin's [(shape, family)]."""
        if isinstance(built, cq.Workplane):
            built = [(built.val(), "printed" if part != "tire" else "tire")]
        for i, (shape, family) in enumerate(built):
            items.append(Item(name if i == 0 else f"{name}.{i}", part, place(shape, **frame),
                              family, kind, step, explode))

    side_plate, wheel, tire = parts.side_plate(), parts.wheel(), parts.tire()
    m3x8, m3x10 = f"M3x{P.MOTOR_SCREW_LENGTH:g} screw", f"M3x{P.SHELF_SCREW_LENGTH:g} screw"
    m3_pcb, m3_clamp = f"M3x{P.PCB_SCREW_LENGTH:g} screw", f"M3x{P.CLAMP_SCREW_LENGTH:g} screw"
    xi, xo = P.PLATE_INNER_X, P.PLATE_OUTER_X
    ms = P.MOTOR_HOLE_SPACING / 2

    shelves = [  # name, shape, tray-bottom frame, hole height, step, explode dz
        ("shelf_electronics", parts.shelf_electronics(), dict(origin=(0, 0, P.SHELF_ELEC_Z)),
         P.SHELF_HOLE_LEVELS[0], 2, 12),
        ("shelf_battery", parts.shelf_battery(), dict(origin=(0, 0, P.SHELF_BATT_Z)),
         P.SHELF_HOLE_LEVELS[1], 2, 78),
        ("shelf_top", parts.shelf_top(), dict(origin=(0, 0, P.PLATE_Z_MAX), z=(0, 0, -1)),
         P.SHELF_HOLE_LEVELS[2], 4, 140),
    ]

    for s, side in ((1, "R"), (-1, "L")):
        out = dict(z=(s, 0, 0), x=(0, s, 0))      # local Z = outward, local Y = up
        add(f"side_plate_{side}", "side_plate", side_plate, "printed", 1, (s * 45, 0, 0),
            origin=(s * xi, 0, 0), **out)
        add(f"motor_{side}", "motor", V.motor(), "vitamin", 1, (0, 0, 0), origin=(s * xi, 0, 0), **out)
        for j, (sy, sz) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
            add(f"motor_screw_{side}{j}", m3x8, V.screw(P.MOTOR_SCREW_LENGTH), "fastener", 1,
                (s * 85, 0, 0), origin=(s * xo, sy * ms, sz * ms), **out)

        nut_x = s * (P.SHELF_L / 2 - P.FLANGE_T + P.NUT_POCKET_DEPTH)   # pocket floor
        for name, _, _, hole_z, step, dz in shelves:
            pull = 4.5 if name == "shelf_electronics" else 14   # exploded view: its board posts stand further in
            for sy in (-1, 1):
                y = sy * P.SHELF_HOLE_Y
                add(f"{name}_screw_{side}{sy}", m3x10, V.screw(P.SHELF_SCREW_LENGTH), "fastener", step,
                    (s * 85, 0, dz), origin=(s * xo, y, hole_z), **out)
                add(f"{name}_nut_{side}{sy}", "M3 nut", V.nut(), "fastener", step,
                    (-s * pull, 0, dz), origin=(nut_x, y, hole_z), z=(-s, 0, 0), x=(0, 1, 0))

        # wheel: local Z runs from the outboard face inwards, D flat (local +Y) up
        wf = dict(z=(-s, 0, 0), x=(0, -s, 0))
        add(f"wheel_{side}", "wheel", wheel, "printed", 5, (s * 100, 0, 0),
            origin=(s * P.WHEEL_OUTER_X, 0, 0), **wf)
        add(f"tire_{side}", "tire", tire, "printed", 5, (s * 150, 0, 0),
            origin=(s * (P.WHEEL_OUTER_X - P.LIP_W), 0, 0), **wf)
        clamp_x = s * (P.WHEEL_HUB_END_X + P.CLAMP_FROM_END)
        flat_z = P.SHAFT_ACROSS_FLAT - P.SHAFT_D / 2               # screw tip lands here
        add(f"clamp_screw_{side}", m3_clamp, V.screw(P.CLAMP_SCREW_LENGTH), "fastener", 5,
            (s * 100, 0, 24), origin=(clamp_x, 0, flat_z + P.CLAMP_SCREW_LENGTH))
        add(f"clamp_nut_{side}", "M3 nut", V.nut(), "fastener", 5, (s * 88, 0, 0),
            origin=(clamp_x, 0, P.CLAMP_SLOT_R + P.CLAMP_SLOT_T - P.M3_NUT_H))

    for name, shape, frame, _, step, dz in shelves:
        add(name, name, shape, "printed", step, (0, 0, dz), **frame)

    # electronics
    for j, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        x, y = sx * P.PCB_HOLE_DX / 2, sy * P.PCB_HOLE_DY / 2
        add(f"pcb_screw_{j}", m3_pcb, V.screw(P.PCB_SCREW_LENGTH), "fastener", 3, (0, 0, 64),
            origin=(x, y, P.PCB_Z + P.PCB_T))
        add(f"pcb_nut_{j}", "M3 nut", V.nut(), "fastener", 3, (0, 0, 2),
            origin=(x, y, P.SHELF_ELEC_Z), z=(0, 0, -1))
    add("perfboard", "perfboard 50x70", V.perfboard(), "vitamin", 3, (0, 0, 40), origin=(0, 0, P.PCB_Z))

    # battery + top
    add("battery", "battery 3S", V.battery(), "vitamin", 4, (0, 0, 104), origin=(0, 0, P.BATT_Z))
    for sx in (-1, 1):
        add(f"strap_{sx}", "velcro strap 20 mm", V.strap(), "vitamin", 4, (0, 0, 104),
            origin=(sx * P.STRAP_X, 0, P.SHELF_BATT_Z))
    add("switch", "KCD1 rocker switch", V.rocker_switch(), "vitamin", 4, (0, 0, 172),
        origin=(P.SWITCH_X, 0, P.PLATE_Z_MAX))
    add("dc_jack", "panel DC jack", V.dc_jack(), "vitamin", 4, (0, 0, 172),
        origin=(P.JACK_X, 0, P.PLATE_Z_MAX))
    add("led_strip", "LED strip", V.led_strip(), "vitamin", 4, (0, 0, 172),
        origin=(P.STRIP_X, P.STRIP_Y, P.PLATE_Z_MAX - P.STRIP_RECESS))
    return items


def fastener_counts(items):
    counts = {}
    for it in items:
        if it.kind == "fastener" and "." not in it.name:
            counts[it.part] = counts.get(it.part, 0) + 1
    return dict(sorted(counts.items()))
