#!/usr/bin/env python3
"""Generate the 3D-printable Elektron Syntakt-style enclosure for ReplicantSynth v1.0
with exact cutouts for the 2.0" IPS TFT (ST7789 240x320), 8x EC11 rotary encoders,
24x step/function keys, rear MIDI IN/OUT + Stereo Audio Out + USB-C + microSD + Power,
and internal LiPo battery bay.

Outputs into hardware/shell/:
  - replicant_synth_front.stl
  - replicant_synth_back.stl
  - replicant_synth_pair.stl
  - replicant_synth_shell.scad

Run: python3 tools/gen_synth_shell.py
"""
import math
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))
import gen_shell as shell
import manifold3d as m3d

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "hardware" / "shell"

# PCB dimensions (must match tools/gen_pcb.py)
PCB_W, PCB_H, PCB_T = 99.5, 92.0, 1.6
WALL = 3.0
CLR = 0.4
OX = WALL + CLR  # PCB origin X inside shell
OY = WALL + CLR  # PCB origin Y inside shell
OUT_W = PCB_W + 2 * OX   # 106.3 mm
OUT_H = PCB_H + 2 * OY   # 98.8 mm

# Z heights:
# Front shell (top panel): Z in [0, 10.5] mm (top face at Z=0, opens downward toward PCB)
# Back shell (bottom tray): Z in [0, 12.5] mm (bottom face at Z=0, opens upward toward PCB; houses LiPo battery)
FRONT_Z = 10.5
BACK_Z = 12.5
TOP_WALL = 2.2
BOT_WALL = 2.2

def cyl(cx, cy, z0, r, h, segs=32):
    return m3d.Manifold.cylinder(h, r, r, segs).translate([cx, cy, z0])

def build_front():
    body = shell.box(0, 0, 0, OUT_W, OUT_H, FRONT_Z)
    # Main inner cavity (leaves WALL around perimeter and TOP_WALL roof)
    body -= shell.box(WALL, WALL, TOP_WALL, OUT_W - 2 * WALL, OUT_H - 2 * WALL, FRONT_Z - TOP_WALL + 1.0)

    # 2.0" IPS TFT 240x320 (ST7789) active viewing window (40.8 x 30.6 mm landscape over left compute core)
    # Plus recessed bezel pocket inside the top wall to seat the 45.0 x 35.8 mm display module
    disp_cx, disp_cy = OX + 25.4, OY + 29.5
    body -= shell.box(disp_cx - 20.4, disp_cy - 15.3, -0.5, 40.8, 30.6, TOP_WALL + 1.5)
    body -= shell.box(disp_cx - 23.0, disp_cy - 18.2, 1.2, 46.0, 36.4, 2.0)

    # 8x EC11 Rotary Encoder shaft/bushing holes (2x4 Syntakt grid, D=7.6 mm)
    for i in range(8):
        col, row = i % 4, i // 4
        ex = OX + 52.5 + col * 13.0
        ey = OY + 26.5 + row * 17.0
        body -= cyl(ex, ey, -0.5, 3.8, TOP_WALL + 2.0)

    # 24x Syntakt Keycap cutouts (3 rows x 8 cols: Function/Transport + 16-step sequencer)
    for row in range(3):
        for col in range(8):
            kx = OX + 9.0 + col * 11.6
            ky = OY + 62.5 + row * 11.0
            body -= shell.box(kx - 3.6, ky - 3.6, -0.5, 7.2, 7.2, TOP_WALL + 2.0)

    # Rear I/O edge cutouts (at Y = 0 wall, Z = 4.0..FRONT_Z+0.5)
    rear_ports = [
        (OX + 11.0, 11.5, 5.2),  # J4 USB-C
        (OX + 26.5, 16.0, 4.2),  # J6 microSD
        (OX + 50.0, 7.4, 6.2),   # J7 MIDI IN 3.5mm
        (OX + 63.0, 7.4, 6.2),   # J8 MIDI OUT 3.5mm
        (OX + 76.0, 7.4, 6.2),   # J2 AUDIO OUT 3.5mm
        (OX + 89.5, 6.0, 4.2),   # SW1 Power
    ]
    for px, pw, ph in rear_ports:
        body -= shell.box(px - pw / 2, -0.5, FRONT_Z - ph, pw, WALL + 1.2, ph + 1.0)

    # Subtle Cyberpunk top bezel branding & Replicant star
    body -= shell.stroke_text_solid("REPLICANT SYNTH", OX + 25.4, OY + 52.5, -0.05, 3.2, 0.55, 0.45, mirror_x=False)
    body -= shell.replicant_star_solid(OX + 72.0, OY + 52.5, -0.05, 0.45, 3.2, 1.0, 5)
    return body

def build_back():
    body = shell.box(0, 0, 0, OUT_W, OUT_H, BACK_Z)
    # Main battery & PCB cavity
    body -= shell.box(WALL, WALL, BOT_WALL, OUT_W - 2 * WALL, OUT_H - 2 * WALL, BACK_Z - BOT_WALL + 1.0)
    # 4 corner PCB support bosses (3.5 mm tall below PCB seat, M2.5 screw pilot holes)
    for bx, by in [(WALL + 2.5, WALL + 2.5), (OUT_W - WALL - 2.5, WALL + 2.5),
                   (WALL + 2.5, OUT_H - WALL - 2.5), (OUT_W - WALL - 2.5, OUT_H - WALL - 2.5)]:
        body += cyl(bx, by, BOT_WALL, 3.0, BACK_Z - BOT_WALL - PCB_T)
        body -= cyl(bx, by, -0.5, 1.35, BACK_Z + 1.0)
    # Rear I/O edge relief notches
    for px, pw in [(OX + 11.0, 11.5), (OX + 26.5, 16.0), (OX + 50.0, 7.4),
                   (OX + 63.0, 7.4), (OX + 76.0, 7.4), (OX + 89.5, 6.0)]:
        body -= shell.box(px - pw / 2, -0.5, BACK_Z - 2.4, pw, WALL + 1.2, 3.0)
    # Vent slots on bottom for RK3566 passive cooling
    for i in range(6):
        body -= shell.box(OX + 14.0, OY + 22.0 + i * 4.0, -0.5, 28.0, 1.4, BOT_WALL + 1.0)
    return body

def write_scad(path: Path):
    path.write_text(f"""// ReplicantSynth v1.0 — Parametric 3D-Printable Enclosure (OpenSCAD)
// Fits 99.5 x 92.0 mm 6-layer PCB + 2.0" IPS TFT (ST7789) + 8x EC11 + 24x Keys + LiPo bay
PCB_W = {PCB_W}; PCB_H = {PCB_H}; PCB_T = {PCB_T};
WALL = {WALL}; CLR = {CLR}; OX = {OX}; OY = {OY};
OUT_W = {OUT_W}; OUT_H = {OUT_H};
FRONT_Z = {FRONT_Z}; BACK_Z = {BACK_Z};

module front_shell() {{
  difference() {{
    cube([OUT_W, OUT_H, FRONT_Z]);
    translate([WALL, WALL, {TOP_WALL}]) cube([OUT_W - 2*WALL, OUT_H - 2*WALL, FRONT_Z]);
    // 2.0" IPS TFT 240x320 ST7789 viewing window
    translate([OX + 5.0, OY + 14.2, -0.5]) cube([40.8, 30.6, 4.0]);
    // 8x EC11 rotary encoders (2x4 Syntakt grid)
    for (r = [0:1], c = [0:3])
      translate([OX + 52.5 + c*13.0, OY + 26.5 + r*17.0, -0.5]) cylinder(d=7.6, h=4.0, $fn=32);
    // 24x Syntakt step/function keys (3x8)
    for (r = [0:2], c = [0:7])
      translate([OX + 9.0 + c*11.6 - 3.6, OY + 62.5 + r*11.0 - 3.6, -0.5]) cube([7.2, 7.2, 4.0]);
  }}
}}

module back_shell() {{
  difference() {{
    cube([OUT_W, OUT_H, BACK_Z]);
    translate([WALL, WALL, {BOT_WALL}]) cube([OUT_W - 2*WALL, OUT_H - 2*WALL, BACK_Z]);
    for (i = [0:5]) translate([OX + 14.0, OY + 22.0 + i*4.0, -0.5]) cube([28.0, 1.4, 4.0]);
  }}
}}

front_shell();
translate([OUT_W + 10, 0, 0]) back_shell();
""")

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    front = build_front()
    back = build_back()
    assert front.status() == m3d.Error.NoError and front.volume() > 0, "Invalid front shell mesh"
    assert back.status() == m3d.Error.NoError and back.volume() > 0, "Invalid back shell mesh"
    shell.write_stl(OUT / "replicant_synth_front.stl", front)
    shell.write_stl(OUT / "replicant_synth_back.stl", back)
    pair = front + back.translate([OUT_W + 10.0, 0, 0])
    shell.write_stl(OUT / "replicant_synth_pair.stl", pair)
    write_scad(OUT / "replicant_synth_shell.scad")
    print(f"Generated watertight STLs in {OUT}: front={front.volume()/1000:.1f} cm3, back={back.volume()/1000:.1f} cm3")

if __name__ == "__main__":
    main()
