"""Extract the conversion metadata (palette, building index) from the ImperialGarden audit.

Read-only against E:\\mcbuild. Writes small JSON copies into this project's data/ folder.
"""
import json, sys
from pathlib import Path

SRC = Path(r"E:\mcbuild\ImperialGarden\outputs\Tianque29\audit.json")
HERE = Path(__file__).resolve().parent.parent
DATA = HERE / "data"
DATA.mkdir(exist_ok=True)
aud = json.loads(SRC.read_text(encoding="utf8"))
out = {
    "world": "Qionghua29",
    "source_npy": "E:/mcbuild/ImperialGarden/.local/site29.npy",
    "source_audit": str(SRC),
    "source_sha256": aud["sha256"],
    "array_shape_yzx": aud["shape"],
    "nonair": aud["nonair"],
    "palette": aud["palette"],
    "buildings": aud["buildings"],
    "roofs": aud["roofs"],
}
(DATA / "world_meta.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8")
print("palette", len(aud["palette"]), "buildings", len(aud["buildings"]), "shape", aud["shape"], "nonair", aud["nonair"])
print("wrote", DATA / "world_meta.json")
