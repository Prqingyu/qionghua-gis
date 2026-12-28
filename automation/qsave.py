# -*- coding: utf-8 -*-
"""Shared discovery/normalisation helpers for ImperialGarden save snapshots.

A save snapshot is publishable only when both
  E:/mcbuild/ImperialGarden/.local/site{v}.npy
  E:/mcbuild/ImperialGarden/outputs/Tianque{v}/audit.json
exist and the audit has a non-empty building list.
"""
from __future__ import annotations
import json
import re
from pathlib import Path

SRC = Path(r"E:\mcbuild\ImperialGarden")
WORLD_RE = re.compile(r"^Qionghua(\d+)$")
RENAME11 = ["金水门", "承天门", "启明楼", "望舒楼", "太仪殿", "琼音堂", "华景堂", "丹霄殿", "司辰阁", "司命阁", "天枢阁"]
# Qionghua36-era audit entries for the twelve northern village places omitted
# size/levels/style. Those footprints are stable names; unknown future entries
# get a conservative 24 x 22 m landmark card so the viewer can still fly to them.
VILLAGE_SIZE = {
    "西上院": (31, 27, "home"), "西中院": (31, 27, "home"), "西下院": (31, 27, "home"),
    "东上院": (31, 27, "home"), "东中院": (31, 27, "home"), "东下院": (31, 27, "home"),
    "食堂": (35, 21, "dining"), "库房": (27, 17, "store"), "井院": (24, 24, "well"),
    "西圃": (21, 15, "garden"), "东圃": (21, 15, "garden"), "晒场": (21, 15, "yard"),
}


def versions(src: Path = SRC) -> list[int]:
    out = []
    if not src.exists():
        return out
    for a in (src / "outputs").glob("Tianque*/audit.json"):
        m = re.fullmatch(r"Tianque(\d+)", a.parent.name)
        if not m:
            continue
        v = int(m.group(1))
        site = src / ".local" / f"site{v}.npy"
        if not site.exists():
            continue
        try:
            d = json.loads(a.read_text(encoding="utf8"))
        except Exception:
            continue
        if d.get("buildings") and d.get("shape") and d.get("nonair", 0) > 0 and d.get("palette"):
            out.append(v)
    return sorted(set(out))


def latest(src: Path = SRC) -> int:
    vs = versions(src)
    if not vs:
        raise RuntimeError(f"no complete save snapshot under {src}")
    return vs[-1]


def load(version: int, src: Path = SRC):
    audit_p = src / "outputs" / f"Tianque{version}" / "audit.json"
    site_p = src / ".local" / f"site{version}.npy"
    if not (audit_p.exists() and site_p.exists()):
        raise FileNotFoundError(f"Qionghua{version}: missing audit or site array")
    return json.loads(audit_p.read_text(encoding="utf8")), site_p, audit_p


def normalise_buildings(audit: dict) -> list[dict]:
    """Public display names + viewer/export-safe size/style/levels for all entries."""
    fallback = []
    try:
        fp = SRC / "outputs" / "Tianque10" / "audit.json"
        fallback = json.loads(fp.read_text(encoding="utf8")).get("buildings", [])
    except Exception:
        pass
    out = []
    for i, b0 in enumerate(audit.get("buildings", [])):
        b = dict(b0)
        # repair replacement-character names from the older fallback list when possible
        if "\ufffd" in str(b.get("name", "")) and i < len(fallback):
            b["name"] = fallback[i]["name"]
        if i < len(RENAME11):
            b["name"] = RENAME11[i]
        if "size" not in b:
            w, d, style = VILLAGE_SIZE.get(b.get("name"), (24, 22, "village"))
            b["size"] = [w, d]
            b.setdefault("style", style)
            b.setdefault("levels", 1)
        if not b.get("style"):
            b["style"] = "blossom" if "樱" in b.get("name", "") else "home"
        if "levels" not in b:
            b["levels"] = 1
        out.append(b)
    return out


_CN = "零一二三四五六七八九"
def cn_number(n: int) -> str:
    """Chinese numeral adequate for attainable save releases (up to 999)."""
    n = int(n)
    if n < 10:
        return _CN[n]
    if n < 20:
        return "十" + (_CN[n - 10] if n > 10 else "")
    if n < 100:
        tens, ones = divmod(n, 10)
        return _CN[tens] + "十" + (_CN[ones] if ones else "")
    if n < 1000:
        h, r = divmod(n, 100)
        return _CN[h] + "百" + ("零" if 0 < r < 10 else "") + (cn_number(r) if r else "")
    return str(n)
