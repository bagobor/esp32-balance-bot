"""Writes the assembled robot as one mesh file for the browser simulator.

The simulator draws what this file holds, so the robot on screen is the
robot in hardware/: same parts, same places.  build.py calls write().

File layout (little endian):

    "BBM1"  u32 length of the JSON text  JSON text, padded to 4 bytes  data

The JSON lists the meshes.  Each one is the parts of one colour family in
one group: "body" (everything that tilts with the frame) or "wheel" (the
right wheel with its tyre and clamp screw, centred on the tyre; the left
wheel is the same thing turned half a turn about the vertical).  For each
mesh the data holds, each block padded to 4 bytes:

    vertices   int16 x, y, z     in units of `unit` metres
    normals    int8 x, y, z      / 127
    triangles  uint16 a, b, c    (uint32 when "wide" is set)
    edges      uint16 a, b       the sharp edges, drawn as ink lines

The LEDs of the status strip are not in the meshes: the simulator lights them
itself.  The JSON's "leds" gives their size and their centres, first LED
first, in metres.

Coordinates are the simulator's: x forward, y up, z to the robot's right,
origin at the middle of the axle (CAD: Y, Z, X).
"""
import json
import struct

import numpy as np

import params as P

UNIT = 1e-5                 # metres per count: 0.01 mm
LINEAR, ANGULAR = 0.05, 0.3  # tessellation tolerance: mm, rad
SHARP = np.radians(35)      # faces meeting at more than this get an edge line
WHEEL = ("wheel_R", "tire_R", "clamp_screw_R", "clamp_nut_R")
OTHER_WHEEL = tuple(name.replace("_R", "_L") for name in WHEEL)


def _mesh(shape, shift):
    """One shape as (vertices, normals, triangles, edges), in counts."""
    points, faces = shape.copy().tessellate(LINEAR, ANGULAR)   # copy: no mesh left over from an STL export
    cad = np.array([(p.x, p.y, p.z) for p in points]) - shift
    grid = np.round(cad[:, (1, 2, 0)] * (1e-3 / UNIT)).astype(np.int64)   # CAD Y, Z, X in counts
    welded, index = np.unique(grid, axis=0, return_inverse=True)
    tri = index.reshape(-1)[np.array(faces)]
    tri = tri[(tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])]
    corner = welded[tri].astype(float)
    area = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])   # length = twice the area
    size = np.linalg.norm(area, axis=1)
    tri, area, size = tri[size > 0], area[size > 0], size[size > 0]
    flat = area / size[:, None]

    # Faces that meet at a shallow angle are one smooth surface and share
    # their normals; a sharp meeting is an edge of the part.
    sides = {}
    for f, (a, b, c) in enumerate(tri):
        for u, v in ((a, b), (b, c), (c, a)):
            sides.setdefault((min(u, v), max(u, v)), []).append(f)
    surface = list(range(len(tri)))

    def root(f):
        while surface[f] != f:
            surface[f] = surface[surface[f]]
            f = surface[f]
        return f

    edges = []
    for (u, v), touching in sides.items():
        if len(touching) == 2 and flat[touching[0]] @ flat[touching[1]] > np.cos(SHARP):
            surface[root(touching[0])] = root(touching[1])
        else:
            edges.append((u, v))
    surface = np.array([root(f) for f in range(len(tri))])

    # One vertex for each (surface, point); its normal is the area-weighted
    # mean of that surface's faces around the point, so large flat faces stay flat.
    key = np.stack([np.repeat(surface, 3), tri.reshape(-1)], axis=1)
    pairs, slot = np.unique(key, axis=0, return_inverse=True)
    slot = slot.reshape(-1)
    normal = np.zeros((len(pairs), 3))
    np.add.at(normal, slot, np.repeat(area, 3, axis=0))
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    first = np.full(len(welded), -1)
    first[pairs[::-1, 1]] = np.arange(len(pairs))[::-1]   # any vertex at that point will do for a line
    return (welded[pairs[:, 1]], np.round(normal * 127), slot.reshape(-1, 3),
            first[np.array(edges, dtype=np.int64).reshape(-1, 2)])


def _block(array, kind):
    data = np.ascontiguousarray(array, dtype=kind).tobytes()
    return data + b"\0" * (-len(data) % 4)


def write(items, path):
    """items: assembly.build().  Returns a one-line summary."""
    tyre = next(item for item in items if item.name == "tire_R").shape.BoundingBox()
    centre = np.array([(tyre.xmin + tyre.xmax) / 2, 0, 0])
    groups = {}
    leds = []
    for item in items:
        if item.name.startswith(OTHER_WHEEL):
            continue
        if item.family == "led":
            box = item.shape.BoundingBox()
            leds.append(([(box.ymin + box.ymax) / 2, (box.zmin + box.zmax) / 2, (box.xmin + box.xmax) / 2],
                         [box.ylen, box.zlen, box.xlen]))
            continue
        wheel = item.name.startswith(WHEEL)
        groups.setdefault(("wheel" if wheel else "body", item.family), []).append(
            _mesh(item.shape, centre if wheel else 0))

    meshes, data = [], b""
    for (group, family), shapes in groups.items():
        base = np.cumsum([0] + [len(shape[0]) for shape in shapes])
        vertices, normals = (np.concatenate([shape[i] for shape in shapes]) for i in (0, 1))
        triangles, edges = (np.concatenate([shape[i] + base[n] for n, shape in enumerate(shapes)]) for i in (2, 3))
        if np.abs(vertices).max() > 32767:
            raise ValueError(f"{group}/{family} does not fit the file's 16-bit coordinates")
        wide = len(vertices) > 65536
        meshes.append({"group": group, "family": family, "at": len(data), "vertices": len(vertices),
                       "triangles": len(triangles), "edges": len(edges), "wide": wide})
        index = "<u4" if wide else "<u2"
        data += (_block(vertices, "<i2") + _block(normals, "i1") + _block(triangles, index) + _block(edges, index))

    head = json.dumps({"unit": UNIT, "wheelRadius": P.TIRE_OD / 2000, "trackWidth": 2 * centre[0] / 1000,
                       "leds": {"size": [round(v / 1000, 5) for v in leds[0][1]] if leds else [0, 0, 0],
                                "at": [[round(v / 1000, 5) for v in at] for at, _ in leds]},
                       "meshes": meshes}, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"BBM1" + struct.pack("<I", len(head)) + head + data)
    return (f"{len(meshes)} meshes, {sum(m['triangles'] for m in meshes)} triangles, "
            f"{sum(m['edges'] for m in meshes)} edge lines, {path.stat().st_size / 1024:.0f} kB")
