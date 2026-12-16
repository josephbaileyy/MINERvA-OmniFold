#!/usr/bin/env python3
"""Write the F0 launch login's BOUND block and the launcher's script pins from this checkout.

    python3 -B fill_f0_launch_pins.py            rewrite login_f0.sh's BOUND heredoc and connect_f0.sh's SL_SHA/SF_SHA, then render_power.apply
    python3 -B fill_f0_launch_pins.py --check    exit 1 (and change nothing) if a file is not what a fill would write

Built from arrays-a's fill_arrays_a_pins.py. The chain: the bound files -> login_f0.sh's heredoc (the deploy's blobs,
checked by the login and by sbatch_f0_member.sh) -> login_f0.sh's and fetch_f0.sh's sha256 in connect_f0.sh -> the
launcher's sha256 in the GO. BOUND: the gates package's driver, job script and committed tables, the stage package's
read set, cov2d's protected list (f0_gates.PROT), every ``nd-unfolding/ensemble/*.py`` but its tests (the three F0
writers and what they import), and ``setup_salloc_env.sh``. Every digest is computed here from the bytes; none is typed.
The scripts are read and written as raw bytes (no newline translation), so a CRLF copy is drift, as it is to the
launcher's raw-byte pins; a missing launcher or fetch is an error, never a skipped comparison.
"""
from __future__ import annotations

import hashlib
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[7]
F0 = HERE.parent.relative_to(REPO).as_posix()
_rp_spec = importlib.util.spec_from_file_location("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")
render_power = importlib.util.module_from_spec(_rp_spec)
_rp_spec.loader.exec_module(render_power)
LOGIN, FETCH, CONNECT = HERE / "login_f0.sh", HERE / "fetch_f0.sh", HERE / "connect_f0.sh"
BEGIN = "cat > \"$PW/bound.sha256\" <<'SUMS'\n"
END = "SUMS\n# --- end BOUND\n"
PROT = "docs/orchestration/state/pscratch-listing-20261212/package/prot.txt"


def bound_files() -> list[str]:
    gates = [f"{F0}/gates/{f}" for f in ("f0_gates.py", "sbatch_f0_member.sh", "sbatch_f0_pack.sh", "tables/SHA256SUMS",
                                         "tables/f0-members.json", "tables/f0-reads.tsv",
                                         "tables/delete-receipt-1123db85.tsv")]
    stage = [f"{F0}/stage/tables/f0-read-set.tsv"]
    wrappers = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "nd-unfolding/ensemble").glob("*.py")
                      if not p.name.startswith("test_"))
    if not wrappers or not (REPO / ".git").exists():
        raise SystemExit(f"fill_f0_launch_pins: {REPO} is not the repository root (no wrappers or no .git)")
    files = sorted({*gates, *stage, PROT, *wrappers, "setup_salloc_env.sh"})
    missing = [f for f in files if not (REPO / f).is_file()]
    if missing:
        raise SystemExit(f"fill_f0_launch_pins: missing {missing}")
    return files


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def raw(p: Path) -> str:
    if not p.is_file():
        raise SystemExit(f"fill_f0_launch_pins: no {p.name}")
    return p.read_bytes().decode("utf-8")


def filled_login(text: str) -> str:
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        raise SystemExit("fill_f0_launch_pins: login_f0.sh has no single BOUND heredoc")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    rows = "".join(f"{sha(REPO / f)}  {f}\n" for f in bound_files())
    return text[:i] + rows + text[j:]


def filled_connect(text: str, login_sha: str, fetch_sha: str) -> str:
    out, n = re.subn(r"^SL_SHA=\S*\nSF_SHA=\S*\n", f"SL_SHA={login_sha}\nSF_SHA={fetch_sha}\n", text, flags=re.M)
    if n != 1:
        raise SystemExit("fill_f0_launch_pins: connect_f0.sh has no single SL_SHA/SF_SHA pair")
    return render_power.apply(out)      # the power predicate and (render_portable, via apply) the portability block


def main(argv: list[str]) -> int:
    check = argv == ["--check"]
    if argv and not check:
        raise SystemExit("usage: fill_f0_launch_pins.py [--check]")
    pairs = []
    login_old = raw(LOGIN)
    login_new = filled_login(login_old)
    pairs.append((LOGIN, login_old, login_new))
    login_sha = hashlib.sha256(login_new.encode()).hexdigest()
    raw(FETCH)
    conn_old = raw(CONNECT)
    pairs.append((CONNECT, conn_old, filled_connect(conn_old, login_sha, sha(FETCH))))
    drift = [p.name for p, old, new in pairs if old != new]
    if check:
        print(f"fill_f0_launch_pins --check: {'DRIFT ' + ' '.join(drift) if drift else 'OK'}")
        return 1 if drift else 0
    for p, _, new in pairs:
        p.write_bytes(new.encode("utf-8"))
    print(f"bound {len(bound_files())} files; login {login_sha}; fetch {sha(FETCH)}; "
          f"launcher {hashlib.sha256(pairs[1][2].encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
