#!/usr/bin/env python3
"""Generate watertight 3D-printable STL enclosure files AND Cyberpunk studio renders
for ReplicantSynth v1.0 using Blender in headless mode.

Usage:
  /opt/homebrew/bin/blender --background --python tools/blender_synth_shell.py
"""
import math
import os
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
SHELL_DIR = ROOT / "hardware" / "shell"
MEDIA_DIR = ROOT / "docs" / "media"
SHELL_DIR.mkdir(parents=True, exist_ok=True)
MEDIA_DIR.mkdir(parents=True, exist_ok=True)

# Exact PCB & enclosure dimensions (mm) — 1:1 with tools/gen_pcb.py (88x88 mm compact promo edition)
PCB_W, PCB_H, PCB_T = 88.0, 88.0, 1.6
WALL = 3.0
CLR = 0.4
OX = WALL + CLR         # 3.4 mm
OY = WALL + CLR         # 3.4 mm
OUT_W = PCB_W + 2 * OX  # 106.3 mm
OUT_H = PCB_H + 2 * OY  # 98.8 mm
FRONT_Z = 10.5
BACK_Z = 12.5
TOP_WALL = 2.2
BOT_WALL = 2.2


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_box(name, x, y, z, w, d, h):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x + (v.co.x + 0.5) * w
        v.co.y = y + (v.co.y + 0.5) * d
        v.co.z = z + (v.co.z + 0.5) * h
    bm.to_mesh(mesh)
    bm.free()
    return obj


def make_cyl(name, cx, cy, z0, r, h, segs=32):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=r, radius2=r, depth=h)
    for v in bm.verts:
        v.co.x += cx
        v.co.y += cy
        v.co.z += z0 + h * 0.5
    bm.to_mesh(mesh)
    bm.free()
    return obj


def bool_op(target, cutter, operation="DIFFERENCE"):
    mod = target.modifiers.new(name="Bool", type="BOOLEAN")
    mod.operation = operation
    mod.solver = "EXACT"
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def export_stl(obj, path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if hasattr(bpy.ops.wm, "stl_export"):
        bpy.ops.wm.stl_export(filepath=str(path), export_selected_objects=True, global_scale=1.0)
    else:
        bpy.ops.export_mesh.stl(filepath=str(path), use_selection=True, global_scale=1.0)
    print(f"Exported {path} ({path.stat().st_size / 1024:.1f} KB)")


def build_front_shell():
    """Top panel (local Z in [0, FRONT_Z], top face at Z=FRONT_Z for upright render/assembly)."""
    front = make_box("ReplicantSynth_Front", 0, 0, 0, OUT_W, OUT_H, FRONT_Z)
    # Hollow interior leaving TOP_WALL roof
    bool_op(front, make_box("cut_cav", WALL, WALL, -0.5, OUT_W - 2 * WALL, OUT_H - 2 * WALL, FRONT_Z - TOP_WALL + 0.5))

    # 2.0" IPS TFT 240x320 ST7789 window (40.8 x 30.6 mm landscape over left compute core)
    # Note: PCB Y=0 is rear edge -> in Blender Y=OUT_H is rear edge, Y=0 is front edge
    def py(pcb_y):
        return OUT_H - (OY + pcb_y)

    disp_cx = OX + 20.5
    disp_cy = py(27.5)
    bool_op(front, make_box("cut_disp", disp_cx - 20.4, disp_cy - 15.3, FRONT_Z - TOP_WALL - 0.5, 40.8, 30.6, TOP_WALL + 1.5))
    bool_op(front, make_box("cut_disp_recess", disp_cx - 23.0, disp_cy - 18.2, FRONT_Z - TOP_WALL - 0.8, 46.0, 36.4, 1.8))

    # 8x EC11 Rotary Encoders (2x4 Syntakt grid, D=7.6 mm)
    for i in range(8):
        col, row = i % 4, i // 4
        ex = OX + 34.5 + col * 14.3
        ey = py(39.5 + row * 17.6)
        bool_op(front, make_cyl(f"cut_enc_{i}", ex, ey, FRONT_Z - TOP_WALL - 1.0, 3.8, TOP_WALL + 2.0))

    # 24x Syntakt Keys (3 rows x 8 cols, 7.0 x 7.0 mm cutouts)
    for row in range(3):
        for col in range(8):
            kx = OX + 6.5 + col * 10.6
            ky = py(67.5 + row * 8.2)
            bool_op(front, make_box(f"cut_k_{row}_{col}", kx - 3.5, ky - 3.5, FRONT_Z - TOP_WALL - 1.0, 7.0, 7.0, TOP_WALL + 2.0))

    # Rear I/O cutouts along Y = OUT_H wall
    rear_ports = [
        (OX + 30.5, 11.5, 5.2),  # USB-C
        (OX + 44.0, 7.4, 6.2),   # MIDI IN
        (OX + 56.0, 7.4, 6.2),   # MIDI OUT
        (OX + 68.0, 7.4, 6.2),   # AUDIO OUT
        (OX + 80.0, 6.0, 4.2),   # POWER
    ]
    for idx, (px, pw, ph) in enumerate(rear_ports):
        bool_op(front, make_box(f"cut_io_{idx}", px - pw / 2, OUT_H - WALL - 0.5, -0.5, pw, WALL + 1.2, ph + 0.5))
    # Left-edge microSD cutout (at Y = py(16.5))
    bool_op(front, make_box("cut_sd_left", -0.5, py(16.5) - 8.0, -0.5, WALL + 1.2, 16.0, 4.5))

    return front


def build_back_shell():
    """Bottom tray (local Z in [0, BACK_Z], bottom face at Z=0, LiPo battery bay inside)."""
    back = make_box("ReplicantSynth_Back", 0, 0, 0, OUT_W, OUT_H, BACK_Z)
    bool_op(back, make_box("cut_bcav", WALL, WALL, BOT_WALL, OUT_W - 2 * WALL, OUT_H - 2 * WALL, BACK_Z - BOT_WALL + 1.0))

    # 4 corner PCB mounting bosses with M2.5 screw holes
    for idx, (bx, by) in enumerate([(WALL + 2.5, WALL + 2.5), (OUT_W - WALL - 2.5, WALL + 2.5),
                                    (WALL + 2.5, OUT_H - WALL - 2.5), (OUT_W - WALL - 2.5, OUT_H - WALL - 2.5)]):
        bool_op(back, make_cyl(f"boss_{idx}", bx, by, BOT_WALL - 0.2, 2.8, BACK_Z - BOT_WALL - PCB_T + 0.2), "UNION")
        bool_op(back, make_cyl(f"hole_{idx}", bx, by, -0.5, 1.35, BACK_Z + 1.5), "DIFFERENCE")

    # Cooling vent slots on bottom under RK3566
    for i in range(6):
        bool_op(back, make_box(f"vent_{i}", OX + 14.0, OUT_H - (OY + 22.0 + i * 4.0), -0.5, 28.0, 1.4, BOT_WALL + 1.5))

    # Rear I/O relief notches
    for idx, (px, pw) in enumerate([(OX + 30.5, 11.5), (OX + 44.0, 7.4),
                                    (OX + 56.0, 7.4), (OX + 68.0, 7.4), (OX + 80.0, 6.0)]):
        bool_op(back, make_box(f"bio_{idx}", px - pw / 2, OUT_H - WALL - 0.5, BACK_Z - 2.4, pw, WALL + 1.2, 3.0))

    return back


def write_scad(path: Path):
    path.write_text(f"""// ReplicantSynth v1.0 — Parametric 3D-Printable Enclosure (OpenSCAD)
// 99.5 x 92.0 mm 6-layer PCB + 2.0" IPS TFT (ST7789) + 8x EC11 + 24x Keys + LiPo bay
PCB_W = {PCB_W}; PCB_H = {PCB_H}; PCB_T = {PCB_T};
WALL = {WALL}; CLR = {CLR}; OX = {OX}; OY = {OY};
OUT_W = {OUT_W}; OUT_H = {OUT_H};
FRONT_Z = {FRONT_Z}; BACK_Z = {BACK_Z};

module front_shell() {{
  difference() {{
    cube([OUT_W, OUT_H, FRONT_Z]);
    translate([WALL, WALL, -0.5]) cube([OUT_W - 2*WALL, OUT_H - 2*WALL, FRONT_Z - {TOP_WALL} + 0.5]);
    // 2.0" IPS TFT 240x320 ST7789 window (40.8 x 30.6 mm)
    translate([OX + 5.0, OUT_H - (OY + 29.5) - 15.3, FRONT_Z - {TOP_WALL} - 0.5]) cube([40.8, 30.6, 4.0]);
    // 8x EC11 rotary encoders (2x4 Syntakt grid)
    for (r = [0:1], c = [0:3])
      translate([OX + 52.5 + c*13.0, OUT_H - (OY + 26.5 + r*17.0), FRONT_Z - {TOP_WALL} - 0.5]) cylinder(d=7.6, h=4.0, $fn=32);
    // 24x Syntakt step/function keys (3x8)
    for (r = [0:2], c = [0:7])
      translate([OX + 9.0 + c*11.6 - 3.6, OUT_H - (OY + 62.5 + r*11.0) - 3.6, FRONT_Z - {TOP_WALL} - 0.5]) cube([7.2, 7.2, 4.0]);
  }}
}}

module back_shell() {{
  difference() {{
    cube([OUT_W, OUT_H, BACK_Z]);
    translate([WALL, WALL, {BOT_WALL}]) cube([OUT_W - 2*WALL, OUT_H - 2*WALL, BACK_Z]);
    for (i = [0:5]) translate([OX + 14.0, OUT_H - (OY + 22.0 + i*4.0), -0.5]) cube([28.0, 1.4, 4.0]);
  }}
}}

front_shell();
translate([OUT_W + 10, 0, 0]) back_shell();
""")


def make_mat(name, color, metallic=0.1, roughness=0.35, emission=None, emit_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission is not None and emit_strength > 0:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    return mat


def make_screen_texture(path: Path):
    """Generate a crisp 320x240 Cyberpunk Syntakt/FM1 UI texture for the 2.0" IPS TFT."""
    img = bpy.data.images.new("TFT_UI", width=320, height=240, alpha=False)
    px = [0.02, 0.008, 0.045, 1.0] * (320 * 240)

    def set_rect(x0, y0, w, h, rgb):
        for y in range(max(0, y0), min(240, y0 + h)):
            row = y * 320
            for x in range(max(0, x0), min(320, x0 + w)):
                i = (row + x) * 4
                px[i], px[i + 1], px[i + 2] = rgb

    cyan = (0.0, 0.96, 1.0)
    magenta = (1.0, 0.06, 0.50)
    amber = (1.0, 0.68, 0.14)
    lime = (0.20, 1.0, 0.43)
    panel = (0.05, 0.03, 0.10)

    # Top status bar
    set_rect(4, 212, 312, 24, panel)
    set_rect(6, 212, 308, 2, cyan)
    # 8 Syntakt parameter bars (2 rows x 4)
    vals = [0.75, 0.50, 0.85, 0.40, 0.60, 0.90, 0.35, 0.80]
    cols = [cyan, cyan, magenta, magenta, amber, amber, lime, cyan]
    for i in range(8):
        c, r = i % 4, i // 4
        bx = 10 + c * 76
        by = 148 - r * 52
        set_rect(bx, by, 68, 42, panel)
        set_rect(bx + 4, by + 8, int(60 * vals[i]), 8, cols[i])
        set_rect(bx + 4, by + 24, 38, 4, (0.75, 0.85, 0.95))
    # Live FM/Wavetable oscilloscope box
    set_rect(10, 26, 300, 62, (0.03, 0.015, 0.07))
    set_rect(10, 26, 300, 2, magenta)
    for x in range(14, 306):
        t = (x - 14) / 292.0
        wy = int(57 + 22 * math.sin(t * math.tau * 3.0 + 1.8 * math.sin(t * math.tau * 6.0)))
        set_rect(x, wy - 1, 2, 3, cyan)
    # 16-step bar at bottom
    for s in range(16):
        sx = 10 + s * 19
        active = s in (0, 3, 4, 7, 8, 10, 12, 14)
        set_rect(sx, 8, 15, 10, magenta if s == 4 else (cyan if active else (0.12, 0.10, 0.18)))

    img.pixels.foreach_set(px)
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    return img


def setup_render_scene(front, back, exploded=False):
    def py(pcb_y):
        return OUT_H - (OY + pcb_y)

    # Materials (DanimanX Replicant Cyberpunk palette)
    mat_shell = make_mat("ShellDark", (0.04, 0.03, 0.07), metallic=0.25, roughness=0.42)
    mat_pcb = make_mat("PCBMatteBlack", (0.02, 0.025, 0.04), metallic=0.15, roughness=0.35)
    mat_gold = make_mat("ENIGGold", (0.88, 0.72, 0.25), metallic=0.95, roughness=0.20)
    mat_ic = make_mat("ICBlack", (0.05, 0.05, 0.06), metallic=0.1, roughness=0.45)
    mat_knob = make_mat("KnobGunmetal", (0.09, 0.09, 0.12), metallic=0.75, roughness=0.28)
    mat_cyan = make_mat("NeonCyan", (0.0, 0.96, 1.0), metallic=0.1, roughness=0.2, emission=(0.0, 0.96, 1.0), emit_strength=3.5)
    mat_mag = make_mat("NeonMagenta", (1.0, 0.06, 0.50), metallic=0.1, roughness=0.2, emission=(1.0, 0.06, 0.50), emit_strength=3.2)
    mat_amber = make_mat("NeonAmber", (1.0, 0.68, 0.14), metallic=0.1, roughness=0.2, emission=(1.0, 0.68, 0.14), emit_strength=2.8)
    mat_key = make_mat("KeyDark", (0.08, 0.07, 0.12), metallic=0.1, roughness=0.32)
    mat_bat = make_mat("LiPoSilver", (0.65, 0.68, 0.72), metallic=0.85, roughness=0.25)

    # Screen emission material with generated UI texture
    tex_path = MEDIA_DIR / "_tft_ui_tex.png"
    img = make_screen_texture(tex_path)
    mat_tft = bpy.data.materials.new("IPS_TFT_Screen")
    mat_tft.use_nodes = True
    nt = mat_tft.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = img
    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 2.2
    bsdf.inputs["Roughness"].default_value = 0.08

    dz_front = 30.0 if exploded else BACK_Z
    dz_pcb = 16.0 if exploded else (BACK_Z - PCB_T)
    dz_bat = 3.5 if exploded else 3.0

    back.data.materials.append(mat_shell)
    front.data.materials.append(mat_shell)
    front.location = (0, 0, dz_front)

    # PCB assembly inside
    pcb = make_box("PCB_6L", OX, OY, dz_pcb, PCB_W, PCB_H, PCB_T)
    pcb.data.materials.append(mat_pcb)

    # Major ICs on PCB (RK3566, LPDDR4X, RK817-5)
    u1 = make_box("RK3566", OX + 28.75 - 7.75, py(36.0) - 7.2, dz_pcb + PCB_T, 15.5, 14.4, 1.3)
    u1.data.materials.append(mat_ic)
    u2 = make_box("LPDDR4X", OX + 37.0 - 7.25, py(21.0) - 5.0, dz_pcb + PCB_T, 14.5, 10.0, 1.1)
    u2.data.materials.append(mat_ic)
    u8 = make_box("RK817", OX + 11.0 - 3.5, py(36.0) - 3.5, dz_pcb + PCB_T, 7.0, 7.0, 0.9)
    u8.data.materials.append(mat_ic)

    # Rear metallic connectors (USB-C, microSD, 3x 3.5mm TRS)
    for cname, px, pw, pd, ph in [
        ("USBC", 11.0, 9.0, 7.4, 3.3), ("SD", 26.5, 13.8, 14.5, 1.8),
        ("MIDI_IN", 50.0, 6.0, 14.0, 5.0), ("MIDI_OUT", 63.0, 6.0, 14.0, 5.0), ("AUDIO_OUT", 76.0, 6.0, 14.0, 5.0)
    ]:
        co = make_box(cname, OX + px - pw / 2, OUT_H - OY - pd, dz_pcb + PCB_T, pw, pd, ph)
        co.data.materials.append(mat_gold if "MIDI" not in cname and "AUDIO" not in cname else mat_ic)

    # LiPo Battery pack inside bottom shell
    bat = make_box("LiPo_Battery", OX + 16.0, OY + 12.0, dz_bat, 65.0, 48.0, 6.5)
    bat.data.materials.append(mat_bat)

    # 2.0" IPS TFT Display panel (UV mapped)
    disp_z = (dz_front + FRONT_Z - TOP_WALL - 0.1) if not exploded else (dz_front - 6.0)
    disp_cx, disp_cy = OX + 20.5, py(27.5)
    tft_glass = make_box("IPS_TFT_2in", disp_cx - 20.4, disp_cy - 15.3, disp_z, 40.8, 30.6, 1.4)
    # Assign clean top-face UVs
    uv_layer = tft_glass.data.uv_layers.new(name="UVMap")
    for poly in tft_glass.data.polygons:
        for li in poly.loop_indices:
            v = tft_glass.data.vertices[tft_glass.data.loops[li].vertex_index].co
            uv_layer.data[li].uv = ((v.x - (disp_cx - 20.4)) / 40.8, (v.y - (disp_cy - 15.3)) / 30.6)
    tft_glass.data.materials.append(mat_tft)

    # 8x Syntakt-style rotary encoder knobs with glowing neon indicator rings
    knob_z = (dz_front + FRONT_Z + 0.5) if not exploded else (dz_front + FRONT_Z + 8.0)
    for i in range(8):
        col, row = i % 4, i // 4
        ex = OX + 34.5 + col * 14.3
        ey = py(39.5 + row * 17.6)
        k = make_cyl(f"Knob_{i}", ex, ey, knob_z, 4.9, 10.5, 32)
        k.data.materials.append(mat_knob)
        ring = make_cyl(f"KnobRing_{i}", ex, ey, knob_z + 9.8, 4.95, 0.85, 32)
        ring.data.materials.append(mat_cyan if row == 0 else mat_mag)

    # 24x Syntakt tactile keycaps (Row 0 = Function/Transport, Rows 1-2 = 16-step sequencer)
    key_z = (dz_front + FRONT_Z - 0.5) if not exploded else (dz_pcb + PCB_T + 2.0)
    for row in range(3):
        for col in range(8):
            kx = OX + 6.5 + col * 10.6
            ky = py(67.5 + row * 8.2)
            kc = make_box(f"Keycap_{row}_{col}", kx - 3.3, ky - 3.3, key_z, 6.6, 6.6, 3.6)
            kc.data.materials.append(mat_key)
            led = make_box(f"KeyLED_{row}_{col}", kx - 2.2, ky + 1.8, key_z + 3.4, 4.4, 0.9, 0.35)
            if row == 0:
                led.data.materials.append(mat_amber if col < 3 else mat_cyan)
            else:
                step_idx = (row - 1) * 8 + col
                led.data.materials.append(mat_mag if step_idx in (0, 4, 8, 12) else mat_cyan)

    # Dark Cyberpunk floor + studio lighting
    floor = make_box("Floor", -150, -150, -2.0, 400, 400, 2.0)
    floor.data.materials.append(make_mat("FloorDark", (0.015, 0.01, 0.025), metallic=0.1, roughness=0.55))

    def add_light(name, loc, energy, color, size=60.0):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.color = color
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        direction = Vector((OUT_W / 2, OUT_H / 2, 12.0)) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    add_light("KeyLight", (-35, -75, 145), 32000, (0.90, 0.96, 1.0), 90.0)
    add_light("FillLight", (150, -60, 120), 22000, (0.85, 0.90, 1.0), 85.0)
    add_light("CyanRim", (170, 130, 90), 22000, (0.0, 0.95, 1.0), 65.0)
    add_light("MagRim", (-50, 140, 80), 18000, (1.0, 0.10, 0.55), 65.0)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items else "BLENDER_EEVEE"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 800
    scene.render.image_settings.file_format = "PNG"
    world = bpy.data.worlds.new("CyberWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.012, 0.006, 0.025, 1.0)
    bg.inputs["Strength"].default_value = 0.6

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 48.0
    cam = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    return cam, scene


def aim_camera(cam, loc, target):
    cam.location = loc
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def main():
    # 1. Build & export watertight 3D-printable STLs
    clear_scene()
    front = build_front_shell()
    back = build_back_shell()
    export_stl(front, SHELL_DIR / "replicant_synth_front.stl")
    export_stl(back, SHELL_DIR / "replicant_synth_back.stl")

    # Side-by-side print pair STL
    bpy.ops.object.select_all(action="DESELECT")
    front.select_set(True)
    back.select_set(True)
    back.location = (OUT_W + 10.0, 0, 0)
    if hasattr(bpy.ops.wm, "stl_export"):
        bpy.ops.wm.stl_export(filepath=str(SHELL_DIR / "replicant_synth_pair.stl"), export_selected_objects=True)
    else:
        bpy.ops.export_mesh.stl(filepath=str(SHELL_DIR / "replicant_synth_pair.stl"), use_selection=True)
    back.location = (0, 0, 0)
    write_scad(SHELL_DIR / "replicant_synth_shell.scad")
    print(f"Wrote {SHELL_DIR / 'replicant_synth_shell.scad'}")

    # 2. Render Hero 3/4 view (assembled)
    cam, scene = setup_render_scene(front, back, exploded=False)
    aim_camera(cam, (OUT_W * 0.52, -98.0, 125.0), (OUT_W * 0.5, OUT_H * 0.48, 12.0))
    scene.render.filepath = str(MEDIA_DIR / "synth_hero.png")
    bpy.ops.render.render(write_still=True)

    # 3. Render Top-Down view
    aim_camera(cam, (OUT_W * 0.5, OUT_H * 0.48, 175.0), (OUT_W * 0.5, OUT_H * 0.5, 10.0))
    scene.render.filepath = str(MEDIA_DIR / "synth_top.png")
    bpy.ops.render.render(write_still=True)

    # 4. Render Exploded View
    clear_scene()
    front2 = build_front_shell()
    back2 = build_back_shell()
    cam2, scene2 = setup_render_scene(front2, back2, exploded=True)
    aim_camera(cam2, (OUT_W + 68.0, -88.0, 108.0), (OUT_W * 0.5, OUT_H * 0.5, 22.0))
    scene2.render.filepath = str(MEDIA_DIR / "synth_exploded.png")
    bpy.ops.render.render(write_still=True)

    # Remove temp screen texture
    tex_tmp = MEDIA_DIR / "_tft_ui_tex.png"
    if tex_tmp.exists():
        tex_tmp.unlink()
    print("All ReplicantSynth STLs and Cyberpunk 3D renders completed!")


if __name__ == "__main__":
    main()
