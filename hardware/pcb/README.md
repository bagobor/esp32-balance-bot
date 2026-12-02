# Circuit board

The electronics as a two-layer board you can order ready-made, instead of
wiring the perfboard by hand. It carries the same parts in the same places
as the [perfboard](../../docs/wiring.md#the-board); the 39 wires on the
solder side become copper tracks.

![The board from above](../../docs/img/pcb_top.png)

It has **not been manufactured or assembled yet**. The files are checked as
described under [What has been checked](#what-has-been-checked), which is
less than a board that has run a robot. Order the smallest quantity first.

## Order it

Upload [balance-bot-pcb-rev1.zip](balance-bot-pcb-rev1.zip) to a board
house. It holds the eight files of the [`gerbers`](gerbers) folder:

| File | Contents |
|---|---|
| `balance-bot-F_Cu.gtl` | copper, top (component side) |
| `balance-bot-B_Cu.gbl` | copper, bottom |
| `balance-bot-F_Mask.gts` | solder mask openings, top |
| `balance-bot-B_Mask.gbs` | solder mask openings, bottom |
| `balance-bot-F_Silkscreen.gto` | printed labels, top |
| `balance-bot-Edge_Cuts.gm1` | board outline |
| `balance-bot-PTH.drl` | plated holes |
| `balance-bot-NPTH.drl` | the four mounting holes, not plated |

The copper, mask, label and outline files are Gerber (RS-274X), the two
hole files Excellon, all in millimetres with the board's lower left corner
at the origin. The file endings are the ones KiCad writes, which the upload
pages of the usual board houses sort into layers by themselves. There is no
label layer for the bottom and no paste layer: nothing is surface mounted.

Settings to choose:

| | |
|---|---|
| Layers | 2 |
| Size | 74 × 54 mm (read from the outline file) |
| Material and thickness | FR-4, 1.6 mm |
| Copper | 1 oz (35 µm) |
| Surface finish | HASL, with or without lead; ENIG also works |
| Solder mask, labels | any colour; white labels |
| Vias | covered ("tented") |
| Everything else | the standard choice: no impedance control, no gold fingers, no castellated holes |

The board asks little of the maker:

| | On this board | A common standard limit |
|---|---|---|
| Narrowest track | 0.3 mm | 0.15 mm |
| Smallest gap between two nets | 0.27 mm | 0.15 mm |
| Smallest hole | 0.4 mm | 0.3 mm |
| Copper around a hole | 0.2 mm | 0.13 mm |
| Copper to the board's edge | 1.9 mm | 0.3 mm |

Before paying, look at the preview the board house draws from the files
and compare it with the two pictures on this page: the outline with its
four corner holes, the labels readable from above, the two wide tracks on
the bottom.

![The board from below](../../docs/img/pcb_bottom.png)

The bottom is drawn as you see it with the board turned over, so left and
right are swapped against the first picture.

## What is on it

Parts, values and positions are those of the perfboard, so the part table,
the soldering order and the checks in [wiring.md](../../docs/wiring.md) all
apply. Every part is named on the board, with its value inside its outline.
What is different:

- **No wires on the solder side.** The motor supply runs on the bottom in
  2 mm tracks, the 5 V and 3.3 V supplies in 1 mm tracks, signals in
  0.4 mm.
- **Larger outline**, 74 × 54 mm instead of 70 × 50 mm, on the same four
  mounting holes (66 × 46 mm, 3.2 mm, no drilling). It leaves 2 mm to the
  shelf's walls. The screws are the same M3 × 16.
- **One hole for each battery wire**, marked `BAT+` and `BAT-`, 1.6 mm
  wide: 0.5 mm² wire fits with room to spare.
- **Solder jumpers for the driver type**, described below, instead of
  wires left out.
- The 5 V converter stands on four wire legs in the holes marked `IN+`,
  `IN-`, `OUT+` and `OUT-`. They are 18 mm apart along the module and
  13 mm across it, which fits the common 22 × 17 mm MP1584 module. Modules
  differ between sellers: if the pads of yours are elsewhere, bend the
  legs. Set it to 5.0 V first, as the board says.
- A square pad marks the first pin of a socket or header, and elsewhere
  the + side: battery +, the + leg of C1 and C2, the converter's `IN+`
  and the striped end of D1.

### Jumpers for the driver type

Under each driver, between its two sockets, are four pairs of pads joined
by a thin strip of copper: `M1`, `M2`, `M3` and `RS`. As made, all are
closed, which is right for an **A4988**. To open one, cut the strip between
its two pads with a sharp knife; a drop of solder across the pads closes it
again.

| Driver | Cut | Leave closed |
|---|---|---|
| A4988 | nothing | all four |
| DRV8825 | `M1`, `M2` | `M3`, `RS` |
| TMC2209 (standalone) | `M3`, `RS` | `M1`, `M2` |

`M1` to `M3` join the driver's first, second and third step-size pin to
3.3 V; `RS` joins the pins that are RESET and SLEEP on an A4988. A DRV8825
can also stay as made if you set `MICROSTEPS 32` in `config.h`.
[wiring.md](../../docs/wiring.md#stepper-drivers) explains why each driver
wants what it wants.

Do both drivers, before plugging them in, and check with a multimeter that
a cut jumper is really open.

### Soldering

1. the sockets and pin headers, with a driver or the ESP32 board plugged
   in while soldering, so that they stand straight
2. the 5 V converter, already set to 5.0 V, on its four legs
3. resistors, diode and capacitors
4. the IMU, flat on its pin header
5. the two battery wires
6. cut the jumpers your drivers need

Then do the [checks before first power](../../docs/wiring.md#check-before-first-power)
and mount the board as in the [assembly guide](../../docs/assembly.md#3-electronics).

## How much current the tracks carry

Estimates after IPC-2221 for 1 oz copper on an outer layer, warming by
10 °C:

| Track | Width | Carries | In the robot |
|---|---|---|---|
| battery to the drivers | 2.0 mm | about 4 A | under 2 A with both motors at 1.0 A; 5 A, the fuse, warms it by about 17 °C |
| battery to the converter, 5 V, 3.3 V, ground | 1.0 mm | about 2.4 A | under 1 A |
| the same where it passes between two socket pins | 0.4 mm, for a millimetre or two | about 1.2 A | under 1 A |
| signals | 0.4 mm | | milliamps |

## What has been checked

The board is not drawn by hand. [`pcb.py`](../cad/pcb.py) places the pads
from the perfboard's layout in [`board.py`](../cad/board.py), routes the
tracks and writes the files. [`pcbcheck.py`](../cad/pcbcheck.py) then reads
the written files back, without looking at how they were made, and compares
them with `board.py`:

- every connection of the wire table is made by copper at least 0.3 mm
  wide, no two nets touch, and no copper is left joined to nothing
- every pin and lead has a plated hole of the right size with copper
  around it on both sides
- the distances in the table above, hole to hole, hole and copper to the
  edge, and holes to the copper of other nets
- the motor supply is 2 mm wide all the way from the battery pads to each
  driver, and the 5 V supply never narrower than 0.4 mm
- the solder mask is open over every pad and closed over the vias; no
  label touches a pad or leaves the board
- the outline has the size the electronics shelf was checked against, and
  the mounting holes are on its posts

[`pcbfaults.py`](../cad/pcbfaults.py) shows that these checks can fail. It
breaks a copy of the files one fault at a time: each of the 190 track
pieces removed in turn, a track across each of the 92 pairs of neighbouring
pins of different nets, a track stopping just short of the next pin, thin
tracks, small pads, holes moved, missing or added, a gap in the outline,
mask and labels in the wrong place. Every fault is caught, apart from track
pieces whose copper is there twice.

The files were also opened in [tracespace view](https://tracespace.io/view/),
a Gerber viewer that shares no code with this project. It recognised all
eight files as the right layers and drew the board as in the pictures
above.

What has **not** been done:

- No board has been made, soldered or powered.
- The files have not been through the design rule check of a PCB program
  such as KiCad, and there is no schematic or KiCad project. The checks
  above are this project's own.
- The jumper settings for DRV8825 and TMC2209 follow the drivers' data
  sheets and have not been tried.
- The converter module's hole pattern is that of one common module.

## Change it

The board follows `board.py`. After moving a part or a wire there, or
changing a track width or a clearance at the top of `pcb.py`:

```sh
hardware/cad/.venv/bin/python hardware/cad/pcb.py         # the files, the checks, the two pictures
hardware/cad/.venv/bin/python hardware/cad/pcbfaults.py   # the checks checked, about a minute
```

`hardware/cad/build.py` runs the first of these as part of the full build.
The same input gives the same files, byte for byte, so `git diff` shows
what a change did. When the copper changes, raise `REV` in `pcb.py`: it is
printed on the board and is part of the archive's name.
