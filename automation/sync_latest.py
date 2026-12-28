# -*- coding: utf-8 -*-
"""One-command save -> drawings + interactive atlas + online 3D sync.

Detects the newest complete Qionghua save snapshot under E:\\mcbuild\\ImperialGarden
(.local/siteN.npy + outputs/TianqueN/audit.json), rebuilds all three products, syncs
the three GitHub working trees, commits them and publishes via the GitHub API.

Usage:
  python automation/sync_latest.py                 # only if a newer complete snapshot exists
  python automation/sync_latest.py --force         # rebuild/publish current latest
  python automation/sync_latest.py --version 45 --previous 36 --skip-publish
  python automation/sync_latest.py --check          # report only, no work

state: automation/state.json; log: automation/logs/sync.log
"""
from __future__ import annotations
import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from automation import qsave
from automation.publish_github import publish, token

SRC = Path(r"E:\mcbuild\ImperialGarden")
PY = SRC / ".venv" / "Scripts" / "python.exe"
WS = ROOT.parent
ATLAS = WS / "_gh" / "qionghua-atlas"
PUB = WS / "_gh" / "qionghua-gis"
PAGES = WS / "_gh" / "pages-site"
STATE = HERE / "state.json"
LOGDIR = HERE / "logs"
LOCK = HERE / "sync.lock"


def log(msg):
    LOGDIR.mkdir(exist_ok=True)
    line = f"[{dt.datetime.now().isoformat(timespec='seconds')}] {msg}"
    print(line, flush=True)
    with open(LOGDIR / "sync.log", "a", encoding="utf8") as f:
        f.write(line + "\n")


def run(cmd, env=None, cwd=ROOT):
    e = os.environ.copy()
    e["PYTHONIOENCODING"] = "utf-8"
    if env:
        e.update({k: str(v) for k, v in env.items()})
    log("run: " + " ".join(str(x) for x in cmd))
    t = time.time()
    subprocess.run([str(x) for x in cmd], cwd=str(cwd), env=e, check=True)
    log(f"done in {time.time()-t:.1f}s")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True, encoding="utf-8")


def clean_generated_drawings(v: int):
    d = ROOT / "drawings"
    pat = __import__("re").compile(r"^(Prqingyu_琼华宫(\d+)_(单色园林设计图|主建筑屋顶层与主层平面)\.(png|pdf)|Qionghua(\d+)_contours\.geojson)$")
    removed = []
    for p in list(d.iterdir()):
        if not p.is_file():
            continue
        m = pat.match(p.name)
        if m:
            num = int(m.group(2) or m.group(5))
            if num != v:
                p.unlink(); removed.append(p.name)
    datadir = d / "_data"
    if datadir.exists():
        shutil.rmtree(datadir, ignore_errors=True)
    if removed:
        log(f"removed old drawing artifacts: {removed}")


def copy_if_changed(src: Path, dst: Path):
    if src.is_file() and (not dst.exists() or src.stat().st_size != dst.stat().st_size or src.read_bytes() != dst.read_bytes()):
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def sync_public_main(v: int):
    """Copy public-safe code/data/drawings from workspace to the public main checkout."""
    # tracked files in public main (except its own .gitignore layout)
    tracked = [p for p in git(PUB, "ls-files", "-z").split("\0") if p]
    for rel in tracked:
        if rel == ".gitignore":
            continue
        copy_if_changed(ROOT / rel, PUB / rel)
    # refresh drawings wholesale, dropping stale issue files
    dst = PUB / "drawings"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(ROOT / "drawings", dst, ignore=shutil.ignore_patterns("_data", "__pycache__", "*.pyc"))
    # refresh automation code (not runtime state/log/lock)
    dst = PUB / "automation"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(HERE, dst, ignore=shutil.ignore_patterns("state.json", "logs", "__pycache__", "*.pyc", "sync.lock", "*.ps1"))
    # current release screenshots
    for src in (ROOT / "reports" / "shots").glob(f"qionghua{v}-*.png"):
        copy_if_changed(src, PUB / "reports" / "shots" / src.name)
    latest_overview = ROOT / "reports" / "shots" / f"qionghua{v}-overview.png"
    if latest_overview.exists():
        copy_if_changed(latest_overview, PUB / "reports" / "shots" / "overview.png")
    log("public main staging synced")


def sync_pages(v: int):
    """Refresh gh-pages deployment tree: full tiles, viewer, data, current PDFs."""
    for f in sorted((ROOT / "tiles").glob("*.glb")):
        copy_if_changed(f, PAGES / "tiles" / f.name)
    # remove tiles that no longer exist in the current build
    current = {f.name for f in (ROOT / "tiles").glob("*.glb")}
    removed = 0
    for f in (PAGES / "tiles").glob("*.glb"):
        if f.name not in current:
            f.unlink(); removed += 1
    for f in ["tileset.json", "data/world_meta.json", "data/build_stats.json", "data/atlas_index.json", "data/georef.json", "data/atlas.png"]:
        copy_if_changed(ROOT / f, PAGES / f)
    # viewer (vendor unchanged but cheap enough to compare per file)
    src, dst = ROOT / "viewer", PAGES / "viewer"
    for f in src.rglob("*"):
        if f.is_file():
            copy_if_changed(f, dst / f.relative_to(src))
    # only current drawing PDFs are exposed on the site
    d = PAGES / "drawings"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir()
    for f in (ROOT / "drawings").glob(f"Prqingyu_琼华宫{v}_*.pdf"):
        shutil.copy2(f, d / f.name)
    if removed:
        log(f"removed obsolete deployed tiles: {removed}")
    log("gh-pages staging synced")


def commit_repo(repo: Path, message: str, ignore_missing=False):
    st = git(repo, "status", "--porcelain")
    if not st.strip():
        log(f"{repo.name}: nothing to commit")
        return
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", message], check=True)
    log(f"{repo.name}: committed {git(repo, 'rev-parse', '--short', 'HEAD').strip()}")


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf8"))
    return {"last_version": None}


def save_state(v: int, extra: dict | None = None):
    st = {"last_version": v, "last_success_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    if extra:
        st.update(extra)
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", type=int, default=None)
    ap.add_argument("--previous", type=int, default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--skip-publish", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-lock", action="store_true", help="internal: do not re-acquire lock")
    args = ap.parse_args()
    latest = args.version or qsave.latest(SRC)
    st = load_state()
    log(f"sync_latest latest={latest} state={st.get('last_version')}")
    if args.check:
        print(json.dumps({"latest": latest, "state": st}, ensure_ascii=False))
        return
    if not args.force and st.get("last_version") is not None and latest <= int(st["last_version"]):
        log("no newer complete snapshot; skip")
        return
    # simple mutex: a stale lock older than 12h is cleared; otherwise skip this run
    if not args.no_lock:
        if LOCK.exists() and time.time() - LOCK.stat().st_mtime < 12 * 3600:
            log("another sync is running; skip this scheduled tick")
            return
        LOCK.write_text(str(os.getpid()))
    try:
        prev = args.previous if args.previous is not None else st.get("last_version")
        v = latest
        if prev is not None and int(prev) >= v:
            prev = None
        env = {"QIONGHUA_VERSION": v}
        log(f"building Qionghua{v} (previous={prev})")
        # 1) A1 drawings + GeoJSON
        run([PY, ROOT / "drawings" / "make_qionghua36_monochrome_plan.py"], env)
        run([PY, ROOT / "drawings" / "make_qionghua36_main_hall_details.py"], env)
        clean_generated_drawings(v)
        # 2) interactive 2D atlas (map/plan/buildings/names + page metadata) + gallery on 45
        atlas_cmd = [PY, ROOT / "automation" / "build_atlas_site.py", "--version", v, "--out", ATLAS]
        if prev is not None:
            atlas_cmd += ["--previous", prev]
        run(atlas_cmd)
        # 3) 3D Tiles and viewer data
        run([PY, ROOT / "pipeline" / "extract_meta.py", "--version", v])
        run([PY, ROOT / "pipeline" / "build_atlas.py"])
        for t in (ROOT / "tiles").glob("*.glb"):
            t.unlink()
        run([PY, ROOT / "pipeline" / "build_tiles.py", "--site", SRC / ".local" / f"site{v}.npy", "--workers", 8,
             "--out", ROOT / "tiles", "--stats", ROOT / "data" / "build_stats.json"])
        run([PY, ROOT / "pipeline" / "make_tileset.py"])
        run([PY, ROOT / "pipeline" / "make_exports.py"])
        # 4) stage public repos
        sync_public_main(v)
        sync_pages(v)
        msg = f"Qionghua{v}: sync drawings, interactive atlas and online 3D"
        # commit local workspace too (large private package, no push from here)
        commit_repo(ROOT, msg)
        commit_repo(ATLAS, f"Update interactive atlas to Qionghua{v}")
        commit_repo(PUB, f"Update viewer, metadata and drawings to Qionghua{v}")
        commit_repo(PAGES, f"Deploy Qionghua{v} 3D site and drawings")
        out = {"version": v}
        if not args.skip_publish:
            tok = token()
            out["atlas_commit"] = publish(ATLAS, "Prqingyu", "qionghua-atlas", "main", f"Update interactive atlas to Qionghua{v}", tok)
            out["public_main_commit"] = publish(PUB, "Prqingyu", "qionghua-gis", "main", f"Update viewer, metadata and drawings to Qionghua{v}", tok)
            out["pages_commit"] = publish(PAGES, "Prqingyu", "qionghua-gis", "gh-pages", f"Deploy Qionghua{v} 3D tiles, {len(json.loads((ROOT/'data'/'world_meta.json').read_text(encoding='utf8'))['buildings'])} buildings, viewer and drawings", tok)
        save_state(v, out)
        log("SUCCESS " + json.dumps(out, ensure_ascii=False))
    finally:
        if not args.no_lock and LOCK.exists():
            LOCK.unlink()


if __name__ == "__main__":
    main()
