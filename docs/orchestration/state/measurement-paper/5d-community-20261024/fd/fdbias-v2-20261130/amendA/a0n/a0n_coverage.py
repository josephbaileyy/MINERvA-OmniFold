#!/usr/bin/env python3
"""FDBIAS A0: the ratio-coverage check (DRAFT; NOT RUN, NOT BOUND). The director, 2026-12-06: settle A7_nuwro's coverage
early, before production A0-N.

Rev 2 §7 A0: "Ratio coverage: finite, strictly positive ratios on every required reco-passing and truth-passing row."
For each truth in replay.json (or the --truths subset), this job computes r with recompute.py's producer path (the path
A0-N run 1 showed reproduces every legacy product's truth exactly) on the pinned of_inputs. It then counts the REQUIRED
rows (pass_reco OR pass_truth) whose r is not finite or not > 0. It reads no product.

It reuses a0n_job.py's pieces unchanged: the audit-hook fence (reads only of the declared inputs and fine-rho npz, the
deploy tree and the interpreter; writes only under NS/out and NS/tmp); the inputs loaded once inside the lstat/fstat
TOCTOU bracket with the pin before any decode; and the readset reader. The readset's product rows are ignored, and
never opened.

OUTPUT (NS/out; no arrays): coverage.jsonl (one row per truth: rows, required rows, required rows with r <= 0 or not
finite, the first 10 such row indices, r's minimum over required rows, and a verdict of PASS, FAIL or ERROR; then a
summary), preflight.json, atime.json, fence-trips.log and SHA256SUMS. stdout carries [STOP] lines and one RESULT line:
ok (every truth PASS), fail (a completed run with a FAIL or ERROR truth), fence-stop, or refused.
A FAIL is a result, reported under rev 2 §7's failure rule; nothing is repaired or approximated.
Run: python3 -I -B a0n_coverage.py --deploy D --ns NS --replay R --readset T [--truths a,b] [--require-noatime]
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("a0n_job", os.path.join(HERE, "a0n_job.py"))
J = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(J)            # sets the threads=1 environment before NumPy loads

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import pathlib  # noqa: E402
import platform  # noqa: E402
import socket  # noqa: E402
import time  # noqa: E402

FIRST = 10


def coverage_row(truth, r, required):
    import numpy as np
    r = np.asarray(r, float)
    bad = required & ~(np.isfinite(r) & (r > 0))
    idx = np.flatnonzero(bad)
    req_r = r[required]
    return {"row": "truth", "truth": truth, "rows": int(r.shape[0]), "required": int(required.sum()),
            "required_r_le_0_or_nonfinite": int(bad.sum()),
            "required_nonfinite": int(np.sum(required & ~np.isfinite(r))),
            "all_r_le_0": int(np.sum(np.isfinite(r) & (r <= 0))),
            "first_row_indices": [int(i) for i in idx[:FIRST]],
            "required_r_min": float(np.min(req_r[np.isfinite(req_r)])) if np.any(np.isfinite(req_r)) else None,
            "verdict": "PASS" if not bad.any() else "FAIL"}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--deploy", required=True)
    ap.add_argument("--ns", required=True)
    ap.add_argument("--replay", required=True)
    ap.add_argument("--readset", required=True)
    ap.add_argument("--truths", default=None)
    ap.add_argument("--require-noatime", action="store_true")
    a = ap.parse_args(argv)
    t0 = time.time()
    deploy, ns = os.path.abspath(a.deploy), os.path.abspath(a.ns)
    out_dir, tmp = os.path.join(ns, "out"), os.path.join(ns, "tmp")
    os.makedirs(out_dir, exist_ok=True)
    trip_path = os.path.join(out_dir, "fence-trips.log")
    trip_fd = os.open(trip_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_APPEND, 0o600)
    plat = platform.platform()
    rows = J.read_readset(a.readset)
    with open(a.replay) as f:
        replay = json.load(f)
    reads = [r for r in rows if r["role"] in ("inputs", "fine-rho")]           # product rows are never opened
    exact = [r["path"] for r in reads] + ["/dev/null"]
    fence = J.Fence(exact, [deploy, HERE, sys.prefix, sys.base_prefix, sys.exec_prefix, tmp], [out_dir, tmp], trip_fd)
    sys.addaudithook(fence)
    if not J.fence_live():
        print("[STOP] fence: not live")
        print("RESULT refused truths=0")
        return 0
    pre = {"job": os.environ.get("SLURM_JOB_ID"), "host": socket.gethostname(), "python": sys.version.split()[0],
           "platform": plat, "deploy": deploy, "ns": ns,
           "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0))}
    result, stops, truth_rows = None, [], []
    try:
        import numpy as np
        RC = J.load_module("recompute", os.path.join(HERE, "recompute.py"))
        pre["numpy"] = np.__version__
        inputs_rows = [r for r in reads if r["role"] == "inputs"]
        if len(inputs_rows) != 1 or inputs_rows[0]["sha256"] != replay["input_npz_sha256"]:
            raise J.Refusal("the readset needs one inputs row at replay's pin")
        truths = list(replay["truths"]) if a.truths is None else a.truths.split(",")
        unknown = [t for t in truths if t not in replay["truths"]]
        if unknown:
            raise J.Refusal(f"truths not in replay: {unknown}")
        before = {r["path"]: J.atimes([r["path"]])[r["path"]] for r in reads}
        P = RC.producers(pathlib.Path(deploy))
        inputs, names, inputs_rec = J.load_inputs_bracketed(P, inputs_rows[0]["path"], inputs_rows[0]["sha256"],
                                                            a.require_noatime)
        required = np.asarray(inputs["pass_reco"], bool) | np.asarray(inputs["pass_truth"], bool)
        pre.update(inputs=inputs_rec, truths=truths)
    except Exception as e:
        pre["refused"] = "%s: %s" % (type(e).__name__, e)
        stops.append("[STOP] preflight: %s" % pre["refused"])
        result = "refused"
    if result is None:
        for t in truths:
            entry = replay["truths"][t]
            try:
                ratio = RC.load_ratio(pathlib.Path(deploy), entry)
                r = RC.r_for(P, inputs, entry, ratio, names)
                row = coverage_row(t, r, required)
            except Exception as e:
                row = {"row": "truth", "truth": t, "verdict": "ERROR", "reason": "%s: %s" % (type(e).__name__, e)}
            truth_rows.append(row)
        after = {p: J.atimes([p])[p] for p in before}
        moved = sorted(p for p in before if before[p] != after[p])
        rho = {r["path"] for r in reads if r["role"] == "fine-rho"}
        with open(os.path.join(out_dir, "atime.json"), "w") as f:
            json.dump({"before_ns": before, "after_ns": after, "moved": moved,
                       "moved_undeclared": [p for p in moved if p not in rho]}, f, indent=1, sort_keys=True)
        result = "ok" if all(x["verdict"] == "PASS" for x in truth_rows) else "fail"
    if os.fstat(trip_fd).st_size:
        result = "fence-stop"
        with open(trip_path) as f:
            stops += [l for l in f.read().splitlines() if l.startswith("[STOP]")]
    summary = {"row": "summary", "result": result, "truths": len(truth_rows),
               "verdicts": {v: sum(1 for x in truth_rows if x["verdict"] == v) for v in ("PASS", "FAIL", "ERROR")},
               "seconds": round(time.time() - t0, 1)}
    pre["end_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with open(os.path.join(out_dir, "coverage.jsonl"), "w") as f:
        for x in truth_rows + [summary]:
            f.write(json.dumps(x, sort_keys=True) + "\n")
    with open(os.path.join(out_dir, "preflight.json"), "w") as f:
        json.dump(pre, f, indent=1, sort_keys=True)
    os.close(trip_fd)
    names_out = sorted(n for n in os.listdir(out_dir) if os.path.isfile(os.path.join(out_dir, n)) and n != "SHA256SUMS")
    with open(os.path.join(out_dir, "SHA256SUMS"), "w") as f:
        for n in names_out:
            with open(os.path.join(out_dir, n), "rb") as g:
                f.write("%s  %s\n" % (hashlib.sha256(g.read()).hexdigest(), n))
    for s in stops:
        print(s)
    print("RESULT %s truths=%d seconds=%.1f" % (result, len(truth_rows), time.time() - t0))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
