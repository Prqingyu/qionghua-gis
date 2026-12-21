"""Build the ArcScene 10.8 multipatch atlas: 1024x1024, opaque, 129 repacked tiles + water tile.

Why 1024: ArcScene's default Feature3DProperties.MaxTextureMemory is 16 MiB. The first Cesium-layout
2048 atlas (2048*2048*4 = exactly 16 MiB before mip levels) exceeded it, so textured surfaces did not
draw correctly when a feature class was added directly. 130 tiles of 64 px with 8 px replicated
gutters fit in 12 x 11 cells of 80 px = 960 x 880 inside a 1024 square (4 MiB, with mip levels ~5.3).

ArcGIS gets no vertex colours from the DAE: leaf/grass tint is baked into RGB. Every pixel is made
opaque (nearest opaque colour dilation into cut-out holes) so the default JPEG texture display path
cannot discard alpha; transparent glass becomes opaque tinted glass.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
DATA = HERE / "data"
OUT = HERE / "arcgis"
OUT.mkdir(exist_ok=True)
idx = json.loads((DATA / "atlas_index.json").read_text(encoding="utf8"))
src = np.array(Image.open(DATA / "atlas.png").convert("RGBA"))

T = 64
PAD = 8
CELL = T + 2 * PAD
COLS = 12
SIZE = 1024
WTILE = 129
assert len(idx["textures"]) == 129 and WTILE // COLS < COLS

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


def solidify(tile):
    """Opaque RGB(A=255) tile: alpha>=128 pixels seed; holes/partial alpha filled from nearest seeds."""
    a = tile[..., 3]
    rgb = tile[..., :3].astype(np.float32).copy()
    known = a >= 128
    if not known.any():
        known[:] = True  # fully transparent odd tile: keep its RGB as-is
    for _ in range(T + T):
        if known.all():
            break
        acc = np.zeros_like(rgb)
        cnt = np.zeros((T, T), dtype=np.float32)
        for sy, sx in [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]:
            kk = np.zeros_like(known)
            ys = slice(max(0, -sy), T - max(0, sy)); yd = slice(max(0, sy), T - max(0, -sy))
            xs = slice(max(0, -sx), T - max(0, sx)); xd = slice(max(0, sx), T - max(0, -sx))
            kk[yd, xd] = known[ys, xs]
            acc[yd, xd] += rgb[ys, xs] * kk[yd, xd][..., None]
            cnt[yd, xd] += kk[yd, xd]
        take = (~known) & (cnt > 0)
        rgb[take] = acc[take] / cnt[take][:, None]
        known |= take
    out = np.zeros((T, T, 4), dtype=np.uint8)
    out[..., :3] = np.clip(np.round(rgb), 0, 255).astype(np.uint8)
    out[..., 3] = 255
    return out


out = np.empty((SIZE, SIZE, 4), dtype=np.uint8)
out[..., :3] = 127
out[..., 3] = 255


def place(slot, tile):
    col, row = slot % COLS, slot // COLS
    x0, y0 = col * CELL + PAD, row * CELL + PAD
    out[y0:y0 + T, x0:x0 + T] = tile
    for k in range(1, PAD + 1):
        out[y0:y0 + T, x0 - k] = out[y0:y0 + T, x0]
        out[y0:y0 + T, x0 + T - 1 + k] = out[y0:y0 + T, x0 + T - 1]
        out[y0 - k, x0 - PAD:x0 + T + PAD] = out[y0, x0 - PAD:x0 + T + PAD]
        out[y0 + T - 1 + k, x0 - PAD:x0 + T + PAD] = out[y0 + T - 1, x0 - PAD:x0 + T + PAD]


keys = sorted(idx["textures"])
changed = 0
for k, tex in enumerate(keys):
    # original Cesium atlas: 16 x 16 cells of 128 px, inner sprite at +32..+96
    sx0 = (k % 16) * 128 + 32
    sy0 = (k // 16) * 128 + 32
    tile = src[sy0:sy0 + T, sx0:sx0 + T].astype(np.float32)
    if tex in TINT:
        for c, mul in zip(range(3), TINT[tex]):
            tile[..., c] = np.clip(np.round(tile[..., c] * mul / 255.0), 0, 255)
        changed += 1
    if tex in LEAVES:
        a = tile[..., 3]; vis = a > 128
        mean = tile[vis][:, :3].mean(axis=0) if vis.any() else np.array([70.0, 95.0, 50.0])
        hole = a < 128
        tile[hole, 0] = mean[0]; tile[hole, 1] = mean[1]; tile[hole, 2] = mean[2]
        tile[hole, 3] = 255
        changed += 1
    place(k, solidify(tile.astype(np.uint8)))

# water tile at slot 129 (col 9, row 10): teal texture, opaque
yy, xx = np.mgrid[0:T, 0:T].astype(np.float32)
wave = 0.5 + 0.5 * np.sin(yy * 0.55 + xx * 0.22)
base = np.array([42.0, 140.0, 140.0], dtype=np.float32)
hi = np.array([72.0, 178.0, 174.0], dtype=np.float32)
water = (base[None, None, :] + (hi - base)[None, None, :] * (wave[..., None] * 0.38)).astype(np.uint8)
wt = np.dstack([water, np.full((T, T), 255, dtype=np.uint8)])
place(WTILE, wt)

wx0 = (WTILE % COLS) * CELL + PAD
wy0 = (WTILE // COLS) * CELL + PAD
water_uv = [wx0 / SIZE, wy0 / SIZE, (wx0 + T) / SIZE, (wy0 + T) / SIZE]
meta = {"atlas_size": [SIZE, SIZE], "columns": COLS, "cell_px": CELL, "tile_px": T, "gutter_px": PAD,
        "water_tile_slot": WTILE, "water_uv": water_uv, "original_slots": 129,
        "note": "ArcScene 10.8 atlas <= default 16 MiB texture-memory limit: repacked 1024x1024 opaque RGBA, 129 tiles + water tile at slot 129 (col 9,row 10), tint baked, cut-out pixels filled"}
(OUT / "atlas.json").write_text(json.dumps(meta, indent=1), encoding="utf8")

dst = OUT / "atlas.png"
Image.fromarray(out, "RGBA").save(dst, optimize=True)
print("wrote", dst, dst.stat().st_size, "bytes;", SIZE, "x", SIZE, "tinted/filled:", changed, "water_uv:", water_uv)
