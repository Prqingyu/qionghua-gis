"""Build the 2048x512 RGBA texture atlas (vanilla 1.21.4 block textures, upscaled 4x, padded)
and atlas_index.json for the Qionghua36 palette (same 255-state palette as 29)."""
import sys, io, json, math, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcassets import ModelBaker
from classification import class_array, CLASS_LEAVES, CLASS_GLASS, CLASS_WATER
from PIL import Image
import numpy as np

HERE = Path(__file__).resolve().parent.parent
DATA = HERE / "data"


def srgb_to_linear(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def tint_color_for(block, tintindex, tex, tex_avg_rgb):
    """RGB 0-255 sRGB tint applied on top of mostly-grayscale vanilla textures. None = no tint."""
    r, g, b = tex_avg_rgb
    mx, mn = max(r, g, b), min(r, g, b)
    sat = (mx - mn) / mx if mx else 0.0
    if sat > 0.22:
        # texture is already coloured (cherry leaves, bamboo leaves, flowers, azalea sides, ...)
        return None
    if block == "spruce_leaves":
        return (0x61, 0x99, 0x61)       # taiga foliage tone
    if block == "oak_leaves":
        return (0x77, 0xAB, 0x2F)       # plains foliage tone
    if block in ("lily_pad",):
        return (0x4F, 0x8E, 0x2E)
    if block in ("short_grass", "fern", "potted_fern", "grass_block"):
        return (0x91, 0xBD, 0x59)       # plains grass tone
    if block == "pink_petals":
        return (0x7C, 0xA8, 0x4C)
    if block in ("cave_vines", "cave_vines_plant"):
        return (0x86, 0xB7, 0x4D)
    return None


def main():
    meta = json.loads((DATA / "world_meta.json").read_text(encoding="utf8"))
    pal = meta["palette"]
    cls = class_array(pal)
    baker = ModelBaker()
    tex_use = {}
    quads_by_state = {}
    for i, st in enumerate(pal):
        if i == 0:
            continue
        qs = baker.bake_state(st)
        quads_by_state[i] = qs
        for q in qs:
            if q.tex is not None:
                tex_use.setdefault(q.tex, 0)
                tex_use[q.tex] += 1

    # ---- load + normalise textures ----
    tile_px = 64
    gutter = 32                 # wide replicated border: prevents deep mip levels bleeding between atlas cells
    cell = tile_px + 2 * gutter   # 128
    atlas_w = 2048
    cols = atlas_w // cell        # 16
    rows = math.ceil(len(tex_use) / cols)
    atlas_h = 1
    while atlas_h < rows * cell:
        atlas_h *= 2
    atlas = Image.new("RGBA", (atlas_w, atlas_h), (0, 0, 0, 0))
    index = {}
    tex_meta = {}
    for k, tex in enumerate(sorted(tex_use)):
        raw = baker.read_texture_png(tex)
        im = Image.open(io.BytesIO(raw)).convert("RGBA")
        w, h = im.size
        mcmeta = tex.replace(":/", ":/").split(":")[1]
        # animation strip? crop first square frame if .mcmeta exists with animation
        ns, path = tex.split(":", 1)
        mc_path = f"assets/{ns}/textures/{path}.png.mcmeta"
        animated = mc_path in baker.names
        if animated and h > w:
            im = im.crop((0, 0, w, w))
            w, h = im.size
        if (w, h) != (tile_px, tile_px):
            im = im.resize((tile_px, tile_px), Image.Resampling.NEAREST)
        px = np.array(im)
        col, row = k % cols, k // cols
        x0, y0 = col * cell, row * cell
        inner = Image.fromarray(px, "RGBA")
        atlas.paste(inner, (x0 + gutter, y0 + gutter))
        # replicate border into gutter to avoid bleeding when mipmapped / sampled at edges
        arr = np.array(atlas)
        for g in range(1, gutter + 1):
            arr[y0 + gutter:y0 + gutter + tile_px, x0 + gutter - g] = arr[y0 + gutter:y0 + gutter + tile_px, x0 + gutter]
            arr[y0 + gutter:y0 + gutter + tile_px, x0 + gutter + tile_px - 1 + g] = arr[y0 + gutter:y0 + gutter + tile_px, x0 + gutter + tile_px - 1]
        atlas = Image.fromarray(arr, "RGBA")
        # top/bottom gutter
        arr = np.array(atlas)
        for g in range(1, gutter + 1):
            arr[y0 + gutter - g, x0:x0 + cell] = arr[y0 + gutter, x0:x0 + cell]
            arr[y0 + gutter + tile_px - 1 + g, x0:x0 + cell] = arr[y0 + gutter + tile_px - 1, x0:x0 + cell]
        atlas = Image.fromarray(arr, "RGBA")
        # UV rect of inner 64x64 region, normalised to atlas dimensions (top-left origin)
        u0 = (x0 + gutter) / atlas_w
        v0 = (y0 + gutter) / atlas_h
        u1 = (x0 + gutter + tile_px) / atlas_w
        v1 = (y0 + gutter + tile_px) / atlas_h
        index[tex] = [u0, v0, u1, v1]
        # raw (pre-upscale) average RGB / alpha info for tint + transparency decisions
        orig = Image.open(io.BytesIO(raw)).convert("RGBA")
        ow, oh = orig.size
        if mc_path in baker.names and oh > ow:
            orig = orig.crop((0, 0, ow, ow))
        oarr = np.array(orig)
        alpha = oarr[..., 3]
        vis = alpha > 8
        avg = tuple(int(round(float(oarr[..., c][vis].mean()))) if vis.any() else 0 for c in range(3))
        tex_meta[tex] = {"avg_rgb": avg, "alpha_min": int(alpha.min()), "alpha_max": int(alpha.max()), "has_transparency": bool(alpha.min() < 250), "animated": animated, "orig_size": [ow, oh]}
    atlas.save(DATA / "atlas.png", optimize=True)
    print("atlas", atlas.size, "tiles", len(tex_use), "bytes", (DATA / "atlas.png").stat().st_size)

    # ---- precompile per-state quads with atlas UVs + linear vertex colours ----
    compiled = {}
    for i, qs in quads_by_state.items():
        c = int(cls[i])
        block = pal[i].split("[")[0]
        items = []
        for q in qs:
            layer = None
            if c == CLASS_WATER:
                layer = "water"
            elif c == CLASS_GLASS:
                layer = "glass"
            elif q.tex is not None and tex_meta[q.tex]["has_transparency"]:
                layer = "cutout"
            else:
                layer = "opaque"
            if q.tex is not None:
                u0, v0, u1, v1 = index[q.tex]
                uv = [(u0 + u * (u1 - u0), v0 + v * (v1 - v0)) for (u, v) in q.uv]
            else:
                uv = [(0.0, 0.0)] * 4  # water: not sampled (baseColorFactor only); Cesium may still bind texture
            tint = (255, 255, 255)
            if q.tint >= 0:
                tc = tint_color_for(block, q.tint, q.tex, tex_meta[q.tex]["avg_rgb"])
                if tc:
                    tint = tc
            lin = [srgb_to_linear(x) for x in tint]
            # shade (fixed Minecraft-like directional lighting) baked into vertex colour
            col = [min(255, int(round(255 * lin[k] * q.shade))) for k in range(3)] + [255]
            items.append({
                "v": q.v, "uv": uv, "col": col, "cull": q.cull, "layer": layer, "normal": q.normal, "face": q.face,
            })
        compiled[str(i)] = items
    # keep quads_by_state? not needed for mesher; store compiled as pickle for speed
    import pickle
    (DATA / "compiled_quads.pkl").write_bytes(pickle.dumps({"palette": pal, "classes": [int(x) for x in cls], "quads": compiled}))
    (DATA / "atlas_index.json").write_text(json.dumps({"atlas_size": [atlas_w, atlas_h], "tile_px": tile_px, "gutter": gutter, "textures": index, "tex_meta": tex_meta}, indent=1), encoding="utf8")
    # quick stats
    from collections import Counter
    lc = Counter()
    for i, items in compiled.items():
        for it in items:
            lc[it["layer"]] += 1
    print("compiled states", len(compiled), "palette-quads by layer", dict(lc))


if __name__ == "__main__":
    main()
