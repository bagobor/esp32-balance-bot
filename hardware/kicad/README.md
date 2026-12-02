# KiCad project

The circuit board of [`hardware/pcb/`](../pcb/) (revision 6) as a KiCad 10
project, for opening, checking and changing it in KiCad.

| File | Contents |
| --- | --- |
| `balance-bot.kicad_pcb` | every part as a footprint at its place, every track and via with its net, the mounting holes, the outline, both silkscreens, and the ground fill as rows of track in a group `ground fill` |
| `balance-bot.kicad_sch` | one sheet: a symbol for every part, joined by net labels named as the board's nets |
| `balance-bot.pretty/` | the footprints the schematic and the board use, with KiCad's 3D models |
| `balance-bot.kicad_pro` | the design rules (the same numbers `pcbcheck.py` checks) |
| `fp-lib-table` | points KiCad at `balance-bot.pretty` |

Everything here is written by [`hardware/cad/kicad.py`](../cad/kicad.py)
from the routed layout of `pcb.py`:

```sh
hardware/cad/.venv/bin/python hardware/cad/kicad.py
```

`pcb.py` stays the source of the board, and the Gerber files in
`hardware/pcb/gerbers/` are the ones to order. Changes made in KiCad are not
read back: make them in `board.py` or `pcb.py` and write the project again.

What the board does not carry (the ESP32 board, the two drivers, the IMU
board, the fuse) has its socket, pins or holder here. The board has one
ground, `GND`: the motors' return and the logic's ground, joined by a track
between the converter's `IN-` and `OUT-` and by the fill. The ESP32 board's
other ground pin is copper of its own, `GND_SENSE`, for the battery reading;
the ESP32 board joins it to `GND`, so KiCad shows two ground nets.

## Checked

- KiCad's electrical rules check: nothing to report.
- KiCad's design rule check, with the schematic parity check: no errors,
  nothing unconnected, no parity issues. About 200 "dangling track"
  warnings remain: the ground fill's rows overlap instead of ending on each
  other, and KiCad joins tracks only at their ends. To redraw the fill as
  KiCad zones, delete the `ground fill` group and add a zone on `GND` on
  both layers, keeping it out of the antenna area. The teardrops and the
  stitching vias are groups of their own (`teardrops`, `stitching vias`).
- The copper, paste, silkscreen and drill files KiCad plots from this board
  (plot origin: the board's bottom-left corner, as in `hardware/pcb/`) pass
  all 20 board rules of `pcbcheck.py`. Its mask files were not compared, because
  KiCad draws the mask openings as regions that `pcbcheck.py` does not read.
