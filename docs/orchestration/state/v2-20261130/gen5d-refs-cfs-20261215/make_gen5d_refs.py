#!/usr/bin/env python3
"""Fill the gen5d validation-refs copy launcher's pin and render its fleet blocks.

    python3 -B make_gen5d_refs.py            write connect_gen5d_refs.sh: SCRIPT_SHA = gen5d_refs_copy.py's sha256, then
                                             render the fleet power predicate + portability block (render_power.apply)
    python3 -B make_gen5d_refs.py --check    exit 1 (and change nothing) if the launcher is not what a fill would write

The chain: gen5d_refs_copy.py's bytes in this checkout -> SCRIPT_SHA in connect_gen5d_refs.sh -> render_power.apply ->
the launcher's sha256 in each GO. The digest is computed here from bytes; none is typed. A carriage return refuses.
"""
from __future__ import annotations

import hashlib
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
_rp = importlib.util.spec_from_file_location("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")
render_power = importlib.util.module_from_spec(_rp)
_rp.loader.exec_module(render_power)
SCRIPT, CONNECT = HERE / "gen5d_refs_copy.py", HERE / "connect_gen5d_refs.sh"


def filled(text: str, script_sha: str) -> str:
    out, n = re.subn(r"^SCRIPT_SHA=\S*$", f"SCRIPT_SHA={script_sha}", text, flags=re.M)
    if n != 1:
        raise SystemExit("make_gen5d_refs: connect_gen5d_refs.sh has no single SCRIPT_SHA= line")
    return render_power.apply(out)


def main(argv: list[str]) -> int:
    check = argv == ["--check"]
    if argv and not check:
        raise SystemExit("usage: make_gen5d_refs.py [--check]")
    if CONNECT.is_symlink() or SCRIPT.is_symlink():
        print("make_gen5d_refs: a symlink in place of the launcher or the script")
        return 1
    sb, cb = SCRIPT.read_bytes(), CONNECT.read_bytes()
    crlf = [p.name for p, b in ((SCRIPT, sb), (CONNECT, cb)) if b"\r" in b]
    if crlf:
        print(f"make_gen5d_refs: carriage returns in {crlf}: the pins hash raw bytes")
        return 1
    script_sha = hashlib.sha256(sb).hexdigest()
    old = cb.decode()
    new = filled(old, script_sha)
    if check:
        ok = old == new and CONNECT.stat().st_mode & 0o111 == 0o111
        print(f"make_gen5d_refs --check: {'OK' if ok else 'DRIFT connect_gen5d_refs.sh'} (script {script_sha[:12]})")
        return 0 if ok else 1
    CONNECT.write_bytes(new.encode())
    CONNECT.chmod(0o755)
    print(f"make_gen5d_refs: wrote connect_gen5d_refs.sh {hashlib.sha256(new.encode()).hexdigest()[:12]}; "
          f"script {script_sha[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
