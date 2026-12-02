#!/usr/bin/env python3
"""IBUCOV-F jobs (IBUCOV-F-DECLARATION.md sections 5, 6, 9, 10): the run table, the lanes and job limits, the held
total against the cap, the pilot's STOP-and-reprice rule, the charge gate, the fence and the job scripts. Pure
functions plus a small CLI; nothing here connects anywhere (the connect and launch drivers are separate, each bound
by sha before it runs).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TUNES_ORDER = ("G18", "AR23")          # declaration section 6: G18 first
FAMILY = "ibucovf_"
LANES = 4                              # IBUB's layout: 4 lanes x 64 CPUs on one exclusive node
CPUS = 64
PREFLIGHT_S = 300                      # cov2d_jobs.PREFLIGHT_S
CAP_NODE_H = 56.4                      # declaration section 9: the freed b1 room, pilot included
PILOT_LIMIT = "00:30:00"
# The root_6_28 environment must be ACTIVATED before its python imports ROOT: called bare, cling finds no include
# paths and `import ROOT` segfaults (pilot 62426583, 2026-12-02). IBUB's job activates it (ibub_job.sbatch:126-127).
CONDA = "/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda"
CONDA_ENV = "/global/homes/j/josephrb/.conda/envs/root_6_28"
UPPER = {"central": 0.0151, "replica": 0.0151, "universe": 0.06, "lateral": 0.09}   # node-h per unit (section 9)
REPRICE_FACTOR = 1.25
FENCED = ("cov2d", "t2a", "rpd", "precharge_c", "geanttw_", "oofvc_", "covfix_", "ibuchi_", "ptmc_", "rdx_",
          "center2d", "c2dnoise_")
TERMINAL = ("COMPLETED", "FAILED", "TIMEOUT", "OUT_OF_MEMORY", "NODE_FAIL", "PREEMPTED", "BOOT_FAIL", "DEADLINE",
            "REVOKED")             # center2d_fence.py's rule (ee696ee6): CANCELLED and "CANCELLED by ..." also terminal


def kind_of(name: str) -> str:
    return {"central": "central", "uni": "universe", "lat": "lateral", "rep": "replica"}[name.split("_", 1)[0]]


def tune_units(T: str, bands: dict, laterals, c08_seeds=(45, 48, 51, 54)) -> list:
    """The 566 declared units of a tune, in a fixed order."""
    out = [f"central_{T}"]
    out += [f"uni_{T}_{b}_{i}" for b in bands for i in range(bands[b])]
    out += [f"lat_{T}_{b}_{u}" for b in laterals for u in (0, 1)]
    out += [f"rep_{T}_s42_{n}" for n in range(1, 301)]
    out += [f"rep_{T}_s{s}_{n}" for s in c08_seeds for n in range(1, 21)]
    return out


def pilot_lanes() -> list:
    """Declaration section 5: one unit kind per lane, at G18."""
    return [["uni_G18_MaRES_0"], ["uni_G18_NormDISCC_0"], ["lat_G18_Muon_Energy_MINOS_0"],
            ["central_G18", "rep_G18_s42_1", "rep_G18_s45_1"]]


def limit_s(longest_lane_s: float) -> int:
    """cov2d_jobs.limit_of: 1.25 x (longest lane + 300 s), rounded up to the minute."""
    return int(math.ceil(1.25 * (longest_lane_s + PREFLIGHT_S) / 60) * 60)


def hms(s: int) -> str:
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:00"


def pack(units: list, est_s: dict, lanes: int = LANES, max_limit_s: int = 11 * 3600) -> list:
    """Jobs of ``lanes`` lanes: units dealt longest-first onto the shortest lane; a job closes before its limit would
    exceed ``max_limit_s``. Returns [{"lanes": [[unit, ...], ...], "longest_s", "limit_s"}]."""
    order = sorted(units, key=lambda u: (-est_s[kind_of(u)], u))
    jobs, cur = [], [[] for _ in range(lanes)]

    def lane_s(lane):
        return sum(est_s[kind_of(u)] for u in lane)

    for u in order:
        i = min(range(lanes), key=lambda j: lane_s(cur[j]))
        if limit_s(lane_s(cur[i]) + est_s[kind_of(u)]) > max_limit_s and any(cur):
            jobs.append(cur)
            cur = [[] for _ in range(lanes)]
            i = 0
        cur[i].append(u)
    if any(cur):
        jobs.append(cur)
    return [{"lanes": j, "longest_s": max(lane_s(ln) for ln in j), "limit_s": limit_s(max(lane_s(ln) for ln in j))}
            for j in jobs]


def held_node_h(jobs: list) -> float:
    return sum(j["limit_s"] for j in jobs) / 3600


def per_unit_node_h(job_node_h: float, lane_seconds: dict, counts: dict) -> dict:
    """Declaration section 5: (exclusive node-hours) x (kind's share of summed unit lane-seconds) / (units of kind)."""
    total = sum(lane_seconds.values())
    if total <= 0 or set(lane_seconds) != set(counts):
        raise ValueError("lane-seconds and counts must cover the same kinds, with a positive total")
    return {k: job_node_h * lane_seconds[k] / total / counts[k] for k in lane_seconds}


def lane_share_node_h(unit_seconds: dict) -> dict:
    """Amendment 3 (rule 1's rate): a unit costs its own wall / LANES / 3600, what it costs on a packed bulk lane; a
    kind's rate is the largest of its units'. The pilot's idle lane time is not billed to any kind (rule 2 and the
    charge gate price it)."""
    out = {}
    for n, s in unit_seconds.items():
        k = kind_of(n)
        out[k] = max(out.get(k, 0.0), float(s) / LANES / 3600)
    return out


def lanes_allowed(maxrss_kb: dict, node_mem_kb: int = 512 * 1024 * 1024, headroom: float = 0.8) -> int:
    """The lanes a node can hold at the pilot's largest per-unit MaxRSS (sacct steps), at most LANES."""
    worst = max(maxrss_kb.values())
    return max(1, min(LANES, int(headroom * node_mem_kb // worst)))


def reprice(measured_node_h: dict, measured_wall_s: dict, units: list, pilot_node_h: float,
            pilot_controls_pass: bool, lanes: int = LANES) -> dict:
    """The STOP-and-reprice rule (declaration section 5): rule 1, a kind above 1.25 x its upper rate (every kind must
    be measured); rule 2, the bulk's held total (sum of job limits on the measured walls, at the MaxRSS-allowed lanes)
    plus the pilot's charge above the cap; rule 3, a pilot control failed."""
    if set(measured_node_h) != set(UPPER) or set(measured_wall_s) != set(UPPER):
        raise ValueError(f"every kind must be measured: {sorted(UPPER)}")
    over = {k: v for k, v in measured_node_h.items() if v > REPRICE_FACTOR * UPPER[k]}
    jobs = pack(units, measured_wall_s, lanes)
    held = held_node_h(jobs) + pilot_node_h
    return {"rule1_over": over, "bulk_jobs": len(jobs), "held_node_h": held, "cap": CAP_NODE_H,
            "rule3_pilot_controls_pass": bool(pilot_controls_pass),
            "stop": bool(over) or held > CAP_NODE_H or not pilot_controls_pass}


def terminal(state: str) -> bool:
    s = state.strip().upper()
    return s in TERMINAL or s == "CANCELLED" or s.startswith("CANCELLED ")


def fence(sacct_lines, squeue_lines, own_log_ids: set, families=FENCED) -> list:
    """The refusing rows: a foreign fenced family's non-terminal sacct row or any live squeue row; an ibucovf_ row
    not in this campaign's submission log. Fails closed on a short row."""
    bad = []
    for ln in sacct_lines:
        p = ln.strip().split("|")
        if not ln.strip():
            continue
        if len(p) < 3:
            bad.append(ln.strip())
            continue
        jid, name, state = p[0].split(".")[0], p[1].lower(), p[2]
        if name.startswith(FAMILY):
            if jid not in own_log_ids:
                bad.append(ln.strip())
        elif name.startswith(families) and not terminal(state):
            bad.append(ln.strip())
    for ln in squeue_lines:
        p = ln.strip().split("|")
        if not ln.strip():
            continue
        if len(p) < 3:
            bad.append(ln.strip())
            continue
        jid, name = p[0], p[1].lower()
        if name.startswith(FAMILY):
            if jid not in own_log_ids:
                bad.append(ln.strip())
        elif name.startswith(families):
            bad.append(ln.strip())
    return bad


def billing_nodes(alloc_tres: str) -> float:
    """Nodes billed (re2b_gate.charge's AllocTRES/256), never below the family's one exclusive node."""
    m = re.search(r"(?:^|,)billing=(\d+)(?:,|$)", alloc_tres.strip())
    return max(1.0, int(m[1]) / 256) if m else 1.0


def attempts_from(sacct_lines, log: dict) -> list:
    """The charge gate's attempts (G2R's rule): every ibucovf_ job in sacct priced at its limit while unfinished and
    at its elapsed once terminal, either times its billed nodes (billing_nodes); every logged submission missing
    from sacct priced at its limit on one node; an ibucovf_ job in sacct but not in the submission log refuses.
    ``log``: {job id: limit_s}. sacct rows: JobID|JobName|State|ElapsedRaw|AllocTRES."""
    seen, out = set(), []
    for ln in sacct_lines:
        p = ln.strip().split("|")
        if not ln.strip() or "." in p[0]:
            continue
        if len(p) < 5:
            raise ValueError(f"short sacct row {ln!r}")
        if not p[1].lower().startswith(FAMILY):
            continue
        if p[0] not in log:
            raise ValueError(f"{p[0]} is an {FAMILY} job not in this campaign's submission log")
        seen.add(p[0])
        out.append({"state": p[2], "limit_s": log[p[0]], "elapsed_s": int(p[3]), "nodes": billing_nodes(p[4])})
    out += [{"state": "PENDING", "limit_s": lim, "elapsed_s": 0, "nodes": 1.0} for jid, lim in log.items() if jid not in seen]
    return out


def submit_ok(sacct_lines, squeue_lines, log: dict, next_limit_s: int, cap: float = CAP_NODE_H,
              families=FENCED) -> dict:
    """At each submission: the fence first, then the gate with the next job at its limit. Refuses on either."""
    bad = fence(sacct_lines, squeue_lines, set(log), families)
    if bad:
        return {"pass": False, "fence": bad}
    g = gate(attempts_from(sacct_lines, log) + [{"state": "PENDING", "limit_s": next_limit_s, "elapsed_s": 0,
                                                 "nodes": 1.0}], cap)
    return {"pass": g["pass"], "gate": g}


def gate(attempts: list, cap: float = CAP_NODE_H) -> dict:
    """The charge gate: every ibucovf_ attempt counts at its limit while unfinished, at its charge once terminal,
    either times its billed nodes (at least 1). ``attempts``: [{"state", "limit_s", "elapsed_s", "nodes"}], the next
    submission included at its limit."""
    used = 0.0
    for a in attempts:
        used += (a["elapsed_s"] if terminal(a["state"]) else a["limit_s"]) / 3600 * max(1.0, a.get("nodes", 1.0))
    return {"used_node_h": used, "cap": cap, "pass": used <= cap}


# The node's SHA256SUMS-<job> (declaration sections 6-7): each product read O_NOFOLLOW, the list written O_EXCL|O_NOFOLLOW
SUMS_PY = ("import hashlib, os, sys; d, j, names = sys.argv[1], sys.argv[2], sys.argv[3:]; rows = []\n"
           "for n in names:\n"
           "    fd = os.open(os.path.join(d, n), os.O_RDONLY | os.O_NOFOLLOW); h = hashlib.sha256()\n"
           "    with os.fdopen(fd, \"rb\") as f:\n"
           "        for b in iter(lambda: f.read(1 << 22), b\"\"): h.update(b)\n"
           "    rows.append(h.hexdigest() + \"  \" + n + \"\\n\")\n"
           "o = os.open(os.path.join(d, \"SHA256SUMS-\" + j), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)\n"
           "with os.fdopen(o, \"wb\") as f: f.write(\"\".join(rows).encode())")      # buffered: all of it, or it raises


def sbatch(job_name: str, lanes: list, limit: str, cfg_path: str, deploy: str, out: str) -> str:
    """One job's script: one srun step per lane, 64 CPUs each, the lane's units in order (IBUB's layout). The caller
    exports IBUCOVF_PYTHON right after 'set -eo pipefail'; the script then activates CONDA_ENV (before `set -C`, each
    step failing closed with exit 3) and refuses unless python3 resolves to IBUCOVF_PYTHON."""
    if not job_name.startswith(FAMILY):
        raise ValueError(f"job name {job_name} is not in the {FAMILY} family")
    runner = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_unit.py"
    lines = ["#!/bin/bash", f"#SBATCH -J {job_name}", "#SBATCH -A m3246", "#SBATCH -q regular", "#SBATCH -C cpu",
             "#SBATCH -N 1", "#SBATCH --exclusive", f"#SBATCH -t {limit}", "#SBATCH --no-requeue",
             "set -eo pipefail",
             f'hook=$({CONDA} shell.bash hook) || {{ echo "[ibucovf] conda hook failed"; exit 3; }}',
             'eval "$hook" || { echo "[ibucovf] conda hook eval failed"; exit 3; }',
             f'conda activate {CONDA_ENV} || {{ echo "[ibucovf] conda activate failed"; exit 3; }}',
             'test -n "$IBUCOVF_PYTHON" && test "$(command -v python3)" = "$IBUCOVF_PYTHON" '
             '|| { echo "[ibucovf] python3 is $(command -v python3), not $IBUCOVF_PYTHON"; exit 3; }',
             "set -C", f"export IBUCOVF_DEPLOY={deploy}",
             "export OMP_NUM_THREADS=64 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1",
             f'cd "$(git -C {Path(cfg_path).parent} rev-parse --show-toplevel)"',
             f'test "$(git rev-parse HEAD)" = "{deploy}" || {{ echo "[ibucovf] deploy is not {deploy}"; exit 3; }}',
             'st=$(git status --porcelain) || { echo "[ibucovf] git status failed"; exit 3; }',
             'test -z "$st" || { echo "[ibucovf] deploy is dirty"; exit 3; }',
             "pids=()"]
    for i, lane in enumerate(lanes):
        if not lane:
            continue
        units = " ".join(f"--unit {u}" for u in lane)
        lines.append(f"srun --exclusive -n1 -c {CPUS} --mem=110G \"$IBUCOVF_PYTHON\" -B {runner} run --config {cfg_path} "
                     f"{units} --out {out} > {out}/lane{i + 1}-$SLURM_JOB_ID.log 2>&1 &")
        lines.append("pids+=($!)")
    names = " ".join(f"{u}.{e}" for lane in lanes for u in lane for e in ("done", "npz", "root"))
    lines += ["rc=0", 'for p in "${pids[@]}"; do wait "$p" || rc=1; done', '[ "$rc" = 0 ] || exit 1',
              f"\"$IBUCOVF_PYTHON\" -I -B -c '{SUMS_PY}' {out} \"$SLURM_JOB_ID\" {names}", "exit 0", ""]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    t = sub.add_parser("table")
    t.add_argument("--est", required=True, help='JSON {"central": s, "universe": s, "lateral": s, "replica": s}')
    a = ap.parse_args(argv)
    sys.path.insert(0, str(HERE.parents[6] / "2d-unfolding" / "cov2d"))
    import cov2d as c   # noqa: E402
    est = json.loads(a.est)
    out = {}
    for T in TUNES_ORDER:
        jobs = pack(tune_units(T, c.BANDS, c.LATERAL_BANDS), est)
        out[T] = {"jobs": len(jobs), "held_node_h": held_node_h(jobs), "limits": [hms(j["limit_s"]) for j in jobs]}
    out["held_node_h_total"] = sum(out[T]["held_node_h"] for T in TUNES_ORDER)
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
