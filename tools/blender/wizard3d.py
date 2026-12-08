"""3D wizard tales: the wizard in his candle-lit tower study tells a story while the
story's real pictures appear in a big golden frame on an easel. One reusable set;
each video is driven by a plan file (made by tools/wizard3d_plan.py) that says when
each shot starts, which picture or big word it shows, and when the wizard talks.

Run with Blender's Python (bpy 4.2):
python wizard3d.py PLAN.json OUT_DIR [--still FRAME] [--samples N] [--scale PCT] [--start F --end F]

PLAN.json: {"fps": 24, "frames": N, "talk": [[t0, t1], ...],
            "shots": [{"start": s, "end": e, "picture": "path.jpg" | null, "big": "WORD" | null,
                       "pose": "idle|point|cast|shrug"}]}"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]


def opt(name, default, cast=int):
    return cast(args[args.index(name) + 1]) if name in args else default


PLAN_PATH, OUT = Path(args[0]), Path(args[1])
PLAN = json.loads(PLAN_PATH.read_text())
BASE = PLAN_PATH.parent
STILL = opt("--still", None)
SAMPLES = opt("--samples", 32)
SCALE = opt("--scale", 100)
FPS = int(PLAN.get("fps", 24))
FRAMES = int(PLAN["frames"])
START, END = opt("--start", 1), opt("--end", FRAMES)
rng = random.Random(11)


def fr(t):
    """Seconds to a frame number (frames start at 1)."""
    return 1 + int(round(t * FPS))


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 2
scene.cycles.transmission_bounces = 2
scene.cycles.caustics_reflective = False
scene.cycles.caustics_refractive = False
scene.cycles.sample_clamp_indirect = 3.0
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.03
scene.cycles.light_sampling_threshold = 0.02
scene.render.use_persistent_data = True
scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
scene.render.resolution_percentage = SCALE
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, FRAMES
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "Standard"

# ------------------------------------------------------------------ helpers


def principled(m):
    return m.node_tree.nodes["Principled BSDF"]


def mat(name, color, rough=0.6, metal=0.0, emit=None, strength=0.0, noise=None, bump=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = principled(m)
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    if noise:  # mottled colour, optionally bumpy
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = noise[0]
        tex.inputs["Detail"].default_value = 8
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (*noise[1], 1)
        ramp.color_ramp.elements[1].color = (*color, 1)
        nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        if bump:
            bp = nt.nodes.new("ShaderNodeBump")
            bp.inputs["Strength"].default_value = bump
            nt.links.new(tex.outputs["Fac"], bp.inputs["Height"])
            nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def stones(name, color, dark):
    """A stone-block wall: a brick texture with mottled blocks and dark mortar, bumped."""
    m = mat(name, color, rough=0.9)
    nt = m.node_tree
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Color1"].default_value = (*color, 1)
    br.inputs["Color2"].default_value = (*[c * 0.8 for c in color], 1)
    br.inputs["Mortar"].default_value = (*dark, 1)
    br.inputs["Scale"].default_value = 12.0
    br.inputs["Mortar Size"].default_value = 0.025
    br.inputs["Brick Width"].default_value = 0.9
    br.inputs["Row Height"].default_value = 0.4
    nt.links.new(br.outputs["Color"], principled(m).inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.6
    nt.links.new(br.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], principled(m).inputs["Normal"])
    return m


def planks(name):
    m = mat(name, (0.42, 0.26, 0.14), rough=0.55)
    nt = m.node_tree
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 3.5
    wave.inputs["Distortion"].default_value = 4
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.3, 0.17, 0.08, 1)
    ramp.color_ramp.elements[1].color = (0.5, 0.31, 0.16, 1)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], principled(m).inputs["Base Color"])
    return m


def image_mat(name, path, strength=1.0):
    """A picture that shows its true colours whatever the lighting (emission)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(path))
    em.inputs["Strength"].default_value = strength
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m, tex.image


def smooth(o):
    for p in o.data.polygons:
        p.use_smooth = True


def box(name, loc, size, material, bevel=0.0, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def cyl(name, loc, r, depth, material, rot=(0, 0, 0), verts=32, parent=None, r2=None):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc, rotation=rot, vertices=verts)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=depth, location=loc, rotation=rot,
                                        vertices=verts)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(material)
    smooth(o)
    if parent:
        o.parent = parent
    return o


def sphere(name, loc, r, material, scale=(1, 1, 1), parent=None, seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=seg, ring_count=seg // 2)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    o.data.materials.append(material)
    smooth(o)
    if parent:
        o.parent = parent
    return o


def empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    e.location = loc
    if parent:
        e.parent = parent
    return e


def show(o, frame, visible):
    for ob in [o, *o.children_recursive]:
        ob.hide_render = not visible
        ob.keyframe_insert("hide_render", frame=frame)


def linear(o):
    if o.animation_data and o.animation_data.action:
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"


# ------------------------------------------------------------------ materials

STONE = stones("stone", (0.42, 0.39, 0.36), (0.16, 0.14, 0.13))
FLOOR = planks("floor")
WOOD = mat("wood", (0.36, 0.2, 0.1), rough=0.55, noise=(25, (0.26, 0.14, 0.07)), bump=0.15)
DARKWOOD = mat("darkwood", (0.2, 0.11, 0.06), rough=0.5)
GOLD = mat("gold", (1.0, 0.76, 0.3), rough=0.28, metal=1.0)
PARCH = mat("parchment", (0.93, 0.85, 0.66), rough=0.8, noise=(6, (0.82, 0.7, 0.5)))
INK = mat("ink", (0.12, 0.08, 0.2), rough=0.5)
WAX = mat("wax", (0.95, 0.9, 0.78), rough=0.6)
FLAME = mat("flame", (1.0, 0.7, 0.3), emit=(1.0, 0.62, 0.22), strength=25)
MOON = mat("moonsky", (0.1, 0.16, 0.35), emit=(0.25, 0.4, 0.85), strength=1.6)
SKIN = mat("skin", (0.96, 0.8, 0.68), rough=0.5)
EYE = mat("eye", (0.02, 0.02, 0.02), rough=0.15)
MOUTH = mat("mouth", (0.25, 0.05, 0.06), rough=0.6)
BEARD = mat("beard", (0.97, 0.97, 0.97), rough=0.9, noise=(40, (0.85, 0.85, 0.86)), bump=0.3)
ROBE = mat("robe", (0.3, 0.18, 0.62), rough=0.7, noise=(30, (0.22, 0.12, 0.48)), bump=0.15)
STAFF = mat("staff", (0.38, 0.22, 0.1), rough=0.7)
ORB = mat("orb", (0.6, 0.85, 1.0), emit=(0.55, 0.85, 1.0), strength=12)
STAR = mat("star", (1.0, 0.8, 0.25), emit=(1.0, 0.75, 0.2), strength=4)
SPARK = mat("spark", (1.0, 0.9, 0.5), emit=(1.0, 0.85, 0.45), strength=30)
BOOKS = [mat(f"book{i}", c, rough=0.6) for i, c in enumerate(
    [(0.55, 0.12, 0.1), (0.1, 0.3, 0.5), (0.18, 0.4, 0.18), (0.55, 0.42, 0.12), (0.35, 0.15, 0.4), (0.12, 0.12, 0.14)])]
POTION = [mat(f"potion{i}", c, rough=0.05, emit=c, strength=1.5) for i, c in enumerate(
    [(0.2, 0.9, 0.4), (0.9, 0.25, 0.6), (0.3, 0.5, 1.0)])]
RUG = mat("rug", (0.5, 0.1, 0.12), rough=0.95, noise=(14, (0.32, 0.06, 0.08)))

# ------------------------------------------------------------------ the study
# The camera looks along +Y. The easel with the frame stands left of centre,
# the wizard to its right; the back wall is at y = 3.

floor = box("floor", (0, 1.0, -0.05), (12, 10, 0.1), FLOOR)
rug = cyl("rug", (0.2, 0.2, 0.005), 1.9, 0.01, RUG, verts=64)
back = box("backwall", (0, 3.1, 3.0), (12, 0.3, 6.2), STONE)
box("ceiling", (0, 1.0, 6.05), (12, 10, 0.1), DARKWOOD)
for bx in (-3, -1.5, 0, 1.5, 3):
    box("beam", (bx, 1.0, 5.85), (0.25, 10, 0.3), WOOD)
for side in (-1, 1):
    w = box(f"sidewall{side}", (side * 4.2, 1.0, 3.0), (0.3, 8, 6.2), STONE)
    w.rotation_euler = (0, 0, side * math.radians(-18))
# an arched window in the back wall, moonlight outside
win = box("window", (1.9, 2.95, 3.4), (1.1, 0.05, 1.7), MOON)
sphere("window_arch", (1.9, 2.95, 4.25), 0.55, MOON, scale=(1, 0.05, 0.6))
for dx in (-0.6, 0.6):
    box("winpost", (1.9 + dx, 2.9, 3.6), (0.12, 0.12, 2.1), DARKWOOD)
box("winsill", (1.9, 2.85, 2.52), (1.4, 0.25, 0.1), DARKWOOD)
box("winbar", (1.9, 2.9, 3.4), (1.1, 0.06, 0.06), DARKWOOD)
box("winbar2", (1.9, 2.9, 3.4), (0.06, 0.06, 1.7), DARKWOOD)
# bookshelves on the left of the back wall
for k, (sx, sw) in enumerate(((-2.6, 1.6),)):
    box("shelf_side_l", (sx - sw / 2, 2.75, 2.0), (0.1, 0.5, 4.0), WOOD)
    box("shelf_side_r", (sx + sw / 2, 2.75, 2.0), (0.1, 0.5, 4.0), WOOD)
    for row in range(5):
        z = 0.35 + row * 0.82
        box("shelf", (sx, 2.75, z - 0.05), (sw, 0.5, 0.06), WOOD)
        x = sx - sw / 2 + 0.1
        while x < sx + sw / 2 - 0.12:
            bw = rng.uniform(0.07, 0.13)
            bh = rng.uniform(0.45, 0.68)
            tilt = math.radians(rng.choice((0, 0, 0, 8, -8)))
            box("book", (x + bw / 2, 2.72, z + bh / 2 - 0.02), (bw, 0.36, bh), rng.choice(BOOKS),
                rot=(0, tilt, 0))
            x += bw + 0.01
# a desk at the right with candles, potions and a big open book
desk = box("desk", (2.7, 1.9, 0.78), (1.8, 0.9, 0.08), WOOD, bevel=0.02)
for lx in (-0.8, 0.8):
    for ly in (-0.35, 0.35):
        box("leg", (2.7 + lx, 1.9 + ly, 0.38), (0.08, 0.08, 0.76), DARKWOOD)
box("openbook_l", (2.45, 1.8, 0.84), (0.42, 0.55, 0.03), PARCH, rot=(0, math.radians(-6), 0))
box("openbook_r", (2.87, 1.8, 0.84), (0.42, 0.55, 0.03), PARCH, rot=(0, math.radians(6), 0))
for i, (px, py) in enumerate(((3.35, 2.1), (3.2, 2.2), (3.45, 2.25))):
    cyl("potion", (px, py, 0.95), 0.07, 0.2, POTION[i])
    sphere("potion_b", (px, py, 0.87), 0.09, POTION[i])
CANDLES = []
for cx, cy, ch in ((1.95, 1.7, 0.28), (2.15, 2.05, 0.4), (3.5, 1.65, 0.32), (-3.0, 1.5, 0.5)):
    base_z = 0.82 if cx > 0 else 0.0
    if cx < 0:  # a tall floor candlestick on the left
        cyl("stick", (cx, cy, 0.55), 0.05, 1.1, GOLD)
        cyl("dish", (cx, cy, 1.1), 0.14, 0.03, GOLD)
        base_z = 1.12
    cyl("candle", (cx, cy, base_z + ch / 2), 0.05, ch, WAX)
    fl = sphere("flame", (cx, cy, base_z + ch + 0.05), 0.035, FLAME, scale=(1, 1, 1.8), seg=12)
    bpy.ops.object.light_add(type="POINT", location=(cx, cy - 0.05, base_z + ch + 0.12))
    lamp = bpy.context.object
    lamp.data.energy = 25
    lamp.data.color = (1.0, 0.62, 0.3)
    lamp.data.shadow_soft_size = 0.05
    CANDLES.append((fl, lamp))

# ------------------------------------------------------------------ the easel and the golden frame

FRAME_X, FRAME_Z, FRAME_Y = -0.75, 2.55, 1.2
FW, FH = 2.1, 2.1  # the inner area of the frame
TILT = math.radians(-8)
easel = empty("easel", (FRAME_X, FRAME_Y, 0))
for lx, ang in ((-0.75, -10), (0.75, 10)):
    box("easel_leg", (lx, 0.15, 1.6), (0.08, 0.08, 3.3), WOOD, rot=(math.radians(-8), math.radians(ang), 0),
        parent=easel)
box("easel_back", (0, 0.6, 1.4), (0.08, 0.08, 2.9), WOOD, rot=(math.radians(14), 0, 0), parent=easel)
box("easel_ledge", (0, -0.05, FRAME_Z - FH / 2 - 0.22), (2.0, 0.22, 0.07), WOOD, parent=easel)
frame = empty("frame", (FRAME_X, FRAME_Y - 0.1, FRAME_Z))
frame.rotation_euler = (TILT, 0, 0)
T = 0.16  # frame bar width
for name, loc, size in (("top", (0, 0, FH / 2 + T / 2), (FW + 2 * T, 0.12, T)),
                        ("bottom", (0, 0, -FH / 2 - T / 2), (FW + 2 * T, 0.12, T)),
                        ("left", (-FW / 2 - T / 2, 0, 0), (T, 0.12, FH)),
                        ("right", (FW / 2 + T / 2, 0, 0), (T, 0.12, FH))):
    box(f"frame_{name}", loc, size, GOLD, bevel=0.04, parent=frame)
for cx in (-1, 1):  # little gold knobs at the corners
    for cz in (-1, 1):
        sphere("knob", (cx * (FW / 2 + T / 2), -0.06, cz * (FH / 2 + T / 2)), 0.1, GOLD, parent=frame)
backing = box("backing", (0, 0.03, 0), (FW, 0.02, FH), PARCH, parent=frame)

# one plane per shot: a picture (scaled to fit the frame) or a big word on parchment
SHOTS = PLAN["shots"]
panels = []
for i, sh in enumerate(SHOTS):
    holder = empty(f"panel{i}", (0, -0.005, 0), parent=frame)
    if sh.get("picture"):
        m, img = image_mat(f"pic{i}", BASE / sh["picture"])
        iw, ih = img.size
        k = min(FW / iw, FH / ih)
        pw, ph = iw * k, ih * k
        bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0), rotation=(math.pi / 2, 0, 0))
        p = bpy.context.object
        p.scale = (pw, ph, 1)
        p.data.materials.append(m)
        p.parent = holder
    elif sh.get("big"):
        bpy.ops.object.text_add(location=(0, -0.02, 0), rotation=(math.pi / 2, 0, 0))
        tx = bpy.context.object
        tx.data.body = str(sh["big"]).upper()
        tx.data.align_x, tx.data.align_y = "CENTER", "CENTER"
        tx.data.extrude = 0.03
        tx.data.size = 0.5
        tx.data.materials.append(INK)
        tx.parent = holder
        bpy.context.view_layer.update()
        dims = tx.dimensions
        if dims.x > FW * 0.9:
            tx.data.size = 0.5 * FW * 0.9 / dims.x
    panels.append(holder)

for i, (holder, sh) in enumerate(zip(panels, SHOTS)):
    a, b = fr(sh["start"]), fr(sh["end"])
    show(holder, 1, False)
    show(holder, a, True)
    if i + 1 < len(SHOTS):
        show(holder, b, False)
    # a little pop as each picture appears
    holder.scale = (0.85, 0.85, 0.85)
    holder.keyframe_insert("scale", frame=a)
    holder.scale = (1.03, 1.03, 1.03)
    holder.keyframe_insert("scale", frame=a + 5)
    holder.scale = (1.0, 1.0, 1.0)
    holder.keyframe_insert("scale", frame=a + 9)

# ------------------------------------------------------------------ the wizard

WIZ_X, WIZ_Y = 0.85, 0.15
S = 1.25  # bigger than the toy wizards in the bunker test


def build_wizard():
    root = empty("wizard", (WIZ_X, WIZ_Y, 0))
    root.scale = (S, S, S)
    root.rotation_euler = (0, 0, math.radians(18))  # turned a little towards the frame
    body = cyl("robe", (0, 0, 0.53), 0.42, 1.05, ROBE, verts=48, r2=0.14, parent=root)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.27, minor_radius=0.035, location=(0, 0, 0.62))
    belt = bpy.context.object
    belt.data.materials.append(GOLD)
    belt.parent = root
    for k in range(7):  # stars on the robe
        a = -1.3 + k * 0.42
        hgt = 0.2 + (k % 3) * 0.2
        rr = 0.42 - hgt * 0.27
        sphere("star", (math.sin(a) * rr, -math.cos(a) * rr, hgt), 0.035, STAR, seg=10, parent=root)
    head = empty("head", (0, 0, 1.24), parent=root)
    sphere("face", (0, 0, 0), 0.24, SKIN, parent=head)
    for ex in (-0.08, 0.08):
        sphere("eye", (ex, -0.215, 0.05), 0.032, EYE, seg=12, parent=head)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=0.015, location=(ex, -0.2, 0.11),
                                            rotation=(math.pi / 2, 0, 0.0))
        brow = bpy.context.object
        brow.scale = (1, 0.25, 1)
        brow.data.materials.append(BEARD)
        brow.parent = head
    sphere("nose", (0, -0.25, -0.02), 0.05, SKIN, seg=12, parent=head)
    mouth = sphere("mouth", (0, -0.225, -0.1), 0.045, MOUTH, scale=(1.3, 0.5, 0.25), seg=12, parent=head)
    beard = cyl("beard", (0, -0.13, -0.26), 0.2, 0.55, BEARD, rot=(math.pi - 0.25, 0, 0), r2=0.0, parent=head)
    for sx in (-1, 1):
        sphere("moustache", (sx * 0.07, -0.235, -0.07), 0.06, BEARD, scale=(1.4, 0.7, 0.6), seg=12, parent=head)
    cyl("brim", (0, 0, 0.19), 0.4, 0.04, ROBE, verts=48, parent=head)
    cyl("band", (0, 0, 0.24), 0.26, 0.07, GOLD, verts=48, parent=head)
    cyl("hat", (0, 0, 0.51), 0.26, 0.6, ROBE, verts=48, r2=0.08, parent=head)
    tip = cyl("hat_tip", (0.1, 0, 0.86), 0.08, 0.35, ROBE, rot=(0, math.radians(-40), 0), verts=24, r2=0.0,
              parent=head)
    sphere("hatstar", (0.0, -0.2, 0.51), 0.045, STAR, seg=12, parent=head)
    arms = {}
    for side in (-1, 1):
        piv = empty(f"shoulder{side}", (side * 0.2, 0, 1.0), parent=root)
        cyl("sleeve", (side * 0.12, -0.05, -0.18), 0.075, 0.42, ROBE, rot=(0, side * 0.6, 0), verts=16, parent=piv)
        sphere("hand", (side * 0.24, -0.08, -0.36), 0.07, SKIN, seg=12, parent=piv)
        arms[side] = piv
    staff_arm = arms[1]
    cyl("staff", (0.26, -0.12, -0.05), 0.03, 1.7, STAFF, verts=12, parent=staff_arm)
    orb = sphere("orb", (0.26, -0.12, 0.85), 0.11, ORB, parent=staff_arm)
    bpy.ops.object.light_add(type="POINT", location=(0.26, -0.3, 0.85))
    glow = bpy.context.object
    glow.data.energy = 20
    glow.data.color = (0.55, 0.85, 1.0)
    glow.parent = staff_arm
    return root, head, mouth, arms, glow


wiz, head, mouth, arms, orb_light = build_wizard()

# idle: a gentle sway and breathing all the way through
for f in range(1, FRAMES + 1, 12):
    t = (f - 1) / FPS
    wiz.rotation_euler = (0, 0, math.radians(18 + 3 * math.sin(t * 0.9)))
    wiz.keyframe_insert("rotation_euler", frame=f)
    head.rotation_euler = (math.radians(3 * math.sin(t * 1.3)), 0, math.radians(6 * math.sin(t * 0.7)))
    head.keyframe_insert("rotation_euler", frame=f)

# talking: the mouth opens and closes while a word is being said
mouth.scale = (1.3, 0.5, 0.25)
mouth.keyframe_insert("scale", frame=1)
for t0, t1 in PLAN.get("talk", []):
    a, b = fr(t0), fr(t1)
    f = a
    while f < b:
        mouth.scale = (1.3, 0.5, 0.9)
        mouth.keyframe_insert("scale", frame=f)
        mouth.scale = (1.3, 0.5, 0.35)
        mouth.keyframe_insert("scale", frame=min(f + 2, b))
        f += 4
    mouth.scale = (1.3, 0.5, 0.25)
    mouth.keyframe_insert("scale", frame=b + 1)

# gestures: each shot starts with a pose; the staff arm flourishes when a new picture appears
POSES = {  # (staff arm y-rotation, free arm y-rotation)
    "idle": (0.0, 0.0),
    "point": (0.0, 1.9),   # free arm reaches out towards the frame
    "cast": (-0.45, 0.6),  # staff lifted out to the side
    "shrug": (-0.2, 1.0),
}
for i, sh in enumerate(SHOTS):
    a = fr(sh["start"])
    staff, free = POSES.get(sh.get("pose", "idle"), POSES["idle"])
    for arm, ang in ((arms[1], staff), (arms[-1], -free)):
        arm.keyframe_insert("rotation_euler", frame=max(1, a - 1))
        arm.rotation_euler = (0, ang, 0)
        arm.keyframe_insert("rotation_euler", frame=a + 8)
    # the orb flares as the picture appears
    orb_light.data.energy = 20
    orb_light.data.keyframe_insert("energy", frame=max(1, a - 1))
    orb_light.data.energy = 140
    orb_light.data.keyframe_insert("energy", frame=a + 3)
    orb_light.data.energy = 20
    orb_light.data.keyframe_insert("energy", frame=a + 14)

# sparkles: a little burst of light from the staff to the frame at each new shot
for i, sh in enumerate(SHOTS):
    a = fr(sh["start"])
    for k in range(10):
        sp = sphere("spark", (WIZ_X + 0.4, WIZ_Y - 0.3, 2.2), 0.025, SPARK, seg=8)
        sp.hide_render = True
        sp.keyframe_insert("hide_render", frame=1)
        sp.keyframe_insert("hide_render", frame=a - 1)
        sp.hide_render = False
        sp.keyframe_insert("hide_render", frame=a)
        sp.location = (WIZ_X + 0.3, WIZ_Y - 0.3, 2.1)
        sp.keyframe_insert("location", frame=a)
        sp.location = (FRAME_X + rng.uniform(-1.0, 1.0), FRAME_Y - 0.35, FRAME_Z + rng.uniform(-1.0, 1.0))
        sp.keyframe_insert("location", frame=a + 10 + k)
        sp.hide_render = True
        sp.keyframe_insert("hide_render", frame=a + 11 + k)

# drifting motes of dust in the air
for k in range(28):
    mote = sphere("mote", (rng.uniform(-2.5, 2.5), rng.uniform(-0.5, 2.5), rng.uniform(0.5, 4.5)), 0.012, STAR,
                  seg=8)
    x0, y0, z0 = mote.location
    mote.keyframe_insert("location", frame=1)
    mote.location = (x0 + rng.uniform(-0.4, 0.4), y0, z0 + rng.uniform(0.3, 0.8))
    mote.keyframe_insert("location", frame=FRAMES)
    linear(mote)

# candles flicker
for fl, lamp in CANDLES:
    for f in range(1, FRAMES + 1, 3):
        e = rng.uniform(18, 30)
        lamp.data.energy = e
        lamp.data.keyframe_insert("energy", frame=f)
        s = 1 + (e - 24) / 40
        fl.scale = (s, s, 1.8 * s)
        fl.keyframe_insert("scale", frame=f)

# ------------------------------------------------------------------ light and camera

world = bpy.data.worlds.new("night")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.02, 0.025, 0.05, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

bpy.ops.object.light_add(type="AREA", location=(1.9, 2.4, 3.4), rotation=(math.radians(-75), 0, 0))
moonlight = bpy.context.object
moonlight.data.energy = 120
moonlight.data.size = 1.2
moonlight.data.color = (0.55, 0.7, 1.0)
bpy.ops.object.light_add(type="AREA", location=(-0.5, -4.5, 4.5), rotation=(math.radians(55), 0, 0))
key = bpy.context.object  # warm key light from the front
key.data.energy = 260
key.data.size = 4
key.data.color = (1.0, 0.82, 0.62)
bpy.ops.object.light_add(type="AREA", location=(-0.75, -1.2, 2.6), rotation=(math.radians(90), 0, 0))
picfill = bpy.context.object  # keeps the gold frame bright
picfill.data.energy = 60
picfill.data.size = 2.5
picfill.data.color = (1.0, 0.9, 0.75)

bpy.ops.object.camera_add()
cam = bpy.context.object
scene.camera = cam
cam.data.lens = 30
cam.data.dof.use_dof = True
cam.data.dof.aperture_fstop = 4.0
focus = empty("focus", (FRAME_X, FRAME_Y - 0.2, FRAME_Z))
cam.data.dof.focus_object = focus


def aim(at):
    d = Vector(at) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


# Each shot: a slow push in. Odd shots start a little left, even ones a little right,
# so the picture is always big in the upper part and the wizard below it on the right.
LOOK = Vector((FRAME_X + 0.55, FRAME_Y, FRAME_Z - 0.55))
for i, sh in enumerate(SHOTS):
    a, b = fr(sh["start"]), fr(sh["end"])
    side = -1 if i % 2 else 1
    wide = 1.0 if i == 0 else 0.0  # the first shot starts wide to show the room
    for frame, dist, dx in ((a, 5.3 + 1.6 * wide, 0.3 * side), (b, 4.8, 0.12 * side)):
        cam.location = (LOOK.x + dx, LOOK.y - dist, LOOK.z + 0.2 + 0.3 * wide)
        aim(LOOK)
        cam.keyframe_insert("location", frame=frame)
        cam.keyframe_insert("rotation_euler", frame=frame)
for fc in cam.animation_data.action.fcurves:  # hard cuts between shots, smooth inside each
    for k in fc.keyframe_points:
        k.interpolation = "BEZIER"

# finish: soft glow on bright things and a gentle vignette
scene.use_nodes = True
ct = scene.node_tree
rl = ct.nodes["Render Layers"]
comp = ct.nodes["Composite"]
glare = ct.nodes.new("CompositorNodeGlare")
glare.glare_type = "FOG_GLOW"
glare.quality = "HIGH"
glare.threshold = 0.9
glare.size = 7
glare.mix = -0.6
ell = ct.nodes.new("CompositorNodeEllipseMask")
ell.width, ell.height = 0.95, 0.8
blur = ct.nodes.new("CompositorNodeBlur")
blur.size_x = blur.size_y = 220
mixv = ct.nodes.new("CompositorNodeMixRGB")
mixv.blend_type = "MULTIPLY"
mixv.inputs[0].default_value = 0.4
ct.links.new(rl.outputs["Image"], glare.inputs["Image"])
ct.links.new(ell.outputs["Mask"], blur.inputs["Image"])
ct.links.new(glare.outputs["Image"], mixv.inputs[1])
ct.links.new(blur.outputs["Image"], mixv.inputs[2])
ct.links.new(mixv.outputs["Image"], comp.inputs["Image"])

OUT.mkdir(parents=True, exist_ok=True)
if STILL:
    scene.frame_set(STILL)
    scene.render.filepath = str(OUT / f"still_{STILL:04d}.png")
    bpy.ops.render.render(write_still=True)
else:
    scene.frame_start, scene.frame_end = START, min(END, FRAMES)
    scene.render.filepath = str(OUT / "f_")
    bpy.ops.render.render(animation=True)
print("done")
