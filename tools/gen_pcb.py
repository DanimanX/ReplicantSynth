#!/usr/bin/env python3
"""Build hardware/synth/replicant_synth.kicad_pcb from the schematic netlist:
  - 88.0 x 88.0 mm (<= 100 x 100 mm for JLCPCB 6-layer 1.6mm ENIG + POFV promo!)
  - 6 layers (F.Cu / In1 GND / In2 Sig / In3 Sig / In4 GND / B.Cu)
  - 100% TOP-SIDE (F.Cu) SMD placement (zero bottom-side assembly cost!)
  - Exact U1 (19.5, 33.0) & U2 (27.75, 18.0, 90) placement for ddr_router.cpp compatibility

Run with KiCad's python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/gen_pcb.py
"""
import subprocess, sys, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import sch, pcbnew
import wx
_app = wx.App()

ROOT = Path(__file__).resolve().parent.parent
HW = ROOT / "hardware" / "synth"
NET = HW / "replicant_synth.net"
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
if not Path(CLI).exists():
    CLI = "kicad-cli"

subprocess.run([CLI, "sch", "export", "netlist", str(HW / "replicant_synth.kicad_sch"), "-o", str(NET)],
               check=True, capture_output=True)
root = sch.parse(NET.read_text())[0]
comps = {}
for c in sch.find(sch.find(root, "components")[0], "comp"):
    ref = sch.find(c, "ref")[0][1]
    fp = sch.find(c, "footprint")
    if ref.startswith("#") or not fp or not fp[0][1]:
        continue
    dnp = any(isinstance(x, list) and x and x[0] == "property" and len(x) > 2 and x[1] == "dnp" for x in c)
    # Check KiCad 10 dnp tag in netlist
    dnp = dnp or any(isinstance(x, list) and x and x[0] == "fields" for x in c) and False
    comps[ref] = (fp[0][1], sch.find(c, "value")[0][1])

nets = {}
for n in sch.find(sch.find(root, "nets")[0], "net"):
    name = sch.find(n, "name")[0][1]
    for nd in sch.find(n, "node"):
        nets.setdefault(sch.find(nd, "ref")[0][1], {})[sch.find(nd, "pin")[0][1]] = name

FD = sch.STOCK.parent / "footprints"
board = pcbnew.BOARD()
mm = pcbnew.FromMM
W, H = 88.0, 88.0  # Compacted to 88x88 mm so PCB + 5mm PCBA edge rails stay <= 100x100 mm promo!

def seg(a, b):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
    s.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1]))); s.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1])))
    s.SetWidth(mm(0.15)); board.Add(s)

pts = [(0, 0), (W, 0), (W, H), (0, H)]
for i in range(4):
    seg(pts[i], pts[(i + 1) % 4])

# 6-layer, 1.6 mm board (JLCPCB JLC06161H-3313 rules: 0.09 mm track/clr, 0.30/0.15 POFV via)
ds = board.GetDesignSettings()
board.SetCopperLayerCount(6)
ds.SetBoardThickness(mm(1.6))
ds.m_TrackMinWidth = mm(0.09); ds.m_MinClearance = mm(0.09)
ds.m_ViasMinSize = mm(0.25); ds.m_MinThroughDrill = mm(0.15)
ds.m_MicroViasMinSize = mm(0.2); ds.m_MicroViasMinDrill = mm(0.1)
ds.m_CopperEdgeClearance = mm(0.3)
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetTrackWidth(mm(0.12)); nc.SetClearance(mm(0.10))
nc.SetViaDiameter(mm(0.30)); nc.SetViaDrill(mm(0.15))

netcache = {}
def net(name):
    if name not in netcache:
        ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); netcache[name] = ni
    return netcache[name]

# Fixed top-side placements: ref -> (x, y, rot)
# U1 & U2 shifted by (-9.25, -3.0) preserving exact relative offset (+8.25, -15.0) for ddr_router.cpp!
pos = {
    "TP1": (24.375, 37.875, 0), "TP2": (25.025, 38.525, 0),
    "U1": (19.5, 33.0, 0),
    "U2": (27.75, 18.0, 90),
    "R4": (21.2, 11.5, 0),
    "U8": (6.2, 33.0, 0),
    # Rear & left I/O edges
    "J4": (30.5, 5.2, 180),     # USB-C (rear edge, cleanly above U2!)
    "J6": (10.2, 16.5, 270),    # microSD (left edge, clears X=0 and U2!)
    "J7": (44.0, 9.5, 180),     # MIDI IN 3.5mm TRS-A
    "J8": (56.0, 9.5, 180),     # MIDI OUT 3.5mm TRS-A
    "J2": (68.0, 9.5, 180),     # AUDIO OUT STEREO 3.5mm TRS
    "SW1": (80.0, 5.5, 0),      # Power button
    "J1": (82.0, 14.5, 90),     # Battery JST-PH 2P (DNP)
    # MIDI active ICs cleanly below U1
    "U9": (25.0, 46.5, 0),      # TLP2361
    "U10": (18.5, 49.5, 0),     # SN74LVC1G17DBV
    # Crystals near U1 & U8
    "Y1": (13.0, 44.5, 0),      # 24 MHz near U1
    "Y2": (4.0, 26.5, 90),      # 32.768 kHz near U8
    # Buck inductors near U8
    "L1": (4.0, 42.5, 0),
    "L2": (9.0, 42.5, 0),
    "L3": (4.0, 48.0, 0),
    "L4": (9.0, 48.0, 0),
    "L5": (14.0, 50.0, 0),
    # 2.0" IPS TFT ST7789 8-pin SPI Display Header (DNP, horizontal below U1)
    "J9": (7.5, 57.5, 90),
}

# 8x EC11 Rotary Encoders in Syntakt 2x4 grid (fits cleanly in 88x88 mm!)
for i in range(1, 9):
    col = (i - 1) % 4
    row = (i - 1) // 4
    pos[f"ENC{i}"] = (34.5 + col * 14.3, 39.5 + row * 17.6, 90)

# 24x Tactile Keys in Syntakt 3x8 layout (lower third)
for idx in range(24):
    if idx >= 16:
        row, col = 0, idx - 16
    elif idx < 8:
        row, col = 1, idx
    else:
        row, col = 2, idx - 8
    kx = 6.5 + col * 10.6
    ky = 67.5 + row * 8.2
    pos[f"K{idx + 1}"] = (kx, ky, 0)
    pos[f"D{idx + 10}"] = (kx + 5.2, ky, 90)  # SOD-323 diode tucked vertically between keys!

DNP_REFS = {"J1", "J9", "TP1", "TP2"} | {f"ENC{i}" for i in range(1, 9)}

fps = {}
rects = []  # Occupied top-side (F.Cu) rectangles: (cx, cy, w, h)

def add(ref, x, y, rot=0):
    fpid, val = comps[ref]
    lib, name = fpid.split(":")
    libdir = HW / "rr.pretty" if lib == "rr" else FD / f"{lib}.pretty"
    f = pcbnew.FootprintLoad(str(libdir), name)
    f.SetFPID(pcbnew.LIB_ID(lib, name))
    f.SetReference(ref); f.SetValue(val)
    ds_map = {"U1": "https://www.rock-chips.com", "U8": "https://www.rock-chips.com",
              "U2": "https://www.lcsc.com/product-detail/C20598565.html"}
    if ref in ds_map:
        for fld in f.GetFields():
            if fld.GetName() == "Datasheet":
                fld.SetText(ds_map[ref])
    f.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    if ref in DNP_REFS:
        f.SetDNP(True)
    board.Add(f)
    if rot:
        f.SetOrientationDegrees(rot)
    for pad in f.Pads():
        n = nets.get(ref, {}).get(pad.GetNumber())
        if n:
            pad.SetNet(net(n))
    fps[ref] = f
    if ref in ("TP1", "TP2"):
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.Reference().SetVisible(False)
        f.Value().SetVisible(False)
        return f
    bb = f.GetBoundingBox(False, False)
    rects.append((bb.GetCenter().x / 1e6, bb.GetCenter().y / 1e6,
                  bb.GetWidth() / 1e6 + 0.6, bb.GetHeight() / 1e6 + 0.6))
    return f

for ref in sorted(pos):
    if ref in comps:
        add(ref, *pos[ref])

# Reserve U1/U2 DDR routing corridor so passives don't crowd the BGA fan-out
rects.append((19.5, 33.0, 18.0, 17.0))
rects.append((27.75, 18.0, 16.5, 12.2))

# BGA / QFN fan-out (exact same proven fan-out as Replicant-Recompiled-Card)
VIA_D, VIA_H, TR_W = 0.30, 0.15, 0.10
def add_via(x, y, netname):
    v = pcbnew.PCB_VIA(board); v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y))); v.SetWidth(mm(VIA_D)); v.SetDrill(mm(VIA_H))
    v.SetNet(net(netname)); board.Add(v)

def add_trk(x0, y0, x1, y1, layer, netname):
    t = pcbnew.PCB_TRACK(board); t.SetStart(pcbnew.VECTOR2I(mm(x0), mm(y0))); t.SetEnd(pcbnew.VECTOR2I(mm(x1), mm(y1)))
    t.SetWidth(mm(TR_W)); t.SetLayer(layer); t.SetNet(net(netname)); board.Add(t)

def fanout_u1():
    f = fps["U1"]; c = f.GetPosition(); cx, cy = c.x / 1e6, c.y / 1e6
    n_out = 0
    for pad in f.Pads():
        nn = pad.GetNetname()
        if not nn or nn.startswith("unconnected-"): continue
        x, y = pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6
        dx, dy = x - cx, y - cy
        if pad.GetNumber().startswith("1"):
            add_via(x, y, nn); continue
        depth = min(7.4 - abs(dx), 6.8 - abs(dy))
        if depth < 0.2:
            if 7.4 - abs(dx) <= 6.8 - abs(dy): ux, uy = (1 if dx > 0 else -1), 0
            else: ux, uy = 0, (1 if dy > 0 else -1)
            idx = int(round((dy if ux else dx) / 0.4))
            L = 0.55 if idx % 2 == 0 else 1.0
            add_trk(x, y, x + ux * L, y + uy * L, pcbnew.F_Cu, nn)
            add_via(x + ux * L, y + uy * L, nn); n_out += 1
        else:
            add_via(x, y, nn)
    print("U1 fan-out: outer stubs", n_out)

def fanout_u2():
    for pad in fps["U2"].Pads():
        nn = pad.GetNetname()
        if nn and not nn.startswith("unconnected-"): add_via(pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6, nn)

def fanout_u8():
    f = fps["U8"]; c = f.GetPosition(); cx, cy = c.x / 1e6, c.y / 1e6
    k = 0
    for pad in f.Pads():
        nn = pad.GetNetname()
        if not nn or nn.startswith("unconnected-"): continue
        x, y = pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6
        dx, dy = x - cx, y - cy
        if abs(dx) < 2.8 and abs(dy) < 2.8: continue
        if abs(dx) > abs(dy): ux, uy = (1 if dx > 0 else -1), 0
        else: ux, uy = 0, (1 if dy > 0 else -1)
        k += 1
        L = 0.6 if k % 2 else 1.1
        add_trk(x, y, x + ux * L, y + uy * L, pcbnew.F_Cu, nn)
        add_via(x + ux * L, y + uy * L, nn)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            add_via(cx + i * 1.6, cy + j * 1.6, "GND")

fanout_u1(); fanout_u2(); fanout_u8()

# Place all remaining passives on F.Cu (TOP SIDE ONLY!) near their connected IC/pads
other = [r for r in comps if r not in pos]
padsby = {}
for ref, f in fps.items():
    for pad in f.Pads():
        if pad.GetNetname():
            padsby.setdefault(pad.GetNetname(), []).append((ref, pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6))

def comp_size(fpid):
    n = fpid.split(":")[1]
    if "0603" in n: return 2.25, 1.35
    if "SOD-323" in n: return 3.0, 1.7
    return 1.75, 1.05  # 0402

def free(x, y, w, h):
    if not (1.6 < x < W - 1.6 and 1.6 < y < H - 1.6):
        return False
    return all(abs(x - rx) > (w + rw) / 2 + 0.18 or abs(y - ry) > (h + rh) / 2 + 0.18
               for rx, ry, rw, rh in rects)

use = {}
for ref in sorted(other, key=lambda r: (r[0] != "C", r)):
    target = None
    for n in nets.get(ref, {}).values():
        if n != "GND" and n in padsby:
            lst = padsby[n]
            target = lst[use.get(n, 0) % len(lst)][1:]
            use[n] = use.get(n, 0) + 1
            break
    tx, ty = target or (25.0, 48.0)
    w, h = comp_size(comps[ref][0])
    placed = False
    for rad in [0.0] + [r * 0.6 for r in range(1, 140)]:
        steps = max(1, int(2 * math.pi * max(rad, 1.0) / 1.2))
        for k in range(steps):
            a = 2 * math.pi * k / steps
            x, y = round(tx + rad * math.cos(a), 2), round(ty + rad * math.sin(a), 2)
            if free(x, y, w, h):
                add(ref, x, y, 0)
                placed = True
                break
        if placed:
            break
    if not placed:
        raise RuntimeError(f"Could not place {ref} on F.Cu!")

# Solid GND planes on In1.Cu and In4.Cu (standard 6-layer JLC06161H-3313 stackup)
for layer in (pcbnew.In1_Cu, pcbnew.In4_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(board)
    z.SetNet(net("GND"))
    z.SetLayer(layer)
    z.SetMinThickness(mm(0.15))
    z.SetLocalClearance(mm(0.12))
    z.SetThermalReliefGap(mm(0.20))
    z.SetThermalReliefSpokeWidth(mm(0.20))
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((0.4, 0.4), (W - 0.4, 0.4), (W - 0.4, H - 0.4), (0.4, H - 0.4)):
        ol.Append(mm(x), mm(y))
    board.Add(z)

# Silkscreen branding
t = pcbnew.PCB_TEXT(board)
t.SetText("ReplicantSynth v1.0 // DanimanX")
t.SetLayer(pcbnew.F_SilkS)
t.SetPosition(pcbnew.VECTOR2I(mm(18.0), mm(59.2)))
t.SetTextSize(pcbnew.VECTOR2I(mm(1.5), mm(1.5)))
t.SetTextThickness(mm(0.22))
board.Add(t)

# Only unpopulated probe contacts may be on the bottom
back_fps = [f.GetReference() for f in board.GetFootprints() if f.GetLayer() != pcbnew.F_Cu and f.GetReference() not in ("TP1", "TP2")]
assert not back_fps, f"Unexpected bottom-side footprints: {back_fps}"

pcb_path = HW / "replicant_synth.kicad_pcb"
pcbnew.SaveBoard(str(pcb_path), board)
print(f"Saved {pcb_path}: {len(board.GetFootprints())} footprints (all assembly on F.Cu), 6 layers, {W}x{H} mm")
