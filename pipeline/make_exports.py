"""Write vector/data companion exports for GIS use:
 - exports/qionghua_buildings.geojson : 44 building points in WGS84 at the configured virtual anchor
 - exports/qionghua_palette.csv       : full palette with counts + render class
"""
import sys, json, math, csv
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "pipeline"))
from classification import class_array, CLASS_NAMES

DATA = HERE / "data"; OUT = HERE / "exports"; OUT.mkdir(exist_ok=True)
A = 6378137.0; F = 1 / 298.257223563
E2 = F * (2 - F)

meta = json.loads((DATA / "world_meta.json").read_text(encoding="utf8"))
geo = json.loads((DATA / "georef.json").read_text(encoding="utf8"))
lat0 = math.radians(geo["latitude_deg"]); lon0 = math.radians(geo["longitude_deg"]); h0 = geo["height_m"]
sl, cl = math.sin(lat0), math.cos(lat0); so, co = math.sin(lon0), math.cos(lon0)
Nrad = A / math.sqrt(1 - E2 * sl * sl)
Ox = (Nrad + h0) * cl * co; Oy = (Nrad + h0) * cl * so; Oz = (Nrad * (1 - E2) + h0) * sl
east = (-so, co, 0.0); north = (-sl * co, -sl * so, cl); up = (cl * co, cl * so, sl)


def enu_to_ecef(e, n, u):
    return (Ox + east[0] * e + north[0] * n + up[0] * u,
            Oy + east[1] * e + north[1] * n + up[1] * u,
            Oz + east[2] * e + north[2] * n + up[2] * u)


def ecef_to_geodetic(x, y, z):
    lon = math.atan2(y, x)
    p = math.hypot(x, y)
    b = A * math.sqrt(1 - E2)
    ep2 = (A * A - b * b) / (b * b)
    th = math.atan2(z * A, p * b)
    lat = math.atan2(z + ep2 * b * math.sin(th) ** 3, p - E2 * A * math.cos(th) ** 3)
    for _ in range(3):
        N = A / math.sqrt(1 - E2 * math.sin(lat) ** 2)
        lat = math.atan2(z + E2 * N * math.sin(lat), p)
    N = A / math.sqrt(1 - E2 * math.sin(lat) ** 2)
    h = p / math.cos(lat) - N
    return math.degrees(lat), math.degrees(lon), h


features = []
for b in meta["buildings"]:
    x, y, z = b["position"]
    e = x + 456; n = 456 - z; u = y + 64
    X, Y, Z = enu_to_ecef(e, n, u)
    lat, lon, h = ecef_to_geodetic(X, Y, Z)
    features.append({
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [round(lon, 8), round(lat, 8), round(h, 3)]},
        "properties": {
            "number": b["number"], "name": b["name"], "style": b.get("style"), "levels": b.get("levels"),
            "size_ew_blocks": b["size"][0], "size_ns_blocks": b["size"][1],
            "mc_world_x": x, "mc_world_y_base": y, "mc_world_z": z,
            "local_east_m": e, "local_north_m": n, "local_up_m": u,
            "nominal_m_per_block": geo["nominal_meters_per_block"],
        },
    })
fc = {"type": "FeatureCollection", "name": "qionghua_buildings", "crs_note": "WGS84 geographic, virtual anchor (see data/georef.json); not a survey location", "features": features}
(OUT / "qionghua_buildings.geojson").write_text(json.dumps(fc, ensure_ascii=False, indent=1), encoding="utf8")

pal = meta["palette"]; cls = class_array(pal)
a = np.load(meta["source_npy"], mmap_mode="r")
counts = np.bincount(a.ravel(), minlength=len(pal))
with open(OUT / "qionghua_palette.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["palette_index", "block_state", "render_class", "voxel_count"])
    for i, (p, c) in enumerate(zip(pal, counts)):
        w.writerow([i, p, CLASS_NAMES[int(cls[i])], int(c)])
print("buildings", len(features), "palette rows", len(pal), "total voxels", int(counts.sum()), "nonair", int(counts[1:].sum()))
