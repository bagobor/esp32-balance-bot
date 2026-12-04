"""Checks the KiCad project and writes everything that is ordered from it.

    python3 hardware/kicad/export.py                # checks, order files, pictures
    python3 hardware/kicad/export.py --check-only   # the checks alone (what CI runs)
    python3 hardware/kicad/export.py --no-pictures  # without the 3D pictures

The board is drawn in KiCad: balance-bot.kicad_pcb and balance-bot.kicad_sch
here are the source.  This script only runs kicad-cli (KiCad 10) on them:

  1. On a copy of the project it refills the zones (the ground and the
     teardrops) and runs the design rule check with the schematic parity
     check, and the electrical rules check on the schematic.  Anything they
     report stops the script, warnings too.
  2. It checks the board's size and its four mounting holes against
     hardware/cad/params.py, which the printed parts are made to.
  3. It writes into hardware/pcb/:
       gerbers/                     the copper, mask, paste, silkscreen and
                                    outline Gerbers and the two drill files
       balance-bot-pcb-revN.zip     those, to upload to a board house
       assembly/
         balance-bot-bom-jlcpcb-revN.csv    the parts a machine places, with
                                            their JLCPCB (LCSC) numbers
         balance-bot-placement-revN.csv     where those go (JLCPCB's CPL)
         balance-bot-bom-revN.csv           every part, in PCBWay's columns
         balance-bot-assembly-revN.svg      where each part goes
     N is the revision in the board's title block (File > Board Setup >
     Title block, or Page Settings): raise it when the copper changes.
  4. It renders docs/img/pcb_top.png, pcb_bottom.png and pcb_3d.png.

Only the standard library: it runs with any Python 3.9 or newer.
"""
import argparse
import csv
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
NAME = "balance-bot"
PCB_OUT = REPO / "hardware" / "pcb"
IMG = REPO / "docs" / "img"
GERBER_LAYERS = "F.Cu,B.Cu,F.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"

# What is not soldered onto the board, so has no symbol: listed in the full
# parts list as "do not supply".  The 5 V converter (U5) has a symbol, marked
# DNP, because its pads are on the board.
LEFT_TO_BUILDER = [
    ("U1", "ESP32-S3-DevKitC-1, plugs into J1 and J2"),
    ("U2", "left stepper driver, plugs into J3 and J4"),
    ("U3", "right stepper driver, plugs into J5 and J6"),
    ("U4", "MPU6050 board (GY-521), soldered onto J10 by the builder"),
    ("F1", "blade fuse ATO/ATC 5 A (Littelfuse 0287005.L), pushed into XF1 by the builder"),
]
# KiCad's footprint at 0 degrees versus JLCPCB's: the DIP switch's KiCad
# footprint has its rows of pins along y with pin 1 at the top left;
# JLCPCB's has them along x with pin 1 at the right of the upper row (seen
# in JLCPCB's placement preview, 3 December 2026).  The others agree.
JLC_TURN = {"SW_DIP_SPSTx04_SMD_P2.54mm_W8.89mm_YE_DSIC04LSGET": 90}


def kicad_cli():
    for c in (os.environ.get("KICAD_CLI"), shutil.which("kicad-cli"),
              "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"):
        if c and Path(c).exists():
            return c
    sys.exit("kicad-cli not found: install KiCad 10 or set KICAD_CLI")


def run(cli, *args):
    r = subprocess.run([cli, *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"kicad-cli {' '.join(map(str, args[:3]))} failed:\n{r.stdout}{r.stderr}")
    return r.stdout


def revision(pcb):
    m = re.search(r'\(rev "([^"]*)"\)', pcb.read_text(encoding="utf-8"))
    if not m or not m.group(1):
        sys.exit("the board's title block has no revision")
    return m.group(1)


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------
def rule_checks(cli, work):
    pcb, sch = work / f"{NAME}.kicad_pcb", work / f"{NAME}.kicad_sch"
    run(cli, "pcb", "drc", "--refill-zones", "--save-board", "--schematic-parity", "--severity-all",
        "--format", "json", "-o", work / "drc.json", pcb)
    run(cli, "sch", "erc", "--severity-all", "--format", "json", "-o", work / "erc.json", sch)
    drc = json.loads((work / "drc.json").read_text())
    erc = json.loads((work / "erc.json").read_text())
    found = ([f"DRC {v['severity']}: {v['description']}: " + "; ".join(i["description"] for i in v["items"])
              for v in drc["violations"]]
             + [f"DRC unconnected: " + "; ".join(i["description"] for i in v["items"]) for v in drc["unconnected_items"]]
             + [f"parity: {v['description']}: " + "; ".join(i["description"] for i in v["items"])
                for v in drc.get("schematic_parity", [])]
             + [f"ERC {v['severity']}: {v['description']}" for s in erc["sheets"] for v in s["violations"]])
    return found


def numbers(path, pattern):
    return [tuple(float(v) for v in m) for m in re.findall(pattern, path.read_text())]


def shape_checks(gerbers):
    """The outline and the mounting holes against params.py (the printed parts' numbers)."""
    sys.path.insert(0, str(REPO / "hardware" / "cad"))
    import params as P  # noqa: E402  plain numbers, no CadQuery

    out = []
    edge = gerbers / f"{NAME}-Edge_Cuts.gm1"
    fmt = re.search(r"%FSLAX(\d)(\d)Y", edge.read_text())
    scale = 10 ** int(fmt.group(2))
    xy = [(x / scale, y / scale) for x, y in numbers(edge, r"X(-?\d+)Y(-?\d+)D0[12]")]
    xs, ys = [p[0] for p in xy], [p[1] for p in xy]
    size = (max(xs) - min(xs), max(ys) - min(ys))
    out.append((f"outline {P.FAB_PCB_L} x {P.FAB_PCB_W} mm", f"{size[0]:.2f} x {size[1]:.2f} mm",
                abs(size[0] - P.FAB_PCB_L) < 0.05 and abs(size[1] - P.FAB_PCB_W) < 0.05))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    npth = gerbers / f"{NAME}-NPTH.drl"
    holes = [(x - cx, y - cy) for x, y in numbers(npth, r"\nX(-?[\d.]+)Y(-?[\d.]+)")]
    want = [(sx * P.PCB_HOLE_DX / 2, sy * P.PCB_HOLE_DY / 2) for sx in (-1, 1) for sy in (-1, 1)]
    off = max((min(math.dist(w, h) for h in holes) for w in want), default=math.inf) if holes else math.inf
    out.append((f"mounting holes on {P.PCB_HOLE_DX} x {P.PCB_HOLE_DY} mm", f"{len(holes)} holes, worst {off:.3f} mm off",
                len(holes) == 4 and off < 0.05))
    return out


# ---------------------------------------------------------------------------
# Order files
# ---------------------------------------------------------------------------
def fabrication(cli, work, rev):
    gerbers = PCB_OUT / "gerbers"
    shutil.rmtree(gerbers, ignore_errors=True)
    gerbers.mkdir(parents=True)
    pcb = work / f"{NAME}.kicad_pcb"
    run(cli, "pcb", "export", "gerbers", "-l", GERBER_LAYERS, "--use-drill-file-origin", "--subtract-soldermask",
        "-o", gerbers, pcb)
    run(cli, "pcb", "export", "drill", "--format", "excellon", "--drill-origin", "plot", "--excellon-units", "mm",
        "--excellon-separate-th", "-o", f"{gerbers}/", pcb)
    for old in PCB_OUT.glob(f"{NAME}-pcb-rev*.zip"):
        old.unlink()
    files = sorted(p for p in gerbers.iterdir() if p.suffix != ".gbrjob")
    with zipfile.ZipFile(PCB_OUT / f"{NAME}-pcb-rev{rev}.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.name)
    for p in gerbers.glob("*.gbrjob"):
        p.unlink()
    return gerbers, [p.name for p in files]


def table(rows, head):
    text = io.StringIO()
    w = csv.writer(text, lineterminator="\r\n")
    w.writerow(head)
    w.writerows(rows)
    return text.getvalue()


def symbols(cli, work):
    """Every symbol's fields, one dict per reference, from KiCad's BOM export."""
    fields = ["Reference", "Value", "Footprint", "Manufacturer", "MPN", "LCSC", "Description", "Package", "Note", "${DNP}"]
    run(cli, "sch", "export", "bom", "--fields", ",".join(fields), "--labels", ",".join(f.strip("${}") for f in fields),
        "--group-by", "", "--ref-range-delimiter", "", "-o", work / "bom.csv", work / f"{NAME}.kicad_sch")
    rows = list(csv.DictReader(io.StringIO((work / "bom.csv").read_text(encoding="utf-8"))))
    out = {}
    for r in rows:
        for ref in r["Reference"].split(","):
            out[ref.strip()] = r
    return out


def natural(ref):
    m = re.match(r"([A-Z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def assembly(cli, work, rev):
    out = PCB_OUT / "assembly"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob(f"{NAME}-*-rev*.*"):
        old.unlink()
    parts = symbols(cli, work)
    fitted = {r: p for r, p in parts.items() if p["MPN"] and not p["DNP"]}
    placed = {r: p for r, p in fitted.items() if p["LCSC"]}
    # one line per maker's part number: the machine-placed ones first
    order = sorted(fitted, key=lambda r: (r not in placed, natural(r)))
    lines = {}
    for r in order:
        lines.setdefault(fitted[r]["MPN"], []).append(r)
    full, short = [], []
    for i, (mpn, refs) in enumerate(lines.items(), 1):
        p = fitted[refs[0]]
        notes = [fitted[r]["Note"] for r in refs if fitted[r]["Note"]]
        if len(set(notes)) > 1:
            note = "; ".join(f"{r}: {fitted[r]['Note']}" for r in refs if fitted[r]["Note"])
        else:
            note = notes[0] if notes else ""
        note = "; ".join(n for n in (f"LCSC {p['LCSC']}" if p["LCSC"] else "", note) if n)
        full.append([i, ",".join(refs), len(refs), p["Manufacturer"], mpn, p["Description"], p["Package"],
                     "SMD" if p["LCSC"] else "Thru-hole",
                     ("Top side. " + note[:1].upper() + note[1:]) if note else "Top side."])
        if p["LCSC"]:
            short.append([p["Description"], ",".join(refs), p["Package"], p["LCSC"]])
    empty = sorted([(r, f"{p['Description']}: {p['Note']}" if p["Note"] else p["Description"])
                    for r, p in parts.items() if p["DNP"]] + LEFT_TO_BUILDER, key=lambda e: natural(e[0]))
    for ref, what in empty:
        full.append(["", ref, 0, "", "", what, "", "", "DNS: do not supply, do not fit"])
    head = ["Item #", "Designator", "Qty", "Manufacturer", "Mfg Part #", "Description / Value",
            "Package/Footprint", "Type", "Your Instructions / Notes"]
    written = {
        f"{NAME}-bom-rev{rev}.csv": table(full, head),
        f"{NAME}-bom-jlcpcb-rev{rev}.csv": table(short, ["Comment", "Designator", "Footprint", "JLCPCB Part #"]),
    }
    # the placement of the machine-placed parts, from the corner the Gerbers measure from
    run(cli, "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "front", "--smd-only",
        "--use-drill-file-origin", "-o", work / "pos.csv", work / f"{NAME}.kicad_pcb")
    where = []
    for r in csv.DictReader(io.StringIO((work / "pos.csv").read_text(encoding="utf-8"))):
        if r["Ref"] in placed:
            turn = (float(r["Rot"]) + JLC_TURN.get(r["Package"], 0)) % 360
            where.append([r["Ref"], f"{float(r['PosX']):.4f}", f"{float(r['PosY']):.4f}", "Top", f"{turn:g}"])
    missing = sorted(set(placed) - {w[0] for w in where})
    if missing:
        sys.exit(f"no placement for {', '.join(missing)}: is it marked surface-mount in its footprint?")
    written[f"{NAME}-placement-rev{rev}.csv"] = table(sorted(where, key=lambda w: natural(w[0])),
                                                      ["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for name, text in written.items():
        (out / name).write_text(text, encoding="ascii", newline="")
    drawing = out / f"{NAME}-assembly-rev{rev}.svg"
    run(cli, "pcb", "export", "svg", "-l", "Edge.Cuts,F.Fab,F.Silkscreen", "--sp", "--cdnp", "--mode-single",
        "--page-size-mode", "2", "--exclude-drawing-sheet", "--black-and-white", "--drill-shape-opt", "2",
        "-o", drawing, work / f"{NAME}.kicad_pcb")
    return sorted(written) + [drawing.name], len(placed), len(fitted)


def pictures(cli, work):
    pcb = work / f"{NAME}.kicad_pcb"
    IMG.mkdir(parents=True, exist_ok=True)
    shots = {
        "pcb_top.png": ("--side", "top", "--quality", "high", "-w", "1600", "-h", "1100", "--zoom", "1.1"),
        "pcb_bottom.png": ("--side", "bottom", "--quality", "high", "-w", "1600", "-h", "1100", "--zoom", "1.1"),
        "pcb_3d.png": ("--side", "top", "--quality", "high", "-w", "1600", "-h", "1100", "--perspective",
                       "--rotate", "-40,0,25", "--zoom", "1.0"),
    }
    for name, args in shots.items():
        run(cli, "pcb", "render", *args, "--background", "opaque", "-o", IMG / name, pcb)
    return list(shots)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check-only", action="store_true", help="run the checks, write nothing")
    ap.add_argument("--no-pictures", action="store_true", help="skip the 3D pictures")
    a = ap.parse_args()
    cli = kicad_cli()
    print(run(cli, "version").strip(), "-", HERE)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for p in HERE.iterdir():
            if p.name.startswith(NAME) or p.name == "fp-lib-table":
                (shutil.copytree if p.is_dir() else shutil.copy2)(p, work / p.name)
        rev = revision(work / f"{NAME}.kicad_pcb")
        found = rule_checks(cli, work)
        for f in found:
            print("  " + f)
        print(f"  design rule check, parity, electrical rule check: {len(found) or 'nothing'} to report")
        # the shape checks read Gerbers: plot them into the copy for --check-only
        gerbers = work / "gerbers"
        gerbers.mkdir()
        run(cli, "pcb", "export", "gerbers", "-l", "Edge.Cuts", "--use-drill-file-origin", "-o", gerbers,
            work / f"{NAME}.kicad_pcb")
        run(cli, "pcb", "export", "drill", "--excellon-separate-th", "--drill-origin", "plot", "-o", f"{gerbers}/",
            work / f"{NAME}.kicad_pcb")
        shapes = shape_checks(gerbers)
        for rule, value, ok in shapes:
            print(f"  {'ok  ' if ok else 'FAIL'} {rule}: {value}")
        if found or not all(ok for *_x, ok in shapes):
            sys.exit("checks failed: nothing written")
        if a.check_only:
            return
        _, files = fabrication(cli, work, rev)
        print(f"  revision {rev}: {len(files)} fabrication files -> {PCB_OUT.relative_to(REPO)}/gerbers, "
              f"{NAME}-pcb-rev{rev}.zip")
        written, n_placed, n_fitted = assembly(cli, work, rev)
        print(f"  {n_fitted} parts soldered in, {n_placed} placed by machine -> "
              f"{(PCB_OUT / 'assembly').relative_to(REPO)}: {', '.join(written)}")
        if not a.no_pictures:
            print(f"  pictures -> {IMG.relative_to(REPO)}: {', '.join(pictures(cli, work))}")


if __name__ == "__main__":
    main()
