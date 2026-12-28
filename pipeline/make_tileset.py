"""Build tileset.json (3D Tiles 1.1, glTF content, ENU local frame anchored on WGS84 ellipsoid)."""
import json, math, argparse, time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
DATA = HERE / "data"
WGS84_A = 6378137.0
WGS84_F = 1 / 298.257223563


def enu_to_ecef_matrix(lat_deg, lon_deg, h):
    lat = math.radians(lat_deg); lon = math.radians(lon_deg)
    e2 = WGS84_F * (2 - WGS84_F)
    sinlat, coslat = math.sin(lat), math.cos(lat)
    sinlon, coslon = math.sin(lon), math.cos(lon)
    N = WGS84_A / math.sqrt(1 - e2 * sinlat * sinlat)
    X = (N + h) * coslat * coslon
    Y = (N + h) * coslat * sinlon
    Z = (N * (1 - e2) + h) * sinlat
    east = (-sinlon, coslon, 0.0)
    north = (-sinlat * coslon, -sinlat * sinlon, coslat)
    up = (coslat * coslon, coslat * sinlon, sinlat)
    origin = (X, Y, Z)
    # column-major 4x4 for 3D Tiles
    return [east[0], east[1], east[2], 0,
            north[0], north[1], north[2], 0,
            up[0], up[1], up[2], 0,
            origin[0], origin[1], origin[2], 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lat", type=float, default=None)
    ap.add_argument("--lon", type=float, default=None)
    ap.add_argument("--height", type=float, default=None)
    args = ap.parse_args()
    georef = json.loads((DATA / "georef.json").read_text(encoding="utf8"))
    meta = json.loads((DATA / "world_meta.json").read_text(encoding="utf8"))
    world = meta.get("world", "Qionghua45")
    lat = args.lat if args.lat is not None else georef["latitude_deg"]
    lon = args.lon if args.lon is not None else georef["longitude_deg"]
    h = args.height if args.height is not None else georef["height_m"]
    stats = json.loads((DATA / "build_stats.json").read_text(encoding="utf8"))
    mat = enu_to_ecef_matrix(lat, lon, h)
    # 3D Tiles z-up local ENU: E=east, N=north, U=up.
    depth = int(meta["array_shape_yzx"][0])
    U0, U1 = 1.0, float(depth + 1)
    uc, uh = (U0 + U1) / 2, (U1 - U0) / 2
    children = []
    for r in stats["results"]:
        if r["quads"] == 0 or "file" not in r:
            continue
        tz, tx = r["tile"]
        X0, X1 = r["bounds_blocks_e"]
        N0, N1 = r["bounds_blocks_n_equiv"]
        cx, cy = (X0 + X1) / 2, (N0 + N1) / 2
        hx, hy = (X1 - X0) / 2, (N1 - N0) / 2
        children.append({
            "boundingVolume": {"box": [cx, cy, uc, hx, 0, 0, 0, hy, 0, 0, 0, uh]},
            "geometricError": 0,
            "refine": "ADD",
            "content": {"uri": "tiles/" + r["file"]},
            "extras": {"tile": [tz, tx], "quads": r["quads"], "triangles": r["quads"] * 2, "bytes": r.get("glb_bytes", 0)},
        })
    tileset = {
        "asset": {"version": "1.1", "generator": "ImperialGarden GIS pipeline", "gltfUpAxis": "Y"},
        "geometricError": 1024,
        "root": {
            "boundingVolume": {"box": [456, 456, uc, 456, 0, 0, 0, 456, 0, 0, 0, uh]},
            "geometricError": 512,
            "refine": "ADD",
            "transform": mat,
            "children": children,
            "extras": {
                "title": f"琼华宫 · 瀛台（ImperialGarden {world}）",
                "note": "Virtual scene anchored at a symbolic WGS84 location; 1 MC block = 1 m nominal; no survey georeference.",
                "anchor": {"latitude_deg": lat, "longitude_deg": lon, "height_m": h},
                "localAxes": {"E": "MC x + 456", "N": "912 - MC z index", "U": "MC y + 64"},
                "voxels": {"shape_yzx": meta["array_shape_yzx"], "nonair": meta["nonair"], "block_palette_states": len(meta["palette"])},
                "mesh": {"quads": stats["quads"], "triangles": stats["triangles"], "layers_quads": stats["layers_quads"], "tiles": len(children), "glb_bytes": stats["glb_bytes"]},
                "source": {"save": f"{world} (Java 1.21.4, DataVersion 4189)", "array": meta["source_npy"], "audit_sha256": meta["source_sha256"]},
                "licenseNote": "Block textures are from the locally installed Minecraft 1.21.4 client (Mojang). For private study/research use; do not redistribute the atlas or derivative tiles publicly without checking Mojang's asset terms.",
            },
        },
    }
    (HERE / "tileset.json").write_text(json.dumps(tileset, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    print("tileset.json written:", len(children), "children,", (HERE / "tileset.json").stat().st_size, "bytes")
    print("anchor", lat, lon, h)


if __name__ == "__main__":
    main()
