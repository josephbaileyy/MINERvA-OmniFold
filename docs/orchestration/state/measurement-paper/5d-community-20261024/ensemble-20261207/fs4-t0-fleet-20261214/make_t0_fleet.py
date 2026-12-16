#!/usr/bin/env python3
"""Fill the fs4 T0 driver's pins from step-A's M (tier3-design) and render its launcher.

    python3 -B make_t0_fleet.py            rewrite login_t0.sh's SUMS block, then connect_fs4_t0.sh's SL_SHA/SF_SHA,
                                           and render the fleet power predicate + portability block into the launcher
    python3 -B make_t0_fleet.py --check    exit 1 (and change nothing) if either file is not what a fill would write

The chain, in order: the bound files' blobs at STEP_A_M (never the working tree or HEAD; `git show STEP_A_M:<path>`,
step-A inputs come from commits, and tier3's STEP-A-PLAN.md takes the pins from `git show M:`) -> login_t0.sh's SUMS
heredoc (checked by the launcher against M before it connects, and against the deploy by the login in every mode) -> login_t0.sh's and fetch_t0.sh's sha256 in connect_fs4_t0.sh -> render_power.apply
(the power predicate, then render_portable's block) -> the launcher's sha256 in each GO. hub/gen_check.sh runs --check.

BOUND is tier3-design's pin table (STEP-A-PLAN.md receipts-c235a9d1/pins-at-M.txt, re-pin #2225, 15 files) plus every nd-unfolding
module the T0 path imports (test_t0_fleet.Bound recomputes the import closure and requires it to be covered). Every digest is computed here from bytes; none is typed. A carriage return refuses.
"""
from __future__ import annotations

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
LOGIN, FETCH, CONNECT = HERE / "login_t0.sh", HERE / "fetch_t0.sh", HERE / "connect_fs4_t0.sh"
BEGIN = "cat > \"$T/bound.sha256\" <<'SUMS'\n"
END = "SUMS\nNB="
#: tier3-design's M (STEP-A-PLAN.md section 1, receipts-c235a9d1/pins-at-M.txt, re-pin #2225): the deploy commit; every pin is its blob
STEP_A_M = "c235a9d139955c2219603e7d44bb41c2f09b901a"
STEP4 = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4"
#: tier3-design's 15 (pins-at-M.txt), in its order
TIER3 = ["setup_salloc_env.sh", "nd-unfolding/sbatch_fs4_t0.sh", "nd-unfolding/fs4_t0_entry.py",
         "nd-unfolding/fs4_t0_queue.py", "nd-unfolding/fs4_t0_queue.sha256", "nd-unfolding/fs4_manifest.py",
         "nd-unfolding/fs4_readout.py", "nd-unfolding/sbatch_fd_stab.sh", "nd-unfolding/estimator_stability_probe.py",
         "nd-unfolding/s5e_candidate.py", "nd-unfolding/s5n_pseudo.py", "nd-unfolding/s5p_nullexp.py",
         "nd-unfolding/s5p_numerics.py", "nd-unfolding/s5c_unfold.py", f"{STEP4}/t0-fix/ratio-relocation.json"]
#: the rest of the T0 path's nd-unfolding import closure
CLOSURE = ["eavail_pion_mass", "estimator_stability_analyze", "fd_f0_regrade", "flux_universe", "omnifold_nn_core",
           "project_cov_nd", "s1_assemble", "s5c_coverage", "s5c_pseudo", "s5c_samplesize",
           "s5e_deform", "s5e_trace", "s5p_stage1_inspect", "s5p_truths", "s5p_universe", "seed_offset_policy",
           "unfold_nd_omnifold_unbinned", "uq_math", "xsec_nd"]
BOUND = TIER3 + [f"nd-unfolding/{m}.py" for m in CLOSURE]


def m_blob(rel: str) -> bytes:
    r = subprocess.run(["git", "-C", str(REPO), "show", f"{STEP_A_M}:{rel}"], capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"make_t0_fleet: {rel} is not a file at STEP_A_M: {r.stderr.decode().strip()}")
    return r.stdout


def bound_bytes() -> dict[str, bytes]:
    if len(set(BOUND)) != len(BOUND):
        raise SystemExit("make_t0_fleet: a bound path is listed twice")
    return {f: m_blob(f) for f in BOUND}


def filled_login(text: str, bound: dict[str, bytes]) -> str:
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        raise SystemExit("make_t0_fleet: login_t0.sh has no single SUMS heredoc")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    return text[:i] + "".join(f"{hashlib.sha256(b).hexdigest()}  {f}\n" for f, b in bound.items()) + text[j:]


def filled_connect(text: str, login_sha: str, fetch_sha: str) -> str:
    out, n = re.subn(r"^SL_SHA=\S*\nSF_SHA=\S*\n", f"SL_SHA={login_sha}\nSF_SHA={fetch_sha}\n", text, flags=re.M)
    if n != 1:
        raise SystemExit("make_t0_fleet: connect_fs4_t0.sh has no single SL_SHA/SF_SHA pair")
    return render_power.apply(out)


def main(argv: list[str]) -> int:
    check = argv == ["--check"]
    if argv and not check:
        raise SystemExit("usage: make_t0_fleet.py [--check]")
    raw = {p: p.read_bytes() for p in (LOGIN, CONNECT, FETCH)}
    bound = bound_bytes()
    crlf = [p.name for p, b in raw.items() if b"\r" in b] + [f for f, b in bound.items() if b"\r" in b]
    if crlf:
        print(f"make_t0_fleet: carriage returns in {crlf}: the pins hash raw bytes")
        return 1
    login_old, conn_old = raw[LOGIN].decode(), raw[CONNECT].decode()
    login_new = filled_login(login_old, bound)
    login_sha = hashlib.sha256(login_new.encode()).hexdigest()
    fetch_sha = hashlib.sha256(raw[FETCH]).hexdigest()
    conn_new = filled_connect(conn_old, login_sha, fetch_sha)
    drift = [p.name for p, old, new in ((LOGIN, login_old, login_new), (CONNECT, conn_old, conn_new)) if old != new]
    if check:
        print(f"make_t0_fleet --check: {'DRIFT ' + ' '.join(drift) if drift else 'OK'} ({len(bound)} bound files)")
        return 1 if drift else 0
    LOGIN.write_bytes(login_new.encode())
    CONNECT.write_bytes(conn_new.encode())
    print(f"make_t0_fleet: wrote {' '.join(drift) or 'nothing (already current)'}; {len(bound)} bound files; "
          f"login {login_sha[:12]} fetch {fetch_sha[:12]} connect {hashlib.sha256(conn_new.encode()).hexdigest()[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
