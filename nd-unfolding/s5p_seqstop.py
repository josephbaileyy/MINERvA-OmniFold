#!/usr/bin/env python3
"""s5p Stage 7: the batch-sequential calibration controller for one null (amendment 7 candidate).

Run by the production queue between calibration batches. It evaluates the null's claim p-values (total and
shape; ``s5p_joint.test_null``: the observed statistics against the calibration products present, every shift
variant) and applies ``s5p_inference.sequential_decision`` to each, with the decision thresholds of the frozen
family (every Holm level alpha / j, j = 1..m, and 0.01, 0.05). It writes one status file per look
(``<status-dir>/<null>-B<B>.json``) and ``<status-dir>/<null>-final.json`` when it stops.

It prints only the null, the number of experiments and "go on" or "stopped"; the reason is in the status file, which nobody opens before every
null has stopped (JOINT-139, section 5).

Exit 0: continue (launch the next batch); 3: stopped (the rule is met for both tests, the declared maximum is
reached, or ``--force-stop`` records that the batches are exhausted or the meter refused the budget); 4, with the line
NOT_FINITE on stderr: a calibration experiment gives a number that is not finite, so this batch cannot be judged, and no
status is written; any other code is an error. Both stop the queue.

MEASURES: whether the frozen stopping rule is met. CANNOT AUTHORIZE: a rejection (the evaluator's Holm step
decides); a stop that the rule does not give.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
from pathlib import Path

import numpy as np

import s5p_inference as si
import s5p_joint as sj

NOT_FINITE = "a calibration experiment gives a number that is not finite"


def write(path: Path, status: dict) -> None:
    """In one step: a job that dies while it writes leaves no part of a status file."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}")
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write(json.dumps(status, indent=1) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--design", type=Path, required=True)
    ap.add_argument("--v", type=Path, required=True)
    ap.add_argument("--null", required=True)
    ap.add_argument("--status-dir", type=Path, required=True)
    ap.add_argument("--force-stop", default=None, choices=("batches exhausted", "budget", "closed", "run ended"),
                    help="record a final stop regardless of the rule (the last queue line; a meter cap refusal; a generator closed by a failed experiment, or a run ended after a fault, JOINT-139)")
    a = ap.parse_args(argv)
    design = json.loads(a.design.read_text())
    spec = design["nulls"][a.null]
    seq = spec["calibration_n"]
    if not isinstance(seq, dict) or "max" not in seq:
        raise SystemExit(f"{a.null}: not a sequential calibration")
    sj.check_v(design, a.v)
    if "versions" in design or "product_form" in design:
        sj.rules139().check(design)
    a.status_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    if "versions" in design and a.status_dir.stat().st_mode & 0o077:
        raise SystemExit("the status folder is open to others")
    final = a.status_dir / f"{a.null}-final.json"
    if final.exists():  # a stop is terminal: no later line may add batches or overwrite it (confirmation review F2)
        print(f"{a.null}: stopped")
        return 3
    files = sj.product_files(spec["calibration_glob"])
    B = len(files)
    status = {"schema": "s5p-seqstop/1", "null": a.null, "B": B, "max": int(seq["max"]),
              "utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "design_sha256": sj.sha256(a.design), "v_sha256": sj.sha256(a.v)}
    if B == 0:
        status.update({"stop": False, "reason": "no calibration product yet"})
    else:
        U, names, pz_index = sj.j_matrix({}, sj.supported_cells(design))
        model = sj.Model(design, U)
        V = np.asarray(np.load(a.v, allow_pickle=False)["V"], float)
        coefs = [float(c) for c in design.get("shift_coefficients", [0.0])]
        try:
            entry = sj.test_null(model, design, a.null, V, names, pz_index, files, coefs)
        except sj.BatchNotFinite as e:
            print(f"{e}\n{a.null}: {NOT_FINITE}", file=sys.stderr)
            return 4
        entry.pop("_nulls", None)  # (the M1 claim variants are part of test_null's claim p)
        m = 2 * len(design["nulls"])
        th = sorted(set(si.holm_thresholds(design["alpha_family"], m)) | {0.01, 0.05})
        dec = {s: si.sequential_decision(entry[s]["k"], entry[s]["B"], th) for s in ("total", "shape")}
        min_b = int(seq.get("min", 0))
        rule = all(d["stop"] for d in dec.values()) and B >= min_b  # power-carrying nulls reach min_b first (F4)
        status.update({"files_first_last": [files[0], files[-1]], "decisions": dec, "thresholds": th,
                       "stop": rule or B >= int(seq["max"]),
                       "min": min_b,
                       "reason": "rule met for both tests" if rule else ("maximum reached" if B >= int(seq["max"]) else "continue")})
    status["forced"] = a.force_stop
    if a.force_stop and not status["stop"]:
        # the p-value stays valid at the B reached; only determined decisions are claimed (admission)
        status.update({"stop": True, "reason": a.force_stop})
    write(a.status_dir / f"{a.null}-B{B}.json", status)
    if status["stop"]:
        write(a.status_dir / f"{a.null}-final.json", status)
        print(f"{a.null}: {B} experiments, stopped")
        return 3
    print(f"{a.null}: {B} experiments, go on")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
