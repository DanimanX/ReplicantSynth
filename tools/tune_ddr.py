#!/usr/bin/env python3
"""Post-route LPDDR4X length-matching & outlier-shortening tuner for ReplicantSynth.
Usage (KiCad Python):
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/tune_ddr.py
"""
import re, subprocess, sys
from collections import defaultdict
from pathlib import Path
if sys.platform == "darwin":
    import wx
    _app = wx.App()
import pcbnew

ROOT = Path(__file__).resolve().parent.parent
PCB_PATH = ROOT / "hardware" / "synth" / "replicant_synth.kicad_pcb"
CPP_PATH = ROOT / "tools" / "tune_ddr.cpp"
BIN_PATH = Path("/tmp/tune_ddr")
SCENE_PATH = Path("/tmp/tune_scene.txt")
OUT_PATH = Path("/tmp/tune_out.txt")

LAYERS = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu]
LAYER_MAP = {l: i for i, l in enumerate(LAYERS)}

def classify_ddr(nn: str):
    if not nn.startswith("LPDDR4_"):
        return None
    m = re.match(r"^LPDDR4_([AB])_(.+)$", nn)
    if not m:
        return None
    ch, sig = m.group(1), m.group(2)
    if sig in ("CLK_P", "CLK_N"):
        return (f"DIFF_{ch}_CLK", 1 if sig.endswith("_P") else 2, f"LPDDR4_{ch}_CLK_{'N' if sig.endswith('_P') else 'P'}", 0.12)
    if sig in ("DQS0_P", "DQS0_N"):
        return (f"DIFF_{ch}_DQS0", 1 if sig.endswith("_P") else 2, f"LPDDR4_{ch}_DQS0_{'N' if sig.endswith('_P') else 'P'}", 0.12)
    if sig in ("DQS1_P", "DQS1_N"):
        return (f"DIFF_{ch}_DQS1", 1 if sig.endswith("_P") else 2, f"LPDDR4_{ch}_DQS1_{'N' if sig.endswith('_P') else 'P'}", 0.12)
    if sig == "DM0" or (sig.startswith("DQ") and sig[2:].isdigit() and int(sig[2:]) <= 7):
        return (f"BYTE_{ch}0", 0, None, 0.14)
    if sig == "DM1" or (sig.startswith("DQ") and sig[2:].isdigit() and int(sig[2:]) >= 8):
        return (f"BYTE_{ch}1", 0, None, 0.14)
    return (f"CA_{ch}", 0, None, 0.14)

def main():
    if not BIN_PATH.exists() or CPP_PATH.stat().st_mtime > BIN_PATH.stat().st_mtime:
        print("Compiling tune_ddr.cpp...")
        subprocess.run(["clang++", "-O3", "-std=c++17", str(CPP_PATH), "-o", str(BIN_PATH)], check=True)

    b = pcbnew.LoadBoard(str(PCB_PATH))
    toMM = pcbnew.ToMM
    fromMM = pcbnew.FromMM

    net_ids = {}
    def get_nid(name):
        if not name:
            return 0
        if name not in net_ids:
            net_ids[name] = len(net_ids) + 1
        return net_ids[name]

    lines = []
    ddr_pads = defaultdict(list)

    for fp in b.GetFootprints():
        ref = fp.GetReference()
        for p in fp.Pads():
            lmask = 0
            for idx, l in enumerate(LAYERS):
                if p.IsOnLayer(l):
                    lmask |= (1 << idx)
            if lmask == 0:
                continue
            pos = p.GetPosition()
            sz = p.GetSize()
            rot = p.GetOrientationDegrees()
            drill = toMM(p.GetDrillSize().x) if p.GetDrillSize().x > 0 else 0.0
            is_rnd = 1 if p.GetShape() in (pcbnew.PAD_SHAPE_CIRCLE, pcbnew.PAD_SHAPE_OVAL) else 0
            nn = p.GetNetname()
            nid = get_nid(nn)
            lines.append(f"PAD {lmask} {toMM(pos.x):.4f} {toMM(pos.y):.4f} {toMM(sz.x):.4f} {toMM(sz.y):.4f} {rot:.2f} {drill:.4f} {is_rnd} {nid}")
            if nn.startswith("LPDDR4_") and ref in ("U1", "U2"):
                pl = 0 if p.IsOnLayer(pcbnew.F_Cu) else (5 if p.IsOnLayer(pcbnew.B_Cu) else 0)
                ddr_pads[nn].append((pl, toMM(pos.x), toMM(pos.y)))

    for t in b.GetTracks():
        nn = t.GetNetname()
        nid = get_nid(nn)
        if t.GetClass() == "PCB_VIA":
            pos = t.GetPosition()
            lines.append(f"VIA {toMM(pos.x):.4f} {toMM(pos.y):.4f} {toMM(t.GetWidth(pcbnew.F_Cu)):.4f} {toMM(t.GetDrill()):.4f} {nid}")
        else:
            l = t.GetLayer()
            if l not in LAYER_MAP:
                continue
            s, e = t.GetStart(), t.GetEnd()
            lines.append(f"SEG {LAYER_MAP[l]} {toMM(s.x):.4f} {toMM(s.y):.4f} {toMM(e.x):.4f} {toMM(e.y):.4f} {toMM(t.GetWidth()):.4f} {nid}")

    for nn, plist in sorted(ddr_pads.items()):
        info = classify_ddr(nn)
        if not info or len(plist) < 2:
            continue
        grp, is_diff, pair_name, w = info
        nid = get_nid(nn)
        pid = get_nid(pair_name) if pair_name else -1
        (l0, x0, y0), (l1, x1, y1) = plist[0], plist[1]
        lines.append(f"DDRNET {nid} {nn} {grp} {is_diff} {pid} {w:.3f} {l0} {x0:.4f} {y0:.4f} {l1} {x1:.4f} {y1:.4f}")

    SCENE_PATH.write_text("\n".join(lines) + "\n")
    print(f"Wrote {SCENE_PATH} ({len(lines)} records). Running tune_ddr...")
    cmd = [str(BIN_PATH), str(SCENE_PATH), str(OUT_PATH)]
    if "--tune-only" in sys.argv:
        cmd.append("--tune-only")
    subprocess.run(cmd, check=True)

    # Parse modified DDR routes
    mod_routes = {}
    cur_net = None
    for line in OUT_PATH.read_text().splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "NET":
            cur_net = parts[1]
            mod_routes[cur_net] = ([], [])
        elif parts[0] == "S" and cur_net:
            mod_routes[cur_net][0].append((int(parts[1]), float(parts[2]), float(parts[3]), float(parts[4]), float(parts[5]), float(parts[6])))
        elif parts[0] == "V" and cur_net:
            mod_routes[cur_net][1].append((float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])))

    if not mod_routes:
        print("No DDR nets modified.")
        return

    # Collect netinfo & tracks to remove BEFORE calling b.Remove() (KiCad 10 SWIG safety!)
    net_info = {nn: b.FindNet(nn) for nn in mod_routes}
    to_remove = [t for t in b.GetTracks() if t.GetNetname() in mod_routes]
    for t in to_remove:
        b.Remove(t)

    added_s, added_v = 0, 0
    for nn, (segs, vias) in mod_routes.items():
        ni = net_info[nn]
        for l, x1, y1, x2, y2, w in segs:
            tr = pcbnew.PCB_TRACK(b)
            tr.SetNet(ni)
            tr.SetLayer(LAYERS[l])
            tr.SetStart(pcbnew.VECTOR2I(fromMM(x1), fromMM(y1)))
            tr.SetEnd(pcbnew.VECTOR2I(fromMM(x2), fromMM(y2)))
            tr.SetWidth(fromMM(w))
            b.Add(tr)
            added_s += 1
        for vx, vy, vd, vdr in vias:
            v = pcbnew.PCB_VIA(b)
            v.SetNet(ni)
            v.SetPosition(pcbnew.VECTOR2I(fromMM(vx), fromMM(vy)))
            v.SetWidth(pcbnew.F_Cu, fromMM(vd))
            v.SetDrill(fromMM(vdr))
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            b.Add(v)
            added_v += 1

    pcbnew.SaveBoard(str(PCB_PATH), b)
    print(f"Updated {len(mod_routes)} DDR nets: removed {len(to_remove)}, added {added_s} segs, {added_v} vias.")

if __name__ == "__main__":
    main()
