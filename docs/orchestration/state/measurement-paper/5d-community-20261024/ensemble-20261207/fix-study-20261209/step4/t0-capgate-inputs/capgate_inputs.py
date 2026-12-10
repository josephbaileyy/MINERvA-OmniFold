#!/usr/bin/env python3
"""Inputs for the T0 rerun's cap gate, computed with the bound T0 code (ce85acbe; sbatch_fs4_t0.sh 71be2c4f).

    capgate_inputs.py --nd <repo>/nd-unfolding --queue-dir <fs4_t0_queue.py output> --log <fetched log-full> --out <json>

Every price comes from the bound ``estimator_stability_probe`` module, imported from ``--nd``: ``read_queue`` and
``task_kind`` read the shards, ``read_log`` reads 62963719's ``.start``/``.end`` files, and ``project()`` prices each
node. Nothing here re-derives a rate or a lane schedule.

(a) prior: ``project(now=T0, t0=T0, shard-8-k, rec={})``, the gate's view at T0 with an empty log, per node and max.
(b) measured: the same ``project()`` call on each shard, with the 53 finished 62963719 tasks supplied as already-ended
    rows. They carry a ``measured:`` prefix so that the shard's own rows stay unstarted, and so priced at the pooled
    measured rates. The sum over the 8 nodes is the measured full-run total in node-hours.
(c) CAP_LEFT >= max(1.4 x (b), 8 x max(a)), and the TimeLimit the sbatch's ``fits()`` then needs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

NODES = 8
RESERVE_S = 600  # sbatch_fs4_t0.sh, full mode
MEASURED_FACTOR = 1.4
PREFIX = "measured:"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--nd", type=Path, required=True)
    ap.add_argument("--queue-dir", type=Path, required=True)
    ap.add_argument("--log", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    sys.path.insert(0, str(a.nd.resolve()))
    import estimator_stability_probe as p  # the bound module

    shards = {k: p.read_queue(a.queue_dir / f"shard-{NODES}-{k}.tsv") for k in range(NODES)}
    by_id = {t: (t, c, n) for q in shards.values() for t, c, n in q}

    # (a) the gate's prior at T0: empty log, now == t0
    prior = {k: p.project(0.0, 0.0, q, {}) for k, q in shards.items()}
    a_max = max(v["projected_node_h"] for v in prior.values())

    # the measured tasks: every finished pair in the fetched log, per node
    logs = {k: p.read_log(a.log / f"node-{k}") for k in range(NODES)}
    finished, started_only = {}, {}
    for k, rec in logs.items():
        for t, r in rec.items():
            if t not in by_id:
                raise SystemExit(f"{t} in node-{k}'s log is in no shard")
            if t not in {x for x, _, _ in shards[k]}:
                raise SystemExit(f"{t} in node-{k}'s log is not in shard-{NODES}-{k}")
            (finished if "end" in r else started_only)[t] = {"node": k, **r}
    m_queue = [(PREFIX + t, by_id[t][1], by_id[t][2]) for t in sorted(finished)]
    m_rec = {PREFIX + t: {"start": r["start"], "end": r["end"]} for t, r in finished.items()}

    # (b) each shard priced by the bound project() at the pooled measured rates
    meas = {k: p.project(0.0, 0.0, m_queue + q, m_rec) for k, q in shards.items()}
    b_total = sum(v["projected_node_h"] for v in meas.values())
    b_max = max(v["projected_node_h"] for v in meas.values())

    # per (candidate, kind) measured statistics, for the record (the rates project() used are its per_ck means)
    stats = {}
    for t, r in finished.items():
        key = f"{by_id[t][1]}/{p.task_kind(t)}"
        stats.setdefault(key, []).append((r["end"] - r["start"]) / by_id[t][2])
    stats = {k: {"n": len(v), "mean_s": sum(v) / len(v), "min_s": min(v), "max_s": max(v)} for k, v in sorted(stats.items())}
    rows = {}
    for q in shards.values():
        for t, c, n in q:
            key = f"{c}/{p.task_kind(t)}"
            rows[key] = rows.get(key, 0) + n

    # node start delays: each node's first .start after the earliest .start of the job
    firsts = {k: min(r["start"] for r in rec.values()) for k, rec in logs.items() if rec}
    t_first = min(firsts.values())
    stop = {k: json.loads((a.log / f"node-{k}" / "STOP").read_text()) for k in range(NODES)
            if (a.log / f"node-{k}" / "STOP").exists()}

    c_floor = max(MEASURED_FACTOR * b_total, NODES * a_max)
    out = {
        "schema": "fs4-t0-capgate-inputs/1",
        "bound": {"estimator_stability_probe.py": sha(a.nd / "estimator_stability_probe.py"),
                  "sbatch_fs4_t0.sh": sha(a.nd / "sbatch_fs4_t0.sh"),
                  "fs4_t0_queue.sha256": sha(a.nd / "fs4_t0_queue.sha256"),
                  "UNIT_S": p.UNIT_S, "ASSUMED_FACTOR": p.ASSUMED_FACTOR, "LANES": p.LANES},
        "shards": {k: {"sha256": sha(a.queue_dir / f"shard-{NODES}-{k}.tsv"), "rows": len(q)} for k, q in shards.items()},
        "a_prior": {"per_node_projected_node_h": {k: v["projected_node_h"] for k, v in prior.items()},
                    "max_node_h": a_max, "times_nodes": NODES * a_max},
        "b_measured": {"finished": len(finished), "started_not_finished": sorted(started_only),
                       "per_candidate_kind": stats, "rates_used_by_project": meas[0]["per_unfold_s"],
                       "b0_closure_rows_priced_at": "B0/closure measured mean (B0 is in no CANDIDATES key, so project()'s "
                                                    "per_unfold_s does not list it; its rate is per_ck[('B0','closure')])",
                       "rows_per_candidate_kind": rows,
                       "per_node_projected_node_h": {k: v["projected_node_h"] for k, v in meas.items()},
                       "total_node_h": b_total, "max_node_h": b_max, "times_nodes_max": NODES * b_max},
        "c_cap": {"floor_node_h": c_floor, "terms": {"1.4 x b": MEASURED_FACTOR * b_total, "8 x max(a)": NODES * a_max},
                  "binding": "1.4 x b" if MEASURED_FACTOR * b_total >= NODES * a_max else "8 x max(a)"},
        "observed_62963719": {"node_first_start_after_job_first_s": {k: v - t_first for k, v in sorted(firsts.items())},
                              "nodes_with_no_start": sorted(set(range(NODES)) - set(firsts)),
                              "stop": stop},
    }
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({"a_max_node_h": a_max, "8a": NODES * a_max, "b_total_node_h": b_total, "1.4b": MEASURED_FACTOR * b_total,
                      "b_max_node_h": b_max, "floor": c_floor, "finished": len(finished)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
