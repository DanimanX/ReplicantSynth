#!/usr/bin/env python3
"""Generate JLCPCB manufacturing package for ReplicantSynth v1.0 into hardware/jlcpcb/:
  - ReplicantSynth_v1.0_6L_gerbers.zip (6-layer Gerbers + PTH/NPTH Excellon drills)
  - bom_jlcpcb.csv  (JLCPCB PCBA BOM with LCSC part numbers — grouped by LCSC# to avoid duplicate warnings)
  - cpl_jlcpcb.csv  (JLCPCB Pick & Place / CPL — 100% Top-Side SMD!)
  - drc_report.json (KiCad DRC snapshot)

Usage (KiCad Python):
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/gen_jlcpcb.py
"""
import csv, json, re, shutil, subprocess, sys, tempfile, zipfile
from collections import defaultdict
from pathlib import Path
if sys.platform == "darwin":
    import wx
    _app = wx.App()
import pcbnew

ROOT = Path(__file__).resolve().parent.parent
HW = ROOT / "hardware" / "synth"
PCB = HW / "replicant_synth.kicad_pcb"
OUT = ROOT / "hardware" / "jlcpcb"
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
if not Path(CLI).exists():
    CLI = "kicad-cli"

LCSC_MAP = {
    # Active ICs (only 5 ICs total! U2 is consigned in user's JLCPCB My Parts)
    "RK3566": ("RK3566", "C2943786"),
    "CXDB4CBAM-MK-A": ("CXDB4CBAM-MK-A", "C20598565"),
    "RK817-5": ("RK817-5", "C5179490"),
    "TLP2361": ("TLP2361(TPL,E", "C107626"),
    "SN74LVC1G17DBV": ("SN74LVC1G17DBVR", "C19829662"),
    # Diodes (JLCPCB Basic — shared by MIDI IN + all 24 key matrix diodes!)
    "1N4148WS": ("1N4148WS", "C2128"),
    # Crystals
    "24 MHz": ("X322524MLB4SI", "C5210646"),
    "32.768 kHz": ("Q13FC1350000400", "C32346"),  # Seiko Epson FC-135 32.768kHz 12.5pF SMD3215-2P (3.2x1.5mm)
    # Connectors & Switches (100% SMD Top-Side! Audio Out shares MIDI TRS jack feeder!)
    "USB-C": ("TYPE-C-31-M-12", "C165948"),
    "microSD": ("DM3AT-SF-PEJM5", "C114218"),
    "MIDI IN TRS-A": ("SJ-3523-SMT-TR", "C4991872"),
    "MIDI OUT TRS-A": ("SJ-3523-SMT-TR", "C4991872"),
    "AUDIO OUT STEREO": ("SJ-3523-SMT-TR", "C4991872"),
    "POWER": ("TS-1187A-B-A-B", "C318884"),
    # Inductors
    "0.47uH 2.5A": ("VLS252010HBX-R47M-1", "C88530"),
    "0.47uH 3A": ("VLS252010HBX-R47M-1", "C88530"),
    "0.47uH 4A": ("VLS252010HBX-R47M-1", "C88530"),
    "0.47uH 5A": ("SLW252012PR47MST", "C207864"),
    # Capacitors (JLCPCB Basic Parts)
    "100nF": ("CL05B104KO5NNNC", "C1525"),
    "12pF": ("CL05C120JB5NNNC", "C1547"),
    "22pF": ("CL05C220JB5NNNC", "C1555"),
    "1uF": ("CL10A105KB8NNNC", "C15849"),
    "2.2uF": ("CL10A225KP8NNNC", "C23630"),
    "4.7uF": ("CL10A475KP8NNNC", "C19666"),
    "10uF": ("CL10A106KP8NNNC", "C19702"),
    "22uF": ("CL10A226MQ8NRNC", "C59461"),
    # Resistors (0402 JLCPCB Basic Parts)
    "100k": ("0402WGF1003TCE", "C25741"),
    "10k": ("0402WGF1002TCE", "C25744"),
    "10k 1%": ("0402WGF1002TCE", "C25744"),
    "10m 1%": ("HoCS0402-1/4W-10mR-1%", "C3024467"),
    "22k": ("0402WGF2202TCE", "C25768"),
    "240R 1%": ("0402WGF2400TCE", "C25094"),
    "3.74k 1%": ("0402WGF3741TCE", "C15172"),
    "33k": ("0402WGF3302TCE", "C25779"),
    "4.7k": ("0402WGF4701TCE", "C25900"),
    "5.1k": ("0402WGF5101TCE", "C25905"),
    "10R": ("0402WGF100JTCE", "C25077"),
    "33R": ("0402WGF330JTCE", "C25105"),
    "330R": ("0402WGF3300TCE", "C25104"),
}
# All 24 tactile keys map to JLCPCB Basic TS-1187A-B-A-B (C318884)
for _i in range(1, 17):
    LCSC_MAP[f"STEP_{_i}"] = ("TS-1187A-B-A-B", "C318884")
for _k in ("PLAY", "STOP", "REC", "FUNC", "TRACK", "PAGE", "PAT", "MOD"):
    LCSC_MAP[_k] = ("TS-1187A-B-A-B", "C318884")


def natural_key(ref: str):
    m = re.match(r"([A-Za-z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        export(Path(tmp))


def export(tmp: Path):
    gerb_dir = tmp / "gerbers"
    gerb_dir.mkdir()
    erc_json = tmp / "erc.json"
    subprocess.run([CLI, "sch", "erc", "--severity-all", "--format", "json",
                    "-o", str(erc_json), str(PCB.with_suffix(".kicad_sch"))], check=True)
    erc = json.loads(erc_json.read_text())
    erc_real = [v for s in erc.get("sheets", []) for v in s.get("violations", [])
                if v.get("type") not in ("lib_symbol_issues", "footprint_link_issues")]
    if erc_real:
        raise SystemExit(f"Schematic ERC failed: {len(erc_real)} violations. Review {erc_json}")
    board_path = tmp / PCB.name
    for source in HW.glob("*.kicad_*"):
        if source.suffix in (".kicad_pcb", ".kicad_pro", ".kicad_sch", ".kicad_dru"):
            shutil.copy2(source, tmp / source.name)
    for name in ("fp-lib-table", "sym-lib-table", "rr.kicad_sym", "rr.pretty"):
        (tmp / name).symlink_to(HW / name)

    report = OUT / "drc_report.json"
    subprocess.run([CLI, "pcb", "drc", "--schematic-parity", "--severity-all",
                    "--all-track-errors", "--refill-zones", "--save-board",
                    "--format", "json", "-o", str(report), str(board_path)], check=True)
    checks = json.loads(report.read_text())
    errs = [v for v in checks["violations"] if v.get("type") != "lib_footprint_issues"]
    if checks["unconnected_items"] or checks["schematic_parity"] or errs:
        raise SystemExit(f"PCB preflight failed: {len(checks['unconnected_items'])} unconn, "
                         f"{len(checks['schematic_parity'])} parity, {len(errs)} DRC violations. Review {report}")

    b = pcbnew.LoadBoard(str(board_path))

    # 1. Export 6-layer Gerbers (JLCPCB-compatible Protel naming)
    layers = "F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
    subprocess.run([
        CLI, "pcb", "export", "gerbers",
        "--layers", layers,
        "--use-drill-file-origin",
        "--subtract-soldermask",
        "--no-x2",
        "-o", str(gerb_dir),
        str(board_path),
    ], check=True)

    # 2. Export Excellon drill files
    subprocess.run([
        CLI, "pcb", "export", "drill",
        "--format", "excellon",
        "--excellon-units", "mm",
        "--drill-origin", "plot",
        "-o", str(gerb_dir) + "/",
        str(board_path),
    ], check=True)

    zip_path = OUT / "ReplicantSynth_v1.0_6L_gerbers.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(gerb_dir.iterdir()):
            if f.is_file():
                zf.write(f, f.name)
    print(f"Created {zip_path} ({zip_path.stat().st_size / 1024:.1f} KB, {len(list(gerb_dir.iterdir()))} files)")

    # 3. Generate JLCPCB BOM (grouped by (mpn, lcsc, fpname) so zero duplicate-part warnings!)
    groups = defaultdict(list)
    comments = {}
    for fp in b.GetFootprints():
        if fp.IsDNP():
            continue
        if fp.GetLayer() != pcbnew.F_Cu:
            raise SystemExit(f"Non-top-side populated component found: {fp.GetReference()}")
        ref = fp.GetReference()
        val = str(fp.GetValue())
        fpname = str(fp.GetFPID().GetLibItemName())
        if val not in LCSC_MAP:
            raise SystemExit(f"Missing LCSC mapping for {ref} ({val})")
        mpn, lcsc = LCSC_MAP[val]
        key = (mpn, lcsc, fpname)
        groups[key].append(ref)
        comments.setdefault(key, val if len(groups[key]) == 1 else mpn)

    bom_path = OUT / "bom_jlcpcb.csv"
    with bom_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "Manufacturer Part", "LCSC Part #", "Qty"])
        for key in sorted(groups.keys(), key=lambda k: (k[2], k[0])):
            mpn, lcsc, fpname = key
            refs_sorted = sorted(groups[key], key=natural_key)
            w.writerow([comments[key], ",".join(refs_sorted), fpname, mpn, lcsc, len(refs_sorted)])
    print(f"Created {bom_path} ({len(groups)} unique BOM lines, {sum(len(v) for v in groups.values())} placed parts)")

    # 4. Export Top-Side-Only CPL
    raw_pos = tmp / "positions.csv"
    subprocess.run([
        CLI, "pcb", "export", "pos",
        "--format", "csv",
        "--units", "mm",
        "--side", "front",
        "--exclude-dnp",
        "--use-drill-file-origin",
        "-o", str(raw_pos),
        str(board_path),
    ], check=True)

    # JLCPCB CPL origin/rotation corrections (KiCad footprint origin vs JLCPCB pick-and-place centroid)
    #   J4 (TYPE-C-31-M-12 / C165948): KiCad origin is 3.67 mm forward of JLCPCB shell centroid (at rot=180 -> dy=-3.67 mm)
    #   J2, J7, J8 (SJ-3523-SMT-TR / C4991872): JLCPCB zero-orientation is -90 deg relative to KiCad -> +90 deg CCW
    CPL_FIXES = {
        "J4": (0.0, -3.67, 0.0),
        "J2": (0.0, 0.0, 90.0),
        "J7": (0.0, 0.0, 90.0),
        "J8": (0.0, 0.0, 90.0),
    }

    cpl_path = OUT / "cpl_jlcpcb.csv"
    rows = 0
    with raw_pos.open("r", newline="") as fin, cpl_path.open("w", newline="") as fout:
        r = csv.DictReader(fin)
        w = csv.writer(fout)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in r:
            ref = row["Ref"]
            dx, dy, drot = CPL_FIXES.get(ref, (0.0, 0.0, 0.0))
            x = float(row["PosX"]) + dx
            y = float(row["PosY"]) + dy
            rot = (float(row["Rot"]) + drot) % 360.0
            w.writerow([ref, f"{x:.4f}mm", f"{y:.4f}mm", "Top", f"{rot:.1f}"])
            rows += 1
    print(f"Created {cpl_path} ({rows} Top-Side placements)")

    with cpl_path.open() as f:
        placed = [row["Designator"] for row in csv.DictReader(f)]
    if sorted(placed) != sorted(ref for group in groups.values() for ref in group):
        raise SystemExit("BOM and CPL designators differ")


if __name__ == "__main__":
    main()
