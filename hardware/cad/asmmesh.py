"""Writes every part of the robot on its own, with the way it goes on, for
the 3D assembly page (assembly3d/).

    python asmmesh.py [--out DIR]       # writes DIR/assembly3d/parts.bin

build.py calls write() too, so the page shows the parts of hardware/, in
the places and the steps of assembly.py.

File layout (little endian), as simmesh.py's but with one mesh for each
colour of each piece:

    "BBA1"  u32 length of the JSON text  JSON text, padded to 4 bytes  data

The JSON has "unit" (metres per count), "ground" (the floor under the
finished robot), "pieces" and "meshes".  A piece is what the builder holds
as one thing: a shelf, a screw, the board with all that is soldered to it.

    name      "motor_screw_R0"
    label     what the page calls it; pieces with one label are counted together
    kind      "printed" | "vitamin" | "fastener"
    step      the step of docs/assembly.md that fits it, 1..5
    variant   "" for both ways to build the electronics, "A" for the
              perfboard only, "B" for the circuit board only
    explode   where it is in the exploded view, from its place
    moves     [[stage, x, y, z], ...]: how it comes to its place in its
              step.  The stages of a step run one after the other; in
              stage n the piece travels back along that vector.
    pop       the stage in which it appears, for a piece that cannot be
              shown on its way (a strap closed around the battery)

A mesh names its piece by number and its colour family, then holds vertices,
normals, triangles and edges as simmesh.py describes.

Coordinates and vectors are the simulator's: x forward, y up, z to the
robot's right, origin at the middle of the axle, metres.
"""
import argparse
import json
import re
import struct
from pathlib import Path

import numpy as np

import assembly
import params as P
import simmesh
import vitamins as V

REPO = Path(__file__).resolve().parents[2]
SLIDE = 95.0            # shelves, the board and the battery wait this far in front of the frame
BOARD_LIFT = 7.0        # the board slides in this far above its posts: over the shelf's front wall
MODULE_LIFT = 12.0      # a driver or the ESP32 board slides in this far above its sockets
SCREW_OUT = 30.0        # a screw waits this far outside its hole

LABELS = {
    "side_plate": "Side plate",
    "motor": "NEMA 17 stepper motor",
    "shelf_electronics": "Electronics shelf",
    "shelf_battery": "Battery shelf",
    "shelf_top": "Top shelf",
    "wheel": "Wheel",
    "tire": "Tyre, TPU",
    "M3 nut": "M3 nut",
    "battery 3S": "3S LiPo battery",
    "velcro strap 20 mm": "Velcro strap",
    "KCD1 rocker switch": "Rocker switch",
    "panel DC jack": "DC socket",
    "LED strip": "LED strip, 5 LEDs",
}
BOARD_LABELS = {
    "A": "Perfboard, soldered",
    "B": "Circuit board, soldered",
    "esp32": "ESP32-S3 board",
    "driver": "Stepper driver",
    "fuse": f"Blade fuse, {V.B.FUSE_RATING.replace('A', ' A')}",
}


def _label(part):
    screw = re.fullmatch(r"M3x([\d.]+) screw", part)
    return f"M3 × {screw[1]} screw" if screw else LABELS[part]


def _plan(name, explode):
    """(explode, moves, pop) of a piece, in CAD millimetres."""
    side = re.search(r"_([RL])(-?\d+)?$", name)
    s = {"R": 1, "L": -1}[side[1]] if side else 0
    if name.startswith("side_plate"):
        return explode, [(0, (s * 45, 0, 0))], None
    if name.startswith("motor_screw"):                      # with its plate, then in
        return explode, [(0, (s * 45, 0, 0)), (1, (s * SCREW_OUT, 0, 0))], None
    if name.startswith("shelf_"):
        top = name.startswith("shelf_top")
        way = (0, 0, 45) if top else (0, SLIDE, 0)          # the top shelf from above, the others from the front
        if "_nut_" in name:                                 # into its pocket first, then with its shelf
            return explode, [(0, (explode[0], 0, 0)), (1, way)], None
        if "_screw_" in name:
            return explode, [(2, (s * SCREW_OUT, 0, 0))], None
        return explode, [(1, way)], None
    if name.startswith("pcb_screw"):                        # above the modules in the exploded view
        return (0, 0, 82), [(0, (0, SLIDE, 0)), (1, (0, 0, BOARD_LIFT)), (2, (0, 0, P.PCB_SCREW_LENGTH + 1))], None
    if name.startswith("pcb_nut"):
        return explode, [(2, (0, 0, -6))], None
    if name in ("switch", "dc_jack"):                       # into the top shelf from its smooth side, then with it
        return explode, [(0, (0, 0, 30)), (1, (0, 0, 45))], None
    if name == "dc_jack_nut":
        return (0, 0, explode[2] - 44), [(0, (0, 0, -12)), (1, (0, 0, 45))], None
    if name == "led_strip":
        return explode, [(0, (0, 0, 12)), (1, (0, 0, 45))], None
    if name == "battery":                                   # in from the front, over the shelf's wall, and down
        return explode, [(3, (0, SLIDE + 5, 0)), (4, (0, 0, 12))], None
    if name.startswith("strap"):
        return explode, [], 5
    if name.startswith("wheel"):
        return explode, [(2, (s * 70, 0, 0))], None
    if name.startswith("tire"):                             # onto its rim first
        return explode, [(0, (s * 45, 0, 0)), (2, (s * 70, 0, 0))], None
    if name.startswith("clamp_nut"):                        # into the slot in the hub's inner end
        return explode, [(1, (-s * 10, 0, 0)), (2, (s * 70, 0, 0))], None
    if name.startswith("clamp_screw"):                      # started in the nut, tightened once the wheel is on
        return explode, [(1, (0, 0, 10)), (2, (s * 70, 0, 0)), (3, (0, 0, 3))], None
    return explode, [], None


def _boards(explode):
    """The two boards and what plugs into them, as pieces."""
    frame = dict(origin=(0, 0, P.PCB_Z))
    up = (explode[0], explode[1], explode[2] + 10)
    board_moves = [(0, (0, SLIDE, 0)), (1, (0, 0, BOARD_LIFT))]
    module_moves = [(1, (0, 0, 30 - MODULE_LIFT)), (3, (0, SLIDE, 0)), (4, (0, 0, MODULE_LIFT))]
    boards, plugged = [], []
    for variant, fab in (("A", False), ("B", True)):
        groups = {}
        for group, shape, family in V.board_groups(fab):
            groups.setdefault(group, []).append((assembly.place(shape, **frame), family))
        boards.append(dict(name=f"board_{variant}", label=BOARD_LABELS[variant], kind="vitamin", step=3,
                           variant=variant, explode=explode, moves=board_moves, pop=None, shapes=groups.pop("board")))
        if fab:                                             # pushed in last, when the wires are in the terminals
            plugged.append(dict(name="fuse", label=BOARD_LABELS["fuse"], kind="vitamin", step=4, variant="B",
                                explode=(explode[0], explode[1], explode[2] + 12), moves=[(5, (0, 0, 10))], pop=None,
                                shapes=groups.pop("fuse")))
            continue                                        # the modules are the same on both, and in the same places
        for group, shapes in groups.items():
            plugged.append(dict(name=group, label=BOARD_LABELS[group.partition("_")[0]], kind="vitamin", step=3,
                                variant="", explode=up, moves=module_moves, pop=None, shapes=shapes))
    return boards + plugged


def pieces(items):
    """items: assembly.build().  The pieces in the order they are fitted."""
    out, by_name = [], {}
    for item in items:
        name = item.name.partition(".")[0]
        if name == "perfboard":
            if "." not in item.name:
                out += _boards(item.explode)
            continue
        if item.name == "dc_jack.2":                        # its ring nut goes on from below the shelf
            name = "dc_jack_nut"
        if name not in by_name:
            explode, moves, pop = _plan(name, item.explode)
            label = "DC socket's nut" if name == "dc_jack_nut" else _label(item.part)
            by_name[name] = dict(name=name, label=label, kind=item.kind, step=item.step, variant="",
                                 explode=explode, moves=moves, pop=pop, shapes=[])
            out.append(by_name[name])
        by_name[name]["shapes"].append((item.shape, item.family))
    return sorted(out, key=lambda piece: piece["step"])      # stable: the order of assembly.py within a step


def _sim(vector):
    """A CAD vector in millimetres as the simulator's, in metres."""
    x, y, z = vector
    return [round(v / 1000, 5) for v in (y, z, x)]


def write(items, path):
    """items: assembly.build().  Returns a one-line summary."""
    listed, meshes, data = [], [], b""
    for n, piece in enumerate(pieces(items)):
        entry = {key: piece[key] for key in ("name", "label", "kind", "step", "variant")}
        entry["explode"] = _sim(piece["explode"])
        entry["moves"] = [[stage] + _sim(vector) for stage, vector in piece["moves"]]
        if piece["pop"] is not None:
            entry["pop"] = piece["pop"]
        listed.append(entry)
        families = {}
        for shape, family in piece["shapes"]:
            families.setdefault(family, []).append(simmesh._mesh(shape, 0))
        for family, shapes in families.items():
            base = np.cumsum([0] + [len(shape[0]) for shape in shapes])
            vertices, normals = (np.concatenate([shape[i] for shape in shapes]) for i in (0, 1))
            triangles, edges = (np.concatenate([shape[i] + base[k] for k, shape in enumerate(shapes)]) for i in (2, 3))
            if np.abs(vertices).max() > 32767:
                raise ValueError(f"{piece['name']}/{family} does not fit the file's 16-bit coordinates")
            wide = len(vertices) > 65536
            meshes.append({"piece": n, "family": family, "at": len(data), "vertices": len(vertices),
                           "triangles": len(triangles), "edges": len(edges), "wide": wide})
            index = "<u4" if wide else "<u2"
            data += (simmesh._block(vertices, "<i2") + simmesh._block(normals, "i1")
                     + simmesh._block(triangles, index) + simmesh._block(edges, index))

    head = json.dumps({"unit": simmesh.UNIT, "ground": P.GROUND_Z / 1000, "pieces": listed, "meshes": meshes},
                      separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"BBA1" + struct.pack("<I", len(head)) + head + data)
    return (f"{len(listed)} pieces, {len(meshes)} meshes, {sum(m['triangles'] for m in meshes)} triangles, "
            f"{path.stat().st_size / 1024:.0f} kB")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=REPO, help="repository root to write into (default: this one)")
    print(write(assembly.build(), ap.parse_args().out / "assembly3d/parts.bin"))
