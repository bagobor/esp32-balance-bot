#!/usr/bin/env python3
"""Regenerates every printed part, runs the sanity checks and renders the
assembly-guide pictures.

    python hardware/cad/build.py            # everything
    python hardware/cad/build.py --no-render
    python hardware/cad/build.py --out /tmp/try    # write somewhere else

Outputs: hardware/stl/*.stl, hardware/step/*.step, docs/img/*.png,
simulator/robot.bin (the assembled robot as the simulator draws it).  The
circuit board made to order is drawn in KiCad: hardware/kicad/export.py checks
it and writes its files.
Exit code is non-zero if a check fails.
"""
import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cadquery as cq  # noqa: E402

import assembly  # noqa: E402
import checks  # noqa: E402
import params as P  # noqa: E402
import parts  # noqa: E402
import asmmesh  # noqa: E402
import simmesh  # noqa: E402
import soldermesh  # noqa: E402
import stiffness  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


def export(name, wp, stl_dir, step_dir):
    stl, step = stl_dir / f"{name}.stl", step_dir / f"{name}.step"
    cq.exporters.export(wp, str(stl), tolerance=0.01, angularTolerance=0.1)
    cq.exporters.export(wp, str(step))
    # the STEP header carries a timestamp; pin it so rebuilds do not show up as git changes
    text = step.read_text()
    step.write_text(re.sub(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", "2000-01-01T00:00:00", text, count=1))
    return stl


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=REPO, help="output root (default: the repository)")
    ap.add_argument("--no-render", action="store_true", help="skip the PNG illustrations")
    ap.add_argument("--no-checks", action="store_true", help="skip the assembly interference checks")
    args = ap.parse_args()

    stl_dir, step_dir, img_dir = args.out / "hardware/stl", args.out / "hardware/step", args.out / "docs/img"
    for d in (stl_dir, step_dir):
        d.mkdir(parents=True, exist_ok=True)
    failures = []
    t0 = time.time()

    print(f"CadQuery {cq.__version__}; motor length {P.MOTOR_LENGTH:g}, tyre OD {P.TIRE_OD:g}, "
          f"plate {P.PLATE_T:g}, hole compensation {P.PRINT_HOLE_COMP:g}")

    # -- printed parts ------------------------------------------------------
    print("\nPrinted parts (print orientation, mm / cm3)")
    print(f"  {'part':18s} {'qty':>3s}  {'X':>6s} {'Y':>6s} {'Z':>6s}  {'cm3':>7s}  "
          f"{'watertight':10s} {'bodies':>6s} {'tris':>6s}  {'overhang mm2':>12s}")
    total = 0.0
    for name, (builder, qty, material, note) in parts.PRINTED.items():
        wp = builder()
        solid = wp.val()
        stl = export(name, wp, stl_dir, step_dir)
        r = checks.mesh_report(stl, solid.Volume())
        total += qty * r["volume_cm3"]
        x, y, z = r["size"]
        print(f"  {name:18s} {qty:3d}  {x:6.1f} {y:6.1f} {z:6.1f}  {r['volume_cm3']:7.2f}  "
              f"{'yes' if r['watertight'] else 'NO':10s} {r['bodies']:6d} {r['triangles']:6d}  "
              f"{r['overhang_mm2']:12.1f}")
        if not (r["ok"] and solid.isValid() and len(solid.Solids()) == 1):
            failures.append(f"mesh check failed for {name}: {r}")
    print(f"  total printed volume for one robot: {total:.1f} cm3")

    # -- design rules -------------------------------------------------------
    print("\nDesign rules")
    for text, value, ok in checks.design_rules():
        shown = ", ".join(f"{v:g}" for v in value) if isinstance(value, tuple) else f"{value:g}"
        print(f"  {'ok  ' if ok else 'FAIL'} {text}: {shown}")
        if not ok:
            failures.append(f"design rule: {text} = {shown}")
    rules = checks.design_rules()
    if rules[0][1] != rules[1][1]:
        failures.append("shelf flange holes do not line up with the side-plate holes")

    # -- assembly -----------------------------------------------------------
    items = assembly.build()
    if not args.no_checks:
        print("\nAssembly interference (boolean intersection of every overlapping pair)")
        unexpected, intended, pairs = checks.interference(items)
        print(f"  {len(items)} solids, {pairs} candidate pairs checked")
        for a, b, v in intended:
            print(f"  intended  {a} / {b}: {v:.0f} mm3 (TPU tyre stretched onto the rim seat)")
        for a, b, v in unexpected:
            print(f"  COLLISION {a} / {b}: {v:.2f} mm3")
            failures.append(f"interference {a} / {b}: {v:.2f} mm3")
        if not unexpected:
            print("  no unintended interference")

        print("\nClearances (mm)")
        for text, value in checks.clearances(items):
            print(f"  {value:6.2f}  {text}")

    lo, hi = checks.overall(items)
    print("\nAssembled robot (mm)")
    print(f"  width  (X) {hi[0] - lo[0]:6.1f}   {lo[0]:.1f} .. {hi[0]:.1f}")
    print(f"  depth  (Y) {hi[1] - lo[1]:6.1f}   {lo[1]:.1f} .. {hi[1]:.1f}")
    print(f"  height (Z) {hi[2] - P.GROUND_Z:6.1f}   ground {P.GROUND_Z:.1f} .. {hi[2]:.1f} "
          f"(frame top at {P.PLATE_Z_MAX:g}, {P.PLATE_Z_MAX - P.GROUND_Z:g} above ground)")

    print("\nFasteners")
    for part, n in assembly.fastener_counts(items).items():
        print(f"  {n:3d} x {part}")

    # -- stiffness ----------------------------------------------------------
    real, flat = stiffness.report()
    print("\nSideways stiffness (push at the top shelf, wheels on the floor, joints taken as rigid)")
    print(f"  {real:5.1f} N/mm  this frame")
    print(f"  {flat:5.1f} N/mm  the same frame from flat plates and flat trays")

    # -- the simulator's model ----------------------------------------------
    print("\nSimulator model")
    print("  " + simmesh.write(items, args.out / "simulator/robot.bin"))
    print("\nAssembly page's parts")
    print("  " + asmmesh.write(items, args.out / "assembly3d/parts.bin"))
    print("  " + soldermesh.write(args.out / "assembly3d/board.bin"))

    # -- pictures -----------------------------------------------------------
    if not args.no_render:
        import illustrations
        print("\nRendering")
        illustrations.render_all(items, img_dir)
        import diagrams
        print("\nDrawing the wiring and board pictures")
        diagrams.render_all(img_dir)

    print(f"\nDone in {time.time() - t0:.0f} s")
    if failures:
        print("\nFAILED CHECKS:")
        for f in failures:
            print("  - " + f)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
