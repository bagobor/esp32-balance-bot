"""Estimates how stiff the frame is against a sideways push.

The frame is two side plates joined by three shelves.  Pushed sideways at the
top it leans like a parallelogram: the plates bend like posts and the shelves
like the rungs between them, most of all next to their flanges.  This models
that as a plane frame of beams whose bending stiffness is measured from the
real parts, slice by slice.

The screw joints are taken as rigid and the wheels as pinned to the floor, so
the number is for comparing designs, not a promise.  build.py prints it next
to the same frame made of flat plates and flat trays.
"""
import cadquery as cq
import numpy as np

import params as P
import parts

E = 2000.0      # MPa, printed PETG; PLA is stiffer
RIGID = 1e6     # mm4, for the stretches that cannot bend
STEP = 4.0      # mm between slices


def section_inertia(solid, axis, at, about):
    """Second moment of area (mm4) of the cut through `solid` where coordinate
    `axis` equals `at`, for bending about the cut's own axis `about`."""
    box = solid.BoundingBox()
    lo = [box.xmin - 1, box.ymin - 1, box.zmin - 1]
    hi = [box.xmax + 1, box.ymax + 1, box.zmax + 1]
    thin = 0.01
    lo[axis], hi[axis] = at - thin / 2, at + thin / 2
    cut = solid.intersect(cq.Solid.makeBox(*(h - l for l, h in zip(lo, hi)), cq.Vector(*lo)))
    m = cq.Shape.matrixOfInertia(cut)       # of the thin slice, about its centre
    across = 3 - axis - about
    return (m[axis][axis] + m[about][about] - m[across][across]) / 2 / thin


def sideways(plate_inertia, shelf_inertia):
    """N/mm at the top shelf.  plate_inertia(z) and shelf_inertia(shelf, x) give mm4."""
    column_x = P.PLATE_INNER_X + P.PLATE_T / 2
    stiff_below = P.MOTOR_FACE / 2                  # the motor holds the plate flat up to here
    flange_x = P.SHELF_L / 2 - P.FLANGE_T
    levels = P.SHELF_HOLE_LEVELS
    zs = sorted({P.GROUND_Z, stiff_below, *levels, *np.arange(stiff_below, levels[-1], STEP)})
    xs = sorted({-column_x, column_x, -flange_x, flange_x, *np.arange(-flange_x, flange_x, STEP)})

    nodes, bars = {}, []

    def node(x, z):
        return nodes.setdefault((round(x, 3), round(z, 3)), len(nodes))

    for x in (-column_x, column_x):
        for a, b in zip(zs, zs[1:]):
            mid = (a + b) / 2
            bars.append((x, a, x, b, plate_inertia(mid) if mid > stiff_below else RIGID))
    for shelf, z in enumerate(levels):
        for a, b in zip(xs, xs[1:]):
            mid = (a + b) / 2
            bars.append((a, z, b, z, shelf_inertia(shelf, mid) if abs(mid) < flange_x else RIGID))

    ends = [(node(x1, z1), node(x2, z2)) for x1, z1, x2, z2, _ in bars]
    k = np.zeros((3 * len(nodes), 3 * len(nodes)))
    for (i, j), (x1, z1, x2, z2, inertia) in zip(ends, bars):
        length = np.hypot(x2 - x1, z2 - z1)
        c, s = (x2 - x1) / length, (z2 - z1) / length
        ea, ei = E * 300.0 / length, E * inertia / length ** 3    # stretch hardly matters here
        local = np.zeros((6, 6))
        local[np.ix_([0, 3], [0, 3])] = [[ea, -ea], [-ea, ea]]
        local[np.ix_([1, 2, 4, 5], [1, 2, 4, 5])] = ei * np.array([
            [12, 6 * length, -12, 6 * length],
            [6 * length, 4 * length ** 2, -6 * length, 2 * length ** 2],
            [-12, -6 * length, 12, -6 * length],
            [6 * length, 2 * length ** 2, -6 * length, 4 * length ** 2]])
        turn = np.zeros((6, 6))
        for o in (0, 3):
            turn[o:o + 3, o:o + 3] = [[c, s, 0], [-s, c, 0], [0, 0, 1]]
        at = [3 * i, 3 * i + 1, 3 * i + 2, 3 * j, 3 * j + 1, 3 * j + 2]
        k[np.ix_(at, at)] += turn.T @ local @ turn

    held = [3 * node(x, P.GROUND_Z) + d for x in (-column_x, column_x) for d in (0, 1)]
    free = [d for d in range(len(k)) if d not in held]
    push = np.zeros(len(k))
    top = 3 * node(-column_x, levels[-1])
    push[top] = 1.0
    moved = np.linalg.solve(k[np.ix_(free, free)], push[free])
    return 1.0 / moved[free.index(top)]


def report():
    """(this frame, the same frame from flat plates and trays), N/mm."""
    plate = parts.side_plate().val()                 # local Y is the robot's Z
    shelves = [parts.PRINTED[name][0]().val() for name in ("shelf_electronics", "shelf_battery", "shelf_top")]
    real = sideways(lambda z: section_inertia(plate, 1, z, 0),
                    lambda shelf, x: section_inertia(shelves[shelf], 0, x, 1))

    def flat_plate(z):
        window = any(a < z < b for a, b in parts.window_spans())
        return (P.PLATE_W - (P.WINDOW_W if window else 0)) * P.PLATE_T ** 3 / 12

    flat = sideways(flat_plate, lambda shelf, x: P.SHELF_DEPTH * P.SHELF_T ** 3 / 12)
    return real, flat
