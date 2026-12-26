#!/usr/bin/env python3
"""Generate watertight 3D-printable STL enclosure files AND Cyberpunk studio renders
for ReplicantSynth v1.0 using Blender in headless mode.

Usage:
  /opt/homebrew/bin/blender --background --python tools/blender_synth_shell.py
"""
import math
import os
import subprocess
import tempfile
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from synth_fit import (PCB, DISPLAY, ACTIVE, PANEL, PANEL_BOTTOM, PANEL_HEIGHT,
                       BODY_HEIGHT, BORE, KNOB, KNOB_LIFT, FRONT_Z, POCKET_GAP, positions, validate)

PARTS = positions()
validate(PARTS)
SHELL_DIR = ROOT / "hardware" / "shell"
MEDIA_DIR = ROOT / "docs" / "media"
SHELL_DIR.mkdir(parents=True, exist_ok=True)
MEDIA_DIR.mkdir(parents=True, exist_ok=True)

# Exact PCB & enclosure dimensions (mm) — 1:1 with tools/gen_pcb.py (88x88 mm compact promo edition)
PCB_W, PCB_H, PCB_T = 88.0, 88.0, 1.6
WALL = 3.0
CLR = 0.4
OX = 8.4                # Extra 5.0 mm left bezel to fully enclose 37.50x58.04 mm TFT breakout PCB
OX_R = WALL + CLR       # 3.4 mm right margin
OY = WALL + CLR         # 3.4 mm top/bottom margin
OUT_W = OX + PCB_W + OX_R
OUT_H = PCB_H + 2 * OY
BACK_Z = 12.5
TOP_WALL = 2.2
BOT_WALL = 2.2


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


csg = {}

def make_box(name, x, y, z, w, d, h):
    csg[name] = f"translate([{x:g},{y:g},{z:g}]) cube([{w:g},{d:g},{h:g}]);\n"
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    csg[obj.name] = csg[name]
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
    csg[name] = f"translate([{cx:g},{cy:g},{z0:g}]) cylinder(r={r:g},h={h:g},$fn={segs});\n"
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    csg[obj.name] = csg[name]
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
    csg[target.name] = operation.lower()+"() {\n"+csg[target.name]+csg[cutter.name]+"}\n"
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

    # Leave a lip around the portrait glass and mill a pocket for the 37.50x58.04x6.5 mm TFT breakout module.
    x, y = center(DISPLAY)
    z_cut = FRONT_Z - TOP_WALL - 1.0
    h_cut = TOP_WALL + 2.5
    bool_op(front, make_box("window", x-ACTIVE[0]/2, y-ACTIVE[1]/2, z_cut, *ACTIVE, h_cut))
    bool_op(front, make_box("pocket", x-PANEL[0]/2-POCKET_GAP, y-PANEL[1]/2-POCKET_GAP, PANEL_BOTTOM-POCKET_GAP,
                             PANEL[0]+2*POCKET_GAP, PANEL[1]+2*POCKET_GAP, PANEL_HEIGHT+2*POCKET_GAP))
    for i in range(1, 9):
        bool_op(front, make_cyl("shaft", *center(PARTS[f"ENC{i}"]), z_cut, BORE, h_cut, 64))
    for i in range(1, 25):
        kx, ky = center(PARTS[f"K{i}"])
        bool_op(front, make_box("key", kx-3.5, ky-3.5, z_cut, 7, 7, h_cut))
    bool_op(front, make_cyl("power", *center(PARTS["SW1"]), z_cut, 2.8, h_cut))
    # Rear I/O cutouts along Y = OUT_H wall
    rear_ports = [
        (OX + 30.5, 11.5, 5.2),  # USB-C
        (OX + 44.0, 7.4, 6.2),   # MIDI IN
        (OX + 56.0, 7.4, 6.2),   # MIDI OUT
        (OX + 68.0, 7.4, 6.2),   # AUDIO OUT

    ]
    for idx, (px, pw, ph) in enumerate(rear_ports):
        bool_op(front, make_box(f"cut_io_{idx}", px - pw / 2, OUT_H - WALL - 0.5, -0.5, pw, WALL + 1.2, ph + 0.5))
    # Left-edge microSD cutout (at Y = center(PARTS["J6"])[1], cut through extended left wall)
    bool_op(front, make_box("cut_sd_left", -0.5, center(PARTS["J6"])[1] - 8.0, -0.5, OX + 1.2, 16.0, 4.5))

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

    # 1S LiPo battery bay cradle (inner pocket 68.0 x 50.0 x 8.7 mm clear under PCB; wire exit notch on right toward J1)
    bx0, by0, bw, bd, rib_t, rib_h = OX + 14.5, OY + 10.5, 68.0, 50.0, 1.6, 2.8
    bool_op(back, make_box("bat_rib_L", bx0 - rib_t, by0 - rib_t, BOT_WALL - 0.2, rib_t, bd + 2 * rib_t, rib_h + 0.2), "UNION")
    bool_op(back, make_box("bat_rib_B", bx0, by0 - rib_t, BOT_WALL - 0.2, bw, rib_t, rib_h + 0.2), "UNION")
    bool_op(back, make_box("bat_rib_T", bx0, by0 + bd, BOT_WALL - 0.2, bw, rib_t, rib_h + 0.2), "UNION")
    # Right wall split into two tabs leaving a 16 mm cable exit channel toward J1
    bool_op(back, make_box("bat_rib_R1", bx0 + bw, by0 - rib_t, BOT_WALL - 0.2, rib_t, 16.0, rib_h + 0.2), "UNION")
    bool_op(back, make_box("bat_rib_R2", bx0 + bw, by0 + bd - 16.0 + rib_t, BOT_WALL - 0.2, rib_t, 16.0, rib_h + 0.2), "UNION")

    # Rear I/O relief notches
    for idx, (px, pw) in enumerate([(OX + 30.5, 11.5), (OX + 44.0, 7.4),
                                    (OX + 56.0, 7.4), (OX + 68.0, 7.4)]):
        bool_op(back, make_box(f"bio_{idx}", px - pw / 2, OUT_H - WALL - 0.5, BACK_Z - 2.4, pw, WALL + 1.2, 3.0))

    return back


def center(pos):
    return OX + pos[0], OUT_H - OY - pos[1]


def write_scad(path):
    # Emit the same ordered CSG operations used by Blender.
    path.write_text("// ReplicantSynth 88 mm board. Dimensions in mm. Regenerate with blender_synth_shell.py.\n"
                    + "module front_shell() {\n" + csg["ReplicantSynth_Front"] + "}\n"
                    + "module back_shell() {\n" + csg["ReplicantSynth_Back"] + "}\n"
                    + f"front_shell(); translate([{OUT_W + 10},0,0]) back_shell();\n")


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

    # Materials (DanimanX Replicant Cyberpunk palette)
    mat_shell = make_mat("ShellDark", (0.04, 0.03, 0.07), metallic=0.25, roughness=0.42)
    mat_gold = make_mat("ENIGGold", (0.88, 0.72, 0.25), metallic=0.95, roughness=0.20)
    mat_ic = make_mat("ICBlack", (0.05, 0.05, 0.06), metallic=0.1, roughness=0.45)
    mat_knob = make_mat("KnobGunmetal", (0.09, 0.09, 0.12), metallic=0.75, roughness=0.28)
    mat_cyan = make_mat("NeonCyan", (0.0, 0.96, 1.0), metallic=0.1, roughness=0.2, emission=(0.0, 0.96, 1.0), emit_strength=3.5)
    mat_mag = make_mat("NeonMagenta", (1.0, 0.06, 0.50), metallic=0.1, roughness=0.2, emission=(1.0, 0.06, 0.50), emit_strength=3.2)
    mat_amber = make_mat("NeonAmber", (1.0, 0.68, 0.14), metallic=0.1, roughness=0.2, emission=(1.0, 0.68, 0.14), emit_strength=2.8)
    mat_key = make_mat("KeyDark", (0.08, 0.07, 0.12), metallic=0.1, roughness=0.32)
    mat_bat = make_mat("LiPoSilver", (0.65, 0.68, 0.72), metallic=0.85, roughness=0.25)

    # Screen emission material with generated UI texture
    tex_path = Path(work) / "tft.png"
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

    dz_front = 73.0 if exploded else BACK_Z
    dz_pcb = 27.0 if exploded else (BACK_Z - PCB_T)


    for panel in (front, back):
        panel.data.materials.clear()
        panel.data.materials.append(mat_shell)
        for poly in panel.data.polygons:
            poly.material_index = 0
    front.location = (0, 0, dz_front)

    populate(dz_pcb, dz_front, exploded, locals())

    # Dark Cyberpunk floor + studio lighting
    floor = make_box("Floor", -500, -500, -2.0, 1100, 1100, 2.0)
    floor.data.materials.append(make_mat("FloorDark", (0.015, 0.01, 0.025), metallic=0.1, roughness=0.55))

    def add_light(name, loc, energy, color, size=60.0):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy * 3.8
        ld.color = color
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        direction = Vector((OUT_W / 2, OUT_H / 2, 12.0)) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    add_light("KeyLight", (-35, -75, 145), 32000, (0.90, 0.96, 1.0), 90.0)
    add_light("FillLight", (150, -60, 120), 22000, (0.85, 0.90, 1.0), 85.0)
    add_light("Front", (-45,-68,46), 12500, (.72,.81,1), 80)
    add_light("CyanRim", (170, 130, 90), 22000, (0.0, 0.95, 1.0), 65.0)
    add_light("MagRim", (-50, 140, 80), 18000, (1.0, 0.10, 0.55), 65.0)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(os.getenv("SAMPLES", "8"))
    scene.cycles.max_bounces = 4
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = int(os.getenv("SCALE", "100"))
    scene.render.image_settings.file_format = "PNG"
    world = bpy.data.worlds.new("CyberWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.012, 0.006, 0.025, 1.0)
    bg.inputs["Strength"].default_value = 0.6

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 173
    cam = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    return cam, scene


def aim_camera(cam, loc, target):
    cam.location = loc
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def finish(obj, mat, bevel=0):
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Edge", "BEVEL")
        mod.width, mod.segments = bevel, 3
        mod.harden_normals = True
    return obj


def label(text, x, y, z, size, mat):
    data = bpy.data.curves.new(text, "FONT")
    data.body, data.align_x, data.align_y, data.size = text, "CENTER", "CENTER", size
    obj = bpy.data.objects.new(text, data)
    bpy.context.collection.objects.link(obj)
    obj.location = x, y, z
    finish(obj, mat)


def populate(base, face, exploded, mats):
    global board_objects
    black, steel, gold, cyan, pink, amber, key, ink = (
        mats["mat_"+k] for k in ("ic", "bat", "gold", "cyan", "mag", "amber", "key", "knob"))
    white = make_mat("Legend", (.87, .89, .98), 0, .6)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(board_file))
    imported = set(bpy.data.objects) - before
    for obj in imported:
        if not obj.parent:
            obj.scale *= 1000
            obj.location = OX, OUT_H-OY, base
    mounted = {o.name for o in imported}
    z = base + 1.571
    # Fallback models for parts missing from the local KiCad STEP installation.
    for ref, pos in PARTS.items():
        if ref in mounted or ref.startswith("TP"):
            continue
        x, y = center(pos)
        if ref.startswith("ENC"):
            finish(make_box(ref, x-5.8, y-6.25, z, 11.6, 12.5, BODY_HEIGHT), steel, .38)
            finish(make_cyl("Bushing", x, y, z+BODY_HEIGHT, 3.5, 4), gold, .12)
            finish(make_cyl("Spindle", x, y, z+10.5, 3, 9.5), steel, .18)
            for dx, dy in [(i, -7.5) for i in (-2.5, 0, 2.5)] + [(-2.5, 7), (2.5, 7), (-5.6, 0), (5.6, 0)]:
                finish(make_cyl("Terminal", x+dx, y+dy, z-3.1, .32, 3.5, 12), steel)
        elif ref.startswith(("K","SW")):
            finish(make_box(ref, x-2.6, y-2.6, z, 5.2, 5.2, 1.45), black, .28)
            finish(make_box("SwitchPlate", x-2.5, y-2.5, z+1.45, 5, 5, .25), steel, .12)
            finish(make_cyl("Plunger", x, y, z+1.7, 1.55, .8), black, .14)
        elif ref in ("J7","J8","J2"):
            finish(make_box(ref,x-3, y-6, z, 6, 13, 5.6), black,.25)
            for radius, depth, mat in [(2.7, 3.2, steel), (1.8, 3.3, ink)]:
                obj = finish(make_cyl("Jack",0,0,0,radius,depth),mat,.08)
                obj.rotation_euler.x = -math.pi/2
                obj.location = x,y+7,z+2.8
        elif ref == "J4":
            finish(make_box(ref,x-4.5,y-3,z,9,8.8,3.25),steel,.55)
            finish(make_box("USB socket",x-3.9,y+5.62,z+.42,7.8,.23,2.36),black,.10)
        else:
            raise RuntimeError(f"Missing model for {ref}")
        mounted.add(ref)
    print("Board components:", len(set(PARTS) & mounted))
    board_objects = set(bpy.data.objects) - before
    finish(make_box("LiPo", OX+16, OY+12, 2.45, 65, 48, 6.5), steel, 1.6)
    finish(make_box("Battery tape", OX+16, OY+12, 8.95, 65, 4, .15), gold)
    x,y = center(DISPLAY)
    if exploded:
        x -= 25
    glass = z+PANEL_BOTTOM if not exploded else 57
    finish(make_box("ST7789",x-PANEL[0]/2,y-PANEL[1]/2,glass,*PANEL,1.6),black,.28)
    screen = finish(make_box("240x320",x-15.3,y-20.4,glass+1.6,*ACTIVE,.4),mats["mat_tft"])
    uv = screen.data.uv_layers.new()
    for i, loop in enumerate(screen.data.loops):
        v = screen.data.vertices[loop.vertex_index].co
        uv.data[i].uv = ((v.x-x)/30.6+.5,(v.y-y)/40.8+.5)
    top = face+FRONT_Z
    label("F M   /   0 1         128.0", x, y+17.2, glass+2.03, 1.9, white)
    for panel in ("ReplicantSynth_Front","ReplicantSynth_Back"):
        mod = bpy.data.objects[panel].modifiers.new("Machined edges","BEVEL")
        mod.width,mod.segments,mod.harden_normals = .42,4,True
    label("R E P L I C A N T", OX+54, OUT_H-13, top+.02, 4.1, white)
    label("S Y N T H    /    0 1", OX+54, OUT_H-18, top+.02, 2.25, cyan)
    for px, text in [(30.5,"USB"), (44,"MIDI IN"),(56,"MIDI OUT"),(68,"AUDIO")]:
        label(text, OX+px,OUT_H-3.4,top+.02,1.7,white)
    lift = 10 if exploded else 0
    x,y = center(PARTS["SW1"])
    finish(make_cyl("PWR",x,y,z+2.5,2.4,10.7),ink,.28)
    finish(make_cyl("Power mark",x,y,z+13.2,1.1,.08),amber)
    for i, name in enumerate(("TUNE","DECAY","COLOR","DRIVE","CUT","RES","DELAY","MIX")):
        x,y = center(PARTS[f"ENC{i+1}"])
        tint = cyan if i<4 else pink
        bottom = top+KNOB_LIFT+lift
        label(name,x,y-7.4,top+.02,1.65,white)
        finish(make_cyl("Knob",x,y,bottom,KNOB,10.4,64),ink,.36)
        finish(make_cyl("Trim",x,y,bottom+9.6,KNOB,.35,64),tint,.05)
        finish(make_cyl("Cap",x,y,bottom+10.3,4.48,.4,64),black,.15)
        a = (i*1.7-1.1)%4.4-2.2
        mark = finish(make_box("Index",-.21,1,0,.42,3,.08),tint)
        mark.location = x,y,bottom+10.71
        mark.rotation_euler.z = a
        for j in range(11):
            a = (j-5)*.44
            finish(make_cyl("Tick",x+5.98*math.sin(a),y+5.98*math.cos(a),top+.02,.14,.025,10),white)
    for i in range(1,25):
        x,y = center(PARTS[f"K{i}"])
        cap = top-.45+lift
        finish(make_cyl("Key stem",x,y,z+2.5,1.55,8.9),black,.13)
        finish(make_box("Key",x-3.23,y-3.23,cap,6.46,6.46,3.25),key,.55)
        text = str(i).zfill(2) if i<=16 else ("REC","PLAY","STOP","FX","SEQ","KIT","ALT","FN")[i-17]
        label(text,x,y-.35,cap+3.28,2.42 if i<=16 else 1.62,white)
        tint = pink if i in (1,5,9,13,17) else amber if i in (18,19) else cyan
        finish(make_box("Stripe",x-1.7,y+1.84,cap+3.26,3.4,.36,.05),tint)


def render_all(front, back):
    cam, scene = setup_render_scene(front, back)
    def shot(name, loc, target, scale):
        cam.data.ortho_scale = scale
        aim_camera(cam, loc, target)
        scene.render.filepath = str(MEDIA_DIR / (name+".png"))
        bpy.ops.render.render(write_still=True)
    c = OUT_W/2
    if os.getenv("EXPORT_GLB"):
        # Preserve the KiCad hierarchy and convert scene millimeters to glTF meters.
        bpy.ops.object.select_all(action="DESELECT")
        for obj in list(scene.objects):
            if obj.type == "FONT":
                obj.select_set(True)
                bpy.context.view_layer.objects.active = obj
        bpy.ops.object.convert(target="MESH")
        bpy.ops.object.select_all(action="DESELECT")
        assembly = bpy.data.objects.new("ReplicantSynth", None)
        scene.collection.objects.link(assembly)
        for obj in list(scene.objects):
            if obj.name != "Floor" and obj.type in ("EMPTY", "MESH"):
                obj.select_set(True)
                if obj != assembly and obj.parent is None:
                    obj.parent = assembly
        assembly.scale = (.001,)*3
        bpy.ops.export_scene.gltf(filepath=str(ROOT/"assets/ReplicantSynth.glb"),
                                  use_selection=True, export_apply=True, export_format="GLB")
        return
    if os.getenv("SPIN"):
        scene.render.resolution_x = scene.render.resolution_y = 640
        scene.render.resolution_percentage = 100
        scene.cycles.samples = 3
        scene.render.use_persistent_data = True
        for frame in range(48):
            a = math.tau * frame / 48
            shot(str(Path(work)/f"frame{frame:02d}"),
                 (c+180*math.sin(a),c-180*math.cos(a),154),(c,c,16),158)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "12",
                        "-i", str(Path(work)/"frame%02d.png"), "-filter_complex",
                        "split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
                        "-loop", "0", str(MEDIA_DIR/"synth_spin.gif")], check=True)
        return
    shot("synth_hero", (-28,-125,189), (c,c,16), 168)
    shot("synth_top", (c,c,200), (c,c,10), 137)
    shot("synth_rear", (-50,210,120), (c,c,16), 166)
    for obj in bpy.data.objects:
        if obj.type in ("FONT", "MESH") and obj.name.startswith(("ReplicantSynth_Front","Knob","Cap","Index","Key","Stripe","Tick","Trim")):
            obj.hide_render = True
        if obj.type == "FONT" and not obj.name.startswith("F M"):
            obj.hide_render = True
    shot("synth_open",(-35,-130,212),(c,c,18),158)
    for obj in bpy.data.objects:
        if obj not in board_objects and obj.type in ("MESH","FONT"):
            obj.hide_render = True
    shot("pcb_top_v1",(c,c,200),(c,c,13),125)
    light = bpy.data.objects["KeyLight"]
    light.location.z *= -1
    light.rotation_euler = (Vector((c,c,12))-light.location).to_track_quat("-Z","Y").to_euler()
    light.data.energy *= 2
    shot("pcb_bottom_v1",(c,c,-200),(c,c,13),125)
    light.data.energy /= 2
    light.location.z *= -1
    light.rotation_euler = (Vector((c,c,12))-light.location).to_track_quat("-Z","Y").to_euler()
    shot("pcb_assembled",(131,-128,150),(c,c,18),159)
    clear_scene()
    cam,scene = setup_render_scene(build_front_shell(),build_back_shell(),True)
    shot("synth_exploded",(-65,-180,151),(c-5,c,50),210)


def build_keycaps():
    """Build 24x K1-K24 Syntakt-style plunger keycaps + 1x SW1 round power button,
    oriented upside-down (flat keycap top at Z=0) for 100% support-free FDM/SLA printing.
    Geometry matches FRONT_Z=14.0 mm, TOP_WALL=2.2 mm, TS-1187A switch height=1.5 mm:
      - Cap top (Z=0..4.0 mm):   6.4 x 6.4 mm (0.30 mm clearance in 7.0 x 7.0 mm cutout; protrudes 1.8 mm)
      - Retaining flange (4..5.2): 8.2 x 8.2 mm (trapped under roof so keycaps cannot fall out)
      - Actuator stem (5.2..14.1): 3.2 x 3.2 mm (rests 0.1 mm above 1.5 mm TS-1187A switch)
    """
    objs = []
    pitch = 11.0
    for idx in range(24):
        cx = (idx % 6) * pitch
        cy = (idx // 6) * pitch
        cap = make_box(f"keycap_{idx + 1}", cx - 3.2, cy - 3.2, 0.0, 6.4, 6.4, 4.0)
        bool_op(cap, make_box(f"kc_flange_{idx}", cx - 4.1, cy - 4.1, 3.9, 8.2, 8.2, 1.3), "UNION")
        bool_op(cap, make_box(f"kc_stem_{idx}", cx - 1.6, cy - 1.6, 5.1, 3.2, 3.2, 9.0), "UNION")
        objs.append(cap)

    # Power button (SW1, round Ø5.0 mm inside Ø5.6 mm hole)
    px, py = 6 * pitch + 2.0, 0.0
    pwr = make_cyl("pwr_cap", px, py, 0.0, 2.5, 4.0, 48)
    bool_op(pwr, make_cyl("pwr_flange", px, py, 3.9, 3.4, 1.3, 48), "UNION")
    bool_op(pwr, make_cyl("pwr_stem", px, py, 5.1, 1.5, 9.0, 32), "UNION")
    objs.append(pwr)
    return objs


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

    # 2. Export 24x K1-K24 + 1x SW1 support-free 3D-printable keycaps plate
    keycaps = build_keycaps()
    bpy.ops.object.select_all(action="DESELECT")
    for k in keycaps:
        k.select_set(True)
    if hasattr(bpy.ops.wm, "stl_export"):
        bpy.ops.wm.stl_export(filepath=str(SHELL_DIR / "replicant_synth_keycaps.stl"), export_selected_objects=True)
    else:
        bpy.ops.export_mesh.stl(filepath=str(SHELL_DIR / "replicant_synth_keycaps.stl"), use_selection=True)
    print(f"Exported {SHELL_DIR / 'replicant_synth_keycaps.stl'} ({(SHELL_DIR / 'replicant_synth_keycaps.stl').stat().st_size / 1024:.1f} KB)")
    for k in keycaps:
        bpy.data.objects.remove(k, do_unlink=True)

    render_all(front, back)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        board_file = Path(work) / "board.glb"
        # Build a clean mechanical assembly. Missing library models are handled below.
        subprocess.run(["kicad-cli", "pcb", "export", "glb", "--include-pads",
                        "--include-silkscreen", "--include-soldermask", "-o", str(board_file),
                        str(PCB)], check=True)
        main()
