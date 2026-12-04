# KiCad project

The circuit board of [`hardware/pcb/`](../pcb/) as a KiCad 10 project. This
is the board's source: change it here, in KiCad, and write the files to
order with [`export.py`](export.py).

| File | Contents |
| --- | --- |
| `balance-bot.kicad_pcb` | every part as a footprint at its place, every track and via with its net, the mounting holes, the outline, both silkscreens, the ground fill as a zone on both layers, the teardrops, and the keep-outs as rule areas |
| `balance-bot.kicad_sch` | one sheet: a symbol for every part, joined by net labels named as the board's nets. Each symbol carries what the parts lists need: `Manufacturer`, `MPN`, `LCSC` (for the parts a machine places), `Description`, `Package` and `Note` (polarity, where it goes) |
| `balance-bot.pretty/` | the footprints the schematic and the board use, with KiCad's 3D models |
| `balance-bot.3dshapes/` | a plain 3D model of the fuse holder, which KiCad lacks, and [`make_fuseholder.py`](balance-bot.3dshapes/make_fuseholder.py) that writes it |
| `balance-bot.kicad_pro` | the design rules: 0.2 mm clearance, 0.3 mm tracks, 0.5 mm to the edge, 0.4 mm holes, 0.8 mm vias |
| `balance-bot.kicad_dru` | custom rules: the few part pairs allowed closer than their courtyards (below) |
| `fp-lib-table` | points KiCad at `balance-bot.pretty` |
| `export.py` | checks the project and writes the order files and the pictures (below) |

```sh
python3 hardware/kicad/export.py                # checks, then hardware/pcb/ and docs/img/pcb_*.png
python3 hardware/kicad/export.py --check-only   # the checks alone, as CI runs them
```

It runs `kicad-cli` (found on the `PATH`, in `/Applications/KiCad`, or
through `KICAD_CLI`) on a copy of the project, so it never changes the
files here.

## What is in the board

- **Ground**: one zone on `GND`, on both layers, 1 mm inside the edge. It
  keeps 0.4 mm from other nets and joins ground pads by 0.5 mm spokes with
  a 0.5 mm gap (thermal relief). 21 stitching vias, in the group
  `stitching vias`, join the two sides.
- **Rule areas** keep copper off what should have none: the ESP32 board's
  antenna (no copper at all, and no fill within 3 mm), the four mounting
  holes and the corners beyond them (screw heads, printed posts), the top
  under the 5 V converter, and the top beside the left driver's GND pin,
  where the fill would be two scraps joined only through that pin (the
  bottom fill joins it).
- **Teardrops** are switched on for every pad and via. KiCad redraws them
  when a track changes (Edit > Edit Teardrops sets their shape), and gives
  none to a ground pad that lies in the ground fill: the plotted files
  have 148.
- The board has one ground, `GND`: the motors' return and the logic's
  ground, joined by a track between the converter's `IN-` and `OUT-` and
  by the fill. The ESP32 board's other ground pin is copper of its own,
  `GND_SENSE`, for the battery reading; the ESP32 board joins it to `GND`,
  so KiCad shows two ground nets.
- What the board does not carry (the ESP32 board, the two drivers, the
  IMU board, the fuse) has its socket, pins or holder here. The 5 V
  converter has a symbol, marked "do not populate", for its four pads.

## Checked

[`export.py`](export.py) refills the zones and runs, with every rule shown
("all severities"):

- KiCad's design rule check with the schematic parity check: no errors, no
  warnings, nothing unconnected, no parity issues.
  Every footprint has a courtyard (`F.Courtyard`) and a missing one is an
  error, so the check also catches parts placed on top of each other. A
  few pairs sit closer on purpose and are waived, pair by pair, in
  `balance-bot.kicad_dru`: each DIP switch between its driver's sockets
  (solder the switch first), each motor header beside its driver socket,
  and D1 between two sockets. Any other overlap is still an error.
- KiCad's electrical rules check: nothing to report.
- the outline (82 × 54 mm) and the four mounting holes (66 × 46 mm apart)
  against [`params.py`](../cad/params.py), which the printed parts are made
  to.

## History

Up to revision 6 the board was written by Python scripts in
`hardware/cad` (`pcb.py` placed and routed it from
[`board.py`](../cad/board.py), `kicad.py` wrote this project from it).
Revision 7 was written by them one last time, with the ground fill as a
KiCad zone and the keep-outs as rule areas; since then KiCad is the
source, and those scripts are retired. `board.py` still holds the numbers
the board was first drawn from, and the perfboard's layout.
