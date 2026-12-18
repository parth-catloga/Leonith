"""Photoreal pieces for the showroom exterior renders (Cycles).

Imported by exterior_concepts.py when it runs with --real. Most of it is
procedural; the oak, grass and potted plants come from the user's own
asset files under media/assets. It provides Cycles render
settings, plaster, concrete, glass, water and foliage materials, a hair-particle
lawn, broad-leaved plants, ornamental grasses, leafy trees and a rock.
"""

import math
import os

import bpy
import numpy as np


# --- Render ------------------------------------------------------------------


def setup_cycles(scene, samples):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        for device in prefs.devices:
            device.use = True
        scene.cycles.device = "GPU"
        print("cycles devices", [(d.name, d.type, d.use) for d in prefs.devices])
    except TypeError:
        scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.transparent_max_bounces = 12
    # Thin glass panes: let light through for the room behind and for shadows.
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.render.use_persistent_data = True


# --- Node helpers -------------------------------------------------------------


def _new_material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    return mat, mat.node_tree.nodes, mat.node_tree.links, mat.node_tree.nodes["Principled BSDF"]


def _sock(node, name, out=False):
    """The live socket called name. Mix nodes carry float, vector and colour
    sockets under the same names and only the ones for the node's data type
    are enabled; plain indexing by name returns the first, the float one."""
    return next(x for x in (node.outputs if out else node.inputs) if x.name == name and x.enabled)


def _noise(nodes, links, coord, scale, detail=4.0, roughness=0.5):
    tex = nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = scale
    tex.inputs["Detail"].default_value = detail
    tex.inputs["Roughness"].default_value = roughness
    links.new(coord, tex.inputs["Vector"])
    return tex


def _ramp(nodes, links, fac, stops):
    ramp = nodes.new("ShaderNodeValToRGB")
    elements = ramp.color_ramp.elements
    for i, (pos, color) in enumerate(stops):
        if i < len(elements):
            elements[i].position = pos
        else:
            elements.new(pos)
        elements[i].color = (*color, 1)
    links.new(fac, ramp.inputs["Fac"])
    return ramp


def _bump(nodes, links, height, strength, distance=0.02):
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    links.new(height, bump.inputs["Height"])
    return bump


# --- Materials ----------------------------------------------------------------


def plaster(name="Real plaster", light=(0.62, 0.5, 0.36), dark=(0.53, 0.41, 0.28)):
    """Hand-applied lime render with a rough, natural finish: patchy tone,
    darker weathering low on the wall, a sandy aggregate grain and broad
    trowel marks you can feel in the light. Colour stays the warm cream."""
    mat, nodes, links, bsdf = _new_material(name)
    coord = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    clouds = _noise(nodes, links, coord, 0.35, 6, 0.6)
    tone = _ramp(nodes, links, clouds.outputs["Fac"], [(0.35, dark), (0.7, light)])
    # Small mottling inside the broad clouds.
    mottle = _noise(nodes, links, coord, 6.0, 8, 0.7)
    deep = tuple(c * 0.9 for c in dark)
    spots = _ramp(nodes, links, mottle.outputs["Fac"], [(0.4, deep), (0.62, light)])
    col = nodes.new("ShaderNodeMix")
    col.data_type = "RGBA"
    col.blend_type = "MULTIPLY"
    col.inputs["Factor"].default_value = 0.5
    links.new(tone.outputs["Color"], _sock(col, "A"))
    links.new(spots.outputs["Color"], _sock(col, "B"))
    lift = nodes.new("ShaderNodeBrightContrast")
    lift.inputs["Bright"].default_value = 0.0
    lift.inputs["Contrast"].default_value = 0.0
    links.new(_sock(col, "Result", out=True), lift.inputs["Color"])
    # Bring the multiply back up to the same overall cream.
    gain = nodes.new("ShaderNodeMix")
    gain.data_type = "RGBA"
    gain.blend_type = "DIVIDE"
    gain.inputs["Factor"].default_value = 1.0
    links.new(lift.outputs["Color"], _sock(gain, "A"))
    _sock(gain, "B").default_value = (0.82, 0.82, 0.82, 1)
    links.new(_sock(gain, "Result", out=True), bsdf.inputs["Base Color"])
    # Relief: sand grains, trowel swirls and a few broad undulations.
    sand = nodes.new("ShaderNodeTexVoronoi")
    sand.inputs["Scale"].default_value = 140
    links.new(coord, sand.inputs["Vector"])
    trowel = _noise(nodes, links, coord, 2.2, 5, 0.6)
    trowel.inputs["Distortion"].default_value = 1.5
    grain = _noise(nodes, links, coord, 60, 14, 0.8)
    h1 = nodes.new("ShaderNodeMath")
    h1.operation = "MULTIPLY_ADD"
    h1.inputs[1].default_value = 0.6
    links.new(trowel.outputs["Fac"], h1.inputs[0])
    links.new(grain.outputs["Fac"], h1.inputs[2])
    h2 = nodes.new("ShaderNodeMath")
    h2.operation = "MULTIPLY_ADD"
    h2.inputs[1].default_value = 0.5
    links.new(sand.outputs["Distance"], h2.inputs[0])
    links.new(h1.outputs["Value"], h2.inputs[2])
    bump = _bump(nodes, links, h2.outputs["Value"], 0.85, 0.015)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    rough = _ramp(nodes, links, mottle.outputs["Fac"], [(0.3, (0.86, 0.86, 0.86)), (0.7, (0.97, 0.97, 0.97))])
    links.new(rough.outputs["Color"], bsdf.inputs["Roughness"])
    return mat


def marble(name="Cream marble", base=(0.6, 0.47, 0.31), vein=(0.42, 0.31, 0.2)):
    """Honed cream marble for the paving: an off-white ground with soft
    clouds, fine wandering veins and tiny fossil specks. Each slab is
    shifted by its own random offset, so no two slabs match."""
    mat, nodes, links, bsdf = _new_material(name)
    coord = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    info = nodes.new("ShaderNodeObjectInfo")
    shift = nodes.new("ShaderNodeVectorMath")
    shift.operation = "MULTIPLY_ADD"
    shift.inputs[1].default_value = (0.0, 0.0, 0.0)
    rnd = nodes.new("ShaderNodeCombineXYZ")
    mul = nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 97.0
    links.new(info.outputs["Random"], mul.inputs[0])
    for k in ("X", "Y", "Z"):
        links.new(mul.outputs[0], rnd.inputs[k])
    add = nodes.new("ShaderNodeVectorMath")
    add.operation = "ADD"
    links.new(coord, add.inputs[0])
    links.new(rnd.outputs[0], add.inputs[1])
    p = add.outputs[0]
    # Stretch along one axis so the veins run in a direction, as in a cut block.
    squash = nodes.new("ShaderNodeVectorMath")
    squash.operation = "MULTIPLY"
    squash.inputs[1].default_value = (0.55, 1.0, 1.0)
    links.new(p, squash.inputs[0])
    clouds = _noise(nodes, links, p, 0.9, 6, 0.55)
    light = tuple(min(1.0, c * 1.08) for c in base)
    shade = tuple(c * 0.9 for c in base)
    ground = _ramp(nodes, links, clouds.outputs["Fac"], [(0.32, shade), (0.7, light)])
    veinsrc = _noise(nodes, links, squash.outputs[0], 1.6, 10, 0.62)
    veinsrc.inputs["Distortion"].default_value = 2.2
    veins = _ramp(nodes, links, veinsrc.outputs["Fac"],
                  [(0.485, (1, 1, 1)), (0.5, (0, 0, 0)), (0.515, (1, 1, 1))])
    vmix = nodes.new("ShaderNodeMix")
    vmix.data_type = "RGBA"
    links.new(veins.outputs["Color"], vmix.inputs["Factor"])
    _sock(vmix, "A").default_value = (*vein, 1)
    links.new(ground.outputs["Color"], _sock(vmix, "B"))
    # A second, fainter set of hairline veins.
    fine = _noise(nodes, links, squash.outputs[0], 4.5, 8, 0.6)
    fine.inputs["Distortion"].default_value = 1.4
    hair = _ramp(nodes, links, fine.outputs["Fac"],
                 [(0.494, (1, 1, 1)), (0.5, (0.55, 0.55, 0.55)), (0.506, (1, 1, 1))])
    hmix = nodes.new("ShaderNodeMix")
    hmix.data_type = "RGBA"
    hmix.blend_type = "MULTIPLY"
    hmix.inputs["Factor"].default_value = 1.0
    links.new(_sock(vmix, "Result", out=True), _sock(hmix, "A"))
    links.new(hair.outputs["Color"], _sock(hmix, "B"))
    specks = nodes.new("ShaderNodeTexVoronoi")
    specks.inputs["Scale"].default_value = 70
    links.new(p, specks.inputs["Vector"])
    dots = _ramp(nodes, links, specks.outputs["Distance"], [(0.0, (0.88, 0.84, 0.76)), (0.05, (1, 1, 1))])
    smix = nodes.new("ShaderNodeMix")
    smix.data_type = "RGBA"
    smix.blend_type = "MULTIPLY"
    smix.inputs["Factor"].default_value = 1.0
    links.new(_sock(hmix, "Result", out=True), _sock(smix, "A"))
    links.new(dots.outputs["Color"], _sock(smix, "B"))
    links.new(_sock(smix, "Result", out=True), bsdf.inputs["Base Color"])
    # Honed, not polished: matte enough that the blue sky does not grey it.
    rough = _ramp(nodes, links, clouds.outputs["Fac"], [(0.3, (0.62, 0.62, 0.62)), (0.8, (0.74, 0.74, 0.74))])
    links.new(rough.outputs["Color"], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.3
    tex = _noise(nodes, links, p, 90, 8, 0.6)
    bump = _bump(nodes, links, tex.outputs["Fac"], 0.05, 0.003)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def concrete(name="Real concrete", base=(0.5, 0.49, 0.47)):
    """Smooth cast concrete: faint blotches, tiny pores, slightly worn."""
    mat, nodes, links, bsdf = _new_material(name)
    coord = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    blotch = _noise(nodes, links, coord, 0.8, 8, 0.65)
    darker = tuple(c * 0.82 for c in base)
    tone = _ramp(nodes, links, blotch.outputs["Fac"], [(0.3, darker), (0.72, base)])
    pores = nodes.new("ShaderNodeTexVoronoi")
    pores.inputs["Scale"].default_value = 260
    links.new(coord, pores.inputs["Vector"])
    pit = _ramp(nodes, links, pores.outputs["Distance"], [(0.0, (0.0, 0.0, 0.0)), (0.12, (1, 1, 1))])
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.25
    links.new(tone.outputs["Color"], _sock(mix, "A"))
    links.new(pit.outputs["Color"], _sock(mix, "B"))
    links.new(_sock(mix, "Result", out=True), bsdf.inputs["Base Color"])
    fine = _noise(nodes, links, coord, 120, 10, 0.6)
    bump = _bump(nodes, links, fine.outputs["Fac"], 0.12, 0.005)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    rough = _ramp(nodes, links, blotch.outputs["Fac"], [(0.3, (0.62, 0.62, 0.62)), (0.8, (0.82, 0.82, 0.82))])
    links.new(rough.outputs["Color"], bsdf.inputs["Roughness"])
    return mat


def glass(name="Real glass"):
    mat, nodes, links, bsdf = _new_material(name)
    bsdf.inputs["Base Color"].default_value = (0.96, 0.98, 0.98, 1)
    bsdf.inputs["Roughness"].default_value = 0.0
    bsdf.inputs["Transmission Weight"].default_value = 1.0
    bsdf.inputs["IOR"].default_value = 1.5
    return mat


def water(name="Real water"):
    mat, nodes, links, bsdf = _new_material(name)
    coord = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    bsdf.inputs["Base Color"].default_value = (0.008, 0.028, 0.03, 1)
    bsdf.inputs["Roughness"].default_value = 0.02
    bsdf.inputs["Coat Weight"].default_value = 1.0
    ripple = _noise(nodes, links, coord, 2.5, 3, 0.5)
    bump = _bump(nodes, links, ripple.outputs["Fac"], 0.06, 0.05)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def foliage(name, dark, light, translucency=0.3, rough=0.45):
    """Leaves: colour varies per object and across the leaf, light shows through."""
    mat, nodes, links, bsdf = _new_material(name)
    info = nodes.new("ShaderNodeObjectInfo")
    coord = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    spot = _noise(nodes, links, coord, 6, 4, 0.5)
    vary = nodes.new("ShaderNodeMath")
    vary.operation = "MULTIPLY_ADD"
    vary.inputs[1].default_value = 0.5
    links.new(info.outputs["Random"], vary.inputs[0])
    links.new(spot.outputs["Fac"], vary.inputs[2])
    tone = _ramp(nodes, links, vary.outputs["Value"], [(0.35, dark), (0.95, light)])
    links.new(tone.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    translucent = nodes.new("ShaderNodeBsdfTranslucent")
    links.new(tone.outputs["Color"], translucent.inputs["Color"])
    mix = nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = translucency
    out = nodes["Material Output"]
    links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    links.new(translucent.outputs["BSDF"], mix.inputs[2])
    links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def strand(name, dark, light):
    """Hair strands (lawn, grasses): each blade a slightly different shade."""
    mat, nodes, links, bsdf = _new_material(name)
    info = nodes.new("ShaderNodeHairInfo")
    tone = _ramp(nodes, links, info.outputs["Random"], [(0.0, dark), (1.0, light)])
    # Darker at the root, where blades shade each other.
    root = _ramp(nodes, links, info.outputs["Intercept"], [(0.0, (0.35, 0.35, 0.35)), (0.6, (1, 1, 1))])
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    links.new(tone.outputs["Color"], _sock(mix, "A"))
    links.new(root.outputs["Color"], _sock(mix, "B"))
    links.new(_sock(mix, "Result", out=True), bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.55
    return mat


def bark(name="Bark"):
    mat, nodes, links, bsdf = _new_material(name)
    coord = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    grain = _noise(nodes, links, coord, 18, 8, 0.6)
    tone = _ramp(nodes, links, grain.outputs["Fac"], [(0.3, (0.05, 0.04, 0.03)), (0.7, (0.16, 0.13, 0.1))])
    links.new(tone.outputs["Color"], bsdf.inputs["Base Color"])
    bump = _bump(nodes, links, grain.outputs["Fac"], 0.5, 0.02)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.85
    return mat


def stone(name="Rock"):
    mat, nodes, links, bsdf = _new_material(name)
    coord = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    grain = _noise(nodes, links, coord, 3, 10, 0.65)
    tone = _ramp(nodes, links, grain.outputs["Fac"], [(0.3, (0.22, 0.21, 0.19)), (0.75, (0.45, 0.43, 0.4))])
    links.new(tone.outputs["Color"], bsdf.inputs["Base Color"])
    bump = _bump(nodes, links, grain.outputs["Fac"], 0.6, 0.05)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.8
    return mat


# --- Mesh helpers ---------------------------------------------------------------


def _mesh_object(name, verts, faces, mat, smooth=True):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = smooth
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def _hair(obj, name, count, length, mat, children=0, clump=0.0, rough=0.0, radius=(0.002, 0.0002),
          brownian=0.0, density_group=None):
    modifier = obj.modifiers.new(name, "PARTICLE_SYSTEM")
    ps = modifier.particle_system.settings
    ps.name = name
    ps.type = "HAIR"
    ps.count = count
    ps.hair_length = length
    ps.use_advanced_hair = True
    ps.emit_from = "FACE"
    ps.use_even_distribution = True
    ps.use_rotations = True
    # With advanced hair on, a strand's length comes from its emission speed,
    # so the normal speed is the length and the random part tilts the blades.
    ps.normal_factor = length
    ps.factor_random = length * 0.35
    ps.brownian_factor = brownian
    ps.length_random = 0.45
    ps.root_radius, ps.tip_radius = radius
    ps.radius_scale = 1.0
    ps.use_close_tip = True
    ps.render_step = 4
    ps.display_step = 2
    obj.data.materials.append(mat)
    ps.material = len(obj.data.materials)
    if children:
        ps.child_type = "INTERPOLATED"
        ps.child_percent = 2
        ps.rendered_child_count = children
        ps.child_radius = 0.2
        ps.clump_factor = clump
        ps.roughness_1 = rough
        ps.roughness_1_size = 0.5
        ps.roughness_endpoint = rough * 0.5
    if density_group:
        modifier.particle_system.vertex_group_density = density_group
    return ps


# --- Vegetation -----------------------------------------------------------------


def lawn(x0, x1, y0, y1, keep, mat_dark=(0.03, 0.07, 0.015), mat_light=(0.09, 0.16, 0.04), per_m2=1800,
         cell=0.5, z=0.0, name="Lawn"):
    """A grid with hair grass wherever keep(x, y) is true; the soil under it is
    a matching dark green so thin patches do not show the ground."""
    nx, ny = int((x1 - x0) / cell) + 1, int((y1 - y0) / cell) + 1
    xs, ys = np.linspace(x0, x1, nx), np.linspace(y0, y1, ny)
    verts = [(x, y, z) for y in ys for x in xs]
    faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i)
             for j in range(ny - 1) for i in range(nx - 1)]
    soil = foliage(f"{name} soil", (0.02, 0.04, 0.012), (0.04, 0.07, 0.02), 0.0, 0.95)
    obj = _mesh_object(name, verts, faces, soil, smooth=False)
    group = obj.vertex_groups.new(name="grass")
    for k, (x, y, _) in enumerate(verts):
        group.add([k], 1.0 if keep(x, y) else 0.0, "REPLACE")
    area = (x1 - x0) * (y1 - y0)
    parents = int(area * per_m2 / 14)
    if per_m2:
        blade = strand(f"{name} blades", mat_dark, mat_light)
        _hair(obj, f"{name} hair", parents, 0.07, blade, children=14, clump=0.0, rough=0.012,
              radius=(0.0018, 0.0002), brownian=0.01, density_group="grass")
    return obj


def ornamental_grass(loc, height=0.9, seed=0, color=((0.32, 0.29, 0.16), (0.55, 0.5, 0.3))):
    """A fountain of fine straw-green grass, like the reference's feather grass."""
    x, y, z = loc
    bpy.ops.mesh.primitive_circle_add(vertices=12, radius=0.18, fill_type="NGON", location=(x, y, z + 0.01))
    base = bpy.context.active_object
    base.name = "Grass clump"
    mat = strand(f"Feather grass {seed}", *color)
    hidden = foliage("Clump base", (0.05, 0.05, 0.03), (0.05, 0.05, 0.03), 0.0, 0.9)
    base.data.materials.append(hidden)
    ps = _hair(base, "Feather grass", 160, height, mat, children=30, clump=-0.3, rough=0.05,
               radius=(0.003, 0.0003), brownian=0.0)
    ps.factor_random = height * 0.45
    ps.child_radius = 0.35
    ps.kink = "NO"
    # Arch the blades outwards and down like a fountain.
    ps.effector_weights.gravity = 1.0
    ps.use_hair_bspline = True
    ps.bending_random = 0.4 if hasattr(ps, "bending_random") else 0.0
    return base


def _leaf_mesh(length, width, droop, fold, segments=14):
    """One strap leaf along +x from the origin: tapered both ends, folded at
    the midrib and drooping towards the tip."""
    verts, faces = [], []
    for i in range(segments + 1):
        t = i / segments
        half = width * 0.5 * math.sin(math.pi * min(1.0, t * 1.05)) ** 0.7
        x = length * t
        z = -droop * t * t
        for side in (-1, 0, 1):
            verts.append((x, side * half, z + (fold * half if side == 0 else 0.0)))
    for i in range(segments):
        a = i * 3
        faces += [(a, a + 1, a + 4, a + 3), (a + 1, a + 2, a + 5, a + 4)]
    return verts, faces


def broadleaf_plant(loc, size=1.2, leaves=9, seed=0, mat=None):
    """Banana / bird-of-paradise style plant: long stems carrying broad,
    drooping, split-edged leaves that fan out from the base."""
    x, y, z = loc
    rng = np.random.default_rng(seed)
    mat = mat or foliage("Broad leaves", (0.025, 0.07, 0.02), (0.09, 0.2, 0.05), 0.3)
    stem_mat = foliage("Leaf stems", (0.05, 0.1, 0.03), (0.08, 0.14, 0.04), 0.1, 0.6)
    verts, faces, stem_verts, stem_faces = [], [], [], []
    for i in range(leaves):
        yaw = i / leaves * 2 * math.pi + rng.uniform(-0.3, 0.3)
        lift = math.radians(rng.uniform(50, 78))  # stem angle from horizontal
        stem = size * rng.uniform(0.45, 0.8)
        blade = size * rng.uniform(0.6, 0.95)
        width = blade * rng.uniform(0.24, 0.32)
        # Stem from the base up to where the blade starts.
        sx, sz = math.cos(lift) * stem, math.sin(lift) * stem
        c, s = math.cos(yaw), math.sin(yaw)
        b = len(stem_verts)
        r = 0.018 * size
        for t, (px, pz) in enumerate(((0, 0), (sx, sz))):
            for a in range(6):
                ang = a / 6 * 2 * math.pi
                ox, oy = math.cos(ang) * r * (1 - 0.4 * t), math.sin(ang) * r * (1 - 0.4 * t)
                stem_verts.append((x + c * (px + ox) - s * oy, y + s * (px + ox) + c * oy, z + pz))
        stem_faces += [(b + a, b + (a + 1) % 6, b + 6 + (a + 1) % 6, b + 6 + a) for a in range(6)]
        # Blade, tilted up from the stem tip and drooping.
        lv, lf = _leaf_mesh(blade, width, droop=blade * rng.uniform(0.35, 0.7), fold=0.25)
        pitch = lift * rng.uniform(0.3, 0.6)
        roll = rng.uniform(-0.5, 0.5)
        cp, sp = math.cos(pitch), math.sin(pitch)
        cr, sr = math.cos(roll), math.sin(roll)
        base = len(verts)
        for vx, vy, vz in lv:
            vy, vz = vy * cr - vz * sr, vy * sr + vz * cr
            vx, vz = vx * cp - vz * sp, vx * sp + vz * cp
            verts.append((x + c * (sx + vx) - s * vy, y + s * (sx + vx) + c * vy, z + sz + vz))
        faces += [tuple(base + k for k in f) for f in lf]
    _mesh_object("Plant stems", stem_verts, stem_faces, stem_mat)
    plant = _mesh_object("Broadleaf plant", verts, faces, mat)
    solid = plant.modifiers.new("Thickness", "SOLIDIFY")
    solid.thickness = 0.004
    return plant


def leafy_tree(loc, height=7.0, spread=3.0, seed=0, leaf_count=9000, leaf_size=0.12,
               leaf_mat=None, trunk_mat=None):
    """A light, open tree: a leaning trunk that forks into branches, each
    ending in a loose cloud of small leaves (instanced, so it stays cheap)."""
    x, y, z = loc
    rng = np.random.default_rng(seed)
    trunk_mat = trunk_mat or bark()
    leaf_mat = leaf_mat or foliage("Tree leaves", (0.03, 0.075, 0.02), (0.1, 0.19, 0.05), 0.35)
    verts, faces, ends = [], [], []

    def limb(p0, p1, r0, r1):
        base = len(verts)
        d = np.subtract(p1, p0)
        d = d / (np.linalg.norm(d) + 1e-9)
        u = np.cross(d, (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0))
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        for p, r in ((p0, r0), (p1, r1)):
            for a in range(8):
                ang = a / 8 * 2 * math.pi
                verts.append(tuple(np.add(p, r * (math.cos(ang) * u + math.sin(ang) * v))))
        faces.extend((base + a, base + (a + 1) % 8, base + 8 + (a + 1) % 8, base + 8 + a) for a in range(8))

    def grow(p, direction, length, radius, depth):
        direction = direction / np.linalg.norm(direction)
        end = tuple(np.add(p, direction * length))
        limb(p, end, radius, radius * 0.7)
        if depth == 0:
            ends.append(end)
            return
        for _ in range(2 if depth > 1 else 3):
            turn = rng.normal(0, 0.55, 3)
            turn[2] = abs(turn[2]) * 0.6 + 0.35
            grow(end, direction * 0.6 + turn, length * rng.uniform(0.6, 0.75), radius * 0.62, depth - 1)

    lean = np.array([rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), 1.0])
    grow((x, y, z), lean, height * 0.42, height * 0.022, 3)
    _mesh_object("Tree wood", verts, faces, trunk_mat)

    # Leaf clouds round the branch tips, built as real geometry: each leaf a
    # small pointed oval, scattered through a flattened ball, facing anywhere.
    per_cloud = int(leaf_count / len(ends))
    shape = [(0.0, 0.0)] + [(t, 0.32 * math.sin(math.pi * t)) for t in np.linspace(0.15, 0.85, 4)] + [(1.0, 0.0)] + \
            [(t, -0.32 * math.sin(math.pi * t)) for t in np.linspace(0.85, 0.15, 4)]
    n = len(shape)
    shape = np.array([(px, py, 0.0) for px, py in shape])
    leaf_verts, leaf_faces = [], []
    for end in ends:
        r = spread * rng.uniform(0.35, 0.55)
        centre = np.array([end[0], end[1], end[2] + r * 0.3])
        pts = rng.normal(0, 1, (per_cloud, 3))
        pts /= np.linalg.norm(pts, axis=1, keepdims=True)
        pts *= (rng.uniform(0, 1, (per_cloud, 1)) ** 0.35) * r
        pts[:, 2] *= 0.75
        for p in pts:
            size = leaf_size * rng.uniform(0.6, 1.3)
            a, b, c = rng.uniform(0, 2 * math.pi, 3)
            ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
            rot = np.array([[ca * cb, ca * sb * sc - sa * cc, ca * sb * cc + sa * sc],
                            [sa * cb, sa * sb * sc + ca * cc, sa * sb * cc - ca * sc],
                            [-sb, cb * sc, cb * cc]])
            base = len(leaf_verts)
            leaf_verts.extend(map(tuple, centre + p + (shape * size) @ rot.T))
            leaf_faces.append(tuple(range(base, base + n)))
    leaves = _mesh_object("Tree leaves", leaf_verts, leaf_faces, leaf_mat, smooth=False)
    return leaves


_leaf_cards = {}


def _leaf_card(size, mat):
    """A small leaf shape (pointed oval) used as the instance for tree leaves."""
    key = (round(size, 3), mat.name)
    if key in _leaf_cards:
        return _leaf_cards[key]
    pts = 8
    verts = [(0.0, 0.0, 0.0)]
    for i in range(pts + 1):
        t = i / pts
        verts.append((size * t, size * 0.32 * math.sin(math.pi * t), 0.0))
    for i in range(pts - 1, 0, -1):
        t = i / pts
        verts.append((size * t, -size * 0.32 * math.sin(math.pi * t), 0.0))
    faces = [(0, i, i + 1) for i in range(1, len(verts) - 1)] + [(0, len(verts) - 1, 1)]
    leaf = _mesh_object("Leaf card", verts, faces, mat, smooth=False)
    # Parked far below the ground: hiding it would hide its instances too.
    leaf.location = (0, 0, -100)
    _leaf_cards[key] = leaf
    return leaf


def rock(loc, size=0.8, seed=0):
    x, y, z = loc
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=size, location=(x, y, z + size * 0.25))
    obj = bpy.context.active_object
    obj.name = "Rock"
    obj.scale = (1.3, 0.9, 0.55)
    tex = bpy.data.textures.new(f"Rock shape {seed}", "CLOUDS")
    tex.noise_scale = 0.6
    disp = obj.modifiers.new("Shape", "DISPLACE")
    disp.texture = tex
    disp.strength = size * 0.35
    obj.data.materials.append(stone())
    bpy.ops.object.shade_smooth()
    return obj


# --- Bought assets ----------------------------------------------------------------

_oak = None


def oak(loc, height=8.0, turn=0.0, path=None):
    """The user's oak tree (media/assets/OAK+tree.blend): trunk and two leaf
    meshes with packed textures. Loaded once into a collection that is not
    in the scene, moved so its trunk base sits on the origin, then placed as
    collection instances, so extra copies cost nothing."""
    global _oak
    if _oak is None:
        from mathutils import Vector
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = [n for n in src.objects if not n.lower().startswith("light")]
        _oak = bpy.data.collections.new("Oak")
        for obj in dst.objects:
            _oak.objects.link(obj)
        # The trunk's base: centre of the bark's footprint, at its lowest point.
        # matrix_basis, not matrix_world: these objects are outside the view
        # layer, so their world matrices are never evaluated.
        bark = next(o for o in dst.objects if "bark" in o.name.lower())
        corners = [bark.matrix_basis @ Vector(c) for c in bark.bound_box]
        cx = sum(c.x for c in corners) / 8
        cy = sum(c.y for c in corners) / 8
        cz = min(c.z for c in corners)
        top = max((o.matrix_basis @ Vector(c)).z for o in dst.objects for c in o.bound_box)
        for obj in dst.objects:
            obj.location.x -= cx
            obj.location.y -= cy
            obj.location.z -= cz
        _oak["height"] = top - cz
    holder = bpy.data.objects.new("Oak tree", None)
    holder.instance_type = "COLLECTION"
    holder.instance_collection = _oak
    holder.location = loc
    holder.rotation_euler.z = turn
    holder.scale = (height / _oak["height"],) * 3
    bpy.context.collection.objects.link(holder)
    return holder


def _load_collection(name, path, pick):
    """Append the objects pick() accepts from a .blend into a new collection
    that is not in the scene (it only feeds instances)."""
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if pick(n)]
    coll = bpy.data.collections.new(name)
    for obj in dst.objects:
        coll.objects.link(obj)
    return coll, list(dst.objects)


def _base_offset(objs, ref=None):
    """Footprint centre of ref (or all objs) and the lowest point of all objs,
    from the objects' own transforms (they are outside the view layer)."""
    from mathutils import Vector
    pts = [o.matrix_basis @ Vector(c) for o in (ref or objs) for c in o.bound_box]
    low = min((o.matrix_basis @ Vector(c)).z for o in objs for c in o.bound_box)
    top = max((o.matrix_basis @ Vector(c)).z for o in objs for c in o.bound_box)
    cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2
    cy = (min(p.y for p in pts) + max(p.y for p in pts)) / 2
    return cx, cy, low, top


_fine = None


def fine_grass(path, tex_dir):
    """The user's new grass (media/assets/Grass NEW.blend): one clump of
    twelve blade cards cut out by the erba PNGs in tex_dir, its base moved
    to the origin."""
    global _fine
    if _fine is None:
        _fine, objs = _load_collection("Fine grass", path, lambda n: n == "erba 1")
        for img in bpy.data.images:
            name = os.path.basename(img.filepath)
            if name.startswith("erba"):
                img.filepath = os.path.join(tex_dir, "erba png", name)
                img.reload()
        obj = objs[0]
        # The blade images are olive to straw; nudge them towards a fresh
        # lawn green without losing their own variation.
        for mat in obj.data.materials:
            nt = mat.node_tree
            img = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
            bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            hue = nt.nodes.new("ShaderNodeHueSaturation")
            hue.inputs["Hue"].default_value = 0.54
            hue.inputs["Saturation"].default_value = 1.25
            hue.inputs["Value"].default_value = 0.9
            nt.links.new(img.outputs["Color"], hue.inputs["Color"])
            nt.links.new(hue.outputs["Color"], bsdf.inputs["Base Color"])
        cx, cy, low, top = _base_offset([obj])
        obj.location.x -= cx
        obj.location.y -= cy
        obj.location.z -= low
        _fine["height"] = top - low
    return _fine


def lawn_ground(name, tex_dir, tile=1.5):
    """The Grass004 lawn photo-texture, for the soil under the blades, so
    the gaps between them read as more grass."""
    mat, nodes, links, bsdf = _new_material(name)
    coord = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1 / tile, 1 / tile, 1 / tile)
    links.new(coord, mapping.inputs["Vector"])
    img = nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(os.path.join(tex_dir, "Grass004_2K_Color.jpg"))
    links.new(mapping.outputs[0], img.inputs["Vector"])
    links.new(img.outputs["Color"], bsdf.inputs["Base Color"])
    nrm_img = nodes.new("ShaderNodeTexImage")
    nrm_img.image = bpy.data.images.load(os.path.join(tex_dir, "Grass004_2K_NormalGL.jpg"))
    nrm_img.image.colorspace_settings.name = "Non-Color"
    links.new(mapping.outputs[0], nrm_img.inputs["Vector"])
    nrm = nodes.new("ShaderNodeNormalMap")
    links.new(nrm_img.outputs["Color"], nrm.inputs["Color"])
    links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.9
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    return mat


def scatter_grass(name, points, height, coll, jitter=0.3):
    """Grass clumps from coll instanced on every point: each picks one of
    the clumps at random, turns at random and varies in size by +/- jitter."""
    obj = _mesh_object(name, [tuple(p) for p in points], [], None, smooth=False)
    ng = bpy.data.node_groups.new(f"{name} scatter", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n, l = ng.nodes, ng.links
    gin, gout = n.new("NodeGroupInput"), n.new("NodeGroupOutput")
    info = n.new("GeometryNodeCollectionInfo")
    info.inputs["Collection"].default_value = coll
    info.inputs["Separate Children"].default_value = True
    info.inputs["Reset Children"].default_value = True
    inst = n.new("GeometryNodeInstanceOnPoints")
    inst.inputs["Pick Instance"].default_value = True
    pick = n.new("FunctionNodeRandomValue")
    pick.data_type = "INT"
    pick.inputs["Min"].default_value = 0
    pick.inputs["Max"].default_value = len(coll.objects) - 1
    pick.inputs["Seed"].default_value = 3
    turn = n.new("FunctionNodeRandomValue")
    turn.data_type = "FLOAT_VECTOR"
    turn.inputs["Min"].default_value = (0, 0, 0)
    turn.inputs["Max"].default_value = (0.12, 0.12, 2 * math.pi)
    turn.inputs["Seed"].default_value = 7
    size = n.new("FunctionNodeRandomValue")
    size.data_type = "FLOAT"
    base = height / coll["height"]
    size.inputs["Min"].default_value = base * (1 - jitter)
    size.inputs["Max"].default_value = base * (1 + jitter)
    size.inputs["Seed"].default_value = 11
    to_rot = n.new("FunctionNodeEulerToRotation")
    l.new(gin.outputs[0], inst.inputs["Points"])
    l.new(info.outputs[0], inst.inputs["Instance"])
    l.new(pick.outputs[0], inst.inputs["Instance Index"])
    l.new(turn.outputs[0], to_rot.inputs[0])
    l.new(to_rot.outputs[0], inst.inputs["Rotation"])
    l.new(size.outputs[0], inst.inputs["Scale"])
    l.new(inst.outputs[0], gout.inputs[0])
    mod = obj.modifiers.new("Grass", "NODES")
    mod.node_group = ng
    return obj


_indoor = {}


def _two_tone_pot(name, band, low, high, rough):
    """A pot with a metallic gold lower band, its height in the model's own
    units (the OBJ is Y-up, so height is the object-space Y)."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    co = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    cut = nt.nodes.new("ShaderNodeMath")
    cut.operation = "LESS_THAN"
    cut.inputs[1].default_value = band
    nt.links.new(co.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs["Y"], cut.inputs[0])
    # Speckles on the glazed upper part.
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.9
    noise.inputs["Detail"].default_value = 2
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.62
    ramp.color_ramp.elements[0].color = (*high, 1)
    ramp.color_ramp.elements[1].position = 0.66
    ramp.color_ramp.elements[1].color = (*(c * 0.45 for c in high), 1)
    nt.links.new(co.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    col = nt.nodes.new("ShaderNodeMix")
    col.data_type = "RGBA"
    nt.links.new(cut.outputs[0], col.inputs["Factor"])
    nt.links.new(ramp.outputs["Color"], _sock(col, "A"))
    _sock(col, "B").default_value = (*low, 1)
    nt.links.new(_sock(col, "Result", out=True), bsdf.inputs["Base Color"])
    nt.links.new(cut.outputs[0], bsdf.inputs["Metallic"])
    r = nt.nodes.new("ShaderNodeMapRange")
    r.inputs["To Min"].default_value = rough
    r.inputs["To Max"].default_value = 0.32
    nt.links.new(cut.outputs[0], r.inputs["Value"])
    nt.links.new(_sock(r, "Result", out=True), bsdf.inputs["Roughness"])
    return mat


def indoor_plant(loc, which="vase01", height=1.45, turn=0.0, path=None):
    """One of the user's two potted plants (media/assets/Indoor+plant07.obj):
    vase01 is the striped-leaf plant, vase02 the broad-leaved one. The file
    has no materials, so the parts are sorted here: the piece that reaches
    the ground is the pot, flat wide pieces at its rim are soil, the rest
    leaves and stems."""
    if not _indoor:
        from mathutils import Vector
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=path, use_split_groups=True)
        for obj in [o for o in bpy.data.objects if o not in before]:
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.mesh.separate(type="LOOSE")
        parts = [o for o in bpy.data.objects if o not in before]
        soil = foliage("Indoor plant soil", (0.03, 0.022, 0.015), (0.05, 0.035, 0.022), 0.0, 0.95)
        mats = {
            "vase01": dict(pot=_two_tone_pot("Pot white and gold", 17.0, (0.62, 0.45, 0.22), (0.78, 0.75, 0.68), 0.6),
                           leaf=foliage("Striped leaf", (0.05, 0.16, 0.03), (0.32, 0.42, 0.12), 0.35, 0.5)),
            "vase02": dict(pot=_two_tone_pot("Pot cream and gold", 12.5, (0.62, 0.45, 0.22), (0.72, 0.68, 0.6), 0.6),
                           leaf=foliage("Broad leaf", (0.03, 0.11, 0.025), (0.12, 0.25, 0.06), 0.3, 0.45)),
        }
        groups = {"vase01": [], "vase02": []}
        for o in parts:
            key = "vase02" if o.name.startswith("vase02") else "vase01"
            groups[key].append(o)
        for key, objs in groups.items():
            box = {}
            for o in objs:
                ws = [o.matrix_world @ v.co for v in o.data.vertices]
                box[o] = (Vector([min(w[i] for w in ws) for i in range(3)]),
                          Vector([max(w[i] for w in ws) for i in range(3)]))
            pot = min(objs, key=lambda o: box[o][0].z)
            rim = box[pot][1].z
            for o in objs:
                lo, hi = box[o]
                o.data.materials.clear()
                if o is pot:
                    o.data.materials.append(mats[key]["pot"])
                elif hi.z - lo.z < 3 and hi.x - lo.x > 12 and lo.z > rim - 15:
                    o.data.materials.append(soil)
                else:
                    o.data.materials.append(mats[key]["leaf"])
                for poly in o.data.polygons:
                    poly.use_smooth = True
            plo, phi = box[pot]
            cx, cy, low = (plo.x + phi.x) / 2, (plo.y + phi.y) / 2, plo.z
            top = max(box[o][1].z for o in objs)
            coll = bpy.data.collections.new(f"Indoor plant {key}")
            for o in objs:
                for c in list(o.users_collection):
                    c.objects.unlink(o)
                o.location.x -= cx
                o.location.y -= cy
                o.location.z -= low
                coll.objects.link(o)
            coll["height"] = top - low
            _indoor[key] = coll
    coll = _indoor[which]
    holder = bpy.data.objects.new(f"Indoor plant {which}", None)
    holder.instance_type = "COLLECTION"
    holder.instance_collection = coll
    holder.location = loc
    holder.rotation_euler.z = turn
    holder.scale = (height / coll["height"],) * 3
    bpy.context.collection.objects.link(holder)
    return holder
