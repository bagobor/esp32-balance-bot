"""The drawn pictures for the wiring and firmware guides.

    wiring_power.png     where the battery's power goes
    wiring_signals.png   which pin of the ESP32 board goes where
    board_layout.png     what sits where on the perfboard
    board_wires.png      the wires on its solder side
    status_lights.png    what the LED strip shows

The two board pictures are drawn from board.py and the colours of the lights
are read from core/src/status_light.cpp, so the pictures follow the design.
build.py calls render_all(); `python diagrams.py` draws them on their own.
"""
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import board as B
import params as P

ROOT = Path(__file__).resolve().parents[2]

WHITE, INK, SOFT, FAINT = (255, 255, 255), (34, 38, 46), (96, 102, 112), (206, 210, 216)
PANEL, PANEL_EDGE = (244, 246, 249), (120, 128, 140)
NET = {
    "vbat": (206, 44, 44),
    "gnd": (40, 42, 48),
    "5v": (232, 122, 0),
    "3v3": (190, 148, 0),
    "en": (132, 70, 180),
    "step": (30, 112, 204),
    "dir": (0, 142, 132),
    "i2c": (64, 150, 60),
    "data": (206, 44, 150),
    "sense": (140, 92, 52),
    "link": (128, 132, 140),
    "coil1": (70, 82, 110),
    "coil2": (150, 112, 70),
}


def _font(size, bold=False):
    for name, index in (("/System/Library/Fonts/Helvetica.ttc", 1 if bold else 0),
                        ("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold
                         else "/System/Library/Fonts/Supplemental/Arial.ttf", 0),
                        ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
                         else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 0),
                        ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", 0)):
        try:
            return ImageFont.truetype(name, size, index=index)
        except OSError:
            continue
    return ImageFont.load_default(size)


class Sheet:
    """A drawing, made at K times its size and scaled down when saved."""
    K = 2

    def __init__(self, width, height):
        self.size = (width, height)
        self.img = Image.new("RGB", (width * self.K, height * self.K), WHITE)
        self.d = ImageDraw.Draw(self.img)
        self._fonts = {}

    def _pts(self, pts):
        return [(x * self.K, y * self.K) for x, y in pts]

    def font(self, size, bold=False):
        key = (size, bold)
        if key not in self._fonts:
            self._fonts[key] = _font(size * self.K, bold)
        return self._fonts[key]

    def line(self, pts, colour=INK, width=3, dash=None):
        if dash:
            for a, b in zip(pts, pts[1:]):
                length = math.dist(a, b)
                n = max(1, int(length // (2 * dash)))
                for i in range(n + 1):
                    t0, t1 = min(1, i * 2 * dash / length), min(1, (i * 2 + 1) * dash / length)
                    self.line([(a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0),
                               (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)], colour, width)
            return
        w = width * self.K
        self.d.line(self._pts(pts), fill=colour, width=w, joint="curve")
        for x, y in self._pts((pts[0], pts[-1])):          # round ends
            self.d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=colour)

    def curve(self, a, b, bulge, colour, width):
        """A wire from a to b that bows sideways by `bulge`."""
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        length = math.dist(a, b) or 1
        cx, cy = mx - (b[1] - a[1]) / length * 2 * bulge, my + (b[0] - a[0]) / length * 2 * bulge
        pts = []
        for i in range(25):
            t = i / 24
            pts.append(((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * cx + t * t * b[0],
                        (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * cy + t * t * b[1]))
        self.line(pts, colour, width)

    def rect(self, x0, y0, x1, y1, fill=None, outline=INK, width=2, radius=0, dash=None):
        if dash:
            if fill:
                self.d.rectangle(self._pts([(x0, y0), (x1, y1)]), fill=fill)
            for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
                self.line([a, b], outline, width, dash)
            return
        box = self._pts([(x0, y0), (x1, y1)])
        self.d.rounded_rectangle(box, radius * self.K, fill=fill, outline=outline, width=width * self.K if outline else 0)

    def tint(self, x0, y0, x1, y1, colour, alpha):
        """A see-through rectangle."""
        box = tuple(int(v * self.K) for v in (x0, y0, x1, y1))
        patch = self.img.crop(box)
        self.img.paste(Image.blend(patch, Image.new("RGB", patch.size, colour), alpha), box)

    def dot(self, x, y, r, fill, outline=None, width=2):
        k = self.K
        self.d.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=fill, outline=outline,
                       width=width * k if outline else 0)

    def poly(self, pts, fill, outline=None):
        self.d.polygon(self._pts(pts), fill=fill, outline=outline)

    def text(self, x, y, text, size=16, fill=INK, anchor="la", bold=False, gap=1.28):
        lines = text.split("\n")
        if anchor[1] == "m":
            y -= (len(lines) - 1) * size * gap / 2
        for i, row in enumerate(lines):
            self.d.text((x * self.K, (y + i * size * gap) * self.K), row, font=self.font(size, bold), fill=fill,
                        anchor=anchor)

    def width(self, text, size=16, bold=False):
        return self.d.textlength(text, font=self.font(size, bold)) / self.K

    def save(self, path):
        self.img.resize(self.size, Image.LANCZOS).save(path, optimize=True)


# ---------------------------------------------------------------------------
# schematic symbols
# ---------------------------------------------------------------------------
def _wire(s, net, pts, thick=False, dots=()):
    s.line(pts, NET[net], 7 if thick else 3)
    for x, y in dots:
        s.dot(x, y, 8 if thick else 6, NET[net])


def _block(s, x0, y0, x1, y1, title, sub=None, fill=PANEL):
    s.rect(x0, y0, x1, y1, fill=fill, outline=PANEL_EDGE, width=2, radius=8)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    s.text(cx, cy - (12 if sub else 0), title, 18, anchor="mm", bold=True)
    if sub:
        s.text(cx, cy + 16, sub, 14, SOFT, anchor="mm")


def _pin(s, x, y, name, side):
    """A pin name just inside a block's edge; `side` is the edge it is on."""
    dx, dy, anchor = {"top": (0, 16, "mm"), "bottom": (0, -16, "mm"),
                      "left": (10, 0, "lm"), "right": (-10, 0, "rm")}[side]
    s.text(x + dx, y + dy, name, 14, INK, anchor=anchor)


def _resistor(s, x, y, vertical, label, where, colour=INK):
    """Body centred on (x, y); the wire is drawn by the caller up to +-40."""
    w, h = (22, 80) if vertical else (80, 22)
    s.rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2, fill=WHITE, outline=colour, width=3, radius=3)
    dx, dy, anchor = {"above": (0, -h / 2 - 8, "ms"), "below": (0, h / 2 + 8, "ma"),
                      "left": (-w / 2 - 10, 0, "rm"), "right": (w / 2 + 10, 0, "lm")}[where]
    s.text(x + dx, y + dy, label, 14, INK, anchor=anchor)


def _capacitor(s, x, y, label, where, polar=False):
    """Two plates across a vertical wire at (x, y); the gap is +-7."""
    s.rect(x - 14, y - 12, x + 14, y + 12, fill=WHITE, outline=None)
    s.line([(x - 20, y - 7), (x + 20, y - 7)], INK, 4)
    s.line([(x - 20, y + 7), (x + 20, y + 7)], INK, 4)
    if polar:
        s.text(x + 28, y - 20, "+", 16, INK, anchor="mm", bold=True)
    dx, anchor = (-30, "rm") if where == "left" else (30, "lm")
    s.text(x + dx, y + (6 if polar and where == "right" else 0), label, 14, INK, anchor=anchor)


def _diode(s, x, y, label):
    """Pointing right, centred on (x, y), 60 long."""
    s.poly([(x - 18, y - 18), (x - 18, y + 18), (x + 14, y)], NET["5v"])
    s.line([(x + 16, y - 19), (x + 16, y + 19)], NET["5v"], 5)
    s.text(x, y - 28, label, 14, INK, anchor="ms")


def _key(s, x, y, rows, columns=1, step=200):
    """Line samples with their meaning."""
    per = -(-len(rows) // columns)
    for i, (net, text, thick) in enumerate(rows):
        px, py = x + (i // per) * step, y + (i % per) * 28
        s.line([(px, py), (px + 46, py)], NET[net], 7 if thick else 3)
        s.text(px + 58, py, text, 15, INK, anchor="lm")


# ---------------------------------------------------------------------------
# power
# ---------------------------------------------------------------------------
def power(path):
    s = Sheet(1900, 1130)
    BUS, GND, V5, V3 = 190, 900, 330, 700
    s.text(40, 34, "Power", 34, bold=True)
    s.text(40, 82, "From the battery to the motors and to the electronics.  Left and right are as seen from "
           "behind the robot.", 17, SOFT)

    # battery, plug, fuse, switch
    _block(s, 40, 470, 190, 610, "Battery", "3S LiPo")
    s.text(178, 510, "+", 18, NET["vbat"], anchor="rm", bold=True)
    s.text(178, 570, "−", 18, INK, anchor="rm", bold=True)
    _wire(s, "vbat", [(190, 510), (310, 510), (310, BUS), (1270, BUS)], thick=True)
    _wire(s, "gnd", [(190, 570), (310, 570), (310, GND), (1810, GND)], thick=True)
    s.rect(218, 486, 278, 594, fill=(250, 214, 92), outline=(150, 120, 20), width=2, radius=6)
    s.text(248, 540, "XT60", 14, INK, anchor="mm", bold=True)
    s.rect(352, BUS - 20, 452, BUS + 20, fill=WHITE, outline=NET["vbat"], width=3, radius=10)
    s.line([(362, BUS), (442, BUS)], NET["vbat"], 2)
    s.text(402, BUS - 30, "Fuse 5 A", 15, anchor="ms", bold=True)
    s.text(402, BUS + 32, "at the battery lead", 13, SOFT, anchor="ma")
    s.rect(500, BUS - 16, 600, BUS + 16, fill=WHITE, outline=None)
    s.line([(510, BUS), (592, BUS - 26)], NET["vbat"], 5)
    s.dot(510, BUS, 8, NET["vbat"])
    s.dot(590, BUS, 8, NET["vbat"])
    s.text(550, BUS - 36, "Switch", 15, anchor="ms", bold=True)
    s.text(550, BUS + 32, "in the top shelf", 13, SOFT, anchor="ma")
    s.text(660, BUS - 14, "battery +, switched", 14, NET["vbat"], anchor="ls")
    s.text(380, GND - 14, "ground (battery −)", 14, INK, anchor="ls")

    # the bench supply
    s.rect(40, 668, 286, 858, fill=(252, 252, 246), outline=SOFT, width=2, dash=7)
    s.text(56, 684, "Optional bench supply", 15, bold=True)
    s.text(56, 712, "A DC socket (centre +) on its\nown XT60 plug.  It plugs in\nwhere the battery does,\n"
           "never together with it.\n12 V, 3 A or more.", 14, SOFT)
    s.line([(248, 668), (248, 596)], SOFT, 2, dash=6)

    # the two drivers
    for name, x0, cap in (("Left driver", 640, "C1"), ("Right driver", 980, "C2")):
        vx, lx, dx, cx = x0 + 50, x0 + 100, x0 + 160, x0 - 40
        _wire(s, "vbat", [(vx, BUS), (vx, 270)], thick=True, dots=[(vx, BUS)])
        _wire(s, "gnd", [(vx, 580), (vx, GND)], thick=True, dots=[(vx, GND)])
        _wire(s, "gnd", [(lx, 580), (lx, GND)], dots=[(lx, GND)])
        _wire(s, "3v3", [(dx, 580), (dx, V3)], dots=[(dx, V3)] if cap == "C2" else [])
        _wire(s, "vbat", [(vx, 232), (cx, 232), (cx, 418)], dots=[(vx, 232)])
        _wire(s, "gnd", [(cx, 432), (cx, 622), (vx, 622)], dots=[(vx, 622)])
        _capacitor(s, cx, 425, f"{cap}\n100 µF\n25 V", "left", polar=True)
        _block(s, x0, 270, x0 + 200, 580, name, "A4988 and the like")
        s.text(x0 + 100, 480, "motor: 2B 2A 1A 1B", 14, SOFT, anchor="mm")
        _pin(s, vx, 270, "VMOT", "top")
        _pin(s, vx, 580, "GND", "bottom")
        _pin(s, lx, 580, "GND", "bottom")
        _pin(s, dx, 580, "VDD", "bottom")

    # converter and the 5 V rail
    _wire(s, "vbat", [(1270, BUS), (1270, 270)])
    _wire(s, "gnd", [(1270, 470), (1270, GND)], dots=[(1270, GND)])
    _wire(s, "gnd", [(1370, 470), (1370, GND)], dots=[(1370, GND)])
    _wire(s, "5v", [(1410, V5), (1810, V5), (1810, 440)])
    _block(s, 1230, 270, 1410, 470, "5 V converter", "MP1584 step-down")
    _pin(s, 1270, 270, "IN+", "top")
    _pin(s, 1270, 470, "IN−", "bottom")
    _pin(s, 1370, 470, "OUT−", "bottom")
    _pin(s, 1410, V5, "OUT+", "right")
    _diode(s, 1470, V5, "D1  1N5819")
    s.text(1520, V5 - 12, "5 V", 14, NET["5v"], anchor="ls")

    # battery reading
    _wire(s, "vbat", [(1270, BUS), (1340, BUS)], dots=[(1270, BUS)])
    _wire(s, "sense", [(1420, BUS), (1735, BUS), (1735, 222)], dots=[(1660, BUS)])
    _wire(s, "sense", [(1660, BUS), (1660, 440)])
    _wire(s, "sense", [(1735, 210), (1790, 210), (1790, 253)], dots=[(1735, 210)])
    _wire(s, "gnd", [(1735, 298), (1735, GND)], dots=[(1735, 310), (1735, GND)])
    _wire(s, "gnd", [(1790, 267), (1790, 310), (1735, 310)])
    _resistor(s, 1380, BUS, False, "R3  100 kΩ", "above", NET["sense"])
    _resistor(s, 1735, 260, True, "R4\n22 kΩ", "left", NET["sense"])
    _capacitor(s, 1790, 260, "C3\n100 nF", "right")
    s.text(1500, BUS - 14, "battery reading", 14, NET["sense"], anchor="ls")

    # ESP32 board, LED strip, IMU
    _wire(s, "5v", [(1580, V5), (1580, 440)], dots=[(1580, V5)])
    _wire(s, "3v3", [(1580, 660), (1580, V3), (800, V3)])
    _wire(s, "gnd", [(1660, 660), (1660, GND)], dots=[(1660, GND)])
    _wire(s, "gnd", [(1810, 660), (1810, GND)])
    _wire(s, "3v3", [(1460, V3), (1460, 740)], dots=[(1460, V3)])
    _wire(s, "gnd", [(1460, 850), (1460, GND)], dots=[(1460, GND)])
    _block(s, 1540, 440, 1700, 660, "ESP32-S3", "DevKitC-1")
    _pin(s, 1580, 440, "5V", "top")
    _pin(s, 1660, 440, "GPIO 1", "top")
    _pin(s, 1580, 660, "3V3", "bottom")
    _pin(s, 1660, 660, "GND", "bottom")
    s.rect(1484, 566, 1540, 596, fill=(214, 218, 226), outline=PANEL_EDGE, width=2, radius=4)
    s.text(1512, 581, "USB", 13, INK, anchor="mm", bold=True)
    _block(s, 1770, 440, 1850, 660, "LED", "strip")
    _pin(s, 1810, 440, "5V", "top")
    _pin(s, 1810, 660, "GND", "bottom")
    s.rect(1390, 740, 1530, 850, fill=PANEL, outline=PANEL_EDGE, width=2, radius=8)
    s.text(1460, 794, "IMU", 18, anchor="mm", bold=True)
    s.text(1460, 818, "MPU6050", 14, SOFT, anchor="mm")
    _pin(s, 1460, 740, "VCC", "top")
    _pin(s, 1460, 850, "GND", "bottom")
    s.text(812, V3 + 12, "3.3 V, made by the ESP32 board", 14, NET["3v3"], anchor="la")

    # key and notes
    s.line([(40, 952), (1860, 952)], FAINT, 2)
    _key(s, 40, 986, [("vbat", "battery +", True), ("gnd", "ground", True), ("5v", "5 V", False),
                      ("3v3", "3.3 V", False), ("sense", "battery reading", False)], columns=1)
    notes = [
        "Thick lines carry the motor current: 0.5 mm² (20 AWG) wire.  Each driver gets its own two wires from "
        "the battery pads on the board, with its capacitor right at its pins.",
        "D1 keeps the USB cable and the battery from feeding each other, so both may be plugged in.  The LED "
        "strip takes its 5 V after D1 and so also lights from USB alone.",
        "Set the converter to 5.0 V before anything is plugged into the board.  R1 (in the signal picture) "
        "keeps the motors off while the ESP32 starts or is being flashed.",
        "The fuse protects the wiring from a short; the low-voltage cut-off only stops the motors, so switch "
        "off when the battery light blinks red.",
    ]
    for i, note in enumerate(notes):
        s.dot(330, 986 + i * 34, 4, SOFT)
        s.text(346, 986 + i * 34, note, 15, INK, anchor="lm")
    s.save(path)


# ---------------------------------------------------------------------------
# signals
# ---------------------------------------------------------------------------
def signals(path):
    s = Sheet(1800, 900)
    s.text(40, 34, "Signals", 34, bold=True)
    s.text(40, 82, "Which pin of the ESP32 board goes where.  Drawn for A4988 drivers.", 17, SOFT)
    EN = 140

    # wires first, blocks over their ends
    _wire(s, "en", [(900, 180), (900, EN)], dots=[(900, EN)])
    _wire(s, "en", [(420, 180), (420, EN), (1380, EN), (1380, 180)], dots=[(1100, EN)])
    _wire(s, "3v3", [(1100, 52), (1100, 66)])
    _wire(s, "en", [(1100, 120), (1100, EN)])
    s.line([(1082, 52), (1118, 52)], NET["3v3"], 4)
    s.text(1128, 52, "3.3 V", 14, NET["3v3"], anchor="lm")
    _resistor(s, 1100, 93, True, "R1  4.7 kΩ", "right", NET["en"])
    s.text(600, EN - 12, "enable, low = motors powered", 14, NET["en"], anchor="ls")
    for y, net, name in ((240, "step", "step"), (290, "dir", "direction")):
        _wire(s, net, [(520, y), (760, y)])
        _wire(s, net, [(1040, y), (1280, y)])
        s.text(640, y - 10, name, 14, NET[net], anchor="ms")
        s.text(1160, y - 10, name, 14, NET[net], anchor="ms")
    for i, (pin, net) in enumerate((("2B", "coil2"), ("2A", "coil2"), ("1A", "coil1"), ("1B", "coil1"))):
        y = 230 + i * 40
        _wire(s, net, [(220, y), (320, y)])
        _wire(s, net, [(1480, y), (1580, y)])
    for y, name in ((560, "SDA"), (610, "SCL")):
        _wire(s, "i2c", [(520, y), (760, y)])
        s.text(640, y - 10, name, 14, NET["i2c"], anchor="ms")
    _wire(s, "data", [(1040, 560), (1360, 560)])
    _resistor(s, 1180, 560, False, "R2  330 Ω", "above", NET["data"])
    s.text(1300, 550, "data", 14, NET["data"], anchor="ms")
    _wire(s, "sense", [(1040, 684), (1280, 684)])
    s.text(1160, 674, "battery reading", 14, NET["sense"], anchor="ms")

    _block(s, 760, 180, 1040, 724, "ESP32-S3-DevKitC-1", None)
    _pin(s, 900, 180, "GPIO 15", "top")
    for y, left, right in ((240, "GPIO 4", "GPIO 6"), (290, "GPIO 5", "GPIO 7")):
        _pin(s, 760, y, left, "left")
        _pin(s, 1040, y, right, "right")
    _pin(s, 760, 560, "GPIO 8", "left")
    _pin(s, 760, 610, "GPIO 9", "left")
    _pin(s, 1040, 560, "GPIO 16", "right")
    _pin(s, 1040, 684, "GPIO 1", "right")

    for name, x0, pins_at, motor_at, side in (("Left driver", 320, 520, 320, "right"),
                                              ("Right driver", 1280, 1280, 1480, "left")):
        s.rect(x0, 180, x0 + 200, 440, fill=PANEL, outline=PANEL_EDGE, width=2, radius=8)
        s.text(x0 + 100, 372, name, 18, anchor="mm", bold=True)
        s.text(x0 + 100, 406, "MS1 MS2 MS3 to 3.3 V\nRESET joined to SLEEP", 13, SOFT, anchor="mm")
        _pin(s, x0 + 100, 180, "ENABLE", "top")
        _pin(s, pins_at, 240, "STEP", side)
        _pin(s, pins_at, 290, "DIR", side)
        for i, pin in enumerate(("2B", "2A", "1A", "1B")):
            _pin(s, motor_at, 230 + i * 40, pin, "left" if side == "right" else "right")
    for name, x0 in (("Left motor", 60), ("Right motor", 1580)):
        _block(s, x0, 200, x0 + 160, 380, name, "NEMA 17")
    s.text(140, 400, "2B–2A is one coil,\n1A–1B the other", 13, SOFT, anchor="ma")
    s.text(1660, 400, "2B–2A is one coil,\n1A–1B the other", 13, SOFT, anchor="ma")

    s.rect(320, 520, 520, 660, fill=PANEL, outline=PANEL_EDGE, width=2, radius=8)
    s.text(410, 578, "IMU", 18, anchor="mm", bold=True)
    s.text(410, 608, "MPU6050 (GY-521)\nAD0 left open", 13, SOFT, anchor="mm")
    _pin(s, 520, 560, "SDA", "right")
    _pin(s, 520, 610, "SCL", "right")

    s.rect(1360, 520, 1740, 600, fill=(44, 46, 54), outline=INK, width=2, radius=6)
    lit = [(0, 214, 168), (40, 70, 200), (40, 200, 60), (30, 120, 40), (0, 214, 168)]
    for i, colour in enumerate(lit):
        cx = 1440 + i * 66
        s.rect(cx - 21, 539, cx + 21, 581, fill=(232, 232, 226), outline=None, radius=4)
        s.dot(cx, 560, 15, colour)
    s.text(1372, 560, "DIN", 13, WHITE, anchor="lm")
    s.text(1550, 612, "LED strip, first light at the robot's left", 14, SOFT, anchor="ma")
    s.rect(1280, 656, 1500, 712, fill=PANEL, outline=PANEL_EDGE, width=2, radius=8)
    s.text(1390, 684, "Battery divider\nR3, R4, C3: power picture", 13, INK, anchor="mm")

    s.line([(40, 762), (1760, 762)], FAINT, 2)
    notes = [
        "R1 pulls enable up to 3.3 V, so the drivers stay switched off until the firmware takes over the pin.",
        "MS1–MS3 at 3.3 V sets an A4988 to 1/16 step.  DRV8825 and TMC2209 need other links: see the table in "
        "docs/wiring.md.",
        "Grounds, 3.3 V and 5 V are in the power picture.  Never plug or unplug a motor while its driver has "
        "power.",
    ]
    for i, note in enumerate(notes):
        s.dot(48, 796 + i * 34, 4, SOFT)
        s.text(64, 796 + i * 34, note, 15, INK, anchor="lm")
    s.save(path)


# ---------------------------------------------------------------------------
# the perfboard
# ---------------------------------------------------------------------------
S = 18                      # pixels per mm
BX0, BY0 = 190, 250         # the board's top left corner


def _bx(x):
    return BX0 + (x + P.PCB_L / 2) * S


def _by(y):
    return BY0 + (P.PCB_W / 2 - y) * S


def _hole(hole):
    if isinstance(hole, str):
        x, y = B.CONVERTER_PADS[hole]
        return _bx(x), _by(y)
    return _bx(B.x(hole[0])), _by(B.y(hole[1]))


def _body(s, body, fill, edge, alpha=None, dash=None):
    x0, x1, y0, y1 = body
    if alpha is None:
        s.rect(_bx(x0), _by(y1), _bx(x1), _by(y0), fill=fill, outline=edge, width=2, radius=4)
    else:
        s.tint(_bx(x0), _by(y1), _bx(x1), _by(y0), fill, alpha)
        s.rect(_bx(x0), _by(y1), _bx(x1), _by(y0), fill=None, outline=edge, width=2, dash=dash)


def _board(s, wires):
    """The perfboard seen from above, front of the robot at the top."""
    hl, hw = P.PCB_L / 2, P.PCB_W / 2
    s.rect(_bx(-hl), _by(hw), _bx(hl), _by(-hw), fill=(226, 238, 222), outline=(96, 128, 96), width=3, radius=10)
    for sx in (-1, 1):
        for sy in (-1, 1):
            s.dot(_bx(sx * P.PCB_HOLE_DX / 2), _by(sy * P.PCB_HOLE_DY / 2), 1.6 * S, WHITE, (96, 128, 96))
    used = B.occupied()
    for col in range(1, B.COLS + 1):
        for row in range(1, B.ROWS + 1):
            if (col, row) not in B.KEEP_OUT:
                s.dot(*_hole((col, row)), 4, (188, 204, 186))

    quiet = wires                  # in the wire picture the parts step back
    # under the ESP32 board: converter and IMU
    _body(s, B.CONVERTER, (196, 214, 238), (88, 116, 160))
    x0, x1, y0, y1 = B.CONVERTER
    if not quiet:
        s.text(_bx((x0 + x1) / 2), _by((y0 + y1) / 2), "5 V converter\ninput at the left", 14, (50, 72, 110), anchor="mm")
    for name, (px, py) in B.CONVERTER_PADS.items():
        s.dot(_bx(px), _by(py), 6, (236, 200, 96), (130, 104, 30))
        if not quiet:
            s.text(_bx(px) + (12 if px < (x0 + x1) / 2 else -12), _by(py), name.replace("-", "−"), 12, INK,
                   anchor="lm" if px < (x0 + x1) / 2 else "rm")
    _body(s, B.imu_body(), (222, 206, 240), (120, 90, 160))
    x0, x1, y0, y1 = B.imu_body()
    if not quiet:
        s.text(_bx((x0 + x1) / 2), _by(y0 + 5.2), "IMU (GY-521)", 14, (84, 60, 120), anchor="mm")
        s.text(_bx((x0 + x1) / 2), _by(y0 + 2.2), "X arrow to the front", 12, (84, 60, 120), anchor="mm")

    # sockets and headers
    def strip(col0, col1, row0, row1, fill=(64, 66, 74)):
        h = B.PITCH / 2 - 0.15
        s.rect(_bx(B.x(col0) - h), _by(B.y(row1) + h), _bx(B.x(col1) + h), _by(B.y(row0) - h), fill=fill,
               outline=None, radius=3)

    for row in (B.ESP_J1_ROW, B.ESP_J3_ROW):
        strip(*B.ESP_COLS, row, row)
    for side in B.DRIVER_COL:
        c = B.DRIVER_COL[side]
        strip(c, c + 7, B.DRIVER_SIGNAL_ROW, B.DRIVER_SIGNAL_ROW)
        strip(c, c + 7, B.DRIVER_POWER_ROW, B.DRIVER_POWER_ROW)
        cols = B.motor_cols(side)
        strip(cols[0], cols[-1], B.MOTOR_ROW, B.MOTOR_ROW, (150, 90, 40))
    strip(B.IMU_COL, B.IMU_COL + 7, B.IMU_ROW, B.IMU_ROW, (110, 84, 150))
    strip(B.STRIP_COL, B.STRIP_COL, B.STRIP_ROWS[0], B.STRIP_ROWS[-1], (150, 90, 40))
    for hole, label in used.items():
        if not label.startswith(("battery", "C", "D", "R")):
            s.dot(*_hole(hole), 4.5, (236, 200, 96))

    # the modules that plug in on top
    for side in B.DRIVER_COL:
        _body(s, B.driver_body(side), (232, 150, 150), (170, 60, 60), alpha=0.16, dash=6)
    _body(s, B.esp_body(), (120, 130, 150), (60, 70, 90), alpha=0.14, dash=6)
    x0, x1, y0, y1 = B.esp_body()
    yc = (y0 + y1) / 2
    for sy in (-1, 1):
        yu = yc + sy * B.ESP_USB_OFFSET
        s.rect(_bx(x0 - 1.0), _by(yu + 3.75), _bx(x0 + 4.6), _by(yu - 3.75), fill=(206, 210, 218),
               outline=(110, 116, 128), width=2, radius=3)
    if not quiet:
        s.text(_bx(x0) - 26, _by(yc + B.ESP_USB_OFFSET), "USB\n(UART)", 12, SOFT, anchor="rm")
        s.text(_bx(x0) - 26, _by(yc - B.ESP_USB_OFFSET), "USB\n(native)", 12, SOFT, anchor="rm")
        s.text(_bx(x1 - 7.6), _by(yc + 6.4), "ESP32-S3-\nDevKitC-1", 15, (50, 58, 76), anchor="mm", bold=True)
        s.text(_bx(x1 - 7.6), _by(yc + 2.6), "on sockets, over\nthe converter\nand the IMU", 12, (50, 58, 76),
               anchor="ma")
        for side in B.DRIVER_COL:
            dx0, dx1, dy0, dy1 = B.driver_body(side)
            s.text(_bx((dx0 + dx1) / 2), _by((dy0 + dy1) / 2), f"{side.capitalize()} driver", 15, (130, 40, 40),
                   anchor="mm", bold=True)

    # small parts
    for ref, _value, _use, a, b, fit in B.SMALL:
        (ax, ay), (bx_, by_) = _hole(a), _hole(b)
        mx, my = (ax + bx_) / 2, (ay + by_) / 2
        if fit == "can":
            s.dot(mx, my, B.CAN_D / 2 * S, (52, 56, 70), (20, 22, 30))
            s.dot(ax, ay, 5, (236, 200, 96))
            s.dot(bx_, by_, 5, (236, 200, 96))
            s.text(mx + 30, my, ref, 14, WHITE, anchor="mm", bold=True)
            s.text(ax - 24, ay, "+", 17, WHITE, anchor="mm", bold=True)
            continue
        s.line([(ax, ay), (bx_, by_)], (150, 150, 150), 3)
        if fit == "upright":
            s.dot(ax, ay, 14, (214, 190, 140), (120, 96, 50))
            s.dot(bx_, by_, 5, (236, 200, 96))
            s.text(ax + 0, ay, ref, 11, INK, anchor="mm", bold=True)
            continue
        horizontal = abs(bx_ - ax) > abs(by_ - ay)
        half = min(46, math.dist((ax, ay), (bx_, by_)) / 2 - 16)
        box = (mx - half, my - 11, mx + half, my + 11) if horizontal else (mx - 11, my - half, mx + 11, my + half)
        if ref.startswith("D"):
            s.rect(*box, fill=(40, 40, 46), outline=None, radius=4)
            s.rect(box[0] + 8, box[1], box[0] + 16, box[3], fill=(220, 220, 220), outline=None)
            s.text(mx + 6, my, ref, 13, WHITE, anchor="mm", bold=True)
        else:
            fill = (190, 214, 232) if ref.startswith("C") else (226, 204, 160)
            s.rect(*box, fill=fill, outline=(110, 96, 60), width=2, radius=6)
            s.text(mx, my, ref, 13, INK, anchor="mm", bold=True)
        for px, py in ((ax, ay), (bx_, by_)):
            s.dot(px, py, 5, (236, 200, 96))

    # battery pads
    for holes, colour, sign in ((B.BATTERY_PLUS, NET["vbat"], "+"), (B.BATTERY_MINUS, NET["gnd"], "−")):
        for hole in holes:
            if not (sign == "+" and hole == B.SMALL[5][3]):
                s.dot(*_hole(hole), 9, WHITE, colour, width=3)
        x, y = _hole(holes[0])
        s.line([(x - 12, y), (BX0 - 34, y)], colour, 6)
        s.text(BX0 - 44, y, f"battery {sign}", 15, colour, anchor="rm", bold=True)
    if not quiet:
        # pin names
        def names(pins, hole_of, dy, size=12):
            for pin in dict.fromkeys(pins):
                for which in range(pins.count(pin)):
                    x, y = _hole(hole_of(pin, which))
                    s.text(x, y + dy, pin, size, INK, anchor="mm")

        j1 = lambda pin, which: (B.ESP_COLS[1] - [i for i, p in enumerate(B.ESP_J1) if p == pin][which], B.ESP_J1_ROW)
        j3 = lambda pin, which: (B.ESP_COLS[1] - [i for i, p in enumerate(B.ESP_J3) if p == pin][which], B.ESP_J3_ROW)
        names(B.ESP_J1, j1, 29)
        names(B.ESP_J3, j3, 29)
        for side in B.DRIVER_COL:
            names(B.DRIVER_SIGNAL, lambda pin, which, side=side: B.driver_hole(side, pin, which), -29)
            names(B.DRIVER_POWER, lambda pin, which, side=side: B.driver_hole(side, pin, which), 29)
            cols = B.motor_cols(side)
            x = (_hole((cols[0], B.MOTOR_ROW))[0] + _hole((cols[-1], B.MOTOR_ROW))[0]) / 2
            y = _hole((cols[0], B.MOTOR_ROW))[1]
            s.line([(x, y - 22), (x, BY0 - 26)], (150, 90, 40), 3)
            s.text(x, BY0 - 34, f"{side} motor: 2B 2A 1A 1B", 15, (120, 70, 30), anchor="ms", bold=True)
        names(B.IMU_PINS, lambda pin, which: B.imu_hole(pin), 29)
        for row, pin in zip(B.STRIP_ROWS, B.STRIP_PINS):
            x, y = _hole((B.STRIP_COL, row))
            s.text(x - 26, y, pin, 12, INK, anchor="rm")
        x, y = _hole((B.STRIP_COL, B.STRIP_ROWS[1]))
        s.text(x + 26, y, "LED\nstrip", 12, (120, 70, 30), anchor="lm", bold=True)

    # which way round
    s.text(_bx(0), BY0 - 84, "front of the robot", 17, SOFT, anchor="ms")
    s.poly([(_bx(0), BY0 - 126), (_bx(0) - 12, BY0 - 108), (_bx(0) + 12, BY0 - 108)], SOFT)
    s.text(BX0 - 150, _by(-18), "robot's\nleft", 15, SOFT, anchor="mm")
    s.text(_bx(hl) + 44, _by(-18), "robot's\nright", 15, SOFT, anchor="lm")
    s.text(_bx(0), _by(-hw) + 22, "rear of the robot", 17, SOFT, anchor="ma")


def board_layout(path):
    s = Sheet(1640, 1560)
    s.text(40, 34, "The board", 34, bold=True)
    s.text(40, 82, "A 50 × 70 mm perfboard seen from the component side.", 17, SOFT)
    _board(s, wires=False)
    top = _by(-P.PCB_W / 2) + 96
    s.line([(40, top - 24), (1600, top - 24)], FAINT, 2)
    s.text(40, top, "Small parts", 18, bold=True)
    for i, (ref, value, use, *_) in enumerate(B.SMALL):
        x, y = 40 + (i // 4) * 500, top + 40 + (i % 4) * 52
        s.text(x, y, ref, 15, bold=True)
        s.text(x + 40, y, value, 15)
        s.text(x + 40, y + 20, use, 13, SOFT)
    x, y = 1090, top
    s.text(x, y, "Solder in this order", 18, bold=True)
    steps = ["sockets and pin headers", "converter, set to 5.0 V first", "resistors, diode, capacitors",
             "the wires on the solder side", "IMU on its header", "screw the board to its posts",
             "plug in the drivers, then the ESP32 board"]
    for i, step in enumerate(steps, 1):
        s.dot(x + 11, y + 31 + i * 30 - 21, 11, INK)
        s.text(x + 11, y + 31 + i * 30 - 21, str(i), 12, WHITE, anchor="mm", bold=True)
        s.text(x + 34, y + 31 + i * 30 - 21, step, 15, anchor="lm")
    s.text(40, top + 268, "Dashed outlines are the boards that plug in on top.  Dark strips are sockets, brown ones "
           "are pin headers for the motor and LED strip plugs.  Holes over the four posts stay empty.\n"
           "R3's second leg, beside a battery + pad, leads to a logic pin: no solder between the two.", 15, SOFT)
    s.save(path)


def board_wires(path):
    s = Sheet(1640, 1390)
    s.text(40, 34, "The board's wires", 34, bold=True)
    s.text(40, 82, "Still seen from the component side, as if the board were glass: the wires run on the solder "
           "side underneath.", 17, SOFT)
    _board(s, wires=True)
    links = B.links()
    heavy = {n for n, (net, pts) in enumerate(links)
             if net in ("vbat", "gnd") and all(B.name(p).startswith(("battery", "C1", "C2", "left driver VMOT",
                                                                    "right driver VMOT", "left driver GND",
                                                                    "right driver GND")) for p in pts)}
    for n, (net, pts) in enumerate(links):
        px = [_hole(p) for p in pts]
        for k, (a, b) in enumerate(zip(px, px[1:])):
            length = math.dist(a, b)
            bulge = 0 if length < 60 else min(26, 0.07 * length) * (1 if (n + k) % 2 else -1)
            s.curve(a, b, bulge, NET[net], 6 if n in heavy else 3)
        for q in px:
            s.dot(*q, 7 if n in heavy else 6, NET[net], WHITE, width=1)
    top = _by(-P.PCB_W / 2) + 96
    s.line([(40, top - 24), (1600, top - 24)], FAINT, 2)
    rows = [(net, text, False) for net, text in B.NETS.items()]
    rows[0], rows[1] = (rows[0][0], "battery +", True), (rows[1][0], "ground", True)
    _key(s, 40, top + 10, rows, columns=3, step=250)
    s.text(830, top, "A wire is joined only where it has a dot.  Where it merely passes a hole it is "
           "insulated.\nThick: 0.5 mm² wire, one pair to each driver straight from the battery pads.\n"
           "Short links between neighbouring holes can be a blob of solder.\n"
           f"All {len(links)} wires are listed in docs/wiring.md: tick them off as you solder.", 15, INK, gap=1.5)
    s.save(path)


# ---------------------------------------------------------------------------
# status lights
# ---------------------------------------------------------------------------
def _status_colours():
    source = (ROOT / "core/src/status_light.cpp").read_text()
    number = r"([0-9.]+)f"
    colours = {name: tuple(float(v) for v in rgb)
               for name, *rgb in re.findall(rf"const Colour k(\w+) = \{{{number}, {number}, {number}\}};", source)}
    levels = {name: float(v) for name, v in re.findall(rf"const float k(\w+) = {number};", source)}
    return colours, levels


def _lit(colour, level):
    """How an LED at this colour and level looks on a page."""
    if level <= 0:
        return (58, 60, 68)
    return tuple(int(round(255 * (c * level) ** 0.45)) if c else 0 for c in colour)


def status_lights(path):
    colours, levels = _status_colours()
    c = colours
    dim, faint = levels["Dim"], levels["Faint"]
    off = (c["Off"], 0)
    columns = [
        ("Left motor", (c["Cyan"], 0.8), [
            (off, "not powered"), ((c["White"], faint), "powered, holding still"),
            ((c["Cyan"], 0.8), "turning forward"), ((c["Magenta"], 0.8), "turning backward"),
            ((c["Red"], 1), "at the top of its speed"), (None, "Brighter means faster.")]),
        ("Remote", (c["Blue"], 0.3), [
            (off, "nobody connected"), ((c["Blue"], 0.3), "a remote is connected"),
            ((c["Blue"], 1), "it is steering the robot")]),
        ("State", (c["Green"], 1), [
            ((c["White"], dim), "starting up: all five"), ((c["Red"], 1, "blink"), "no IMU found"),
            ((c["Orange"], 1), "motors switched off"), ((c["Violet"], 0.7), "waiting to be stood up"),
            ((c["Green"], 1), "balancing"), ((c["Amber"], 1), "over 60 % of top speed"),
            ((c["Red"], 1), "over 85 %: about to run out")]),
        ("Battery", (c["Green"], 0.4), [
            (off, "no reading (on USB)"), ((c["Green"], 0.4), "fine"), ((c["Amber"], 0.6), "getting low"),
            ((c["Red"], 1, "blink"), "empty, motors are off")]),
        ("Right motor", (c["Magenta"], 0.5), [(None, "The same as the left\nmotor.  Here: turning\nbackward, slowly.")]),
    ]
    s = Sheet(1700, 800)
    s.text(40, 34, "Status lights", 34, bold=True)
    s.text(40, 82, "The LED strip in the top shelf, seen from behind the robot.  Each light has one job; "
           "its letters are cut into the shelf under it.", 17, SOFT)
    s.rect(90, 132, 1610, 252, fill=(44, 46, 54), outline=INK, width=2, radius=10)
    for i, (title, shown, rows) in enumerate(columns):
        cx = 250 + i * 300
        s.rect(cx - 46, 146, cx + 46, 238, fill=(232, 232, 226), outline=None, radius=8)
        s.dot(cx, 192, 34, _lit(*shown))
        s.line([(cx, 256), (cx, 284)], FAINT, 2)
        code = P.STRIP_LABELS[i] if len(P.STRIP_LABELS) == len(columns) else ""
        s.text(cx, 292, f"{title} ({code})" if code else title, 20, anchor="ma", bold=True)
        x, y = cx - 128, 352
        for look, text in rows:
            if look is None:
                s.text(x, y - 8, text, 15, SOFT)
                continue
            s.rect(x, y - 15, x + 30, y + 15, fill=(44, 46, 54), outline=None, radius=6)
            s.dot(x + 15, y, 10, _lit(look[0], look[1]))
            if len(look) > 2:                      # blinking: half of it dark
                s.poly([(x + 3, y + 12), (x + 27, y + 12), (x + 27, y - 12)], (44, 46, 54))
            s.text(x + 42, y, text + ("  (blinks)" if len(look) > 2 else ""), 15, INK, anchor="lm")
            y += 46
    s.line([(40, 700), (1660, 700)], FAINT, 2)
    s.text(40, 722, "A longer strip gives the state more lights, which fill up like a meter: how upright the robot "
           "is while it waits, how much of its top speed it uses while it balances.\nWith fewer than five lights "
           "they all show the state, like the single light on the ESP32 board.", 15, INK)
    s.save(path)


PICTURES = {
    "wiring_power.png": power,
    "wiring_signals.png": signals,
    "board_layout.png": board_layout,
    "board_wires.png": board_wires,
    "status_lights.png": status_lights,
}


def render_all(out_dir, log=print):
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, draw in PICTURES.items():
        draw(out_dir / name)
        log(f"  {name}")


def wire_list():
    """The wires as a Markdown table, for docs/wiring.md."""
    rows = ["| | Wire | Joins |", "|---|---|---|"]
    for n, (net, pts) in enumerate(B.links(), 1):
        names = [B.name(p) for p in pts]
        joins = f"the {len(names)} {names[0]} pads" if len(set(names)) == 1 else " → ".join(names)
        rows.append(f"| {n} | {B.NETS[net]} | {joins} |")
    return "\n".join(rows)


if __name__ == "__main__":
    import sys
    if "--list" in sys.argv:
        print(wire_list())
    else:
        render_all(ROOT / "docs/img")
