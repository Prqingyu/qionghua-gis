# -*- coding: utf-8 -*-
"""Build the interactive 2D atlas assets and update its static page.

Outputs (into the qionghua-atlas working tree):
  map.png / plan.png / buildings.json / names.js
  index.html version + building count + auto current-release brief
  Qionghua45 curated gallery (only on the first 45 run)
The top-down map uses the same semantic colours as the original atlas, while
the formal plan is laid out with two index columns so 83 buildings fit.
"""
from __future__ import annotations
import argparse
import json
import re
import shutil
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from automation import qsave

SRC = Path(r"E:\mcbuild\ImperialGarden")
DEFAULT_OUT = ROOT.parent / "_gh" / "qionghua-atlas"
FONT = "C:/Windows/Fonts/msyh.ttc"


def colour_for(s: str):
    c = (191, 187, 170)
    if any(x in s for x in ("water", "ice")):
        c = (96, 151, 155)
    if any(x in s for x in ("leaves", "grass", "moss", "azalea", "fern", "bamboo[")):
        c = (105, 139, 105)
    if any(x in s for x in ("stone", "tuff", "andesite", "cobble", "deepslate")):
        c = (170, 171, 157)
    if any(x in s for x in ("bamboo_planks", "yellow", "gold", "sandstone")):
        c = (202, 169, 92)
    if any(x in s for x in ("mangrove", "bricks", "terracotta")):
        c = (157, 95, 73)
    if any(x in s for x in ("warped", "prismarine")):
        c = (70, 125, 120)
    if "stairs" in s:
        c = (225, 204, 154)
    return c


def build_map(audit, grid, out: Path):
    h, w = grid.shape[1:]
    pal = audit["palette"]
    cols = np.array([colour_for(s) for s in pal], dtype=np.float32)
    cols[0] = (239, 235, 221)
    top = np.zeros((h, w), dtype=np.uint16)
    height = np.zeros((h, w), dtype=np.int16)
    visible = np.array([not m.startswith(("air", "light[")) for m in pal])
    for y, layer in enumerate(grid):
        m = visible[layer]
        top[m] = layer[m]
        height[m] = y - 63
    shade = np.clip(1 + .065 * (height - np.roll(height, 1, 0)) + .05 * (height - np.roll(height, 1, 1)), .68, 1.12)
    im = Image.fromarray(np.clip(cols[top] * shade[:, :, None], 0, 255).astype("uint8"))
    im = im.resize((2736, 2736), Image.Resampling.NEAREST)
    im.save(out / "map.png")
    return im


def build_plan(audit, buildings, im: Image.Image, out: Path, version: int):
    canvas = Image.new("RGB", (3900, 3100), (246, 244, 232))
    canvas.paste(im, (100, 190))
    d = ImageDraw.Draw(canvas)
    f = lambda n: ImageFont.truetype(FONT, n)
    d.text((100, 45), "琼华宫 · 总平面图", font=f(72), fill="#273e39")
    d.text((105, 135), f"场地俯视  /  坐标单位：方块  /  数据版本 {version}", font=f(28), fill="#63766b")
    # grid & coordinates
    for coord in range(-400, 401, 100):
        p = 100 + (coord + 456) * 3
        q = 190 + (coord + 456) * 3
        d.line((p, 190, p, 2926), fill=(210, 215, 202), width=1)
        d.line((100, q, 2836, q), fill=(210, 215, 202), width=1)
        d.text((p - 25, 159), str(coord), font=f(24), fill="#5c7068")
        d.text((20, q - 10), str(coord), font=f(24), fill="#5c7068")
    for b in buildings:
        x, _, z = b["position"]
        px = 100 + (x + 456) * 3
        pz = 190 + (z + 456) * 3
        d.ellipse((px - 21, pz - 21, px + 21, pz + 21), fill="#f7f0d8", outline="#8c4638", width=3)
        d.text((px, pz), f"{int(b['number']):02d}", font=f(19), fill="#6b332b", anchor="mm")
    # index panel — two columns of up to 43 rows for the larger 45 release
    d.line((2890, 190, 2890, 2926), fill=(210, 215, 202), width=2)
    d.text((2930, 190), "建筑索引", font=f(46), fill="#273e39")
    d.text((2930, 250), f'共 {len(buildings)} 处', font=f(24), fill="#73857a")
    ncols = 2 if len(buildings) > 56 else 1
    per = (len(buildings) + ncols - 1) // ncols
    col_x = [2940, 3420]
    top_row, step = 350, 29
    for ci in range(ncols):
        cx = col_x[ci]
        d.text((cx + 35, 300), "编号", font=f(21), fill="#73857a", anchor="ra")
        d.text((cx + 46, 300), "名称", font=f(21), fill="#73857a")
        d.text((cx + 290, 300), "X", font=f(21), fill="#73857a", anchor="ra")
        d.text((cx + 385, 300), "Z", font=f(21), fill="#73857a", anchor="ra")
    d.line((2930, 338, 3860, 338), fill=(196, 204, 191), width=2)
    for i, b in enumerate(buildings):
        ci, ri = divmod(i, per)
        cx = col_x[ci]
        yy = top_row + ri * step
        if i % 2 == 0:
            d.rectangle((cx - 15, yy + 2, cx + 415, yy + 29), fill=(239, 236, 224))
        x, _, z = b["position"]
        d.text((cx + 35, yy + 2), f"{int(b['number']):02d}", font=f(21), fill="#8c4638", anchor="ra")
        d.text((cx + 46, yy + 2), b["name"], font=f(21), fill="#354d44")
        d.text((cx + 290, yy + 2), str(x), font=f(21), fill="#52685d", anchor="ra")
        d.text((cx + 385, yy + 2), str(z), font=f(21), fill="#52685d", anchor="ra")
    last_row_bottom = top_row + per * step + 8
    d.line((2930, last_row_bottom + 8, 3860, last_row_bottom + 8), fill=(196, 204, 191), width=2)
    d.text((2930, last_row_bottom + 28), "▲  北 / N", font=f(38), fill="#29483e")
    d.text((2930, last_row_bottom + 90), "上北下南 · X 向东 · Z 向南", font=f(24), fill="#61756a")
    d.text((100, 3000), "编号为建筑中心。网格间距 100 格。", font=f(25), fill="#63766b")
    d.text((3850, 3000), "Prqingyu", font=f(27), fill="#63766b", anchor="ra")
    canvas.save(out / "plan.png")


def world_title(version: int) -> str:
    p = SRC / f"install{version}.py"
    if p.exists():
        m = re.search(r"LevelName.*?['\"](琼华宫[^'\"]+)['\"]", p.read_text(encoding="utf8"))
        if m:
            return m.group(1)
    return f"琼华宫 {version}"


def auto_brief(audit, buildings, version: int, previous: int | None) -> str:
    prev_ids = set()
    if previous is not None:
        try:
            pa = qsave.load(previous)[0]
            prev_ids = {int(b["number"]) for b in pa.get("buildings", [])}
        except Exception:
            pass
    new = [b["name"] for b in buildings if int(b["number"]) not in prev_ids]
    title = world_title(version)
    shape = audit["shape"]
    base = f"卷{qsave.cn_number(version)} · {title.split('·')[-1].strip()}　｜　{len(buildings)} 处建筑与场地　｜　{shape[2]} × {shape[1]} m　｜　{audit['nonair']:,} 个非空气方块"
    if new:
        shown = "、".join(new[:16]) + ("…" if len(new) > 16 else "")
        base += f"　｜　本版新增：{shown}"
    return base


def curated_45(out: Path, src: Path):
    """Copy current render highlights and add a 45 gallery above the archive list."""
    is_file = out / "index.html"
    s = is_file.read_text(encoding="utf8")
    if 'data-q45-gallery="1"' in s:
        return
    picks = []
    for name, title, text in [
        ("main", "凌檐三层", "金瓦攒尖，首层到顶层檐宽依次为 45、39、33 格；首层地板 Y=44，顶饰 Y=118。"),
        ("wing", "风铃与斗拱", "青绿梁架配朱柱、格扇、悬铃和金饰，四角出檐挑向上层回廊。"),
        ("side", "木梯一侧", "西侧木梯从首层转折上到三层；41 格高处的转台连接回廊与中井。"),
        ("far", "丹霄殿远眺", "从中轴上段回望，凌檐三层在丹霄殿的屋脊之后露出金色塔身。"),
        ("axis", "御阶仰望", "沿中轴御阶向北，塔身三叠檐口在石阶尽端缓缓收分。"),
        ("front", "正面屋脊", "正面两坡与四角戗脊交接，朱柱和格扇退在深檐之下。"),
        ("sky", "俯瞰攒尖", "从东南上空看，层层檐口叠成一件完整的冠。"),
        ("gate", "阁前入口", "正门前的平台分向左右两侧门洞；门框、踏步和扶栏沿同一方向展开。"),
        ("inside", "中井悬印", "二层中井保留下行梯口，悬挂的金印落在几层廊台之间。"),
    ]:
        picks.append((src / "outputs/Tianque45" / f"{name}.png", f"tianshu45-{name}.webp", title, text))
    for name, title, text in [
        ("harbor", "归舟坞港埠", "客运栈桥和装卸区分开，货栈、吊架、候渡亭与双桅画舫隔水相望。"),
        ("herbs", "百草药坊", "西谷街沿等高线布置百草药坊、杏林学舍、松涧客舍与药圃。"),
        ("loom", "梭云织坊", "东谷街的织坊、木作坊和茶肆沿溪展开，屋舍与山道相接。"),
        ("tea", "竹西与听涛茶肆", "两处茶肆分别靠着西谷和东溪，成为行旅歇脚的两端。"),
        ("blossom", "鞍部神樱", "从栖霞寝堂北墙开出月门，接花下环道，东西山径由此穿过。"),
        ("peaks", "西山峰林", "四十五组高低不同的石柱在崖间留出狭谷与透景的空隙。"),
    ]:
        picks.append((src / "outputs/Tianque43" / f"{name}.png", f"gallery45-{name}.webp", title, text))
    arts = []
    for path, dest, title, text in picks:
        if not path.exists():
            continue
        Image.open(path).convert("RGB").save(out / dest, quality=87)
        arts.append(f'<article><h3>{title}</h3><p>{text}</p><a href="{dest}"><img src="{dest}" alt="{title}" loading="lazy"></a></article>')
    # replace the study section, keeping its previous gallery as the archive below new items
    m = re.search(r'<section id="study" hidden>(.*?)</section>', s, flags=re.S)
    if not m:
        return
    old = m.group(1)
    old_articles = "".join(re.findall(r'<article>.*?</article>', old, flags=re.S))
    new = ('<section id="study" hidden data-q45-gallery="1"><div class="bar"><h2>凌檐三层与山水新境</h2>'
           '<small>第 45 版 · 存档方块渲染</small></div>'
           '<p>凌檐三层按下行木梯、回廊与中井重排；后山东西谷街、港口泊舟、西山峰林、鞍部樱庭和东谷书坊一并开放。'
           '点击图片可放大，旧版图录保留在下方。</p>' + ''.join(arts) +
           '<h3 style="margin-top:34px">往期图录 · 卷三十六</h3>' + old_articles + '</section>')
    s = s[:m.start()] + new + s[m.end():]
    is_file.write_text(s, encoding="utf8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", type=int, default=None)
    ap.add_argument("--previous", type=int, default=None)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    v = args.version or qsave.latest()
    audit, site, _ = qsave.load(v)
    buildings = qsave.normalise_buildings(audit)
    out = Path(args.out)
    if not out.exists():
        raise SystemExit(f"missing target site checkout: {out}")
    grid = np.load(site, mmap_mode="r")
    im = build_map(audit, grid, out)
    build_plan(audit, buildings, im, out, v)
    pub = [{"id": int(b["number"]), "name": b["name"], "x": b["position"][0], "z": b["position"][2]} for b in buildings]
    bj = json.dumps(pub, ensure_ascii=False, indent=2)
    (out / "buildings.json").write_text(bj, encoding="utf8")
    (out / "names.js").write_text("window.buildings=" + bj + ";", encoding="utf8")
    # page metadata / version tokens
    idx = out / "index.html"
    s = idx.read_text(encoding="utf8")
    s = re.sub(r"山水图志　卷[^<]+", f"山水图志　卷{qsave.cn_number(v)}", s)
    s = re.sub(r"\?v=\d+", f"?v={v}", s)
    s = re.sub(r"第 \d+ 版", f"第 {v} 版", s)
    s = re.sub(r"\d+ 处建筑与场地", f"{len(buildings)} 处建筑与场地", s)
    if "#release-brief{" not in s:
        s = s.replace("</style>", "#release-brief{width:min(1380px,94%);margin:10px auto 0;padding:0 4px;color:#61736a;font-size:14px;line-height:1.6}\n</style>", 1)
    # insert/replace one auto-generated release brief under the header
    brief = auto_brief(audit, buildings, v, args.previous)
    if 'id="release-brief"' in s:
        s = re.sub(r'<p id="release-brief"[^>]*>.*?</p>', f'<p id="release-brief" style="margin:10px 0;color:#61736a">{brief}</p>', s, count=1, flags=re.S)
    else:
        s = s.replace("</header>", f'</header>\n<p id="release-brief" style="width:min(1380px,94%);margin:10px auto 0;color:#61736a">{brief}</p>', 1)
    idx.write_text(s, encoding="utf8")
    if v == 45:
        curated_45(out, SRC)
    print("2D atlas rebuilt", v, len(buildings), brief)


if __name__ == "__main__":
    main()
