"""Writes every part of the robot on its own, with the way it goes on, for
the 3D assembly page (assembly3d/).

    python asmmesh.py [--out DIR]       # writes DIR/assembly3d/parts.bin

build.py calls write() too, so the page shows the parts of hardware/, in
the places and the steps of assembly.py.

File layout (little endian), as simmesh.py's but with one mesh for each
colour of each piece:

    "BBA1"  u32 length of the JSON text  JSON text, padded to 4 bytes  data

The JSON has "unit" (metres per count), "ground" (the floor under the
finished robot), "bench", "pieces" and "meshes".  "bench" has an entry for
step 0 (all the parts) and for each step of docs/assembly.md: the shelf
that step is done on, on the bench, or "" for a step done on the robot.  A
bench step shows its own shelf only.

A piece is what the builder holds as one thing: a shelf, a screw, the board
with all that is soldered to it, a cable.

    name      "motor_screw_R0"
    label     what the page calls it; pieces with one label are counted together
    note      more about this one piece, shown when it is pointed at
    kind      "printed" | "vitamin" | "wire" | "fastener"
    step      the step that fits it, 1..7
    variant   "" for both ways to build the electronics, "A" for the
              perfboard only, "B" for the circuit board only
    group     the shelf it is fitted to on the bench: "electronics",
              "battery" or "top"; left out for what goes on the robot
    explode   where it is in the exploded view, from its place
    moves     [[step, stage, x, y, z], ...]: how it comes to its place.
              The stages of a step run one after the other; in that stage
              of that step the piece travels back along the vector.  A
              piece moves in its own step and, with its shelf, in the step
              that puts the shelves into the frame.
    pop       the stage of its step in which it appears, for a piece that
              cannot be shown on its way (a strap closed around the battery)
    grow      for a wire: the stage of its step in which it is laid, from
              its first end to its last
    after     how much of a wire must be laid, 0..1, before the piece's
              other meshes (its plug) show
    swing     for a motor, which goes in at an angle: in stage "stage" it
              slides in along its tilted axis from "far" away, and in the
              next stage it turns straight about the upright line through
              "pivot", from "angle" (radians about y) to 0.  Tilted by a,
              it stands back along its axis, which is "axis" when straight,
              by corner * tan|a| + slack * |a / angle|: its face clears
              the side plate.

A mesh names its piece by number and its colour family, then holds vertices,
normals, triangles and edges as simmesh.py describes.  A mesh with "tube"
is one wire: its triangles run from the wire's first end to its last.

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
import board as B
import params as P
import simmesh
import vitamins as V
import wires

REPO = Path(__file__).resolve().parents[2]
BENCH = ["", "electronics", "electronics", "battery", "top", "", "", ""]    # by step: the shelf it is done on
FRAME, MOTORS = wires.FRAME, wires.MOTORS                                    # the steps on the robot that others refer to
# The frame step: each shelf goes in with all that is on it, then the screws, then the wires.
INTO_FRAME = {"electronics": (0, (0, 95.0, 0)), "battery": (1, (0, 95.0, 0)), "top": (2, (0, 0, 45.0))}
FRAME_SCREWS = 3
BOARD_DROP = 35.0       # the board waits this far above its posts
MODULE_LIFT = 30.0      # a driver or the ESP32 board waits this far above its sockets
SCREW_OUT = 30.0        # a screw waits this far outside its hole
MOTOR_TILT = 40.0       # degrees: a motor goes in at this angle, shaft first, and swings straight
MOTOR_FAR = 70.0        # and starts this far back along its axis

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


def _plan(item, name):
    """(explode, moves, pop) of a piece, in CAD millimetres; a move is (step, stage, vector)."""
    explode, step = item.explode, item.step
    side = re.search(r"_([RL])(-?\d+)?$", name)
    s = {"R": 1, "L": -1}[side[1]] if side else 0
    with_shelf = [(FRAME,) + INTO_FRAME[item.group]] if item.group else []
    if name.startswith("motor_screw"):
        return explode, [(MOTORS, 4, (s * SCREW_OUT, 0, 0))], None
    if name.startswith("shelf_"):
        if "_nut_" in name:                                 # into its pocket on the bench
            return explode, [(step, 0, (explode[0], 0, 0))] + with_shelf, None
        if "_screw_" in name:
            return explode, [(FRAME, FRAME_SCREWS, (s * SCREW_OUT, 0, 0))], None
        return explode, with_shelf, None
    if name.startswith("pcb_screw"):                        # above the modules in the exploded view
        return (0, 0, 82), [(step, 2, (0, 0, P.PCB_SCREW_LENGTH + 14))] + with_shelf, None
    if name.startswith("pcb_nut"):                          # slid in flat under the shelf, from its nearer edge
        y = item.shape.BoundingBox().center.y
        return explode, [(step, 2, (0, 18 if y > 0 else -18, 0))] + with_shelf, None
    if name == "battery":
        return explode, [(step, 1, (0, 0, 40))] + with_shelf, None
    if name.startswith("strap"):
        return explode, with_shelf, 2
    if name in ("switch", "dc_jack"):                       # into the top shelf from its smooth side
        return explode, [(step, 1, (0, 0, 30))] + with_shelf, None
    if name == "dc_jack_nut":                               # its ring nut goes on from below the shelf
        return (0, 0, explode[2] - 44), [(step, 1, (0, 0, -12))] + with_shelf, None
    if name == "led_strip":
        return explode, [(step, 2, (0, 0, 12))] + with_shelf, None
    if name.startswith("wheel"):
        return explode, [(step, 2, (s * 70, 0, 0))], None
    if name.startswith("tire"):                             # onto its rim first
        return explode, [(step, 0, (s * 45, 0, 0)), (step, 2, (s * 70, 0, 0))], None
    if name.startswith("clamp_nut"):                        # into the slot in the hub's inner end
        return explode, [(step, 1, (-s * 10, 0, 0)), (step, 2, (s * 70, 0, 0))], None
    if name.startswith("clamp_screw"):                      # started in the nut, tightened once the wheel is on
        return explode, [(step, 1, (0, 0, 10)), (step, 2, (s * 70, 0, 0)), (step, 3, (0, 0, 3))], None
    return explode, with_shelf, None


def _swing(name):
    """How a motor goes in between the shelves' posts and the other motor:
    the left one first.  See "swing" above."""
    s = {"R": 1, "L": -1}[name[-1]]
    return dict(stage=0 if s < 0 else 2, pivot=_sim((s * P.PLATE_INNER_X, 0, 0)), axis=[0, 0, -s],
                angle=round(-s * np.radians(MOTOR_TILT), 5), far=MOTOR_FAR / 1000,
                corner=P.MOTOR_FACE / 2000, slack=0.001)


def _boards(explode):
    """The two boards and what plugs into them, as pieces: the drivers and
    the circuit board's fuse on the bench, the ESP32 board once the board
    is screwed to its shelf (it covers a screw)."""
    frame = dict(origin=(0, 0, P.PCB_Z))
    up = (explode[0], explode[1], explode[2] + 10)
    with_shelf = [(FRAME,) + INTO_FRAME["electronics"]]
    onto_posts = [(2, 1, (0, 0, BOARD_DROP))] + with_shelf
    plug_in = {"driver": [(1, 0, (0, 0, MODULE_LIFT))] + onto_posts, "esp32": [(2, 3, (0, 0, MODULE_LIFT))] + with_shelf}
    boards, plugged = [], []
    for variant, fab in (("A", False), ("B", True)):
        groups = {}
        for group, shape, family in V.board_groups(fab):
            groups.setdefault(group, []).append((assembly.place(shape, **frame), family))
        for ref in (row[0] for row in B.SMALL if row[-1] == "can"):         # which lead of a capacitor is +
            groups["board"] += [(assembly.place(shape, **frame), family) for shape, family in V.can_marks(ref)]
        boards.append(dict(name=f"board_{variant}", label=BOARD_LABELS[variant], kind="vitamin", step=1,
                           variant=variant, group="electronics", explode=explode, moves=onto_posts, pop=None,
                           shapes=groups.pop("board")))
        if fab:                                             # pushed in when the wires are in the terminals
            plugged.append(dict(name="fuse", label=BOARD_LABELS["fuse"], kind="vitamin", step=1, variant="B",
                                group="electronics", explode=(explode[0], explode[1], explode[2] + 12),
                                moves=[(1, 0, (0, 0, MODULE_LIFT))] + onto_posts, pop=None,
                                shapes=groups.pop("fuse")))
            continue                                        # the modules are the same on both, and in the same places
        for group, shapes in groups.items():
            kind = group.partition("_")[0]
            plugged.append(dict(name=group, label=BOARD_LABELS[kind], kind="vitamin", step=plug_in[kind][0][0],
                                variant="", group="electronics", explode=up, moves=plug_in[kind], pop=None,
                                shapes=shapes))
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
        if item.name == "dc_jack.2":
            name = "dc_jack_nut"
        if name not in by_name:
            explode, moves, pop = _plan(item, name)
            label = "DC socket's nut" if name == "dc_jack_nut" else _label(item.part)
            by_name[name] = dict(name=name, label=label, kind=item.kind, step=item.step, variant="",
                                 group=item.group, explode=explode, moves=moves, pop=pop, shapes=[])
            if name.startswith("motor_") and "screw" not in name:
                by_name[name]["swing"] = _swing(name)
            out.append(by_name[name])
        by_name[name]["shapes"].append((item.shape, item.family))
    out += wires.pieces()
    return sorted(out, key=lambda piece: piece["step"])      # stable: the order of assembly.py within a step


def _sim(vector):
    """A CAD vector in millimetres as the simulator's, in metres."""
    x, y, z = vector
    return [round(v / 1000, 5) for v in (y, z, x)]


def write(items, path):
    """items: assembly.build().  Returns a one-line summary."""
    return write_file(path, pieces(items), ground=P.GROUND_Z / 1000, bench=BENCH)


def write_file(path, parts, **head):
    """Writes these pieces, with `head` as further entries of the JSON.
    soldermesh.py writes its file with this too.  Returns a one-line summary."""
    listed, meshes, data = [], [], b""

    def add(n, family, mesh, **flags):
        nonlocal data
        vertices, normals, triangles, edges = mesh
        if np.abs(vertices).max() > 32767:
            raise ValueError(f"{listed[n]['name']}/{family} does not fit the file's 16-bit coordinates")
        wide = len(vertices) > 65536
        meshes.append({"piece": n, "family": family, "at": len(data), "vertices": len(vertices),
                       "triangles": len(triangles), "edges": len(edges), "wide": wide, **flags})
        index = "<u4" if wide else "<u2"
        data += (simmesh._block(vertices, "<i2") + simmesh._block(normals, "i1")
                 + simmesh._block(triangles, index) + simmesh._block(edges, index))

    for n, piece in enumerate(parts):
        entry = {key: piece[key] for key in ("name", "label", "kind", "step", "variant")}
        if piece.get("note"):
            entry["note"] = piece["note"]
        if piece.get("group"):
            entry["group"] = piece["group"]
        entry["explode"] = _sim(piece["explode"])
        entry["moves"] = [[step, stage] + _sim(vector) for step, stage, vector in piece["moves"]]
        if piece["pop"] is not None:
            entry["pop"] = piece["pop"]
        if "grow" in piece:
            entry["grow"], entry["after"] = piece["grow"], piece["after"]
        if "swing" in piece:
            entry["swing"] = piece["swing"]
        listed.append(entry)
        families = {}
        for shape, family in piece["shapes"]:
            families.setdefault(family, []).append(simmesh._mesh(shape, 0))
        for family, shapes in families.items():
            base = np.cumsum([0] + [len(shape[0]) for shape in shapes])
            vertices, normals = (np.concatenate([shape[i] for shape in shapes]) for i in (0, 1))
            triangles, edges = (np.concatenate([shape[i] + base[k] for k, shape in enumerate(shapes)]) for i in (2, 3))
            add(n, family, (vertices, normals, triangles, edges))
        for points, radius, family in piece.get("tubes", []):
            add(n, family, wires.tube(points, radius), tube=True)

    head = json.dumps({"unit": simmesh.UNIT, **head, "pieces": listed, "meshes": meshes},
                      separators=(",", ":"), ensure_ascii=False).encode()
    head += b" " * (-len(head) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"BBA1" + struct.pack("<I", len(head)) + head + data)
    return (f"{len(listed)} pieces, {len(meshes)} meshes, {sum(m['triangles'] for m in meshes)} triangles, "
            f"{path.stat().st_size / 1024:.0f} kB")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=REPO, help="repository root to write into (default: this one)")
    print(write(assembly.build(), ap.parse_args().out / "assembly3d/parts.bin"))
