"""All dimensions of the balance bot in one place.  Units: millimetres.

Robot coordinate system: X = right, Y = forward, Z = up.
Origin = midpoint of the wheel axle; the axle runs along X.

Anything in this file can be overridden for a one-off build without editing
it, e.g.  BOT_PARAMS="MOTOR_LENGTH=48 PRINT_HOLE_COMP=0.2" python build.py
"""
import os

# ---------------------------------------------------------------------------
# Printer compensation
# ---------------------------------------------------------------------------
PRINT_HOLE_COMP = 0.0      # added to every printed hole diameter / nut pocket
                           # width.  Printer makes holes tight?  Try 0.2.

# ---------------------------------------------------------------------------
# M3 hardware (socket head cap screws, DIN 912, and hex nuts, DIN 934)
# ---------------------------------------------------------------------------
M3_CLEAR_D = 3.4           # clearance hole (side plates, shelf flanges)
M3_CLOSE_D = 3.3           # close-fit hole (wheel clamp)
M3_HEAD_D = 5.5            # cap-screw head diameter
M3_HEAD_H = 3.0            # cap-screw head height
M3_NUT_AF = 5.5            # nut, across flats
M3_NUT_H = 2.4             # nut thickness
NUT_POCKET_AF = 5.8        # printed hex pocket / nut slot width
NUT_POCKET_DEPTH = 2.6     # hex pocket depth in the shelf flanges

# ---------------------------------------------------------------------------
# NEMA 17 stepper (bought part)
# ---------------------------------------------------------------------------
MOTOR_FACE = 42.3          # square face size
MOTOR_LENGTH = 40.0        # body length; 48 also fits (see README)
MOTOR_HOLE_SPACING = 31.0  # M3 tapped holes on a 31 mm square
MOTOR_THREAD_DEPTH = 4.5   # usable depth of the tapped holes
MOTOR_BOSS_D = 22.0        # centring boss
MOTOR_BOSS_H = 2.0
MOTOR_BOSS_HOLE_D = 23.0   # through hole in the side plate for the boss
SHAFT_D = 5.0
SHAFT_ACROSS_FLAT = 4.5    # D shaft: round side to flat
SHAFT_LENGTH = 24.0        # protrusion from the motor face
SHAFT_FLAT_LENGTH = 20.0   # length of the D flat, measured from the tip
MOTOR_SCREW_LENGTH = 8.0   # M3x8 through the plate into the motor

# ---------------------------------------------------------------------------
# Side plates (print 2, identical).  Lie in the Y-Z plane.
# ---------------------------------------------------------------------------
INNER_WIDTH = 100.0        # distance between the plates' inner faces
PLATE_T = 5.0              # plate thickness
PLATE_W = 64.0             # extent in Y (centred on the axle); the bottom end
                           # is a half circle of this diameter about the axle
PLATE_Z_MAX = 133.0        # top edge
PLATE_CORNER_R = 6.0       # top corners
PLATE_RIB_H = 4.0          # ribs on the outer face: height above the plate
PLATE_RIB_W = 4.0          # ...width of the rib around the edge
PLATE_RUNG_W = 3.0         # ...width of the ribs around and beside the windows
WINDOW_W = 28.0            # lightening windows between the shelf levels (Y)
WINDOW_R = 6.0             # their corner radius
WINDOW_MARGIN = 5.0        # solid plate kept above/below a shelf flange

# ---------------------------------------------------------------------------
# Shelves (trays with a flange at each X end)
# ---------------------------------------------------------------------------
SHELF_GAP_TOTAL = 0.4      # total X clearance between a shelf and the plates
SHELF_T = 3.0              # tray plate thickness
SHELF_DEPTH = 64.0         # extent in Y
FLANGE_T = 5.0             # flange thickness in X
FLANGE_H = 14.0            # flange height including the tray plate
SHELF_WALL_T = 3.0         # front and back walls: thickness
SHELF_WALL_MIN = 5.0       # ...height in the middle; they rise to FLANGE_H at the flanges
SHELF_HOLE_Y = 22.0        # flange screw holes at y = +/- this
SHELF_HOLE_Z = 7.0         # ...this far above the tray's bottom face
SHELF_SCREW_LENGTH = 10.0  # M3x10: plate + flange wall + nut

SHELF_ELEC_Z = 30.0        # electronics shelf: Z of the tray's bottom face
SHELF_BATT_Z = 73.0        # battery shelf: Z of the tray's bottom face
                           # (brief said 85; lowered so the battery clears
                           # the rocker switch and jack under the top shelf)
# The top shelf hangs upside down with its plate flush with PLATE_Z_MAX.

# Electronics shelf
PCB_L = 70.0               # perfboard, X
PCB_W = 50.0               # perfboard, Y
PCB_T = 1.6
FAB_PCB_L = 74.0           # the circuit board made to order (pcb.py), X: larger than the perfboard so that
FAB_PCB_W = 54.0           # ...its mounting holes, on the same pattern, have board around them, Y
FAB_PCB_CORNER_R = 4.0     # corner radius, about the mounting hole
PCB_HOLE_DX = 66.0         # mounting hole pattern, X
PCB_HOLE_DY = 46.0         # mounting hole pattern, Y
PCB_SLOT_L = 7.0           # shelf slots: overall length (along X)
PCB_SLOT_W = 3.2           # shelf slots: width
PCB_SCREW_LENGTH = 16.0    # M3x16: PCB + post + shelf + nut
PCB_POST_W = 7.0           # posts printed onto the shelf, the slots run through them: width
PCB_POST_H = 6.0           # ...and height above the tray: room for the solder side
CABLE_CUT_L = 22.0         # cable cut-outs: long side
CABLE_CUT_D = 10.0         # cable cut-outs: short side
CABLE_CUT_R = 2.5          # corner radius

# Battery shelf
BATT_L = 75.0              # battery pack, X
BATT_W = 35.0              # battery pack, Y
BATT_H = 26.0              # battery pack, Z
STRAP_W = 20.0             # velcro strap width
STRAP_SLOT_L = 22.0        # strap slot length (X)
STRAP_SLOT_W = 3.5         # strap slot width (Y)
STRAP_X = 20.0             # slots at x = +/- this
STRAP_Y = 25.0             # slots at y = +/- this

# Top shelf
SWITCH_CUT_L = 19.2        # KCD1 rocker switch cut-out (X)
SWITCH_CUT_W = 13.0        # KCD1 rocker switch cut-out (Y)
SWITCH_X = -22.0           # cut-out centre (robot X)
SWITCH_DEPTH = 22.0        # switch body + terminals below the panel face
JACK_HOLE_D = 12.2         # panel DC jack / voltmeter hole
JACK_X = 24.0              # hole centre (robot X)
JACK_DEPTH = 22.0          # jack body + lugs below the panel face
# LED strip (bought: WS2812B type, 60 LEDs per metre).  It lies in a channel in
# the top face of the top shelf, below the surface; its three wires drop
# through a slot at its input end, in the top shelf and in the battery shelf.
STRIP_LEDS = 5             # as STRIP_LEDS in firmware/src/config.h
STRIP_PITCH = 1000.0 / 60  # from one LED to the next
STRIP_W = 10.0             # tape width
STRIP_H = 1.9              # tape with its LEDs (a bare strip; coated ones are taller)
STRIP_Y = 22.0             # tape centre line (robot Y): along the front edge
STRIP_CHANNEL_W = 10.8     # channel width
STRIP_RECESS = 2.4         # channel depth
STRIP_FLOOR = 1.4          # shelf left under the channel; a rib on the underside carries it
STRIP_RIB_MARGIN = 2.0     # that rib reaches this far past the channel towards the switch
STRIP_SLOT_L = 4.0         # wire slot (X)
STRIP_SLOT_W = 8.0         # wire slot (Y)
STRIP_SLOT_GAP = 0.6       # shelf left between the slot and the flange
# What each light shows, cut into the top face beside it: left motor, remote,
# state, battery, right motor.  Capitals and digits (lettering.py); () for none.
# The grooves are sunk, not raised: that face lies on the print bed.
STRIP_LABELS = ("ML", "RC", "ST", "BAT", "MR")
STRIP_LABEL_H = 5.0        # letter height
STRIP_LABEL_STROKE = 0.9   # groove width
STRIP_LABEL_DEPTH = 0.6    # groove depth
STRIP_LABEL_LAND = 0.8     # shelf left between the grooves of two letters
STRIP_LABEL_Y = 12.0       # centre line (robot Y): between the strip and the switch

# ---------------------------------------------------------------------------
# Wheel + tyre
# ---------------------------------------------------------------------------
TIRE_OD = 90.0             # rolling diameter
TIRE_WALL = 3.0            # nominal tyre wall -> rim seat = TIRE_OD - 2*wall
TIRE_STRETCH = 0.6         # tyre ID is this much smaller than the rim seat
RIM_W = 22.0               # rim width
RIM_WALL = 2.5             # rim wall thickness under the seat
LIP_H = 1.0                # tyre-retaining lip height (radial)
LIP_W = 1.2                # lip width (axial); tyre width = RIM_W - 2*LIP_W
SPOKE_COUNT = 6
SPOKE_T = 4.0
HUB_OD = 24.0
HUB_BOSS = 9.0             # hub length exposed on the inboard side of the rim
BORE_D = 5.2               # D bore: diameter
BORE_FLAT = 2.2            # D bore: flat distance from the axis
CLAMP_FROM_END = 4.5       # clamp screw axis, measured from the inboard end
CLAMP_SLOT_T = 2.7         # nut slot thickness (radial)
CLAMP_SLOT_R = 4.8         # nut slot inner face, distance from the axis
CLAMP_SEAT_R = 10.5        # spot face for the screw head, distance from axis
CLAMP_SEAT_D = 6.5         # spot face width
CLAMP_SCREW_LENGTH = 10.0  # M3x10
WHEEL_STANDOFF = 4.5       # gap: plate outer face -> inboard end of the hub
TREAD_COUNT = 36
TREAD_W = 2.0
TREAD_DEPTH = 0.8
TIRE_CHAMFER = 0.8

# ---------------------------------------------------------------------------
# Printer
# ---------------------------------------------------------------------------
BED = 180.0                # smallest supported bed (square)


def _apply_overrides(ns):
    """BOT_PARAMS="NAME=value NAME2=value" overrides the numbers above."""
    for item in os.environ.get("BOT_PARAMS", "").replace(",", " ").split():
        name, _, value = item.partition("=")
        if name not in ns or name.startswith("_"):
            raise SystemExit(f"BOT_PARAMS: unknown parameter {name!r}")
        ns[name] = type(ns[name])(float(value))


_apply_overrides(globals())

# ---------------------------------------------------------------------------
# Derived values - do not edit, change the inputs above instead
# ---------------------------------------------------------------------------
PLATE_Z_MIN = -PLATE_W / 2                      # -32 bottom of the round end
PLATE_INNER_X = INNER_WIDTH / 2                 # 50
PLATE_OUTER_X = PLATE_INNER_X + PLATE_T         # 55
SHELF_L = INNER_WIDTH - SHELF_GAP_TOTAL         # 99.6
SHELF_TOP_HOLE_Z = PLATE_Z_MAX - SHELF_HOLE_Z   # 126
SHELF_HOLE_LEVELS = (                           # side-plate hole heights
    SHELF_ELEC_Z + SHELF_HOLE_Z,                # 37
    SHELF_BATT_Z + SHELF_HOLE_Z,                # 80
    SHELF_TOP_HOLE_Z,                           # 126
)
RIM_SEAT_D = TIRE_OD - 2 * TIRE_WALL            # 84
TIRE_ID = RIM_SEAT_D - TIRE_STRETCH             # 83.4
TIRE_W = RIM_W - 2 * LIP_W                      # 19.6
HUB_L = HUB_BOSS + RIM_W                        # 31
WHEEL_HUB_END_X = PLATE_OUTER_X + WHEEL_STANDOFF  # 59.5 inboard end of hub
WHEEL_OUTER_X = WHEEL_HUB_END_X + HUB_L         # 90.5 outboard wheel face
SHAFT_TIP_X = PLATE_INNER_X + SHAFT_LENGTH      # 74
SHAFT_ENGAGEMENT = SHAFT_TIP_X - WHEEL_HUB_END_X  # 14.5 shaft inside the hub
STRIP_SLOT_X = -(SHELF_L / 2 - FLANGE_T - STRIP_SLOT_GAP - STRIP_SLOT_L / 2)  # -42.2 slot centre
STRIP_X = STRIP_SLOT_X + STRIP_SLOT_L / 2 + STRIP_LEDS * STRIP_PITCH / 2   # 1.5 tape centre: it starts at the slot
PCB_Z = SHELF_ELEC_Z + SHELF_T + PCB_POST_H      # 39 underside of the perfboard
BATT_Z = SHELF_BATT_Z + SHELF_T                 # 76 underside of the battery
GROUND_Z = -TIRE_OD / 2                         # -45
