"""Blender scene for the printed enclosure. Run via render_hdmi.py."""
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

folder = Path(sys.argv[sys.argv.index("--")+1])
root = Path(__file__).resolve().parents[1]
media = root / "docs/media"
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 5
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 3
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.world = bpy.data.worlds.new("Studio")
scene.world.color = (.42, .46, .63)
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"


def material(name, color, metallic=0, rough=.38):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    return mat


lilac = material("Iris", (.29, .17, .68))
plum = material("Aubergine", (.09, .044, .21))
black = material("Charcoal", (.018, .019, .033))
graphite = material("Graphite", (.055, .063, .083))
steel = material("Nickel", (.60, .64, .71), .8, .28)
gold = material("Contacts", (.93, .50, .11), .62)
green = material("PCB", (.014, .12, .068))
glass = material("Glass", (.014, .071, .11), .52, .14)
card, console = [], []


def finish(o, mat, bevel, group):
    o.data.materials.append(mat)
    if bevel:
        mod = o.modifiers.new("Edge highlights", "BEVEL")
        mod.width, mod.segments = bevel, 3
        mod.harden_normals = True
        o.modifiers.new("Normals", "WEIGHTED_NORMAL")
    group.append(o)
    return o


def stl(path, mat, transform, group):
    bpy.ops.wm.stl_import(filepath=str(path))
    obj = bpy.context.object
    for v in obj.data.vertices:
        x, y, z = transform(*v.co)
        v.co = (x, -z, y)
    obj.data.update()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    return finish(obj, mat, .23, group)


def block(x, y, z, w, h, d, mat, bevel=.12):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x+w/2, -z-d/2, y+h/2))
    o = bpy.context.object
    o.dimensions = (w, d, h)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, mat, bevel, card)


def disc(x, y, z, r, height, mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=height,
                                       location=(x, -z, y+height/2))
    return finish(bpy.context.object, mat, .06, card)


for name, mat, transform in [
    ("front", lilac, lambda x,y,z: (60.5-x,y,6.9-z)),
    ("back", plum, lambda x,y,z: (x,y,z-19.5)),
    ("lid", lilac, lambda x,y,z: (x-6.25,y+26.1,z-21)),
]:
    stl(root / f"hardware/hdmi/rr_card_shell_{name}.stl", mat, transform, card)

# Simplified internal board and port bodies visible through the real cutouts.
block(1.5, 13.5, -1.2, 57.5, 64, 1.2, green)
block(4.25, 1.5, -1.2, 52, 12, 1.2, green)
for i in range(32):
    block(6.4+i*1.5, 1.55, 0, 1.05, 7, .035, gold, 0)
for x in (42.4, 53.65):
    block(x-3, 63.5, 0, 6, 14.5, 5, black)
    disc(x, 78, 2.5, 2.5, 2.5, graphite)
    disc(x, 80.49, 2.5, 1.86, .06, black)
block(26.53, 69.82, 0, 8.94, 7.36, 3.26, steel, .55)
block(26.96, 77.16, .32, 8.08, .1, 2.6, black)
block(28, 77.25, 1.4, 6, .09, .46, graphite)
block(8.57, 60.67, 0, 13.86, 16.16, 1.68, steel)
block(9.1, 76.8, .2, 12.8, .1, 1.18, black)
block(52.2, 39.45, 0, 7.5, 6.5, 2.9, steel, .3)
block(59.66, 39.84, .3, .13, 5.72, 2.3, black)
block(59.78, 40.55, 1.23, .04, 4.3, .42, gold, 0)
block(54.85, 49.15, 0, 3.55, 4.7, 1.35, steel)
block(58.4, 50.4, .1, 1.6, 2.2, 1.15, black)
for name, mat in (("body", graphite), ("controls", black), ("screen", glass)):
    stl(folder / f"{name}.stl", mat, lambda x,y,z: (x*88.5/88,y*149.5/149,z), console)

bpy.ops.object.camera_add()
cam = scene.camera = bpy.context.object
cam.data.type = "ORTHO"
cam.data.clip_end = 2000
for pos, power, size, color in [
    ((-70,-140,180), 630000, 125, (1,.93,.85)),
    ((140,40,90), 470000, 90, (.63,.75,1)),
    ((-140,90,10), 350000, 80, (.97,.82,1)),
]:
    bpy.ops.object.light_add(type="AREA", location=pos)
    lamp = bpy.context.object
    lamp.data.energy, lamp.data.size, lamp.data.color = power, size, color
    lamp.rotation_euler = (Vector((30,0,45))-lamp.location).to_track_quat("-Z","Y").to_euler()


def render(path, angle, elevation, size, pocket=False):
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.cycles.samples = 16 if size > 700 else 4
    for o in console:
        o.hide_render = not pocket
    center = Vector((44.25, -8, 82.5) if pocket else (30.25, 7, 40))
    cam.data.ortho_scale = 196 if pocket else 114
    a = math.radians(angle)
    direction = Vector((math.sin(a), -math.cos(a), elevation)).normalized()
    cam.location = center + 350 * direction
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def exploded():
    from mathutils import Matrix
    for obj in console + card[3:]:
        obj.hide_render = True
    for obj, offset in zip(card[:3], (96, 0, -82)):
        obj.location.y -= offset
    # KiCad GLB uses metres. Rotate the XY board into the XZ display plane.
    before = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(folder / "board.glb"))
    for obj in set(scene.objects) - before:
        if not obj.parent:
            obj.matrix_world = (Matrix.Translation((1.5,-46,77.5)) @
                                Matrix.Rotation(math.pi/2, 4, "X") @
                                Matrix.Scale(1000, 4) @ obj.matrix_world)
    # KiCad GLB omits some VRML child transforms. Use the same simplified
    # jack bodies as in the turntable and a module envelope on the rear.
    for ref in ("J7", "J8", "U11"):
        node = scene.objects.get(ref)
        if node:
            for child in [node, *node.children_recursive]:
                child.hide_render = True
    for x in (42.4, 53.65):
        block(x-3, 63.5, 46, 6, 14.5, 5, black)
        disc(x, 78, 48.5, 2.5, 2.5, graphite)
        disc(x, 80.49, 48.5, 1.86, .06, black)
    block(3.8, 63.4, 43, 13, 12.3, 1.7, green)
    for i in range(32):
        block(6.4+i*1.5, 1.65, 46.03, 1.05, 7, .045, gold, 0)
    block(-3.75, 27.5, -63, 68, 50, 7, steel, 1.7)
    block(-3.8, 27.45, -63.1, 68.1, 4.2, 7.2, gold, .6)
    scene.render.resolution_x, scene.render.resolution_y = 1800, 910
    scene.cycles.samples = 14
    cam.data.ortho_scale = 261
    center = Vector((30, 0, 40))
    direction = Vector((1.55, -1, .38)).normalized()
    cam.location = center + 400 * direction
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(media / "exploded_hdmi.png")
    bpy.ops.render.render(write_still=True)


if "--exploded" in sys.argv:
    exploded()
    sys.exit()
render(media / "shell_preview_hdmi.png", 32, .42, 1200)
if "--test" in sys.argv:
    sys.exit()
for name in ("shell_spin", "pocket_inserted"):
    pocket = name == "pocket_inserted"
    if pocket:
        for o in card:
            o.location += Vector((14, -5.8, 86))
        render(media / "pocket_hdmi.png", 143, .41, 1200, True)
    (folder / name).mkdir(exist_ok=True)
    for i in range(48):
        render(folder / name / f"{i:03}.png", (143 if pocket else 36)+i*7.5,
               .36 if pocket else .48, 540, pocket)
