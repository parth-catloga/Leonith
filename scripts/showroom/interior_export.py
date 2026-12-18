"""Exports the showroom interior (interior.py) for the website's walk-through.

    blender -b --python scripts/showroom/interior_export.py -- [--quick]

Builds the same room as the stills, bakes its light into lightmaps, and
writes to public/showroom/walk/:
  room.glb            the whole interior, grouped for the browser
  lightmap-*.webp     baked light (no colour) for each group, on the second UV set
  env.hdr             a 360 view from the middle of the room, for reflections
  manifest.json       lightmap scales, slab designs, where to start, the
                      displays, and what a visitor can't walk through

Groups, by material:
  floor, shell, fixtures, slabs   baked; the browser multiplies colour by light
  movers                          slabs that slide or turn (with their rails), one
                                  node each, baked into the slabs lightmap
  metal                           not baked; reflects the panorama
  glow                            LEDs and lenses, drawn at full brightness
  glass                           the shopfront
  outside                         porch and lawn: light the bake, not exported (the
                                  glass shows outside.webp, a 360 of the real exterior)

Blender is z up with the shopfront at y = 2; three.js is y up. A Blender point
(x, y, z) is (x, z, -y) in the browser, so you look into the room down -z.
"""

import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import interior as I  # noqa: E402
from interior import BACK, CEILING, FRONT, LEFT, RIGHT, P  # noqa: E402

E = I.E
QUICK = "--quick" in sys.argv
OUT = E.arg("--out", os.path.join(E.ROOT, "public", "showroom", "walk"))

BAKES = {  # group: (size, samples)
    "floor": (1024, 16) if QUICK else (2048, 256),
    "shell": (1024, 16) if QUICK else (4096, 320),
    "fixtures": (1024, 16) if QUICK else (4096, 200),
    "slabs": (1024, 16) if QUICK else (4096, 160),
}
PANO = (1024, 512, 16) if QUICK else (1024, 512, 128)
SHELL = {"Back wall", "Left wall", "Right wall", "Ceiling", "End wall", "Pillar", "Front right wall", "Transom",
         "Feature wall", "Partition"}
GLOW = {"Red LED", "Ceiling LED", "Spot lens", "Warm LED"}

# Where to stand to see each display (Blender coordinates): eye, then a point to look at.
STANDS = {
    "1600x3200": ((-1.6, 10.8, 1.6), (-5.05, 14.4, 1.7)),
    "800x2400": ((5.5, 10.4, 1.6), (5.8, 15.0, 1.4)),
    "1200x3000": ((-4.2, 4.9, 1.6), (-8.1, 4.2, 1.6)),
    "1200x2400": ((-8.7, 6.2, 1.6), (-10.7, 9.2, 1.5)),
    "800x3000": ((-0.2, 8.5, 1.6), (-3.2, 8.5, 1.6)),
    "800x3200": ((1.4, 8.9, 1.6), (4.4, 8.9, 1.5)),
    "1200x2780": ((6.6, 9.2, 1.6), (10.6, 9.2, 1.5)),
}
START = ((0, 2.7, 1.6), (0, 14.0, 1.7))
# Procedural materials export no colour; these are their average tones (linear).
OVERRIDES = {"Carpet": (0.045, 0.044, 0.042), "Cream marble": (0.7, 0.66, 0.6)}


def three(v):
    return [round(v[0], 3), round(v[2], 3), round(-v[1], 3)]


def view(pair):
    return {"position": three(pair[0]), "target": three(pair[1])}


def group_of(obj):
    mat = obj.data.materials[0] if obj.data.materials else None
    name = mat.name if mat else ""
    if name in GLOW:
        return "glow"
    if name == "Clear glass":
        return "glass"
    if obj.name.startswith("Mover "):
        return "movers"
    if name.startswith(("Slab ", "Sample ")):
        return "slabs"
    if obj.name.startswith(("Porch", "Lawn")):
        return "outside"
    if obj.name.startswith("Floor"):
        return "floor"
    if obj.name.split(".")[0] in SHELL:
        return "shell"
    bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat and mat.use_nodes else None
    if bsdf and bsdf.inputs["Metallic"].default_value > 0.5:
        return "metal"
    return "fixtures"


def to_meshes():
    """Text and logo curves become meshes, kept light: the letters are small."""
    curves = [obj for obj in bpy.context.scene.objects if obj.type in {"CURVE", "FONT"}]
    for obj in curves:
        obj.data.resolution_u = 3
        obj.data.bevel_resolution = 0
    bpy.ops.object.select_all(action="DESELECT")
    for obj in curves:
        obj.select_set(True)
    if curves:
        bpy.context.view_layer.objects.active = curves[0]
        bpy.ops.object.convert(target="MESH")


def tidy_uvs(obj):
    """One texture UV set called UVMap on every mesh, so joined meshes line up."""
    layers = obj.data.uv_layers
    if not layers:
        layers.new(name="UVMap")
    while len(layers) > 1:
        layers.remove(layers[-1])
    layers[0].name = "UVMap"


def join(objects, name):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    if len(objects) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    # Bake in world space: apply every object's transform.
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return obj


def cull_hidden(obj):
    """Drops faces that only face out of the room (the backs and tops of the
    walls, the underside of the floor), so the lightmap spends its pixels on
    what visitors see."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    lo, hi = Vector((LEFT, FRONT, 0)), Vector((RIGHT, BACK, CEILING))
    gone = []
    for face in bm.faces:
        c = face.calc_center_median()
        clamped = Vector([min(max(c[i], lo[i]), hi[i]) for i in range(3)])
        if face.normal.dot(c - clamped) > 0.02:
            gone.append(face)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.to_mesh(obj.data)
    bm.free()


def unwrap(obj, others=()):
    """A second UV set for the lightmap; `others` share the same map."""
    everyone = [obj, *others]
    for each in everyone:
        light = each.data.uv_layers.new(name="lightmap")
        each.data.uv_layers.active = light
    bpy.ops.object.select_all(action="DESELECT")
    for each in everyone:
        each.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0, correct_aspect=True,
                             scale_to_bounds=False)
    bpy.ops.uv.pack_islands(margin=0.003, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    for each in everyone:
        each.data.uv_layers.active = each.data.uv_layers["UVMap"]
        each.data.uv_layers["UVMap"].active_render = True


def smooth(pixels, sigma=1.2):
    """Softens bake noise, averaging only baked texels so no light leaks in
    from between the UV islands."""
    radius = int(sigma * 3)
    kernel = np.exp(-0.5 * (np.arange(-radius, radius + 1) / sigma) ** 2)
    kernel /= kernel.sum()
    mask = (pixels[:, :, 3] > 0.5).astype(np.float32)
    weighted = np.concatenate([pixels[:, :, :3] * mask[:, :, None], mask[:, :, None]], axis=2)
    for axis in (0, 1):
        out = np.zeros_like(weighted)
        for offset, weight in zip(range(-radius, radius + 1), kernel):
            out += weight * np.roll(weighted, offset, axis=axis)
        weighted = out
    blurred = weighted[:, :, :3] / np.maximum(weighted[:, :, 3:4], 1e-6)
    result = pixels.copy()
    result[:, :, :3] = np.where(mask[:, :, None] > 0, blurred, 0)
    return result


def bake(obj, name, size, samples, others=()):
    scene = bpy.context.scene
    scene.cycles.samples = samples
    image = bpy.data.images.new(f"lightmap-{name}", size, size, alpha=True, float_buffer=True)
    image.generated_color = (0, 0, 0, 0)
    added = []
    everyone = [obj, *others]
    for mat in {m for each in everyone for m in each.data.materials}:
        nodes = mat.node_tree.nodes
        node = nodes.new("ShaderNodeTexImage")
        node.image = image
        nodes.active = node
        added.append((mat, node))
    bpy.ops.object.select_all(action="DESELECT")
    for each in everyone:
        each.select_set(True)
    bpy.context.view_layer.objects.active = obj
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.target = "IMAGE_TEXTURES"
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, margin=4, use_clear=True, uv_layer="lightmap")
    pixels = np.empty(size * size * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    pixels = smooth(pixels.reshape(size, size, 4)).reshape(-1, 4)
    covered = pixels[:, 3] > 0.5
    # 8-bit storage: scale the brightest light down to 1 and tell the browser.
    scale = float(np.percentile(pixels[covered, :3], 99.7)) if covered.any() else 1.0
    pixels[:, :3] = np.clip(pixels[:, :3] / scale, 0, 1)
    pixels[:, 3] = 1
    image.pixels.foreach_set(pixels.ravel())
    # Saved as plain sRGB: no tone curve or exposure from the stills, which
    # flattened the light and crushed the shadows into blocks. The browser
    # decodes sRGB back to linear, so dark corners keep their detail.
    view = scene.view_settings
    kept = (view.view_transform, view.look, view.exposure, view.gamma)
    view.view_transform, view.look, view.exposure, view.gamma = "Standard", "None", 0.0, 1.0
    settings = scene.render.image_settings
    settings.file_format = "WEBP"
    settings.color_mode = "RGB"
    settings.quality = 95
    image.save_render(os.path.join(OUT, f"lightmap-{name}.webp"), scene=scene)
    view.view_transform, view.look, view.exposure, view.gamma = kept
    for mat, node in added:
        mat.node_tree.nodes.remove(node)
    print(f"baked {name}: scale {scale:.3f}", flush=True)
    return scale


def panorama():
    scene = bpy.context.scene
    width, height, samples = PANO
    data = bpy.data.cameras.new("Pano")
    data.type = "PANO"
    data.panorama_type = "EQUIRECTANGULAR"
    cam = bpy.data.objects.new("Pano", data)
    cam.location = (0, P(6.7), 1.7)
    # Looks into the room (Blender +y, the browser's -z), level.
    cam.rotation_euler = (math.radians(90), 0, 0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    scene.cycles.samples = samples
    settings = scene.render.image_settings
    settings.file_format = "HDR"
    settings.color_mode = "RGB"
    scene.render.filepath = os.path.join(OUT, "env.hdr")
    bpy.ops.render.render(write_still=True)


def design_info(mat):
    """How a slab material lays its texture, so the browser can match it."""
    nodes = mat.node_tree.nodes
    mapping = next(n for n in nodes if n.type == "MAPPING")
    tex = next(n for n in nodes if n.type == "TEX_IMAGE")
    mix = next(n for n in nodes if n.type == "MIX")
    bsdf = nodes["Principled BSDF"]
    key, name = mat.name.split(" ", 1)[1].split(" ", 1)
    return {
        "size": key,
        "name": name,
        # Where the browser loads it: a tile photo, or a stand-in texture.
        "texture": "/" + os.path.relpath(bpy.path.abspath(tex.image.filepath), os.path.join(E.ROOT, "public")),
        "repeat": [round(v, 4) for v in mapping.inputs["Scale"].default_value[:2]],
        "offset": [round(v, 4) for v in mapping.inputs["Location"].default_value[:2]],
        "tint": [round(v, 4) for v in I.photoreal._sock(mix, "B").default_value[:3]],
        "roughness": round(bsdf.inputs["Roughness"].default_value, 3),
    }


def obstacles(objects):
    """Floor footprints of what stands in the room, as boxes in browser x/z."""
    rects = []
    for obj in objects:
        if obj.type != "MESH" or group_of(obj) in {"glow", "glass", "floor", "outside"}:
            continue
        if obj.name.split(".")[0] in {"Back wall", "Left wall", "Right wall", "Ceiling", "Transom", "End wall",
                                      "Pillar", "Front right wall"}:
            continue
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        xs, ys, zs = [c.x for c in corners], [c.y for c in corners], [c.z for c in corners]
        if min(zs) > 1.4 or max(zs) < 0.25:          # hung overhead, or flat on the floor
            continue
        if max(xs) < LEFT or min(xs) > RIGHT or max(ys) < FRONT or min(ys) > BACK:
            continue
        rects.append([round(min(xs), 3), round(max(xs), 3), round(-max(ys), 3), round(-min(ys), 3)])
    return rects


def design_spots(meshes):
    """For each design, the middle of the slab that is on its display (the one
    nearest the display), so the browser can turn to it."""
    best = {}
    for obj in meshes:
        if group_of(obj) != "slabs":
            continue
        mat = obj.data.materials[0]
        if not mat.name.startswith("Slab "):
            continue
        key = mat.name[len("Slab "):].split(" ", 1)[0]
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        centre = sum(corners, Vector()) / 8
        anchor = Vector(I.ANCHORS[key])
        d = (centre - anchor).length
        if mat.name not in best or d < best[mat.name][0]:
            best[mat.name] = (d, centre)
    return {name: three(c) for name, (_, c) in best.items()}


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def centre_of(obj):
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return sum(corners, Vector()) / 8


def eye_view(eye_xy, look_xy):
    return view(((eye_xy[0], eye_xy[1], 1.6), (look_xy[0], look_xy[1], 1.6)))


def movers_manifest():
    """For every display that moves: each design's pose (what turns or slides,
    and by how much from where it was built) and where to stand to see it."""
    out = {}
    scene = bpy.context.scene
    for key, spec in I.MOVERS.items():
        poses = []
        if spec["kind"] == "slide":
            axis, d, side = Vector(spec["axis"]), spec["distance"], Vector(spec["side"])
            for s, name in enumerate(spec["nodes"]):
                c = centre_of(scene.objects[name]) + axis * d
                eye = c + side * spec.get("stand", 3.4)
                poses.append({
                    "changes": [{"node": n, "offset": three(axis * (d if i == s else 0))} for i, n in enumerate(spec["nodes"])],
                    "view": eye_view(eye, c),
                })
        elif spec["kind"] == "fan":
            for post in spec["posts"]:
                px, py = post["pivot"]
                n = len(post["nodes"])
                radius = (centre_of(scene.objects[post["nodes"][0]]).xy - Vector((px, py))).length
                for s in range(n):
                    angles = I.fan_angles(n, s, post["view"], post["cyclic"])
                    a = angles[s]
                    leaf = (px + math.cos(a) * radius, py + math.sin(a) * radius)
                    v = post["view"]
                    eye = (px + math.cos(v) * spec["distance"], py + math.sin(v) * spec["distance"])
                    poses.append({
                        "changes": [{"node": node, "rotation": round(wrap(angles[i] - post["rest"][i]), 4)}
                                    for i, node in enumerate(post["nodes"])],
                        "view": eye_view(eye, leaf),
                    })
        elif spec["kind"] == "turn":
            v = spec["view"]
            for tower in spec["towers"]:
                px, py = tower["pivot"]
                for face in tower["faces"]:
                    eye = (px + math.cos(v) * spec["distance"], py + math.sin(v) * spec["distance"])
                    poses.append({
                        "changes": [{"node": tower["node"], "rotation": round(wrap(v - face), 4)}],
                        "view": eye_view(eye, (px + math.cos(v) * 0.25, py + math.sin(v) * 0.25)),
                    })
        out[key] = {"poses": poses}
    return out


def main():
    I.build()
    scene = bpy.context.scene
    os.makedirs(OUT, exist_ok=True)
    to_meshes()
    meshes = [obj for obj in scene.objects if obj.type == "MESH"]
    rects = obstacles(meshes)
    spots = design_spots(meshes)

    # The browser draws the glow itself; here it only lights the room.
    groups = {}
    for obj in meshes:
        tidy_uvs(obj)
        groups.setdefault(group_of(obj), []).append(obj)
    movers = groups.pop("movers", [])
    moving = movers_manifest()
    joined = {name: join(objs, name) for name, objs in groups.items()}
    for name in ("floor", "shell"):
        cull_hidden(joined[name])

    designs = {}
    for mat in {m for obj in [joined["slabs"], *movers] for m in obj.data.materials}:
        if mat.name.startswith("Slab "):
            designs[mat.name] = {**design_info(mat), "spot": spots.get(mat.name)}
        elif mat.name.startswith("Sample "):
            # Decorative samples: clicking one shows its details where you stand.
            designs[mat.name] = {**design_info(mat), "sample": True}

    for name in ("floor", "shell", "fixtures"):
        unwrap(joined[name])
    unwrap(joined["slabs"], movers)
    scales = {}
    for name in ("floor", "shell", "fixtures", "slabs"):
        size, samples = BAKES[name]
        scales[name] = bake(joined[name], name, size, samples, movers if name == "slabs" else ())
    panorama()

    bpy.ops.object.select_all(action="DESELECT")
    for name, obj in joined.items():
        if name != "outside":
            obj.select_set(True)
    for obj in movers:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(OUT, "room.glb"),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="NONE",
        export_lights=False,
        export_cameras=False,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
    )

    colours = {}
    for obj in [*joined.values(), *movers]:
        for mat in obj.data.materials:
            bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.use_nodes else None
            if not bsdf:
                continue
            colour = list(OVERRIDES.get(mat.name, bsdf.inputs["Base Color"].default_value[:3]))
            emission = list(bsdf.inputs["Emission Color"].default_value[:3])
            if "map_url" in mat:
                colour = list(mat["tint"])
            colours[mat.name] = {
                **({"map": mat["map_url"]} if "map_url" in mat else {}),
                "color": [round(c, 4) for c in colour],
                "roughness": round(bsdf.inputs["Roughness"].default_value, 3),
                "metalness": round(bsdf.inputs["Metallic"].default_value, 3),
                "emission": [round(c * bsdf.inputs["Emission Strength"].default_value, 3) for c in emission],
            }

    manifest = {
        "lightmaps": scales,
        "room": {"minX": LEFT, "maxX": RIGHT, "minZ": -BACK, "maxZ": -FRONT, "height": CEILING},
        "start": view(START),
        "zones": {key: {"anchor": three(I.ANCHORS[key]), "stand": view(STANDS[key])} for key in STANDS},
        "obstacles": rects,
        "designs": designs,
        "movers": moving,
        "materials": colours,
        "pano": three((0, P(6.7), 1.7)),
        # The exterior 360 seen through the glass (exterior_concepts.py --pano).
        **({"outside": "/showroom/walk/outside.webp"}
           if os.path.exists(os.path.join(E.ROOT, "public", "showroom", "walk", "outside.webp")) else {}),
    }
    with open(os.path.join(OUT, "manifest.json"), "w") as file:
        json.dump(manifest, file, indent=1)
    print("done", {k: len(v) for k, v in groups.items()}, len(rects), "obstacles", flush=True)


main()
