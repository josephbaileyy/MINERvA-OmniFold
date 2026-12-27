#!/usr/bin/env python3
"""Write runs.tsv, the list of the 180 five-variable runs for version 2's new covariance, or check it.

    python3 -I -B mk_runs.py [--check]

Everything comes from version 2's own records in this folder's neighbours: each run's arguments, its input files with their sha256, and the weight files
of the controls. The classes (RULES.md, sections 2 and 3):
  own-weights     the 167 weight-only variations; every missed event gets the variation's own truth weight (swap 1), and |c - 1| may be at most 1e-3
  old-weights     Flux 0 as version 2 made it; event weights and cross section must be version 2's, bit for bit
  detector        the 8 detector variations; the same
  starting-shape  Tune v1, GENIE with MEC, NuWro and GiBUU as starting shapes; the cross section must be version 2's, bit for bit (known.tsv)
Column first: 1 for the eight runs of the trial. The other columns are explained in nd-unfolding/few_vars/fv_batch.py, which reads the list."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parents[1]
PS = "/pscratch/sd/j/josephrb/"
UNIVERSES = PS + "ensemble-arraysa-universes139-20261221T031354Z/"
CENTRAL = [PS + "ensemble-refree-leg-20261211/main/r1/product/ensemble-columns/data_b-_j-.w.npz", "db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5"]
FIVE = "pt,pz,eavail,q3,W"
LIMIT = 1e-3
TRIAL = {"ms139_tune_v1", "ms139_genie_mec", "ms139_nuwro", "ms139_gibuu", "old_S1_Flux_0", "S1_Flux_0", "S1_GEANT_Neutron_0", "S1_MaRES_0"}
DETECTOR = ("GEANT_Neutron", "GEANT_Pion", "GEANT_Proton", "MinosEfficiency")


def take(argv, *names):
    """Removes the options from a copy of argv and returns it with their values."""
    argv, got = list(argv), []
    for n in names:
        if argv.count(n) != 1:
            raise SystemExit(f"{n} is there {argv.count(n)} times: {argv}")
        i = argv.index(n)
        got.append(argv[i + 1])
        del argv[i:i + 2]
    return argv, got


def tsv(path, skip=0):
    head, *lines = path.read_text().splitlines()[skip:]
    return [dict(zip(head.split("\t"), x.split("\t"), strict=True)) for x in lines]


def row(run, kind, writer, argv, released, swap=0, limit=None, weights=False, xsec=None, own=(), more=()):
    rest, (npz, bkg, npz_sha, bkg_sha) = take(argv, "--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256")
    if [x for x in rest if "/" in x or "$" in x or "{" in x]:
        raise SystemExit(f"{run}: a path that isn't listed: {rest}")
    values = swap, limit, {"weights": weights, "xsec": xsec}, [["--npz", npz, npz_sha], ["--bkg", bkg, bkg_sha], *more], list(own), released, rest
    return [run, kind, str(int(run in TRIAL)), writer, FIVE, *map(json.dumps, values)]


def table():
    known = {x["run"]: x["xsec_sha256"] for x in tsv(HERE / "known.tsv")}
    sums = {x["name"]: x["sha256"] for x in json.loads((ENS / "inputs-139-20261211/inputs-139.json").read_text())["inputs"]}
    columns = {x["member"].removesuffix(".npz"): [UNIVERSES + x["column"], x["column_sha256"]] for x in tsv(ENS / "arrays-a-run-20261211/class-reports-139-20261222/universes139/class-manifest.tsv", 1)}
    shapes, new, old, detector = [], [], [], []
    for x in json.loads((ENS / "model-spread-139-20261218/tables/model-spread-139.json").read_text())["attempts"]:
        cmd, run = x["cmd"], x["attempt"]
        argv, name = cmd[cmd.index("--") + 1:], run.removeprefix("ms139_")
        if "--closure" in argv:
            continue
        argv, (ratio, ratio_sha, out) = take(argv, "--ratio", "--expect-ratio-sha256", "--out")
        if out != f"{{OUT}}/L-5D-PV_e_{name}.npz" or Path(ratio).name != f"{name}.json":
            raise SystemExit(f"{run}: {out} {ratio}")
        shapes.append(row(run, "starting-shape", "pvl_unfold", argv, CENTRAL, xsec=known[run], more=[["--ratio", ratio, ratio_sha]]))
    for run in sorted(columns):
        argv, tag = json.loads((ENS / f"arrays-a-20261210/tables/attempts-139/{run}/argv.json").read_text()), run.removeprefix("S1_")
        rest, (bank, flux, out) = take(argv, "--bank", "--flux-universe-file", "--out")
        folder, is_detector = bank, tag.rsplit("_", 1)[0] in DETECTOR
        if is_detector != ("--weights-dir" in rest):
            raise SystemExit(f"{run}: a detector variation has a folder of its own for its weights, and no other has")
        if is_detector:
            rest, (folder,) = take(rest, "--weights-dir")
        if out != "$OUT/product" or rest[-2:] != ["--universes", ":".join(tag.rsplit("_", 1))]:
            raise SystemExit(f"{run}: {out} {rest[-2:]}")
        own = [[f"{tag}_{k}.npy", f"{folder}/{tag}_{k}.npy", sums[f"{Path(folder).name}/{tag}_{k}.npy"]] for k in ("wt", "wr", "denom_nd" if is_detector else "tdw", "bkgw")]
        fname, = [n for n in sums if n.endswith("/" + Path(flux).name)]
        files = {"own": own, "more": [["--bank", bank + "/cv.npz", sums["bank_v2/cv.npz"]], ["--flux-universe-file", flux, sums[fname]]]}
        if is_detector:
            detector.append(row(run, "detector", "s5p_universe", rest, columns[run], weights=True, xsec=known[run], **files))
            continue
        new.append(row(run, "own-weights", "s5p_universe", rest, CENTRAL, swap=1, limit=LIMIT, **files))
        if run in known:
            old.append(row("old_" + run, "old-weights", "s5p_universe", rest, columns[run], weights=True, xsec=known[run], **files))
    rows = [*shapes, *old, *detector, *new]
    if [len(x) for x in (shapes, old, detector, new)] != [4, 1, 8, 167] or sum(r[2] == "1" for r in rows) != len(TRIAL) or len({r[0] for r in rows}) != 180:
        raise SystemExit("not the 180 runs")
    head = ["run", "class", "first", "writer", "variables", "swap", "limit", "known", "shared", "own", "released", "argv"]
    return "".join("\t".join(r) + "\n" for r in [head, *rows])


def main(argv):
    if argv not in ([], ["--check"]):
        raise SystemExit("usage: mk_runs.py [--check]")
    p, text = HERE / "runs.tsv", table()
    same = p.is_file() and p.read_text() == text
    if not argv:
        p.write_text(text)
    print("wrote" if not argv else "OK" if same else "DIFFERS", p.name, text.count("\n") - 1, "runs", hashlib.sha256(text.encode()).hexdigest())
    return int(bool(argv) and not same)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
