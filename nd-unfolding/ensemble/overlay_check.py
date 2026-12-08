#!/usr/bin/env python3
"""ENSEMBLE (B): proof that a pinned deploy's ``nd-unfolding/ensemble/`` overlay is inert (the director's condition
of 2026-12-07 on CODE_PIN deploys). DRAFT; binds nothing.

A class's reruns run from a clean clone at the commit that equals its references' code record (CODE_PIN), with the
ensemble files added. This check, run in the deploy before any member, PASSES only if:
1. ``HEAD`` is exactly ``--pin`` (a full sha);
2. no tracked file differs from the pin (``git diff --quiet HEAD`` and ``git diff --cached --quiet``), so the overlay
   changed no tracked byte;
3. every untracked path lies under the overlay directory (default ``nd-unfolding/ensemble/``) and no overlay path is
   tracked at the pin (the overlay ADDS files only);
4. every ``--writer-file`` hashes, on disk, to the pin's blob of the same path, and, where ``--expect`` gives a
   recorded sha256 for it (the references' meta ``code_sha256``), to that too;
5. every hooked function's source (``--hook module:attr``, imported from the deploy) lies in a writer file of item 4.

It prints one JSON verdict line and writes it to ``--out`` (refusing to overwrite). Exit 0 PASS, 9 STOP.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import inspect
import json
import re
import subprocess
import sys
from pathlib import Path

RC_STOP = 9


def git(deploy: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(deploy), *args], capture_output=True)


def blob_sha256(deploy: Path, pin: str, rel: str) -> str | None:
    r = git(deploy, "show", f"{pin}:{rel}")
    return hashlib.sha256(r.stdout).hexdigest() if r.returncode == 0 else None


def check(deploy: Path, pin: str, writer_files: list[str], expect: dict[str, str], hooks: list[str],
          overlay: str = "nd-unfolding/ensemble/") -> dict:
    deploy = deploy.resolve()
    out: dict = {"schema": "ensemble-overlay-check/1", "pin": pin, "overlay": overlay, "items": {}}
    it = out["items"]
    head = git(deploy, "rev-parse", "HEAD").stdout.decode().strip()
    it["head_is_pin"] = {"pass": bool(re.fullmatch(r"[0-9a-f]{40}", pin)) and head == pin, "head": head}
    wt = git(deploy, "diff", "--quiet", "HEAD").returncode
    ix = git(deploy, "diff", "--cached", "--quiet").returncode
    it["no_tracked_change"] = {"pass": wt == 0 and ix == 0, "worktree_rc": wt, "index_rc": ix}
    untracked = [p for p in git(deploy, "ls-files", "--others", "--exclude-standard", "-z").stdout.decode().split("\0") if p]
    ignored = [p for p in git(deploy, "ls-files", "--others", "--ignored", "--exclude-standard", "-z").stdout.decode().split("\0")
               if p and "__pycache__/" not in p and not p.endswith(".pyc")]
    outside = sorted(p for p in untracked + ignored if not p.startswith(overlay))
    tracked_overlay = [p for p in git(deploy, "ls-tree", "-r", "--name-only", pin, "--", overlay).stdout.decode().split("\n") if p]
    it["overlay_adds_only"] = {"pass": not outside and not tracked_overlay and any(p.startswith(overlay) for p in untracked),
                               "outside_overlay": outside[:20], "overlay_tracked_at_pin": tracked_overlay[:20],
                               "overlay_files": sorted(p for p in untracked if p.startswith(overlay))}
    files = {}
    for rel in writer_files:
        p = deploy / rel
        disk = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
        pinned = blob_sha256(deploy, pin, rel)
        want = expect.get(rel)
        files[rel] = {"pass": disk is not None and disk == pinned and (want is None or want == disk),
                      "disk": disk, "pin_blob": pinned, "recorded": want}
    it["writer_files"] = {"pass": bool(files) and all(v["pass"] for v in files.values()), "files": files}
    hk = {}
    if hooks:
        for d in (str(deploy / "nd-unfolding"), str(deploy / "nd-unfolding" / "pv-ladder"), str(deploy / overlay)):
            if d not in sys.path:
                sys.path.insert(0, d)
    for h in hooks:
        mod, attr = h.split(":")
        try:
            src = Path(inspect.getsourcefile(getattr(importlib.import_module(mod), attr))).resolve()
            rel = str(src.relative_to(deploy))
            hk[h] = {"pass": rel in files and files[rel]["pass"], "file": rel}
        except Exception as exc:                       # an import failure is a STOP with its reason
            hk[h] = {"pass": False, "error": f"{type(exc).__name__}: {exc}"}
    it["hooks_in_pinned_files"] = {"pass": all(v["pass"] for v in hk.values()), "hooks": hk}
    out["pass"] = all(v["pass"] for v in it.values())
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="overlay_check")
    ap.add_argument("--deploy", type=Path, required=True)
    ap.add_argument("--pin", required=True)
    ap.add_argument("--writer-file", action="append", default=[], help="repo-relative path, repeatable")
    ap.add_argument("--expect", type=Path, default=None, help="JSON {repo-relative path: recorded sha256}")
    ap.add_argument("--hook", action="append", default=[], help="module:attr, repeatable")
    ap.add_argument("--overlay", default="nd-unfolding/ensemble/")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists():
        print(f"refusing to overwrite {a.out}", file=sys.stderr)
        return 3
    res = check(a.deploy, a.pin, a.writer_file, json.loads(a.expect.read_text()) if a.expect else {}, a.hook, a.overlay)
    a.out.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"overlay_check": "PASS" if res["pass"] else "STOP",
                      "failed": [k for k, v in res["items"].items() if not v["pass"]]}))
    return 0 if res["pass"] else RC_STOP


if __name__ == "__main__":
    sys.exit(main())
