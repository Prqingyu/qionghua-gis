"""Mesh the current Qionghua snapshot (default Qionghua45) into textured glTF 2.0 tiles.

Full voxel resolution, vanilla 1.21.4 baked block models, hidden-face culling, unlit material
with baked directional shading + tint in vertex colours. Writes tiles/*.glb + build_stats.json.
"""
from __future__ import annotations
import sys, os, json, time, pickle, struct, argparse, math
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from classification import class_array, OCCLUDERS

DATA = ROOT / "data"
TILES = ROOT / "tiles"
SITE_DEFAULT = Path(r"E:\mcbuild\ImperialGarden\.local\site45.npy")
LAYERS = ["opaque", "cutout", "glass", "water"]
LAYER_ID = {n: i for i, n in enumerate(LAYERS)}
TILE_BLOCKS = 64
W = H = 912
DEPTH = 260


class GlbWriter:
    def __init__(self, layers):
        self.layers = layers  # dict layer_name -> dict(pos list, uv list, col list, idx list, nquad)
        self.buf = bytearray()
        self.views = []
        self.accessors = []

    def _view(self, data: bytes, target=None, stride=None):
        off = len(self.buf)
        self.buf.extend(data)
        pad = (-len(self.buf)) % 4
        if pad:
            self.buf.extend(b"\x00" * pad)
        v = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target is not None:
            v["target"] = target
        if stride is not None:
            v["byteStride"] = stride
        self.views.append(v)
        return len(self.views) - 1

    def _acc(self, view, ctype, count, typ, **kw):
        a = {"bufferView": view, "componentType": ctype, "count": int(count), "type": typ}
        a.update(kw)
        self.accessors.append(a)
        return len(self.accessors) - 1

    def build(self, atlas_uri="../data/atlas.png"):
        prims = []
        for name in LAYERS:
            L = self.layers.get(name)
            if not L or L["nquad"] == 0:
                continue
            pos = np.ascontiguousarray(L["pos"], dtype=np.float32)
            uv = np.ascontiguousarray(L["uv"], dtype=np.float32)
            col = np.ascontiguousarray(L["col"], dtype=np.uint8)
            idx = np.ascontiguousarray(L["idx"], dtype=np.uint32 if pos.shape[0] > 65535 else np.uint16)
            vp = self._view(pos.tobytes(), 34962)
            ap = self._acc(vp, 5126, pos.shape[0], "VEC3", min=[float(x) for x in pos.min(axis=0)], max=[float(x) for x in pos.max(axis=0)])
            vuv = self._view(uv.tobytes(), 34962)
            auv = self._acc(vuv, 5126, uv.shape[0], "VEC2")
            vc = self._view(col.tobytes(), 34962)
            ac = self._acc(vc, 5121, col.shape[0], "VEC4", normalized=True)
            vi = self._view(idx.tobytes(), 34963)
            ai = self._acc(vi, 5125 if idx.dtype == np.uint32 else 5123, idx.shape[0], "SCALAR")
            prims.append({"attributes": {"POSITION": ap, "TEXCOORD_0": auv, "COLOR_0": ac}, "indices": ai, "material": LAYER_ID[name], "mode": 4})

        def unlit_mat(name, extra=None, **pbr):
            m = {"name": name, "pbrMetallicRoughness": pbr, "extensions": {"KHR_materials_unlit": {}}}
            if extra:
                m.update(extra)
            return m

        mats = []
        mats.append(unlit_mat("atlas_opaque", baseColorTexture={"index": 0}, metallicFactor=0.0, roughnessFactor=1.0))
        mats.append(unlit_mat("atlas_cutout", extra={"alphaMode": "MASK", "alphaCutoff": 0.5, "doubleSided": True}, baseColorTexture={"index": 0}, metallicFactor=0.0, roughnessFactor=1.0))
        mats.append(unlit_mat("atlas_glass", extra={"alphaMode": "BLEND", "doubleSided": True}, baseColorTexture={"index": 0}, metallicFactor=0.0, roughnessFactor=1.0))
        mats.append(unlit_mat("water", extra={"alphaMode": "BLEND", "doubleSided": True}, baseColorFactor=[0.055, 0.31, 0.32, 0.80], metallicFactor=0.0, roughnessFactor=0.3))
        gltf = {
            "asset": {"version": "2.0", "generator": "ImperialGarden GIS pipeline (baked vanilla 1.21.4 models + atlas)"},
            "extensionsUsed": ["KHR_materials_unlit"],
            "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "garden_tile"}],
            "meshes": [{"name": "garden_tile", "primitives": prims}],
            "materials": mats,
            "textures": [{"sampler": 0, "source": 0}],
            "images": [{"uri": atlas_uri}],
            "samplers": [{"magFilter": 9728, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
            "accessors": self.accessors, "bufferViews": self.views, "buffers": [{"byteLength": len(self.buf)}],
        }
        jb = json.dumps(gltf, separators=(",", ":")).encode("utf8")
        jb += b" " * ((-len(jb)) % 4)
        bb = bytes(self.buf)
        bb += b"\x00" * ((-len(bb)) % 4)
        total = 12 + 8 + len(jb) + 8 + len(bb)
        out = bytearray()
        out += struct.pack("<4sII", b"glTF", 2, total)
        out += struct.pack("<I4s", len(jb), b"JSON") + jb
        out += struct.pack("<I4s", len(bb), b"BIN\x00") + bb
        return bytes(out)


def new_accum():
    return {"pos": [], "uv": [], "col": [], "idx": [], "nvt": [], "nquad": 0}


def mesh_tile(a, cls_arr, compiled, tz, tx, dry=False):
    """Mesh one square tile; returns (glb_bytes or None, stats dict)."""
    D, HH, WW = a.shape
    Z0 = tz * TILE_BLOCKS; Z1 = min(HH, Z0 + TILE_BLOCKS)
    X0 = tx * TILE_BLOCKS; X1 = min(WW, X0 + TILE_BLOCKS)
    h = Z1 - Z0; w = X1 - X0
    sub = np.array(a[:, Z0:Z1, X0:X1])           # (depth, h, w) uint8 copy
    idx_nz = np.argwhere(sub > 0)                  # (M,3) [iy, lz, lx]
    if idx_nz.size == 0:
        return None, {"tile": [tz, tx], "quads": 0, "triangles": 0}
    vals = sub[idx_nz[:, 0], idx_nz[:, 1], idx_nz[:, 2]]
    # padded neighbour-class volume for this tile; outside world = opaque, above world top = air
    pad = np.ones((D + 2, h + 2, w + 2), dtype=np.uint8)
    pad[1:D + 1, 1:h + 1, 1:w + 1] = cls_arr[sub]
    pad[D + 1, :, :] = 0
    # z borders
    if Z0 > 0:
        pad[1:D + 1, 0, 1:w + 1] = cls_arr[np.array(a[:, Z0 - 1, X0:X1])]
    if Z1 < HH:
        pad[1:D + 1, h + 1, 1:w + 1] = cls_arr[np.array(a[:, Z1, X0:X1])]
    # x borders
    if X0 > 0:
        pad[1:D + 1, 1:h + 1, 0] = cls_arr[np.array(a[:, Z0:Z1, X0 - 1])]
    if X1 < WW:
        pad[1:D + 1, 1:h + 1, w + 1] = cls_arr[np.array(a[:, Z0:Z1, X1])]
    del sub

    acc = {name: new_accum() for name in LAYERS}
    states = np.unique(vals)
    # group indices once by state to avoid repeated full scans
    order = np.argsort(vals, kind="stable")
    vals_sorted = vals[order]
    idx_sorted = idx_nz[order]
    boundaries = np.flatnonzero(np.diff(vals_sorted)) + 1
    starts = np.concatenate(([0], boundaries)); ends = np.concatenate((boundaries, [len(vals_sorted)]))
    for st_i, st in enumerate(states):
        s = int(st)
        P = idx_sorted[starts[st_i]:ends[st_i]]            # (N,3) [iy, lz, lx]
        c = int(cls_arr[s])
        if c == 0:
            continue
        items = compiled[str(s)]
        occ = np.array(OCCLUDERS.get(c, [1]), dtype=np.uint8)
        gx = X0 + P[:, 2]; gy = P[:, 0] + 1; gz = Z0 + P[:, 1] - HH
        for qi, it in enumerate(items):
            cull = it["cull"]
            if cull is None:
                sel = None
            else:
                dy, dz, dx = cull
                ncls = pad[P[:, 0] + 1 + dy, P[:, 1] + 1 + dz, P[:, 2] + 1 + dx]
                keep = ~np.isin(ncls, occ)
                if not keep.any():
                    continue
                sel = keep
            nq = int(sel.sum()) if sel is not None else P.shape[0]
            if dry:
                L = acc[it["layer"]]
                L["nquad"] += nq; L["nvt"].append(nq * 4)
                continue
            px = gx[sel] if sel is not None else gx
            py = gy[sel] if sel is not None else gy
            pz = gz[sel] if sel is not None else gz
            corners = it["_corners"]; uvs = it["_uv4"]; col4 = it["_col4"]
            pos = np.empty((nq, 4, 3), dtype=np.float32)
            pos[:, :, 0] = px[:, None] + corners[None, :, 0]
            pos[:, :, 1] = py[:, None] + corners[None, :, 1]
            pos[:, :, 2] = pz[:, None] + corners[None, :, 2]
            L = acc[it["layer"]]
            L["pos"].append(pos.reshape(-1, 3))
            L["uv"].append(np.broadcast_to(uvs[None, :, :], (nq, 4, 2)).reshape(-1, 2))
            L["col"].append(np.broadcast_to(col4[None, None, :], (nq, 4, 4)).reshape(-1, 4))
            base = L["nquad"] * 4 + np.arange(nq, dtype=np.uint32) * 4
            pat = np.array([0, 1, 2, 0, 2, 3], dtype=np.uint32)
            L["idx"].append((base[:, None] + pat[None, :]).ravel())
            L["nquad"] += nq
    stats = {"tile": [tz, tx], "bounds_blocks_e": [int(X0), int(X1)], "bounds_blocks_n_equiv": [int(HH - Z1), int(HH - Z0)], "layers": {}, "quads": 0}
    for name in LAYERS:
        L = acc[name]
        stats["layers"][name] = int(L["nquad"])
        stats["quads"] += int(L["nquad"])
    stats["triangles"] = stats["quads"] * 2
    if dry or stats["quads"] == 0:
        return None, stats
    layers = {}
    for name in LAYERS:
        L = acc[name]
        if L["nquad"] == 0:
            layers[name] = {"nquad": 0}
            continue
        layers[name] = {"pos": np.concatenate(L["pos"]), "uv": np.concatenate(L["uv"]), "col": np.concatenate(L["col"]), "idx": np.concatenate(L["idx"]), "nquad": L["nquad"]}
    wtr = GlbWriter(layers)
    glb = wtr.build()
    stats["glb_bytes"] = len(glb)
    return glb, stats


def prepare_compiled():
    d = pickle.loads((DATA / "compiled_quads.pkl").read_bytes())
    compiled = {}
    for k, items in d["quads"].items():
        for it in items:
            it["_corners"] = np.array(it["v"], dtype=np.float32)
            it["_uv4"] = np.array(it["uv"], dtype=np.float32)
            it["_col4"] = np.array(it["col"], dtype=np.uint8)
        compiled[k] = items
    return compiled


def worker_init(site_path):
    global _A, _CLS, _COMPILED
    _A = np.load(site_path, mmap_mode="r")
    import json as _json
    meta = _json.loads((DATA / "world_meta.json").read_text(encoding="utf8"))
    _CLS = class_array(meta["palette"])
    _COMPILED = prepare_compiled()


def worker_run(task):
    tz, tx, outdir = task
    t0 = time.time()
    glb, stats = mesh_tile(_A, _CLS, _COMPILED, tz, tx, dry=False)
    name = f"t{tz:02d}_{tx:02d}.glb"
    if glb is not None:
        (Path(outdir) / name).write_bytes(glb)
        stats["file"] = name
    stats["sec"] = round(time.time() - t0, 2)
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--site", default=str(SITE_DEFAULT))
    ap.add_argument("--out", default=str(TILES))
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--only", default=None, help="tz,tx for a single tile")
    ap.add_argument("--stats", default=str(DATA / "build_stats.json"))
    args = ap.parse_args()
    meta = json.loads((DATA / "world_meta.json").read_text(encoding="utf8"))
    compiled = prepare_compiled()
    TILES.mkdir(exist_ok=True)
    Path(args.out).mkdir(parents=True, exist_ok=True)
    nt = math.ceil(meta["array_shape_yzx"][2] / TILE_BLOCKS)
    tiles = [(tz, tx) for tz in range(nt) for tx in range(nt)]
    if args.only:
        tz, tx = [int(x) for x in args.only.split(",")]
        tiles = [(tz, tx)]
    t_start = time.time()
    if args.dry:
        a = np.load(args.site, mmap_mode="r")
        cls_arr = class_array(meta["palette"])
        all_stats = []
        tot = 0; lay = {n: 0 for n in LAYERS}
        for tz, tx in tiles:
            _, st = mesh_tile(a, cls_arr, compiled, tz, tx, dry=True)
            all_stats.append(st); tot += st["quads"]
            for n in LAYERS:
                lay[n] += st["layers"].get(n, 0)
            if st["quads"]:
                print(f"  dry t{tz:02d}_{tx:02d} quads={st['quads']} {st['layers']}", flush=True)
        dt = time.time() - t_start
        print(f"DRY total quads={tot} triangles={tot*2} layers={lay} est raw glb(120B/quad)={tot*120/1e6:.1f} MB time={dt:.1f}s")
        if not args.only:
            (DATA / "dryrun_stats.json").write_text(json.dumps({"total_quads": tot, "layers": lay, "tiles": all_stats}, indent=1), encoding="utf8")
        return
    if args.workers and args.workers > 1:
        import multiprocessing as mp
        ctx = mp.get_context("spawn")
        tasks = [(tz, tx, args.out) for tz, tx in tiles]
        results = []
        with ctx.Pool(args.workers, initializer=worker_init, initargs=(args.site,)) as pool:
            for i, st in enumerate(pool.imap_unordered(worker_run, tasks), 1):
                results.append(st)
                if i % 10 == 0 or i == len(tasks):
                    print(f"  [{i}/{len(tasks)}] last={st.get('file')} quads={st['quads']} {st.get('sec')}s elapsed={time.time()-t_start:.0f}s", flush=True)
    else:
        a = np.load(args.site, mmap_mode="r")
        cls_arr = class_array(meta["palette"])
        results = []
        for i, (tz, tx) in enumerate(tiles, 1):
            glb, st = mesh_tile(a, cls_arr, compiled, tz, tx, dry=False)
            if glb is not None:
                name = f"t{tz:02d}_{tx:02d}.glb"
                (Path(args.out) / name).write_bytes(glb)
                st["file"] = name
            results.append(st)
            print(f"  [{i}/{len(tiles)}] t{tz:02d}_{tx:02d} quads={st['quads']} {st['layers']} bytes={st.get('glb_bytes',0)} {time.time()-t_start:.0f}s", flush=True)
    results.sort(key=lambda s: tuple(s["tile"]))
    total_q = sum(r["quads"] for r in results)
    total_b = sum(r.get("glb_bytes", 0) for r in results)
    lay = {n: sum(r["layers"].get(n, 0) for r in results) for n in LAYERS}
    summary = {"source": args.site, "world": meta.get("world", "Qionghua45"), "tile_blocks": TILE_BLOCKS, "tiles": len([r for r in results if r["quads"] > 0]), "empty_tiles": len([r for r in results if r["quads"] == 0]), "quads": total_q, "triangles": total_q * 2, "layers_quads": lay, "glb_bytes": total_b, "seconds": round(time.time() - t_start, 1), "results": results}
    Path(args.stats).write_text(json.dumps(summary, indent=1), encoding="utf8")
    print(f"DONE tiles={summary['tiles']} quads={total_q} triangles={total_q*2} layers={lay} glb={total_b/1e6:.1f} MB time={summary['seconds']}s", flush=True)


if __name__ == "__main__":
    main()
