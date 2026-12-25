# -*- coding: utf-8 -*-
"""Qionghua36 main halls: roof-level and main-level plans (L-02, A1, 1:500).

The four main halls with explicit roof records in audit.json (IDs 01, 02, 05, 08)
are drawn twice: the roof plan uses the sampled top visible roof surface, the
main-level plan uses the floor at building `position` y plus a horizontal cut at
`position + 4 m` for columns and fixed walls. Both are sampled with the same
thin-fitting filter as the revised L-01 master plan (lanterns, chains, fences and
trapdoors are not surfaces).

Outputs:
  Prqingyu_琼华宫36_主建筑屋顶层与主层平面.png
  Prqingyu_琼华宫36_主建筑屋顶层与主层平面.pdf
"""
from __future__ import annotations
import json
from pathlib import Path
import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle, Circle, Polygon

HERE = Path(__file__).resolve().parent
SRC = Path(r"E:\mcbuild\ImperialGarden")
AUDIT = SRC / "outputs/Tianque36/audit.json"
SITE = SRC / ".local/site36.npy"
BUILDINGS = SRC / "outputs/atlas29/buildings.json"
OUT_BASE = "Prqingyu_琼华宫36_主建筑屋顶层与主层平面"
MM = 1 / 25.4
INK = "#181715"
PAPER = "#fbfaf5"
PAGE_W, PAGE_H = 841.0, 594.0
S = 16                 # detail raster px per metre
SCALE_MM_PER_M = 2.0   # 1:500

a = json.loads(AUDIT.read_text(encoding="utf8"))
PAL = a["palette"]
BASE = [m.split("[")[0] for m in PAL]
B_JSON = json.loads(BUILDINGS.read_text(encoding="utf8"))
B_AUDIT = {int(b["number"]): b for b in a["buildings"]}
B_BY_ID = {}
for _b in B_JSON:
    _id = int(_b["id"])
    _aud = B_AUDIT[_id]
    _merged = dict(_b)
    _merged["y"] = _aud["position"][1]
    _merged["position"] = _aud["position"]
    if "size" in _aud:
        _merged["size"] = _aud["size"]
    B_BY_ID[_id] = _merged
ROOFS = a["roofs"]
IDS = [1, 2, 5, 8]

# Thin fittings: not a sampled layer. Same set as the L-01 script.
SURFACE_IGNORE = {
    "lantern", "chain", "glowstone", "ochre_froglight", "sea_lantern", "shroomlight",
    "end_rod", "beacon", "white_candle", "gold_block", "diamond_block",
    "pink_petals", "lily_pad", "sea_pickle", "short_grass", "fern", "cave_vines",
    "cave_vines_plant", "moss_carpet", "dead_brain_coral_wall_fan",
    "dead_horn_coral_wall_fan", "azalea", "flowering_azalea", "bamboo",
    "flower_pot", "potted_azure_bluet", "potted_fern", "potted_red_tulip",
    "heavy_weighted_pressure_plate", "spruce_fence", "mangrove_fence",
    "mangrove_fence_gate", "warped_fence", "stone_brick_wall",
    "spruce_trapdoor", "bamboo_trapdoor", "dark_oak_trapdoor",
    "mangrove_trapdoor", "warped_trapdoor", "jungle_trapdoor",
    "cyan_carpet", "orange_carpet", "red_carpet", "yellow_carpet",
}
is_water = np.array([b == "water" for b in BASE])
is_veg = np.array([b in {"azalea_leaves", "flowering_azalea_leaves", "oak_leaves",
                         "spruce_leaves", "cherry_leaves", "azalea", "flowering_azalea",
                         "fern", "short_grass", "lily_pad", "pink_petals", "moss_carpet",
                         "cave_vines", "cave_vines_plant", "bamboo"} or ("leaves" in b) or ("_log" in b)
                   for b in BASE])
is_nat = np.array([b in {
    "moss_block", "grass_block", "stone", "andesite", "tuff", "deepslate", "cobblestone",
    "mossy_cobblestone", "calcite", "polished_diorite", "polished_andesite", "polished_tuff",
    "sand", "gravel", "dirt", "diorite", "stone_bricks", "tuff_bricks",
    "chiseled_stone_bricks", "chiseled_tuff_bricks", "chiseled_tuff", "smooth_stone",
    "smooth_sandstone", "cut_sandstone", "chiseled_sandstone",
} for b in BASE])
is_ignore = np.array([b in SURFACE_IGNORE for b in BASE])
# For the main-level cut: keep logs (columns), discard leaves/plants/fittings.
is_leafy = np.array([("leaves" in b) or (b in {"azalea", "flowering_azalea", "bamboo", "fern", "short_grass",
                                                "lily_pad", "pink_petals", "moss_carpet", "cave_vines",
                                                "cave_vines_plant", "flower_pot", "potted_azure_bluet",
                                                "potted_fern", "potted_red_tulip"}) for b in BASE])

grid = np.load(SITE, mmap_mode="r")
H, W = grid.shape[1:]
top_id = np.zeros((H, W), np.uint8)
top_y = np.full((H, W), -999, np.int16)
for y in range(grid.shape[0]):
    row = grid[y]
    surf = (row > 0) & ~is_ignore[row]
    top_y[surf] = y
    top_id[surf] = row[surf]
water_top = is_water[top_id] & (top_y > -999)
veg_top = is_veg[top_id] & ~water_top & (top_y > -999)
nat_top = is_nat[top_id] & ~water_top & ~veg_top
built_top = ~(water_top | veg_top | nat_top)


def up(mask_crop):
    return cv2.resize(mask_crop.astype(np.uint8), ((mask_crop.shape[1]) * S, (mask_crop.shape[0]) * S),
                      interpolation=cv2.INTER_NEAREST).astype(bool)


def draw_outlines(img, mask, thickness, colour, smooth=0.9, min_area=3):
    cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    keep = [cv2.approxPolyDP(c, smooth, True) for c in cs if cv2.contourArea(c) >= min_area]
    cv2.drawContours(img, keep, -1, colour, thickness, lineType=cv2.LINE_AA)


def roof_raster(x0, x1, z0, z1):
    """sampled top roof/surface crop, same hatching language as L-01 at 1:500."""
    ids = top_id[z0 + 456:z1 + 456, x0 + 456:x1 + 456]
    wmask = up(is_water[ids] & ~(is_ignore[ids]))
    vmask = up(is_veg[ids] & ~is_water[ids])
    nmask = up(is_nat[ids] & ~is_water[ids] & ~is_veg[ids])
    bmask = ~(wmask | vmask | nmask)
    h, w = ids.shape[0] * S, ids.shape[1] * S
    yy, xx = np.mgrid[0:h, 0:w]
    img = np.full((h, w), 252, np.uint8)
    img[nmask & (xx % (2 * S) == 0) & (yy % (2 * S) == 0)] = 223
    img[wmask] = 247
    img[wmask & (yy % S == 0)] = 153
    img[bmask] = 243
    img[bmask & ((xx + yy) % S == 0)] = 132
    img[bmask & ((xx - yy) % S == 0)] = 189
    img[vmask] = 248
    img[vmask & (xx % 7 == 0) & (yy % 7 == 0)] = 165
    img[vmask & (xx % 7 == 3) & (yy % 7 == 5)] = 193
    draw_outlines(img, bmask, 4, 22, smooth=1.1)
    draw_outlines(img, wmask, 4, 30, smooth=1.1)
    return img


def floor_raster(px, py, pz, rr):
    """Main-level plan: floor at y=py; columns/walls cut at y=py+4.

    The floor finish is rendered in light mono patterns (stone dots, wood diagonal,
    water horizontal, carpet/wool cross dots). The cut is solid black poche.
    """
    x, z, h, w, l, rise, _ = rr
    x0, x1 = px - w - 4, px + w + 5
    z0, z1, = pz - l - 4, pz + l + 5
    cut_y = py + 4
    flr = grid[py, z0 + 456:z1 + 456, x0 + 456:x1 + 456]
    cut = grid[cut_y, z0 + 456:z1 + 456, x0 + 456:x1 + 456]
    # upscale and build patterns directly on the high-res grid
    flrU = up(flr > 0)
    flr_ids = np.repeat(np.repeat(flr, S, axis=0), S, axis=1)
    cutU0 = up(cut > 0)
    cut_ids = np.repeat(np.repeat(cut, S, axis=0), S, axis=1)
    hh, ww = flr_ids.shape
    yy, xx = np.mgrid[0:hh, 0:ww]
    img = np.full((hh, ww), 252, np.uint8)

    def has(*subs):
        arr = np.zeros(len(BASE), bool)
        for sub in subs:
            arr |= np.array([sub in b for b in BASE])
        return arr

    water_pal = np.array([(b == "water") or ("stained_glass" in b) or ("sea_lantern" in b) for b in BASE])
    wood_pal = has("planks", "log", "stripped", "bamboo", "mosaic", "trapdoor", "fence")
    carpet_pal = has("wool", "carpet", "terracotta", "concrete")
    stone_pal = has("stone", "tuff", "andesite", "deepslate", "cobble", "calcite", "quartz", "sandstone",
                    "bricks", "brick", "glass", "basalt", "blackstone", "prismarine", "diorite")
    waterish = water_pal[flr_ids] & flrU
    woodish = wood_pal[flr_ids] & flrU & ~waterish
    carpet = carpet_pal[flr_ids] & flrU & ~waterish & ~woodish
    stoneish = stone_pal[flr_ids] & flrU
    stoneish &= ~(waterish | woodish | carpet)

    img[stoneish] = 248
    img[stoneish & (xx % (2 * S) == 0) & (yy % (2 * S) == 0)] = 208
    img[woodish] = 248
    img[woodish & ((xx + yy) % S == 0)] = 190
    img[woodish & ((xx - yy) % (2 * S) == 0)] = 222
    img[carpet] = 248
    img[carpet & (xx % (S // 2) == 0) & (yy % (S // 2) == 0)] = 173
    img[waterish] = 247
    img[waterish & (yy % S == 0)] = 156

    # horizontal cut: solid poche for columns/walls, excluding lights, plants, glass/pools
    cut_base_is_water = is_water[np.asarray(cut_ids, dtype=int)]
    cut_glass = np.array([("stained_glass" in b) or ("water" in b) for b in BASE])[np.asarray(cut_ids, dtype=int)]
    cut_keep = cutU0 & ~is_ignore[np.asarray(cut_ids, dtype=int)] & ~is_leafy[np.asarray(cut_ids, dtype=int)]
    cut_keep &= ~cut_base_is_water & ~cut_glass
    img[cut_keep] = 25
    return img, (x0, x1, z0, z1)


# ---------- fonts and figure ----------
FONT_SERIF = font_manager.FontProperties(fname=r"C:\Windows\Fonts\STSONG.TTF")
FONT_SANS = font_manager.FontProperties(fname=r"C:\Windows\Fonts\msyh.ttc")
FONT_SANS_B = font_manager.FontProperties(fname=r"C:\Windows\Fonts\msyhbd.ttc")
FONT_MONO = font_manager.FontProperties(fname=r"C:\Windows\Fonts\consola.ttf")
def fp(base, size, weight=None):
    p = base.copy(); p.set_size(size)
    if weight: p.set_weight(weight)
    return p

fig = plt.figure(figsize=(PAGE_W * MM, PAGE_H * MM), facecolor=PAPER)
page = fig.add_axes([0, 0, 1, 1]); page.set_xlim(0, PAGE_W); page.set_ylim(0, PAGE_H)
page.axis("off")
# frame
page.add_patch(Rectangle((16, 16), 809, 564, fill=False, ec=INK, lw=1.15, zorder=20))
page.add_patch(Rectangle((18, 18), 805, 560, fill=False, ec=INK, lw=0.25, zorder=20))

# heading
page.text(31, 561, "琼华宫 · 主建筑屋顶层与主层平面", fontproperties=fp(FONT_SERIF, 34), color=INK, va="baseline", zorder=21)
page.text(32, 542, "QIONGHUA 36  ·  MAIN HALLS — ROOF PLAN & MAIN-LEVEL PLAN  ·  1:500", fontproperties=fp(FONT_SANS, 8.4), color=INK, va="baseline", zorder=21)
page.text(821, 561, "景  /  L-02", fontproperties=fp(FONT_SERIF, 15), color=INK, ha="right", va="baseline", zorder=21)
page.text(821, 542, "屋顶层 — 主层对照平面", fontproperties=fp(FONT_SANS, 8.0), color=INK, ha="right", va="baseline", zorder=21)

# columns layout
LABEL_X = 29.0
ROOF_X = 140.0
MAIN_X = 406.0
COL_W = 250.0
RIGHT_X = 672.0
TOP = 500.0
VGAP = 8.0
col_header_y = 512.0
for xh, label in [(LABEL_X, "主建筑  /  HALL"), (ROOF_X, "屋顶层  /  ROOF PLAN"), (MAIN_X, "主层  /  MAIN-LEVEL PLAN")]:
    page.text(xh, col_header_y, label, fontproperties=fp(FONT_SANS_B, 9.2), color=INK, va="baseline", zorder=30)
page.plot([LABEL_X, MAIN_X + COL_W], [col_header_y - 3.2, col_header_y - 3.2], color=INK, lw=0.55, zorder=30)

row_top = TOP
for ri, (bid, rr) in enumerate(zip(IDS, ROOFS)):
    b = B_BY_ID[bid]
    px, py, pz = b["x"], b["y"], b["z"]
    x, z, h, w, l, rise, _ = rr
    x0, x1, z0, z1 = px - w - 4, px + w + 5, pz - l - 4, pz + l + 5
    # both panels share the same crop extents; 1:500 -> 2 mm/m
    img_w_mm = (x1 - x0) * SCALE_MM_PER_M
    img_h_mm = (z1 - z0) * SCALE_MM_PER_M
    roof_img = roof_raster(x0, x1, z0, z1)
    main_img, _ = floor_raster(px, py, pz, rr)
    # both images must have the same pixel dimensions
    assert roof_img.shape == main_img.shape, (roof_img.shape, main_img.shape)
    row_bottom = row_top - img_h_mm

    # row label: number, name, layer heights and clear plan extents
    page.text(LABEL_X, row_top - 17.5, f"{bid:02d}", fontproperties=fp(FONT_SANS_B, 27), color=INK, va="top", zorder=30)
    page.text(LABEL_X + 23, row_top - 17.0, b["name"], fontproperties=fp(FONT_SERIF, 21), color=INK, va="top", zorder=30)
    page.text(LABEL_X, row_top - 33.0, f"檐口层  y = {h} m", fontproperties=fp(FONT_SANS, 8.3), color=INK, va="top", zorder=30)
    page.text(LABEL_X, row_top - 42.0, f"主层    y = {py} m", fontproperties=fp(FONT_SANS, 8.3), color=INK, va="top", zorder=30)
    page.text(LABEL_X, row_top - 53.0, f"屋面  {2*w} × {2*l} m", fontproperties=fp(FONT_SANS, 7.5), color=INK, va="top", zorder=30)
    page.text(LABEL_X, row_top - 61.0, f"主体  {b.get('size', ['-', '-'])[0]} × {b.get('size', ['-', '-'])[1]} m", fontproperties=fp(FONT_SANS, 7.5), color=INK, va="top", zorder=30)
    page.text(LABEL_X, row_top - 71.0, "剖切  +4 m", fontproperties=fp(FONT_SANS, 7.2), color=INK, va="top", zorder=30)

    for colx, img, is_roof in [(ROOF_X, roof_img, True), (MAIN_X, main_img, False)]:
        left = colx + (COL_W - img_w_mm) / 2
        ax = fig.add_axes([left / PAGE_W, row_bottom / PAGE_H, img_w_mm / PAGE_W, img_h_mm / PAGE_H])
        ax.imshow(img, cmap="gray", vmin=0, vmax=255, origin="upper", interpolation="lanczos")
        ax.set_xlim(0, img.shape[1]); ax.set_ylim(img.shape[0], 0); ax.axis("off")
        # projection of the other layer: dashed rectangle in the same crop
        if is_roof:
            # main body / floor outline projected onto roof plan
            rx0 = (px - b["size"][0] / 2 - x0) * S
            rx1 = (px + b["size"][0] / 2 - x0) * S
            rz0 = (pz - b["size"][1] / 2 - z0) * S
            rz1 = (pz + b["size"][1] / 2 - z0) * S
        else:
            # roof eave outline projected onto main-level plan
            rx0, rx1 = (px - w - x0) * S, (px + w - x0) * S
            rz0, rz1 = (pz - l - z0) * S, (pz + l - z0) * S
        ax.add_patch(Rectangle((rx0, rz0), rx1 - rx0, rz1 - rz0, fill=False, ec=INK, lw=0.58,
                               ls=(0, (4.0, 3.0)), zorder=8))
        page.add_patch(Rectangle((left, row_bottom), img_w_mm, img_h_mm, fill=False, ec=INK, lw=0.55, zorder=28))
    # row rule
    page.plot([LABEL_X, MAIN_X + COL_W], [row_bottom - 3.5, row_bottom - 3.5], color=INK, lw=0.22, alpha=0.55, zorder=24)
    row_top = row_bottom - VGAP

# ---------- right column: legend / notes ----------
RX = RIGHT_X
page.text(RX, 507, "图例与说明  /  LEGEND & NOTES", fontproperties=fp(FONT_SERIF, 12.5), color=INK, va="baseline", zorder=30)
page.plot([RX, 820], [502.5, 502.5], color=INK, lw=0.55, zorder=30)
leg_y = 491.0
page.add_patch(Rectangle((RX, leg_y - 3.3), 12, 6.6, facecolor=PAPER, edgecolor=INK, lw=0.5, hatch="////", zorder=30))
page.text(RX + 16, leg_y, "屋顶层：瓦面、檐口与桥面", fontproperties=fp(FONT_SANS, 7.4), color=INK, va="center", zorder=30)
leg_y -= 11.8
page.add_patch(Rectangle((RX, leg_y - 3.3), 12, 6.6, facecolor=INK, edgecolor=INK, lw=0.5, zorder=30))
page.text(RX + 16, leg_y, "主层剖切：柱、墙与固定隔墙", fontproperties=fp(FONT_SANS, 7.4), color=INK, va="center", zorder=30)
leg_y -= 11.8
page.plot([RX, RX + 12], [leg_y, leg_y], color=INK, lw=0.65, ls=(0, (4, 3)), zorder=30)
page.text(RX + 16, leg_y, "虚线：屋面或主层轮廓投影", fontproperties=fp(FONT_SANS, 7.4), color=INK, va="center", zorder=30)
leg_y -= 12.0
# floor patterns: stone / wood / water / carpet
for i, (kind, label) in enumerate([("stone", "石"), ("wood", "木"), ("water", "水"), ("carpet", "毯")]):
    bx = RX + i * 17
    page.add_patch(Rectangle((bx, leg_y - 3.3), 9, 6.6, facecolor=PAPER, edgecolor=INK, lw=0.35, zorder=30))
    if kind == "stone":
        for j in range(2):
            for k in range(3):
                page.plot([bx + 2 + k * 2.5 + (j % 2) * 0.7], [leg_y - 1.8 + j * 2.0], marker=".", ms=0.55, color=INK, zorder=31)
    elif kind == "wood":
        for k in range(3):
            page.plot([bx + 1 + k * 2.7, bx + 8 - k * 1.2], [leg_y - 2.5, leg_y + 2.5], color=INK, lw=0.28, alpha=0.7, zorder=31)
    elif kind == "water":
        for k in (-1.7, 0, 1.7):
            page.plot([bx + 0.8, bx + 8.2], [leg_y + k, leg_y + k], color=INK, lw=0.28, alpha=0.7, zorder=31)
    else:
        for j in range(2):
            for k in range(4):
                page.plot([bx + 1.5 + k * 1.9 + (j % 2) * 0.6], [leg_y - 1.7 + j * 2.1], marker=".", ms=0.6, color=INK, zorder=31)
    page.text(bx + 4.0, leg_y - 6.3, label, ha="center", va="top", fontproperties=fp(FONT_SANS, 6.0), color=INK, zorder=30)
page.text(RX + 72, leg_y, "主层楼面：石、木、水院、锦毯", fontproperties=fp(FONT_SANS, 7.4), color=INK, va="center", zorder=30)

# north arrow at right/top
na_x, na_y = 793.0, 482.0
page.add_patch(Circle((na_x, na_y), 12.0, fill=False, ec=INK, lw=0.75, zorder=30))
page.plot([na_x, na_x], [na_y - 9.0, na_y + 9.5], color=INK, lw=0.8, zorder=30)
page.add_patch(Polygon([[na_x, na_y + 10.2], [na_x - 3.3, na_y + 2.5], [na_x + 3.3, na_y + 2.5]], closed=True, facecolor=INK, edgecolor=INK, zorder=31))
page.text(na_x, na_y + 14.8, "N", ha="center", va="bottom", fontproperties=fp(FONT_SERIF, 11.0), color=INK, zorder=31)

# scale bar in right column
sb_x, sb_y = RX, 421.0
page.text(sb_x, sb_y + 10.5, "比例尺 1:500（全页主建筑平面）", fontproperties=fp(FONT_SANS, 6.8), color=INK, va="baseline", zorder=30)
for i in range(4):
    page.add_patch(Rectangle((sb_x + i * 10 * SCALE_MM_PER_M, sb_y), 10 * SCALE_MM_PER_M, 2.2,
                             facecolor=(INK if i % 2 == 0 else PAPER), edgecolor=INK, lw=0.4, zorder=30))
for m in range(0, 41, 10):
    page.text(sb_x + m * SCALE_MM_PER_M, sb_y - 1.4, str(m), ha="center", va="top", fontproperties=fp(FONT_SANS, 5.8), color=INK, zorder=30)
page.text(sb_x + 40 * SCALE_MM_PER_M + 2.5, sb_y + 1.0, "m", ha="left", va="center", fontproperties=fp(FONT_SANS, 5.8), color=INK, zorder=30)

notes_title_y = 406.0
page.text(RX, notes_title_y, "采样与读图说明", fontproperties=fp(FONT_SERIF, 10.5), color=INK, va="baseline", zorder=30)
notes = [
    "01  屋顶层：取顶层可见方块；剔除灯笼、萤石、锁链、栅栏、活板门等薄附着件，",
    "     避免灯列和水上栏杆遮住连续瓦面与桥面。",
    "02  主层：楼面取建筑 position 的 y；墙柱剖切取 y+4 m。剖切剔除灯具、植物与挂饰，",
    "     保留木石结构、柱列和固定隔墙。",
    "03  虚线：屋顶平面上的虚线为主层外轮廓；主层平面上的虚线为檐口范围。",
    "     两平面同为上北下南，局部坐标 X 向东、Z 向南。",
    "04  范围：仅绘 audit 中 roofs 的四处主建筑（金水门、承天门、太仪殿、丹霄殿）；",
    "     其余 52 处建筑见 L-01 总平面图。",
    "05  用途：本页只作建筑层平面表达，不叠加等高线；地形等高线见 L-01。",
    "     主层地面纹样是材料语义图例，不是逐块家具布置。",
]
ty = notes_title_y - 10.0
for note in notes:
    page.text(RX, ty, note, fontproperties=fp(FONT_SANS, 6.25), color=INK, va="baseline", zorder=30)
    ty -= 8.3
    if note[:2] == "05":
        ty -= 1.0
    elif note.startswith("     "):
        ty -= 1.6

# ---------- title block across the bottom ----------
TB_X, TB_Y, TB_W, TB_H = 29.0, 20.0, 792.0, 57.0
page.add_patch(Rectangle((TB_X, TB_Y), TB_W, TB_H, fill=False, ec=INK, lw=0.95, zorder=30))
for yy_ in (TB_Y + 20, TB_Y + 38):
    page.plot([TB_X, TB_X + TB_W], [yy_, yy_], color=INK, lw=0.5, zorder=30)
page.plot([TB_X + 360, TB_X + 360], [TB_Y + 20, TB_Y + 38], color=INK, lw=0.5, zorder=30)
page.plot([TB_X + 570, TB_X + 570], [TB_Y + 20, TB_Y + 38], color=INK, lw=0.5, zorder=30)
page.plot([TB_X + 135, TB_X + 135, TB_X + 135], [TB_Y, TB_Y + 20, TB_Y + 20], color=INK, lw=0.5, zorder=30)
page.plot([TB_X + 380, TB_X + 380], [TB_Y, TB_Y + 20], color=INK, lw=0.5, zorder=30)
page.text(TB_X + 6, TB_Y + 43.5, "琼华宫 · 主建筑屋顶层与主层平面", fontproperties=fp(FONT_SERIF, 16.5), color=INK, va="baseline", zorder=31)
page.text(TB_X + TB_W - 6, TB_Y + 44.0, "QIONGHUA 36  /  MAIN HALLS — LAYER PLANS", ha="right", va="baseline", fontproperties=fp(FONT_SANS, 6.9), color=INK, zorder=31)
page.text(TB_X + 6, TB_Y + 30.0, "制图  Prqingyu", fontproperties=fp(FONT_SANS, 8.0), color=INK, va="baseline", zorder=31)
page.text(TB_X + 366, TB_Y + 30.0, "图号  L-02　·　屋顶层 / 主层平面", fontproperties=fp(FONT_SANS, 8.0), color=INK, va="baseline", zorder=31)
page.text(TB_X + 576, TB_Y + 30.0, "版本  QIONGHUA 36", fontproperties=fp(FONT_SANS, 8.0), color=INK, va="baseline", zorder=31)
page.text(TB_X + 6, TB_Y + 10.5, "屋顶层：顶层可见方块（剔除灯、链、栏杆等薄附着件）", fontproperties=fp(FONT_SANS, 7.1), color=INK, va="baseline", zorder=31)
page.text(TB_X + 141, TB_Y + 10.5, "比例 1:500（A1 原幅）　·　上北下南", fontproperties=fp(FONT_SANS, 7.1), color=INK, va="baseline", zorder=31)
page.text(TB_X + 386, TB_Y + 10.5, "主层楼面 y = position　·　墙柱剖切 y + 4 m", fontproperties=fp(FONT_SANS, 7.1), color=INK, va="baseline", zorder=31)

png = HERE / (OUT_BASE + ".png")
pdf = HERE / (OUT_BASE + ".pdf")
fig.savefig(png, dpi=220, facecolor=PAPER)
fig.savefig(pdf, format="pdf", facecolor=PAPER)
plt.close(fig)
print(json.dumps({"png": str(png), "pdf": str(pdf), "ids": IDS, "roofs": ROOFS, "detail_crops": [[px - r[3] - 4, px + r[3] + 5, pz - r[4] - 4, pz + r[4] + 5] for (pid, r), (px, py, pz) in zip(zip(IDS, ROOFS), [(B_BY_ID[i]['x'], B_BY_ID[i]['y'], B_BY_ID[i]['z']) for i in IDS])]}, ensure_ascii=False, indent=1))
