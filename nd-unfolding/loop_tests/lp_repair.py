#!/usr/bin/env python3
"""Test D's second try at the cluster summaries, inside ``loop_trees`` (NOTE-3-cluster-energies.md, sha256 in ``NOTE``).

    lp_repair.py --run-dir RUN --code DEPLOY --log RUN/log-trees --t0 SECONDS --limit-h HOURS --time-bin /usr/bin/time

The first job stopped test D because a cluster's energy was negative or undefined. This program is sent along with the job script;
everything else it uses is the deploy's own code, unchanged. sbatch_lp.sh calls it before it lists its runs, if prep/NO-D is there.

THE RULE. A stored cluster whose energy is negative or not finite counts as not there: the clusters behind it move up, and it adds
nothing to the energy sum or to the number. That holds only if at most 1 in 1,000 detected events has such a cluster; over the
limit nothing is written, and test D stays stopped. All else is ``lp_prep``'s, as strict as before: the file's sha256, the same
events, the shapes, and the order of falling energy, which is checked after the clusters have moved up.

THE STEPS, each of which a repeated job takes up where it was left:
1. the summaries, prep/extras.npz, and the counts, prep/repair.json. The counts are never made twice.
2. the run of test D that the first job left out, alone, with its marks in log-first
3. the time: do all of loop_trees' runs still fit? The same projection as the gate's.
4. this run's line in log-first/SHA256SUMS; the old list stays beside it as SHA256SUMS.first
5. prep/NO-D becomes prep/NO-D.first. This is the last step because loop_nets may be running, and while NO-D is there its
   controls don't ask for the left-out run.

EXIT CODES. 0: test D goes on. 3: it stays stopped, NO-D is still there, and the job makes the other tests' runs.
MEASURES: counts, a time, and digests. It prints nothing else. CANNOT AUTHORIZE: a run, or another limit.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

import numpy as np

NOTE = "6ca13244ac1d683ef37d9219751c074fba1b0847961e2a6ba6149711d02a2f4e"
ONE_IN = 1000  # detected events; the director fixed it before anyone had counted
LEFT_OUT = "lp_clusters_gibuu_s997000"


class Stays(RuntimeError):
    """Test D stays stopped; the message says why."""


def without_bad(block: np.ndarray, count: dict) -> np.ndarray:
    """The block's energies, where bad ones are gone and those behind them have moved up. Adds to ``count``."""
    e = block[:, :, 0].astype(np.float64)
    undefined = ~np.isfinite(e)
    negative = ~undefined & (np.where(undefined, 0.0, e) < 0)
    bad = undefined | negative
    hit = bad.any(axis=1)
    count["undefined"] += int(undefined.sum())
    count["negative"] += int(negative.sum())
    count["events"].append(hit)
    if hit.any():
        order = np.argsort(bad[hit], axis=1, kind="stable")
        e[hit] = np.take_along_axis(np.where(bad[hit], 0.0, e[hit]), order, axis=1)
    return e


def write_new(path: Path, text: str) -> None:
    part = path.with_name(path.name + ".tmp")
    part.write_text(text)
    part.replace(path)


def set_aside(files, to: Path) -> None:
    for f in files:
        if f.exists():
            to.mkdir(parents=True, exist_ok=True)
            os.rename(f, to / f.name)


def summaries(L, run: Path, log: Path) -> dict:
    """Step 1. The counts' record; raises ``Stays`` if test D can't go on."""
    import lp_prep as P
    out, record = run / L.EXTRAS, run / "prep" / "repair.json"
    if not record.exists():
        sha = out.with_name(out.name + ".sha256")
        set_aside((out.with_name(out.name + ".partial"), out, sha), log / "leftovers")  # of a job that was killed here
        events = L.check_stage(L.read_json(run / "stage.json"))["of_inputs_5d"]
        count, made, old = {"negative": 0, "undefined": 0, "events": []}, None, P.clusters
        P.clusters = lambda block: old(without_bad(block, count)[:, :, None])
        try:
            made = P.prepare(Path(L.CLOUDS), L.CLOUDS_SHA256, events, L.M.pin_of("of_inputs_5d"))
        except P.PrepError as e:
            rec = {"note_sha256": NOTE, "pass": False, "why": str(e)}
        finally:
            P.clusters = old
        if made:
            arrays, more = made
            det, hit = P.whole(events, "pass_reco").astype(bool), np.concatenate(count["events"])
            n, of = int((hit & det).sum()), int(det.sum())
            ok = n * ONE_IN <= of
            rec = {"note_sha256": NOTE, "pass": ok, "why": None if ok else f"more than 1 in {ONE_IN} detected events has a bad cluster",
                   "negative": count["negative"], "undefined": count["undefined"], "events_with_one": int(hit.sum()),
                   "detected_with_one": n, "detected": of}
            if ok:
                part = out.with_name(out.name + ".partial")
                with open(part, "xb") as fh:
                    np.savez(fh, **arrays, record=json.dumps({**more, "bad_clusters": rec}))
                part.rename(out)
                write_new(sha, f"{L.sha256_path(out)}  {out.name}\n")
        write_new(record, json.dumps(rec, indent=1) + "\n")
    rec = L.read_json(record)
    print("[lp] cluster energies: " + json.dumps(rec), flush=True)
    if rec["pass"] is not True or rec["note_sha256"] != NOTE:
        raise Stays(rec["why"])
    return rec


def of_left_out(L, run: Path) -> tuple[Path, Path]:
    task = next(t for t in L.D.FIRST if t.tid == LEFT_OUT)
    return L.product_path(run / "runs", task), run / "log-first" / f"{LEFT_OUT}.end"


def put_back(L, run: Path, log: Path) -> None:
    """Nothing of the left-out run may stay among the products if no list names it."""
    f, end = of_left_out(L, run)
    set_aside([f, end, *(sorted(f.parent.glob(f.name + ".partial-*")) if f.parent.exists() else ())], log / "leftovers")


def left_out_run(L, run: Path, code: Path, log: Path, time_bin: str) -> None:
    """Step 2, with the first job's queue line, as the job script starts every run."""
    f, end = of_left_out(L, run)
    if end.exists():
        return
    put_back(L, run, log)
    line, = (x.split("\t") for x in (run / "queues" / "first.tsv").read_text().splitlines() if x.split("\t")[0] == LEFT_OUT)
    marks = run / "log-first"
    write_new(marks / f"{LEFT_OUT}.start", f"{time.time()}\n")
    with open(marks / "tasks" / f"{LEFT_OUT}.log", "w") as fh:
        rc = subprocess.run([time_bin, "-v", "-o", str(marks / "tasks" / f"{LEFT_OUT}.time"), "python3", f"nd-unfolding/{line[3]}", *line[4:]],
                            cwd=code, stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT).returncode
    if rc or not f.exists():
        print("".join((marks / "tasks" / f"{LEFT_OUT}.log").read_text().splitlines(True)[-15:]), file=sys.stderr)
        raise Stays(f"the left-out run {LEFT_OUT} failed (rc={rc})")
    write_new(end, f"{time.time()}\n")
    print(f"[lp] {LEFT_OUT} start={(marks / f'{LEFT_OUT}.start').read_text().strip()} end={end.read_text().strip()}", flush=True)


def time_is_left(L, run: Path, t0: float, limit_h: float) -> None:
    """Step 3: with test D's runs, would the gate let the job start?"""
    known = L.read_json(run / "rates.json")["seconds"]
    queue = [(t.tid, t.kind, known[L.D.rate_of(t.kind)]) for t in L.D.tasks_of("trees")]
    wall = L.L.project(time.time(), t0, queue, L.P.read_log(run / "log-trees"), {k: s for _, k, s in queue}, L.D.LANES)
    print(f"[lp] loop_trees with test D: {wall:.2f} h projected of {limit_h:.2f}", flush=True)
    if not wall <= L.P_FRACTION * limit_h:
        raise Stays("no time is left for test D's runs")


def name_it(L, run: Path) -> None:
    """Step 4."""
    f, _ = of_left_out(L, run)
    sums, old = run / "log-first" / "SHA256SUMS", run / "log-first" / "SHA256SUMS.first"
    row, text = f"{L.sha256_path(f)}  {f.relative_to(run)}\n", sums.read_text()
    if row not in text.splitlines(True):
        if str(f.relative_to(run)) in text or old.exists():
            raise Stays("the first job's list names another file for the left-out run")
        write_new(old, text)
        write_new(sums, text + row)
    print(f"[lp] log-first/SHA256SUMS rows={len(sums.read_text().splitlines())} sha256={L.sha256_path(sums)}", flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for name in ("run-dir", "code", "log"):
        ap.add_argument(f"--{name}", type=Path, required=True)
    for name in ("t0", "limit-h"):
        ap.add_argument(f"--{name}", type=float, required=True)
    ap.add_argument("--time-bin", required=True)
    a = ap.parse_args(argv)
    sys.path.insert(0, str(a.code / "nd-unfolding" / "loop_tests"))
    import lp_probe as L
    run, stopped = a.run_dir, a.run_dir / "prep" / "NO-D"
    try:
        if not stopped.is_file():
            raise Stays("there is no prep/NO-D")
        summaries(L, run, a.log)
        left_out_run(L, run, a.code, a.log, a.time_bin)
        time_is_left(L, run, a.t0, a.limit_h)
        name_it(L, run)
        stopped.rename(stopped.with_name("NO-D.first"))
    except Exception as e:  # noqa: BLE001  whatever it is, the other tests' runs go on
        if not isinstance(e, Stays):
            traceback.print_exc()
        put_back(L, run, a.log)
        print(f"[lp] test D stays stopped: {e}", flush=True)
        return 3
    print("[lp] test D goes on", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
