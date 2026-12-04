# Circuit board

The electronics as a two-layer board you can order ready-made, instead of
wiring the perfboard by hand: **method B** of the two ways to build the
robot's electronics. It carries the same circuit as the
[perfboard](../../docs/wiring.md#method-a-the-perfboard) of method A; the
39 wires on the solder side become copper tracks.

What to buy for it is in the parts list under
[Electronics, method B](../BOM.md#electronics-method-b-circuit-board);
how to [order](#order-it-assembled) and [solder](#soldering) it is on this
page; where it goes in the robot is in the
[assembly guide](../../docs/assembly.md#1-the-board).

Revision 2 added a screw terminal block for the
battery and the switch, and a holder for the fuse. Revision 3 makes the
four resistors, the small capacitor and the diode surface-mount parts, so
that an assembly service's machine can place them for little money, and
puts a small switch under each driver in place of the solder jumpers.
Revision 4 makes those two switches surface-mount parts as well, so that
the machine places them too. Revision 5 fills the free copper with ground
and labels the solder side. Revision 6 makes the motors' and the logic's
ground one ground, joins the fill of the two sides with stitching vias,
widens the joins of tracks to pads (teardrops), makes the silkscreen
lines 0.16 mm and every label at least 1 mm tall, and shortens the DIP
switches' pads so that they keep clear of the driver's pins beside them.
Revision 7 has the same parts, tracks and vias, now drawn in KiCad: the
[KiCad project](../kicad/) is the board's source, the ground fill is a
KiCad zone that KiCad fills, KiCad makes the teardrops on every pad and
via, and every file here is plotted from it by KiCad.

![The board with all its parts soldered in, as KiCad renders it](../../docs/img/pcb_3d.png)

![The board from above](../../docs/img/pcb_top.png)

It is **on order and has not been built into a robot yet**: five boards
with their surface-mount parts placed were ordered from JLCPCB on
3 December 2026 and have not arrived. Until one has been soldered and
powered, the files are checked as described under
[What has been checked](#what-has-been-checked), which is less than a
board that has run a robot. Order the smallest quantity first.

## Order it

Upload [balance-bot-pcb-rev7.zip](balance-bot-pcb-rev7.zip) to a board
house. It holds the ten files of the [`gerbers`](gerbers) folder:

| File | Contents |
|---|---|
| `balance-bot-F_Cu.gtl` | copper, top (component side) |
| `balance-bot-B_Cu.gbl` | copper, bottom |
| `balance-bot-F_Mask.gts` | solder mask openings, top |
| `balance-bot-B_Mask.gbs` | solder mask openings, bottom |
| `balance-bot-F_Paste.gtp` | solder paste, top: the 28 pads of the eight surface-mount parts |
| `balance-bot-F_Silkscreen.gto` | printed labels, top |
| `balance-bot-B_Silkscreen.gbo` | printed labels, bottom: the parts' names on the side their pins are soldered on |
| `balance-bot-Edge_Cuts.gm1` | board outline |
| `balance-bot-PTH.drl` | plated holes |
| `balance-bot-NPTH.drl` | the four mounting holes, not plated |

The copper, mask, paste, label and outline files are Gerber (RS-274X), the
two hole files Excellon, all in millimetres with the board's lower left
corner at the origin. The file endings are the ones KiCad writes, which the
upload pages of the usual board houses sort into layers by themselves.
There is no paste layer for the bottom: nothing is mounted there. The
labels are printed on both sides, which the usual board houses do at no
extra cost. The paste file matters only to a service that solders the
surface-mount parts; a bare board is made without it.

JLCPCB's upload read the archive as a two-layer board of 82 × 54 mm and
drew it with its outline (3 December 2026). It has not been uploaded to
PCBWay. PCBWay's help
pages name `.gtl`, `.gbl`, `.gts`, `.gbs` and `.gto` for copper, mask and
labels, and separate `.drl` files for plated and unplated holes, as they
are here; for the outline they name `.gko` and `.gml`, not the `.gm1`
KiCad writes. If a board house's preview shows no outline, say in the
order's note that `balance-bot-Edge_Cuts.gm1` is the outline.

Settings to choose:

| | |
|---|---|
| Layers | 2 |
| Size | 82 × 54 mm (read from the outline file) |
| Material and thickness | FR-4, 1.6 mm |
| Copper | 1 oz (35 µm) |
| Surface finish | HASL, with or without lead; ENIG also works |
| Solder mask, labels | any colour; white labels |
| Vias | covered ("tented") |
| Everything else | the standard choice: no impedance control, no gold fingers, no castellated holes |

The board asks little of the maker:

| | On this board | A common standard limit |
|---|---|---|
| Narrowest track | 0.4 mm | 0.15 mm |
| Smallest gap between two nets | 0.2 mm, at a teardrop; 0.27 mm between tracks and pads | 0.15 mm |
| Smallest hole | 0.4 mm | 0.3 mm |
| Copper around a hole | 0.2 mm | 0.13 mm |
| Copper to the board's edge | 0.7 mm | 0.3 mm |

Before paying, look at the preview the board house draws from the files
and compare it with the pictures on this page: the outline with its
four corner holes, the labels readable from above, the wide tracks on the
bottom from the terminal block to the fuse and back.

![The board from below](../../docs/img/pcb_bottom.png)

The bottom is drawn as you see it with the board turned over, so left and
right are swapped against the first picture.

## Order it assembled

The board takes 22 parts, all on the top side:

| | Parts | Solder joints |
|---|---|---|
| Surface-mount: `R1` to `R4`, `C3` (size 0805), `D1` (SOD-123) and the switches `S1` and `S2` | 8 | 28 |
| With pins in holes: the sockets and pin headers `J1` to `J10`, the terminal block `J11`, the fuse holder `XF1`, the capacitors `C1` and `C2` | 14 | 107 |

There are two ways to have soldering done for you, and the
[`assembly`](assembly) folder has the files for both:

| File | Contents |
|---|---|
| [`balance-bot-bom-jlcpcb-rev7.csv`](assembly/balance-bot-bom-jlcpcb-rev7.csv) | the eight surface-mount parts with JLCPCB's stock numbers, in the columns JLCPCB's upload asks for |
| [`balance-bot-placement-rev7.csv`](assembly/balance-bot-placement-rev7.csv) | where the machine puts each of those eight: centre, side and rotation ("pick and place", "centroid" or "CPL" file) |
| [`balance-bot-bom-rev7.csv`](assembly/balance-bot-bom-rev7.csv) | the full parts list, all 22 parts: name on the board, quantity, maker, maker's part number, package, a note on polarity. Its columns are those of PCBWay's sample list; any spreadsheet opens it. |
| [`balance-bot-assembly-rev7.svg`](assembly/balance-bot-assembly-rev7.svg) | the assembly drawing, KiCad's plot of the outline, the silkscreen and the parts' pads: where each part goes and which way round (the + marks, the diode's bar, pin 1 of each switch). The 5 V converter, left to you, is crossed out. |

![The assembly drawing](assembly/balance-bot-assembly-rev7.svg)

Left for you either way, and marked "not fitted" in the full list and the
drawing:

- the **ESP32 board** and the two **drivers**, which plug into the sockets
- the **IMU** and the **5 V converter**. Both are small boards sold without
  a maker's part number, which a service cannot buy reliably, and the
  converter has to be set to 5.0 V before it goes in. The IMU is soldered
  flat onto the pin header `J10`.
- the **fuse**, a 5 A blade fuse of the ATO/ATC size (for example
  Littelfuse 0287005.L), which you push into its holder
- the **wires** from the battery plug and the switch, which you screw into
  the terminal block, and setting the
  [switches for your drivers](#switches-for-the-driver-type)

### The cheap way: the surface-mount parts placed by machine

The eight surface-mount parts are the fiddly ones to solder by hand, and
they are what a machine places cheaply. Six of them were chosen from the
parts [JLCPCB](https://jlcpcb.com/) keeps loaded in its machines ("Basic"
parts), for which its low-cost assembly charges no extra fee per kind of
part. No surface-mount DIP switch was found among those, so the two
switches are an "Extended" part, which JLCPCB loads for the order: one
fee for the one kind, both switches together.

| | Part | Maker's number | JLCPCB / LCSC number |
|---|---|---|---|
| `R1` | resistor 4.7 kΩ, 1 %, 0805 | UNI-ROYAL 0805W8F4701T5E | C17673 |
| `R2` | resistor 330 Ω, 1 %, 0805 | UNI-ROYAL 0805W8F3300T5E | C17630 |
| `R3` | resistor 100 kΩ, 1 %, 0805 | UNI-ROYAL 0805W8F1003T5E | C149504 |
| `R4` | resistor 22 kΩ, 1 %, 0805 | UNI-ROYAL 0805W8F2202T5E | C17560 |
| `C3` | ceramic capacitor 100 nF, 50 V, X7R, 0805 | YAGEO CC0805KRX7R9BB104 | C49678 |
| `D1` | Schottky diode 1 A, 40 V, SOD-123 | JSCJ B5819W | C8598 |
| `S1`, `S2` | DIP switch, 4 ways, surface-mount, slides on top (Extended) | YE DSIC04LSGET | C54950 |

The sockets, headers, the terminal block, the fuse holder and the two
large capacitors stay yours to solder: 14 parts, all with pins in holes
2.5 mm or more apart, which is easy work with any iron. They are left out
on purpose. No 100 µF capacitor was found among the Basic parts, and every
part from outside that list adds a fee of its own, as does soldering pins
by hand.

To save the switches' fee, delete their line from
`balance-bot-bom-jlcpcb-rev7.csv` before uploading it, or leave them
unselected where JLCPCB lists the matched parts, and solder them yourself:
their leads are 2.54 mm apart and stand out from the body, so an iron
reaches each one.

Going by JLCPCB's help pages:

1. Upload the archive and choose the board's settings as above.
2. Add assembly: the top side, the low-cost ("economic") kind.
3. Upload `balance-bot-bom-jlcpcb-rev7.csv` as the parts list (BOM) and
   `balance-bot-placement-rev7.csv` as the placement (CPL) file. The
   stock numbers are in the column `JLCPCB Part #`; some of JLCPCB's
   pages call that column `LCSC Part #`. If the upload does not recognise
   it, point it at that column by hand.
4. In the list of matched parts, check that all eight are found and in
   stock, the resistors, the capacitor and the diode marked Basic and the
   switch Extended. For one that is not, see the table of
   [replacements](#replacements) below.
5. In the picture of the placed parts, compare `D1`, `S1` and `S2` with the
   assembly drawing, with the board's front edge up. `D1`'s bar, the
   cathode, is on the left, as the bar printed on the board. Each switch
   has its pin 1 at the left end of the lower row, beside the printed `1`
   and right above the driver's `MS1` pin, so that its slides read 1 to 4
   from left to right. Turn a part in the preview if it shows otherwise:
   makers' reels hold parts in different directions, and the file cannot
   know which way this reel's does. The resistors and `C3` work either
   way round.

The placement file gives each part's centre in millimetres from the
board's lower left corner, the same origin as the fabrication files, and
its rotation anticlockwise. The six with two pads are at rotation 0,
along the board's long side, the diode's bar on the left. The switches
are at 180: they have their rows of leads along the long side too, pin 1
at the left of the row nearer the board's rear edge, but JLCPCB's
footprint of C54950 has its pin 1 at the other end (its preview showed
the switches the wrong way round at 0, in December 2026).

JLCPCB quoted these files on 3 December 2026, for 5 boards with all 5
assembled, low-cost assembly, lead-free HASL, everything else as above:

| | USD |
|---|---:|
| 5 boards | 3.20 |
| assembly setup | 8.24 |
| paste stencil | 1.55 |
| parts (7 lines, 40 parts) | 4.21 |
| Extended part fee (the switch) | 3.09 |
| placing and soldering | 0.24 |
| nitrogen reflow | 0.91 |
| **total before shipping** | **21.44** |

Shipping by UPS was estimated at about 25.50 USD more. Prices
change; the board house's own quote is what counts.

### Everything soldered in

A service that also solders pins by hand can fit all 22 parts. The full
list and the drawing are for that. The drawing is needed, not just nice
to have: the board prints the names of the resistors, the capacitors and
the diode, but not `J1` to `J11`, `S1`, `S2` or `XF1`, so the drawing is
what tells the service which part goes where.

At [PCBWay](https://www.pcbway.com/), going by their help pages:

1. Upload the archive and choose the board's settings as above.
2. Add assembly, with PCBWay buying the parts ("turnkey"), and give these
   numbers where the form asks:

   | | |
   |---|---|
   | Different parts (lines in the list) | 15 |
   | Surface-mounted parts | 8, with 28 pads |
   | Parts with pins in holes (through-hole) | 14, with 107 pins |
   | Sides with parts | one, the top |

3. Upload the full parts list, the placement file and the drawing.
4. Put this in the note to the engineer:

   > All parts are on the top side. D1, R1 to R4, C3, S1 and S2 are
   > surface-mount, positions in the placement file; D1: cathode bar to the
   > left, as printed on the board; S1 and S2: pin 1 at the printed 1. All
   > other parts are through-hole; positions and polarity are in the
   > assembly drawing. C1 and C2: + lead in the square pad. J10: long pins
   > up. J11: wire openings towards the board's edge. Leave the holes IN+, IN-, OUT+ and OUT-
   > open. Do not supply or fit a fuse in XF1.

PCBWay's engineers go through the files and the parts list before the price
is final, and write back if a part is out of stock.

### Replacements

A replacement works if it keeps to this:

| Part | What matters |
|---|---|
| `R1` to `R4` | size 0805 (2.0 × 1.25 mm), the value; 1 % for `R3` and `R4`, which set the battery reading |
| `C3` | 100 nF, size 0805, 10 V or more |
| `D1` | a Schottky diode for 1 A and 20 V or more in a SOD-123 package |
| Sockets and pin headers | one row, 2.54 mm apart, straight; sockets about 8.5 mm high, for 0.64 mm square pins |
| `C1`, `C2` | 100 µF, 25 V or more, no wider than 6.3 mm, leads 2.5 mm apart |
| `S1`, `S2` | surface-mount DIP switch with 4 ways and 8 gull-wing leads 2.54 mm apart, slides on top. The pads' centres are 8.89 mm apart across the two rows and each pad is 1.1 mm long (its outer end 5.0 mm from the switch's middle), so the leads should measure about 9.3 to 9.8 mm from tip to tip, as on the kangshen DSIC04LSGET (LCSC C3293154) and the E-Switch KAE04TGGT. No more than 11.2 mm long, 9.8 mm across over the leads and 4.2 mm high: it stands between the two socket strips, and the driver's board hangs about 11 mm above this one. A through-hole DIP switch does not fit this revision; revision 3 took one. |
| `J11` | 4 screw terminals 3.5 mm apart in one row, wires going in from the side, pins for 1.2 mm holes, the body no more than 4.5 mm from the pins on the side the wires go in and 3.1 mm on the other |
| `XF1` | no replacement: the four holes are those of this Keystone holder, and holders of other makers have other patterns |

### What stands behind these files

- [`export.py`](../kicad/export.py) writes all four files with KiCad
  (`kicad-cli`) from the KiCad project: the parts lists from the fields of
  the schematic's symbols (maker, part number, LCSC number, description,
  package, note), the placement file from the board, and the drawing from
  the board. Revision 6's parts lists and placement file, which
  `pcbassembly.py` wrote before the move to KiCad, have the same lines as
  revision 7's, in another order. What follows was checked by that script
  on revision 6; the parts and their places have not moved since, but it no
  longer runs: every plated hole is a pin of exactly one listed part or one of the four
  holes left open, and every lead is thinner than its hole even when the
  hole comes out 0.08 mm small (the closest are the header pins, 0.9 mm
  across their corners in 1.0 mm holes). Every line of the placement file
  is the middle of that part's solder paste openings, turned so that its
  pin 1 lands on the pad of pin 1, and the short list holds the eight
  surface-mount parts and nothing else. A switch of the largest size
  allowed above ends 0.18 mm short of the socket strips beside it and
  leaves 6.8 mm to the driver's board over it. Seen from
  above, the surface-mount parts stay at least 0.3 mm clear of each other
  and of whatever is soldered in beside them (the closest is `D1`, 0.47 mm
  from the socket `J1`), and the terminal block, the fuse holder and the
  fuse stay at least 0.5 mm clear of the boards that plug in, of the ESP32
  board's antenna, the capacitors and the heads of the mounting screws.
- **The first assembled boards are on order**, from JLCPCB, as quoted
  above, and have not arrived. The files went through JLCPCB's upload on
  3 December 2026: the archive was
  read as a 2-layer board of 82 × 54 mm, all seven lines of the short
  list matched the expected stock numbers, and the placement preview
  showed `D1` the right way round and both switches turned 180° (the
  placement file now turns them; see step 5). Nothing went to PCBWay.
- The six stock numbers were read one by one on JLCPCB's part pages in
  December 2026, each marked Basic there. None of those pages showed how
  many are in stock, and which parts are Basic changes over time: step 4
  above is the check. That no Basic 100 µF capacitor or surface-mount DIP
  switch exists is the result of a search, not of JLCPCB's own filter.
- The switch, C54950, was read on LCSC's page in December 2026: an
  Extended part, 3,093 in stock. PCBWay keeps no public parts catalogue
  to compare against; its engineers buy what the full list names.
- The pads of `D1` are a common land pattern for SOD-123 (pad centres
  3.175 mm apart), not one taken from this maker's data sheet.
- Of the nine part numbers with pins in holes, seven were looked up at
  their makers or at distributors, with their dimensions.
  `PRPC003SAAN-RC` and `PRPC008SAAN-RC` are the same series as the
  4-pin header in another length and were not looked up themselves.
- The switch's pads are drawn from the dimensions on the drawings of the
  DSIC04LSGET and the KAE04TGGT (lead span, lead width, body), not from a
  land pattern either maker publishes; its height is read from those
  drawings' side views. JLCPCB's own footprint of C54950 turns pin 1 the
  other way from KiCad's, which the placement file allows for; step 5
  above is still the check.

## What is on it

The circuit and the values are those of the perfboard, and the sockets,
headers, the converter and the IMU stand where they stand there, so the
part table and the checks in [wiring.md](../../docs/wiring.md) apply.
Every part's place is marked on the board, the small ones with name and
value beside them. What is different:

- **No wires on the solder side.** Battery + runs to the fuse and back on
  the bottom and from the switch to the drivers on the top, all in 2 mm
  tracks; the 5 V supply is in 1 mm tracks, 3.3 V in 0.5 mm, signals in
  0.4 mm.
- **One ground, filling the free copper** on both sides. The motors'
  return still runs in its own 2 mm track from the battery's `B-` to the
  drivers' motor ground pins, along the front, away from the ESP32 board
  and the IMU; the logic's ground starts at the converter's `OUT-`. A 1 mm
  track on the bottom joins the converter's `IN-` and `OUT-`, and the fill
  joins everything else: one ground (`GND`), as the boards plugged in
  would make it anyway, instead of two that meet through the driver
  boards and the converter in a loop. The fill keeps 0.4 mm from other nets,
  1 mm from the edge and 3 mm from the ESP32 board's antenna, as rule
  areas in KiCad also keep it off the mounting holes' screw heads and the
  corners beyond them. Where it
  reaches a ground pin it leaves a 0.5 mm gap around the pad and joins it
  by up to four 0.5 mm spokes (thermal relief), so the iron heats the
  pin, not the whole ground plane: every joint solders like any other.
- **Stitching vias** join the top fill to the bottom fill: 21 vias of
  0.4 mm, about 5 mm apart wherever both sides are ground, kept away from
  holes and the silkscreen and covered by the mask.
- **Teardrops**: where a track meets a pad or a via, KiCad widens the
  join into a teardrop (148 of them in the plotted files; a ground pad
  that lies in the ground fill needs none), so it does not narrow to the
  track at the pad's edge, where a slightly off-centre drill or an
  overheated pad would crack it. They use KiCad's standard settings
  (up to half the pad's size long, at most 1 mm) and keep the usual gap
  to other nets.
- **DIP switch pads clear of the driver's pins.** Each switch's pads are
  1.1 mm long instead of 1.7 mm, 0.3 mm trimmed off each end, so 0.555 mm of board and 0.455 mm of solder mask lie
  between them and the driver's header pins beside them, instead of
  0.255 mm and 0.155 mm. One row faces the driver's `GND` and motor pins,
  whose battery voltage a solder bridge from a hand-soldered pin would put
  on the 3.3 V rail.
- **Silkscreen** lines are 0.16 mm and every label at least 1 mm tall, as
  board houses ask (the switch outlines now say `LEFT` / `DRIVER` on two
  lines).
- **The part names are on both sides.** The top tells where each part
  goes; the bottom, the side the pins are soldered on, repeats the
  outlines and names (`ESP32`, `LEFT DRIVER`, `RIGHT MOTOR`, `IMU`,
  `5V CONVERTER`, `FUSE`, the terminals and the capacitors' `+`), so
  that whoever solders sees which row of pins belongs to what.
- **Larger outline**, 82 × 54 mm instead of 70 × 50 mm, on the same four
  mounting holes (66 × 46 mm, 3.2 mm, no drilling). It leaves 2 mm to the
  shelf's walls and 3.8 mm to its flanges. The screws are the same
  M3 × 16.
- **Six small parts are surface-mount** and have moved to where their
  tracks are short: `D1`, `R2` and `R1` in a row between the ESP32
  board's front socket and the drivers, `R3` beside the terminal block,
  `R4` and `C3` at the rear right, under the ESP32 board. The resistors
  and `C3` are of size 0805, 2.0 × 1.25 mm, the largest of the common
  sizes and the easiest to solder by hand; `D1` is a little larger. The
  bar printed at one end of `D1`'s outline is where the bar on the diode
  goes.
- **A screw terminal block for the battery and the switch**, `J11`, at the
  front left, in place of wires soldered to the board. Its four terminals
  are marked, from the rear to the front, `B+` (battery +), `SW` and `SW`
  (the two wires of the switch, either way round) and `B-` (battery −).
  The wires go in from the board's left edge, about 5 mm of bare wire each; the
  block takes wire up to 1.5 mm² (16 AWG). A battery plug such as the
  XT60 is not on the board: its board-mount version is too large for the
  room there, so the plug keeps its two leads.
- **The fuse is on the board**, at the front right, in place of the inline
  holder: a holder `XF1` for a blade fuse of the ATO/ATC size, the common
  19 mm wide car fuse. Fit 5 A (tan). The battery's plus goes from `B+`
  through the fuse to the first `SW` terminal, through the switch, and
  from the second `SW` terminal to the drivers and the converter, so
  everything on the board is behind the fuse. The wires from the battery
  plug to the block are not: keep them short.
- **The ESP32 board's antenna** reaches about 6 mm beyond its sockets, over
  the corner marked `ANTENNA`. Nothing stands there and there is no copper
  under it on either side: the nearest track is 2.5 mm from its outline,
  the ground fill 3 mm.
- **A switch for the driver type** under each driver, described below,
  instead of wires left out. It is surface-mount, placed with the small
  parts.
- The 5 V converter stands on four wire legs in the holes marked `IN+`,
  `IN-`, `OUT+` and `OUT-`. They are 18 mm apart along the module and
  13 mm across it, which fits the common 22 × 17 mm MP1584 module. Modules
  differ between sellers: if the pads of yours are elsewhere, bend the
  legs. Set it to 5.0 V first, as the board says.
- A square pad marks the first pin of a socket or header, and elsewhere
  the + side: battery +, the + leg of C1 and C2 and the converter's `IN+`.

The pictures are KiCad's 3D renders of the board, with KiCad's own models
of the parts. The DIP switches are drawn with KiCad's nearest model, a
slightly different size. KiCad has no model of the fuse holder, so it is
a plain box with a 5 A fuse in it, drawn for this board by
[`make_fuseholder.py`](../kicad/balance-bot.3dshapes/make_fuseholder.py):
the right size, none of the detail.

### Switches for the driver type

Between each driver's two sockets sits a DIP switch with four slides:
`S1` under the left driver, `S2` under the right. The board prints `M1`,
`M2`, `M3` and `RS` where its four ways are, which the switch then covers,
and a `1` beside the end where slide 1 belongs. A slide at ON closes its
way.

| Driver | Slide 1 (`M1`) | Slide 2 (`M2`) | Slide 3 (`M3`) | Slide 4 (`RS`) |
|---|---|---|---|---|
| A4988 | ON | ON | ON | ON |
| DRV8825 | off | off | ON | ON |
| TMC2209 (standalone) | ON | ON | off | off |

Slides 1 to 3 join the driver's first, second and third step-size pin to
3.3 V; slide 4 joins the pins that are RESET and SLEEP on an A4988. A
DRV8825 can also run with all four ON if you set `MICROSTEPS 32` in
`config.h`. [wiring.md](../../docs/wiring.md#stepper-drivers) explains why
each driver wants what it wants.

Set both switches **before plugging the drivers in**: a driver covers its
switch, and switches come from the reel with their slides anywhere. To
change the driver type later, pull the driver, move the slides and plug it
back, with the battery switched off.

Fitted the other way round a switch still works, but its numbers then run
from the wrong end: go by the board's `1`, not by the switch's.

### Soldering

For a bare board. One [ordered with its surface-mount parts placed](#the-cheap-way-the-surface-mount-parts-placed-by-machine)
arrives with step 1 done, one [ordered with everything soldered in](#everything-soldered-in)
with steps 1 and 2 and the capacitors of step 4.

1. the eight surface-mount parts, while the board still lies flat: put a
   little solder on one pad, slide the part in with tweezers while that
   solder is molten, then solder the other end. `D1` with its bar at the
   printed bar. The switches with pin 1 at the `1`: tack two opposite
   corner leads, check that every lead sits on its pad, then solder the
   rest. They go in before the sockets beside them, which leave little
   room for the iron.
2. the sockets and pin headers, with a driver or the ESP32 board plugged
   in while soldering, so that they stand straight; the terminal block
   with its wire openings towards the board's edge; the fuse holder
3. the 5 V converter, already set to 5.0 V, on its four legs
4. the IMU, flat on its pin header, and the two large capacitors, + lead
   in the square pad
5. set the [switches](#switches-for-the-driver-type) for your drivers

Steps 2 to 4 can be played [in 3D](https://bagobor.github.io/esp32-balance-bot/assembly3d/board.html?board=b), part by part.

Still on the bench, screw the two leads of the battery plug into `B+` and
`B-` and the switch's two wires into the `SW` terminals, and push in the
fuse last. Then do the [checks before first power](../../docs/wiring.md#check-before-first-power).

The [assembly guide](../../docs/assembly.md#1-the-board) goes on from
there. Screw the board to the posts of its shelf before plugging in the
ESP32 board, which covers part of the rear left screw.

### Soldering it as a beginner (15 and up)

The board is meant to be soldered by someone learning, with an adult who
has soldered before nearby for the first session.

- **Order it with the surface-mount parts placed by machine**
  ([the cheap way](#the-cheap-way-the-surface-mount-parts-placed-by-machine)).
  What is left is through-hole only: 107 pins, all 2.5 mm apart or
  wider, on pads of 1.6 mm or more. Those pads are the usual size on kit boards; they
  are not larger because tracks pass between the pins.
- **Tools:** a temperature-controlled iron with a chisel tip of 2 to
  3 mm, set to about 330 °C for leaded solder or 360 °C for lead-free;
  0.8 mm rosin-core solder (leaded 63/37 is the easier one to learn on;
  wash hands after); a damp sponge or brass wool; flush cutters; safety
  glasses, since cut leads fly.
- **Safety:** work in a ventilated room with a small fan drawing the smoke
  away, not towards your face; put the iron back in its stand every time;
  the tip is hot for minutes after switching off. No battery is connected
  while soldering.
- **The order** of [Soldering](#soldering) above, from the lowest parts
  to the tallest, so the board lies flat on the bench each time. Solder one
  pin of a socket first, check it stands straight, then the rest.
- **A good joint** heats pad and pin together for one to two seconds,
  then the solder goes in: it flows round the pin into a small shiny cone.
  A ball that sits on top did not get the pad hot.
- **The large joints take longer:** the terminal block, the fuse holder,
  the motor supply pins of the drivers (`VMOT`, `GND`) and the converter's
  legs sit on wide tracks. Hold the iron three to four seconds before
  feeding solder. The ground pins are on thermal spokes and solder like
  the others.
- **Check before power:** look at every joint with a magnifier against
  the bottom's labels, for a bridge between two pins or a pin with no
  solder, then do the [checks before first power](../../docs/wiring.md#check-before-first-power).
- Soldering the surface-mount parts by hand (step 1 above) is for someone
  who has soldered before: the parts are 2 mm long and need tweezers.

## How much current the tracks carry

Estimates after IPC-2221 for 1 oz copper on an outer layer, warming by
10 °C:

| Track | Width | Carries | In the robot |
|---|---|---|---|
| battery to the fuse, the switch and the drivers | 2.0 mm | about 4 A | under 2 A with both motors at 1.0 A; 5 A, the fuse, warms it by about 17 °C |
| battery to the converter, 5 V, ground | 1.0 mm | about 2.4 A | under 1 A |
| 3.3 V | 0.5 mm | about 1.4 A | under 0.5 A |
| the same where it passes between two socket pins | 0.4 mm, for a millimetre or two | about 1.2 A | under 1 A |
| signals | 0.4 mm | | milliamps |

The way to the fuse and back crosses the board twice, in tracks 73 and
82 mm long: together about 0.04 Ω, which costs 0.08 V at 2 A.

## What has been checked

The board is drawn in KiCad 10. [`export.py`](../kicad/export.py) checks it
before it writes any file, and writes none if anything is reported:

- KiCad's design rule check, with errors and warnings both counted ("all
  severities") and the zones refilled first: no errors, no warnings,
  nothing unconnected. Eight of KiCad's tests are switched off in the
  project, among them silkscreen overlap and text size. The rules are the board house's usual limits for a
  cheap two-layer board (0.2 mm clearance, 0.3 mm tracks, 0.5 mm to the
  edge, 0.4 mm holes), in the project's board setup.
- every part has a courtyard, the area it takes up, and no two overlap,
  so no part stands on another. The few that sit closer on purpose (each
  DIP switch between its driver's sockets, the motor headers beside them,
  `D1` between two sockets) are allowed pair by pair in
  [`balance-bot.kicad_dru`](../kicad/balance-bot.kicad_dru); this is why
  the switches are soldered before the sockets (step 1 of
  [Soldering](#soldering)).
- the schematic parity check: every symbol has its footprint on the board
  with the same nets and fields (the mounting holes are on the board alone).
- KiCad's electrical rules check of the schematic: nothing to report.
- the outline has the size the electronics shelf was checked against, and
  the four mounting holes are where its posts are (`params.py`), read
  back from the plotted outline and drill files.

GitHub runs the same checks on every pull request and every push to
`main`, in KiCad's own container
(`kicad/kicad:10.0`).

Until revision 6 the board was written by a Python script, `pcb.py`, and
checked by `pcbcheck.py`, which read the written files back and compared
them with the wire table in [`board.py`](../cad/board.py): every
connection made, no two nets touching, every pin in a plated hole of the
right size, solder paste on exactly the 28 surface-mount pads, the motor
supply 2 mm wide all the way. `pcbfaults.py` broke the files one fault at
a time (48 kinds) to show those checks fail when they should. Revision 7's
tracks, pads and holes were written from that same layout one last time,
after the last time it passed them; its ground fill and teardrops are
KiCad's, and were never read by those checks. The scripts are retired (they are in the history of the repository), and KiCad's
checks with the schematic parity check take their place.

Revision 2's files were also opened in [tracespace view](https://tracespace.io/view/),
a Gerber viewer that shares no code with this project. Revision 7's files
are KiCad's own plots; the first outside program to read them was
JLCPCB's upload page (3 December 2026), which drew the board, its outline
and its parts as on this page.

What has **not** been done:

- No board has arrived yet, and none has been soldered or powered, by hand or by an
  [assembly service](#order-it-assembled).
- The switch settings for DRV8825 and TMC2209 follow the drivers' data
  sheets and have not been tried.
- Whether a driver sits fully in its sockets over the switch has only
  been worked out: a switch 4.2 mm high under a driver on 8.5 mm sockets
  with 2.5 mm of plastic on its pins leaves 6.8 mm. Drivers with parts on
  their underside, as many TMC2209 boards have, leave less.
- The converter module's hole pattern is that of one common module.
- The ESP32 board's outline, and how far its antenna hangs over, are taken
  from Espressif's dimension drawing of the DevKitC-1 v1.1. Other makers'
  boards of the same pinout can be longer.
- Seen from above, the fuse ends 1.2 mm from the corner of that antenna,
  about level with it in height. Metal that close can cost WiFi range;
  how much has not been measured.
- The fuse is 5.1 mm thick, 19.1 mm wide and stands about 20 mm above the
  board, which leaves about 13 mm to the battery shelf. Whether fingers get it out there
  with the robot assembled has not been tried.

## Change it

Open [`hardware/kicad/balance-bot.kicad_pro`](../kicad/) in KiCad 10 and
change the board there: the schematic for parts and their fields, the PCB
editor for places, tracks and zones (Tools > Update PCB from Schematic
keeps the two in step). When the copper changes, raise the revision in
the board's title block (File > Page Settings): it is printed on the board
and is part of the files' names. Then write every file here again:

```sh
python3 hardware/kicad/export.py                # checks, Gerbers, zip, assembly files, pictures (about 30 s)
python3 hardware/kicad/export.py --check-only   # the checks alone
```

It needs only KiCad 10 (`kicad-cli`) and Python 3. The pictures are
KiCad's renders, so they change when KiCad's 3D models do; the Gerber
files carry the date they were plotted, so `git diff` shows them changed
on every run.
