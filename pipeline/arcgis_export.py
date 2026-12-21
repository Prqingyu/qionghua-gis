"""Build ArcGIS Desktop 10.8 / ArcScene compatible COLLADA (.dae) from the Qionghua29 voxel array.

COLLADA 1.4.1, Y-up right-handed (x=east, y=up, z=-north), textured with an atlas PNG.
Coordinates are written in a projected frame (WGS 1984 UTM Zone 50N offsets) so ArcGIS can
import them as a multipatch feature class with a defined projected CRS.

Usage:
  python arcgis_export.py --only-tile 7,7 --out arcgis/test
  python arcgis_export.py --zone 3 --out arcgis/zones
"""
from __future__ import annotations
import sys, os, argparse, json, pickle, time, shutil, math
from pathlib import Path
from xml.sax.saxutils import escape
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from classification import class_array, OCCLUDERS

DATA = ROOT / "data"
SITE_DEFAULT = Path(r"E:\mcbuild\ImperialGarden\.local\site29.npy")
TILE_BLOCKS = 64
W = H = 912
DEPTH = 260
LAYERS = ["opaque", "cutout", "glass", "water"]
MATS = {"opaque": "mat_opaque", "cutout": "mat_cutout", "glass": "mat_glass", "water": "mat_water"}
EAST_OFFSET = 500000.0
NORTH_OFFSET = 4400000.0


def prepare_compiled():
    d = pickle.loads((DATA / "compiled_quads.pkl").read_bytes())
    compiled = {}
    for k, items in d["quads"].items():
        for it in items:
            it["_corners"] = np.array(it["v"], dtype=np.float32)
            it["_uv4"] = np.array(it["uv"], dtype=np.float32)
            it["_col4"] = np.array(it["col"], dtype=np.uint8)
            it["_norm4"] = np.array(it["normal"], dtype=np.float32)
        compiled[k] = items
    return compiled


def collect_layers(a, cls_arr, compiled, Z0, Z1, X0, X1, use_original_colors=True):
    """Mesh arbitrary rectangle Z0:Z1 (array z), X0:X1 (array x), full height. Returns arrays."""
    h = Z1 - Z0; w = X1 - X0
    sub = np.array(a[:, Z0:Z1, X0:X1])
    idx_nz = np.argwhere(sub > 0)
    acc = {name: {"pos": [], "uv": [], "col": [], "nor": [], "idx": [], "nquad": 0} for name in LAYERS}
    if idx_nz.size == 0:
        return acc
    vals = sub[idx_nz[:, 0], idx_nz[:, 1], idx_nz[:, 2]]
    pad = np.ones((DEPTH + 2, h + 2, w + 2), dtype=np.uint8)
    pad[1:DEPTH + 1, 1:h + 1, 1:w + 1] = cls_arr[sub]
    pad[DEPTH + 1, :, :] = 0
    if Z0 > 0: pad[1:DEPTH + 1, 0, 1:w + 1] = cls_arr[np.array(a[:, Z0 - 1, X0:X1])]
    if Z1 < H: pad[1:DEPTH + 1, h + 1, 1:w + 1] = cls_arr[np.array(a[:, Z1, X0:X1])]
    if X0 > 0: pad[1:DEPTH + 1, 1:h + 1, 0] = cls_arr[np.array(a[:, Z0:Z1, X0 - 1])]
    if X1 < W: pad[1:DEPTH + 1, 1:h + 1, w + 1] = cls_arr[np.array(a[:, Z0:Z1, X1])]
    del sub
    order = np.argsort(vals, kind="stable")
    vals_sorted = vals[order]; idx_sorted = idx_nz[order]
    bounds = np.flatnonzero(np.diff(vals_sorted)) + 1
    starts = np.concatenate(([0], bounds)); ends = np.concatenate((bounds, [len(vals_sorted)]))
    for si, st in enumerate(np.unique(vals)):
        s = int(st); P = idx_sorted[starts[si]:ends[si]]
        c = int(cls_arr[s]); 
        if c == 0: continue
        items = compiled[str(s)]
        occ = np.array(OCCLUDERS.get(c, [1]), dtype=np.uint8)
        gx = X0 + P[:, 2]; gy = P[:, 0] + 1; gz = Z0 + P[:, 1] - 912
        for it in items:
            cull = it["cull"]
            if cull is None:
                sel = None
            else:
                dy, dz, dx = cull
                ncls = pad[P[:, 0] + 1 + dy, P[:, 1] + 1 + dz, P[:, 2] + 1 + dx]
                keep = ~np.isin(ncls, occ)
                if not keep.any(): continue
                sel = keep
            nq = int(sel.sum()) if sel is not None else P.shape[0]
            px = gx[sel] if sel is not None else gx
            py = gy[sel] if sel is not None else gy
            pz = gz[sel] if sel is not None else gz
            corners = it["_corners"]
            pos = np.empty((nq, 4, 3), dtype=np.float32)
            pos[:, :, 0] = px[:, None] + corners[None, :, 0]
            pos[:, :, 1] = py[:, None] + corners[None, :, 1]
            pos[:, :, 2] = pz[:, None] + corners[None, :, 2]
            L = acc[it["layer"]]
            L["pos"].append(pos.reshape(-1, 3))
            L["uv"].append(np.broadcast_to(it["_uv4"][None, :, :], (nq, 4, 2)).reshape(-1, 2))
            L["col"].append(np.broadcast_to(it["_col4"][None, None, :], (nq, 4, 4)).reshape(-1, 4))
            L["nor"].append(np.broadcast_to(it["_norm4"][None, :], (nq, 4, 3)).reshape(-1, 3))
            base = L["nquad"] * 4 + np.arange(nq, dtype=np.int64) * 4
            pat = np.array([0, 1, 2, 0, 2, 3], dtype=np.int64)
            L["idx"].append((base[:, None] + pat[None, :]).ravel())
            L["nquad"] += nq
    out = {}
    for name in LAYERS:
        L = acc[name]
        if L["nquad"] == 0:
            out[name] = None
        else:
            out[name] = {"pos": np.concatenate(L["pos"]), "uv": np.concatenate(L["uv"]), "col": np.concatenate(L["col"]),
                         "nor": np.concatenate(L["nor"]), "idx": np.concatenate(L["idx"]), "nquad": L["nquad"]}
    return out


def fmt_floats(arr, decimals=4):
    fmt = ("%." + str(decimals) + "f")
    flat = np.asarray(arr).ravel()
    return " ".join(fmt % v for v in flat.tolist())


def write_dae(layers, dae_path, atlas_name="atlas.png", include_colors=False, title="Qionghua29", glass_alpha=0.55, water_color=(0.22, 0.62, 0.60, 1.0)):
    """Write one COLLADA file for ArcGIS 10.8 using ONE textured material + explicit UVs.

    ArcGIS 10.8 Import3DFiles preserves per-vertex TEXCOORD only when the whole mesh is textured
    and uses a proper bind_vertex_input. Mixing textured materials with an untextured material
    (the first attempt's plain-colour water) collapsed all UVs to one tile -> black/holes in
    ArcScene. Water therefore samples a teal tile at slot 129 of arcgis/atlas.png.
    """
    active = [n for n in LAYERS if layers.get(n) is not None and layers[n]["nquad"] > 0]
    # Repacked 1024x1024 ArcScene atlas (see build_arcgis_atlas.py): 12 cols, 80 px cells,
    # 64 px inner tiles, 8 px gutters. Water is at slot 129 -> col 9,row 10 (x0=728,y0=808).
    # Original Cesium UVs use the 2048 atlas: 16 cols, 128 px cells, 64 px sprites at +32.
    ASZ = 1024.0; AC = 12; ACELL = 80.0; APAD = 8.0; ATILE = 64.0
    # ArcGIS 10.8 Import3DFiles (Y_IS_UP) stores V as (1 - DAE V) and ArcScene samples the stored
    # V top-down. So write V pre-flipped: stored V then equals the top-down atlas coordinate.
    wt = (728 / 1024.0, 1.0 - 808 / 1024.0, 792 / 1024.0, 1.0 - 872 / 1024.0)
    verts = []; uvs = []; norms = []; groups = []
    vbase = 0
    for name in active:
        L = layers[name]
        p = L["pos"].astype(np.float64)
        # ArcGIS 10.8 Import 3D Files with Y_IS_UP maps DAE (x,y,z) -> multipatch (x,-y,-z).
        pp = np.empty_like(p)
        pp[:, 0] = p[:, 0] + EAST_OFFSET
        pp[:, 1] = p[:, 2] - NORTH_OFFSET
        pp[:, 2] = -p[:, 1]
        verts.append(pp.astype(np.float32))
        if name == "water":
            pat = np.array([[wt[0], wt[1]], [wt[2], wt[1]], [wt[2], wt[3]], [wt[0], wt[3]]], dtype=np.float32)
            uvq = L["pos"].shape[0] // 4
            uvs.append(np.broadcast_to(pat[None, :, :], (uvq, 4, 2)).reshape(-1, 2))
        else:
            # remap original 2048 layout UVs into the repacked 1024 atlas, same slot index k
            uv = L["uv"].astype(np.float64)
            u = uv[:, 0]; v = uv[:, 1]
            oc = np.clip((u * 16.0).astype(np.int32), 0, 15)
            orow = np.clip((v * 16.0).astype(np.int32), 0, 8)
            k = orow * 16 + oc
            tx = np.clip((u * 2048.0 - (oc * 128.0 + 32.0)) / 64.0, 0.0, 1.0)
            ty = np.clip((v * 2048.0 - (orow * 128.0 + 32.0)) / 64.0, 0.0, 1.0)
            nc = k % AC; nr = k // AC
            nu = (nc * ACELL + APAD + tx * ATILE) / ASZ
            nv = 1.0 - (nr * ACELL + APAD + ty * ATILE) / ASZ
            uvs.append(np.stack([nu, nv], axis=1).astype(np.float32))
        ns = L["nor"].astype(np.float32)
        nn = np.empty_like(ns); nn[:, 0] = ns[:, 0]; nn[:, 1] = ns[:, 2]; nn[:, 2] = -ns[:, 1]
        norms.append(nn)
        idx = (L["idx"].reshape(-1, 3) + vbase).astype(np.int64)
        groups.append((name, idx)); vbase += p.shape[0]
    P = np.concatenate(verts); UV = np.concatenate(uvs); N = np.concatenate(norms)
    all_idx = np.concatenate([g[1] for g in groups])
    nv = P.shape[0]; nt = all_idx.shape[0]
    created = "2026-12-21T00:00:00Z"
    parts = []
    a = parts.append
    a('<?xml version="1.0" encoding="utf-8"?>')
    a('<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">')
    a('<asset><contributor><authoring_tool>ImperialGarden GIS pipeline / Qionghua29</authoring_tool></contributor>'
      '<created>%s</created><modified>%s</modified><unit meter="1" name="meter"/><up_axis>Y_UP</up_axis></asset>' % (created, created))
    a('<library_images><image id="atlas-image" name="atlas-image"><init_from>%s</init_from></image></library_images>' % escape(atlas_name))
    a('<library_effects>')
    a('<effect id="fx-garden" name="fx-garden"><profile_COMMON>'
      '<newparam sid="surface"><surface type="2D"><init_from>atlas-image</init_from></surface></newparam>'
      '<newparam sid="sampler"><sampler2D><source>surface</source><minfilter>LINEAR_MIPMAP_LINEAR</minfilter><magfilter>LINEAR</magfilter></sampler2D></newparam>'
      '<technique sid="common"><phong><diffuse><texture texture="sampler" texcoord="uv0"/></diffuse></phong></technique></profile_COMMON></effect>')
    a('</library_effects>')
    a('<library_materials><material id="mat_garden" name="mat_garden"><instance_effect url="#fx-garden"/></material></library_materials>')
    a('<library_geometries><geometry id="garden-geometry" name="garden"><mesh>')
    a('<source id="pos-array"><float_array id="pos-array-values" count="%d">%s</float_array><technique_common>'
      '<accessor source="#pos-array-values" count="%d" stride="3"><param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/></accessor>'
      '</technique_common></source>' % (nv * 3, fmt_floats(P, 4), nv))
    a('<source id="nor-array"><float_array id="nor-array-values" count="%d">%s</float_array><technique_common>'
      '<accessor source="#nor-array-values" count="%d" stride="3"><param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/></accessor>'
      '</technique_common></source>' % (nv * 3, fmt_floats(N, 3), nv))
    a('<source id="uv-array"><float_array id="uv-array-values" count="%d">%s</float_array><technique_common>'
      '<accessor source="#uv-array-values" count="%d" stride="2"><param name="S" type="float"/><param name="T" type="float"/></accessor>'
      '</technique_common></source>' % (nv * 2, fmt_floats(UV, 6), nv))
    a('<vertices id="verts"><input semantic="POSITION" source="#pos-array"/></vertices>')
    a('<triangles material="mat_garden" count="%d">' % nt)
    a('<input semantic="VERTEX" source="#verts" offset="0"/>')
    a('<input semantic="NORMAL" source="#nor-array" offset="1"/>')
    a('<input semantic="TEXCOORD" source="#uv-array" offset="2" set="0"/>')
    vv = all_idx.ravel()
    pp = np.empty((vv.size, 3), dtype=np.int64); pp[:, 0] = vv; pp[:, 1] = vv; pp[:, 2] = vv
    a('<p>' + " ".join(map(str, pp.ravel().tolist())) + '</p>')
    a('</triangles>')
    a('</mesh></geometry></library_geometries>')
    a('<library_visual_scenes><visual_scene id="Scene" name="Scene"><node id="garden" name="garden">')
    a('<instance_geometry url="#garden-geometry"><bind_material><technique_common>')
    a('<instance_material symbol="mat_garden" target="#mat_garden"><bind_vertex_input semantic="uv0" input_semantic="TEXCOORD" input_set="0"/></instance_material>')
    a('</technique_common></bind_material></instance_geometry></node></visual_scene></library_visual_scenes>')
    a('<scene><instance_visual_scene url="#Scene"/></scene>')
    a('</COLLADA>')
    Path(dae_path).write_text("".join(parts), encoding="utf8")
    return {"vertices": int(nv), "tris": int(nt), "groups": {n: int(g.shape[0]) for n, g in groups}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=str(SITE_DEFAULT))
    ap.add_argument("--out", default=str(ROOT / "arcgis" / "test"))
    ap.add_argument("--only-tile", default=None, help="tz,tx of 64-block tile")
    ap.add_argument("--zone", type=int, default=None, help="zone index 0..24 for 3x3 tile zones")
    ap.add_argument("--zone-tiles", type=int, default=3)
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--colors", action="store_true")
    ap.add_argument("--atlas", default=str(DATA / "atlas.png"))
    ap.add_argument("--name", default=None)
    args = ap.parse_args()
    meta = json.loads((DATA / "world_meta.json").read_text(encoding="utf8"))
    compiled = prepare_compiled(); cls = class_array(meta["palette"]); a = np.load(args.site, mmap_mode="r")
    out = Path(args.out); daes = out / "dae"; daes.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.atlas, daes / "atlas.png")
    if args.only_tile:
        tz, tx = [int(x) for x in args.only_tile.split(",")]
        Z0 = tz * TILE_BLOCKS; X0 = tx * TILE_BLOCKS
        Z1 = min(H, Z0 + TILE_BLOCKS); X1 = min(W, X0 + TILE_BLOCKS)
        name = args.name or f"t{tz:02d}_{tx:02d}"
        t0 = time.time()
        layers = collect_layers(a, cls, compiled, Z0, Z1, X0, X1)
        info = write_dae(layers, daes / (name + ".dae"), include_colors=args.colors, title=name)
        info.update({"name": name, "bounds_blocks_z": [Z0, Z1], "bounds_blocks_x": [X0, X1], "dae": str(daes / (name + ".dae")), "dae_bytes": (daes / (name + ".dae")).stat().st_size, "sec": round(time.time() - t0, 1)})
        print(json.dumps(info, ensure_ascii=False))
    elif args.zone is not None:
        nt = 15; g = args.zone_tiles
        zones_per_axis = (nt + g - 1) // g
        if not (0 <= args.zone < zones_per_axis * zones_per_axis): raise SystemExit("zone out of range")
        zr, zc = divmod(args.zone, zones_per_axis)
        tz0 = zr * g; tx0 = zc * g
        Z0 = tz0 * TILE_BLOCKS; X0 = tx0 * TILE_BLOCKS
        Z1 = min(H, (tz0 + g) * TILE_BLOCKS); X1 = min(W, (tx0 + g) * TILE_BLOCKS)
        name = args.name or f"zone{zr:02d}_{zc:02d}"
        t0 = time.time(); layers = collect_layers(a, cls, compiled, Z0, Z1, X0, X1)
        info = write_dae(layers, daes / (name + ".dae"), include_colors=args.colors, title=name)
        info.update({"name": name, "zone": args.zone, "zone_row_col": [zr, zc], "tile_range": [[tz0, tz0 + g], [tx0, tx0 + g]], "bounds_blocks_z": [Z0, Z1], "bounds_blocks_x": [X0, X1], "dae": str(daes / (name + ".dae")), "dae_bytes": (daes / (name + ".dae")).stat().st_size, "sec": round(time.time() - t0, 1)})
        (out / (name + ".json")).write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf8")
        print(json.dumps(info, ensure_ascii=False))
    else:
        raise SystemExit("specify --only-tile or --zone")


if __name__ == "__main__":
    main()
