#!/usr/bin/env python3
"""Do IBU's runs and OmniFold's use the same events? From the records alone, before anybody forms a difference.

    ibu2_pairs.py --ibu INPUTS SHA --omnifold INPUTS SHA --replicas N

Both files are the inputs of covariance/cov_2d.py (cov2d-inputs/1). For the replicas 1 to N: the same numbers for every data, background and simulated event (their sha256),
the same seeds and the same rows in use. For every variation of the list: the same event file, the same number of simulated events, the same weight files and the same
generator file. Every run on both sides must have passed its own checks. In IBU, the eleven response files must give one result, bit for bit, and Tune v1 must give the central
value. It opens the records only, prints no value of a result, and exits 0 only if everything agrees."""
import argparse
import csv
import io
import json
import re
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/covariance"))
import cov_2d as c  # noqa: E402

RESPONSE = 11
TUNE, CENTRAL = "ms139_tune_v1", "central"


def records(d, base):
    """{run: its record} of every archive of an inputs file, and the variations of its list."""
    listed = list(csv.DictReader(io.StringIO(c.pinned_bytes(d["runs"], base, "runs.tsv").decode()), delimiter="\t"))
    want, got = {r["run"] for r in listed if r["class"] in c.USED}, {}
    for part in d["parts"]:
        with tarfile.open(fileobj=io.BytesIO(c.pinned_bytes(part["tar"], base, "an archive"))) as t:
            for m in t.getmembers():
                run, _, file = m.name.partition("/")
                if file != "record.json" or not (run in want or run == CENTRAL or re.fullmatch(r"data_b\d+_j\d+", run)):
                    continue
                if run in got:
                    c.refuse(f"{run} is there twice")
                got[run] = c.strict_json(t.extractfile(m).read(), run)
    return got, want


def drawn(rec):
    """What a replica drew, without the words about the rounding."""
    return {k: rec["replica"][k] for k in ("paired_with_five_variables", "replica", "seeds", "rows", "numbers_sha256")}


def event_file(rec):
    a = rec["writer_argv"]
    files = [[a[i + 1] for i, x in enumerate(a) if x == f"--expect-{f}-sha256"] for f in ("npz", "bkg", "ratio")]
    return files, rec["n_rows"], rec.get("bank_weight_sha256")


def compare(ibu, omnifold, want, n):
    """The names of the runs that differ, by the kind of difference."""
    replicas = [f"data_b{b}_j{100 + b}" for b in range(1, n + 1)]
    bad = {"missing": [r for r in [*sorted(want), *replicas] if r not in ibu or r not in omnifold]}
    there = [r for r in [*sorted(want), *replicas] if r not in bad["missing"]]
    bad["other events or weights"] = [r for r in there if event_file(ibu[r]) != event_file(omnifold[r])]
    bad["other numbers"] = [r for r in replicas if r in there and (drawn(ibu[r]) != drawn(omnifold[r]) or drawn(ibu[r])["paired_with_five_variables"] is not True)]
    bad["runs that failed"] = [r for r in there if any(side[r].get("verdict") != "PASS" for side in (ibu, omnifold))]
    if CENTRAL not in ibu or TUNE not in ibu or ibu[CENTRAL].get("verdict") != "PASS" or ibu[TUNE]["xsec_sha256"] != ibu[CENTRAL]["xsec_sha256"]:
        bad["Tune v1 isn't the central value"] = [TUNE]
    response = [r for r in want if r.startswith("mp1s1_")]
    if len(response) != RESPONSE or len({ibu[r]["xsec_sha256"] for r in response if r in ibu}) != 1:
        bad["response runs that differ"] = sorted(response)
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--ibu", nargs=2, required=True, metavar=("INPUTS", "SHA"))
    ap.add_argument("--omnifold", nargs=2, required=True, metavar=("INPUTS", "SHA"))
    ap.add_argument("--replicas", type=int, required=True)
    a = ap.parse_args(argv)
    sides = []
    for path, digest in (a.ibu, a.omnifold):
        p = Path(path).resolve()
        sides.append(records(c.strict_json(c.pinned_bytes({"path": p.name, "sha256": digest}, p.parent, "an inputs file"), "an inputs file"), p.parent))
    (ibu, want), (omnifold, other) = sides
    bad = compare(ibu, omnifold, want | other, a.replicas)
    print(json.dumps({"variations": len(want | other), "replicas": a.replicas, "bad": {k: v[:10] for k, v in bad.items()}, "how many": {k: len(v) for k, v in bad.items()}}, indent=1))
    ok = not any(bad.values())
    print("THE SAME EVENTS" if ok else "NOT THE SAME")
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
