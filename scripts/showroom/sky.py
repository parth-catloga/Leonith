"""The sky seen through the showroom's glass: the front view's blue, paler
towards the horizon, with light summer clouds. 180 degrees across, 70 up.

blender -b --python scripts/showroom/sky.py
Writes media/outside/sky.png (outside.ts reads the webp made from it)."""
import os

import bpy
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
W, H = 4096, 1592
rng = np.random.default_rng(12)


def noise(x, y, grid):
    """Smooth value noise at x, y on a repeating random grid."""
    n = grid.shape[0]
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - xi, y - yi
    fx, fy = (f * f * f * (f * (f * 6 - 15) + 10) for f in (fx, fy))
    at = lambda i, j: grid[(yi + j) % n, (xi + i) % n]  # noqa: E731
    return (at(0, 0) * (1 - fx) + at(1, 0) * fx) * (1 - fy) + (at(0, 1) * (1 - fx) + at(1, 1) * fx) * fy


grids = [rng.random((256, 256)) for _ in range(8)]


def fbm(x, y, octaves=7, gain=0.52):
    total, size, scale = 0.0, 0.5, 1.0
    for k in range(octaves):
        total = total + size * noise(x * scale + 17 * k, y * scale + 31 * k, grids[k])
        size, scale = size * gain, scale * 2.07
    return total


def step(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


az = np.radians(90 - (np.arange(W) + 0.5) / W * 180)[None, :]         # left of the picture is +x
el = np.radians((np.arange(H) + 0.5) / H * 70)[:, None]               # bottom row first, as Blender stores it
# The blue of the front view, from horizon to overhead.
stops = [0, 4, 12, 28, 48, 70]
colours = np.array([(206, 226, 242), (196, 221, 244), (178, 210, 246), (156, 198, 245), (134, 182, 238), (116, 166, 230)]) / 255
sky = np.stack([np.interp(np.degrees(el[:, 0]), stops, colours[:, c]) for c in range(3)], -1)[:, None, :].repeat(W, 1)
# Clouds lie on a flat layer overhead, so they gather and flatten far away.
far = 1 / (np.sin(el) + 0.09)
x, y = np.sin(az) * np.cos(el) * far * 1.15 + 40, np.cos(az) * np.cos(el) * far * 1.15 + 40
bend = fbm(x * 0.8 + 9, y * 0.8, 4)
shape = fbm(x + bend * 0.9, y + bend * 0.9)
wisps = fbm(x * 0.5 + 80, y * 2.2 + 11, 6)
cover = step(0.53, 0.72, shape)
thick = step(0.6, 0.85, shape)
# Lit from above: tops white, the undersides of the thick parts a soft grey-blue.
lit = fbm(x + bend * 0.9, y + bend * 0.9 + 0.1)
shade = np.clip(0.5 + (shape - lit) * 5, 0, 1) * thick
cloud = np.array([1.0, 1.0, 1.0]) * (1 - 0.2 * shade[..., None]) + np.array([0, 0.012, 0.035]) * shade[..., None]
fade = step(1.5, 9, np.degrees(el))                                   # into the haze at the horizon
alpha = np.clip(cover * 0.9 + step(0.5, 0.8, wisps) * 0.25, 0, 1) * (0.25 + 0.75 * fade)
out = sky * (1 - alpha[..., None]) + cloud * alpha[..., None]
out += (rng.random((H, W, 1)) - 0.5) / 255                            # keeps the gradient from banding
image = bpy.data.images.new("Sky", W, H)
image.colorspace_settings.name = "sRGB"
image.pixels.foreach_set(np.concatenate([np.clip(out, 0, 1), np.ones((H, W, 1))], -1).astype(np.float32).ravel())
image.filepath_raw = os.path.join(ROOT, "media", "outside", "sky.png")
image.file_format = "PNG"
image.save()
