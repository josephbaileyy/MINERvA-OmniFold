#!/usr/bin/env python3
"""Fill the G0 driver's pins and render its launcher (the form of step4/e-witness/make_ew_fleet.py).

    python3 -B make_g0_fleet.py            rewrite login_g0.sh's SUMS block, then connect_g0.sh's SL_SHA/SF_SHA, and
                                           render the fleet power predicate + portability block
    python3 -B make_g0_fleet.py --check    exit 1 (and change nothing) if either file is not what a fill would write

BOUND is what the job reads from the M deploy: this package's g0_produce.py, generators.tsv and sbatch_g0.sh, and the
24 playlist manifests of the 12 playlists (2d-unfolding/playlist_manifests/<pl>_MC.txt and <pl>_Data.txt). Their bytes
are this checkout's files. M is the commit that carries them, so at M they are these bytes; the launcher checks every
bound row against M's blob before it connects (exit 7), the login checks the deploy against the same rows, and
check_login_pins.py (login-pins.txt ACTIVE) checks them against the blobs at each commit. Every digest is computed
here from bytes; none is typed. A carriage return refuses.
"""
from __future__ import annotations

import hashlib
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
PKG = HERE.relative_to(REPO).as_posix()
_rp = importlib.util.spec_from_file_location("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")
render_power = importlib.util.module_from_spec(_rp)
_rp.loader.exec_module(render_power)
LOGIN, FETCH, CONNECT = HERE / "login_g0.sh", HERE / "fetch_g0.sh", HERE / "connect_g0.sh"
BEGIN = "cat > \"$T/bound.sha256\" <<'SUMS'\n"
END = "SUMS\nNB="
# the 12 playlists: read_g0.PLAYLISTS (3d-unfolding/sbatch_evloop_array_3d.sh:26, checked in citations.tsv)
PLAYLISTS = ("1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P")
BOUND = [f"{PKG}/g0_produce.py", f"{PKG}/generators.tsv", f"{PKG}/sbatch_g0.sh"] + [
    f"2d-unfolding/playlist_manifests/{pl}_{s}.txt" for pl in PLAYLISTS for s in ("MC", "Data")]


def bound_bytes() -> dict[str, bytes]:
    if len(set(BOUND)) != len(BOUND):
        raise SystemExit("make_g0_fleet: a bound path is listed twice")
    return {f: (REPO / f).read_bytes() for f in BOUND}


def filled_login(text: str, bound: dict[str, bytes]) -> str:
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        raise SystemExit("make_g0_fleet: login_g0.sh has no single SUMS heredoc")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    return text[:i] + "".join(f"{hashlib.sha256(b).hexdigest()}  {f}\n" for f, b in bound.items()) + text[j:]


def filled_connect(text: str, login_sha: str, fetch_sha: str) -> str:
    out, n = re.subn(r"^SL_SHA=\S*\nSF_SHA=\S*\n", f"SL_SHA={login_sha}\nSF_SHA={fetch_sha}\n", text, flags=re.M)
    if n != 1:
        raise SystemExit("make_g0_fleet: connect_g0.sh has no single SL_SHA/SF_SHA pair")
    return render_power.apply(out)


def main(argv: list[str]) -> int:
    check = argv == ["--check"]
    if argv and not check:
        raise SystemExit("usage: make_g0_fleet.py [--check]")
    raw = {p: p.read_bytes() for p in (LOGIN, CONNECT, FETCH)}
    bound = bound_bytes()
    crlf = [p.name for p, b in raw.items() if b"\r" in b] + [f for f, b in bound.items() if b"\r" in b]
    if crlf:
        print(f"make_g0_fleet: carriage returns in {crlf}: the pins hash raw bytes")
        return 1
    login_old, conn_old = raw[LOGIN].decode(), raw[CONNECT].decode()
    login_new = filled_login(login_old, bound)
    login_sha = hashlib.sha256(login_new.encode()).hexdigest()
    fetch_sha = hashlib.sha256(raw[FETCH]).hexdigest()
    conn_new = filled_connect(conn_old, login_sha, fetch_sha)
    drift = [p.name for p, old, new in ((LOGIN, login_old, login_new), (CONNECT, conn_old, conn_new)) if old != new]
    if check:
        print(f"make_g0_fleet --check: {'DRIFT ' + ' '.join(drift) if drift else 'OK'} ({len(bound)} bound files)")
        return 1 if drift else 0
    LOGIN.write_bytes(login_new.encode())
    CONNECT.write_bytes(conn_new.encode())
    print(f"make_g0_fleet: wrote {' '.join(drift) or 'nothing (already current)'}; {len(bound)} bound files; "
          f"login {login_sha[:12]} fetch {fetch_sha[:12]} connect {hashlib.sha256(conn_new.encode()).hexdigest()[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
