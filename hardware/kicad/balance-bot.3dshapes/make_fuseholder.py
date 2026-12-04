"""Write Fuseholder_Blade_ATO_Keystone_3557-2.wrl: a plain box model of the
blade fuse holder XF1 with a 5 A ATO fuse in it, for KiCad's 3D view.

Approximate outline only (the holder is not placed by machine): body
7.2 x 19.8 x 8 mm over the four clips, the fuse 5.1 x 19.1 mm standing
10 mm above it.  KiCad reads VRML in units of 0.1 inch.
"""
from pathlib import Path

U = 2.54  # mm per VRML unit as KiCad reads it

# (x0, x1, y0, y1, z0, z1) in mm, colour (r, g, b), transparency
BOXES = [
    ((-3.6, 3.6, -9.9, 9.9, 0.0, 8.0), (0.12, 0.12, 0.13), 0.0),     # holder body
    ((-2.55, 2.55, -9.55, 9.55, 8.0, 15.5), (0.85, 0.68, 0.45), 0.15),  # fuse body, tan = 5 A
    ((-2.8, 2.8, -9.8, 9.8, 15.5, 18.0), (0.85, 0.68, 0.45), 0.10),  # fuse head
]


def box(b, colour, alpha):
    x0, x1, y0, y1, z0, z1 = (v / U for v in b)
    pts = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    coords = ", ".join(f"{x:.4f} {y:.4f} {z:.4f}" for x, y, z in pts)
    index = ", ".join(f"{a}, {b_}, {c}, {d}, -1" for a, b_, c, d in faces)
    r, g, b2 = colour
    return f"""Shape {{
  appearance Appearance {{ material Material {{ diffuseColor {r} {g} {b2} specularColor 0.2 0.2 0.2 shininess 0.3 transparency {alpha} }} }}
  geometry IndexedFaceSet {{ solid FALSE coord Coordinate {{ point [ {coords} ] }} coordIndex [ {index} ] }}
}}
"""


out = Path(__file__).with_name("Fuseholder_Blade_ATO_Keystone_3557-2.wrl")
out.write_text("#VRML V2.0 utf8\n" + "".join(box(*b) for b in BOXES), encoding="ascii")
print(out)
