"""Check the Micro HDMI prototype with KiCad 10 CLI and Python 3."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import math
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1] / "hardware"
CARD = ROOT / "hdmi" / "rr_card" / "rr_card"


def report(command, source, output, options=()):
    subprocess.run(["kicad-cli", *command, "--format", "json", "-o", str(output),
                    *options, str(source)], check=True)
    return json.loads(output.read_text())


def check_review(board):
    import csv
    import zipfile

    folder = CARD.parents[1] / "review"
    stack = board.split("(stackup", 1)[1].split("(copper_finish", 1)[0]
    total = sum(map(float, re.findall(r"\(thickness ([\d.]+)\)", stack)))
    if not math.isclose(total, 1.2) or '(thickness 1.2)' not in board.split('(layers', 1)[0]:
        raise ValueError("Check the nominal PCB thickness and layer sum")
    signals = ["HDMI_" + lane + polarity for lane in ("D0", "D1", "D2", "CLK")
               for polarity in "PN"] + ["HDMI_DET", "DDC_SCL", "HDMI_5V", "DDC_SDA"]
    expected = {f"D{i}": {"1": n, "2": "GND"} for i, n in enumerate(signals, 10)}
    expected["J1"] = {"1": "VBAT", "2": "BAT_N"}
    expected["J3"] = {"1": "HP_L", "2": "HP_R", "3": "HP_SNS", "4": "GND"}
    expected["U12"] = {"1": "USB_VBUS", "2": "GND", "3": "USB_VBUS", "6": "HDMI_5V"}
    expected["C142"] = {"1": "USB_VBUS", "2": "GND"}
    expected["C143"] = {"1": "HDMI_5V", "2": "GND"}
    populated = set()
    for block in board.split("\n\t(footprint ")[1:]:
        ref = re.search(r'\(property "Reference" "([^"]+)"', block)[1]
        if ref not in ("J5", "U11") and not re.search(r'\(attr [^)]*\bdnp\b', block):
            populated.add(ref)
        if ref in expected:
            pins = dict(re.findall(r'\(pad "([^"]+)"[^\n]*\n(?:(?!\n\t\t\)).)*?\(net "([^"]+)"', block, re.S))
            if not expected.pop(ref).items() <= pins.items():
                raise ValueError(f"Incorrect HDMI connections on {ref}")
    if not {"J1", "J3"} <= populated:
        raise ValueError("Battery and audio connectors must be fitted")
    if expected:
        raise ValueError(f"Missing HDMI components {expected}")
    with (folder / "bom_jlcpcb.csv").open() as f:
        parts = []
        for row in csv.DictReader(f):
            refs = row["Designator"].split(",")
            if not row["LCSC Part #"] or len(refs) != int(row["Qty"]):
                raise ValueError(f"Check purchase data for {refs}")
            if "J1" in refs and (row["LCSC Part #"] != "C173752" or "S2B-PH-K" not in row["Footprint"]):
                raise ValueError("J1 must use the right-angle JST-PH footprint and BOM")
            parts.extend(refs)
    with (folder / "cpl_jlcpcb.csv").open() as f:
        rows = list(csv.DictReader(f))
        placed = [row["Designator"] for row in rows]
        origins = {"J1": (54.5, -40.25, 180), "J3": (40, -50.7, 270)}
        for row in rows:
            ref = row["Designator"]
            if ref in origins:
                pose = (float(row["Mid X"].removesuffix("mm")),
                        float(row["Mid Y"].removesuffix("mm")), float(row["Rotation"]))
                if row["Layer"] != "Bottom" or pose != origins[ref]:
                    raise ValueError(f"{ref} disagrees with rear housing")
    if not sorted(placed) == sorted(parts) == sorted(populated):
        raise ValueError("Review BOM, CPL and fitted footprints")
    with zipfile.ZipFile(folder / "ReplicantRecompiledCard_HDMI_DRAFT_8L_gerbers.zip") as z:
        spec = json.loads(z.read("rr_card-job.gbrjob"))["GeneralSpecs"]
        extensions = {Path(f).suffix for f in z.namelist()}
        required = {".gtl", ".gbl", ".gm1", ".gts", ".gbs", ".gtp", ".gbp", ".gto", ".gbo", ".drl"}
        required.update(f".g{i}" for i in range(1, 7))
        if z.testzip() or not required <= extensions or spec["LayerNumber"] != 8 or spec["BoardThickness"] != 1.2:
            raise ValueError("Review Gerber package and stack")
    print(f"12 TVS, U12, 8 layers, {total:.2f} mm, {len(parts)} fitted parts checked")


def check():
    with TemporaryDirectory() as temp:
        out = Path(temp) / "report.json"
        report(["pcb", "drc"], CARD.with_suffix(".kicad_pcb"), out,
               ["--refill-zones", "--schematic-parity", "--all-track-errors", "--exit-code-violations"])
        for project in [ROOT / "rr_card" / "rr_card", CARD]:
            erc = report(["sch", "erc"], project.with_suffix(".kicad_sch"), out,
                         ["--severity-error", "--exit-code-violations"])
            if erc.get("sheets") is None:
                raise ValueError("Unexpected ERC report format")

    # KiCad 10 writes one segment/via per top-level block. Count planar length
    # separately from via barrels so different layer transitions stay visible.
    board = CARD.with_suffix(".kicad_pcb").read_text()
    check_review(board)
    lengths, vias = {}, {}
    for block in re.split(r"(?m)^\t\(", board):
        net = re.search(r'\(net "(HDMI_(?:CLK|D[012])[PN])"\)', block)
        if not net:
            continue
        n = net[1]
        if block.startswith("via\n"):
            vias[n] = vias.get(n, 0) + 1
        elif block.startswith("segment\n"):
            a, b = [tuple(map(float, v.split())) for v in
                    re.findall(r"\((?:start|end) ([^)]+)\)", block)]
            lengths[n] = lengths.get(n, 0) + math.dist(a, b)
        elif block.startswith("arc\n"):
            raise ValueError(f"Arc length calculation required for {n}")
    for pair in ["CLK", "D0", "D1", "D2"]:
        p, n = [f"HDMI_{pair}{polarity}" for polarity in "PN"]
        skew = abs(lengths[p] - lengths[n])
        print(f"{pair}: P {lengths[p]:.4f} mm, N {lengths[n]:.4f} mm, "
              f"delta {skew:.4f} mm, vias {vias.get(p, 0)}/{vias.get(n, 0)}")
        if skew > 0.05 or vias.get(p, 0) != vias.get(n, 0):
            raise ValueError(f"Review pair geometry for {pair}")


if __name__ == "__main__":
    check()
