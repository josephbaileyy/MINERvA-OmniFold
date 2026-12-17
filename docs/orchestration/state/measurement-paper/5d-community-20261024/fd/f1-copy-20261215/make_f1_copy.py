#!/usr/bin/env python3
"""Fill the F1 CFS copy launcher's pin and render its fleet blocks.

    python3 -B make_f1_copy.py            write connect_f1_copy.sh: SCRIPT_SHA = f1_copy.py's sha256, then
                                             render the fleet power predicate + portability block (render_power.apply)
    python3 -B make_f1_copy.py --check    exit 1 (and change nothing) if the launcher is not what a fill would write
    python3 -B make_f1_copy.py --diff     write port-vs-2211.diff: this package against LR's #2211 files at LR_REV
                                          (test_f1_copy.py fails if the committed diff is not what this writes)

The chain: f1_copy.py's bytes in this checkout -> SCRIPT_SHA in connect_f1_copy.sh -> render_power.apply ->
the launcher's sha256 in each GO. The digest is computed here from bytes; none is typed. A carriage return refuses.
"""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
_rp = importlib.util.spec_from_file_location("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")
render_power = importlib.util.module_from_spec(_rp)
_rp.loader.exec_module(render_power)
SCRIPT, CONNECT = HERE / "f1_copy.py", HERE / "connect_f1_copy.sh"
LR = "docs/orchestration/state/v2-20261130/gen5d-refs-cfs-20261215"   # PR #2211, the package this one ports
LR_REV = "86c36f17aef574ba25b32a5f48258b50e0d8193a"   # its last commit on main (read 1: a fixed reference, not HEAD)
PORT = [("gen5d_refs_copy.py", "f1_copy.py"), ("connect_gen5d_refs.sh", "connect_f1_copy.sh"),
        ("make_gen5d_refs.py", "make_f1_copy.py"), ("test_gen5d_refs.py", "test_f1_copy.py"),
        ("mutants_gen5d_refs.py", "mutants_f1_copy.py")]
DIFF = HERE / "port-vs-2211.diff"


def port_diff(rev: str = LR_REV) -> str:
    """the unified diff (difflib, 3 lines of context) of each LR file at `rev` against this package's working file"""
    here = HERE.relative_to(REPO).as_posix()
    out = []
    for a, b in PORT:
        old = subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:{LR}/{a}"], capture_output=True, check=True,
                             text=True).stdout.splitlines(keepends=True)
        new = (HERE / b).read_text().splitlines(keepends=True)
        out.extend(difflib.unified_diff(old, new, f"a/{LR}/{a}", f"b/{here}/{b}"))
    return "".join(out)


def filled(text: str, script_sha: str) -> str:
    out, n = re.subn(r"^SCRIPT_SHA=\S*$", f"SCRIPT_SHA={script_sha}", text, flags=re.M)
    if n != 1:
        raise SystemExit("make_f1_copy: connect_f1_copy.sh has no single SCRIPT_SHA= line")
    return render_power.apply(out)


def main(argv: list[str]) -> int:
    if argv == ["--diff"]:
        DIFF.write_text(port_diff())
        print(f"make_f1_copy: wrote {DIFF.name} {hashlib.sha256(DIFF.read_bytes()).hexdigest()[:12]}")
        return 0
    check = argv == ["--check"]
    if argv and not check:
        raise SystemExit("usage: make_f1_copy.py [--check | --diff]")
    if CONNECT.is_symlink() or SCRIPT.is_symlink():
        print("make_f1_copy: a symlink in place of the launcher or the script")
        return 1
    sb, cb = SCRIPT.read_bytes(), CONNECT.read_bytes()
    crlf = [p.name for p, b in ((SCRIPT, sb), (CONNECT, cb)) if b"\r" in b]
    if crlf:
        print(f"make_f1_copy: carriage returns in {crlf}: the pins hash raw bytes")
        return 1
    script_sha = hashlib.sha256(sb).hexdigest()
    old = cb.decode()
    new = filled(old, script_sha)
    if check:
        ok = old == new and CONNECT.stat().st_mode & 0o111 == 0o111
        print(f"make_f1_copy --check: {'OK' if ok else 'DRIFT connect_f1_copy.sh'} (script {script_sha[:12]})")
        return 0 if ok else 1
    CONNECT.write_bytes(new.encode())
    CONNECT.chmod(0o755)
    print(f"make_f1_copy: wrote connect_f1_copy.sh {hashlib.sha256(new.encode()).hexdigest()[:12]}; "
          f"script {script_sha[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
