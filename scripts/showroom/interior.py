"""The inside of the Leonith showroom, built from the floor plan in
public/interior-plan/plan.html and rendered with Cycles.

    blender -b --python scripts/showroom/interior.py -- --real [--shot top] [--percent 50] [--samples 64] [--final]

Shots: top (the room from above with the ceiling off), entrance (standing
inside the doors), left, right. Renders go to media/interior/.

World coordinates match the exterior (exterior_concepts.py, concept D): x runs
across the front (-10.7 left wall … 10.7 right wall), the front glass is at
y = 2.0 and the back wall at y = 15.4, z is up. The plan's y (0 at the glass)
is world y - 2.

Every display holds the designs highlighted in the range sheet, read from
app/components/showroom/tiles.ts so the two never drift apart.
"""

import json
import math
import os
import re
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exterior_concepts as E  # noqa: E402  (helpers only: it builds nothing on import)
import photoreal  # noqa: E402

ROOT = E.ROOT
OUT = os.path.join(ROOT, "media", "interior")
SHOT = E.arg("--shot", "")
PERCENT = int(E.arg("--percent", "100"))

LEFT, RIGHT, FRONT, BACK, CEILING = -10.7, 10.7, 2.0, 15.4, 5.4
LINTEL = 3.6
RED = E.RED


def P(y):
    """World y for a distance from the front glass, as the plan measures it."""
    return FRONT + y


# --- The catalogue ---------------------------------------------------------------


def catalogue():
    """{size key: [(name, finish, texture), …]} from tiles.ts, in sheet order."""
    source = open(os.path.join(ROOT, "app", "components", "showroom", "tiles.ts")).read()
    out = {}
    for block in re.finditer(r"sizes: \[([^\]]*)\],.*?designs: \[(.*?)\n    \],", source, re.S):
        keys = re.findall(r'"(\d+x\d+)"', block.group(1))
        designs = re.findall(r'\["([^"]+)", "([^"]+)", "([^"]+)", "[^"]+"\]', block.group(2))
        for key in keys:
            out[key] = designs
    return out


CAT = catalogue()
# Real tile photos, by "size|name", from scripts/showroom/tile_photos.py.
_photo_list = os.path.join(ROOT, "app", "components", "showroom", "tilePhotos.json")
PHOTOS = json.load(open(_photo_list)) if os.path.exists(_photo_list) else {}
TINTS = [(1, 1, 1), (1, 0.96, 0.9), (0.93, 0.95, 1), (0.9, 0.88, 0.84), (1, 0.93, 0.93), (0.95, 1, 0.96)]
_design_mats = {}
# Displays whose slabs move in the walk-through (written to its manifest):
# size -> how they move and the objects that do.
MOVERS = {}


def design_material(key, index, w, h):
    """A slab face for one design: its real photo, centred and cropped to fill the
    piece, or else its stand-in texture, cropped to the slab's proportions and
    toned so neighbours never match. Glossy or honed by finish."""
    name, finish, texture = CAT[key][index]
    tag = f"{key} {name}"
    if tag in _design_mats:
        return _design_mats[tag]
    mat, nodes, links, bsdf = photoreal._new_material(f"Slab {tag}")
    coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    tex = nodes.new("ShaderNodeTexImage")
    photo = PHOTOS.get(f"{key}|{name}")
    if photo:
        piece, image = w / h, photo["width"] / photo["height"]
        fx, fy = (piece / image, 1.0) if image > piece else (1.0, image / piece)
        mapping.inputs["Scale"].default_value = (fx, fy, 1)
        mapping.inputs["Location"].default_value = ((1 - fx) / 2, (1 - fy) / 2, 0)
        tex.image = bpy.data.images.load(os.path.join(ROOT, "public", photo["src"].lstrip("/")), check_existing=True)
        tex.extension = "EXTEND"
        tone = (1, 1, 1)
    else:
        fy = 0.92
        fx = min(0.92, fy * w / h * 1.0)
        mapping.inputs["Scale"].default_value = (fx, fy, 1)
        offset = ((index * 0.29 + 0.13) % 1) * (1 - fx)
        mapping.inputs["Location"].default_value = (offset, 0.04, 0)
        tex.image = bpy.data.images.load(os.path.join(E.TEXTURES, f"{texture}.webp"), check_existing=True)
        tex.extension = "MIRROR"
        tone = TINTS[index % len(TINTS)]
    tint = nodes.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.blend_type = "MULTIPLY"
    photoreal._sock(tint, "Factor").default_value = 1.0
    photoreal._sock(tint, "B").default_value = (*tone, 1)
    links.new(coord.outputs["UV"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
    links.new(tex.outputs["Color"], photoreal._sock(tint, "A"))
    links.new(photoreal._sock(tint, "Result", out=True), bsdf.inputs["Base Color"])
    f = finish.lower()
    glossy = "polished" in f or "crystal" in f
    bsdf.inputs["Roughness"].default_value = 0.06 if glossy else 0.42
    bsdf.inputs["Coat Weight"].default_value = 0.5 if glossy else 0.0
    _design_mats[tag] = mat
    return mat


def sample_material(key, index, w, h):
    """The same face as design_material, under its own name ("Sample …"), for
    decorative samples: the site shows their details where you stand instead
    of taking you to the display."""
    base = design_material(key, index, w, h)
    tag = "Sample " + base.name[len("Slab "):]
    if tag not in _design_mats:
        mat = base.copy()
        mat.name = tag
        _design_mats[tag] = mat
    return _design_mats[tag]


# --- Materials -------------------------------------------------------------------


# Materials with an image laid in world space: name -> (u, v) metres per repeat.
# block() gives their boxes matching UVs, and the export tells the browser.
TEXTURED = {}
PLASTER = os.path.join(ROOT, "public", "textures", "plaster.webp")


def plaster_image(path=PLASTER, size=1024):
    """A seamless off-white lime-plaster texture: soft cloudy patches, finer
    mottling and a sandy grain. Made from filtered noise, so it tiles."""
    if os.path.exists(path):
        return path
    rng = np.random.default_rng(11)
    f = np.sqrt(np.fft.fftfreq(size)[:, None] ** 2 + np.fft.fftfreq(size)[None, :] ** 2) * size

    def band(lo, hi):
        spectrum = np.fft.fft2(rng.standard_normal((size, size)))
        weight = np.exp(-((np.log(np.maximum(f, 0.5)) - np.log((lo * hi) ** 0.5)) ** 2) / (2 * 0.6 ** 2))
        out = np.real(np.fft.ifft2(spectrum * weight))
        return out / out.std()

    clouds, mottle, grain = band(1.5, 5), band(8, 30), band(150, 400)
    value = 1 + 0.035 * clouds + 0.02 * mottle + 0.022 * grain
    base = np.array([0.71, 0.68, 0.62])          # linear off-white, a touch warm
    rgb = np.clip(base[None, None, :] * value[:, :, None], 0, 1)
    srgb = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055)
    pixels = np.concatenate([srgb, np.ones((size, size, 1))], axis=2)[::-1]
    image = bpy.data.images.new("plaster", size, size, alpha=False)
    image.pixels.foreach_set(pixels.astype(np.float32).ravel())
    image.filepath_raw = path
    image.file_format = "WEBP"
    image.save()
    return path


def textured(name, path, tile, tint=(1, 1, 1), rough=0.8, bump=0.0):
    """A material showing an image laid in world space (tile = metres per repeat
    across and up), multiplied by tint."""
    mat, nodes, links, bsdf = photoreal._new_material(name)
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path, check_existing=True)
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    photoreal._sock(mix, "Factor").default_value = 1.0
    photoreal._sock(mix, "B").default_value = (*tint, 1)
    links.new(tex.outputs["Color"], photoreal._sock(mix, "A"))
    links.new(photoreal._sock(mix, "Result", out=True), bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    if bump:
        b = photoreal._bump(nodes, links, tex.outputs["Color"], bump, 0.004)
        links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    mat["map_url"] = "/" + os.path.relpath(path, os.path.join(ROOT, "public"))
    mat["tint"] = list(tint)
    TEXTURED[name] = tile
    return mat


def world_uvs(obj, tile):
    """UVs from world position, by the way each face points, so an image runs
    on at the same scale across every wall and joins without seams."""
    tu, tv = tile
    mw = obj.matrix_world
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = (mw.to_3x3() @ face.normal)
        ax = max(range(3), key=lambda i: abs(n[i]))
        for loop in face.loops:
            p = mw @ loop.vert.co
            if ax == 0:
                u, v = p.y, p.z
            elif ax == 1:
                u, v = p.x, p.z
            else:
                u, v = p.x, p.y
            loop[uv].uv = (u / tu, v / tv)
    bm.to_mesh(obj.data)
    bm.free()


def flat(name, color, rough=0.6, metal=0.0, emission=None):
    mat, nodes, links, bsdf = photoreal._new_material(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission[0], 1)
        bsdf.inputs["Emission Strength"].default_value = emission[1]
    return mat


def floor_material():
    """Charcoal carpet tiles, 600 × 600, laid quarter-turn so neighbours read a
    shade apart, with a fine loop-pile texture and soft sheen."""
    mat, nodes, links, bsdf = photoreal._new_material("Carpet")
    coord = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    checker = nodes.new("ShaderNodeTexChecker")
    checker.inputs["Scale"].default_value = 1 / 0.6 * 0.5   # one square = 0.6 m
    checker.inputs["Color1"].default_value = (1.0, 1.0, 1.0, 1)
    checker.inputs["Color2"].default_value = (1.0, 1.0, 1.0, 1)   # plain: no tile pattern
    links.new(coord, checker.inputs["Vector"])
    # Pile: fine directional streaks plus speckle.
    pile = nodes.new("ShaderNodeTexWave")
    pile.wave_type = "BANDS"
    pile.inputs["Scale"].default_value = 400
    pile.inputs["Distortion"].default_value = 6
    pile.inputs["Detail"].default_value = 4
    links.new(coord, pile.inputs["Vector"])
    speck = nodes.new("ShaderNodeTexNoise")
    speck.inputs["Scale"].default_value = 900
    speck.inputs["Detail"].default_value = 2
    links.new(coord, speck.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (0.026, 0.025, 0.024, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.065, 0.063, 0.06, 1)
    links.new(speck.outputs["Fac"], ramp.inputs["Fac"])
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    photoreal._sock(mix, "Factor").default_value = 1.0
    links.new(ramp.outputs["Color"], photoreal._sock(mix, "A"))
    links.new(checker.outputs["Color"], photoreal._sock(mix, "B"))
    links.new(photoreal._sock(mix, "Result", out=True), bsdf.inputs["Base Color"])
    bump_in = nodes.new("ShaderNodeMath")
    bump_in.operation = "ADD"
    links.new(pile.outputs["Fac"], bump_in.inputs[0])
    links.new(speck.outputs["Fac"], bump_in.inputs[1])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.2
    bump.inputs["Distance"].default_value = 0.002
    links.new(bump_in.outputs["Value"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.95
    bsdf.inputs["Sheen Weight"].default_value = 0.6
    bsdf.inputs["Sheen Roughness"].default_value = 0.4
    return mat


def clear_glass():
    """Thin architectural glass: mostly see-through, so daylight and sun shadows
    come into the room (Cycles' refractive glass would block the sun)."""
    mat = bpy.data.materials.new("Clear glass")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    clear = nodes.new("ShaderNodeBsdfTransparent")
    clear.inputs["Color"].default_value = (0.92, 0.95, 0.95, 1)
    gloss = nodes.new("ShaderNodeBsdfGlossy")
    gloss.inputs["Roughness"].default_value = 0.0
    fresnel = nodes.new("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value = 1.5
    mix = nodes.new("ShaderNodeMixShader")
    links.new(fresnel.outputs["Fac"], mix.inputs["Fac"])
    links.new(clear.outputs["BSDF"], mix.inputs[1])
    links.new(gloss.outputs["BSDF"], mix.inputs[2])
    links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def oak_material():
    """Oak from the real Oak Natural slab photo, grain running along x."""
    photo = PHOTOS.get("800x3000|Oak Natural")
    if not photo:
        return flat("Oak", (0.36, 0.24, 0.14), 0.55)
    return textured("Oak", os.path.join(ROOT, "public", photo["src"].lstrip("/")), (0.8, 3.0), rough=0.55)


def palette():
    return {
        # Plain, bright, smooth paint: no texture.
        "wall": flat("Wall paint", (0.8, 0.785, 0.76), 0.92),
        "ceiling": flat("Ceiling", (0.82, 0.82, 0.81), 0.95),
        "floor": floor_material(),
        "glass": clear_glass(),
        "frame": flat("Black steel", (0.012, 0.012, 0.013), 0.35, 0.6),
        "steel": flat("Brushed steel", (0.62, 0.62, 0.62), 0.28, 1.0),
        "black": flat("Matte black", (0.01, 0.01, 0.011), 0.6),
        "band": flat("Header black", (0.012, 0.012, 0.013), 0.45),
        "white_acrylic": flat("White acrylic", (0.93, 0.93, 0.91), 0.1),
        "red_acrylic": flat("Red acrylic", RED, 0.3),
        "black_acrylic": flat("Black acrylic", (0.01, 0.01, 0.01), 0.08),
        "red_led": flat("Red LED", (0, 0, 0), 0.5, emission=((1.0, 0.05, 0.03), 6.0)),
        "led": flat("Ceiling LED", (0, 0, 0), 0.5, emission=((1.0, 0.93, 0.85), 18.0)),
        "oak": oak_material(),
        "desk": flat("Desk charcoal", (0.03, 0.03, 0.032), 0.45),
        # Reception: a mid charcoal grey, light enough to read as a surface.
        "desk_grey": flat("Desk grey", (0.15, 0.145, 0.138), 0.5),
        "walnut": flat("Walnut", (0.11, 0.065, 0.035), 0.45),
        "aluminium": flat("Polished aluminium", (0.8, 0.8, 0.8), 0.18, 1.0),
        "mesh": flat("Chair mesh", (0.02, 0.02, 0.022), 0.75),
        "upholstery": flat("Upholstery", (0.2, 0.19, 0.175), 0.95),
        "leather": flat("Black leather", (0.012, 0.012, 0.013), 0.42),
        "screen": flat("Screen", (0.004, 0.005, 0.007), 0.08, emission=((0.55, 0.62, 0.75), 0.25)),
        "ceramic": flat("Ceramic", (0.75, 0.73, 0.69), 0.25),
        "leaf": flat("Leaf", (0.03, 0.09, 0.025), 0.6),
        "fabric": flat("Fabric", (0.55, 0.5, 0.44), 0.95),
        "grass": flat("Lawn", (0.05, 0.11, 0.03), 0.9),
        "paving": photoreal.marble(),
        "brass": flat("Brass", (0.78, 0.56, 0.26), 0.22, 1.0),
        "lens": flat("Spot lens", (0, 0, 0), 0.3, emission=((1.0, 0.86, 0.66), 25.0)),
        "warm_led": flat("Warm LED", (0, 0, 0), 0.5, emission=((1.0, 0.72, 0.4), 8.0)),
        # Behind reception: a deeper warm stone tone.
        "feature_plaster": flat("Feature paint", (0.52, 0.47, 0.41), 0.9),
    }



# --- Flat acrylic lettering ---------------------------------------------------------
# E.mount scales lettering by its height in x and y only, so the extrusion and
# bevel came out height-times too deep (thick, chunky letters). These wrappers
# scale z too and cap the thickness, so letters read as thin acrylic stuck on.


def _flatten(objs, height, depth):
    for obj in objs:
        obj.scale[2] = height
        obj.data.extrude = depth / 2 / height
        obj.data.bevel_depth = 0.0008 / height


def logo(loc, height, letters, red, depth=0.005, standoff=0.002, **kw):
    depth = min(depth, 0.006)
    parts = E.logo(loc, height, letters, red, depth=depth, standoff=min(standoff, 0.003), **kw)
    _flatten(parts, height, depth)
    return parts


def text(body, loc, size, mat, depth=0.004, standoff=0.002, **kw):
    depth = min(depth, 0.005)
    obj = E.text(body, loc, size, mat, depth=depth, standoff=min(standoff, 0.003), **kw)
    _flatten([obj], size, depth)
    return obj


# --- Geometry --------------------------------------------------------------------


def block(name, x0, x1, y0, y1, z0, z1, mat):
    obj = E.box(name, (x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), mat)
    if mat.name in TEXTURED:
        world_uvs(obj, TEXTURED[mat.name])
    return obj


def rbox(name, size, loc, mat, bevel=0.01, rot_z=0.0, segments=3):
    """A box with softly rounded edges, as furniture is."""
    obj = E.box(name, size, loc, mat, rot_z=rot_z)
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = bevel
    mod.segments = segments
    mod.limit_method = "NONE"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    if mat.name in TEXTURED:
        world_uvs(obj, TEXTURED[mat.name])
    return obj


def join_objects(objs, name, pivot=None):
    """Joins objects into one, its mesh in world space; its origin at pivot
    (x, y) on the floor, so it can turn or slide as one piece."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if pivot is not None:
        bpy.context.scene.cursor.location = (pivot[0], pivot[1], 0)
        bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    obj.name = name
    obj.data.name = name
    return obj


def place(objs, x, y, facing):
    """Turns a piece of furniture built round (0, 0) to face direction
    `facing` (its front is -y as built) and moves it to (x, y)."""
    rot = facing + math.pi / 2
    for obj in objs:
        px, py = obj.location.x, obj.location.y
        obj.location.x = x + px * math.cos(rot) - py * math.sin(rot)
        obj.location.y = y + px * math.sin(rot) + py * math.cos(rot)
        obj.rotation_euler.z += rot
    return objs


def slab(name, w, h, t, centre, mat, rot_z=0.0, tilt=0.0):
    """A slab w wide and h tall, face towards -y before turning: rot_z turns it
    (face direction θ needs rot_z = θ + 90°), tilt leans it back about its width."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=centre)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (w, t, h)
    # Bake only the size: the object keeps its own centre, so it turns in place.
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    face_uvs(obj, w, h)
    obj.rotation_euler = (tilt, 0, rot_z)
    obj.data.materials.append(mat)
    return obj


def face_uvs(obj, w, h):
    """The whole image over each face of the slab, upright: bottom of the image
    at the bottom of the slab, and the back face unmirrored when seen from
    behind. (The default cube's UVs put each face on a small, turned patch.)"""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv = bm.loops.layers.uv.verify()
    for face in bm.faces:
        back = face.normal.y > 0.5
        for loop in face.loops:
            x, _, z = loop.vert.co
            u = x / w + 0.5
            loop[uv].uv = (1 - u if back else u, z / h + 0.5)
    bm.to_mesh(obj.data)
    bm.free()


def facing_rot(theta):
    return theta + math.pi / 2


def cylinder(name, r, z0, z1, loc, mat, verts=24):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=z1 - z0, vertices=verts, location=(loc[0], loc[1], (z0 + z1) / 2))
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def arc_solid(name, cx, cy, r_in, r_out, a0, a1, z0, z1, mat, steps=48):
    """A curved solid: the ring between r_in and r_out from angle a0 to a1."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rings = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        c, s = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((cx + r * c, cy + r * s, z)) for r, z in
                      ((r_in, z0), (r_out, z0), (r_out, z1), (r_in, z1))])
    for i in range(steps):
        a, b = rings[i], rings[i + 1]
        for k in range(4):
            bm.faces.new((a[k], b[k], b[(k + 1) % 4], a[(k + 1) % 4]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    for poly in mesh.polygons:
        poly.use_smooth = True
    return obj


# --- The room --------------------------------------------------------------------


def room(m, outside=True):
    t = 0.3
    block("Floor", LEFT, RIGHT, FRONT, BACK, -0.1, 0, m["floor"])
    block("Back wall", LEFT - t, RIGHT + t, BACK, BACK + t, -0.1, CEILING + 0.3, m["wall"])
    block("Left wall", LEFT - t, LEFT, FRONT - t, BACK, -0.1, CEILING + 0.3, m["wall"])
    block("Right wall", RIGHT, RIGHT + t, FRONT - t, BACK, -0.1, CEILING + 0.3, m["wall"])
    ceiling = [block("Ceiling", LEFT - t, RIGHT + t, FRONT - t, BACK + t, CEILING, CEILING + 0.2, m["ceiling"])]
    # Front: a thin end wall, the left window, the pillar, the glass door bay
    # and the solid wall behind the outside sizes sign, as on the exterior.
    fy0, fy1 = FRONT - t, FRONT
    block("End wall", LEFT, -10.4, fy0, fy1, 0, LINTEL, m["wall"])
    block("Pillar", -5.9, -4.3, fy0, fy1, 0, LINTEL, m["wall"])
    block("Front right wall", 4.3, RIGHT, fy0, fy1, 0, LINTEL, m["wall"])
    ceiling.append(block("Transom", LEFT, RIGHT, fy0, fy1, LINTEL, CEILING, m["wall"]))
    for x0, x1, panes in ((-10.4, -5.9, 3), (-4.3, 4.3, 5)) if outside else ():
        block("Glass", x0, x1, FRONT - 0.17, FRONT - 0.15, 0.05, LINTEL - 0.05, m["glass"])
        block("Sill", x0, x1, FRONT - 0.22, FRONT - 0.1, 0, 0.05, m["frame"])
        block("Head", x0, x1, FRONT - 0.22, FRONT - 0.1, LINTEL - 0.06, LINTEL, m["frame"])
        for i in range(panes + 1):
            x = x0 + (x1 - x0) * i / panes
            block("Mullion", x - 0.03, x + 0.03, FRONT - 0.22, FRONT - 0.1, 0, LINTEL, m["frame"])
    for x in (-0.05, 0.05) if outside else ():
        block("Door pull", x - 0.015, x + 0.015, FRONT - 0.06, FRONT - 0.03, 0.8, 2.0, m["steel"])
    # Ceiling light lines over the aisles, and their glow.
    for x in (-7.5, -2.6, 2.6, 7.5):
        ceiling.append(block("LED line", x - 0.04, x + 0.04, FRONT + 1.0, BACK - 1.0, CEILING - 0.01, CEILING, m["led"]))
    if not outside:
        return ceiling
    # Outside: porch, lawn, so the glass shows daylight.
    block("Porch", LEFT - 0.6, RIGHT + 0.6, FRONT - 2.3, FRONT - 0.3, -0.25, 0, m["paving"])
    block("Lawn", -60, 60, -40, FRONT - 2.3, -0.3, -0.2, m["grass"])
    return ceiling


def lights():
    for x in (-7.5, -2.6, 2.6, 7.5):
        for y in (5.0, 9.0, 13.0):
            E.area("Ceiling light", (x, y, CEILING - 0.05), (1.6, 3.0), 210, (1, 0.93, 0.85))


# --- Branding --------------------------------------------------------------------


def turn(dx, dy, phi):
    return (dx * math.cos(phi) - dy * math.sin(phi), dx * math.sin(phi) + dy * math.cos(phi))


def fascia(cx, cy, length, phi, size, meta, m, z0=3.9, height=0.7):
    """A black header band on a wall: logo at the left, the size big in the
    middle, thickness and number of designs small at the right, and a red
    light line underneath. phi turns it (0 faces -y, π/2 faces +x)."""
    nx, ny = turn(0, -1, phi)
    rx, ry = turn(1, 0, phi)
    depth = 0.12
    band = E.box("Header", (length, depth, height), (0, 0, 0), m["band"])
    band.location = (cx + nx * depth / 2, cy + ny * depth / 2, z0 + height / 2)
    band.rotation_euler.z = phi
    led = E.box("Header LED", (length - 0.1, 0.02, 0.025), (0, 0, 0), m["red_led"])
    led.location = (cx + nx * (depth + 0.012), cy + ny * (depth + 0.012), z0 + 0.03)
    led.rotation_euler.z = phi
    face = (cx + nx * depth, cy + ny * depth)
    at = lambda along, z: (face[0] + rx * along, face[1] + ry * along, z)  # noqa: E731
    logo(at(-length / 2 + 1.05, z0 + 0.22), 0.28, m["white_acrylic"], m["red_acrylic"], depth=0.012, standoff=0.004, facing=phi)
    text(f"{size} MM", at(0.1, z0 + 0.2), 0.36, m["white_acrylic"], depth=0.012, standoff=0.004, facing=phi)
    text(meta, at(length / 2 - 0.3, z0 + 0.22), 0.11, m["white_acrylic"], depth=0.006, standoff=0.004,
           align="RIGHT", facing=phi, spacing=1.15)


def lantern(cx, cy, size, meta, m, width=1.9, z0=3.9, height=0.85):
    """A four-sided header hung from the ceiling over an island display: the
    logo and the size on every face."""
    E.box("Lantern", (width, width, height), (cx, cy, z0 + height / 2), m["band"])
    for dx in (-0.6, 0.6):
        for dy in (-0.6, 0.6):
            cylinder("Lantern rod", 0.008, z0 + height, CEILING, (cx + dx, cy + dy), m["steel"], 8)
    for k in range(4):
        theta = -math.pi / 2 + k * math.pi / 2           # face direction
        phi = theta + math.pi / 2
        nx, ny = math.cos(theta), math.sin(theta)
        led = E.box("Lantern LED", (width - 0.1, 0.02, 0.025), (0, 0, 0), m["red_led"])
        led.location = (cx + nx * (width / 2 + 0.012), cy + ny * (width / 2 + 0.012), z0 + 0.03)
        led.rotation_euler.z = phi
        face = (cx + nx * width / 2, cy + ny * width / 2)
        logo((*face, z0 + height - 0.3), 0.17, m["white_acrylic"], m["red_acrylic"], depth=0.01, standoff=0.004, facing=phi)
        text(f"{size} MM", (*face, z0 + 0.25), 0.2, m["white_acrylic"], depth=0.01, standoff=0.004, facing=phi)
        text(meta, (*face, z0 + 0.1), 0.075, m["white_acrylic"], depth=0.005, standoff=0.004, facing=phi, spacing=1.15)


def meta(key, thickness, display):
    """The small line on a header: thickness and how many designs (display kept for reading the code)."""
    return f"{thickness} · {len(CAT[key])} DESIGNS".upper()


# --- Displays --------------------------------------------------------------------


# --- Furniture -------------------------------------------------------------------
# Built round (0, 0) with the front towards -y, then turned and moved by place().


def curved(name, w, z0, z1, t, bow, y0, lean, mat, bevel=0.02, steps=16):
    """A curved panel for a chair back: w wide, from z0 to z1, t thick; its
    middle at y0 and its edges bowed bow forward (towards -y), leaning back
    by lean radians."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    cols = []
    for i in range(steps + 1):
        u = -1 + 2 * i / steps
        x, y = u * w / 2, y0 - bow * u * u
        cols.append([bm.verts.new((x, y + d + (z - z0) * math.tan(lean), z)) for d, z in
                     ((0, z0), (t, z0), (t, z1), (0, z1))])
    for i in range(steps):
        a, b = cols[i], cols[i + 1]
        for k in range(4):
            bm.faces.new((a[k], b[k], b[(k + 1) % 4], a[(k + 1) % 4]))
    bm.faces.new(cols[0][::-1])
    bm.faces.new(cols[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)   # outward, for the bake and the browser
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width, mod.segments, mod.limit_method = bevel, 3, "ANGLE"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def leg(name, a, b, r0, r1, mat, verts=12):
    """A tapered round leg from point a (radius r0) to point b (radius r1)."""
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cone_add(radius1=r0, radius2=r1, depth=(b - a).length, vertices=verts,
                                    location=(a + b) / 2)
    obj = bpy.context.active_object
    obj.name = name
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = (b - a).normalized().to_track_quat("Z", "Y")
    bpy.ops.object.transform_apply(rotation=True)
    obj.rotation_mode = "XYZ"
    obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def office_chair(m):
    """A task chair: polished five-star base on castors, a padded leather seat
    and a tall curved mesh back, with arms."""
    parts = []
    for k in range(5):
        a = k * 2 * math.pi / 5 + math.pi / 2
        c, s_ = math.cos(a), math.sin(a)
        parts.append(leg("Chair base leg", (0.03 * c, 0.03 * s_, 0.12), (0.3 * c, 0.3 * s_, 0.075), 0.024, 0.014,
                         m["aluminium"]))
        castor = cylinder("Chair castor", 0.028, -0.013, 0.013, (0, 0), m["black"], 14)
        castor.rotation_euler = (math.pi / 2, 0, a)
        castor.location = (0.3 * c, 0.3 * s_, 0.03)
        parts.append(castor)
        parts.append(E.box("Chair castor fork", (0.02, 0.035, 0.035), (0.3 * c, 0.3 * s_, 0.06), m["black"], rot_z=a))
    parts.append(cylinder("Chair hub", 0.045, 0.09, 0.14, (0, 0), m["aluminium"], 20))
    parts.append(leg("Chair gas cover", (0, 0, 0.14), (0, 0, 0.3), 0.034, 0.03, m["black"], 20))
    parts.append(cylinder("Chair column", 0.022, 0.3, 0.42, (0, 0), m["aluminium"], 16))
    parts.append(rbox("Chair mechanism", (0.24, 0.26, 0.05), (0, 0.02, 0.43), m["black"], 0.01))
    parts.append(rbox("Chair seat shell", (0.5, 0.48, 0.03), (0, 0, 0.47), m["black"], 0.012))
    parts.append(rbox("Chair seat", (0.5, 0.48, 0.08), (0, -0.005, 0.52), m["leather"], 0.035, segments=4))
    # The back: a black frame with a mesh panel, curved round the sitter.
    parts.append(curved("Chair back frame", 0.48, 0.6, 1.12, 0.035, 0.06, 0.25, 0.16, m["black"], 0.015))
    parts.append(curved("Chair back", 0.42, 0.64, 1.08, 0.02, 0.05, 0.235, 0.16, m["mesh"], 0.008))
    parts.append(leg("Chair back arm", (0, 0.1, 0.43), (0, 0.29, 0.66), 0.025, 0.02, m["black"]))
    for sx in (-1, 1):
        parts.append(leg("Chair arm post", (sx * 0.24, 0.06, 0.47), (sx * 0.27, 0.04, 0.68), 0.016, 0.014, m["black"]))
        parts.append(rbox("Chair arm", (0.075, 0.27, 0.03), (sx * 0.27, 0.01, 0.695), m["leather"], 0.013))
    return parts


def visitor_chair(m):
    """A tub chair for visitors: a fabric shell wrapping into arms, a deep
    cushion, on four splayed walnut legs."""
    parts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(leg("Chair leg", (sx * 0.17, sy * 0.16, 0.4), (sx * 0.22, sy * 0.22, 0.0), 0.02, 0.012,
                             m["walnut"]))
    parts.append(rbox("Chair base", (0.5, 0.48, 0.06), (0, 0.01, 0.42), m["fabric"], 0.025))
    parts.append(rbox("Chair cushion", (0.46, 0.44, 0.09), (0, -0.02, 0.49), m["fabric"], 0.04, segments=4))
    parts.append(curved("Chair shell", 0.6, 0.4, 0.8, 0.065, 0.22, 0.25, 0.1, m["fabric"], 0.028))
    return parts


def bar_stool(m):
    parts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(cylinder("Stool leg", 0.013, 0, 0.64, (sx * 0.15, sy * 0.15), m["frame"], 10))
    for along_x in (True, False):
        for sgn in (-1, 1):
            loc = (0, sgn * 0.15, 0.26) if along_x else (sgn * 0.15, 0, 0.26)
            parts.append(E.box("Stool footrest", (0.3, 0.014, 0.014), loc, m["frame"], rot_z=0 if along_x else math.pi / 2))
    parts.append(cylinder("Stool seat", 0.2, 0.64, 0.69, (0, 0), m["leather"], 32))
    parts.append(rbox("Stool back", (0.34, 0.03, 0.16), (0, 0.17, 0.86), m["leather"], 0.012))
    for sx in (-1, 1):
        parts.append(cylinder("Stool back post", 0.009, 0.69, 0.8, (sx * 0.13, 0.17), m["frame"], 8))
    return parts


def armchair(m):
    parts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(cylinder("Armchair leg", 0.017, 0, 0.12, (sx * 0.32, sy * 0.3), m["frame"], 10))
        parts.append(rbox("Armchair arm", (0.12, 0.74, 0.22), (sx * 0.32, 0, 0.5), m["upholstery"], 0.04))
    parts.append(rbox("Armchair body", (0.76, 0.74, 0.28), (0, 0, 0.26), m["upholstery"], 0.04))
    parts.append(rbox("Armchair cushion", (0.54, 0.58, 0.12), (0, -0.04, 0.46), m["upholstery"], 0.045))
    parts.append(rbox("Armchair back", (0.76, 0.16, 0.44), (0, 0.29, 0.62), m["upholstery"], 0.05))
    return parts


def monitor(m, z):
    """A monitor on a stand with its keyboard and mouse, on a surface at height z."""
    return [
        rbox("Monitor stand", (0.22, 0.16, 0.012), (0, 0.04, z + 0.006), m["black"], 0.004),
        E.box("Monitor neck", (0.04, 0.025, 0.28), (0, 0.05, z + 0.15), m["black"]),
        rbox("Monitor", (0.6, 0.03, 0.36), (0, 0.02, z + 0.4), m["black"], 0.005),
        E.box("Monitor screen", (0.575, 0.004, 0.335), (0, 0.0035, z + 0.405), m["screen"]),
        rbox("Keyboard", (0.42, 0.13, 0.018), (0, -0.26, z + 0.009), m["black"], 0.004),
        rbox("Mouse", (0.06, 0.1, 0.03), (0.3, -0.26, z + 0.015), m["black"], 0.012),
    ]


def laptop(m, z):
    lean = 0.26
    hy, hz = 0.12 + math.sin(lean) * 0.115, z + 0.018 + math.cos(lean) * 0.115
    lid = E.box("Laptop lid", (0.34, 0.01, 0.23), (0, hy, hz), m["steel"])
    screen = E.box("Laptop screen", (0.31, 0.003, 0.2), (0, hy - 0.007, hz), m["screen"])
    for obj in (lid, screen):
        obj.rotation_euler.x = -lean
    return [rbox("Laptop", (0.34, 0.24, 0.016), (0, 0, z + 0.008), m["steel"], 0.006), lid, screen]


def on_arc(cx, cy, r, x):
    """The point at across-position x on the near side of an arc of radius r
    round (cx, cy), and the angle from the centre to it."""
    a = -math.pi / 2 + math.asin(x / r)
    return cx + r * math.cos(a), cy + r * math.sin(a), a


def hero_racks(m):
    """1600 × 3200: eleven slabs hung from ceiling rails off the back wall;
    each slides forward out of the rack when chosen."""
    key, w, h, t = "1600x3200", 1.6, 3.2, 0.012
    block("Rack rail", -6.95, -3.1, P(11.75), P(13.35), 3.5, 3.56, m["frame"])
    for x in (-6.95, -3.16):
        block("Rack post", x, x + 0.06, P(11.75), P(11.81), 0, 3.5, m["frame"])
    nodes = []
    for i in range(len(CAT[key])):
        x, y = -6.75 + i * 0.34, P(12.6)
        parts = [slab(f"{key} {i}", w, h, t, (x, y, 0.2 + h / 2), design_material(key, i, w, h), rot_z=math.pi / 2),
                 block("Hanger", x - 0.01, x + 0.01, y - 0.6, y + 0.6, 0.2 + h, 3.5, m["frame"])]
        nodes.append(join_objects(parts, f"Mover {key} {i:02d}").name)
    # Seen from the left, from the open corner behind the gallery partition.
    MOVERS[key] = {"kind": "slide", "nodes": nodes, "axis": (0, -1, 0), "distance": 1.6, "side": (-1, 0, 0), "stand": 3.0}
    fascia(-5.05, BACK, 4.0, 0, "1600 × 3200", meta(key, "12 mm", "sliding racks"), m)


def reception(m):
    """A curved reception desk facing the doors: a plain grey counter under
    an oak top with a shadow line between them, on a recessed lit plinth; an
    oak work desk behind it with two monitors and a laptop, task chairs for
    the staff and two tub chairs for visitors."""
    r_out = 7.4
    cy = P(10.8) + r_out
    span = math.asin(2.4 / r_out)
    a0, a1 = -math.pi / 2 - span, -math.pi / 2 + span
    oak_tile = TEXTURED.get("Oak", (1, 1))
    # The counter: plinth, grey body, shadow line, oak top overhanging the front.
    arc_solid("Desk plinth", 0, cy, r_out - 0.27, r_out - 0.07, a0 + 0.006, a1 - 0.006, 0, 0.1, m["black"])
    # A warm LED strip under the overhang of the body, washing the floor.
    arc_solid("Desk glow", 0, cy, r_out - 0.06, r_out - 0.02, a0 + 0.01, a1 - 0.01, 0.092, 0.098, m["warm_led"])
    arc_solid("Desk", 0, cy, r_out - 0.3, r_out, a0, a1, 0.1, 1.0, m["desk_grey"])
    arc_solid("Desk shadow line", 0, cy, r_out - 0.3, r_out - 0.025, a0 + 0.003, a1 - 0.003, 1.0, 1.03, m["black"])
    top = arc_solid("Desk top", 0, cy, r_out - 0.36, r_out + 0.05, a0 - 0.006, a1 + 0.006, 1.03, 1.08, m["oak"])
    world_uvs(top, oak_tile)
    # Behind it: the oak work desk at sitting height on grey drawer pedestals.
    work = arc_solid("Desk work top", 0, cy, r_out - 1.0, r_out - 0.3, a0, a1, 0.72, 0.76, m["oak"])
    world_uvs(work, oak_tile)
    arc_solid("Desk modesty", 0, cy, r_out - 0.34, r_out - 0.3, a0, a1, 0.1, 0.72, m["desk_grey"])
    for b0, b1 in ((a0, a0 + 0.07), (a1 - 0.07, a1)):
        arc_solid("Desk drawers", 0, cy, r_out - 0.97, r_out - 0.34, b0, b1, 0.0, 0.72, m["desk_grey"])
        for z in (0.26, 0.49):
            arc_solid("Desk drawer joint", 0, cy, r_out - 0.975, r_out - 0.96, b0 + 0.002, b1 - 0.002, z, z + 0.006,
                      m["black"], 8)
    for x in (-0.85, 0.85):
        px, py, a = on_arc(0, cy, r_out - 0.66, x)
        place(monitor(m, 0.76), px, py, a + math.pi)
        px, py, a = on_arc(0, cy, r_out - 1.55, x)
        place(office_chair(m), px, py, a)
        px, py, a = on_arc(0, cy, r_out + 0.75, x * 1.05)
        place(visitor_chair(m), px, py, a + math.pi)
    px, py, a = on_arc(0, cy, r_out - 0.62, 1.75)
    place(laptop(m, 0.76), px, py, a + math.pi + 0.3)
    feature_wall(m)


def feature_wall(m):
    """Behind reception: a plain warm wall with the logo in the middle, lit
    from behind (a halo on the wall)."""
    wall = BACK - 0.06
    block("Feature wall", -3.0, 3.0, wall, BACK, 0, CEILING, m["feature_plaster"])
    lx, lz = 0.0, 2.75
    logo((lx, wall, lz), 0.5, m["black_acrylic"], m["red_acrylic"], depth=0.04, standoff=0.05)
    text("BIGGER · BOLDER · BETTER", (lx, wall, lz - 0.42), 0.1, m["black_acrylic"], depth=0.008, standoff=0.03,
         spacing=1.3, align="CENTER")
    halo = E.area("Logo halo", (lx, wall - 0.035, lz + 0.2), (2.4, 0.6), 45, (1, 0.78, 0.5), rot=(math.radians(-90), 0, 0))
    halo.data.spread = math.radians(160)


def cabinet(m):
    """800 × 2400: seven frames in a cabinet against the back wall that pull
    out into the room, and a kitchen island showing it as a countertop."""
    key, w, h, t = "800x2400", 0.8, 2.4, 0.015
    x0, x1 = 4.2, 6.8
    y0, y1 = P(12.4), BACK - 0.02
    block("Cabinet side", x0, x0 + 0.05, y0, y1, 0, 2.7, m["frame"])
    block("Cabinet side", x1 - 0.05, x1, y0, y1, 0, 2.7, m["frame"])
    block("Cabinet top", x0, x1, y0, y1, 2.65, 2.7, m["frame"])
    block("Cabinet base", x0, x1, y0, y1, 0, 0.12, m["frame"])
    nodes = []
    for i in range(len(CAT[key])):
        x = x0 + 0.3 + i * 0.335
        y = (y0 + y1) / 2
        parts = [slab(f"{key} {i}", w, h, t, (x, y, 0.14 + h / 2), design_material(key, i, w, h), rot_z=math.pi / 2),
                 block("Frame rail", x - 0.02, x + 0.02, y - 0.42, y + 0.42, 2.56, 2.6, m["steel"])]
        nodes.append(join_objects(parts, f"Mover {key} {i:02d}").name)
    # Each frame pulls straight out into the room; you see it from the left.
    MOVERS[key] = {"kind": "slide", "nodes": nodes, "axis": (0, -1, 0), "distance": 0.95, "side": (-0.93, -0.37, 0), "stand": 1.9}
    island(m, sample_material(key, 3, w, h))
    fascia(7.15, BACK, 6.8, 0, "800 × 2400", meta(key, "15 mm", "pull-out cabinet"), m)


def island(m, top):
    """A kitchen island in charcoal cabinetry with the slab as its top and
    waterfall ends, an overhang on the seating side and two counter stools."""
    ix, iy = 8.8, P(11.75)
    rbox("Island body", (2.3, 0.6, 0.8), (ix, iy + 0.08, 0.5), m["desk"], 0.004)
    block("Island plinth", ix - 1.1, ix + 1.1, iy - 0.18, iy + 0.34, 0, 0.1, m["black"])
    for x in (ix - 0.38, ix + 0.38):                     # door joints on the working side
        block("Island joint", x - 0.003, x + 0.003, iy + 0.379, iy + 0.382, 0.12, 0.86, m["black"])
    block("Island joint", ix - 1.12, ix + 1.12, iy + 0.379, iy + 0.382, 0.66, 0.666, m["black"])
    slab("Island top", 2.4, 0.8, 0.03, (ix, iy, 0.915), top, tilt=math.pi / 2)
    for sx in (-1, 1):
        slab("Island end", 0.8, 0.93, 0.03, (ix + sx * 1.185, iy, 0.465), top, rot_z=math.pi / 2)
    for x in (ix - 0.55, ix + 0.55):
        place(bar_stool(m), x, iy - 0.62, math.pi / 2)
    cylinder("Fruit bowl", 0.17, 0.93, 1.0, (ix + 0.5, iy + 0.1), m["ceramic"], 32)
    cylinder("Vase", 0.06, 0.93, 1.18, (ix - 0.6, iy + 0.15), m["ceramic"], 24)


def fan_angles(n, s, view, cyclic):
    """Where each leaf round a hinged post points (radians) with leaf s open
    towards the viewer, who is in direction `view` from the post: like a book
    open at page s, leaf s and the one before it face the viewer and the rest
    stack behind them, so nothing stands in front of the open pages."""
    open_ = math.radians(60)
    if cyclic:
        out = [0.0] * n
        for k in range(n):
            out[(s + k) % n] = view + open_ + k * (2 * math.pi - 2 * open_) / (n - 1)
        return out
    gap = math.radians(4)
    return [view + open_ + (i - s) * gap if i >= s else view - open_ - (s - 1 - i) * gap for i in range(n)]


def book(m):
    """1200 × 3000: eight light 5 mm leaves round one hinged post, by the left
    window, turning like the pages of a book."""
    key, w, h, t = "1200x3000", 1.2, 3.0, 0.02
    cx, cy = -8.1, P(2.15)
    cylinder("Book post", 0.06, 0, 3.35, (cx, cy), m["frame"])
    cylinder("Book base", 0.35, 0, 0.04, (cx, cy), m["frame"], 32)
    view = math.atan2(4.9 - cy, -4.2 - cx)             # towards where visitors stand
    n = len(CAT[key])
    angles = fan_angles(n, 0, view, True)
    nodes = []
    for i, a in enumerate(angles):
        c = (cx + math.cos(a) * 0.68, cy + math.sin(a) * 0.68, 0.18 + h / 2)
        leaf = slab(f"{key} {i}", w, h, t, c, design_material(key, i, w, h), rot_z=a)
        nodes.append(join_objects([leaf], f"Mover {key} {i:02d}", pivot=(cx, cy)).name)
    MOVERS[key] = {"kind": "fan", "distance": 3.3,
                   "posts": [{"pivot": (cx, cy), "nodes": nodes, "rest": angles, "view": view, "cyclic": True,
                              "first": 0}]}
    lantern(cx, cy, "1200 × 3000", meta(key, "5 mm", "swing-leaf book"), m)


def gallery(m):
    """1200 × 2400: five slabs on the left wall and a double-sided partition
    with five each side."""
    key, w, h, t = "1200x2400", 1.2, 2.4, 0.012
    ys = [P(4.15 + 0.6 + i * 1.25) for i in range(5)]
    block("Wall ledge", LEFT, LEFT + 0.08, ys[0] - 0.7, ys[-1] + 0.7, 0.22, 0.26, m["frame"])
    index = 0
    for y in ys:
        slab(f"{key} {index}", w, h, t, (LEFT + 0.02, y, 0.26 + h / 2), design_material(key, index, w, h), rot_z=facing_rot(0))
        index += 1
    px = -7.05
    block("Partition", px - 0.1, px + 0.1, ys[0] - 0.7, ys[-1] + 0.7, 0, 3.0, m["wall"])
    for side in (-1, 1):
        for y in ys:
            theta = 0 if side > 0 else math.pi
            slab(f"{key} {index}", w, h, t, (px + side * 0.108, y, 0.26 + h / 2), design_material(key, index, w, h),
                 rot_z=facing_rot(theta))
            index += 1
    fascia(LEFT, (ys[0] + ys[-1]) / 2, 6.4, math.pi / 2, "1200 × 2400", meta(key, "9 mm", "gallery wall"), m)


TOWER_X = -3.2     # leaves about 3 m to the partition, to see its slabs whole


def towers(m):
    """800 × 3000: three turning towers of three slabs each; a tower turns to
    show the chosen slab."""
    key, w, h, t = "800x3000", 0.8, 3.0, 0.015
    index = 0
    turners = []
    for k, py in enumerate((4.9, 6.5, 8.1)):
        cx, cy = TOWER_X, P(py)
        spin = 0.35 + k * 0.5
        cylinder("Tower turntable", 0.62, 0, 0.08, (cx, cy), m["frame"], 40)
        cylinder("Tower core", 0.2, 0.08, 0.1 + h, (cx, cy), m["frame"])
        parts, faces = [], []
        for j in range(3):
            theta = spin + j * 2 * math.pi / 3
            c = (cx + math.cos(theta) * 0.245, cy + math.sin(theta) * 0.245, 0.1 + h / 2)
            parts.append(slab(f"{key} {index}", w, h, t, c, design_material(key, index, w, h), rot_z=facing_rot(theta)))
            faces.append(theta)
            index += 1
        node = join_objects(parts, f"Mover {key} {k:02d}", pivot=(cx, cy)).name
        turners.append({"pivot": (cx, cy), "node": node, "faces": faces, "first": index - 3})
        cylinder("Tower cap", 0.5, 0.1 + h, 0.14 + h, (cx, cy), m["frame"], 40)
    MOVERS[key] = {"kind": "turn", "towers": turners, "view": 0.0, "distance": 3.5}
    lantern(TOWER_X, P(6.5), "800 × 3000", meta(key, "15 mm", "rotating towers"), m)


def a_frames(m):
    """800 × 3200: five double-sided A-frames; the last face is a Leonith info panel."""
    key, w, h, t = "800x3200", 0.8, 3.2, 0.015
    lean = math.radians(7)
    index = 0
    for k, py in enumerate((4.8, 5.85, 6.9, 7.95, 9.0)):
        cy = P(py)
        cx = 4.4
        block("A-frame base", cx - 0.55, cx + 0.55, cy - 0.45, cy + 0.45, 0, 0.06, m["frame"])
        for sy in (-0.44, 0.44):
            slab("A-frame leg", 0.05, 3.25, 0.05, (cx, cy + sy, 1.65), m["frame"])
            block("A-frame foot", cx - 0.5, cx + 0.5, cy + sy - 0.025, cy + sy + 0.025, 0.06, 0.12, m["frame"])
        for side in (1, -1):
            theta = 0 if side > 0 else math.pi
            centre = (cx + side * (0.06 + math.sin(lean) * h / 2 + 0.02), cy, 0.08 + math.cos(lean) * h / 2)
            if index < len(CAT[key]):
                mat = design_material(key, index, w, h)
            else:
                mat = m["band"]
            obj = slab(f"{key} {index}", w, h, t, centre, mat, rot_z=facing_rot(theta), tilt=-lean)
            if index >= len(CAT[key]):
                obj.name = "Info panel"
                logo((centre[0] - side * 0.05, cy, 2.2), 0.13, m["white_acrylic"], m["red_acrylic"], depth=0.006,
                       standoff=0.004, facing=facing_rot(theta))
            index += 1
    lantern(4.4, P(6.9), "800 × 3200", meta(key, "15 mm", "A-frame racks"), m)


def wing_wall(m):
    """1200 × 2780: two hinged posts on the right wall, leaves that flip like posters."""
    key, w, h, t = "1200x2780", 1.2, 2.78, 0.02
    index = 0
    posts = []
    hx = RIGHT - 0.12
    for hy, n in ((P(5.6), 6), (P(8.8), 5)):
        cylinder("Wing post", 0.05, 0, 3.15, (hx, hy), m["frame"])
        angles = fan_angles(n, 0, math.pi, False)
        nodes = []
        for a in angles:
            c = (hx + math.cos(a) * 0.66, hy + math.sin(a) * 0.66, 0.2 + h / 2)
            leaf = slab(f"{key} {index}", w, h, t, c, design_material(key, index, w, h), rot_z=a)
            nodes.append(join_objects([leaf], f"Mover {key} {index:02d}", pivot=(hx, hy)).name)
            index += 1
        posts.append({"pivot": (hx, hy), "nodes": nodes, "rest": angles, "view": math.pi, "cyclic": False,
                      "first": index - n})
    MOVERS[key] = {"kind": "fan", "distance": 3.0, "posts": posts}
    fascia(RIGHT, P(7.2), 6.4, -math.pi / 2, "1200 × 2780", meta(key, "6 mm", "wing wall"), m)


def lounge(m):
    """The waiting area inside the doors: three armchairs round a low oak
    table, and a sample desk with shelves of small samples on the right wall."""
    cx, cy = 7.4, P(1.8)
    top = cylinder("Coffee table", 0.5, 0.4, 0.44, (cx, cy), m["oak"], 48)
    world_uvs(top, TEXTURED.get("Oak", (1, 1)))
    cylinder("Coffee table stem", 0.06, 0.03, 0.4, (cx, cy), m["black"], 16)
    cylinder("Coffee table foot", 0.28, 0, 0.03, (cx, cy), m["black"], 32)
    for dx, dy, facing in ((-0.98, 0, 0.0), (0.98, 0, math.pi), (0, 0.98, -math.pi / 2)):
        place(armchair(m), cx + dx, cy + dy, facing)
    # Sample desk: charcoal drawers under an oak top, shelves above.
    y0, y1 = P(0.6), P(3.6)
    rbox("Sample desk", (0.6, y1 - y0, 0.84), (RIGHT - 0.32, (y0 + y1) / 2, 0.44), m["desk"], 0.004)
    block("Sample desk plinth", RIGHT - 0.58, RIGHT, y0 + 0.04, y1 - 0.04, 0, 0.06, m["black"])
    rbox("Sample desk top", (0.66, y1 - y0 + 0.04, 0.04), (RIGHT - 0.33, (y0 + y1) / 2, 0.88), m["oak"], 0.006)
    for k in range(1, 4):                                 # drawer joints facing the room
        y = y0 + (y1 - y0) * k / 4
        block("Desk joint", RIGHT - 0.623, RIGHT - 0.619, y - 0.003, y + 0.003, 0.08, 0.84, m["black"])
    block("Desk joint", RIGHT - 0.623, RIGHT - 0.619, y0, y1, 0.6, 0.606, m["black"])
    for z in (1.3, 1.7, 2.1):
        block("Sample shelf", RIGHT - 0.35, RIGHT, y0, y1, z, z + 0.03, m["frame"])
        for i in range(7):
            y = P(0.8 + i * 0.4)
            key = list(CAT)[i % len(CAT)]
            slab("Sample", 0.3, 0.3, 0.01, (RIGHT - 0.18, y, z + 0.18), sample_material(key, i % len(CAT[key]), 1, 1),
                 rot_z=facing_rot(math.pi), tilt=-0.15)


# --- Creative pieces -----------------------------------------------------------


def rounded(name, w, h, t, centre, mat, rot_z=0.0, r=None):
    """A flat piece with rounded ends: a capsule when r is half the short side
    (the default), a circle when w == h. Face towards -y before turning, the
    image spread over the whole face."""
    r = min(w, h) / 2 if r is None else r
    pts = []
    for cx, cz, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(13):
            a = math.radians(a0 + k * 7.5)
            p = (cx + r * math.cos(a), cz + r * math.sin(a))
            if not pts or (abs(p[0] - pts[-1][0]) > 1e-6 or abs(p[1] - pts[-1][1]) > 1e-6):
                pts.append(p)
    if abs(pts[0][0] - pts[-1][0]) < 1e-6 and abs(pts[0][1] - pts[-1][1]) < 1e-6:
        pts.pop()
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    front = [bm.verts.new((x, -t / 2, z)) for x, z in pts]
    back = [bm.verts.new((x, t / 2, z)) for x, z in pts]
    faces = [bm.faces.new(front[::-1]), bm.faces.new(back)]
    n = len(pts)
    for i in range(n):
        faces.append(bm.faces.new((front[i], front[(i + 1) % n], back[(i + 1) % n], back[i])))
    uv = bm.loops.layers.uv.new()
    for face in bm.faces:
        for loop in face.loops:
            x, _, z = loop.vert.co
            loop[uv].uv = (x / w + 0.5, z / h + 0.5)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    obj.location = centre
    obj.rotation_euler.z = rot_z
    return obj


def framed(name, w, h, centre, mat, theta, m, t=0.02, rim=0.025):
    """A rounded slab piece in a brass rim, its face towards theta."""
    rounded(name, w, h, t, centre, mat, facing_rot(theta))
    back = (centre[0] - math.cos(theta) * 0.006, centre[1] - math.sin(theta) * 0.006, centre[2])
    rounded(name + " rim", w + rim * 2, h + rim * 2, t * 0.7, back, m["brass"], facing_rot(theta))


def capsule_walk(m):
    """Creative piece 2: four rounded slabs on floor-to-ceiling brass poles
    along the main walkway, each with a round picture above."""
    picks = [("1600x3200", 0), ("1200x2780", 1), ("1600x3200", 2), ("800x3000", 4)]
    k = 0
    for sx in (-1, 1):
        for py in (5.6, 7.9):
            x, y = sx * 2.35, P(py)
            theta = 0 if sx < 0 else math.pi                  # face the walkway
            back = sx * 0.06
            cylinder("Capsule pole", 0.028, 0, CEILING, (x + back, y), m["brass"], 16)
            key, i = picks[k]
            framed("Capsule", 0.8, 2.3, (x, y, 0.25 + 1.15), design_material(key, i, 0.8, 2.3), theta, m)
            framed("Capsule photo", 0.62, 0.62, (x, y, 3.05), design_material(key, i + 1, 1, 1), theta, m)
            k += 1


def tile_screen(m):
    """Creative piece 3: an oak bench with seven brass rods, one per size;
    square samples in brass frames turn on the rods."""
    y0, y1 = P(3.85), P(4.25)
    rbox("Screen bench", (4.6, y1 - y0 + 0.04, 0.05), (7.9, (y0 + y1) / 2, 0.425), m["oak"], 0.008)
    for x in (5.75, 7.9, 10.05):
        block("Bench leg", x - 0.025, x + 0.025, y0 + 0.02, y1 - 0.02, 0, 0.4, m["frame"])
    block("Bench rail", 5.75, 10.05, (y0 + y1) / 2 - 0.015, (y0 + y1) / 2 + 0.015, 0.08, 0.11, m["frame"])
    block("Screen beam", 5.6, 10.2, y0, y1, 2.55, 2.61, m["oak"])
    sizes = ["800x2400", "800x3000", "800x3200", "1200x2400", "1200x2780", "1200x3000", "1600x3200"]
    for i, key in enumerate(sizes):
        x = 5.95 + i * 0.65
        cylinder("Screen rod", 0.012, 0.45, 2.55, (x, (y0 + y1) / 2), m["brass"], 12)
        for j, z in enumerate((0.95, 1.55, 2.15)):
            spin = (i * 0.7 + j * 1.1) % 1.4 - 0.7
            c = (x, (y0 + y1) / 2, z)
            slab("Screen sample", 0.4, 0.4, 0.02, c, sample_material(key, j % len(CAT[key]), 1, 1), rot_z=spin)
            slab("Screen frame", 0.44, 0.44, 0.012, c, m["brass"], rot_z=spin)


def sample_circles(m):
    """Creative piece 4: round samples of the designs on the inside of the
    front wall, facing the sitting area."""
    keys = list(CAT)
    n = 0
    for row, z in enumerate((2.45, 1.85, 1.25)):
        for i in range(9):
            key = keys[n % len(keys)]
            index = (n // len(keys)) % len(CAT[key])
            framed("Sample circle", 0.42, 0.42, (4.75 + i * 0.55, FRONT + 0.025, z), sample_material(key, index, 1, 1),
                   math.pi / 2, m, t=0.02, rim=0.015)
            n += 1


def capsule_screen(m):
    """Creative piece 5: cut-slab capsules and circles in a brass frame, on
    the left as you walk in."""
    x, ya, yb = -5.0, P(0.35), P(2.3)
    for y in (ya, yb):
        block("Screen post", x - 0.025, x + 0.025, y - 0.025, y + 0.025, 0, 3.45, m["brass"])
    for z in (0.05, 3.4):
        block("Screen bar", x - 0.025, x + 0.025, ya, yb, z, z + 0.05, m["brass"])
    block("Screen spine", x - 0.012, x + 0.012, ya, yb, 2.55, 2.57, m["brass"])
    pieces = [  # (along y from ya, height, width, tall, key, index)
        (0.48, 0.95, 0.62, 1.5, "800x2400", 1),
        (1.45, 1.27, 0.62, 2.12, "1200x2780", 1),
        (0.48, 2.05, 0.6, 0.6, "1200x3000", 0),
        (1.5, 2.82, 0.36, 0.36, "800x3000", 4),
        (0.72, 3.0, 1.1, 0.5, "1600x3200", 3),
    ]
    for along, z, w, h, key, i in pieces:
        rounded("Screen piece", w, h, 0.02, (x, ya + along, z), design_material(key, i, w, h), facing_rot(0))
        rounded("Screen piece rim", w + 0.04, h + 0.04, 0.012, (x, ya + along, z), m["brass"], facing_rot(0))


def lifestyle_rings(m):
    """Creative piece 6: round pictures in brass rings above the gallery-wall slabs."""
    for i in range(5):
        y = P(4.15 + 0.6 + i * 1.25)
        framed("Gallery picture", 0.6, 0.6, (LEFT + 0.03, y, 3.15), sample_material("1200x2400", (i + 5) % 15, 1, 1), 0, m)


# --- Focus lights ----------------------------------------------------------------

TRACK_Z = CEILING - 0.06


def track(x0, y0, x1, y1, m):
    if abs(x1 - x0) > abs(y1 - y0):
        block("Track", x0, x1, y0 - 0.02, y0 + 0.02, TRACK_Z - 0.03, TRACK_Z + 0.03, m["black"])
    else:
        block("Track", x0 - 0.02, x0 + 0.02, y0, y1, TRACK_Z - 0.03, TRACK_Z + 0.03, m["black"])


def focus(x, y, target, m, energy=320, angle=26):
    """A track spotlight: a black can on a stem, a glowing lens, and the light."""
    body = Vector((x, y, TRACK_Z - 0.28))
    aim = (Vector(target) - body).normalized()
    cylinder("Spot stem", 0.012, body.z, TRACK_Z, (x, y), m["black"], 8)
    for name, r, depth, at, mat in (("Spot can", 0.055, 0.2, 0.0, m["black"]), ("Spot lens", 0.042, 0.006, 0.1, m["lens"])):
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, vertices=20, location=body + aim * at)
        can = bpy.context.active_object
        can.name = name
        can.data.materials.append(mat)
        can.rotation_mode = "QUATERNION"
        can.rotation_quaternion = aim.to_track_quat("Z", "Y")
    light = E.spot("Focus", tuple(body + aim * 0.12), target, energy * 3.0, angle, (1, 0.9, 0.76))
    light.data.shadow_soft_size = 0.03


def focus_lights(m):
    """Track spotlights over every display and creative piece."""
    def row(points, target_of, **kw):
        for x, y in points:
            focus(x, y, target_of(x, y), m, **kw)

    track(-6.9, 12.6, -3.3, 12.6, m)                      # 1600 racks
    row([(x, 12.6) for x in (-6.4, -5.1, -3.8)], lambda x, y: (x, 14.6, 1.8))
    track(-2.8, 12.2, 2.8, 12.2, m)                       # feature wall
    focus(-1.0, 12.2, (-1.0, BACK, 2.4), m, 260)
    row([(1.3, 12.2), (2.5, 12.2)], lambda x, y: (x + 0.1, BACK, 1.3), energy=280)
    track(4.4, 12.6, 10.2, 12.6, m)                       # cabinet + island
    row([(5.0, 12.6), (6.2, 12.6)], lambda x, y: (x, 14.9, 1.4))
    row([(8.3, 12.6), (9.3, 12.6)], lambda x, y: (x, 13.75, 0.9), energy=220)
    track(-8.9, 6.2, -8.9, 12.2, m)                       # gallery wall + partition
    row([(-8.9, y) for y in (6.75, 9.25, 11.75)], lambda x, y: (-10.7, y, 1.5))
    row([(-8.9, y) for y in (8.0, 10.5)], lambda x, y: (-7.15, y, 1.5))
    track(-5.6, 6.2, -5.6, 12.2, m)
    row([(-5.6, y) for y in (6.75, 9.25, 11.75)], lambda x, y: (-6.95, y, 1.5))
    track(-1.55, 6.0, -1.55, 11.0, m)                     # towers
    row([(-1.55, y) for y in (6.9, 8.5, 10.1)], lambda x, y: (TOWER_X, y, 1.6))
    track(2.8, 6.4, 2.8, 11.4, m)                         # A-frames
    row([(2.8, y) for y in (6.8, 8.9, 11.0)], lambda x, y: (4.3, y, 1.6))
    track(5.9, 7.4, 5.9, 10.4, m)
    row([(5.9, y) for y in (7.8, 9.9)], lambda x, y: (4.5, y, 1.6))
    track(8.4, 7.2, 8.4, 12.2, m)                         # wing wall
    row([(8.4, y) for y in (7.6, 9.2, 10.8, 12.0)], lambda x, y: (10.0, y, 1.5))
    for x, y in ((-9.9, 2.7), (-6.3, 3.0)):               # book
        focus(x, y, (-8.1 + (0.5 if x > -8 else -0.5), 4.15, 1.6), m)
    track(5.8, 5.0, 10.0, 5.0, m)                         # tile screen
    row([(x, 5.0) for x in (6.3, 7.6, 8.9)], lambda x, y: (x, 6.05, 1.5), energy=240)
    track(4.6, 3.2, 9.4, 3.2, m)                          # sample circles
    row([(x, 3.2) for x in (5.4, 7.0, 8.6)], lambda x, y: (x, FRONT, 1.85), energy=200)


# --- Render --------------------------------------------------------------------


SHOTS = {
    # name: (camera, target, lens, hide ceiling)
    "top": ((0, -6.5, 27.0), (0, 8.4, 0), 28, True),
    "entrance": ((0, 2.7, 1.6), (0, 14.0, 1.9), 17, False),
    "left": ((1.2, 3.0, 1.65), (-9.0, 9.5, 1.7), 17, False),
    "right": ((-1.2, 3.0, 1.65), (9.0, 9.5, 1.7), 17, False),
    "reception": ((2.2, 8.6, 1.6), (-0.2, 12.9, 0.85), 24, False),
    "behind": ((-2.6, 14.6, 1.7), (0.6, 12.4, 0.8), 22, False),
}

# Where each display sits, for the website's hotspots (a point near eye level
# on the display's face).
ANCHORS = {
    "1600x3200": (-5.05, P(12.6), 1.8),
    "800x2400": (5.5, P(12.4), 1.6),
    "1200x3000": (-8.1, P(2.15), 1.6),
    "1200x2400": (-9.6, P(7.2), 1.6),
    "800x3000": (TOWER_X, P(6.5), 1.6),
    "800x3200": (4.4, P(6.9), 1.5),
    "1200x2780": (10.1, P(7.2), 1.6),
}

# Camera moves between the eye-level views, for the website: they start and
# end exactly on the stills.
MOVES = {"left": ("entrance", "left"), "right": ("entrance", "right")}
MOVE_FRAMES = 48


def hotspots():
    """Prints where each display lands in each eye-level view, as a share of
    the frame from the top left, so the site can put its points on them."""
    import json
    from bpy_extras.object_utils import world_to_camera_view
    scene = bpy.context.scene
    out = {}
    for name in ("entrance", "left", "right"):
        loc, target, lens, _ = SHOTS[name]
        scene.camera = E.camera(name, loc, target, lens)
        bpy.context.view_layer.update()
        out[name] = {}
        for key, point in ANCHORS.items():
            v = world_to_camera_view(scene, scene.camera, Vector(point))
            if v.z > 0 and 0.03 < v.x < 0.97 and 0.05 < v.y < 0.95:
                out[name][key] = [round(v.x * 100, 1), round((1 - v.y) * 100, 1)]
    print("HOTSPOTS " + json.dumps(out))


def move(name):
    """Renders the move from one still to another as a PNG sequence."""
    a, b = MOVES[name]
    (la, ta, lens_a, _), (lb, tb, lens_b, _) = SHOTS[a], SHOTS[b]
    E.animate([(1, la, ta, lens_a), (MOVE_FRAMES, lb, tb, lens_b)])
    scene = bpy.context.scene
    out = os.path.join(ROOT, "media", "interior-camera", name)
    os.makedirs(out, exist_ok=True)
    scene.render.filepath = os.path.join(out, "")
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(animation=True)
    print("wrote", out)


def build():
    """Models and lights the whole interior. Returns the scene and the ceiling
    pieces (hidden for the view from above)."""
    scene = E.reset()
    scene.view_settings.exposure = float(E.arg("--exposure", "-1.0"))
    E.world(40, 330, 0.35)
    E.sun(40, 330, 5.0)
    return scene, furnish()


def furnish(outside=True):
    """Everything inside the room, with its lights. outside=False leaves out
    the shopfront glass and the porch and lawn, for when the room is put
    inside the exterior model, which has its own."""
    m = palette()
    ceiling = room(m, outside)
    lights()
    hero_racks(m)
    reception(m)
    cabinet(m)
    book(m)
    gallery(m)
    towers(m)
    a_frames(m)
    wing_wall(m)
    lounge(m)
    tile_screen(m)
    sample_circles(m)
    lifestyle_rings(m)
    focus_lights(m)
    return ceiling


def main():
    scene, ceiling = build()
    scene.render.resolution_percentage = PERCENT
    if "--hotspots" in sys.argv:
        hotspots()
        return
    if E.arg("--move", ""):
        for obj in ceiling:
            obj.hide_render = False
        move(E.arg("--move", ""))
        return
    os.makedirs(OUT, exist_ok=True)
    for name in ([SHOT] if SHOT else list(SHOTS)):
        loc, target, lens, open_top = SHOTS[name]
        for obj in ceiling:
            obj.hide_render = open_top
        scene.camera = E.camera(name, loc, target, lens)
        scene.render.filepath = os.path.join(OUT, f"interior-{name}.png")
        bpy.ops.render.render(write_still=True)
        print("wrote", scene.render.filepath)


# interior_export.py imports this file to build the same room for the browser.
if __name__ == "__main__":
    main()
