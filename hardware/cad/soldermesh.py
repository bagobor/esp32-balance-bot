"""Writes either board with every part on its own, in the order it is soldered
in, for the soldering page (assembly3d/board.html).

    python soldermesh.py [--out DIR]    # writes DIR/assembly3d/board.bin

build.py calls write() too.  The file is laid out as asmmesh.py describes;
its JSON has, beside the pieces and meshes:

    steps    for each board, "A" the perfboard and "B" the circuit board:
             "count", how many steps its soldering has, and "flip", the
             steps in which the board lies turned over, solder side up
    pivot    a point of the line the board turns over about: its long axis
    colors   the colour of each wire's family, as the wiring pictures of
             diagrams.py paint that net

Every piece belongs to one board, and the coordinates are the board's own:
its middle at the origin, its underside at height 0.  The steps follow
docs/wiring.md (the perfboard) and hardware/pcb/README.md (the circuit
board), which say how each is soldered.
"""
import argparse
from pathlib import Path

import cadquery as cq

import asmmesh
import board as B
import diagrams
import params as P
import vitamins as V
from parts import cyl

REPO = Path(__file__).resolve().parents[2]
WIRING = 5                          # the perfboard's step for its wires: the last, with every part on
STEPS = {"A": dict(count=5, flip=[WIRING]), "B": dict(count=3, flip=[])}
DROP = 22.0                         # a part waits this far above its place
HOLE_D = 1.0                        # a perfboard's holes
THICK, THIN = 0.6, 0.35             # radius of a wire that carries the motor current, and of the others
HEAVY = (1, 2, 3, 5, 6, 7)          # the wires of docs/wiring.md's table that carry it
# How far under the board the wires of each net run: one net never crosses itself.
DEPTH = {"vbat": 0.9, "gnd": 2.2, "5v": 3.2, "3v3": 3.9, "en": 4.6, "step": 5.3, "dir": 3.2, "i2c": 4.6,
         "data": 5.3, "sense": 3.2, "link": 0.5}
# The wires, in the order of the table: the stage of their step each one is laid in.
WIRE_STAGES = [(4, "the battery + wires"), (8, "ground from the battery"), (14, "logic ground and 5 V"),
               (19, "3.3 V"), (29, "the signals"), (39, "the short links")]
NET_NAMES = {"vbat": "battery +"}                    # where the wiring pictures' key says more than a label needs
EXPLODE = {1: 30.0, 2: 14.0}                         # by step: how far above the board in the exploded view;
                                                      # the board itself stays down
IMU_LIFT, SMALL_LIFT = 40.0, 22.0                    # and the motion sensor and the small parts, on either board
SMALL = 4                                            # the perfboard's step for its small parts

SOCKETS = {     # part: (stage of step 1, label, note)
    "esp_socket_J1": (0, "Socket strip, 22 pins", "for the ESP32 board, the row nearer the drivers"),
    "esp_socket_J3": (0, "Socket strip, 22 pins", "for the ESP32 board, the rear row"),
    "driver_socket_left_signal": (1, "Socket strip, 8 pins", "left driver, its signal pins"),
    "driver_socket_left_power": (1, "Socket strip, 8 pins", "left driver, its motor and supply pins"),
    "driver_socket_right_signal": (1, "Socket strip, 8 pins", "right driver, its signal pins"),
    "driver_socket_right_power": (1, "Socket strip, 8 pins", "right driver, its motor and supply pins"),
    "motor_header_left": (2, "Pin header, 4 pins", "the left motor's plug"),
    "motor_header_right": (2, "Pin header, 4 pins", "the right motor's plug"),
    "strip_header": (2, "Pin header, 3 pins", "the LED strip's plug: 5V, DIN, GND"),
    "terminal": (3, "Terminal block, 4-way", "wire openings towards the board's edge"),
    "fuse_holder": (3, "Fuse holder", "for the 5 A blade fuse"),
}
CONVERTER = ("5 V converter", "set to 5.0 V first; it stands on four short wire legs")
IMU = ("MPU6050 module", "flat on the pin header it comes with")
MODULES = ("esp32", "driver_left", "driver_right", "fuse")        # plugged in later: the assembly page shows them


def _piece(name, label, variant, step, stage=None, note="", kind="vitamin", lift=None):
    """A piece that drops into its place in that stage of its step."""
    moves = [] if stage is None else [(step, stage, (0, 0, DROP))]
    return dict(name=f"{name}_{variant}", label=label, note=note, kind=kind, step=step, variant=variant,
                explode=(0, 0, EXPLODE.get(step, 0.0) if lift is None else lift), moves=moves, pop=None, shapes=[])


def _perfboard(shape):
    """The bare perfboard, with its holes: eight-sided, to keep the file small."""
    holes = (cq.Workplane("XY").rarray(B.PITCH, B.PITCH, B.COLS, B.ROWS).polygon(8, HOLE_D).extrude(P.PCB_T))
    return cq.Workplane(obj=shape).cut(holes).val()


def _small_parts(variant):
    """The perfboard's resistors, diode and small capacitor: resistors
    first, then the diode and the capacitor."""
    out = []
    for ref, value, use, _a, _b, fit in B.SMALL:
        if fit == "can":
            continue
        kind = {"R": "Resistor", "D": "Diode", "C": "Capacitor"}[ref[0]]
        piece = _piece(ref, f"{kind}, {value}", variant, SMALL, 0 if kind == "Resistor" else 1, f"{ref}: {use}",
                       lift=SMALL_LIFT)
        piece["shapes"] = V.small_part(ref)
        out.append(piece)
    return out


def _wires(variant):
    """The perfboard's wires on its solder side, as B.links() lists them."""
    out = []
    for n, (net, points) in enumerate(B.links(), 1):
        stage = next(i for i, (last, _what) in enumerate(WIRE_STAGES) if n <= last)
        names = list(dict.fromkeys(B.name(point) for point in points))
        joins = " \u2192 ".join(names) if len(names) > 1 else f"the {len(points)} {names[0]} pads"
        piece = _piece(f"wire_{n}", f"Wire, {NET_NAMES.get(net, B.NETS[net])}", variant, WIRING, note=f"wire {n}: {joins}",
                       kind="wire", lift=0.0)
        piece.update(grow=stage, after=0.0, tubes=[])
        at = [B.CONVERTER_PADS[point] if isinstance(point, str) else (B.x(point[0]), B.y(point[1])) for point in points]
        depth, radius = DEPTH[net], THICK if n in HEAVY else THIN
        path = [(*at[0], 0.0)] + [(x, y, -depth) for x, y in at] + [(*at[-1], 0.0)]
        piece["tubes"].append((path, radius, f"net_{net}"))
        for x, y in at:                                     # a solder joint wherever it is joined
            piece["shapes"].append((cyl(1.7, 0.5, (x, y, 0), (0, 0, -1)).val(), "steel"))
            if depth > 1.0:
                piece["shapes"].append((cyl(2 * radius, depth, (x, y, 0), (0, 0, -1)).val(), f"net_{net}"))
        out.append(piece)
    return out


def pieces():
    """Both boards' pieces, in the order they are soldered in."""
    out = []
    for variant, fab in (("A", False), ("B", True)):
        made = {}

        def piece(name, *args, **kw):
            if name not in made:
                made[name] = _piece(name, *args, **kw)
                out.append(made[name])
            return made[name]

        for part, _group, shape, family in V.board_parts(fab):
            if part in MODULES:
                continue
            if part in ("pcb", "smd") or part.startswith("switch_"):
                if not fab:
                    to = piece("board", f"Perfboard, {B.COLS} \u00d7 {B.ROWS} holes", variant, 1, lift=0.0)
                    shape = _perfboard(shape)
                else:
                    to = piece("board", "Circuit board, small parts placed", variant, 1,
                               note="as it comes from the board house: resistors, diode and DIP switches on it", lift=0.0)
            elif part in SOCKETS:
                stage, label, note = SOCKETS[part]
                to = piece(part, label, variant, 1, stage, note)
            elif part == "converter":
                to = piece(part, CONVERTER[0], variant, 2, 0, CONVERTER[1])
            elif part == "imu":                             # right after the converter, on either board
                to = piece(part, IMU[0], variant, 3, 0, IMU[1], lift=IMU_LIFT)
            else:                                           # C1, C2
                use = next(use for ref, _value, use, *_rest in B.SMALL if ref == part)
                step, stage = (3, 1) if fab else (SMALL, 2)  # the last parts on the component side
                to = piece(part, "Capacitor, 100 \u00b5F", variant, step, stage,
                           f"{part}: {use}; its + lead goes under the +, the can's stripe is at the \u2212 lead",
                           lift=SMALL_LIFT)
                to["shapes"] += V.can_marks(part)
            to["shapes"].append((shape, family))
        if not fab:
            out += _small_parts(variant) + _wires(variant)
    return sorted(out, key=lambda p: (p["variant"], p["step"]))


def write(path):
    """Returns a one-line summary."""
    colors = {f"net_{net}": "#%02x%02x%02x" % rgb for net, rgb in diagrams.NET.items() if net in B.NETS}
    return asmmesh.write_file(path, pieces(), ground=0, steps=STEPS, pivot=asmmesh._sim((0, 0, P.PCB_T / 2)),
                              colors=colors)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=REPO, help="repository root to write into (default: this one)")
    print(write(ap.parse_args().out / "assembly3d/board.bin"))
