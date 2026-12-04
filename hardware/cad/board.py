"""Where everything sits on the 50 x 70 mm perfboard.

One description, used by the stand-in solid in the assembly
(vitamins.perfboard) and by the board picture and the wiring diagrams
(diagrams.py), so they cannot drift apart.

Holes are named (column, row).  Seen from above with the robot's front at the
top, column 1 is at the left (the robot's left, -X) and row 1 at the bottom
(the rear, -Y).  A 50 x 70 board has 24 x 18 holes on a 2.54 mm grid.
"""
PITCH = 2.54
COLS, ROWS = 24, 18


def x(col):
    return (col - (COLS + 1) / 2) * PITCH


def y(row):
    return (row - (ROWS + 1) / 2) * PITCH


# ESP32-S3-DevKitC-1 on two 22-pin sockets, USB sockets to the left, antenna
# to the right.  Pin 1 of both headers is at the antenna end.
ESP_J1 = ["3V3", "3V3", "RST", "4", "5", "6", "7", "15", "16", "17", "18", "8", "3", "46", "9", "10",
          "11", "12", "13", "14", "5V", "GND"]
ESP_J3 = ["GND", "TX", "RX", "1", "2", "42", "41", "40", "39", "38", "37", "36", "35", "0", "45", "48",
          "47", "21", "20", "19", "GND", "GND"]
ESP_J1_ROW, ESP_J3_ROW = 10, 1          # J1 towards the drivers
ESP_COLS = (2, 23)
ESP_LENGTH, ESP_WIDTH = 62.74, 25.4
ESP_USB_OVERHANG = 8.0                  # board edge beyond the last pin, USB end (Espressif's dimension drawing, v1.1)
ESP_MODULE = (25.5, 18.0)               # the radio module on it: along, across
ESP_ANTENNA_OVERHANG = 6.3              # how far its antenna reaches beyond the other end of the board (scaled from that drawing)
ESP_USB_OFFSET = 6.7                    # each USB socket from the board's centre line


def esp_hole(name):
    """(column, row) of the devkit pin with this label, e.g. "15" or "5V"."""
    for pins, row in ((ESP_J1, ESP_J1_ROW), (ESP_J3, ESP_J3_ROW)):
        if name in pins:
            return ESP_COLS[1] - pins.index(name), row
    raise KeyError(name)


def esp_body():
    """(x0, x1, y0, y1) of the devkit's own board."""
    x0 = x(ESP_COLS[0]) - ESP_USB_OVERHANG
    yc = (y(ESP_J1_ROW) + y(ESP_J3_ROW)) / 2
    return x0, x0 + ESP_LENGTH, yc - ESP_WIDTH / 2, yc + ESP_WIDTH / 2


def esp_antenna():
    """(x0, x1, y0, y1) of the part of the radio module that hangs over the
    end of the devkit's board: its antenna.  Nothing may stand beside it at
    its height, and metal near it costs range."""
    _x0, x1, y0, y1 = esp_body()
    yc = (y0 + y1) / 2
    return x1, x1 + ESP_ANTENNA_OVERHANG, yc - ESP_MODULE[1] / 2, yc + ESP_MODULE[1] / 2


# Stepper driver carriers (A4988 pin names; see docs/wiring.md for the others)
# on two 8-pin sockets each, ENABLE / VMOT end to the left.
DRIVER_SIGNAL = ["EN", "MS1", "MS2", "MS3", "RST", "SLP", "STEP", "DIR"]
DRIVER_POWER = ["VMOT", "GND", "2B", "2A", "1A", "1B", "VDD", "GND"]
DRIVER_SIGNAL_ROW, DRIVER_POWER_ROW = 12, 17
DRIVER_COL = {"left": 4, "right": 15}   # first column of each
DRIVER_SIZE = (20.32, 15.24)
MOTOR_ROW = 18                          # 4-pin headers right in front of 2B 2A 1A 1B


def driver_hole(side, name, which=0):
    """(column, row); `which` picks between the two GND pins."""
    for pins, row in ((DRIVER_SIGNAL, DRIVER_SIGNAL_ROW), (DRIVER_POWER, DRIVER_POWER_ROW)):
        found = [i for i, pin in enumerate(pins) if pin == name]
        if found:
            return DRIVER_COL[side] + found[which], row
    raise KeyError(name)


def driver_body(side):
    xc = (x(DRIVER_COL[side]) + x(DRIVER_COL[side] + 7)) / 2
    yc = (y(DRIVER_SIGNAL_ROW) + y(DRIVER_POWER_ROW)) / 2
    return (xc - DRIVER_SIZE[0] / 2, xc + DRIVER_SIZE[0] / 2, yc - DRIVER_SIZE[1] / 2, yc + DRIVER_SIZE[1] / 2)


def motor_cols(side):
    return [DRIVER_COL[side] + i for i in (2, 3, 4, 5)]


# MPU6050 board (GY-521) on its pin header, under the devkit.
IMU_PINS = ["VCC", "GND", "SCL", "SDA", "XDA", "XCL", "AD0", "INT"]
IMU_COL, IMU_ROW = 12, 8
IMU_SIZE = (21.0, 16.0)


def imu_hole(name):
    return IMU_COL + IMU_PINS.index(name), IMU_ROW


def imu_body():
    xc = (x(IMU_COL) + x(IMU_COL + 7)) / 2
    y1 = y(IMU_ROW) + 1.3
    return xc - IMU_SIZE[0] / 2, xc + IMU_SIZE[0] / 2, y1 - IMU_SIZE[1], y1


# 5 V step-down module (MP1584 type, 22 x 17), under the devkit, input to the left.
CONVERTER = (-26.5, -4.5, -18.7, -1.7)          # x0, x1, y0, y1
CONVERTER_PADS = {                               # its solder pads, mm
    "IN+": (-24.5, -3.7), "IN-": (-24.5, -16.7), "OUT+": (-6.5, -3.7), "OUT-": (-6.5, -16.7),
}

# Header for the LED strip, in the gap between the drivers.
STRIP_COL, STRIP_ROWS, STRIP_PINS = 13, (12, 13, 14), ["5V", "DIN", "GND"]

# Battery wires, soldered straight to the board.  Next to the + pads, column 3
# holds only R3's second leg (the battery reading): a solder bridge from
# there would put the battery on a logic pin.
BATTERY_PLUS = [(1, 12), (2, 12), (2, 13), (1, 13)]
BATTERY_MINUS = [(1, 14), (2, 14)]

# Small parts: reference, value, what it is for, the two holes it goes in,
# and how it is fitted ("flat", "upright" or "can" = electrolytic capacitor,
# first hole = plus).
SMALL = [
    ("C1", "100 µF 25 V", "left driver's motor supply", (2, 16), (2, 15), "can"),
    ("C2", "100 µF 25 V", "right driver's motor supply", (13, 17), (13, 16), "can"),
    ("D1", "1N5819", "5 V from the converter (stripe to the left)", (4, 11), (8, 11), "flat"),
    ("R1", "4.7 kΩ", "keeps the drivers off until the ESP32 runs", (17, 11), (21, 11), "flat"),
    ("R2", "330 Ω", "LED strip data", (10, 11), (14, 11), "flat"),
    ("R3", "100 kΩ", "battery voltage, top of the divider", (2, 13), (3, 13), "upright"),
    ("R4", "22 kΩ", "battery voltage, bottom of the divider", (20, 2), (23, 2), "flat"),
    ("C3", "100 nF", "steadies the battery reading", (20, 3), (23, 3), "flat"),
]
CAN_D, CAN_H = 6.3, 11.5                         # 100 µF 25 V electrolytic

# Holes over the printed posts: keep them empty.
KEEP_OUT = [(c, r) for c in (1, 2, 23, 24) for r in (18,)] + [(1, 1), (24, 1), (1, 17), (24, 17)]


def occupied():
    """Every hole something is soldered into, as {(col, row): label}.  Raises
    if two things want the same hole or one is over a post."""
    holes = {}

    def take(hole, label):
        if hole in holes or hole in KEEP_OUT or not (1 <= hole[0] <= COLS and 1 <= hole[1] <= ROWS):
            raise ValueError(f"hole {hole} for {label}: taken by {holes.get(hole, 'a post or the edge')}")
        holes[hole] = label

    for pins, row, tag in ((ESP_J1, ESP_J1_ROW, "J1"), (ESP_J3, ESP_J3_ROW, "J3")):
        for i, pin in enumerate(pins):
            take((ESP_COLS[1] - i, row), f"ESP32 {tag} {pin}")
    for side in DRIVER_COL:
        for pins, row in ((DRIVER_SIGNAL, DRIVER_SIGNAL_ROW), (DRIVER_POWER, DRIVER_POWER_ROW)):
            for i, pin in enumerate(pins):
                take((DRIVER_COL[side] + i, row), f"{side} driver {pin}")
        for col, pin in zip(motor_cols(side), DRIVER_POWER[2:6]):
            take((col, MOTOR_ROW), f"{side} motor {pin}")
    for i, pin in enumerate(IMU_PINS):
        take((IMU_COL + i, IMU_ROW), f"IMU {pin}")
    for row, pin in zip(STRIP_ROWS, STRIP_PINS):
        take((STRIP_COL, row), f"strip {pin}")
    for hole in BATTERY_PLUS:
        take(hole, "battery +")
    for hole in BATTERY_MINUS:
        take(hole, "battery -")
    for ref, _value, _use, a, b, _fit in SMALL:
        if ref == "R3":                 # its first leg shares the battery + pads
            take(b, ref)
            continue
        take(a, ref)
        take(b, ref)
    return holes


# -- Only on the circuit board made to order --------------------------------------
# The KiCad board (hardware/kicad) was first drawn from these numbers; KiCad is
# its source now, and these stay as the record of where its parts are.
# There the battery lead and the two wires of the switch are screwed into a
# four-way terminal block on the right edge, and a car blade fuse stands in a
# holder behind it, beside the devkit's antenna end:
#
#     battery + -> fuse -> switch -> motor supply (vbat)        battery - -> ground
#
# Neither part is on the 2.54 mm grid, so these are millimetres from the
# board's centre.  The perfboard above keeps its soldered wires.
TERMINAL_PITCH = 3.5                            # Phoenix Contact PT 1,5/ 4-3,5-H
TERMINAL_X, TERMINAL_Y = -33.655, 7.0           # its first pin, the rearmost
TERMINAL_WIRES = -1                             # the wires go in from the left (-1) or the right (+1)
TERMINAL_PINS = ["BAT+", "SW1", "SW2", "BAT-"]  # rear to front; the switch goes between SW1 and SW2.  In this order
                                                # no track has to cross another one at the block
TERMINAL_BACK, TERMINAL_FRONT, TERMINAL_END, TERMINAL_H = 3.1, 4.5, 1.75, 9.15     # body around the pins; wire side = front

# In the front right corner: at the rear the fuse would stand in the devkit's antenna, see esp_antenna()
FUSE_X, FUSE_Y = 37.1, 9.6                      # centre of the holder, Keystone 3557-2; the fuse stands along Y
FUSE_PIN_DX, FUSE_PIN_DY = 3.4, 13.5            # its four pins: two per blade, 3.4 apart; the blades 13.5 apart
FUSE_HOLDER = (6.8, 19.8, 7.4)                  # the holder: across, along, height above the board
FUSE_BODY = (5.1, 19.1, 12.2)                   # the fuse's plastic body, which stays above the holder (ATO, about)
FUSE_RATING = "5A"
FUSE_ENDS = [("F1a", "F1b"), ("F1c", "F1d")]    # the two pins of each blade are one piece of metal; a, b = battery side

POWER_PADS = {name: (TERMINAL_X, TERMINAL_Y + n * TERMINAL_PITCH) for n, name in enumerate(TERMINAL_PINS)}
POWER_PADS.update({name: (FUSE_X + sx * FUSE_PIN_DX / 2, FUSE_Y + sy * FUSE_PIN_DY / 2)
                   for (sy, pair) in zip((1, -1), FUSE_ENDS) for sx, name in zip((-1, 1), pair)})
POWER_NAMES = {"SW1": "switch, from the fuse", "SW2": "switch, to the motor supply", "BAT+": "battery +",
               "BAT-": "battery -", "F1a": "fuse, battery side", "F1b": "fuse, battery side",
               "F1c": "fuse, switch side", "F1d": "fuse, switch side"}


# The resistors, the small capacitor and the diode are surface-mount parts on
# that board, on its top side, so that a machine can place them: no holes, two
# pads each.  Size 0805 and larger, which a soldering iron still manages.  The
# two electrolytic capacitors keep their leads and their holes of SMALL, and
# the perfboard keeps all its parts with wire leads.
FOOTPRINT = {       # the two pads' centres apart; a pad along that line and across it; the body along, across, high
    "0805": (1.905, 1.2, 1.4, 2.0, 1.25, 0.5),
    "SOD-123": (3.175, 1.1, 1.2, 2.7, 1.6, 1.1),
}
# Footprint, centre (mm from the board's centre) and how far the part is
# turned, anticlockwise seen from above.  At 0 its first end (the first hole of
# SMALL: the diode's stripe) is on the left.  The pads are all on the routing
# routing grid the board was first drawn on.
SMD = {
    "D1": ("SOD-123", (-20.0025, 3.81), 0),
    "R1": ("0805", (16.8275, 3.81), 0),
    "R2": ("0805", (4.1275, 3.81), 0),                      # right of the strip header: its 5 V pin leaves to the left
    "R3": ("0805", (-25.0825, 8.89), 0),
    "R4": ("0805", (22.5425, -19.05), 0),
    "C3": ("0805", (22.5425, -16.51), 0),
}


SMD_HOLES = {hole: ref for ref, _value, _use, a, b, _fit in SMALL if ref in SMD for hole in (a, b)}    # see place()


def smd_pads(ref):
    """The centres of a surface-mount part's two pads, first end first, and
    the size of each pad along x and along y."""
    footprint, (cx, cy), turn = SMD[ref]
    apart, along, across = FOOTPRINT[footprint][:3]
    dx, dy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[turn]
    a = (round(cx - dx * apart / 2, 4), round(cy - dy * apart / 2, 4))
    b = (round(cx + dx * apart / 2, 4), round(cy + dy * apart / 2, 4))
    return a, b, ((along, across) if dy == 0 else (across, along))


def smd_body(ref):
    """(x0, x1, y0, y1) of a surface-mount part's body, and its height."""
    footprint, (cx, cy), turn = SMD[ref]
    along, across, high = FOOTPRINT[footprint][3:]
    w, h = (along, across) if turn in (0, 180) else (across, along)
    return (cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2), high


def _small(ref):
    return next((a, b) for r, _value, _use, a, b, _fit in SMALL if r == ref)


def place(point):
    """Where a wire's end is on that board, mm from its centre: a pad's name,
    or a hole, which for a surface-mount part means the pad of that end."""
    if isinstance(point, str):
        if point in CONVERTER_PADS:
            return CONVERTER_PADS[point]
        return SWITCH_PADS[point] if point in SWITCH_PADS else POWER_PADS[point]
    if point in SMD_HOLES:
        ref = SMD_HOLES[point]
        return smd_pads(ref)[0 if point == _small(ref)[0] else 1]
    return x(point[0]), y(point[1])


# Each driver's step-size pins and its RESET-SLEEP link go through a four-way
# DIP switch on that board, which stands under the driver's own board between
# its two socket strips: way 1 to 3 join the first to the third step-size pin
# to 3.3 V, way 4 joins RESET to SLEEP.  docs/wiring.md says which ways each
# kind of driver wants closed.  A surface-mount switch (gull-wing leads, 2.54 mm
# apart), which the assembler's machine places with the resistors: way n joins
# its pin n, in the row beside the driver's signal pins and right above the pin
# it serves (in front of it on the board), to its pin 9 - n in the other row.
# Made for the YE DSIC04LSGET (6.0 mm body, leads 9.3 +- 0.5 mm across) and the
# E-Switch KAE04TGGT (6.3 mm body, leads 9.8 +- 0.3 mm across), whose feet both
# lie on these pads.
SWITCH_WAYS = ["M1", "M2", "M3", "RS"]          # as the board calls them
SWITCH_PINS = ["MS1", "MS2", "MS3", "RST"]      # the driver pin each way's first pin is joined to
SWITCH_COL = 1                                  # its first way, counted from the driver's first column: under MS1
SWITCH_PAD = (1.3, 1.1)                         # a pad along its rows and across them: short, so that the
                                                # driver's pins beside it keep 0.555 mm of board (0.455 mm of
                                                # solder mask) from it, enough that solder from a pin soldered
                                                # by hand stays off it.  Its outer end is 5.0 mm from the
                                                # switch's middle, past the tips of both switches' leads
SWITCH_PAD_AT = 1.75 * PITCH                    # a pad's centre from the switch's middle: 4.445 mm, on the
                                                # routing grid
SWITCH_BODY = (11.2, 9.8, 4.2)                  # the largest it may be: along its rows, over its leads across
                                                # them, height with the slides
SWITCH_PLASTIC = 6.3                            # its plastic across the rows, without the leads
SWITCH_REF = {"left": "S1", "right": "S2"}       # SW1 and SW2 are the terminals of the power switch
SOCKET_H, PLUG_H = 8.5, 2.5                     # a socket strip, and the plastic of the pin header that plugs
                                                # into it: the driver's board is that far up


def switch_centre(side):
    """The middle of the switch under that driver."""
    first = DRIVER_COL[side] + SWITCH_COL
    return x(first + 1.5), (y(DRIVER_SIGNAL_ROW) + y(DRIVER_POWER_ROW)) / 2


def _switch_pads():
    out = {}
    for side, ref in SWITCH_REF.items():
        cx, cy = switch_centre(side)
        for n in range(len(SWITCH_WAYS)):
            px = round(x(DRIVER_COL[side] + SWITCH_COL + n), 4)
            out[f"{ref} pin {n + 1}"] = (px, round(cy - SWITCH_PAD_AT, 4))
            out[f"{ref} pin {2 * len(SWITCH_WAYS) - n}"] = (px, round(cy + SWITCH_PAD_AT, 4))
    return out


SWITCH_PADS = _switch_pads()                    # {"S1 pin 1": (x, y)}: place() knows them by these names


def switch_pads(side):
    """[(way, its pin joined to the driver's pin, its pin in the other row)],
    as names that place() turns into positions."""
    ref, n = SWITCH_REF[side], len(SWITCH_WAYS)
    return [(way, f"{ref} pin {k + 1}", f"{ref} pin {2 * n - k}") for k, way in enumerate(SWITCH_WAYS)]


def switch_pins(side):
    """The positions of its eight pads in the order of its pin numbers."""
    ref = SWITCH_REF[side]
    return [SWITCH_PADS[f"{ref} pin {k}"] for k in range(1, 2 * len(SWITCH_WAYS) + 1)]


def switch_body(side, across=None):
    """(x0, x1, y0, y1) of the largest DIP switch that fits there, over its
    leads, or `across` wide."""
    cx, cy = switch_centre(side)
    half = (SWITCH_BODY[1] if across is None else across) / 2
    return cx - SWITCH_BODY[0] / 2, cx + SWITCH_BODY[0] / 2, cy - half, cy + half


def terminal_body():
    """(x0, x1, y0, y1) of the terminal block; the wires go in at terminal_face()."""
    ys = [POWER_PADS[name][1] for name in TERMINAL_PINS]
    xs = sorted((TERMINAL_X - TERMINAL_WIRES * TERMINAL_BACK, terminal_face()))
    return xs[0], xs[1], min(ys) - TERMINAL_END, max(ys) + TERMINAL_END


def terminal_face(inside=0.0):
    """x of the face of the terminal block the wires go into, or of a plane `inside` mm behind it."""
    return TERMINAL_X + TERMINAL_WIRES * (TERMINAL_FRONT - inside)


def fuse_holder_body():
    """(x0, x1, y0, y1) of the fuse holder."""
    return (FUSE_X - FUSE_HOLDER[0] / 2, FUSE_X + FUSE_HOLDER[0] / 2,
            FUSE_Y - FUSE_HOLDER[1] / 2, FUSE_Y + FUSE_HOLDER[1] / 2)


def fuse_body():
    """(x0, x1, y0, y1) of the fuse standing in it."""
    return FUSE_X - FUSE_BODY[0] / 2, FUSE_X + FUSE_BODY[0] / 2, FUSE_Y - FUSE_BODY[1] / 2, FUSE_Y + FUSE_BODY[1] / 2


def power_links():
    """The battery's way on that board, in place of the wires links() runs
    from the battery holes: (net, where a track may start, where it ends,
    what it carries), in the order they are laid.  A point is a hole or the
    name of a pad in POWER_PADS or CONVERTER_PADS, see place(); "motor" is the full motor
    current, "power" the converter's input, "logic" a signal."""
    d = driver_hole
    part = {ref: (a, b) for ref, _value, _use, a, b, _fit in SMALL}
    (c1p, c1m), (c2p, c2m) = part["C1"], part["C2"]
    vl, vr, gl, gr = d("left", "VMOT"), d("right", "VMOT"), d("left", "GND"), d("right", "GND")
    return [
        ("bat", ["BAT+"], list(FUSE_ENDS[0]), "motor"),
        ("fused", list(FUSE_ENDS[1]), ["SW1"], "motor"),
        # to C1 first and on from its leads: a track to the driver that passed C1 would
        # touch its pads, and the track to C1 after it would lay that copper twice
        ("vbat", ["SW2"], [c1p], "motor"),
        ("gnd", ["BAT-"], [c1m], "motor"),
        ("vbat", [c1p], [vl], "motor"),
        ("gnd", [c1m], [gl], "motor"),
        ("gnd", [gl, c1m], [gr], "motor"),
        ("vbat", [vl, c1p], [vr], "motor"),
        ("vbat", [vr], [c2p], "motor"),
        ("gnd", [gr], [c2m], "motor"),
        # R3 first and as wide as the converter's track, which may then start from it:
        # two tracks of their own from C1 would close a ring around its other lead
        ("vbat", [c1p], [part["R3"][0]], "power"),
        ("vbat", [c1p, vl, part["R3"][0]], ["IN+"], "power"),
        ("gnd", [c1m, gl, "BAT-"], ["IN-"], "power"),
    ]


# One ground: the motors' return meets the logic's at the converter, where the two were joined
# already (its IN- and OUT- are common).  Laid after every other track, and the fill joins them more.
GROUND_JOIN = ("gnd", ["IN-"], ["OUT-"], "power")


def on_perfboard_only(points):
    """True for a wire of links() that starts at the perfboard's battery
    holes: power_links() replaces those on the circuit board."""
    return any(point in BATTERY_PLUS or point in BATTERY_MINUS for point in points)


# The nets, and the colour key the pictures use for them.
NETS = {
    "vbat": "battery +, after fuse and switch",
    "gnd": "ground",
    "5v": "5 V",
    "3v3": "3.3 V",
    "en": "driver enable",
    "step": "step",
    "dir": "direction",
    "i2c": "sensor (I2C)",
    "data": "LED strip data",
    "sense": "battery reading",
    "link": "short link",
}


def links():
    """The wires on the solder side, as (net, [points]).  A point is a hole or
    the name of a converter pad.  Raises if an end is on an unused hole."""
    e, d, i = esp_hole, driver_hole, imu_hole
    part = {ref: (a, b) for ref, _value, _use, a, b, _fit in SMALL}
    strip = dict(zip(STRIP_PINS, [(STRIP_COL, row) for row in STRIP_ROWS]))
    plus, minus = BATTERY_PLUS, BATTERY_MINUS
    j3_gnd = (ESP_COLS[1], ESP_J3_ROW)
    out = [
        # motor supply and its return: one wire per driver, straight from the battery pads
        ("vbat", plus),
        ("vbat", [plus[1], part["C1"][0], d("left", "VMOT")]),
        ("vbat", [plus[2], part["C2"][0], d("right", "VMOT")]),
        ("vbat", [plus[3], "IN+"]),
        ("gnd", [minus[0], minus[1]]),
        ("gnd", [minus[1], part["C1"][1], d("left", "GND")]),
        ("gnd", [minus[1], part["C2"][1], d("right", "GND")]),
        ("gnd", [minus[0], "IN-"]),
        # logic ground, from the converter's output side
        ("gnd", ["OUT-", e("GND")]),
        ("gnd", ["OUT-", i("GND"), strip["GND"], d("left", "GND", 1)]),
        ("gnd", [strip["GND"], d("right", "GND", 1)]),
        ("gnd", [j3_gnd, part["R4"][1], part["C3"][1]]),
        # 5 V: converter, diode, then the ESP32 board and the strip
        ("5v", ["OUT+", part["D1"][1]]),
        ("5v", [e("5V"), part["D1"][0], strip["5V"]]),
        # 3.3 V from the ESP32 board
        ("3v3", [(ESP_COLS[1], ESP_J1_ROW), (ESP_COLS[1] - 1, ESP_J1_ROW), part["R1"][1], d("right", "VDD")]),
        ("3v3", [part["R1"][1], d("right", "MS3"), d("right", "MS2"), d("right", "MS1")]),
        ("3v3", [d("right", "MS1"), i("VCC")]),
        ("3v3", [i("VCC"), d("left", "MS3"), d("left", "MS2"), d("left", "MS1")]),
        ("3v3", [d("left", "MS3"), d("left", "VDD")]),
        # signals
        ("en", [part["R1"][0], e("15"), d("right", "EN"), d("left", "EN")]),
        ("step", [e("4"), d("left", "STEP")]),
        ("dir", [e("5"), d("left", "DIR")]),
        ("step", [e("6"), d("right", "STEP")]),
        ("dir", [e("7"), d("right", "DIR")]),
        ("i2c", [e("8"), i("SDA")]),
        ("i2c", [e("9"), i("SCL")]),
        ("data", [e("16"), part["R2"][1]]),
        ("data", [part["R2"][0], strip["DIN"]]),
        ("sense", [part["R3"][1], part["C3"][0], part["R4"][0], e("1")]),
    ]
    for side in DRIVER_COL:
        out.append(("link", [d(side, "RST"), d(side, "SLP")]))
        out += [("link", [(col, DRIVER_POWER_ROW), (col, MOTOR_ROW)]) for col in motor_cols(side)]
    used = occupied()
    for net, points in out:
        for point in points:
            if point not in used and point not in CONVERTER_PADS and point not in plus:
                raise ValueError(f"{net} wire ends on {point}, where nothing is soldered")
    return out


def name(point):
    """What a wire's end is called in the wire list."""
    if isinstance(point, str):
        return f"converter {point}".replace("-", "\u2212")
    for ref, _value, _use, a, b, fit in SMALL:
        if point in (a, b) and not (ref == "R3" and point == a):
            first = point == a
            if fit == "can":
                return f"{ref} {'+' if first else chr(0x2212)}"
            if ref.startswith("D"):
                return f"{ref}, {'striped' if first else 'plain'} end"
            if fit == "upright":
                return ref
            return f"{ref}, {'left' if first else 'right'} leg"
    if point in BATTERY_PLUS:
        return "battery +"
    label = occupied()[point]
    for old, new in (("ESP32 J1 ", "ESP32 "), ("ESP32 J3 ", "ESP32 "), ("battery -", "battery \u2212"),
                     ("strip ", "LED strip header ")):
        label = label.replace(old, new)
    tag, _, pin = label.partition(" ")
    return f"{tag} GPIO {pin}" if tag == "ESP32" and pin.isdigit() else label
