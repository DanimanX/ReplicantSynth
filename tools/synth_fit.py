"""Board-space mechanical constraints in mm. PCB Y grows toward the player."""
from pathlib import Path
import math
from sch import parse, find

PCB = Path(__file__).resolve().parents[1] / "hardware/synth/replicant_synth.kicad_pcb"
# 2.0" IPS TFT 240x320 SPI breakout module (37.50 x 58.04 mm PCB, 6.5 mm max height, 30.6 x 40.8 mm AA)
DISPLAY = (14.0, 29.87)
ACTIVE = (30.6, 40.8)
PANEL = (37.5, 58.04)
PANEL_BOTTOM = 7.2
PANEL_HEIGHT = 6.5
BODY_HEIGHT = 6.5
BORE = 3.8
KNOB = 4.95
FRONT_Z = 14.0
KNOB_LIFT = 0.6
POCKET_GAP = 0.2


def positions():
    board = parse(PCB.read_text())[0]
    parts = {}
    for fp in find(board, "footprint"):
        ref = next(p[2] for p in find(fp, "property") if p[1] == "Reference")
        x, y, *angle = map(float, find(fp, "at")[0][1:])
        if ref.startswith("ENC"):
            circles = find(fp, "fp_circle")
            u, v = map(float, find(circles[0], "center")[0][1:])
            a = math.radians(angle[0] if angle else 0)
            x, y = x + u*math.cos(a) + v*math.sin(a), y - u*math.sin(a) + v*math.cos(a)
        parts[ref] = (x, y)
    return parts


def clearance(point, size, radius):
    dx, dy = (max(0, abs(q-c)-w/2) for q, c, w in zip(point, DISPLAY, size))
    return math.hypot(dx, dy) - radius


def validate(parts):
    axes = [parts[f"ENC{i}"] for i in range(1, 9)]
    margins = {
        "Panel to encoder bore": min(clearance(p, PANEL, BORE) for p in axes),
        "Pocket edge to encoder bore": min(clearance(p, PANEL, BORE) for p in axes) - POCKET_GAP,
        "Panel top to cap underside": FRONT_Z + KNOB_LIFT - PANEL_BOTTOM - PANEL_HEIGHT,
        "Active area to rotating cap": min(clearance(p, ACTIVE, KNOB) for p in axes),
        "Panel underside to encoder body": PANEL_BOTTOM - BODY_HEIGHT,
        "Between adjacent knobs": min(math.dist(a, b) for i, a in enumerate(axes) for b in axes[:i]) - 2*KNOB,
        "Module bottom header to J9 Y alignment": 0.5 - abs((DISPLAY[1] + PANEL[1]/2 - 1.39) - parts["J9"][1]),
    }
    for name, value in margins.items():
        print(f"{name} = {value:.2f} mm")
        if value <= 0:
            raise ValueError(f"Interference: {name}")
    return margins


if __name__ == "__main__":
    validate(positions())
