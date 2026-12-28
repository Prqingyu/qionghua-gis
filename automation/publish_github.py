# -*- coding: utf-8 -*-
"""Publish a local git branch to GitHub through the Git Data API.

Works even when the usual git HTTPS transport is reset by unstable networks.
The local checkout must be committed first. Only blobs whose git SHA differs from
the remote branch tree are uploaded; deletions are carried in the new tree.
Usage: python automation/publish_github.py --workdir _gh/qionghua-atlas --branch main --message "..."
"""
from __future__ import annotations
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def token():
    return subprocess.check_output(["gh", "auth", "token"], text=True).strip()


def api(tok, method, path, data=None, timeout=300, tries=5):
    url = "https://api.github.com" + path
    tmp = None
    if data is not None:
        tmp = Path(os.environ.get("TEMP", ".")) / f"qsave_gh_payload_{os.getpid()}.json"
        tmp.write_text(json.dumps(data), encoding="utf8")
    last = ""
    for k in range(tries):
        cmd = ["curl.exe", "-sS", "--fail-with-body", "--max-time", str(timeout), "--connect-timeout", "15",
               "-X", method, "-H", "Authorization: Bearer " + tok,
               "-H", "Accept: application/vnd.github+json", "-H", "Content-Type: application/json",
               "-A", "qionghua-archive-publisher"]
        if tmp is not None:
            cmd += ["--data-binary", "@" + str(tmp)]
        cmd += [url]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0 and r.stdout.strip():
            try:
                return json.loads(r.stdout)
            except Exception:
                last = r.stdout[:200]
        else:
            last = ((r.stderr or "") + " " + (r.stdout or ""))[:240]
        print(f"  API retry {k+1} {method} {path}: {last[:160]}", flush=True)
        time.sleep(2 + 2 * k)
    raise RuntimeError(f"GitHub API failed after {tries} tries: {last}")


def git(workdir, *args, binary=False):
    return subprocess.check_output(["git", "-C", str(workdir), *args], text=not binary)


def local_tree(workdir):
    """path -> (mode, blob sha) for the committed local branch HEAD."""
    out = git(workdir, "ls-tree", "-r", "-z", "HEAD", binary=True)
    res = {}
    for rec in out.split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        mode, typ, sha = meta.decode().split()
        if typ == "blob":
            res[path.decode("utf-8")] = (mode, sha)
    return res


def remote_tree(local_tree_map):
    pass


def publish(workdir: Path, owner: str, repo: str, branch: str, message: str, token_value: str):
    workdir = workdir.resolve()
    status = git(workdir, "status", "--porcelain").strip()
    if status:
        raise RuntimeError(f"{workdir} has uncommitted changes; commit before publishing")
    # resolve remote branch and its recursive tree
    ref = api(token_value, "GET", f"/repos/{owner}/{repo}/git/ref/heads/{branch}")
    head = ref["object"]["sha"]
    commit = api(token_value, "GET", f"/repos/{owner}/{repo}/git/commits/{head}")
    base_tree = commit["tree"]["sha"]
    tree = api(token_value, "GET", f"/repos/{owner}/{repo}/git/trees/{base_tree}?recursive=1")
    remote = {e["path"]: (e["mode"], e["sha"]) for e in tree["tree"] if e.get("type") == "blob"}
    local = local_tree(workdir)
    changed = [p for p, (m, sha) in local.items() if remote.get(p, ("", ""))[1] != sha]
    deleted = [p for p in remote if p not in local]
    if not changed and not deleted:
        print(f"{owner}/{repo}@{branch} already up to date ({head[:8]})")
        return head
    print(f"{owner}/{repo}@{branch}: {len(changed)} changed, {len(deleted)} deleted", flush=True)
    entries = []
    for p in changed:
        # Upload the exact blob stored in the local commit, not the working-tree
        # bytes: on Windows core.autocrlf may turn LF blobs into CRLF on disk,
        # which would make the remote SHA differ forever and re-upload text files
        # on every run.
        b = subprocess.check_output(["git", "-C", str(workdir), "cat-file", "blob", f"HEAD:{p}"])
        # retry happens inside api()
        blob = api(token_value, "POST", f"/repos/{owner}/{repo}/git/blobs",
                   {"content": __import__("base64").b64encode(b).decode(), "encoding": "base64"}, tries=5)
        entries.append({"path": p, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        print(f"  + {p} ({len(b)} B)", flush=True)
    for p in deleted:
        entries.append({"path": p, "mode": "100644", "type": "blob", "sha": None})
        print(f"  - {p}", flush=True)
    new_tree = api(token_value, "POST", f"/repos/{owner}/{repo}/git/trees",
                   {"base_tree": base_tree, "tree": entries})
    new_commit = api(token_value, "POST", f"/repos/{owner}/{repo}/git/commits",
                     {"message": message, "tree": new_tree["sha"], "parents": [head]})
    api(token_value, "PATCH", f"/repos/{owner}/{repo}/git/refs/heads/{branch}",
        {"sha": new_commit["sha"], "force": False})
    print(f"published {owner}/{repo}@{branch} {head[:8]} -> {new_commit['sha'][:8]}", flush=True)
    return new_commit["sha"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--repo", default="Prqingyu/qionghua-atlas")
    ap.add_argument("--branch", required=True)
    ap.add_argument("--message", required=True)
    args = ap.parse_args()
    owner, repo = args.repo.split("/")
    publish(Path(args.workdir), owner, repo, args.branch, args.message, token())


if __name__ == "__main__":
    main()
