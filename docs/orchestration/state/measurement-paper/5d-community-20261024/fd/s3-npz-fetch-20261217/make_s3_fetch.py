#!/usr/bin/env python3
"""Fill the S3 npz fetch launcher's pin and render its fleet blocks.

    python3 -B make_s3_fetch.py            write connect_s3_fetch.sh: SCRIPT_SHA = s3_fetch.py's sha256, then
                                              render the fleet power predicate + portability block (render_power.apply)
    python3 -B make_s3_fetch.py --check    exit 1 (and change nothing) if the launcher is not what a fill would write,
                                           holds a carriage return, or is not executable by all, or has a special or world-write bit
    python3 -B make_s3_fetch.py --diff     write port-vs-f1copy.diff: the 5 ported files against the F1 copy package's
                                           files at LR_REV (s3_unpack.py is new: no counterpart, not in the diff;
                                           test_s3_fetch.py fails if the committed diff is not what this writes)

The chain: s3_fetch.py's bytes in this checkout -> SCRIPT_SHA in connect_s3_fetch.sh -> render_power.apply ->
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
SCRIPT, CONNECT = HERE / "s3_fetch.py", HERE / "connect_s3_fetch.sh"
LR = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/f1-copy-20261215"   # the package this ports
LR_REV = "1a0038290c6b48b5d375fb909685f6c6d87993de"   # its last code commit on main (a fixed reference, not HEAD)
PORT = [("f1_copy.py", "s3_fetch.py"), ("connect_f1_copy.sh", "connect_s3_fetch.sh"),
        ("make_f1_copy.py", "make_s3_fetch.py"), ("test_f1_copy.py", "test_s3_fetch.py"),
        ("mutants_f1_copy.py", "mutants_s3_fetch.py")]
DIFF = HERE / "port-vs-f1copy.diff"


def port_diff(rev: str = LR_REV) -> str:
    """the unified diff (difflib, 3 lines of context) of each F1 copy file at `rev` against this package's working file"""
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
        raise SystemExit("make_s3_fetch: connect_s3_fetch.sh has no single SCRIPT_SHA= line")
    return render_power.apply(out)


def main(argv: list[str]) -> int:
    if argv == ["--diff"]:
        DIFF.write_text(port_diff())
        print(f"make_s3_fetch: wrote {DIFF.name} {hashlib.sha256(DIFF.read_bytes()).hexdigest()[:12]}")
        return 0
    check = argv == ["--check"]
    if argv and not check:
        raise SystemExit("usage: make_s3_fetch.py [--check | --diff]")
    if CONNECT.is_symlink() or SCRIPT.is_symlink():
        print("make_s3_fetch: a symlink in place of the launcher or the script")
        return 1
    sb, cb = SCRIPT.read_bytes(), CONNECT.read_bytes()
    crlf = [p.name for p, b in ((SCRIPT, sb), (CONNECT, cb)) if b"\r" in b]
    if crlf:
        print(f"make_s3_fetch: carriage returns in {crlf}: the pins hash raw bytes")
        return 1
    script_sha = hashlib.sha256(sb).hexdigest()
    old = cb.decode()
    new = filled(old, script_sha)
    if check:
        m = CONNECT.stat().st_mode & 0o7777   # 0755 or 0775 (a checkout under umask 002): all x bits, no special
        ok = old == new and m & 0o111 == 0o111 and m & 0o7002 == 0     # bit, not world-writable (0777, 04755 refused)
        print(f"make_s3_fetch --check: {'OK' if ok else 'DRIFT connect_s3_fetch.sh'} (script {script_sha[:12]})")
        return 0 if ok else 1
    CONNECT.write_bytes(new.encode())
    CONNECT.chmod(0o755)
    print(f"make_s3_fetch: wrote connect_s3_fetch.sh {hashlib.sha256(new.encode()).hexdigest()[:12]}; "
          f"script {script_sha[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
