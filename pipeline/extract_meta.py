"""Extract the conversion metadata (palette, 56-building index) from Qionghua36.

Read-only against E:\\mcbuild. Writes small JSON copies into this project's data/ folder.
The twelve northern village buildings have position records but no index-card
size/style in audit.json; fill those viewer/export fields from the geometry in
E:\\mcbuild\\ImperialGarden\\village34.py (courtyard extents and hall roof extents).
"""
import json
from pathlib import Path

SRC = Path(r"E:\mcbuild\ImperialGarden\outputs\Tianque36\audit.json")
NAMES = Path(r"E:\mcbuild\ImperialGarden\outputs\atlas29\buildings.json")
HERE = Path(__file__).resolve().parent.parent
DATA = HERE / "data"
DATA.mkdir(exist_ok=True)
aud = json.loads(SRC.read_text(encoding="utf8"))
public_names = {int(b["id"]): b["name"] for b in json.loads(NAMES.read_text(encoding="utf8"))}
village = {
    "西上院": (31, 27, "home"), "西中院": (31, 27, "home"), "西下院": (31, 27, "home"),
    "东上院": (31, 27, "home"), "东中院": (31, 27, "home"), "东下院": (31, 27, "home"),
    "食堂": (35, 21, "dining"), "库房": (27, 17, "store"), "井院": (24, 24, "well"),
    "西圃": (21, 15, "garden"), "东圃": (21, 15, "garden"), "晒场": (21, 15, "yard"),
}
buildings = []
for b in aud["buildings"]:
    b = dict(b)
    b["name"] = public_names.get(int(b["number"]), b["name"])
    if "size" not in b:
        w, d, style = village.get(b["name"], (24, 22, "village"))
        b["size"] = [w, d]
        b["style"] = style
        b["levels"] = 1
    buildings.append(b)
out = {
    "world": "Qionghua36",
    "source_npy": "E:/mcbuild/ImperialGarden/.local/site36.npy",
    "source_audit": str(SRC),
    "source_sha256": aud["sha256"],
    "array_shape_yzx": aud["shape"],
    "nonair": aud["nonair"],
    "palette": aud["palette"],
    "buildings": buildings,
    "roofs": aud["roofs"],
}
(DATA / "world_meta.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8")
print("palette", len(aud["palette"]), "buildings", len(buildings), "shape", aud["shape"], "nonair", aud["nonair"])
print("wrote", DATA / "world_meta.json")
