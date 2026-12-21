"""Write ArcGIS zone index CSV + a 5x5 zone guide image (north up, west left)."""
import json, csv
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "arcgis" / "_work_zones"
meta = json.loads((ROOT / "data/world_meta.json").read_text(encoding="utf8"))
zones = []
for z in range(25):
    r, c = divmod(z, 5)
    j = json.loads((WORK / f"zone{r:02d}_{c:02d}.json").read_text(encoding="utf8"))
    zx0 = c * 192; zx1 = min(912, zx0 + 192); zz0 = r * 192; zz1 = min(912, zz0 + 192)
    zones.append({"zone": z, "row": r, "col": c, "feature_class": j["name"], "triangles": j["tris"], "vertices": j["vertices"],
                  "array_x": [zx0, zx1], "array_z": [zz0, zz1],
                  "world_x": [zx0 - 456, zx1 - 456], "world_z": [zz0 - 456, zz1 - 456],
                  "projected_x": [500000 + zx0, 500000 + zx1], "projected_y": [4400000 + (912 - zz1), 4400000 + (912 - zz0)],
                  "buildings": []})
by = {(z["row"], z["col"]): z for z in zones}
for b in meta["buildings"]:
    x, y, zz = b["position"]
    c = min(4, max(0, int((x + 456) // 192))); r = min(4, max(0, int((zz + 456) // 192)))
    by[(r, c)]["buildings"].append(b["name"])
with open(ROOT / "arcgis" / "zones_index.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["feature_class", "grid_row_from_north", "grid_col_from_west", "triangles", "vertices", "world_x_min", "world_x_max", "world_z_min", "world_z_max", "utm_x_min", "utm_x_max", "utm_y_min", "utm_y_max", "buildings"])
    for z in zones:
        w.writerow([z["feature_class"], z["row"], z["col"], z["triangles"], z["vertices"], z["world_x"][0], z["world_x"][1], z["world_z"][0], z["world_z"][1], z["projected_x"][0], z["projected_x"][1], z["projected_y"][0], z["projected_y"][1], "、".join(z["buildings"])])

W, H = 1800, 1960
im = Image.new("RGB", (W, H), "#0b1117"); d = ImageDraw.Draw(im)
try:
    f_title = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 38)
    f_sub = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 18)
    f_z = ImageFont.truetype(r"C:\Windows\Fonts\consolab.ttf", 21)
    f_num = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 17)
    f_coord = ImageFont.truetype(r"C:\Windows\Fonts\consola.ttf", 14)
    f_b = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 17)
    f_small = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 14)
except Exception:
    f_title = f_sub = f_z = f_num = f_coord = f_b = f_small = ImageFont.load_default()

def text(x, y, s, font, fill): d.text((x, y), s, font=font, fill=fill)
def wrap(s, font, maxw):
    lines = []; cur = ""
    for ch in s:
        if d.textlength(cur + ch, font=font) > maxw:
            lines.append(cur); cur = ch
        else: cur += ch
    if cur: lines.append(cur)
    return lines

text(56, 34, "琼华宫 · ArcScene 10.8 分区索引", f_title, "#f5f8fa")
text(58, 94, "25 个 MultiPatch 要素类  ｜  每格 192 × 192 格、全分辨率不降采样  ｜  上北下南、左西右东", f_sub, "#9fb2bf")
text(58, 122, "行 R0 → R4 由北到南；列 C0 → C4 由西到东。在 ArcScene 中 Add Data 选 Qionghua_ArcScene10.8.gdb 内对应要素类。", f_small, "#6f8796")

x0, y0, cell, gap = 56, 165, 320, 13
for z in zones:
    r, c = z["row"], z["col"]
    x = x0 + c * (cell + gap); y = y0 + r * (cell + gap)
    hot = bool(z["buildings"])
    bg = "#18231d" if hot else "#10171d"
    d.rectangle([x, y, x + cell, y + cell], fill=bg, outline="#000000", width=4)
    d.rectangle([x + 4, y + 4, x + cell - 4, y + cell - 4], outline="#2e404c", width=2)
    accent = "#ffd166" if len(z["buildings"]) >= 4 else ("#63e6d2" if hot else "#455966")
    d.rectangle([x + 4, y + 4, x + 22, y + 8], fill=accent)
    text(x + 14, y + 18, f"{z['feature_class']}", f_z, "#f1f6f8")
    text(x + 14, y + 47, f"R{r} · C{c}   {z['triangles'] / 1e4:.1f} 万三角", f_num, "#8fa4b2")
    text(x + 14, y + 72, f"X {z['world_x'][0]}…{z['world_x'][1]}  Z {z['world_z'][0]}…{z['world_z'][1]}", f_coord, "#5f7786")
    if z["buildings"]:
        names = z["buildings"]
        # 2-3 compact lines
        lines = []; cur = ""
        for n in names:
            if d.textlength(cur + ("、" if cur else "") + n, font=f_b) > cell - 30:
                lines.append(cur); cur = n
            else:
                cur = (cur + "、" if cur else "") + n
        if cur: lines.append(cur)
        for i, ln in enumerate(lines[:4]):
            text(x + 14, y + 110 + i * 31, ln, f_b, "#d9e5eb")
        if len(lines) > 4:
            text(x + 14, y + 110 + 4 * 31, "…", f_b, "#d9e5eb")
    else:
        text(x + 14, y + 120, "山体 · 林地 · 滨水", f_num, "#526977")
        text(x + 14, y + 150, "无建筑（自然地表）", f_small, "#40535f")

text(58, H - 42, "坐标系：WGS 1984 UTM Zone 50N（EPSG:32650）；X = 500000 + 本地东向米，Y = 4400000 + 本地北向米，Z = 名义米。", f_small, "#6f8796")
im.save(ROOT / "arcgis" / "zones_guide.png", optimize=True)
print("wrote", ROOT / "arcgis" / "zones_guide.png", (ROOT / "arcgis" / "zones_guide.png").stat().st_size)
