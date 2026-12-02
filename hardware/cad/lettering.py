"""Single-stroke capital letters and digits for labels cut into printed parts.

There is no font file.  Each glyph is a few polylines on a grid 4 wide and
6 high, and every stroke becomes a groove of one width with round ends, so the
narrowest groove and the narrowest land between two grooves are known numbers.
"""
import math
from functools import reduce

import cadquery as cq

GRID_W, GRID_H = 4.0, 6.0

_ROUND = "1,0 0,1 0,5 1,6 3,6 4,5 4,1 3,0 1,0"
_BOWL = "0,0 0,6 3,6 4,5 4,4 3,3 0,3"
GLYPHS = {
    "A": "0,0 0,4 2,6 4,4 4,0|0,2 4,2",
    "B": _BOWL + "|3,3 4,2 4,1 3,0 0,0",
    "C": "4,5 3,6 1,6 0,5 0,1 1,0 3,0 4,1",
    "D": "0,0 0,6 2.5,6 4,4.5 4,1.5 2.5,0 0,0",
    "E": "4,0 0,0 0,6 4,6|0,3 3,3",
    "F": "0,0 0,6 4,6|0,3 3,3",
    "G": "4,5 3,6 1,6 0,5 0,1 1,0 3,0 4,1 4,3 2,3",
    "H": "0,0 0,6|4,0 4,6|0,3 4,3",
    "I": "2,0 2,6|1,0 3,0|1,6 3,6",
    "J": "0,1 1,0 3,0 4,1 4,6",
    "K": "0,0 0,6|4,6 0,3 4,0",
    "L": "0,6 0,0 4,0",
    "M": "0,0 0,6 2,3 4,6 4,0",
    "N": "0,0 0,6 4,0 4,6",
    "O": _ROUND,
    "P": _BOWL,
    "Q": _ROUND + "|2.5,1.5 4,0",
    "R": _BOWL + "|2,3 4,0",
    "S": "4,5 3,6 1,6 0,5 0,4 1,3 3,3 4,2 4,1 3,0 1,0 0,1",
    "T": "0,6 4,6|2,6 2,0",
    "U": "0,6 0,1 1,0 3,0 4,1 4,6",
    "V": "0,6 2,0 4,6",
    "W": "0,6 1,0 2,3 3,0 4,6",
    "X": "0,0 4,6|0,6 4,0",
    "Y": "0,6 2,3 4,6|2,3 2,0",
    "Z": "0,6 4,6 0,0 4,0",
    "0": _ROUND,
    "1": "1,5 2,6 2,0|1,0 3,0",
    "2": "0,5 1,6 3,6 4,5 4,4 0,0 4,0",
    "3": "0,5 1,6 3,6 4,5 4,4 3,3 1.5,3|3,3 4,2 4,1 3,0 1,0 0,1",
    "4": "3,0 3,6 0,2 4,2",
    "5": "4,6 0,6 0,3.5 3,3.5 4,2.5 4,1 3,0 1,0 0,1",
    "6": "4,5 3,6 1,6 0,5 0,1 1,0 3,0 4,1 4,2 3,3 0,3",
    "7": "0,6 4,6 1.5,0",
    "8": "1,3 0,4 0,5 1,6 3,6 4,5 4,4 3,3 1,3 0,2 0,1 1,0 3,0 4,1 4,2 3,3",
    "9": "0,1 1,0 3,0 4,1 4,5 3,6 1,6 0,5 0,4 1,3 4,3",
    "-": "1,3 3,3",
    "+": "1,3 3,3|2,1.5 2,4.5",
    " ": "",
}


def _unit(height, stroke):
    """Size of one grid step: the letters are `height` tall over everything."""
    return (height - stroke) / GRID_H


def width(text, height, stroke, land):
    """Width of `text` over everything.  `land` is what is left between the
    grooves of two neighbouring letters."""
    n = len(text)
    return n * GRID_W * _unit(height, stroke) + (n - 1) * (stroke + land) + stroke if n else 0.0


def strokes(text, height, stroke, land):
    """Centre lines of the grooves, as ((x0, y0), (x1, y1)), with the text
    centred on the origin and reading along +X."""
    u = _unit(height, stroke)
    x = -(width(text, height, stroke, land) - stroke) / 2
    y = -GRID_H * u / 2
    out = []
    for ch in text:
        if ch not in GLYPHS:
            raise ValueError(f"no glyph for {ch!r}; lettering.py has {''.join(sorted(GLYPHS)).strip()}")
        for line in filter(None, GLYPHS[ch].split("|")):
            pts = [tuple(float(v) for v in p.split(",")) for p in line.split()]
            out += [((x + ax * u, y + ay * u), (x + bx * u, y + by * u)) for (ax, ay), (bx, by) in zip(pts, pts[1:])]
        x += GRID_W * u + stroke + land
    return out


def solid(text, height, stroke, land, depth):
    """The grooves of `text` as one solid from z = 0 to z = depth, centred on
    the origin.  Cut it from a part to engrave the text."""
    slots = []
    for (x0, y0), (x1, y1) in strokes(text, height, stroke, land):
        length = math.hypot(x1 - x0, y1 - y0)
        slots.append(cq.Workplane("XY").center((x0 + x1) / 2, (y0 + y1) / 2)
                     .slot2D(length + stroke, stroke, math.degrees(math.atan2(y1 - y0, x1 - x0)))
                     .extrude(depth))
    return reduce(lambda a, b: a.union(b), slots).clean() if slots else None
