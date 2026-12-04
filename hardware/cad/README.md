# CAD source

Every printed part of the robot is generated from the Python files in this
folder with [CadQuery](https://cadquery.readthedocs.io). Do not edit the STL or
STEP files by hand: change a number in `params.py` and rebuild.

## Set up and rebuild

From the repository root:

```sh
uv venv --python 3.12 hardware/cad/.venv
uv pip install --python hardware/cad/.venv/bin/python -r hardware/cad/requirements.txt
hardware/cad/.venv/bin/python hardware/cad/build.py
```

This rewrites `hardware/stl/*.stl`, `hardware/step/*.step`, its pictures in
`docs/img/`, `simulator/robot.bin` (the assembled robot as the
[simulator](../../docs/simulator.md) draws it), `assembly3d/parts.bin`
(every part on its own, for the
[assembly guide in 3D](https://bagobor.github.io/esp32-balance-bot/assembly3d/))
and `assembly3d/board.bin` (both boards part by part, for the
[soldering in 3D](https://bagobor.github.io/esp32-balance-bot/assembly3d/board.html)),
prints the part table and runs the checks. The [circuit board's files](../pcb/README.md) and
pictures are not written here but by
[`hardware/kicad/export.py`](../kicad/README.md). The exit code is non-zero if a check
fails. A full build takes about three minutes.

| Option | Effect |
| --- | --- |
| `--no-render` | skip the pictures |
| `--no-checks` | skip the interference and clearance checks |
| `--out DIR` | write `hardware/`, `docs/img/`, `simulator/robot.bin` and `assembly3d/*.bin` under `DIR` instead of the repository |

To try a value without editing a file, pass it in `BOT_PARAMS`:

```sh
BOT_PARAMS="MOTOR_LENGTH=48 PRINT_HOLE_COMP=0.2" \
  hardware/cad/.venv/bin/python hardware/cad/build.py --out /tmp/try --no-render
```

## Files

| File | Contents |
| --- | --- |
| `params.py` | every dimension, in mm, with a comment; derived values at the bottom |
| `parts.py` | the printed parts, each in its print orientation, and the `PRINTED` list |
| `vitamins.py` | bought parts as simple solids: motor, screws, nuts, perfboard, circuit board, battery, switch, jack, LED strip |
| `lettering.py` | single-stroke capitals and digits for labels cut into parts; no font file |
| `board.py` | the perfboard's layout: which hole every part and every wire uses |
| `assembly.py` | places every part in robot coordinates; assigns assembly steps and exploded-view offsets |
| `checks.py` | STL checks, interference between all solids, clearances, fastener length rules |
| `render.py` | off-screen VTK renderer (no window is opened) with Pillow labels |
| `illustrations.py` | the ten pictures of the parts and assembly steps in `docs/img/` |
| `diagrams.py` | the five wiring, board and status-light pictures in `docs/img/` (`--list` prints the board's wire table) |
| `stiffness.py` | estimate of how stiff the frame is against a sideways push, from the real cross-sections |
| `simmesh.py` | the assembly as one mesh file for the simulator; the file's layout is described at its top |
| `asmmesh.py` | every part on its own, with the way it goes on in its step, for the assembly guide in 3D; run it alone to rewrite only `assembly3d/parts.bin` |
| `soldermesh.py` | both boards part by part in the order of soldering, with the perfboard's wires from `board.py`, for the soldering page in 3D; run it alone to rewrite only `assembly3d/board.bin` |
| `wires.py` | the wires of the assembly guide in 3D: where each one runs, as a tube `asmmesh.py` adds to its file. Nothing is printed or checked from it. |
| `build.py` | the entry point |

Coordinates: X to the robot's right, Y forward, Z up. The origin is the midpoint
of the wheel axle, which runs along X. The ground is at `z = -TIRE_OD / 2`.

## What the build checks

- Each STL is watertight, one body, sits on the bed, fits a 180 x 180 mm bed and
  has the same volume as the CAD solid. The table also lists the area that
  overhangs by more than about 45 degrees.
- No two solids in the assembly intersect. The tyre on its rim is the one
  intended overlap: the tyre is modelled relaxed, 0.6 mm smaller than the rim.
- Shelf holes line up with the side-plate holes, and each screw length matches
  the stack it goes through.

The circuit board is not checked here: KiCad checks it, and
[`export.py`](../kicad/README.md#checked) compares its outline and
mounting holes with `params.py`. The
[circuit board page](../pcb/README.md#what-has-been-checked) lists what
is checked.

It also prints an estimate of the frame's sideways stiffness next to the same
frame made of flat plates and flat trays. The estimate treats the screw joints
as rigid, so use it to compare two designs, not as a measured value.

## Common changes

**Motor length.** Set `MOTOR_LENGTH`. Bodies of 34, 40 and 48 mm fit between the
plates; 48 mm leaves 4 mm between the two motor backs. No printed part changes.
Longer motors need a larger `INNER_WIDTH`, which also lengthens the three
shelves.

**Wheel diameter.** Set `TIRE_OD`. The rim, the tyre and the ground level follow.
`TIRE_WALL` is the tyre thickness and `TIRE_STRETCH` is how much smaller the
tyre bore is than the rim seat; raise it if the tyre slips on the rim, lower it
if the tyre is hard to fit.

**Plate thickness.** Set `PLATE_T`. The frame gets wider by twice the change and
the wheels move out with it. The screws must follow: at 6 mm use M3x10 motor
screws (`MOTOR_SCREW_LENGTH=10`), at 4 mm use M3x8 shelf screws
(`SHELF_SCREW_LENGTH=8`). The build fails with a message naming the screw until
you do.

**Stiffer or lighter frame.** The side plates carry ribs on their outer face:
`PLATE_RIB_H` is their height, `PLATE_RIB_W` the width of the one around the
edge and `PLATE_RUNG_W` the width of those around and beside the windows. The
shelves have a wall along the front and back, `SHELF_WALL_T` thick, as high as
the flanges at its ends and `SHELF_WALL_MIN` in the middle. Compare the
stiffness the build prints before and after. Higher ribs leave less room for
the hex key between plate and wheel rim; the clearance table shows how much.
The bottom of a plate is a half circle of diameter `PLATE_W` about the axle, so
a wider plate also sits closer to the ground.

**Holes too tight.** Set `PRINT_HOLE_COMP`, for example to `0.2`. It is added to
the diameter of every printed screw hole, to the nut pockets, to the wheel's
shaft bore and to the switch and jack cut-outs. For one kind of hole only, change `M3_CLEAR_D` (plates and flanges),
`M3_CLOSE_D` (wheel clamp), `NUT_POCKET_AF` (nut pockets) or
`BORE_D` and `BORE_FLAT` (wheel bore).

**LED strip.** The strip lies in a channel in the top shelf, `STRIP_RECESS`
deep and `STRIP_CHANNEL_W` wide, with its LEDs below the surface so that
nothing rubs on them when the robot falls or is carried. A coated strip is
taller than the bare one assumed in `STRIP_H`, and the channel has little
room to follow: the shelf's nuts lie right under it, so the build passes
with at most `STRIP_RECESS=2.6` and `STRIP_FLOOR=1.2`, 0.2 mm deeper.
Peel the coating off instead. `STRIP_Y` moves the
channel, `STRIP_SLOT_L` and `STRIP_SLOT_W` size the slot its wires drop
through in the top shelf and the battery shelf. `STRIP_LEDS` and
`STRIP_PITCH` describe the strip that is drawn. The channel faces the bed
when the shelf is printed and is bridged.

**LED labels.** `STRIP_LABELS` holds the five texts cut into the top shelf
under the lights: left motor, remote, state, battery, right motor. Capitals,
digits, `+` and `-` are available; `()` leaves the shelf plain. They are
grooves (`STRIP_LABEL_STROKE` wide, `STRIP_LABEL_DEPTH` deep), not raised
letters, because that face lies on the print bed: raised letters there would
need supports and would stand above the LEDs they are meant to protect.
`STRIP_LABEL_H` is the letter height and `STRIP_LABEL_Y` the row's place;
the build checks the shelf left around and between them. With a longer
strip the state's label stays in the middle and the others follow the first
two and last two lights.

**Board layout.** `board.py` places every part on the perfboard by hole and
lists every wire. The build fails if two parts want the same hole or a part
sits over one of the printed posts, and the pictures and the wire table in
`docs/wiring.md` are drawn from it. The circuit board made to order was
first drawn from it too, but is now drawn in KiCad
([`hardware/kicad/`](../kicad/)): a change to the perfboard here does not
reach it, so make the same change in KiCad. `FAB_PCB_L`, `FAB_PCB_W` and
the hole pattern below are the board's size and holes as the shelf was
checked against; the KiCad project's own check compares its outline and
mounting holes with them.

**Other board or battery.** `PCB_HOLE_DX` and `PCB_HOLE_DY` set the hole pattern
in the electronics shelf, `PCB_POST_H` how high its posts hold the board above
the tray. `BATT_L`, `BATT_W` and `BATT_H` set the battery used
for the checks, and `SHELF_BATT_Z` moves the battery shelf.
