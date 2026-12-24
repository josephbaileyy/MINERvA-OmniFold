#!/usr/bin/env python3
"""Write the rebind login's TABLE line and BOUND block and the launcher's script pins from the files in this checkout.

    python3 -B fill_rebind_pins.py            rewrite login_rebind.sh's TABLE line and BOUND heredoc, then
                                              connect_rebind.sh's SL_SHA/SF_SHA
    python3 -B fill_rebind_pins.py --check    exit 1 (and change nothing) if either file is not what a fill would write

Both modes also run the launcher's static blinding scan (connect_rebind.sh's TAPE_RE) over every bound file and the
login, as the launcher does. They exit 1 before writing anything if a line would match.

A copy of verify-arrays' fill_verify_pins.py with its bound set replaced and the TABLE line added. The chain, in
order: the bound files -> login_rebind.sh's heredoc (the clone's blobs, checked by the login and by the job script)
and its TABLE line (the committed table's sha256) -> login_rebind.sh's and fetch_rebind.sh's sha256 in
connect_rebind.sh -> the launcher's sha256 in the GO.
BOUND: the job script, the driver, the committed table, the rebind tool (U-B's blob; the driver also pins it) and
the fence the driver reads. Files are read and written as bytes; a carriage return refuses. Every digest is computed
here from the bytes; none is typed.
"""
from __future__ import annotations

import hashlib
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
_rp_spec = importlib.util.spec_from_file_location("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")
render_power = importlib.util.module_from_spec(_rp_spec)
_rp_spec.loader.exec_module(render_power)
PKG = HERE.relative_to(REPO).as_posix()
ENS = HERE.parent.relative_to(REPO).as_posix()
LOGIN, FETCH, CONNECT = HERE / "login_rebind.sh", HERE / "fetch_rebind.sh", HERE / "connect_rebind.sh"
TABLE = HERE / "tables" / "rebind139.json"
BEGIN = "cat > \"$PW/bound.sha256\" <<'SUMS'\n"
END = "SUMS\n# --- end BOUND\n"


def bound_files() -> list[str]:
    files = sorted({f"{PKG}/sbatch_rebind.sh", f"{PKG}/rebind_139.py", f"{PKG}/tables/rebind139.json",
                    "docs/orchestration/state/v2-20261130/eavail139/binding-u1/eavail139_bkg_rebind.py",
                    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/"
                    "production-config.ready.json"})
    missing = [f for f in files if not (REPO / f).is_file()]
    if missing:
        raise SystemExit(f"fill_rebind_pins: missing {missing}")
    return files


#: connect_rebind.sh's TAPE_RE (an ERE), in Python: the launcher refuses (exit 6) if a scanned bound file or the login
#: snapshot has a line it matches. Checked here too, so an edit fails at fill time, not at launch.
TAPE_RE = re.compile(r"""(^|[/"'\s=])[.]tape([/"'\s]|$)""")


def bound_bytes() -> dict[str, bytes]:
    """ONE read of each bound file: the same bytes are hashed into the BOUND block and scanned (read 3)."""
    return {f: (REPO / f).read_bytes() for f in bound_files()}


def tape_hits(login_text: str, bound: dict[str, bytes]) -> list[str]:
    hits = []
    texts = [(f, b.decode(errors="replace")) for f, b in bound.items()]
    for name, text in [*texts, (LOGIN.name, login_text)]:
        hits += [f"{name}:{i}: {line.strip()[:120]}" for i, line in enumerate(text.splitlines(), 1)
                 if TAPE_RE.search(line)]
    return hits


def filled_login(text: str, bound: dict[str, bytes]) -> str:
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        raise SystemExit("fill_rebind_pins: login_rebind.sh has no single BOUND heredoc")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    rows = "".join(f"{hashlib.sha256(b).hexdigest()}  {f}\n" for f, b in bound.items())
    text = text[:i] + rows + text[j:]
    tsha = hashlib.sha256(bound[f"{PKG}/tables/rebind139.json"]).hexdigest()
    out, n = re.subn(r'^TSPEC="\$HERE/tables/rebind139\.json:[0-9a-f]{64}"$',
                     f'TSPEC="$HERE/tables/rebind139.json:{tsha}"', text, flags=re.M)
    if n != 1:
        raise SystemExit("fill_rebind_pins: login_rebind.sh has no single TSPEC line")
    return out


def filled_connect(text: str, login_sha: str, fetch_sha: str) -> str:
    out, n = re.subn(r"^SL_SHA=\S*\nSF_SHA=\S*\n", f"SL_SHA={login_sha}\nSF_SHA={fetch_sha}\n", text, flags=re.M)
    if n != 1:
        raise SystemExit("fill_rebind_pins: connect_rebind.sh has no single SL_SHA/SF_SHA pair")
    return render_power.apply(out)


def main(argv: list[str]) -> int:
    check = argv == ["--check"]
    if argv and not check:
        raise SystemExit("usage: fill_rebind_pins.py [--check]")
    raw = {p: p.read_bytes() for p in (LOGIN, CONNECT, FETCH)}      # one read each: checked, hashed and compared
    crlf = [p.name for p, b in raw.items() if b"\r" in b]
    if crlf:
        print(f"fill_rebind_pins: carriage returns in {crlf}: the pins hash raw bytes; convert to LF first")
        return 1
    login_old, conn_old = raw[LOGIN].decode(), raw[CONNECT].decode()
    bound = bound_bytes()
    crlf_bound = [f for f, b in bound.items() if b"\r" in b]
    if crlf_bound:
        print(f"fill_rebind_pins: carriage returns in bound files {crlf_bound}: convert to LF first")
        return 1
    login_new = filled_login(login_old, bound)
    login_sha = hashlib.sha256(login_new.encode()).hexdigest()
    fetch_sha = hashlib.sha256(raw[FETCH]).hexdigest()
    conn_new = filled_connect(conn_old, login_sha, fetch_sha)
    drift = [p.name for p, old, new in ((LOGIN, login_old, login_new), (CONNECT, conn_old, conn_new)) if old != new]
    hits = tape_hits(login_new, bound)
    if hits:
        print("fill_rebind_pins: the launcher's blinding scan would refuse (exit 6) on:\n  " + "\n  ".join(hits))
        return 1
    if check:
        print(f"fill_rebind_pins --check: {'DRIFT ' + ' '.join(drift) if drift else 'OK'}")
        return 1 if drift else 0
    LOGIN.write_bytes(login_new.encode())
    CONNECT.write_bytes(conn_new.encode())
    print(f"bound {len(bound)} files; login {login_sha}; fetch {fetch_sha}; "
          f"launcher {hashlib.sha256(conn_new.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
