# -*- coding: utf-8 -*-
"""Qionghua{N} 单色园林总平面设计图（叠加等高线）

Reads the selected/latest Qionghua voxel snapshot from E:\\mcbuild\\ImperialGarden and produces an
A1 landscape monochrome master-plan sheet (PNG + PDF) plus a contour GeoJSON in local metres.

The base plan is simplified from the top visible semantic classes of the voxel world:
  built = roofs / walls / platforms / hard surfaces
  water = top water surfaces
  vegetation = top leaves, logs, grasses, flowers
  natural = ground (moss, grass, stone, tuff, andesite, pavers, etc.)
Contours are extracted from the smoothed topmost ground/paver elevation (MC Y in metres),
using a 5 m interval and 25 m index contours. Water is masked out of the contour field.

Surface sampling skips thin fittings (lanterns, chains, lamps, fences, trapdoors, carpets,
flowers and low plants) before classifying the top block. Water is the sampled top surface,
not any water block anywhere below. This keeps bridge decks, water-side walkways and roof
ridges continuous instead of drawing rows of isolated lamp cells over water. Main-hall
roof and main-level detail plans are on the separate L-02 sheet.

Usage:  set QIONGHUA_VERSION=45 (or leave unset for the latest complete snapshot)
        E:\\mcbuild\\ImperialGarden\\.venv\\Scripts\\python.exe make_qionghua36_monochrome_plan.py
"""
from __future__ import annotations
import json
import math
import os
import sys
from pathlib import Path

import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.collections import PatchCollection
from matplotlib.patches import Circle, Rectangle, Polygon
from matplotlib.lines import Line2D
from matplotlib.patheffects import withStroke
from scipy.ndimage import gaussian_filter, distance_transform_edt, maximum_filter, label as cc_label, find_objects

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = Path(r"E:\mcbuild\ImperialGarden")
DATA = HERE / "_data"
DATA.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT))
from automation import qsave

VERSION_NUM = int(os.environ.get("QIONGHUA_VERSION") or qsave.latest(SRC))
AUDIT = SRC / f"outputs/Tianque{VERSION_NUM}/audit.json"
SITE = SRC / f".local/site{VERSION_NUM}.npy"
VERSION = f"QIONGHUA {VERSION_NUM}"
AUTHOR = "Prqingyu"
OUT_BASE = f"Prqingyu_琼华宫{VERSION_NUM}_单色园林设计图"
MM = 1.0 / 25.4
INK = "#181715"
PAPER = "#fbfaf5"

# ---------- semantic surface classes from the selected Qionghua snapshot ----------
audit = json.loads(AUDIT.read_text(encoding="utf8"))
BUILDINGS = qsave.normalise_buildings(audit)
PAL = audit["palette"]
BASE = [m.split("[")[0] for m in PAL]
NAMES_SET = lambda s: set(s.split())
WATER_BASES = {"water"}
VEG_BASES = {
    "azalea", "azalea_leaves", "flowering_azalea", "flowering_azalea_leaves", "bamboo",
    "cherry_leaves", "oak_leaves", "spruce_leaves", "spruce_log", "cherry_log",
    "fern", "short_grass", "lily_pad", "pink_petals", "moss_carpet", "cave_vines",
    "cave_vines_plant", "sea_pickle", "flower_pot", "potted_azure_bluet", "potted_fern",
    "potted_red_tulip", "dead_brain_coral_wall_fan", "dead_horn_coral_wall_fan",
}
NATURAL_BASES = {
    "moss_block", "grass_block", "stone", "andesite", "tuff", "deepslate", "cobblestone",
    "mossy_cobblestone", "calcite", "polished_diorite", "polished_andesite", "polished_tuff",
    "sand", "gravel", "dirt", "diorite", "stone_bricks", "tuff_bricks",
    "chiseled_stone_bricks", "chiseled_tuff_bricks", "chiseled_tuff", "smooth_stone",
    "smooth_sandstone", "cut_sandstone", "chiseled_sandstone",
}
is_water = np.array([b in WATER_BASES for b in BASE])
is_veg = np.array([b in VEG_BASES or ("leaves" in b) or ("_log" in b) for b in BASE])
is_nat = np.array([b in NATURAL_BASES for b in BASE])
# Thin surface fittings are not a sampled layer: lanterns, chains, lamps, fences,
# walls, trapdoors, carpets, plates and low plants sit on top of a deck, floor or
# water surface. Ignore them while finding the sampled surface, otherwise a row of
# lanterns on a water bridge becomes a row of isolated built cells instead of the
# continuous plank deck beneath. The main-roof region is cleaned up as well: lamps
# along a ridge no longer break the roof surface.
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
is_surface_ignore = np.array([b in SURFACE_IGNORE for b in BASE])

grid = np.load(SITE, mmap_mode="r")
H, W = grid.shape[1:]
water = np.zeros((H, W), bool)
topid = np.zeros((H, W), np.uint16)
rawtopid = np.zeros((H, W), np.uint16)
top_h = np.full((H, W), -999, np.int16)
ground_h = np.full((H, W), np.nan, np.float32)  # MC Y of the top ground/paver block
for y in range(grid.shape[0]):
    row = grid[y]
    vis = row > 0
    # top_h/topid now mean the sampled *surface* after thin fittings are skipped.
    surf = vis & ~is_surface_ignore[row]
    top_h[surf] = y
    topid[surf] = row[surf]
    rawtopid[row > 0] = row[row > 0]
    gm = is_nat[row] & vis
    # The save array starts at world Y=-63 (world index K = worldY+63).
    ground_h[gm] = y - 63
# Water is a *sampled surface class*, not "a water block exists anywhere below".
# The old any-depth test erased every bridge/pier column that crosses a pond and
# left only the lamp/fence columns as built cells (the dotted water-walk bug).
water = is_water[topid] & (top_h > -999)
veg = is_veg[topid] & ~water & (top_h > -999)
nat = is_nat[topid] & ~water & ~veg
built = ~(water | veg | nat)

# ---------- road / paved-path layer from audit route records ----------
# Do not infer roads from one fixed elevation slice: routes climb stairs, cross
# bridges, change level at gates and pass under roofs.  The design audit records
# every route cell together with its actual Y.  Union those cells in plan, then
# compare the highest recorded route Y with the sampled top surface so a road is
# shown only where it is actually exposed (not through a roof or deep inside a
# tunnel).  This keeps stepped and ramped roads continuous across height changes.
def _route_cells(aud):
    cells = {}
    def addp(p):
        if not isinstance(p, (list, tuple)) or len(p) < 3:
            return
        try:
            x, y, z = int(p[0]), int(p[1]), int(p[2])
        except (TypeError, ValueError):
            return
        if -W // 2 <= x < W // 2 and -H // 2 <= z < H // 2:
            key = (z + H // 2, x + W // 2)
            if y > cells.get(key, -9999):
                cells[key] = y
    for key in ("routes", "villagePaths", "frontierPaths", "saddlePaths", "mountainLanes", "westWalk"):
        for item in aud.get(key, []) or []:
            if not isinstance(item, (list, tuple)) or not item:
                continue
            if isinstance(item[0], (list, tuple)):
                # routes: list of ordered [x,y,z] chains
                for p in item:
                    addp(p)
            else:
                addp(item)
    return cells

route_y = np.full((H, W), -9999, np.int16)
for (zz, xx_), yy_ in _route_cells(audit).items():
    route_y[zz, xx_] = yy_
# Route records use the same array-row Y as top_h (world Y = route Y - 63).
# Compare in that row datum: only top-exposed (within 3 rows) route cells are
# drawn; covered tunnels, under-gallery walks and canopy-covered paths stay off.
route_gap = top_h.astype(np.int16) - route_y
road = (route_y > -9999) & ~water & ~veg & (route_gap >= -1) & (route_gap <= 3)

# ---------- covered routes and enclosed tunnels ----------
# (a) Route cells whose audit Y is far below the visible top surface are
#     under-roof/under-bridge passages.  They must be drawn as hidden work,
#     not dropped by the "exposed road" test above.
hidden_route = (route_y > -9999) & (top_h > -999) & ~road & ~water & ~veg & (route_gap > 3)
# (b) Some built tunnels are not in any audit path list at all (for example the
#     7-block-wide 穿山廊 at X=-247, Z=-288..-197).  Find these directly from
#     the voxel volume: an enclosed air run (2..14 blocks clear) with a paved
#     floor and a non-leaf ceiling, where the topmost raw block above is still
#     natural terrain/vegetation.  Connected components are then kept when
#     they are corridor-sized, buried by at least 8 blocks on average, and are
#     not already covered by the audit route network.
PAVED_FLOORS = {
    "smooth_stone", "polished_andesite", "polished_andesite_stairs", "polished_andesite_slab",
    "stone_bricks", "stone_brick_stairs", "stone_brick_slab", "andesite", "tuff_bricks",
    "tuff_brick_stairs", "tuff_brick_slab", "dark_prismarine", "dark_prismarine_stairs",
    "dark_prismarine_slab", "dark_oak_planks", "dark_oak_stairs", "dark_oak_slab",
    "spruce_planks", "bamboo_planks", "bamboo_slab", "warped_planks", "warped_slab",
    "stone", "deepslate_bricks", "cobblestone", "mossy_cobblestone", "smooth_sandstone",
}
is_paved_floor = np.array([b in PAVED_FLOORS for b in BASE])
is_leaf_block = np.array([("leaves" in b) for b in BASE])
top_raw_nature = is_nat[rawtopid] | is_veg[rawtopid]
enclosed = np.zeros((H, W), bool)
tunnel_y = np.zeros((H, W), np.int16)
run_h = np.zeros((H, W), np.int16)
floor_cur = np.zeros((H, W), np.uint16)
for y in range(grid.shape[0]):
    is_air = grid[y] == 0
    starts = is_air & (run_h == 0)
    if y > 0:
        floor_cur[starts] = grid[y - 1][starts]
    closing = (~is_air) & (run_h > 0)
    good = closing & (run_h >= 2) & (run_h <= 14) & ~is_leaf_block[grid[y]] & is_paved_floor[floor_cur] & top_raw_nature
    if good.any():
        enclosed |= good
        tunnel_y[good] = y - 1
    run_h[is_air] += 1
    run_h[~is_air] = 0
covered_tunnel = np.zeros((H, W), bool)
tunnel_info = []
lab, ncomp = cc_label(enclosed, structure=np.ones((3, 3), int))
route_busy = route_y > -9999
for ci, sl in enumerate(find_objects(lab), 1):
    m = lab[sl] == ci
    area = int(m.sum())
    if area < 150:
        continue
    zz, xx_ = np.where(m)
    zz = zz + sl[0].start
    xx_ = xx_ + sl[1].start
    mean_cover = float((top_h[zz, xx_].astype(np.int32) - tunnel_y[zz, xx_]).mean())
    overlap = float(route_busy[zz, xx_].mean())
    if mean_cover < 8 or overlap > 0.2:
        continue
    covered_tunnel[sl] |= m
    tunnel_info.append({"area": area, "bbox_x": [int(xx_.min() - 456), int(xx_.max() - 456)],
                        "bbox_z": [int(zz.min() - 456), int(zz.max() - 456)],
                        "mean_cover": round(mean_cover, 1)})
hidden = hidden_route | covered_tunnel

# ---------- elevation field: fill water with nearest land for continuity, then mask water ----------
land = ~water
ind = distance_transform_edt(~land, return_distances=False, return_indices=True)
filled = ground_h.copy()
filled[~land] = ground_h[tuple(ind[:, ~land])]
filled = np.where(np.isfinite(filled), filled, np.nanmedian(filled))
DEM_SIGMA = 3.5
dem = gaussian_filter(filled, DEM_SIGMA)  # MC Y in metres (H = MC Y)
lev_lo = int(math.floor(float(np.nanmin(dem)) / 5.0) * 5)
lev_hi = int(math.ceil(float(np.nanmax(dem)) / 5.0) * 5)
LEVELS = np.arange(lev_lo, lev_hi + 1, 5)
INDEX = [int(v) for v in LEVELS if v % 25 == 0]

# ---------- monochrome hatched base raster, at 4 px/block (3648 x 3648) ----------
S = 4
Wp, Hp = W * S, H * S
up = lambda m: cv2.resize(m.astype(np.uint8), (Wp, Hp), interpolation=cv2.INTER_NEAREST).astype(bool)
waterU, vegU, builtU = up(water), up(veg), up(built)
roadU = up(road)
hiddenU = up(hidden)
natU = ~(waterU | vegU | builtU)
yy, xx = np.mgrid[0:Hp, 0:Wp]
base_img = np.full((Hp, Wp), 252, np.uint8)
# subtle ground stipple (not a written grid)
base_img[natU & (xx % 24 == 0) & (yy % 24 == 0)] = 224
# water: light fill + fine horizontal ruling
base_img[waterU] = 247
base_img[waterU & (yy % 8 == 0)] = 165
# built: light paper tone + diagonal hatch + counter-hatch
base_img[builtU] = 243
base_img[builtU & ((xx + yy) % 7 == 0)] = 142
base_img[builtU & ((xx - yy) % 7 == 0)] = 197
# vegetation: light fill + fleck stipple
base_img[vegU] = 248
base_img[vegU & (xx % 5 == 0) & (yy % 5 == 0)] = 175
base_img[vegU & (xx % 5 == 2) & (yy % 5 == 4)] = 199
# road / paved path: lighter dot-grid paving, outlined separately from buildings
base_img[roadU] = 236
base_img[roadU & (xx % 4 == 1) & (yy % 4 == 1)] = 130
base_img[roadU & ((xx + yy) % 11 == 0)] = 205
# hidden/covered paths and tunnels: pale fill + dashed diagonal hatch
base_img[hiddenU] = 248
base_img[hiddenU & ((xx + yy) % 10 == 0) & ((xx // 6) % 2 == 0)] = 58

def draw_outlines(mask, thickness, colour, min_area=0, smooth=0.0):
    cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    keep = []
    for c in cs:
        if cv2.contourArea(c) < min_area:
            continue
        if smooth > 0:
            c = cv2.approxPolyDP(c, smooth, True)
        keep.append(c)
    cv2.drawContours(base_img, keep, -1, colour, thickness, lineType=cv2.LINE_AA)

draw_outlines(builtU, 3, 24, min_area=3, smooth=0.8)
draw_outlines(waterU, 3, 30, min_area=3, smooth=0.8)
draw_outlines(vegU, 1, 190, min_area=2)
draw_outlines(roadU, 1, 75, min_area=2, smooth=0.7)
# thin frame inside the map field
cv2.rectangle(base_img, (0, 0), (Wp - 1, Hp - 1), 35, 4)
cv2.imwrite(str(DATA / f"qionghua{VERSION_NUM}_base_plan.png"), base_img)

# ---------- tree crowns: local maxima of canopy distance transform ----------
dist = distance_transform_edt(veg)
peaks = (dist == maximum_filter(dist, size=9)) & (dist >= 1.8)
py, px = np.where(peaks)
tr_radii = np.clip(dist[py, px] * 0.85, 2.6, 5.8)

# ---------- buildings ----------
buildings = [{"id": int(b["number"]), "name": b["name"], "x": b["position"][0], "z": b["position"][2]} for b in BUILDINGS]
# convert MC (x, z) to local east/north in metres: E = x + 456, N = 456 - z
for b in buildings:
    b["E"] = b["x"] + 456.0
    b["N"] = 456.0 - b["z"]

# ---------- fonts ----------
FONT_SERIF = font_manager.FontProperties(fname=r"C:\Windows\Fonts\STSONG.TTF")
FONT_SANS = font_manager.FontProperties(fname=r"C:\Windows\Fonts\msyh.ttc")
FONT_SANS_B = font_manager.FontProperties(fname=r"C:\Windows\Fonts\msyhbd.ttc")
FONT_MONO = font_manager.FontProperties(fname=r"C:\Windows\Fonts\consola.ttf")
def fp(base, size, weight=None):
    p = base.copy()
    p.set_size(size)
    if weight:
        p.set_weight(weight)
    return p

# ---------- figure: A1 landscape 841 x 594 mm ----------
fig = plt.figure(figsize=(841 * MM, 594 * MM), facecolor=PAPER)
page = fig.add_axes([0, 0, 1, 1])
page.set_xlim(0, 841)
page.set_ylim(0, 594)
page.set_facecolor(PAPER)
page.axis("off")

# page frame
page.add_patch(Rectangle((20, 16), 801, 564, fill=False, ec=INK, lw=1.15, zorder=20))
page.add_patch(Rectangle((22, 18), 797, 560, fill=False, ec=INK, lw=0.25, zorder=20))

# header
page.text(50, 559, "琼华宫 · 园林总平面图", fontproperties=fp(FONT_SERIF, 38), color=INK, va="baseline", zorder=22)
page.text(51, 541.5, "QIONGHUA GARDEN  ·  MONOCHROME MASTER PLAN", fontproperties=fp(FONT_SANS, 8.7), color=INK, va="baseline", zorder=22)
page.text(506, 559, "景  /  L-01", fontproperties=fp(FONT_SERIF, 16), color=INK, ha="right", va="baseline", zorder=22)
page.text(506, 542, "单色园林设计图  ·  等高线叠绘  ·  主建筑层平面见 L-02", fontproperties=fp(FONT_SANS, 8.2), color=INK, ha="right", va="baseline", zorder=22)

PLAN_LEFT, PLAN_BOTTOM, PLAN_SIZE = 50.0, 80.0, 456.0  # 456 mm = 912 m at 1:2000
ax = fig.add_axes([PLAN_LEFT / 841, PLAN_BOTTOM / 594, PLAN_SIZE / 841, PLAN_SIZE / 594])
ax.set_xlim(0, 912)
ax.set_ylim(0, 912)
ax.set_aspect("equal")
ax.axis("off")
ax.imshow(base_img, cmap="gray", vmin=0, vmax=255, extent=(0, 912, 0, 912), origin="upper", interpolation="lanczos", zorder=1)

# tree crowns (vector circles above the stipple)
for xx_, yy_, rr_ in zip(px + 0.5, (H - py - 0.5), tr_radii):
    ax.add_patch(Circle((xx_, yy_), rr_, fill=False, ec=INK, lw=0.22, alpha=0.58, zorder=3))
    ax.plot([xx_], [yy_], marker=".", ms=0.65, color=INK, alpha=0.60, zorder=3, linestyle="none")

# ---------- contours ----------
# arrays: row 0 = MC z -456 = north; flip vertically so y increases north (0..912)
dem_north = dem[::-1, :].astype(float)
water_north = water[::-1, :]
x = np.arange(W) + 0.5
y = np.arange(H) + 0.5
masked = np.ma.array(dem_north, mask=water_north)
cs = ax.contour(x, y, masked, levels=LEVELS.astype(float), colors=INK, linewidths=0.28, alpha=0.58, zorder=5)
cs_idx = ax.contour(x, y, masked, levels=np.array(INDEX, dtype=float), colors=INK, linewidths=0.70, alpha=0.84, zorder=5)
labels = ax.clabel(cs_idx, levels=np.array(INDEX, dtype=float), inline=True, inline_spacing=2,
                   fmt=lambda v: str(int(v)), fontsize=5.2, colors=INK, zorder=7)
for t in labels:
    t.set_fontproperties(fp(FONT_SANS, 5.2))
    t.set_path_effects([withStroke(linewidth=1.9, foreground=PAPER, alpha=0.9)])

# dashed boundaries of covered paths / tunnels (drawn on top of the raster)
if hidden.any():
    ax.contour(x, y, hidden[::-1].astype(float), levels=[0.5], colors=INK,
               linewidths=0.52, linestyles=[(0, (3.0, 2.2))], zorder=8)

# ---------- building number keys ----------
for b in buildings:
    E, N = b["E"], b["N"]
    ax.add_patch(Circle((E, N), 4.0, facecolor=PAPER, edgecolor=INK, linewidth=0.65, zorder=9))
    ax.text(E, N - 0.15, f"{int(b['id']):02d}", ha="center", va="center", color=INK,
            fontproperties=fp(FONT_SANS_B, 4.9), zorder=10)

# ---------- map frame + coordinate ticks expressed in page mm ----------
x0mm, y0mm = PLAN_LEFT, PLAN_BOTTOM
mmPerM = PLAN_SIZE / 912.0
# frame
page.add_patch(Rectangle((x0mm, y0mm), PLAN_SIZE, PLAN_SIZE, fill=False, ec=INK, lw=1.1, zorder=25))
# E ticks along bottom
for e in range(0, 901, 100):
    xm = x0mm + e * mmPerM
    page.plot([xm, xm], [y0mm - 2.4, y0mm], color=INK, lw=0.55, zorder=25)
    page.text(xm, y0mm - 6.3, str(e), ha="center", va="top", color=INK, fontproperties=fp(FONT_SANS, 6.0), zorder=25)
# N ticks along left
for n in range(0, 901, 100):
    ym = y0mm + n * mmPerM
    page.plot([x0mm - 2.4, x0mm], [ym, ym], color=INK, lw=0.55, zorder=25)
    page.text(x0mm - 4.0, ym, str(n), ha="right", va="center", color=INK, fontproperties=fp(FONT_SANS, 6.0), zorder=25)
page.text(x0mm + PLAN_SIZE + 3.3, y0mm - 6.3, "E / m", ha="left", va="top", color=INK, fontproperties=fp(FONT_SANS, 6.0), zorder=25)
page.text(x0mm - 5.0, y0mm + PLAN_SIZE + 3.0, "N / m", ha="left", va="bottom", color=INK, fontproperties=fp(FONT_SANS, 6.0), zorder=25)

# ---------- scale bar and plan notes under the drawing ----------
sb_x, sb_y = PLAN_LEFT, 48.0
page.text(sb_x, sb_y + 13.5, "比例尺 1:2000    SCALE", fontproperties=fp(FONT_SANS, 7.6), color=INK, va="baseline")
for i in range(8):  # 0..200 m in 25 m blocks = 50 mm total per 100 m
    bx = sb_x + i * 25.0 * mmPerM
    fc = INK if i % 2 == 0 else PAPER
    page.add_patch(Rectangle((bx, sb_y), 25.0 * mmPerM, 2.6, facecolor=fc, edgecolor=INK, lw=0.5, zorder=25))
for m in range(0, 201, 50):
    page.text(sb_x + m * mmPerM, sb_y - 1.7, str(m), ha="center", va="top", color=INK, fontproperties=fp(FONT_SANS, 6.0), zorder=25)
page.text(sb_x + 200 * mmPerM + 3.0, sb_y + 0.2, "m", ha="left", va="center", color=INK, fontproperties=fp(FONT_SANS, 6.0), zorder=25)
page.text(PLAN_LEFT + PLAN_SIZE, 53.8, "图界：912 × 912 m 设计网格   ·   上北下南", ha="right", va="baseline", color=INK, fontproperties=fp(FONT_SANS, 7.2), zorder=25)
page.text(PLAN_LEFT + PLAN_SIZE, 46.0, f"等高线：Qionghua{VERSION_NUM} 地表高程，等高距 5 m，计曲线 25 m；水面处不绘线。", ha="right", va="baseline", color=INK, fontproperties=fp(FONT_SANS, 6.6), zorder=25)

# ---------- right column: north arrow ----------
na_x, na_y = 795.0, 548.0
page.add_patch(Circle((na_x, na_y), 13.0, fill=False, ec=INK, lw=0.8, zorder=25))
page.plot([na_x, na_x], [na_y - 10.0, na_y + 10.5], color=INK, lw=0.9, zorder=25)
page.add_patch(Polygon([[na_x, na_y + 11.2], [na_x - 3.8, na_y + 3.0], [na_x + 3.8, na_y + 3.0]], closed=True, facecolor=INK, edgecolor=INK, zorder=26))
page.text(na_x, na_y + 15.0, "N", ha="center", va="bottom", color=INK, fontproperties=fp(FONT_SERIF, 12.5), zorder=26)
page.text(na_x + 22.0, na_y + 2.0, "北", ha="left", va="center", color=INK, fontproperties=fp(FONT_SERIF, 10.0), zorder=26)

# ---------- right column: legend ----------
RX = 533.0
page.text(RX, 531.0, "图  例  /  LEGEND", fontproperties=fp(FONT_SERIF, 13.0), color=INK, va="baseline", zorder=25)
page.plot([RX, 820], [526.0, 526.0], color=INK, lw=0.55, zorder=25)
leg_y = 512.0
# built hatch swatch
page.add_patch(Rectangle((RX, leg_y - 4), 12, 8, facecolor=PAPER, edgecolor=INK, lw=0.5, hatch="xxxx", zorder=25))
page.text(RX + 16, leg_y, "建筑与硬质平台", fontproperties=fp(FONT_SANS, 7.8), color=INK, va="center", zorder=25)
# water hatch swatch
page.add_patch(Rectangle((705, leg_y - 4), 12, 8, facecolor=PAPER, edgecolor=INK, lw=0.5, hatch="----", zorder=25))
page.text(721, leg_y, "水体", fontproperties=fp(FONT_SANS, 7.8), color=INK, va="center", zorder=25)
leg_y -= 13.0
# vegetation fleck swatch
page.add_patch(Rectangle((RX, leg_y - 4), 12, 8, facecolor=PAPER, edgecolor=INK, lw=0.35, zorder=25))
for j in range(3):
    for i in range(6):
        page.plot([RX + 1.4 + i * 1.8 + (j % 2) * 0.6], [leg_y - 2.6 + j * 2.3], marker=".", ms=0.55, color=INK, zorder=26)
page.text(RX + 16, leg_y, "植被与地被（点纹）", fontproperties=fp(FONT_SANS, 7.8), color=INK, va="center", zorder=25)
# tree crown swatch
page.add_patch(Circle((711, leg_y), 3.1, fill=False, ec=INK, lw=0.35, alpha=0.65, zorder=25))
page.plot([711], [leg_y], marker=".", ms=1.1, color=INK, zorder=26)
page.text(721, leg_y, "树冠", fontproperties=fp(FONT_SANS, 7.8), color=INK, va="center", zorder=25)
leg_y -= 13.0
page.plot([RX, RX + 12], [leg_y, leg_y], color=INK, lw=0.35, zorder=25)
page.text(RX + 16, leg_y, "等高线（5 m 间距）", fontproperties=fp(FONT_SANS, 7.8), color=INK, va="center", zorder=25)
page.plot([705, 717], [leg_y, leg_y], color=INK, lw=0.9, zorder=25)
page.text(721, leg_y, "计曲线（25 m 标注）", fontproperties=fp(FONT_SANS, 7.8), color=INK, va="center", zorder=25)
leg_y -= 12.3
page.plot([RX, RX + 12], [leg_y, leg_y], color=INK, lw=0.22, alpha=0.65, zorder=25)
page.text(RX + 16, leg_y, "首曲线（5 m）", fontproperties=fp(FONT_SANS, 7.8), color=INK, va="center", zorder=25)
page.add_patch(Circle((710.5, leg_y), 4.0, facecolor=PAPER, edgecolor=INK, lw=0.6, zorder=25))
page.text(710.5, leg_y - 0.15, "08", ha="center", va="center", color=INK, fontproperties=fp(FONT_SANS_B, 4.9), zorder=26)
page.text(721, leg_y, "建筑编号（对应索引）", fontproperties=fp(FONT_SANS, 7.8), color=INK, va="center", zorder=25)

# road / paved path legend
leg_road_y = 461.0
page.add_patch(Rectangle((RX, leg_road_y - 4), 12, 8, facecolor="#ecece8", edgecolor=INK, lw=0.45, zorder=25))
for jj in range(3):
    for ii in range(6):
        page.plot([RX + 1.2 + ii * 1.9 + (jj % 2) * 0.5], [leg_road_y - 2.6 + jj * 2.2],
                  marker=".", ms=0.55, color=INK, zorder=26)
page.text(RX + 16, leg_road_y, "道路 / 铺装（点网纹）",
          fontproperties=fp(FONT_SANS, 7.2), color=INK, va="center", zorder=25)
# hidden work swatch
page.add_patch(Rectangle((705, leg_road_y - 4), 12, 8, facecolor="#f8f8f4", edgecolor=INK, lw=0.35, zorder=25))
for kk in range(4):
    page.plot([707 + kk * 2.7, 709.6 + kk * 2.7], [leg_road_y - 3, leg_road_y + 3], color=INK,
              lw=0.38, linestyle=(0, (2.0, 1.4)), zorder=26)
page.text(721, leg_road_y, "下穿 / 隧道（虚线）", fontproperties=fp(FONT_SANS, 7.2), color=INK, va="center", zorder=25)

# ---------- building index: 2–3 columns depending on building count ----------
idx_title_y = 441.0
page.text(RX, idx_title_y, "建筑索引  /  BUILDING KEY", fontproperties=fp(FONT_SERIF, 13.0), color=INK, va="baseline", zorder=25)
page.text(820, idx_title_y, f"共 {len(buildings)} 处", ha="right", fontproperties=fp(FONT_SANS, 7.8), color=INK, va="baseline", zorder=25)
page.plot([RX, 820], [idx_title_y - 5.0, idx_title_y - 5.0], color=INK, lw=0.55, zorder=25)
index_cols = 3 if len(buildings) > 56 else 2
per_col = math.ceil(len(buildings) / index_cols)
index_left, index_right = RX, 820.0
col_step = (index_right - index_left) / index_cols
if index_cols == 3:
    col_x = [index_left + ci * col_step for ci in range(index_cols)]
    dx_name, dx_x, dx_z, f_name, f_idx, f_coord = 12.0, 68.0, 91.0, 7.0, 6.8, 5.9
else:
    col_x = [index_left, index_left + 145.0]
    dx_name, dx_x, dx_z, f_name, f_idx, f_coord = 13.0, 104.0, 138.0, 6.85, 6.85, 5.8
row_y0 = idx_title_y - 22.0
row_step = 5.45
for ci in range(index_cols):
    cx = col_x[ci]
    page.text(cx, row_y0 + 6.3, "编号", fontproperties=fp(FONT_SANS, 6.0), color=INK, zorder=25)
    page.text(cx + dx_name, row_y0 + 6.3, "名称", fontproperties=fp(FONT_SANS, 6.0), color=INK, zorder=25)
    page.text(cx + dx_x, row_y0 + 6.3, "X", fontproperties=fp(FONT_SANS, 6.0), color=INK, ha="right", zorder=25)
    page.text(cx + dx_z, row_y0 + 6.3, "Z", fontproperties=fp(FONT_SANS, 6.0), color=INK, ha="right", zorder=25)
    page.plot([cx, cx + dx_z], [row_y0 + 4.8, row_y0 + 4.8], color=INK, lw=0.35, zorder=25)
for i, b in enumerate(buildings):
    ci, ri = divmod(i, per_col)
    cx = col_x[ci]
    yy_ = row_y0 - ri * row_step
    page.text(cx, yy_, f"{int(b['id']):02d}", fontproperties=fp(FONT_SANS, f_idx), color=INK, va="top", zorder=25)
    page.text(cx + dx_name, yy_, b["name"], fontproperties=fp(FONT_SANS, f_name), color=INK, va="top", zorder=25)
    page.text(cx + dx_x, yy_, str(b["x"]), fontproperties=fp(FONT_MONO, f_coord), color=INK, va="top", ha="right", zorder=25)
    page.text(cx + dx_z, yy_, str(b["z"]), fontproperties=fp(FONT_MONO, f_coord), color=INK, va="top", ha="right", zorder=25)
last_y = row_y0 - (per_col - 1) * row_step - 3.0
page.plot([RX, 820], [last_y - 4.0, last_y - 4.0], color=INK, lw=0.45, zorder=25)

# ---------- notes ----------
note_y = last_y - 13.0
page.text(RX, note_y, "图纸说明  /  NOTES", fontproperties=fp(FONT_SERIF, 12.0), color=INK, va="baseline", zorder=25)
notes = [
    f"1. 本图依据 Qionghua{VERSION_NUM} 设计快照绘制；平面范围 912 × 912 m，图面为上北下南、X 向东、Z 向南。",
    f"2. 等高线由 Qionghua{VERSION_NUM} 可见地表（地面与铺装顶层）平滑提取；高程 H = Minecraft Y（m），",
    "    等高距 5 m，计曲线 25 m 注记。",
    "3. 建筑、平台与道路按顶层实体表面采样（剔除灯、链、栏等薄附着件）；斜线为建筑与硬质平台，",
    "    细横线为水体，点纹为植被；树冠圆仅示意冠幅。",
    f"4. 水面处不绘制等高线；{len(buildings)} 处建筑编号对应上方索引。图例与线型按风景园林总平面图习惯简化，",
    "    不替代施工图或实测地形。",
]
ty = note_y - 10.0
for note in notes:
    page.text(RX, ty, note, fontproperties=fp(FONT_SANS, 6.35), color=INK, va="baseline", zorder=25)
    ty -= 8.8

# ---------- title block (bottom right) ----------
TB_X, TB_Y, TB_W, TB_H = 533.0, 80.0, 287.0, 91.0
page.add_patch(Rectangle((TB_X, TB_Y), TB_W, TB_H, fill=False, ec=INK, lw=0.95, zorder=30))
for yy_ in (TB_Y + 24, TB_Y + 46, TB_Y + 67):
    page.plot([TB_X, TB_X + TB_W], [yy_, yy_], color=INK, lw=0.55, zorder=30)
for xx_ in (TB_X + 144.0,):
    page.plot([xx_, xx_], [TB_Y, TB_Y + 67], color=INK, lw=0.55, zorder=30)
# top cell
page.text(TB_X + 7.0, TB_Y + 75.0, "琼华宫 · 园林总平面设计图", fontproperties=fp(FONT_SERIF, 16.5), color=INK, va="baseline", zorder=31)
page.text(TB_X + TB_W - 7.0, TB_Y + 75.0, "MASTER PLAN", ha="right", fontproperties=fp(FONT_SANS, 6.8), color=INK, va="baseline", zorder=31)
page.text(TB_X + 7.0, TB_Y + 58.0, f"制图  {AUTHOR}", fontproperties=fp(FONT_SANS, 8.2), color=INK, va="baseline", zorder=31)
page.text(TB_X + 151.0, TB_Y + 58.0, "图号  L-01", fontproperties=fp(FONT_SANS, 8.2), color=INK, va="baseline", zorder=31)
page.text(TB_X + 7.0, TB_Y + 35.0, "比例  1:2000（A1 图纸）", fontproperties=fp(FONT_SANS, 8.2), color=INK, va="baseline", zorder=31)
page.text(TB_X + 151.0, TB_Y + 35.0, f"版本  {VERSION}", fontproperties=fp(FONT_SANS, 8.2), color=INK, va="baseline", zorder=31)
page.text(TB_X + 7.0, TB_Y + 13.5, "等高距  5 m　·　计曲线  25 m", fontproperties=fp(FONT_SANS, 7.6), color=INK, va="baseline", zorder=31)
page.text(TB_X + 151.0, TB_Y + 13.5, "高程基准  H = MC Y (m)", fontproperties=fp(FONT_SANS, 7.6), color=INK, va="baseline", zorder=31)

# ---------- footer left ----------
page.text(50, 29.5, f"{VERSION}  ·  数字园林图志  /  MONOCHROME LANDSCAPE MASTER PLAN", fontproperties=fp(FONT_SANS, 6.0), color=INK, va="baseline", zorder=25)
page.text(50, 23.0, "比例 1:2000  ·  1 m = 0.5 mm（A1 原幅）  ·  单色图墨线版", fontproperties=fp(FONT_SANS, 6.0), color=INK, va="baseline", zorder=25)

# save
png = HERE / (OUT_BASE + ".png")
pdf = HERE / (OUT_BASE + ".pdf")
fig.savefig(png, dpi=220, facecolor=PAPER)
fig.savefig(pdf, format="pdf", facecolor=PAPER)
plt.close(fig)

# ---------- contour GeoJSON (supplementary data) ----------
features = []
for li, level in enumerate(cs.levels):
    segs = cs.allsegs[li]
    lines = []
    for seg in segs:
        if len(seg) >= 2:
            # x east, y north (contour axes already use north-up y)
            lines.append([[round(float(xx_), 2), round(float(yy_), 2)] for xx_, yy_ in seg])
    if lines:
        features.append({"type": "Feature", "properties": {"elevation_m": float(level), "index_contour": bool(int(round(level)) % 25 == 0), "interval_m": 5, "elevation_datum": "Minecraft Y in metres; local grid E=x+456, N=456-z"},
                         "geometry": {"type": "MultiLineString", "coordinates": lines}})
gj = {"type": "FeatureCollection", "name": f"Qionghua{VERSION_NUM}_topographic_contours", "metadata": {"source": f"Qionghua{VERSION_NUM} voxel snapshot; ground/paver top surface; Gaussian sigma 3.5 m; water masked", "interval_m": 5, "index_interval_m": 25, "grid": "912 x 912 m local design grid; E=x+456, N=456-z", "horizontal_datum": "nominal 1 voxel = 1 m", "elevation_datum": "H = Minecraft Y (metres; save-array y index minus 63)", "note": "Illustrative topographic overlay for the monochrome landscape master plan, not surveyed terrain."}, "features": features}
( HERE / f"Qionghua{VERSION_NUM}_contours.geojson").write_text(json.dumps(gj, ensure_ascii=False), encoding="utf8")
print(json.dumps({"png": str(png), "pdf": str(pdf), "size_px": [int(841 * 220 / 25.4), int(594 * 220 / 25.4)], "levels": len(LEVELS), "index_levels": INDEX, "contour_features": len(features), "tree_symbols": len(px), "road_cells": int(road.sum()), "route_cells": int((route_y > -9999).sum()), "road_minus_top": [int(route_gap[route_y > -9999].min()), int(route_gap[route_y > -9999].max())], "hidden_route_cells": int(hidden_route.sum()), "tunnel_components": len(tunnel_info), "tunnel_cells": int(covered_tunnel.sum()), "tunnel_info": tunnel_info, "built_share": float(built.mean()), "water_share": float(water.mean()), "veg_share": float(veg.mean()), "ground_minmax_m": [float(ground_h.min()), float(ground_h.max())], "smoothed_dem_minmax_m": [float(dem.min()), float(dem.max())]}, ensure_ascii=False, indent=1))
