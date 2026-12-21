"""Make an ArcGIS-friendly variant of the 2048x2048 atlas.

Cesium gets tint + face shade from glTF vertex colours; ArcScene 10.8 multipatch textures do not
reliably consume vertex colours, so the tint is baked into RGB here. Leaf textures also get
their transparent holes filled with the leaf colour so that multi-patch renders cleanly even
where alpha-cutout is not honoured. UV layout is byte-for-byte the same layout as data/atlas.png.
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
DATA = HERE / "data"
OUT = HERE / "arcgis"
OUT.mkdir(exist_ok=True)
idx = json.loads((DATA / "atlas_index.json").read_text(encoding="utf8"))
W, H = idx["atlas_size"]
G = idx["gutter"]; T = idx["tile_px"]
arr = np.array(Image.open(DATA / "atlas.png").convert("RGBA"))

TINT = {
    "minecraft:block/spruce_leaves": (0x61, 0x99, 0x61),
    "minecraft:block/oak_leaves": (0x77, 0xAB, 0x2F),
    "minecraft:block/short_grass": (0x91, 0xBD, 0x59),
    "minecraft:block/fern": (0x91, 0xBD, 0x59),
    "minecraft:block/grass_block_top": (0x91, 0xBD, 0x59),
    "minecraft:block/grass_block_side_overlay": (0x91, 0xBD, 0x59),
    "minecraft:block/lily_pad": (0x4F, 0x8E, 0x2E),
    "minecraft:block/pink_petals_stem": (0x7C, 0xA8, 0x4C),
}
LEAVES = ["minecraft:block/spruce_leaves", "minecraft:block/oak_leaves", "minecraft:block/azalea_leaves",
          "minecraft:block/flowering_azalea_leaves", "minecraft:block/cherry_leaves"]

changed = 0
for tex, (u0, v0, u1, v1) in idx["textures"].items():
    x0 = int(round(u0 * W)); y0 = int(round(v0 * H))
    tile = arr[y0:y0 + T, x0:x0 + T].copy()
    if tex in TINT:
        r, g, b = TINT[tex]
        for c, k in zip(range(3), (r, g, b)):
            tile[..., c] = np.clip(np.round(tile[..., c].astype(np.float32) * k / 255.0), 0, 255).astype(np.uint8)
        changed += 1
    if tex in LEAVES:
        a = tile[..., 3]
        vis = a > 128
        mean = tile[vis][:, :3].mean(axis=0).astype(np.uint8) if vis.any() else np.array([70, 95, 50], dtype=np.uint8)
        hole = a < 128
        tile[hole, 0] = mean[0]; tile[hole, 1] = mean[1]; tile[hole, 2] = mean[2]
        tile[..., 3] = 255
        changed += 1
    arr[y0:y0 + T, x0:x0 + T] = tile
    # replicate 32px gutters around this tile from its inner edges (cell origin = x0-G, y0-G)
    cx, cy = x0 - G, y0 - G
    for k in range(1, G + 1):
        arr[cy + G:cy + G + T, cx + G - k] = arr[cy + G:cy + G + T, cx + G]
        arr[cy + G:cy + G + T, cx + G + T - 1 + k] = arr[cy + G:cy + G + T, cx + G + T - 1]
    for k in range(1, G + 1):
        arr[cy + G - k, cx:cx + 2 * G + T] = arr[cy + G, cx:cx + 2 * G + T]
        arr[cy + G + T - 1 + k, cx:cx + 2 * G + T] = arr[cy + G + T - 1, cx:cx + 2 * G + T]

out = OUT / "atlas.png"
Image.fromarray(arr, "RGBA").save(out, optimize=True)
print("wrote", out, out.stat().st_size, "bytes; tinted/filled textures:", changed)
