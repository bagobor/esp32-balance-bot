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
ESP_USB_OVERHANG = 3.6                  # board edge beyond the last pin, USB end (approximate)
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

# Battery wires, soldered straight to the board.  Column 3 stays empty next to
# the + pads: a solder bridge from there would put the battery on a logic pin.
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
