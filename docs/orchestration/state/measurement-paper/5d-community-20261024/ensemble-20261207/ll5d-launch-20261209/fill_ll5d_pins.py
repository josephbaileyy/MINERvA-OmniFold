#!/usr/bin/env python3
"""Write the ll5d_b login's BOUND block and the launcher's script pins from the files in this checkout.

    python3 -B fill_ll5d_pins.py            rewrite ll5d_login.sh's BOUND heredoc, then connect_ll5d.sh's SL_SHA/SF_SHA
    python3 -B fill_ll5d_pins.py --check    exit 1 (and change nothing) if either file is not what a fill would write

The chain, in order: the bound files -> ll5d_login.sh's heredoc (the deploy's blobs, checked by the login and by the
job script) -> ll5d_login.sh's and ll5d_fetch.sh's sha256 in connect_ll5d.sh -> the launcher's sha256 in the GO.
BOUND: the job script, the driver and its member step, the table generator, the reference fetcher, the plan, the
committed tables (SHA256SUMS, rerun-manifest.tsv, fix-files.json, set new's new-inputs.json and new-roster.tsv), the two pilot modules the driver and fetcher import, every
``nd-unfolding/ensemble/*.py`` but its tests and the NOT_DEPLOYED files, the capture's ``ess_capture.py`` and ``evw5d.py``,
and ``setup_salloc_env.sh``.
NOT_DEPLOYED (DIR-RULING-SETNEW-FIX-C-1218): files under the deployed directories that the deploy must NOT hold; each
must be negated, as ``!/<path>``, in sparse-paths.txt, and no other path may be negated there (a SystemExit otherwise).
Every digest is computed here from the bytes; none is typed.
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
PILOT = (HERE.parent / "pilot-20261208").relative_to(REPO).as_posix()
LOGIN, FETCH, CONNECT = HERE / "ll5d_login.sh", HERE / "ll5d_fetch.sh", HERE / "connect_ll5d.sh"
BEGIN = "cat > \"$PW/bound.sha256\" <<'SUMS'\n"
END = "SUMS\n# --- end BOUND\n"
# arrays-a's fix validation (#2143), added after RS5's validation deploy 0f3aa74f: fixval_code_digests() globs the
# deployed fixval/, so holding it fails set new's C-SAMECODE (fixval_core.py:427; smoke 63407255, 2026-12-18).
NOT_DEPLOYED = ("nd-unfolding/ensemble/fixval/ens_data_fix.py",)


def check_not_deployed() -> None:
    negated = sorted(l[2:] for l in (HERE / "sparse-paths.txt").read_text().splitlines() if l.startswith("!/")
                     and not l.endswith("/"))
    if negated != sorted(NOT_DEPLOYED):
        raise SystemExit(f"fill_ll5d_pins: sparse-paths.txt negates files {negated}, NOT_DEPLOYED is {sorted(NOT_DEPLOYED)}")


def bound_files() -> list[str]:
    own = [f"{PKG}/{f}" for f in ("sbatch_ll5d.sh", "run_ll5d_launch.py", "ll5d_step.py", "make_launch_tables.py",
                                  "ll5d_refs.py", "plan.json", "tables/SHA256SUMS", "tables/rerun-manifest.tsv",
                                  "tables/fix-files.json", "tables/new-inputs.json", "tables/new-roster.tsv",
                                  "sparse-paths.txt", "sparse-required.txt",
                                  "sparse-wrapper.txt")]
    pilot = [f"{PILOT}/run_pilot.py", f"{PILOT}/pilot_refs.py"]
    wrappers = sorted(p.relative_to(REPO).as_posix() for p in (*(REPO / "nd-unfolding/ensemble").glob("*.py"),
                                                               *(REPO / "nd-unfolding/ensemble/fixval").glob("*.py"))
                      if not p.name.startswith("test_") and p.relative_to(REPO).as_posix() not in NOT_DEPLOYED)
    check_not_deployed()
    rest = ["nd-unfolding/ess_e/ess_capture.py", "nd-unfolding/evw5d/evw5d.py", "setup_salloc_env.sh"]
    files = sorted({*own, *pilot, *wrappers, *rest})
    missing = [f for f in files if not (REPO / f).is_file()]
    if missing:
        raise SystemExit(f"fill_ll5d_pins: missing {missing}")
    return files


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def filled_login(text: str) -> str:
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        raise SystemExit("fill_ll5d_pins: ll5d_login.sh has no single BOUND heredoc")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    rows = "".join(f"{sha(REPO / f)}  {f}\n" for f in bound_files())
    return text[:i] + rows + text[j:]


def filled_connect(text: str, login_sha: str, fetch_sha: str) -> str:
    out, n = re.subn(r"^SL_SHA=\S*\nSF_SHA=\S*\n", f"SL_SHA={login_sha}\nSF_SHA={fetch_sha}\n", text, flags=re.M)
    if n != 1:
        raise SystemExit("fill_ll5d_pins: connect_ll5d.sh has no single SL_SHA/SF_SHA pair")
    return render_power.apply(out)


def main(argv: list[str]) -> int:
    check = argv == ["--check"]
    if argv and not check:
        raise SystemExit("usage: fill_ll5d_pins.py [--check]")
    login_old = LOGIN.read_text()
    login_new = filled_login(login_old)
    login_sha = hashlib.sha256(login_new.encode()).hexdigest()
    conn_old = CONNECT.read_text()
    conn_new = filled_connect(conn_old, login_sha, sha(FETCH))
    drift = [p.name for p, old, new in ((LOGIN, login_old, login_new), (CONNECT, conn_old, conn_new)) if old != new]
    if check:
        print(f"fill_ll5d_pins --check: {'DRIFT ' + ' '.join(drift) if drift else 'OK'}")
        return 1 if drift else 0
    LOGIN.write_text(login_new)
    CONNECT.write_text(conn_new)
    print(f"bound {len(bound_files())} files; login {login_sha}; fetch {sha(FETCH)}; "
          f"launcher {hashlib.sha256(conn_new.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
