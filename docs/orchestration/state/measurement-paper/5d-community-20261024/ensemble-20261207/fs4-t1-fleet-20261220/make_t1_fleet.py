#!/usr/bin/env python3
"""Fill the fs4 T1 driver's pins from the deploy commit DEPLOY_M and render its launcher (derived from
fs4-t0-fleet-20261214/make_t0_fleet.py; DIR-RULING-T1-FLEET-PKG-1220).

    python3 -B make_t1_fleet.py            rewrite login_t1.sh's SUMS and CONE blocks and T0 pins, then connect_fs4_t1.sh's
                                           SL_SHA/SF_SHA/SB_SHA, and render the fleet power predicate + portability block
    python3 -B make_t1_fleet.py --check    exit 1 (and change nothing) if either file is not what a fill would write

The chain, in order: the bound files' blobs at DEPLOY_M (never the working tree or HEAD; `git show DEPLOY_M:<path>`)
-> login_t1.sh's SUMS heredoc (checked by the launcher against M before it connects, and against the deploy by the
login in every mode) -> login_t1.sh's T0M_SHA/T0R_SHA, the sha256 of T0 FULL's read/fs4-manifest-full.json and
read/fs4-readout-full.json as committed in T0 FULL's fetch receipt at HEAD (the readout job's eighth to tenth
arguments) -> the copy receipt's sha256 in putback_t1.sh -> the three scripts' sha256 in connect_fs4_t1.sh -> render_power.apply (the power
predicate, then render_portable's block) -> the launcher's sha256 in each GO. hub/gen_check.sh runs --check.

BOUND: the T1 job, its T0 parent (DIR-RULING-T1-PATH-1220: main's bytes on sbatch_fs4_t0.sh b5db39b9), the queue's
committed sums, the environment, every nd-unfolding module the T1 path imports (test_t1_fleet.Bound recomputes the
import closure and requires it to be covered) and the repo records the T1 and T0 readers name. Every digest is
computed here from bytes; none is typed. A carriage return refuses.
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
LOGIN, FETCH, CONNECT = HERE / "login_t1.sh", HERE / "fetch_t1.sh", HERE / "connect_fs4_t1.sh"
PUTBACK = HERE / "putback_t1.sh"
BEGIN = "cat > \"$T/bound.sha256\" <<'SUMS'\n"
END = "SUMS\nNB="
CBEGIN = "cat > \"$T/cone.txt\" <<'CONE'\n"
CEND = "CONE\n\ncone_ok() {"
#: the deploy commit: the repaired list check (#2926) and the check before the readout (T1-READOUT-1227). The deploy mode requires it on origin/main, so it works only once this
#: package's pull request is merged, with a merge commit. Before it: 94ef0dae
#: (the row-exit wrapper, T1-EXIT-1224: the chain whose readout failed), 391e1176 (the second pilot, and the chain whose run_1
#: failed), f29eab3b (the first pilot, erratum 7), ceed9166 (the first T1 run, erratum 6)
DEPLOY_M = "bfa77df55266517d02b05c46f61ce3f5fb92f077"
#: the T1 job's sha256 the GO expects: erratum 7's with the one line of T1-EXIT-1224. The Bound
#: tests require the job at DEPLOY_M to be these bytes and its per-mode QOS/TimeLimit to be the login's
JOB_SHA256 = "3630d89794b0b8de1e14dd9d2f265bc4469245ce8775c2ad902789595baa8e16"
ENS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
STEP4 = f"{ENS}/fix-study-20261209/step4"
#: T0 FULL's committed fetch receipt: the readout job checks T0's two read/ files at these bytes
T0_RECEIPT = f"{ENS}/fs4-t0-fleet-20261214/receipts/fetch-full-20261220T062512Z"
T0_READ = ("read/fs4-manifest-full.json", "read/fs4-readout-full.json")
#: the job, its parent, the queue's sums and the environment, in that order
CORE = ["setup_salloc_env.sh", "nd-unfolding/sbatch_fs4_t1.sh", "nd-unfolding/fs4_row_exit.py", "nd-unfolding/sbatch_fs4_t0.sh",
        "nd-unfolding/fs4_t1_queue.sha256", "nd-unfolding/fs4_t1_entry.py", "nd-unfolding/fs4_t1_members.py",
        "nd-unfolding/fs4_t1_queue.py", "nd-unfolding/fs4t1_manifest.py", "nd-unfolding/fs4t1_readout.py",
        "nd-unfolding/fs4t1_tie_check.py", "nd-unfolding/sbatch_fs4_t1_pilot.sh", "nd-unfolding/fs4_t1_pilot.py"]
#: the rest of the T1 path's nd-unfolding import closure (roots: the five T1 modules and the gate)
CLOSURE = ["adopt_unified_5d", "eavail_pion_mass", "estimator_stability_analyze", "estimator_stability_probe",
           "fb_pilot_edges", "fb_pilot_gates", "fb_pilot_probe", "fb_pilot_s", "fd_f0_regrade", "flux_universe",
           "fs4_manifest", "fs4_readout", "fs4_t0_entry", "fs4_t0_queue", "omnifold_nn_core", "p4_lib",
           "project_cov_nd", "rounding_mechanism_probe", "s1_assemble", "s5c_assemble", "s5c_coverage", "s5c_pseudo",
           "s5c_samplesize", "s5c_unfold", "s5e_analyze_candidate", "s5e_candidate", "s5e_deform", "s5e_trace",
           "s5n_pseudo", "s5p_nullexp", "s5p_numerics", "s5p_stage1_inspect", "s5p_truths", "s5p_universe",
           "seed_offset_policy", "unfold_nd_omnifold_unbinned", "uq_math", "writer_temp", "xsec_nd", "z_assembly",
           "z_contract"]
#: T1's at-risk scratch files with their sha256: the login checks them before a submit, putback_t1.sh restores them
ATRISK = f"{ENS}/t1-atrisk-copy-20261222/receipts/files-20261222/COPY.tsv"
#: repo records the readers name (T0 FULL's readout record, inputs.pins_read_by_the_readout, and the T1 modules'
#: literal paths)
RECORDS = [f"{STEP4}/t0-fix/ratio-relocation.json", f"{ENS}/ll5d-package/newpins-20261208/pins.json",
           f"{ENS}/ll5d-package/newpins-20261208/relocation.json",
           "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-stab-a1r/readout/readout-2/fd_stab.json",
           "docs/orchestration/state/s5c/contract.json", "docs/orchestration/state/s5e/cand/assess_receipt.json",
           "docs/orchestration/state/s5e/diag/diag_receipt.json", "docs/orchestration/state/s5e/cand-assess-tasks.tsv",
           "nd-unfolding/pv-ladder/readouts/h2_definition.json",
           "docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/INVENTORY.sha256", ATRISK]
BOUND = CORE + [f"nd-unfolding/{m}.py" for m in CLOSURE] + RECORDS
#: the folders the sparse deploy holds, sorted as `git sparse-checkout list` prints them. cone_check.py derives what the
#: pilot and the main chain need at DEPLOY_M and fails if a file of it lies outside
STATE = "docs/orchestration/state"
P5D = f"{STATE}/measurement-paper/5d-community-20261024"
CONE = [
    "2d-unfolding",
    f"{ENS}/fix-study-20261209/step3/rerun/receipts/fetch-62950872",
    f"{ENS}/fix-study-20261209/step4/t0-fix",
    f"{ENS}/ll5d-package/newpins-20261208",
    f"{ENS}/t1-atrisk-copy-20261222/receipts/files-20261222",
    f"{P5D}/fd/receipts-stab-a1r/connect",
    f"{P5D}/fd/receipts-stab-a1r/full",
    f"{P5D}/fd/receipts-stab-a1r/readout/readout-2",
    f"{P5D}/fd/retention-20261110/hpss-20261111/manifests",
    f"{P5D}/fd/rounding-stability-20261106/pilot-fb/code7",
    f"{P5D}/fd/stab",
    f"{STATE}/measurement-paper/5d-design-20261023/stage0",
    f"{STATE}/s5c",
    f"{STATE}/s5e",
    f"{STATE}/s5n",
    f"{STATE}/s5p/ratios/altR",
    f"{STATE}/s5p/ratios/nullsF",
    f"{STATE}/s5p/ratios/nullsJ",
    "lib",
    "nd-unfolding/pv-ladder/readouts",
    "nd-unfolding/uq_4d",
    "unbinned_unfolding/python",
]


def m_blob(rel: str) -> bytes:
    r = subprocess.run(["git", "-C", str(REPO), "show", f"{DEPLOY_M}:{rel}"], capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"make_t1_fleet: {rel} is not a file at DEPLOY_M: {r.stderr.decode().strip()}")
    return r.stdout


def head_blob(rel: str) -> bytes:
    r = subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{rel}"], capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"make_t1_fleet: {rel} is not committed at HEAD: {r.stderr.decode().strip()}")
    return r.stdout


def bound_bytes() -> dict[str, bytes]:
    if len(set(BOUND)) != len(BOUND):
        raise SystemExit("make_t1_fleet: a bound path is listed twice")
    return {f: m_blob(f) for f in BOUND}


def t0_pins() -> tuple[str, str]:
    return tuple(hashlib.sha256(head_blob(f"{T0_RECEIPT}/root/{r}")).hexdigest() for r in T0_READ)


def filled_login(text: str, bound: dict[str, bytes], t0m: str, t0r: str) -> str:
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        raise SystemExit("make_t1_fleet: login_t1.sh has no single SUMS heredoc")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    text = text[:i] + "".join(f"{hashlib.sha256(b).hexdigest()}  {f}\n" for f, b in bound.items()) + text[j:]
    if text.count(CBEGIN) != 1 or text.count(CEND) != 1 or text.index(CBEGIN) > text.index(CEND):
        raise SystemExit("make_t1_fleet: login_t1.sh has no single CONE heredoc")
    if CONE != sorted(set(CONE)) or any(a != b and a.startswith(b + "/") for a in CONE for b in CONE):
        raise SystemExit("make_t1_fleet: CONE is not a sorted list of separate folders")
    i, j = text.index(CBEGIN) + len(CBEGIN), text.index(CEND)
    text = text[:i] + "".join(f"{c}\n" for c in CONE) + text[j:]
    text, n = re.subn(r"^T0M_SHA=\S*\nT0R_SHA=\S*\n", f"T0M_SHA={t0m}\nT0R_SHA={t0r}\n", text, flags=re.M)
    if n != 1:
        raise SystemExit("make_t1_fleet: login_t1.sh has no single T0M_SHA/T0R_SHA pair")
    return text


def filled_putback(text: str, list_sha: str) -> str:
    out, n = re.subn(r"^LIST_SHA=\S*\n", f"LIST_SHA={list_sha}\n", text, flags=re.M)
    if n != 1:
        raise SystemExit("make_t1_fleet: putback_t1.sh has no single LIST_SHA")
    return out


def filled_connect(text: str, login_sha: str, fetch_sha: str, putback_sha: str) -> str:
    out, n = re.subn(r"^SL_SHA=\S*\nSF_SHA=\S*\nSB_SHA=\S*\n",
                     f"SL_SHA={login_sha}\nSF_SHA={fetch_sha}\nSB_SHA={putback_sha}\n", text, flags=re.M)
    if n != 1:
        raise SystemExit("make_t1_fleet: connect_fs4_t1.sh has no single SL_SHA/SF_SHA/SB_SHA block")
    return render_power.apply(out)


def main(argv: list[str]) -> int:
    check = argv == ["--check"]
    if argv and not check:
        raise SystemExit("usage: make_t1_fleet.py [--check]")
    raw = {p: p.read_bytes() for p in (LOGIN, CONNECT, FETCH, PUTBACK)}
    bound = bound_bytes()
    crlf = [p.name for p, b in raw.items() if b"\r" in b] + [f for f, b in bound.items() if b"\r" in b]
    if crlf:
        print(f"make_t1_fleet: carriage returns in {crlf}: the pins hash raw bytes")
        return 1
    t0m, t0r = t0_pins()
    login_old, conn_old, put_old = raw[LOGIN].decode(), raw[CONNECT].decode(), raw[PUTBACK].decode()
    login_new = filled_login(login_old, bound, t0m, t0r)
    login_sha = hashlib.sha256(login_new.encode()).hexdigest()
    fetch_sha = hashlib.sha256(raw[FETCH]).hexdigest()
    put_new = filled_putback(put_old, hashlib.sha256(bound[ATRISK]).hexdigest())
    conn_new = filled_connect(conn_old, login_sha, fetch_sha, hashlib.sha256(put_new.encode()).hexdigest())
    drift = [p.name for p, old, new in ((LOGIN, login_old, login_new), (PUTBACK, put_old, put_new),
                                       (CONNECT, conn_old, conn_new)) if old != new]
    if check:
        print(f"make_t1_fleet --check: {'DRIFT ' + ' '.join(drift) if drift else 'OK'} ({len(bound)} bound files)")
        return 1 if drift else 0
    LOGIN.write_bytes(login_new.encode())
    PUTBACK.write_bytes(put_new.encode())
    CONNECT.write_bytes(conn_new.encode())
    print(f"make_t1_fleet: wrote {' '.join(drift) or 'nothing (already current)'}; {len(bound)} bound files; "
          f"login {login_sha[:12]} fetch {fetch_sha[:12]} connect {hashlib.sha256(conn_new.encode()).hexdigest()[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
