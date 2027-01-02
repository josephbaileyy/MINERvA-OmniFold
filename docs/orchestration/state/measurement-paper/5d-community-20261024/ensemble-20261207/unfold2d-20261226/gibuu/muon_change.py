#!/usr/bin/env python3
"""The covariance in the 205 muon bins with GiBUU's corrected starting shape, and how much every error bar changes.

    python3 -I -B muon_change.py --tsv part-0.tsv --tar part-0.tar --expect-tar-sha256 SHA --covariance cov2d.npz --out NEW_FOLDER

Order, and a stop at the first failure:
  1 cov2d.npz is the covariance of 1 January 2027, by sha256; the archive is the fetched one, by sha256, and holds the files of the four runs and nothing else
  2 BOTH runs with the old ratio, five variables and two, have the cross sections on record, and the two-variable one the weights on record. Until then nothing of a corrected run is opened
  3 the old two-variable run gives the GiBUU shift inside that covariance again, bit for bit; the sum of the three shifts is its starting-shape part
  4 both corrected runs passed, with exactly the arguments, inputs and variables of runs-gibuu.tsv, and differ from the old ones in nothing but the ratio file
  5 error_change.py for the 205 bins and for their sums over p-parallel, over pT and over all, each with and without the scaling of the event covariance. The new covariance of the 205 bins
    is made a second time from its parts
Everything is in cm^2 per nucleon per bin, as in cov2d.npz. It prints checks and sha256, no result; the folder stays on our machine until the director opens it."""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "covariance")]
import cov_2d as cv  # noqa: E402
import error_change as ec  # noqa: E402
from error_change import refuse, sha  # noqa: E402

COV = "ed453afd8f73f60103114e8cb296db9898dbb15027003e8287da107a1fcd1f2e"
OLD_RATIO = "99b3c379485d8034bfacefc83529abbe7772925f58c3e7728b43b7ae11ff860a"
FIVE, TWO = "five_ms139_gibuu", "ms139_gibuu"
XSEC = {FIVE: "4513e4bfc1432c0b0f22231dded0dad8aedd7b4e34637d8d7fbde3af8425b58d", TWO: "b40a4effdfac054123a71b7619d3a8c17d3b798990b017d6b62b1b048bf51eaf"}
WEIGHTS = {TWO: "f859de6c8e758e6604ee34b7725eae48be423849164532702ecdc60f22094de4"}
RUNS = (FIVE, FIVE + "_corrected", TWO, TWO + "_corrected")
KINDS = ("with", "without")
GIBUU = cv.GENERATORS.index("gibuu")


def listed() -> dict:
    """The four runs of runs-gibuu.tsv. A corrected run may differ from its old one in the ratio file, its name, its place in the order and the result on record, and in nothing else."""
    lines = list(csv.DictReader(io.StringIO((HERE / "runs-gibuu.tsv").read_text()), delimiter="\t", quoting=csv.QUOTE_NONE))
    want = {r["run"]: r for r in lines}
    if [r["run"] for r in lines] != list(RUNS):
        refuse("runs-gibuu.tsv doesn't list exactly the four runs")
    for k in (FIVE, TWO):
        a, b = want[k], want[k + "_corrected"]
        if any(a[c] != b[c] for c in a if c not in ("run", "first", "known", "shared")) or inputs_of(a)[1] != inputs_of(b)[1]:
            refuse(f"runs-gibuu.tsv: {k} and its corrected run differ in more than the ratio file")
    return want


def inputs_of(row: dict) -> tuple[str, list]:
    """(sha256 of the ratio file, the other inputs)."""
    files = json.loads(row["shared"])
    ratio, = (h for flag, _, h in files if flag == "--ratio")
    return ratio, [f for f in files if f[0] != "--ratio"]


def arguments(row: dict, base: str) -> list[str]:
    """Everything fv_batch.py gives the writer for this run, in its order; base: the node's folder for the job."""
    given = {flag: (path, h) for flag, path, h in json.loads(row["shared"])}
    if sorted(given) != ["--bkg", "--npz", "--ratio"]:
        refuse(f"runs-gibuu.tsv: {row['run']} has other inputs")
    out = json.loads(row["argv"])
    for flag in ("--npz", "--bkg", "--ratio"):
        path, h = given[flag]
        out += [flag, f"{base}/{h}/{path.rsplit('/', 1)[1]}", f"--expect-{flag[2:]}-sha256", h]
    return [*out, "--out", f"{base}/work/{row['run']}/product/{row['run']}.npz"]


def members(t: tarfile.TarFile) -> None:
    """The archive holds the files of the four runs, each once, and nothing else."""
    want = []
    for k in RUNS:
        want += [k, f"{k}/log.txt", f"{k}/product", f"{k}/product/{k}.npz", f"{k}/record.json", *(f"{k}/record.{x}.npz" for x in (("added", "union") if k.startswith(FIVE) else ("side",)))]
    if sorted(m.name for m in t.getmembers()) != sorted(want):
        refuse("the archive's list of files isn't the four runs'")


def record(t: tarfile.TarFile, rows: dict, want: dict, name: str) -> dict:
    """The record of a run that passed, with the arguments and the input files, by sha256, of runs-gibuu.tsv."""
    rec = cv.strict_json(t.extractfile(f"{name}/record.json").read(), f"{name}'s record")
    cv.check_run(name, rec, rows[name], want[name], None)
    said = rec["writer_argv"]
    base = said[-1].split("/work/")[0]
    if not base.startswith("/dev/shm/") or said != arguments(want[name], base) or rec["variables"] != want[name]["variables"].split(","):
        refuse(f"{name}: the record's arguments or variables aren't exactly the ones of runs-gibuu.tsv")
    return rec


def labels_205() -> list[str]:
    i, k = np.divmod(cv.KEEP, cv.PZ.size - 1)
    return [f"pT {cv.PT[a]:g}-{cv.PT[a + 1]:g}, p_par {cv.PZ[b]:g}-{cv.PZ[b + 1]:g} GeV/c" for a, b in zip(i, k)]


def labels_of(view: str) -> list[str]:
    e = {"P-pT": cv.PT, "P-pz": cv.PZ}.get(view)
    return ["all 205 bins"] if e is None else [f"{'pT' if view == 'P-pT' else 'p_par'} {a:g}-{b:g} GeV/c" for a, b in zip(e, e[1:])]


def main() -> int:
    p = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    for a in ("--tsv", "--tar", "--expect-tar-sha256", "--covariance", "--out"):
        p.add_argument(a, required=True)
    a = p.parse_args()
    if Path(a.out).exists():
        refuse("the output folder exists")
    raw = Path(a.covariance).read_bytes()
    if sha(raw) != COV:
        refuse("check 1: the covariance is another file")
    c = cv.arrays(raw)
    f, S = c["f"], c["S_generators"]
    print("check 1: the covariance is the one of 1 January 2027")

    lines = list(csv.DictReader(io.StringIO(Path(a.tsv).read_text()), delimiter="\t"))
    rows = {r["run"]: r for r in lines}
    if len(lines) != 4 or set(rows) != set(RUNS):
        refuse("the table doesn't hold exactly the four runs")
    want = listed()
    ratio = {k: inputs_of(want[k])[0] for k in RUNS}
    if {ratio[FIVE], ratio[TWO]} != {OLD_RATIO} or len(set(ratio.values())) != 2 or ratio[FIVE + "_corrected"] != ratio[TWO + "_corrected"]:
        refuse("runs-gibuu.tsv: not one old and one corrected ratio file")
    raw = Path(a.tar).read_bytes()
    if sha(raw) != a.expect_tar_sha256:
        refuse("the archive is another file")
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
        members(t)
        old = {k: record(t, rows, want, k) for k in (FIVE, TWO)}
        for k, r in old.items():
            if r["xsec_sha256"] != XSEC[k] or r["w_sha256"] != WEIGHTS.get(k, r["w_sha256"]):
                refuse(f"check 2: {k} doesn't give the result on record again. Nothing of the corrected runs was opened")
        print("check 2: both runs with the old ratio give the cross sections on record again, bit for bit")
        x_old = cv.bins(cv.side_of(t.extractfile(f"{TWO}/record.side.npz").read(), old[TWO], TWO))
        if not np.array_equal(x_old / f - 1.0, S[GIBUU]):
            refuse("check 3: the old run doesn't give the shift inside the covariance. Nothing of the corrected runs was opened")
        ff = np.outer(f, f)
        C_model = cv.va.mirrored(S.T @ S)
        if not np.array_equal(C_model * ff, c["part/choice of generator"]):
            refuse("check 3: the three shifts don't give the starting-shape part")
        print("check 3: the old run's shift is the one inside the covariance, bit for bit")
        name = TWO + "_corrected"
        new = {k: record(t, rows, want, k) for k in (FIVE + "_corrected", name)}
        x_new = cv.bins(cv.side_of(t.extractfile(f"{name}/record.side.npz").read(), new[name], name))
    print("check 4: both corrected runs passed and differ from the old ones in the ratio file alone; its sha256", ratio[name])

    s, d = x_old - f, x_new - x_old
    cases = {}
    for kind in KINDS:
        cases[f"M205/{kind}"] = (c[f"V_{kind}"], s, d, labels_205())
        for v, M in cv.views().items():
            cases[f"{v}/{kind}"] = (c[f"{v}/V_{kind}"], M @ s, M @ d, labels_of(v))
    S2 = S.copy()
    S2[GIBUU] = x_new / f - 1.0
    worst = 0.0
    for kind in KINDS:
        V = c[f"V_{kind}"]
        other = V + (cv.va.mirrored(S2.T @ S2) - C_model) * ff
        bar = np.sqrt(np.diag(V))
        worst = max(worst, float(np.abs((ec.new_covariance(V, s, d) - other) / np.outer(bar, bar)).max()))
    if not worst <= 1e-10:
        refuse(f"check 5: the two ways to the new covariance differ by {worst:.1e}")
    print("check 5: the new covariance is the same by both ways")
    ec.write(cases, Path(a.out), {"unit": "cm^2 per nucleon per bin", "covariance_sha256": COV, "archive_sha256": a.expect_tar_sha256, "old_ratio_sha256": OLD_RATIO,
                                  "corrected_ratio_sha256": ratio[name], "status": "PRELIMINARY"})
    print("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
