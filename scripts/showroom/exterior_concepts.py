"""Concept renders for the outside of the Leonith showroom.

    blender -b --python scripts/showroom/exterior_concepts.py -- --concept A [--samples 32]

Builds one of three exterior concepts and renders a wide shot and a close-up of
the sign to media/exterior-concepts/<concept>-wide.png and <concept>-sign.png.
These are design options to choose from; nothing here feeds the live showroom.

  A  Modern gable: charcoal shed, black fascia band, slab-clad entrance.
  B  Stone monolith: a box clad in marble-look slabs, recessed glass front, dusk.
  C  Slab-fin gallery: glass box behind seven fins, one per Leonith size.

The logo is traced from public/logos/leonith-logo-black.png with potrace, so the
lettering is the real artwork, built as raised acrylic letters.

Blender is z up; the building's front faces -y, towards the camera.
"""

import json
import math
import os
import subprocess
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "media", "exterior-final" if "--final" in sys.argv else "exterior-concepts")
LOGO = os.path.join(ROOT, "public", "logos", "leonith-logo-black.png")
FONT = os.path.join(ROOT, "node_modules", "next", "dist", "compiled", "@vercel", "og", "Geist-Regular.ttf")
TEXTURES = os.path.join(ROOT, "public", "textures")
POTRACE = "/opt/homebrew/bin/potrace"

args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []


def arg(name, default):
    return args[args.index(name) + 1] if name in args else default


CONCEPT = arg("--concept", "A").upper()
# Concept A's side walls, either side of the entrance: 1 showcase windows,
# 2 lit stone feature wall, 3 a gallery of every size. Blank is the first draft.
VARIANT = arg("--variant", "")
# "day" or "dusk"; dusk lights the sign, windows and street lights.
TIME = arg("--time", "day")
DUSK = TIME == "dusk"
# Animated camera moves for the chosen exterior (A1), each ending at the doors.
PATH = arg("--path", "")
FPS = 24

# Each move is [frame, camera position, point looked at, lens mm]. Frames
# between keys are eased; every move ends at the same spot in front of the doors.
DOORS = (240, (0, -6.2, 1.65), (0, 2.0, 1.85), 24)
PATHS = {
    # Drone descent: high and far over the street, sinking and drifting
    # round to eye level in front of the entrance.
    "1": [(1, (-40, -64, 28), (2, 0, 4), 24), (90, (-24, -42, 12), (0, 0, 4.5), 24),
          (170, (-5, -22, 2.4), (0, 0, 3.6), 24), DOORS],
    # Street arrival: at eye level on the road, as if arriving by car from the
    # left, turning to face the showroom and walking up.
    "2": [(1, (-48, -23, 1.5), (-24, 0, 3), 28), (90, (-22, -23, 1.5), (-3, 0, 4), 26),
          (170, (-5, -17, 1.6), (0, 0, 3.4), 24), DOORS],
    # Sign first: starts close on the logo, pulls back to show the whole
    # front, then cranes down and moves in to the doors.
    "3": [(1, (0, -10, 7.3), (0, 0, 7.0), 40), (80, (-7, -24, 6.8), (0, 0, 5.5), 26),
          (160, (-3, -15, 2.0), (0, 0, 3.4), 24), DOORS],
    # Concept D, for the website: both start exactly on the centred front
    # still (lens shift included) and ease to a stop.
    # Front to a close, angled view of the sizes on the right-hand wall.
    "sizes": [(1, (0, -16.5, 1.6), (0, 0, 1.6), 24, 0.04),
              (72, (4.05, -6.5, 1.75), (7.95, 0, 2.5), 32, 0.0)],
    # Front up the path to just short of the glass doors.
    "door": [(1, (0, -16.5, 1.6), (0, 0, 1.6), 24, 0.04),
             (60, (0, -5.0, 1.65), (0, 2.0, 1.75), 22, 0.0)],
}
# --portrait renders concept D for phones: a tall 6:13 frame, wide enough for
# the logo and the sizes, with real sky and path above and below. Lenses are
# for a 29.7 mm wide frame (PORTRAIT_SENSOR), which is what the front needs.
PORTRAIT = "--portrait" in sys.argv
PORTRAIT_SENSOR = 29.7
if PORTRAIT:
    PATHS["sizes"] = [(1, (0, -16.5, 1.6), (0, 0, 1.6), 24, 0.12),
                      (72, (4.6, -6.5, 1.75), (7.65, 0, 2.5), 58, 0.0)]
SAMPLES = int(arg("--samples", "32"))
# --final renders at full HD into a separate folder, for the preview page.
FINAL = "--final" in sys.argv
# --real renders concept D photorealistically with Cycles (see photoreal.py).
REAL = "--real" in sys.argv
if REAL:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import photoreal  # noqa: E402
WIDTH, HEIGHT = (2560, 1440) if FINAL else (1600, 900)
if PORTRAIT:
    WIDTH, HEIGHT = (1080, 2340) if FINAL else (720, 1560)

# Every Leonith size, in millimetres, from the range sheet.
SIZES = [(800, 2400), (800, 3000), (800, 3200), (1200, 2400), (1200, 2780), (1200, 3000), (1600, 3200)]
SIZES_LINE = "   ·   ".join(f"{w}×{h}" for w, h in SIZES) + "  MM"

RED = (0.55, 0.0, 0.004)


# --- Scene -------------------------------------------------------------------


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    eevee = scene.eevee
    eevee.taa_render_samples = SAMPLES
    for prop, value in (("use_raytracing", True), ("use_shadows", True), ("use_gtao", True)):
        if hasattr(eevee, prop):
            setattr(eevee, prop, value)
    if hasattr(eevee, "ray_tracing_options"):
        eevee.ray_tracing_options.resolution_scale = "2"
    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = 100
    if REAL:
        photoreal.setup_cycles(scene, SAMPLES)
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = float(arg("--exposure", ("0.3" if DUSK else "-0.6") if not REAL
                                             else ("-0.4" if DUSK else "-1.2")))
    return scene


def world(sun_elevation, sun_rotation, strength=1.0):
    scene = bpy.context.scene
    w = bpy.data.worlds.new("World")
    scene.world = w
    w.use_nodes = True
    nodes, links = w.node_tree.nodes, w.node_tree.links
    nodes.clear()
    sky = nodes.new("ShaderNodeTexSky")
    for kind in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING"):
        try:
            sky.sky_type = kind
            break
        except TypeError:
            continue
    sky.sun_elevation = math.radians(sun_elevation)
    sky.sun_rotation = math.radians(sun_rotation)
    if hasattr(sky, "sun_disc"):
        sky.sun_disc = False
    bg = nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    out = nodes.new("ShaderNodeOutputWorld")
    links.new(sky.outputs["Color"], bg.inputs["Color"])
    links.new(bg.outputs["Background"], out.inputs["Surface"])


def sun(elevation, azimuth, energy, color=(1, 0.96, 0.9)):
    data = bpy.data.lights.new("Sun", "SUN")
    data.energy = energy
    data.color = color
    data.angle = math.radians(1.2)
    obj = bpy.data.objects.new("Sun", data)
    bpy.context.collection.objects.link(obj)
    # Light shines along -z; tilt it down from the horizon, then turn it.
    obj.rotation_euler = (math.radians(90 - elevation), 0, math.radians(azimuth))
    return obj


def area(name, loc, size, energy, color=(1, 0.82, 0.6), rot=(0, 0, 0)):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "RECTANGLE"
    data.size, data.size_y = size
    obj = bpy.data.objects.new(name, data)
    obj.location = loc
    obj.rotation_euler = rot
    bpy.context.collection.objects.link(obj)
    return obj


def spot(name, loc, target, energy, angle=40, color=(1, 0.85, 0.65)):
    data = bpy.data.lights.new(name, "SPOT")
    data.energy = energy
    data.color = color
    data.spot_size = math.radians(angle)
    data.spot_blend = 0.6
    obj = bpy.data.objects.new(name, data)
    obj.location = loc
    bpy.context.collection.objects.link(obj)
    aim(obj, target)
    return obj


def aim(obj, target):
    direction = Vector(target) - Vector(obj.location)
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def portrait_frame(data):
    """Sizes a camera's frame by its width, for the portrait renders."""
    if PORTRAIT:
        data.sensor_fit, data.sensor_width = "HORIZONTAL", PORTRAIT_SENSOR


def camera(name, loc, target, lens):
    data = bpy.data.cameras.new(name)
    data.lens = lens
    data.clip_end = 400
    portrait_frame(data)
    obj = bpy.data.objects.new(name, data)
    obj.location = loc
    bpy.context.collection.objects.link(obj)
    aim(obj, target)
    return obj


# --- Materials ---------------------------------------------------------------

_materials = {}


def material(name, color=(0.5, 0.5, 0.5), rough=0.5, metal=0.0, coat=0.0, image=None, emission=None,
             transmission=0.0, alpha=1.0, bump=None, image_scale=(1, 1)):
    if name in _materials:
        return _materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Transmission Weight"].default_value = transmission
    if alpha < 1:
        bsdf.inputs["Alpha"].default_value = alpha
        # Blended rather than dithered, so glass is clean at low sample counts.
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    if image:
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(TEXTURES, image), check_existing=True)
        if image_scale != (1, 1):
            coord = nodes.new("ShaderNodeTexCoord")
            mapping = nodes.new("ShaderNodeMapping")
            mapping.inputs["Scale"].default_value = (*image_scale, 1)
            links.new(coord.outputs["UV"], mapping.inputs["Vector"])
            links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
            tex.extension = "REPEAT"
        links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission[0], 1)
        bsdf.inputs["Emission Strength"].default_value = emission[1]
    if bump:
        # bump = (kind, scale, strength): "wave" for standing seams, "noise" for render.
        kind, scale, strength = bump
        coord = nodes.new("ShaderNodeTexCoord")
        if kind in ("wave", "wave_y"):
            tex = nodes.new("ShaderNodeTexWave")
            tex.wave_type = "BANDS"
            tex.bands_direction = "Y" if kind == "wave_y" else "X"
            tex.wave_profile = "SAW"
            tex.inputs["Scale"].default_value = scale
            links.new(coord.outputs["Object"], tex.inputs["Vector"])
            height = tex.outputs["Fac"]
        else:
            tex = nodes.new("ShaderNodeTexNoise")
            tex.inputs["Scale"].default_value = scale
            tex.inputs["Detail"].default_value = 8
            links.new(coord.outputs["Object"], tex.inputs["Vector"])
            height = tex.outputs["Fac"]
        node = nodes.new("ShaderNodeBump")
        node.inputs["Strength"].default_value = strength
        links.new(height, node.inputs["Height"])
        links.new(node.outputs["Normal"], bsdf.inputs["Normal"])
    _materials[name] = mat
    return mat


def palette():
    return {
        "charcoal": material("Charcoal cladding", (0.03, 0.032, 0.035), 0.6, 0.0, bump=("wave_y", 0.63, 0.5)),
        "roof": material("Standing-seam roof", (0.055, 0.06, 0.066), 0.45, 0.4, bump=("wave_y", 0.63, 0.6)),
        "skirting": material("Stone skirting", (0.02, 0.02, 0.021), 0.5, image="nero.webp"),
        "line": material("Road paint", (0.8, 0.8, 0.78), 0.7),
        "lamp": material("Lamp", (0, 0, 0), 0.5, emission=((1.0, 0.85, 0.65), 30.0 if DUSK else 2.0)),
        "render": material("Charcoal render", (0.04, 0.042, 0.045), 0.95, bump=("noise", 60, 0.25)),
        "black": material("Matte black", (0.008, 0.008, 0.009), 0.7),
        "frame": material("Black frame", (0.01, 0.01, 0.011), 0.4, 0.3),
        "glass": material("Glass", (0.02, 0.03, 0.03), 0.02, alpha=0.32),
        "dark_glass": material("Dark glass", (0.01, 0.014, 0.016), 0.05, coat=1.0),
        "paving": material("Porcelain paving", (0.42, 0.41, 0.39), 0.35, image="carrara.webp", image_scale=(1, 1)),
        "asphalt": material("Asphalt", (0.025, 0.025, 0.027), 0.85, bump=("noise", 300, 0.15)),
        "grass": material("Grass", (0.05, 0.11, 0.03), 0.9, bump=("noise", 200, 0.4)),
        "kerb": material("Kerb", (0.35, 0.35, 0.34), 0.8),
        "leaf": material("Box hedge", (0.04, 0.13, 0.03), 0.8, bump=("noise", 40, 0.8)),
        "planter": material("Red planter", RED, 0.25, coat=1.0),
        "acrylic_white": material("White acrylic", (0.92, 0.92, 0.9), 0.08, coat=1.0),
        "acrylic_black": material("Black acrylic", (0.01, 0.01, 0.01), 0.06, coat=1.0),
        "acrylic_red": material("Red acrylic", RED, 0.3, coat=0.15),
        # Cycles bounces light round the room, so the glow is turned down there.
        "interior": material("Interior glow", (0.0, 0.0, 0.0), 0.5,
                             emission=((1.0, 0.8, 0.6), 0.35 if REAL else 1.1)),
        "steel": material("Brushed steel", (0.6, 0.6, 0.6), 0.3, 1.0),
        "led": material("LED strip", (0, 0, 0), 0.5, emission=((1.0, 0.9, 0.78), 20.0 if DUSK else 8.0)),
    }


def slab_material(texture):
    return material(f"Slab {texture}", (1, 1, 1), 0.12, coat=0.6, image=f"{texture}.webp")


# --- Geometry ----------------------------------------------------------------


def box(name, size, loc, mat, rot_z=0.0):
    """An axis-aligned box: size (x, y, z) in metres, loc is its centre."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    obj.rotation_euler.z = rot_z
    bpy.ops.object.transform_apply(scale=True)
    obj.data.materials.append(mat)
    return obj


def slab(name, w, h, t, loc, texture, rot_z=0.0, flip=False):
    """A porcelain slab standing up, its face towards -y. The cube's UVs give
    each face the full image, which suits a single slab."""
    obj = box(name, (w, t, h), loc, slab_material(texture), rot_z)
    if flip:
        for loop in obj.data.uv_layers.active.data:
            loop.uv.x = 1 - loop.uv.x
    return obj


def prism(name, width, depth, eave, ridge, loc, mat, roof=None):
    """A gabled building: width across the front, depth back, walls to eave
    height, roof up to the ridge."""
    hw, hd = width / 2, depth / 2
    profile = [(-hw, 0), (hw, 0), (hw, eave), (0, ridge), (-hw, eave)]
    verts = [(x, y, z) for y in (-hd, hd) for x, z in profile]
    n = len(profile)
    faces = [list(range(n))[::-1], [n + i for i in range(n)]]
    faces += [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    if roof:
        obj.data.materials.append(roof)
        # Faces: two gable ends, then bottom, right wall, right roof, left roof, left wall.
        for index in (4, 5):
            obj.data.polygons[index].material_index = 1
    return obj


def tree(loc, height=7.0, spread=2.6):
    x, y, z = loc
    box("Trunk", (0.25, 0.25, height * 0.45), (x, y, z + height * 0.22), material("Bark", (0.07, 0.05, 0.04), 0.9))
    leaves = material("Tree", (0.035, 0.09, 0.025), 0.9, bump=("noise", 6, 1.0))
    for dx, dy, dz, r in ((0, 0, 0.62, 1.0), (0.5, 0.3, 0.75, 0.75), (-0.5, -0.2, 0.78, 0.7), (0.1, -0.4, 0.88, 0.6)):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=spread * r * 0.6,
                                              location=(x + dx * spread, y + dy * spread, z + height * dz))
        obj = bpy.context.active_object
        obj.data.materials.append(leaves)
        bpy.ops.object.shade_smooth()


def planter(loc, mats, size=0.85):
    x, y, z = loc
    box("Planter", (size, size, size * 1.05), (x, y, z + size * 0.525), mats["planter"])
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=size * 0.62, location=(x, y, z + size * 1.45))
    obj = bpy.context.active_object
    obj.data.materials.append(mats["leaf"])
    bpy.ops.object.shade_smooth()


def ground(mats, forecourt):
    """Road, kerb, porcelain-paved forecourt and grass either side.
    forecourt = (x0, x1, y0, y1) in front of the building."""
    # Fields out to the horizon, with the road running across in front.
    box("Fields", (1600, 1600, 0.1), (0, 0, -0.08), mats["grass"])
    box("Road", (1600, 16, 0.1), (0, -18, -0.05), mats["asphalt"])
    x0, x1, y0, y1 = forecourt
    # Porcelain paving laid as 1.2 m squares, a slab per tile.
    pave = slab_material("carrara")
    tile = 1.2
    xs = np.arange(x0, x1, tile)
    ys = np.arange(y0, y1, tile)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=1, y_subdivisions=1, size=tile)
    proto = bpy.context.active_object
    proto.data.materials.append(pave)
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            obj = proto.copy()
            obj.data = proto.data
            obj.location = (x + tile / 2, y + tile / 2, 0.06)
            obj.scale = (0.985, 0.985, 1)
            obj.rotation_euler.z = math.pi if (i * 7 + j * 3) % 2 else 0
            bpy.context.collection.objects.link(obj)
    bpy.data.objects.remove(proto)
    box("Pave bed", (x1 - x0, y1 - y0, 0.1), ((x0 + x1) / 2, (y0 + y1) / 2, 0.0), mats["kerb"])
    box("Kerb", (x1 - x0 + 0.3, 0.25, 0.16), ((x0 + x1) / 2, y0 - 0.12, 0.05), mats["kerb"])
    # Grass verges either side of the forecourt and behind the kerb line.
    for cx in (x0 - 15, x1 + 15):
        box("Grass", (30, y1 - y0 + 40, 0.12), (cx, y0 + (y1 - y0 + 40) / 2, 0.0), mats["grass"])


# --- Lettering ---------------------------------------------------------------

_logo_cache = {}


def trace_logo():
    """Splits the logo artwork into the dark letters, the red n and the
    MARMO ESTETICO line, and traces each with potrace. Returns polygons in
    logo units where the main word is 1 high, centred on x, baseline at 0."""
    if _logo_cache:
        return _logo_cache
    image = bpy.data.images.load(LOGO)
    w, h = image.size
    px = np.array(image.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]  # top row first
    r, g, a = px[..., 0], px[..., 1], px[..., 3]
    red = (r > 0.45) & (g < 0.35) & (a > 0.5)
    dark = (a > 0.5) & ~red
    dark[:100, 1450:] = False  # the TM mark
    word, tagline = dark.copy(), dark.copy()
    word[460:] = False
    tagline[:460] = False
    rows = np.nonzero(word.any(axis=1) | red.any(axis=1))[0]
    top, bottom = rows.min(), rows.max()
    scale = 1.0 / (bottom - top)
    cols = np.nonzero(word.any(axis=0) | red.any(axis=0))[0]
    centre = (cols.min() + cols.max()) / 2
    tmp = tempfile.mkdtemp(prefix="leonith-logo-")
    for name, mask in (("word", word), ("red", red), ("tagline", tagline)):
        pbm = os.path.join(tmp, name + ".pbm")
        with open(pbm, "wb") as f:
            f.write(b"P4\n%d %d\n" % (w, h))
            f.write(np.packbits(mask, axis=1).tobytes())
        out = os.path.join(tmp, name + ".json")
        subprocess.run([POTRACE, "-b", "geojson", "-a", "1.0", "-O", "0.4", "-o", out, pbm], check=True)
        with open(out) as f:
            data = json.load(f)
        rings = []
        for feature in data["features"]:
            geometry = feature["geometry"]
            polys = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
            for poly in polys:
                for ring in poly:
                    # potrace's y runs up from the bottom of the image.
                    rings.append([((x - centre) * scale, (y - (h - bottom)) * scale) for x, y in ring])
        _logo_cache[name] = rings
    return _logo_cache


def curve_from_rings(name, rings, depth, mat, bevel=0.0):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "2D"
    data.fill_mode = "BOTH"
    data.extrude = depth / 2
    data.bevel_depth = bevel
    data.bevel_resolution = 2
    for ring in rings:
        spline = data.splines.new("POLY")
        spline.points.add(len(ring) - 2)  # GeoJSON rings repeat the first point at the end
        for point, (x, y) in zip(spline.points, ring[:-1]):
            point.co = (x, y, 0, 1)
        spline.use_cyclic_u = True
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def mount(obj, loc, height, depth, facing=0.0):
    """Stands a flat piece of lettering up on a wall facing -y, its face
    `depth` in front of the wall plane at loc."""
    obj.scale = (height, height, 1)
    obj.rotation_euler = (math.radians(90), 0, facing)
    offset = Vector((0, -depth, 0))
    offset.rotate(Euler((0, 0, facing)))
    obj.location = Vector(loc) + offset


def logo(loc, height, letters, red, depth=0.06, standoff=0.04, tagline=None, facing=0.0):
    """The Leonith logo in raised acrylic. loc is the centre of the baseline on
    the wall face; height is the height of the main word in metres."""
    rings = trace_logo()
    thickness = depth / height  # curves are scaled by height, so work in logo units
    parts = [curve_from_rings("Logo word", rings["word"], thickness, letters, bevel=0.004 / height),
             curve_from_rings("Logo n", rings["red"], thickness, red, bevel=0.004 / height)]
    if tagline:
        parts.append(curve_from_rings("Logo tagline", rings["tagline"], thickness * 0.6, tagline))
    for part in parts:
        mount(part, loc, height, standoff + depth / 2, facing)
    return parts


def text(body, loc, size, mat, depth=0.03, standoff=0.03, align="CENTER", facing=0.0, spacing=1.0):
    data = bpy.data.curves.new("Text", "FONT")
    data.body = body
    data.font = bpy.data.fonts.load(FONT, check_existing=True)
    data.align_x = align
    data.align_y = "BOTTOM"
    data.size = 1.0
    data.space_character = spacing
    data.extrude = depth / 2 / size
    data.bevel_depth = 0.002 / size
    obj = bpy.data.objects.new("Text", data)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    mount(obj, loc, size, standoff + depth / 2, facing)
    return obj


# --- Concepts ----------------------------------------------------------------


def door_leaf(side, width, z0, z1, y, mats):
    """One glass leaf of the double doors, hung from an empty at its hinge so
    it can swing. side = -1 for the left leaf, 1 for the right. Closed, the two
    leaves look just like the fixed glazing they replace."""
    hinge = bpy.data.objects.new(f"Door hinge {side}", None)
    hinge.location = (side * width, y, 0)
    bpy.context.collection.objects.link(hinge)
    d, cz, height = 0.18, (z0 + z1) / 2, z1 - z0
    cx = side * width / 2
    parts = [box("Door glass", (width, 0.03, height), (cx, y, cz), mats["glass"]),
             box("Door stile", (0.042, d, height), (side * 0.021, y, cz), mats["frame"]),
             box("Door bottom", (width, d, 0.12), (cx, y, z0 + 0.06), mats["frame"])]
    for face in (-1, 1):
        parts.append(box("Handle", (0.04, 0.06, 1.4), (side * 0.12, y + face * 0.12, z0 + 1.1), mats["steel"]))
    for part in parts:
        part.parent = hinge
        part.matrix_parent_inverse = Matrix.Translation(hinge.location).inverted()
    return hinge


def swing_doors(amount):
    """Opens the double doors into the room: 0 closed, 1 wide open."""
    for side in (-1, 1):
        bpy.data.objects[f"Door hinge {side}"].rotation_euler.z = -side * amount * math.radians(92)


def glazing(x0, x1, z0, z1, y, mats, mullions=4, door=True, cut=(), displays=None, display_depth=1.6, swing=False):
    """A black-framed glass front with mullions and a warm-lit interior behind.
    Buildings in `cut` get a room hollowed out behind the glass, so the
    interior shows through instead of a solid block."""
    width, height = x1 - x0, z1 - z0
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    if cut:
        # From a little in front of the glass (through any façade it is set
        # back into) to 8 m behind it.
        bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, y + 2.7, cz + 0.2))
        cutter = bpy.context.active_object
        cutter.name = "Room cutter"
        cutter.scale = (width + 1.5, 10.6, height + 0.6)
        bpy.ops.object.transform_apply(scale=True)
        for building in cut:
            modifier = building.modifiers.new("Room", "BOOLEAN")
            modifier.operation = "DIFFERENCE"
            modifier.object = cutter
            modifier.solver = "EXACT"
        cutter.hide_render = True
        cutter.hide_viewport = True
    bay = width / mullions
    sill = z0 + height * 0.78                      # the doors run up to the transom
    if swing:
        box("Glass", (width, 0.03, z1 - sill), (cx, y, (z1 + sill) / 2), mats["glass"])
        for side in (-1, 1):
            side_width = width / 2 - bay
            box("Glass", (side_width, 0.03, sill - z0), (side * (bay + side_width / 2), y, (z0 + sill) / 2), mats["glass"])
            door_leaf(side, bay, z0, sill, y, mats)
    else:
        box("Glass", (width, 0.03, height), (cx, y, cz), mats["glass"])
    # Interior seen through the glass: a lit back wall and a few slabs on show.
    box("Interior back", (width + 1.4, 0.1, height + 0.5), (cx, y + 7, cz), mats["interior"])
    box("Interior floor", (width + 1.4, 7, 0.05), (cx, y + 3.5, z0 + 0.02), slab_material("carrara"))
    if displays:
        # Real designs from the range sheet at true size, each on a black
        # plinth with its name and size in raised letters, and a spot above.
        for k, (name, tex, w_mm, h_mm) in enumerate(displays):
            sx = x0 + (k + 0.5) * width / len(displays)
            sy = y + display_depth + (k % 2) * 0.45
            w, h = w_mm / 1000, h_mm / 1000
            plinth = 0.28
            box("Plinth", (w + 0.3, 0.5, plinth), (sx, sy, z0 + plinth / 2), mats["black"])
            slab(f"Display {name}", w, h, 0.03, (sx, sy, z0 + plinth + h / 2), tex, flip=bool(k % 2))
            text(name.upper(), (sx, sy - 0.26, z0 + 0.14), 0.11, mats["acrylic_white"], depth=0.006, standoff=0.0,
                 spacing=1.05)
            text(f"{w_mm}×{h_mm} MM", (sx, sy - 0.26, z0 + 0.035), 0.075, mats["acrylic_white"], depth=0.006,
                 standoff=0.0, spacing=1.05)
            spot("Display light", (sx, y + 0.5, z1 - 0.1), (sx, sy, z0 + plinth + h * 0.55), 160, 32,
                 (1, 0.93, 0.82))
    elif displays is None:
        for i, tex in enumerate(("calacatta", "nero", "travertine", "emperador", "verde", "rosa")):
            if i >= max(2, int(width / 2.2)):
                break
            sx = x0 + (i + 0.5) * width / min(6, max(2, int(width / 2.2)))
            slab(f"Display {i}", 1.2, 2.6, 0.03, (sx, y + 4.5, z0 + 1.35), tex, rot_z=math.radians(12 * (-1) ** i))
    area("Interior light", (cx, y + 3.5, z1 - 0.2), (width, 5), (35 if REAL else 120) * width, rot=(0, 0, 0))
    # Frame and mullions.
    t, d = 0.12, 0.18
    box("Frame top", (width + t, d, t), (cx, y, z1), mats["frame"])
    if swing:
        for side in (-1, 1):
            box("Frame bottom", (width / 2 - bay + t / 2, d, t),
                (side * (width / 2 + bay + t / 2) / 2, y, z0 + t / 2), mats["frame"])
    else:
        box("Frame bottom", (width + t, d, t), (cx, y, z0 + t / 2), mats["frame"])
    for i in range(mullions + 1):
        x = x0 + i * width / mullions
        if swing and abs(x) < 0.01:
            box("Mullion", (t * 0.7, d, z1 - sill), (x, y, (z1 + sill) / 2), mats["frame"])
            continue
        box("Mullion", (t * 0.7, d, height), (x, y, cz), mats["frame"])
    box("Transom", (width, d, t * 0.6), (cx, y, z0 + height * 0.78), mats["frame"])
    if door and not swing:
        # Door pulls on the middle bay.
        for side in (-1, 1):
            box("Handle", (0.04, 0.06, 1.4), (cx + side * 0.12, y - 0.12, z0 + 1.1), mats["steel"])


# Designs in the showcase windows, picked from the range sheet's highlighted
# rows: [name, placeholder texture, width mm, height mm].
SHOWCASE = {
    -1: [("Calacatta Borghini", "calacatta", 1600, 3200), ("Marquina Nero", "nero", 800, 3200),
         ("Taj Mahal", "travertine", 1600, 3200)],
    1: [("Patagonia", "rosa", 1600, 3200), ("Amazonite", "verde", 800, 3200),
        ("Macchia Oro", "emperador", 1200, 2780)],
}
ENTRANCE = [("Calacatta Ultra", "calacatta", 1600, 3200), ("Black Onyx", "nero", 1600, 3200),
            ("Mystic Grey", "carrara", 1600, 3200), ("Lirico Teak", "emperador", 1200, 3000)]


def car(loc, color, yaw=0.0):
    """A simple low-poly car, nose towards +y before yaw."""
    x, y, z = loc
    paint = material(f"Car paint {color}", color, 0.25, 0.5, coat=1.0)
    tyre = material("Tyre", (0.02, 0.02, 0.02), 0.8)
    parts = [box("Car body", (1.8, 4.4, 0.7), (0, 0, 0.6), paint),
             box("Car cabin", (1.6, 2.3, 0.55), (0, -0.25, 1.22), material("Car glass", (0.02, 0.025, 0.03), 0.05,
                                                                             coat=1.0))]
    for dx in (-0.82, 0.82):
        for dy in (-1.35, 1.35):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.33, depth=0.24, location=(dx, dy, 0.33),
                                                rotation=(0, math.radians(90), 0))
            wheel = bpy.context.active_object
            wheel.data.materials.append(tyre)
            parts.append(wheel)
    pivot = bpy.data.objects.new("Car", None)
    bpy.context.collection.objects.link(pivot)
    for part in parts:
        part.parent = pivot
    pivot.location = (x, y, z)
    pivot.rotation_euler.z = yaw


def street_light(loc, mats):
    x, y, _ = loc
    box("Lamp post", (0.14, 0.14, 6.0), (x, y, 3.0), mats["frame"])
    box("Lamp arm", (0.1, 1.2, 0.1), (x, y + 0.6, 6.0), mats["frame"])
    box("Lamp head", (0.35, 0.6, 0.12), (x, y + 1.1, 5.95), mats["frame"])
    box("Lamp lens", (0.3, 0.55, 0.02), (x, y + 1.1, 5.88), mats["lamp"])
    if DUSK:
        spot("Street light", (x, y + 1.1, 5.85), (x, y + 1.6, 0), 1800, 80, (1, 0.82, 0.6))


def surroundings(mats):
    """Parking to the right, street lights, hedges and a tree line behind."""
    box("Car park", (17, 16, 0.04), (27.5, -2.0, 0.07), mats["asphalt"])
    for k in range(7):
        box("Bay line", (0.12, 5.0, 0.01), (20 + k * 2.6, -6.5, 0.095), mats["line"])
        box("Bay line", (0.12, 5.0, 0.01), (20 + k * 2.6, 2.5, 0.095), mats["line"])
    car((21.3, -6.4, 0.09), (0.75, 0.76, 0.78), math.radians(180))
    car((26.5, -6.5, 0.09), (0.05, 0.06, 0.07), math.radians(180))
    car((29.1, 2.6, 0.09), (0.45, 0.02, 0.03))
    # Road markings in front.
    for k in range(-8, 9):
        box("Road dash", (3.0, 0.15, 0.01), (k * 6.0, -20.0, 0.005), mats["line"])
    for x in (-21, 21, 36):
        street_light((x, -12.0, 0), mats)
    # Hedges along the sides of the forecourt.
    for x in (-18.6, 18.6):
        box("Hedge", (0.7, 9.0, 0.7), (x, -5.4, 0.4), mats["leaf"])
    # Scattered trees further out, so aerial shots have a landscape.
    rng = np.random.default_rng(7)
    for _ in range(70):
        angle = rng.uniform(0, 2 * math.pi)
        radius = rng.uniform(55, 220)
        x, y = math.cos(angle) * radius, math.sin(angle) * radius
        if -30 < y < -8:
            continue  # keep the road clear
        tree((x, y, 0), rng.uniform(8, 14), rng.uniform(3, 4.5))
    # A tree line behind the building, so the roof has something behind it.
    for k, x in enumerate(np.linspace(-44, 44, 12)):
        tree((x + (k % 3) * 1.3, 32 + (k % 2) * 5, 0), 11 + (k % 4) * 1.5, 3.6 + (k % 3) * 0.5)


def side_walls(variant, mats, walls, x0, x1):
    """The wall either side of the entrance, from |x| = x0 to x1, up to the
    fascia band. Built on the left; the right is the same mirrored, except
    the size gallery, which splits the sizes between the two sides."""
    top = 5.2
    span = x1 - x0
    centre = (x0 + x1) / 2
    if variant == "1":
        # Shop windows: a big black-framed window each side, with slabs on
        # stands lit inside, so the sides read as showroom windows.
        for side in (-1, 1):
            a, b = sorted((side * (x0 + 1.0), side * (x1 - 1.0)))
            glazing(a, b, 0.55, 4.65, -0.24, mats, mullions=3, door=False, cut=walls,
                    displays=SHOWCASE[side])
            box("Window sill", (b - a + 0.4, 0.5, 0.55), ((a + b) / 2, -0.3, 0.28), mats["black"])
    elif variant == "2":
        # Stone feature wall: full-height Emperador-look slabs, bookmatched,
        # with black reveals and uplights grazing the surface.
        for side in (-1, 1):
            n = int(span // 1.62)
            start = centre - (n * 1.62) / 2 + 0.81
            for i in range(n):
                x = side * (start + i * 1.62)
                slab(f"Stone low {side} {i}", 1.6, 3.2, 0.03, (x, -0.22, 0.2 + 1.6), "emperador", flip=bool(i % 2))
                slab(f"Stone high {side} {i}", 1.6, 1.75, 0.03, (x, -0.22, 3.42 + 0.875), "emperador",
                     flip=bool(i % 2))
                spot("Uplight", (x, -0.75, 0.08), (x, -0.2, 3.8), 180, 34)
            box("Stone plinth", (n * 1.62 + 0.2, 0.36, 0.2), (side * centre, -0.25, 0.1), mats["frame"])
            text("PORCELAIN SLAB  ·  1600×3200 MM", (side * centre, -0.25, 0.25), 0.13, mats["acrylic_white"],
                 depth=0.008, standoff=0.0, spacing=1.2) if side < 0 else None
    elif variant == "3":
        # Size gallery: every Leonith size at true size in a lit black niche,
        # with its size in raised letters below. 800 mm widths on the left,
        # the rest on the right.
        textures = ["carrara", "calacatta", "nero", "travertine", "emperador", "verde", "rosa"]
        groups = {-1: list(range(3)), 1: list(range(3, 7))}
        for side, indices in groups.items():
            widths = [SIZES[i][0] / 1000 for i in indices]
            gap = 0.75
            total = sum(widths) + gap * (len(widths) - 1)
            x = centre - total / 2
            pairs = list(zip(indices, widths))
            for i, w in (reversed(pairs) if side < 0 else pairs):
                w_mm, h_mm = SIZES[i]
                h = h_mm / 1000
                cx = side * (x + w / 2)
                box("Niche", (w + 0.3, 0.08, h + 0.3), (cx, -0.24, 0.55 + h / 2), mats["black"])
                slab(f"Size {w_mm}x{h_mm}", w, h, 0.025, (cx, -0.3, 0.55 + h / 2), textures[i])
                text(f"{w_mm}×{h_mm}", (cx, -0.25, 0.14), 0.18, mats["acrylic_white"], depth=0.012, standoff=0.0)
                spot("Niche light", (cx, -1.3, top - 0.05), (cx, -0.3, 0.55 + h * 0.55), 140, 30)
                x += w + gap


def concept_a(mats):
    width, depth, eave, ridge = 34, 24, 9.0, 11.5
    shed = prism("Shed", width, depth, eave, ridge, (0, depth / 2, 0), mats["charcoal"], roof=mats["roof"])
    # Lower front is textured render, like the reference, the upper gable is cladding.
    render_wall = box("Render wall", (width + 0.05, 0.3, 5.2), (0, -0.05, 2.6), mats["render"])
    box("Roof edge", (width + 0.4, 0.5, 0.35), (0, -0.1, eave + 0.1), mats["frame"])
    # Fascia band across the front, carrying the logo and sizes.
    band_z0, band_z1 = 5.4, 8.9
    box("Fascia band", (width - 2, 0.35, band_z1 - band_z0), (0, -0.25, (band_z0 + band_z1) / 2), mats["black"])
    face = -0.43
    logo((0, face, band_z0 + 1.2), 1.85, mats["acrylic_white"], mats["acrylic_red"])
    text(SIZES_LINE, (0, face, band_z0 + 0.42), 0.4, mats["acrylic_white"], depth=0.018, spacing=1.08)
    # Entrance portal: black box, slab-clad sides, glazing.
    portal_w = 13.0
    for side in (-1, 1):
        box("Portal side", (0.8, 1.2, 5.2), (side * (portal_w / 2 - 0.4), -0.6, 2.6), mats["black"])
    box("Portal head", (portal_w, 1.25, 1.05), (0, -0.62, 4.6), mats["black"])
    box("Portal floor", (portal_w, 1.2, 0.08), (0, -0.6, 0.1), slab_material("nero"))
    text("LARGE-FORMAT PORCELAIN SLABS", (0, -1.25, 4.38), 0.3, mats["acrylic_white"], spacing=1.25)
    glazing(-5.6, 5.6, 0.1, 4.05, -0.9, mats, mullions=5, cut=[shed, render_wall],
            displays=ENTRANCE if VARIANT else None, display_depth=4.2)
    if VARIANT:
        side_walls(VARIANT, mats, [shed, render_wall], portal_w / 2, width / 2)
        # A warm LED line under the fascia band.
        box("LED strip", (width - 2.4, 0.06, 0.04), (0, -0.4, band_z0 - 0.03), mats["led"])
        # Dark stone skirting along the base, gutters and downpipes at the corners.
        for side in (-1, 1):
            box("Skirting", (width / 2 - portal_w / 2, 0.08, 0.5), (side * (width + portal_w) / 4, -0.24, 0.25),
                mats["skirting"])
            box("Gutter", (0.25, depth + 0.4, 0.22), (side * (width / 2 + 0.12), depth / 2, eave - 0.1),
                mats["frame"])
            box("Downpipe", (0.12, 0.12, eave), (side * (width / 2 + 0.1), -0.08, eave / 2), mats["frame"])
        surroundings(mats)
    else:
        # First draft: marble slabs either side of the portal, small windows above.
        for side in (-1, 1):
            for i in range(4):
                x = side * (portal_w / 2 + 0.85 + i * 1.62)
                slab(f"Clad {side} {i}", 1.6, 3.2, 0.03, (x, -0.22, 1.75), "calacatta", flip=bool(i % 2))
            box("Slab plinth", (6.6, 0.3, 0.15), (side * (portal_w / 2 + 3.3), -0.25, 0.08), mats["frame"])
        for side in (-1, 1):
            x = side * 14.0
            box("Window", (3.0, 0.1, 1.6), (x, -0.25, 3.0), mats["dark_glass"])
            box("Window frame", (3.2, 0.12, 1.8), (x, -0.2, 3.0), mats["frame"])
    for side in (-1, 1):
        planter((side * 4.2, -2.2, 0.1), mats)
        tree((side * 24, 6, 0), 9, 3.2)
    tree((-30, 18, 0), 10, 3.5)
    ground(mats, (-18, 18, -10, -0.1))
    # Wall washers on the band.
    for x in (-10, 0, 10):
        spot("Band wash", (x, -2.4, 9.4), (x, -0.4, 6.0), 700 if DUSK else 260, 70)
    shots = {
        "wide": ((-15, -27, 1.7), (-0.5, 0, 5.0), 26),
        "sign": ((-4.5, -11.5, 6.0), (0, -0.4, 6.8), 45),
        "side": ((-6.5, -12.5, 1.7), (-11.6, 0, 2.4), 32),
        "sky": (30, 215, 0.45),
        "sun": (30, 215, 4.5),
    }
    if VARIANT:
        # The polished option: wider so the car park and street read, and an
        # entrance close-up.
        shots["wide"] = ((-15, -26, 2.4), (2.5, 0, 3.6), 22)
        shots["entrance"] = ((-3.0, -10.0, 1.65), (0, 0, 2.3), 28)
        shots["renders"] = ("wide", "side", "entrance", "sign")
    if DUSK:
        # Blue hour: the sun is down, the building is lit by its own lights.
        shots["sky"] = (-1.5, 215, 1.2)
        shots["sun"] = (2, 215, 0.0)
    return shots


def concept_b(mats):
    width, depth, height = 28, 20, 9.6
    # Core box in matte black; the stone skin sits on its front and side.
    core = box("Core", (width, depth, height), (0, depth / 2, height / 2), mats["black"])
    box("Parapet cap", (width + 0.3, depth + 0.3, 0.2), (0, depth / 2, height + 0.1), mats["frame"])
    slab_w, slab_h, gap = 1.6, 3.2, 0.012
    recess_x, recess_z = 6.4, 6.4  # half width and height of the glass recess
    cols = int(width / slab_w)
    rows = int(math.ceil(height / slab_h))
    for c in range(cols):
        x = -width / 2 + slab_w / 2 + c * slab_w
        for r in range(rows):
            z = slab_h / 2 + r * slab_h
            h = min(slab_h, height - r * slab_h)
            if abs(x) < recess_x and z - h / 2 < recess_z:
                continue
            slab(f"Front {c} {r}", slab_w - gap, h - gap, 0.03, (x, -0.02, r * slab_h + h / 2), "calacatta",
                 flip=bool((c + r) % 2))
    # Side face, seen at an angle by the wide camera.
    for c in range(int(depth / slab_w)):
        y = slab_w / 2 + c * slab_w
        for r in range(rows):
            h = min(slab_h, height - r * slab_h)
            obj = slab(f"Side {c} {r}", slab_w - gap, h - gap, 0.03, (-width / 2 - 0.02, y, r * slab_h + h / 2),
                       "calacatta", rot_z=math.radians(90), flip=bool((c + r) % 2))
    # Deep black recess with the glass storefront set back.
    box("Recess lining top", (recess_x * 2, 2.4, 0.25), (0, 1.0, recess_z - 0.12), mats["black"])
    for side in (-1, 1):
        box("Recess lining", (0.25, 2.4, recess_z), (side * (recess_x - 0.12), 1.0, recess_z / 2), mats["black"])
    glazing(-recess_x + 0.25, recess_x - 0.25, 0.1, recess_z - 0.25, 2.4, mats, mullions=6, cut=[core])
    box("Recess floor", (recess_x * 2, 2.4, 0.08), (0, 1.0, 0.1), mats["black"])
    # Logo in black acrylic with the red n, sizes below, on the stone.
    logo((0, -0.04, 7.55), 1.45, mats["acrylic_black"], mats["acrylic_red"])
    text(SIZES_LINE, (0, -0.04, 6.78), 0.3, mats["acrylic_black"], depth=0.018, spacing=1.08)
    # Dusk: uplights wash the stone, warm interior.
    for x in np.linspace(-12.5, 12.5, 8):
        spot("Uplight", (x, -0.9, 0.15), (x, 0.0, 6.5), 250, 30)
    for x in (-5, 5):
        spot("Logo light", (x * 0.6, -3.5, 0.3), (x * 0.3, 0.0, 7.4), 900, 22, (1, 0.93, 0.85))
    for side in (-1, 1):
        planter((side * 7.6, -1.6, 0.1), mats, 1.0)
        tree((side * 22, 8, 0), 9, 3.2)
    for x in np.linspace(-18, 18, 7):
        box("Bollard", (0.18, 0.18, 0.9), (x, -9.4, 0.5), mats["frame"])
        area("Bollard light", (x, -9.4, 0.95), (0.15, 0.15), 15, rot=(math.radians(180), 0, 0))
    ground(mats, (-18, 18, -10, -0.1))
    return {
        "wide": ((-20, -30, 1.9), (-1.0, 0, 4.8), 24),
        "sign": ((-3.5, -12.5, 4.6), (0, 0, 7.6), 45),
        "sky": (1.5, 230, 1.6),
        "sun": (2, 230, 0.8),
    }


def concept_c(mats):
    width, depth, height = 38, 22, 7.6
    # Glass pavilion: black roof plate with a deep overhang, glass front.
    box("Roof plate", (width + 4, depth + 4, 0.8), (0, depth / 2, height + 0.4), mats["black"])
    back = box("Back", (width, depth, height), (0, depth / 2 + 0.6, height / 2), mats["render"])
    glazing(-width / 2 + 0.5, width / 2 - 0.5, 0.1, height - 0.1, 0.0, mats, mullions=14, cut=[back])
    # Canopy over the entrance, cantilevered, with the logo on its front edge.
    cx = -11.5
    box("Canopy", (11, 5.5, 0.45), (cx, -2.5, height - 1.2), mats["black"])
    box("Canopy fascia", (11, 0.4, 1.9), (cx, -5.25, height - 1.65), mats["black"])
    logo((cx, -5.45, height - 2.05), 0.9, mats["acrylic_white"], mats["acrylic_red"])
    text(SIZES_LINE, (cx, -5.45, height - 2.5), 0.19, mats["acrylic_white"], depth=0.012, spacing=1.08)
    area("Canopy downlight", (cx, -2.5, height - 1.45), (9, 4.5), 1500, rot=(0, 0, 0))
    # Seven fins, one per size, at twice true size so they read from the road.
    textures = ["carrara", "calacatta", "nero", "travertine", "emperador", "verde", "rosa"]
    scale = 2.0
    widths = [w / 1000 * scale for w, _ in SIZES]
    gap = 0.9
    x = -4.8
    for (w_mm, h_mm), w, tex in zip(SIZES, widths, textures):
        h = h_mm / 1000 * scale
        cx_fin = x + w / 2
        slab(f"Fin {w_mm}x{h_mm}", w, h, 0.05, (cx_fin, -1.6, 0.55 + h / 2), tex)
        box("Fin plinth", (w + 0.2, 0.6, 0.5), (cx_fin, -1.6, 0.3), mats["black"])
        box("Fin foot", (0.08, 0.5, h), (cx_fin, -1.3, 0.55 + h / 2), mats["frame"])
        text(f"{w_mm}×{h_mm}", (cx_fin, -1.9, 0.12), 0.24, mats["acrylic_white"], depth=0.02, standoff=0.0)
        spot("Fin light", (cx_fin, -4.5, 0.2), (cx_fin, -1.6, 0.55 + h * 0.6), 400, 28)
        x += w + gap
    for side in (-1, 1):
        planter((cx + side * 3.0, -6.2, 0.1), mats)
    tree((-27, 8, 0), 9, 3.2)
    tree((26, 10, 0), 10, 3.4)
    ground(mats, (-20, 20, -11, -0.1))
    return {
        "wide": ((-22, -34, 2.0), (0.5, 0, 3.8), 24),
        "sign": ((-15, -14, 3.6), (cx, -5.4, 5.6), 50),
        "sky": (28, 140, 1.0),
        "sun": (28, 140, 4.0),
    }


def animate(keys):
    """A camera that flies through the keys, always looking at a moving target."""
    scene = bpy.context.scene
    data = bpy.data.cameras.new("Move")
    data.clip_end = 400
    portrait_frame(data)
    cam = bpy.data.objects.new("Move", data)
    target = bpy.data.objects.new("Move target", None)
    for obj in (cam, target):
        bpy.context.collection.objects.link(obj)
    look = cam.constraints.new("TRACK_TO")
    look.target = target
    look.track_axis = "TRACK_NEGATIVE_Z"
    look.up_axis = "UP_Y"
    for frame, loc, aim_at, lens, *shift in keys:
        cam.location, target.location, data.lens = loc, aim_at, lens
        cam.keyframe_insert("location", frame=frame)
        target.keyframe_insert("location", frame=frame)
        data.keyframe_insert("lens", frame=frame)
        if shift:
            data.shift_y = shift[0]
            data.keyframe_insert("shift_y", frame=frame)
    scene.camera = cam
    scene.frame_start, scene.frame_end = 1, keys[-1][0]
    scene.render.fps = FPS
    return cam


def fillet(name, corner, r, towards, mat, depth=2.0):
    """Rounds the top corner of an opening in elevation: a block of wall
    filling the corner, less a quarter circle centred inside the opening.
    corner = (x, z) of the square corner; towards = +1 if the opening lies to
    the right of the corner (+x), -1 if to the left."""
    x, z = corner
    block = box(name, (r, depth, r), (x + towards * r / 2, depth / 2, z - r / 2), mat)
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth + 0.4, vertices=64,
                                        location=(x + towards * r, depth / 2, z - r),
                                        rotation=(math.radians(90), 0, 0))
    cutter = bpy.context.active_object
    modifier = block.modifiers.new("Round", "BOOLEAN")
    modifier.operation = "DIFFERENCE"
    modifier.object = cutter
    modifier.solver = "EXACT"
    cutter.hide_render = cutter.hide_viewport = True
    return block


def plant(loc, size=1.0, leaves=9, seed=0):
    """A broad-leaved tropical plant: long leaves fanning out from the base."""
    x, y, z = loc
    rng = np.random.default_rng(seed)
    leaf = material("Plant leaf", (0.06, 0.16, 0.04), 0.55, bump=("noise", 30, 0.3))
    for i in range(leaves):
        angle = i / leaves * 2 * math.pi + rng.uniform(-0.2, 0.2)
        tilt = rng.uniform(25, 55)
        length = size * rng.uniform(0.9, 1.4)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=1,
                                             location=(x, y, z + size * 0.25))
        obj = bpy.context.active_object
        obj.scale = (0.18 * size, 0.02 * size, length / 2)
        obj.rotation_euler = (0, math.radians(tilt), angle)
        # Push each leaf out along its own direction so they fan from the base.
        obj.location = (x + math.cos(angle) * math.sin(math.radians(tilt)) * length / 2,
                        y + math.sin(angle) * math.sin(math.radians(tilt)) * length / 2,
                        z + math.cos(math.radians(tilt)) * length / 2)
        obj.data.materials.append(leaf)
        bpy.ops.object.shade_smooth()


def grass_tuft(loc, size=0.6, blades=14, seed=0):
    x, y, z = loc
    rng = np.random.default_rng(seed)
    mat = material("Ornamental grass", (0.36, 0.34, 0.2), 0.8)
    for _ in range(blades):
        h = size * rng.uniform(0.6, 1.0)
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.02, depth=h,
                                        location=(x + rng.uniform(-0.15, 0.15), y + rng.uniform(-0.15, 0.15), z + h / 2))
        obj = bpy.context.active_object
        obj.rotation_euler = (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), 0)
        obj.data.materials.append(mat)


def slim_tree(loc, height=7.0, seed=0):
    """A lighter, open tree like the reference: thin trunk, loose canopy."""
    x, y, z = loc
    rng = np.random.default_rng(seed)
    box("Trunk", (0.18, 0.18, height * 0.6), (x, y, z + height * 0.3), material("Bark", (0.07, 0.05, 0.04), 0.9))
    leaves = material("Light foliage", (0.07, 0.15, 0.05), 0.85, bump=("noise", 12, 1.0))
    for _ in range(9):
        r = rng.uniform(0.7, 1.3)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=r,
                                              location=(x + rng.uniform(-1.6, 1.6), y + rng.uniform(-1.2, 1.2),
                                                        z + height * rng.uniform(0.55, 0.95)))
        obj = bpy.context.active_object
        obj.data.materials.append(leaves)
        bpy.ops.object.shade_smooth()


def curved_pier(name, x0, x1, top, r, rounded, depth, mat, sink=0.3):
    """A full-height pier from x0 to x1 (front face at y = 0, running back to
    y = depth). Seen from above, its front corner on the `rounded` side
    ("left" or "right") is a quarter circle of radius r, so that side turns
    smoothly round from the front face into the opening, top to bottom."""
    steps = 48
    if rounded == "right":
        arc = [(x1 - r + r * math.sin(a), r - r * math.cos(a))
               for a in (math.pi / 2 * i / steps for i in range(steps + 1))]
        outline = [(x0, 0.0)] + arc + [(x1, depth), (x0, depth)]
        arc_from = 1
    else:
        arc = [(x0 + r - r * math.sin(a), r - r * math.cos(a))
               for a in (math.pi / 2 * i / steps for i in range(steps + 1))][::-1]
        outline = [(x0, depth)] + arc + [(x1, 0.0), (x1, depth)]
        arc_from = 1
    n = len(outline)
    verts = [(x, y, -sink) for x, y in outline] + [(x, y, top) for x, y in outline]
    faces = [list(range(n))[::-1], [n + i for i in range(n)]]
    sides = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces + sides)
    mesh.validate()
    mesh.update()
    # Make every face point outwards whatever the winding came out as.
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for k, poly in enumerate(mesh.polygons):
        i = k - 2  # side faces follow the two caps
        poly.use_smooth = arc_from <= i < arc_from + steps
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def concept_d(mats):
    """Warm plaster pavilion, after the user's reference: a long upper wall
    over a deep recess, rounded corners where the openings meet it, a glass
    door, the logo small at top left and the sizes as a halo-lit sign on the
    right-hand wall."""
    plaster = material("Plaster", (0.56, 0.42, 0.27), 0.92, bump=("noise", 80, 0.12))
    if REAL:
        plaster = photoreal.plaster()
        mats["glass"] = photoreal.glass()
    alu = material("Aluminium", (0.72, 0.73, 0.75), 0.3, 1.0)
    bronze = material("Bronze letters", (0.16, 0.1, 0.05), 0.4, 0.3)
    concrete = material("Concrete", (0.3, 0.28, 0.25), 0.9, bump=("noise", 120, 0.1))
    water = material("Pool water", (0.02, 0.06, 0.07), 0.02, coat=1.0)
    if REAL:
        # Paving, terrace and pool edges in honed cream marble.
        concrete, water = photoreal.marble(), photoreal.water()
    glass_mats = dict(mats, frame=alu)

    left, right, top, lintel, recess = -11.0, 11.0, 6.0, 3.6, 2.0
    # The mass behind the recess, and the long upper wall in front.
    main = box("Main", (right - left, 14, top), (0, recess + 7, top / 2), plaster)
    # The entrance is centred on the building (x = 0), so the interior can
    # later have displays on both sides of a central aisle.
    pier = 0.6  # a thin end wall, so the left window runs nearly the full bay
    pillar = (-5.9, -4.3)
    wall_x = 4.3
    # Square-edged upper wall and thin end wall, as in the reference.
    box("Upper wall", (right - left, recess, top - lintel), (0, recess / 2, (top + lintel) / 2), plaster)
    box("Left pier", (pier, recess, lintel), (left + pier / 2, recess / 2, lintel / 2), plaster)
    box("Soffit", (right - left - 0.1, recess - 0.1, 0.03), (0, recess / 2, lintel - 0.015),
        material("Soffit", (0.18, 0.15, 0.12), 0.9))
    # The centre pillar is flat on the window side and rounded, top to
    # bottom, on the door side; the right wall rounds the same way.
    curved_pier("Centre pillar", pillar[0], pillar[1], lintel, pillar[1] - pillar[0], "right", recess, plaster)
    curved_pier("Right wall", wall_x, right, lintel, 1.6, "left", recess, plaster)

    # Glass: the left bay and the door bay, set back, with slabs on show.
    # Clear glass with nothing behind it for now; the interior comes later.
    glazing(left + pier, pillar[0], 0.25, lintel, recess, glass_mats, mullions=3, door=False, cut=[main],
            displays=[])
    glazing(pillar[1], wall_x, 0.25, lintel, recess, glass_mats, mullions=4, door=True, cut=[main],
            displays=[], swing=True)
    # The left window's room cut reaches past the end of the building; close
    # that side again so the window shows the room, not the garden beyond.
    box("Left end wall", (0.3, 10, top), (left + 0.15, recess + 5, top / 2), plaster)

    # Logo small at top left of the upper wall, raised black acrylic with the red n.
    logo((left + 3.2, -0.01, 4.55), 0.62, mats["acrylic_black"], mats["acrylic_red"], depth=0.05, standoff=0.03)
    # Sizes on the right wall: bronze letters with a warm halo behind each line.
    sign_x = (wall_x + right) / 2
    text("SIZES IN MM", (sign_x, -0.01, 4.15), 0.15, bronze, depth=0.012, standoff=0.025, spacing=1.35)
    for i, (w, h) in enumerate(SIZES):
        z = 3.65 - i * 0.37
        text(f"{w} × {h}", (sign_x, -0.01, z), 0.26, bronze, depth=0.012, standoff=0.025, spacing=1.1)
    # Warm grazing light from the ground up the sign, and on the logo; at
    # dusk, uplights along the front so the plaster still reads.
    # Lit from straight in front, so the letters' shadows fall behind them.
    if DUSK:
        wash = area("Sign wash", (sign_x, -1.6, 2.75), (2.2, 3.8), 170, (1, 0.8, 0.58), rot=(math.radians(90), 0, 0))
        wash.data.specular_factor = 0.0
    logo_x = left + 3.2
    if DUSK:
        wash = area("Logo wash", (logo_x, -1.6, 4.6), (3.2, 1.4), 140, (1, 0.9, 0.78), rot=(math.radians(90), 0, 0))
        wash.data.specular_factor = 0.0
    if DUSK:
        for x in (left + 0.4, pillar[0] + 0.3, wall_x + 0.6):
            spot("Uplight", (x, -0.35, 0.3), (x, 0, 6.0), 300, 30)

    # Ground: a concrete terrace along the front, stepping pads across the
    # grass to the door, and a still pool at the right.
    box("Fields", (1600, 1600, 0.1), (0, 0, -0.08),
        photoreal.foliage("Far grass", (0.03, 0.06, 0.015), (0.07, 0.12, 0.03), 0.0, 0.9) if REAL else mats["grass"])
    box("Terrace", (right - left + 1.0, recess + 2.6, 0.25), (0, (recess - 2.6) / 2, 0.12), concrete)
    door_x = (pillar[1] + wall_x) / 2
    # A straight-edged path, 5 m wide and centred on the doors: the joint between the
    # two slabs of each row shifts from side to side, but every slab is
    # trimmed to the path's edges, as in the reference.
    half, joint = 2.5, 0.1
    # Enough rows to run past the front camera, so the path fills the bottom
    # of the frame with no grass in front of it.
    for row in range(8):
        y = -3.6 - row * 2.2
        seam = door_x + (0.6 if row % 2 else -0.6)
        for a, b in ((door_x - half, seam - joint / 2), (seam + joint / 2, door_x + half)):
            box("Pad", (b - a, 1.9, 0.12), ((a + b) / 2, y, 0.03), concrete)
    box("Pool", (9.0, 4.4, 0.1), (12.5, -5.4, -0.02), water)
    for dy in (-7.75, -3.05):
        box("Pool edge", (9.4, 0.3, 0.16), (12.5, dy, 0.05), concrete)
    box("Pool edge", (0.3, 4.6, 0.16), (7.85, -5.4, 0.05), concrete)
    box("Deck", (4.5, 1.6, 0.2), (13.5, -2.3, 0.18), concrete)

    # Planting, like the reference: broad plants and grasses by the walls,
    # a small tree in the left bay, trees at both ends.
    if REAL:
        R = photoreal

        def keep(x, y):
            """Where the lawn grows: everywhere but the path, terrace and pool."""
            if abs(x - door_x) < 2.6 and y < -2.5:
                return False
            if abs(x) < 11.6 and y > -2.7:
                return False
            if 7.5 < x < 17.2 and -8.0 < y < -1.4:
                return False
            return True

        # The user's new grass (media/assets/Grass NEW.blend): medium, dense
        # blades, only where the cameras see it (the fields beyond are shaded),
        # over the Grass004 lawn texture so the gaps read as grass too.
        grass_file = os.path.join(ROOT, "media", "assets", "Grass NEW.blend")
        grass_tex = os.path.join(ROOT, "media", "assets", "NEW GRASS Texture")
        ground = R.lawn(-22, 22, -18, 4, keep, per_m2=0)
        ground.data.materials[0] = R.lawn_ground("Lawn ground", grass_tex)
        blades = R.fine_grass(grass_file, grass_tex)
        rng = np.random.default_rng(5)
        slabs = []
        for row in range(8):
            yc = -3.6 - row * 2.2
            seam = door_x + (0.6 if row % 2 else -0.6)
            slabs += [(door_x - half, seam - joint / 2, yc - 0.95, yc + 0.95),
                      (seam + joint / 2, door_x + half, yc - 0.95, yc + 0.95)]

        def on_slab(x, y, pad=0.03):
            return any(a - pad < x < b + pad and c - pad < y < d + pad for a, b, c, d in slabs)

        in_path = lambda x, y: abs(x - door_x) < half + 0.02 and y < -2.6
        pts = rng.uniform((-22, -18), (22, 4), (int(44 * 22 * 280), 2))
        lawn_pts = [(x, y, 0) for x, y in pts if keep(x, y) and not in_path(x, y)]
        # The zigzag joints between the slabs, and the gaps between rows.
        joint_pts = []
        for x, y in rng.uniform((door_x - half, -20), (door_x + half, -2.65), (60000, 2)):
            if not on_slab(x, y, pad=-0.01):
                joint_pts.append((x, y, 0))
        R.scatter_grass("Lawn grass", lawn_pts, 0.12, blades, jitter=0.3)
        R.scatter_grass("Joint grass", joint_pts, 0.09, blades, jitter=0.3)
        # The user's potted plants (Indoor+plant07.obj): the striped-leaf one
        # in the niche in front of the left window, and both plants to the
        # right of the sizes.
        plant_file = os.path.join(ROOT, "media", "assets", "Indoor+plant07.obj")
        R.indoor_plant((left + pier + 0.85, 0.9, 0.25), "vase01", 1.9, turn=0.3, path=plant_file)
        R.indoor_plant((sign_x + 1.75, -0.6, 0.25), "vase01", 1.9, turn=2.0, path=plant_file)
        R.indoor_plant((sign_x + 2.95, -0.6, 0.25), "vase02", 1.95, turn=0.8, path=plant_file)
        R.rock((10.6, -8.7, 0), 0.7, seed=2)
        # The user's oak, just behind the left end of the building, in place of
        # the thin far tree that showed there.
        oak_file = os.path.join(ROOT, "media", "assets", "OAK+tree.blend")
        R.oak((-13.5, 2.5, 0), 9.0, turn=0.6, path=oak_file)
        R.leafy_tree((15.5, -4.8, 0), 8.0, spread=3.2, seed=4)
        for k, x in enumerate(np.linspace(-30, 30, 9)):
            if k == 0:
                continue  # the far tree the user had replaced by the oak
            R.leafy_tree((x + (k % 2) * 2, 26 + (k % 3) * 3, 0), 10 + (k % 3), spread=3.8, seed=40 + k,
                         leaf_count=6000, leaf_size=0.16)
    else:
        plant((left + 2.4, -0.6, 0.25), 1.3, seed=1)
        for k, (x, y) in enumerate(((5.3, -0.9), (10.3, -1.0), (11.6, -1.7), (12.6, -0.8))):
            plant((x, y, 0.25), 1.0 + (k % 2) * 0.4, seed=10 + k)
        for k, (x, y) in enumerate(((-7.2, -3.2), (-6.9, -6.2), (7.0, -8.2), (-7.5, -9.0), (9.0, -2.6), (6.4, -4.4))):
            grass_tuft((x, y, 0), 1.0, blades=30, seed=20 + k)
        plant((-11.5, -8.5, 0), 1.6, seed=5)
        slim_tree((-13.0, -3.5, 0), 7.5, seed=3)
        slim_tree((15.5, -4.8, 0), 8.0, seed=4)
        for k, x in enumerate(np.linspace(-30, 30, 9)):
            slim_tree((x + (k % 2) * 2, 26 + (k % 3) * 3, 0), 10 + (k % 3), seed=40 + k)

    return {
        # Centred and level, like the reference: two-point perspective, the
        # frame raised with lens shift rather than by tilting the camera.
        "front": ((door_x, -16.5, 1.6), (door_x, 0, 1.6), 24, 0.12 if PORTRAIT else 0.04),
        "sizes": ((sign_x - 3.6, -6.5, 1.75), (sign_x + 0.3, 0, 2.5), 32),
        # At an angle beside the path, to show the rounded edges of the gate.
        "gate": ((-6.5, -8.5, 1.7), (0.5, 0, 2.0), 26),
        "renders": ("front", "gate", "sizes"),
        "sky": (40, 330, 0.35) if not DUSK else (-1.5, 330, 1.2),
        "sun": (40, 330, 6.5 if REAL else 3.6) if not DUSK else (2, 330, 0.0),
    }


def with_interior():
    """Puts the furnished showroom (interior.py) inside concept D, so the
    glass shows the real room: hollows the building out behind the glass and
    drops the stand-in room the glazing made."""
    import interior as I
    lift = 0.25                                    # the interior floor sits level with the door sill
    for obj in list(bpy.data.objects):
        if obj.name.startswith(("Interior back", "Interior floor")):
            bpy.data.objects.remove(obj)
    before = set(bpy.data.objects)
    I.furnish(outside=False)
    for obj in set(bpy.data.objects) - before:
        obj.location.z += lift
    # The lights themselves stay out of sight: from inside, and through the
    # glass, only what they light should show (the panels hid the wall logo).
    for obj in bpy.data.objects:
        if obj.type == "LIGHT":
            obj.visible_camera = False
            obj.visible_transmission = False
    bpy.ops.mesh.primitive_cube_add(size=1)
    cutter = bpy.context.active_object
    cutter.name = "Showroom cutter"
    cutter.scale = (I.RIGHT - I.LEFT, I.BACK - I.FRONT + 0.02, I.CEILING + 0.1)
    cutter.location = (0, (I.FRONT + I.BACK) / 2 + 0.01, lift + I.CEILING / 2)
    bpy.ops.object.transform_apply(scale=True)
    main_block = bpy.data.objects["Main"]
    modifier = main_block.modifiers.new("Showroom", "BOOLEAN")
    modifier.operation = "DIFFERENCE"
    modifier.object = cutter
    modifier.solver = "EXACT"
    cutter.hide_render = cutter.hide_viewport = True


# The walk in, as one take: [frames, from y, to y]. It starts on the front
# still and ends exactly where the browser walk-through starts (walk.ts,
# START), with the same lens, so one hands over to the other unseen.
ENTER = {"frames": 156, "from": (-16.5, 1.6, 24.0, 0.04), "to": (3.0, 1.85, 16.85, 0.0), "doors": (70, 112)}
if PORTRAIT:
    # Ends at 74 degrees top to bottom, the walk-through's view on a phone.
    ENTER["from"], ENTER["to"] = (-16.5, 1.6, 24.0, 0.12), (3.0, 1.85, 42.7, 0.0)


def enter_frame(frame):
    """Sets the camera and the doors for one frame of the walk in."""
    def smooth(t):
        t = min(1.0, max(0.0, t))
        return t * t * t * (t * (t * 6 - 15) + 10)

    def walk(t, ramp_in=0.28, ramp_out=0.36):
        # Picks up speed, walks steadily, then comes to rest.
        top = 1 / (1 - ramp_in / 2 - ramp_out / 2)
        if t < ramp_in:
            return top * t * t / (2 * ramp_in)
        if t > 1 - ramp_out:
            return 1 - top * (1 - t) ** 2 / (2 * ramp_out)
        return top * (t - ramp_in / 2)

    scene = bpy.context.scene
    (y0, z0, lens0, shift0), (y1, z1, lens1, shift1) = ENTER["from"], ENTER["to"]
    y = y0 + (y1 - y0) * walk((frame - 1) / (ENTER["frames"] - 1))
    cam = bpy.data.objects.get("Enter")
    if cam is None:
        data = bpy.data.cameras.new("Enter")
        data.clip_start, data.clip_end = 0.05, 400
        portrait_frame(data)
        cam = bpy.data.objects.new("Enter", data)
        bpy.context.collection.objects.link(cam)
    scene.camera = cam
    near = smooth((y + 11) / 13.5)                  # eased over the last of the path and the doorway
    cam.location = (0, y, z0 + (z1 - z0) * smooth((y + 4) / 6))
    cam.rotation_euler = (math.radians(90 + 0.573 * near), 0, 0)
    cam.data.lens = lens0 + (lens1 - lens0) * near
    cam.data.shift_y = shift0 + (shift1 - shift0) * near
    # The eye settles to the light inside, as the walk-through is exposed.
    scene.view_settings.exposure = -1.2 + 0.2 * smooth((y + 1) / 5)
    start, stop = ENTER["doors"]
    swing_doors(smooth((frame - start) / (stop - start)))


def render_checked(path):
    """Renders the current frame to path, and again if the GPU dropped a
    material: now and then the plaster came out pure black for many frames in
    a row. Daylight views have next to no pure black of their own."""
    scene = bpy.context.scene
    for _ in range(4):
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(path)
        pixels = np.empty(len(image.pixels), dtype=np.float32)
        image.pixels.foreach_get(pixels)
        bpy.data.images.remove(image)
        black = float((pixels.reshape(-1, 4)[:, :3].max(axis=1) < 0.012).mean())
        if black < 0.04:
            return
        print("black frame", path, round(black, 3), "- again")
        os.remove(path)
        # Start the next try from scratch rather than from kept GPU data.
        scene.render.use_persistent_data = False
        bpy.ops.render.render(write_still=False)
        scene.render.use_persistent_data = True
    raise SystemExit("could not render " + path)


def outside_ground():
    """What lies outside the glass, for the walk-through: the marble path and
    terrace, the lawn and a stretch of road, rendered straight down in the same
    daylight as the front still. The browser lays them flat and grows grass
    on top (outside.ts). Saved to media/outside."""
    scene = bpy.context.scene
    tarmac = photoreal.concrete("Asphalt", (0.085, 0.085, 0.09))
    paint = material("Road paint", (0.62, 0.6, 0.55), 0.8)
    kerb = photoreal.concrete("Kerb", (0.42, 0.41, 0.39))
    box("Road", (40, 7.6, 0.06), (6, -24.4, 0.0), tarmac)
    for y in (-20.5, -28.3):
        for k in range(-8, 20):
            box("Road kerb", (0.985, 0.2, 0.2), (k + 0.5, y, 0.02), kerb)
    for y in (-20.95, -27.85):
        box("Road line", (40, 0.12, 0.01), (6, y, 0.031), paint)
    for k in range(-3, 6):
        box("Road line", (3, 0.12, 0.01), (k * 6 + 1.5, -24.4, 0.031), paint)
    keep = ("Main", "Upper wall", "Left pier", "Centre pillar", "Right wall", "Soffit", "Terrace", "Pad", "Pool",
            "Lawn", "Joint grass", "Fields", "Road", "Sun")
    for obj in scene.objects:
        if not obj.name.startswith(keep):
            obj.hide_render = True
    data = bpy.data.cameras.new("Down")
    data.type = "ORTHO"
    data.clip_start, data.clip_end = 47.0, 60       # cut away everything above 3 m
    cam = bpy.data.objects.new("Down", data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    out = os.path.join(ROOT, "media", "outside")
    os.makedirs(out, exist_ok=True)
    scene.render.resolution_percentage = int(arg("--percent", "100"))
    scene.render.image_settings.file_format = "PNG"
    for name, (x0, x1, y0, y1, ppm) in {
        "path": (-2.75, 2.75, -20.3, -2.6, 190), "terrace": (-11.6, 11.6, -2.7, 2.0, 150),
        "lawn": (-17, -7, -18, -8, 160), "pool": (7.6, 17.1, -7.95, -1.4, 80), "road": (0, 12, -28.6, -20.2, 130),
    }.items():
        w, h = x1 - x0, y1 - y0
        cam.location = ((x0 + x1) / 2, (y0 + y1) / 2, 50)
        data.ortho_scale = max(w, h)
        scene.render.resolution_x, scene.render.resolution_y = round(w * ppm), round(h * ppm)
        scene.render.filepath = os.path.join(out, f"{name}.png")
        bpy.ops.render.render(write_still=True)
        print("wrote", scene.render.filepath)


def outside_panorama():
    """A 360 from just outside the doors at eye height, for the walk-through:
    what visitors see through the glass. Saved to public/showroom/walk."""
    scene = bpy.context.scene
    data = bpy.data.cameras.new("Outside")
    data.type = "PANO"
    data.panorama_type = "EQUIRECTANGULAR"
    cam = bpy.data.objects.new("Outside", data)
    cam.location = (0, 1.7, 1.85)
    # Same heading as the room's own panorama (looking in, +y), so the
    # browser turns both the same way.
    cam.rotation_euler = (math.radians(90), 0, 0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = 4096, 2048
    scene.render.resolution_percentage = int(arg("--percent", "100"))
    scene.render.image_settings.file_format = "PNG"
    out = os.path.join(ROOT, "media", "exterior-concepts", "outside-pano.png")
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print("wrote", out)


def main():
    reset()
    mats = palette()
    shots = {"A": concept_a, "B": concept_b, "C": concept_c, "D": concept_d}[CONCEPT](mats)
    world(*shots["sky"])
    sun(shots["sun"][0], shots["sun"][1], shots["sun"][2],
        (1, 0.72, 0.5) if shots["sun"][0] < 8 else (1, 0.96, 0.9))
    scene = bpy.context.scene
    if "--interior" in args and CONCEPT == "D":
        with_interior()
    if "--ground" in args:
        outside_ground()
        return
    if "--enter" in args:
        # The walk in through the doors, frame by frame; frames already
        # rendered are kept, so a crashed run carries on where it stopped.
        out = os.path.join(ROOT, "media", "exterior-camera", arg("--out", "pathenter" + ("-portrait" if PORTRAIT else "")))
        os.makedirs(out, exist_ok=True)
        scene.render.resolution_percentage = int(arg("--percent", "60"))
        scene.render.image_settings.file_format = "PNG"
        frames = [int(f) for f in arg("--frames", "").split(",") if f] or range(1, ENTER["frames"] + 1)
        for frame in frames:
            path = os.path.join(out, f"{frame:04d}.png")
            if os.path.exists(path):
                continue
            enter_frame(frame)
            render_checked(path)
        print("wrote", out)
        return
    if "--pano" in args:
        outside_panorama()
        return
    if "--stats" in args:
        depsgraph = bpy.context.evaluated_depsgraph_get()
        for obj in scene.objects:
            if obj.modifiers:
                print("stats", obj.name, len(obj.evaluated_get(depsgraph).data.vertices), "verts after cut")
        return
    if PATH:
        # A low-res preview of the camera move as a PNG sequence; ffmpeg
        # joins it into a video afterwards.
        animate(PATHS[PATH])
        scene.render.resolution_percentage = int(arg("--percent", "60"))
        scene.frame_step = int(arg("--step", "1"))
        out = os.path.join(ROOT, "media", "exterior-camera", f"path{PATH}" + ("-portrait" if PORTRAIT else ""))
        os.makedirs(out, exist_ok=True)
        scene.render.image_settings.file_format = "PNG"
        for frame in range(1, scene.frame_end + 1, scene.frame_step):
            path = os.path.join(out, f"{frame:04d}.png")
            if not os.path.exists(path):
                scene.frame_set(frame)
                render_checked(path)
        print("wrote", out)
        return
    os.makedirs(OUT, exist_ok=True)
    # Side-wall variants only change the lower walls, so they get a close-up of
    # the left side instead of the sign.
    renders = shots.get("renders", ("wide", "side") if VARIANT else ("wide", "sign"))
    suffix = ("-dusk" if DUSK else "") + ("-portrait" if PORTRAIT else "")
    # --shot NAME renders just one view; --percent scales the still for quick tests.
    if arg("--shot", ""):
        renders = [arg("--shot", "")]
    scene.render.resolution_percentage = int(arg("--percent", "100"))
    for shot in renders:
        loc, target, lens, *shift = shots[shot]
        scene.camera = camera(shot, loc, target, lens)
        if shift:
            scene.camera.data.shift_y = shift[0]
        real = "-real" if REAL else ""
        path = os.path.join(OUT, f"{CONCEPT}{VARIANT}{real}{suffix}-{shot}.png")
        if REAL and not DUSK:
            render_checked(path)
        else:
            scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
        print("wrote", scene.render.filepath)


# Run as a script by Blender; interior.py imports the helpers without building.
if __name__ == "__main__":
    main()
