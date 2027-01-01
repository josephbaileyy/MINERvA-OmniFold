#!/usr/bin/env python3
"""From IBU's fetched 2D runs to the files that the bound programs read. It calculates nothing of its own and prints no value.

    ibu2_files.py inputs  --omnifold INPUTS SHA --plan PLAN.md SHA --step FOLDER [--step FOLDER ...] --out NEW_FOLDER
    ibu2_files.py vectors --omnifold INPUTS SHA --omnifold-cov NPZ SHA --ibu INPUTS SHA --ibu-cov NPZ SHA --replicas N --out NEW_FOLDER

``inputs`` writes inputs.json (cov2d-inputs/1), with which covariance/cov_2d.py makes IBU's covariance. It is OmniFold's inputs file with three changes: IBU's tables and archives
(every part-*.tsv and .tar that unpack_ibu2d.py wrote into the FOLDERs), IBU's central value (taken out of the one archive that holds it), and no scale factors, as the plan says. Everything
else is OmniFold's to the byte: the list of runs, the flux constraint, X01, the run periods with their truths, and the noise study.

``vectors`` writes A.npz (OmniFold) and B.npz (IBU), each run's own cross section in the 205 bins, which rule205/diff205.py compares as --first and --second with
``--use second``, the use that the bound rule has for these two results (their names in the files are its own: "muon only", "binned IBU"). Both sides are read by
vectors205/vectors_205.py's ``two``, with all checks of cov_2d.py. The *-cov files are the cov2d.npz of each side: the central value must be the same, the covariance without scale factors
must come out again from the vectors, and both covariances go into the files. Both folders are closed (mode 700)."""
import argparse
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/vectors205")]
import vectors_205 as v  # noqa: E402

c, refuse = v.c, v.refuse
SAME = 1e-12                                                        # relative: a matrix product rounds differently with another number of threads


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, digest, what):
    p = Path(path).resolve()
    return p, c.pinned_bytes({"path": str(p), "sha256": digest}, Path("/"), what)


def pin(path, raw=None):
    p = Path(path).resolve()
    return {"path": str(p), "sha256": sha(p.read_bytes() if raw is None else raw)}


def absolute(d, base):
    """The same pins, readable from any folder."""
    if isinstance(d, dict) and set(d) == {"path", "sha256"}:
        return {"path": str((base / d["path"]).resolve()), "sha256": d["sha256"]}
    return {k: absolute(x, base) for k, x in d.items()} if isinstance(d, dict) else d


def write(folder, files):
    """A new closed folder with these files, and their sums."""
    folder.mkdir(mode=0o700)
    for name, raw in files.items():
        with open(folder / name, "xb") as f:
            f.write(raw)
        print(sha(raw), folder / name)


def inputs(a):
    path, raw = pinned(*a.omnifold, "OmniFold's inputs file")
    d = absolute(c.strict_json(raw, "OmniFold's inputs file"), path.parent)
    v.pj.exact_keys(d, c.KEYS, "OmniFold's inputs file")
    plan, _ = pinned(*a.plan, "the plan")
    parts, central, out = [], [], a.out.resolve()
    for folder in a.step:
        tables = sorted(folder.glob("part-*.tsv"))
        if not tables or {t.stem for t in tables} != {t.stem for t in folder.glob("part-*.tar")}:
            refuse(f"{folder} doesn't hold an archive for each table")
        for t in tables:
            parts.append({"tsv": pin(t), "tar": pin(t.with_suffix(".tar"))})
            with tarfile.open(t.with_suffix(".tar")) as tar:
                if "central/record.json" in tar.getnames():
                    central.append({f: tar.extractfile(f"central/{f}").read() for f in ("record.json", "record.side.npz")})
    if len(central) != 1:
        refuse(f"the central value is there {len(central)} times")
    d |= {"parts": parts, "central": {"record": pin(out / "record.json", central[0]["record.json"]), "side": pin(out / "record.side.npz", central[0]["record.side.npz"])},
          "scale": {"rule": {"path": str(plan), "sha256": a.plan[1]}, "kind": "none", "matrix": None}}
    write(a.out, {**central[0], "inputs.json": (json.dumps(d, indent=1) + "\n").encode()})
    print(f"{len(parts)} archives")
    return 0


def side(inputs_, cov, name):
    """One result's vectors with its two covariances."""
    path, raw = pinned(*inputs_, f"{name}'s inputs file")
    d = c.strict_json(raw, f"{name}'s inputs file")
    x, said = v.two(d, path.parent)
    _, raw = pinned(*cov, f"{name}'s covariance")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        f, bins, both = z["f"], z["bins"], {k: z[k] for k in ("V_without", "V_with")}
    if not np.array_equal(bins, x["cells"]) or f.shape != x["central"].shape:
        refuse(f"{name}'s covariance has other bins")
    off = float(np.max(np.abs(f / x["central"] - 1)))
    if not off <= SAME:                                             # a large difference isn't named: with exchanged files it would be the result
        refuse(f"{name}'s covariance belongs to another central value, off by {f'{off:.1e}' if off < 1e-6 else 'more than 1e-6'}")
    off = v.pj.scaled_max(v.covariance(x), both["V_without"], both["V_without"])
    if not off <= v.TOL:
        refuse(f"{name}'s covariance doesn't come out again from its vectors: {off:.1e}")
    if "periods" not in x:
        refuse(f"{name} has no run periods")
    return x | both, {**said, "covariance_max_over_sigma": off}, "REAL" if d["status"] == "REAL" else "MADE UP"


def vectors(a):
    sums = {k: getattr(a, k)[1] for k in ("omnifold", "omnifold_cov", "ibu", "ibu_cov")}
    if len(set(sums.values())) != 4:
        refuse("the same file is given twice")
    A, said_a, status = side(a.omnifold, a.omnifold_cov, "OmniFold")
    B, said_b, other = side(a.ibu, a.ibu_cov, "IBU")
    v.together(A, B, a.replicas)
    if status != other:
        refuse("one side is REAL and the other isn't")
    if not np.array_equal(B["V_with"], B["V_without"]):
        refuse("IBU's covariance has scale factors")
    files = {f: v.npz(x | {"meta": np.array(json.dumps({"schema": "vectors-205/1", "result": what, "status": status, "rule": v.RULE, "inputs_sha256": sums}))})
             for f, x, what in (("A.npz", A, "muon only"), ("B.npz", B, "binned IBU"))}
    doc = {"schema": "ibu2-vectors/1", "status": status, "rule": v.RULE, "inputs_sha256": sums, "replicas": a.replicas, "A": said_a, "B": said_b,
           "code_sha256": {Path(m).name: sha(Path(m).read_bytes()) for m in (__file__, v.__file__, c.__file__)}, "files_sha256": {k: sha(x) for k, x in files.items()}}
    write(a.out, {**files, "vectors.json": v.pj.dump(v.pj.finite(doc))})
    print(f"pass: {len(v.NAMES)} runs and {a.replicas} replicas on both sides, run periods on both sides")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i, w = (sub.add_parser(x, allow_abbrev=False) for x in ("inputs", "vectors"))
    for p, names in ((i, ("--omnifold", "--plan")), (w, ("--omnifold", "--omnifold-cov", "--ibu", "--ibu-cov"))):
        for n in names:
            p.add_argument(n, nargs=2, required=True, metavar=("FILE", "SHA"))
        p.add_argument("--out", type=Path, required=True)
    i.add_argument("--step", type=Path, action="append", required=True)
    w.add_argument("--replicas", type=int, required=True)
    a = ap.parse_args(argv)
    return (inputs if a.cmd == "inputs" else vectors)(a)


if __name__ == "__main__":
    sys.exit(main())
