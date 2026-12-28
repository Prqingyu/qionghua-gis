"""Extract conversion metadata (palette, normalised building index) from the latest/selected save.

Usage: python pipeline/extract_meta.py [--version 45]
Read-only against E:\\mcbuild; writes data/world_meta.json.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from automation import qsave

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", type=int, default=None)
    args = ap.parse_args()
    v = args.version or qsave.latest()
    aud, site, audit_path = qsave.load(v)
    buildings = qsave.normalise_buildings(aud)
    out = {
        "world": f"Qionghua{v}",
        "version": v,
        "source_npy": str(site).replace("\\", "/"),
        "source_audit": str(audit_path),
        "source_sha256": aud["sha256"],
        "array_shape_yzx": aud["shape"],
        "nonair": aud["nonair"],
        "palette": aud["palette"],
        "buildings": buildings,
        "roofs": aud.get("roofs", []),
    }
    out_p = ROOT / "data" / "world_meta.json"
    out_p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8")
    print("Qionghua", v, "palette", len(aud["palette"]), "buildings", len(buildings), "shape", aud["shape"], "nonair", aud["nonair"])

if __name__ == "__main__":
    main()
