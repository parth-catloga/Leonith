"""Turn the original tile photos into web images for the showroom.

The photos sit in media/tile-photos, one folder per sheet tab, named after the
sizes it covers ("website data 1200x2400 and 1200x2780"), each file named after
its design ("STATUARIO PLATINA F1.jpg"). This matches every photo to a design in
app/components/showroom/tiles.ts, writes a smaller webp of it to public/tiles,
and lists the result in app/components/showroom/tilePhotos.json, which the site
and the 3D export read. Designs without a photo keep their stand-in texture.

    python3 scripts/showroom/tile_photos.py
"""

import json
import os
import re
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SOURCE = os.path.join(ROOT, "media", "tile-photos")
OUT = os.path.join(ROOT, "public", "tiles")
LIST = os.path.join(ROOT, "app", "components", "showroom", "tilePhotos.json")
HEIGHT = 2048
SRGB = "/System/Library/ColorSync/Profiles/sRGB Profile.icc"
TEMP = os.environ.get("TMPDIR", "/tmp")


def catalogue():
    """{size key: [design name, …]} from tiles.ts, in sheet order."""
    source = open(os.path.join(ROOT, "app", "components", "showroom", "tiles.ts")).read()
    out = {}
    for block in re.finditer(r"sizes: \[([^\]]*)\],.*?designs: \[(.*?)\n    \],", source, re.S):
        keys = re.findall(r'"(\d+x\d+)"', block.group(1))
        names = re.findall(r'\["([^"]+)", "[^"]+", "[^"]+", "[^"]+"\]', block.group(2))
        for key in keys:
            out[key] = names
    return out


def plain(name):
    """A name reduced to its letters, without the photo's file tags (F1, 8x4, Classtone)."""
    name = re.sub(r"\.(jpe?g|png|webp|tiff?)$", "", name, flags=re.I)
    name = re.sub(r"\b(F\d+|\d+x\d+|classtone)\b", "", name, flags=re.I)
    return re.sub(r"[^a-z]", "", name.lower())


def slug(value):
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def size_of(path):
    out = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", path], capture_output=True, text=True).stdout
    return int(re.search(r"pixelWidth: (\d+)", out).group(1)), int(re.search(r"pixelHeight: (\d+)", out).group(1))


def main():
    cat = catalogue()
    photos = {}
    unmatched = []
    os.makedirs(OUT, exist_ok=True)
    for folder in sorted(os.listdir(SOURCE)):
        path = os.path.join(SOURCE, folder)
        if not os.path.isdir(path):
            continue
        keys = [k for k in re.findall(r"(\d+)\s*[x×]\s*(\d+)", folder) if f"{k[0]}x{k[1]}" in cat]
        keys = [f"{a}x{b}" for a, b in keys]
        for file in sorted(os.listdir(path)):
            if file.startswith(".") or not re.search(r"\.(jpe?g|png|webp|tiff?)$", file, re.I):
                continue
            wanted = plain(file)
            hits = [(key, name) for key in keys for name in cat[key] if plain(name) == wanted]
            if not hits:
                unmatched.append(f"{folder}/{file}")
                continue
            name = hits[0][1]
            out_name = f"{slug(name)}-{slug(hits[0][0])}.webp"
            out_path = os.path.join(OUT, out_name)
            src = os.path.join(path, file)
            if not os.path.exists(out_path) or os.path.getmtime(out_path) < os.path.getmtime(src):
                # sips turns any colour space (some photos are CMYK) into sRGB and
                # scales it down; cwebp then compresses it.
                temp = os.path.join(TEMP, "photo.png")
                subprocess.run(["sips", "-s", "format", "png", "--matchTo", SRGB, "--resampleHeight", str(HEIGHT),
                                src, "--out", temp], check=True, capture_output=True)
                subprocess.run(["cwebp", "-quiet", "-mt", "-q", "82", temp, "-o", out_path], check=True)
            w, h = size_of(out_path)
            for key, hit_name in hits:
                photos[f"{key}|{hit_name}"] = {"src": f"/tiles/{out_name}", "width": w, "height": h}

    json.dump(dict(sorted(photos.items())), open(LIST, "w"), indent=1)
    missing = [f"{key}  {name}" for key, names in cat.items() for name in names if f"{key}|{name}" not in photos]
    print(f"{len(photos)} designs have photos, {len(missing)} do not")
    print("no photo:\n  " + "\n  ".join(missing))
    if unmatched:
        print("photos with no design:\n  " + "\n  ".join(unmatched))


if __name__ == "__main__":
    main()
