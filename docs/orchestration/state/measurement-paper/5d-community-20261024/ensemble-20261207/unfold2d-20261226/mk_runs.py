#!/usr/bin/env python3
"""Write runs.tsv, the list of all runs in pT and p-parallel after the central value, or check it.

    python3 -B mk_runs.py --repo <a clone with main> [--check]

Everything comes from the records of version 2's five-variable runs at the commit M: each run's own arguments, its input files with their sha256, and
the 5D weight file against which its events are checked. Only the variables and the folders are new, and the input files that ../inputs2d-20261226 made
again with every event (its records at the commit MADE): each record names the old file's sha256, and that is how a run finds its new one. The last row stands for
all replicas: {B} is the bootstrap, 1 to 2,000, and {J} = {B} + 100 the shift of the coordinates, as in version 2. Columns:
  run, class, first (1: this run goes before the others of its class), writer, variables,
  swap (1: a weight-only variation; its missed events get their own weights, by the map of ../missed-weights-20261226/match), limit and known (not used here),
  shared (JSON: [option, path, sha256] of files that several runs read), own (JSON: [name, path, sha256] of this run's own files),
  released (JSON: [path, sha256] of a 5D weight file with the same events, or {"rows": N} for a file made again), argv (JSON: the writer's other arguments)."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
M = "5ec87d212933c3481ff21914f05becfc4b30d3dc"
MADE = "f8608abbe0d14ca86c335c89772f2eb28e208b9f"
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
G = E + "model-spread-139-20261218/tables/model-spread-139.json"        # the runs with other generators; its two closure tests are left out
T, R = E + "arrays-a-20261210/tables/", E + "arrays-a-run-20261211/class-reports-139-20261222/"
PS = "/pscratch/sd/j/josephrb/"
CENTRAL = [PS + "ensemble-refree-leg-20261211/main/r1/product/ensemble-columns/data_b-_j-.w.npz", "db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5"]
# class: folder of the arguments, folder of the class report, scratch folder of the 5D runs, number of runs, the run that goes first
CLASSES = {"shifted": ("attempts-laterals139", "laterals139", "ensemble-arraysa-laterals139-20261218T142603Z", 10, "lat_BeamAngleX_0_b-_j-"),
           "response": ("attempts-cresp139", None, "ensemble-arraysa-cresp139-20261222T060231Z", 11, "mp1s1_zero_b-_j-"),
           "period": ("attempts-periods139", "periods139-centrals", "ensemble-arraysa-periods139-20261219T061733Z", 3, "5b_PA_b-_j-"),
           "period-replica": ("attempts-periods139", "periods139r-replicas", "ensemble-arraysa-periods139r-20261222T215543Z", 30, "5b_PA_b1001_j-")}

# version 2's replica 1 in all five variables: the program with the paired replicas must give its weights and its cross section again, bit for bit. The
# cross section's sum is that of ``xsec_flat`` in the product 143b99a5a3e4f55f275b1ab0d520f8407e0b69684e726120094793673367a133 (setA139-b1's list)
FIVE_CHECK = ("setA139-b1", "ensemble-arraysa-setA139-20261222T091021Z", "d2185776f452080699c70e2ba0cff5995ef986d0cf763f87a37c89ba3f4807ca")


class Records:
    def __init__(self, repo):
        self.repo = repo

    def git(self, *a):
        return subprocess.run(["git", "-C", self.repo, *a], capture_output=True, check=True, text=True).stdout

    def show(self, path):
        return self.git("show", f"{M}:{path}")

    def made(self):
        """What ../inputs2d-20261226 made: {sha256 of the old event file: (sha256 of its old background file, new event file, new background file, events)}, and
        {name: file} of the detector weights; a file is [path, sha256]. The job's own records and the list of products must name the same sums."""
        there = E + "inputs2d-20261226/"
        lines = [x.split("\t") for x in self.git("show", f"{MADE}:{there}products.tsv").splitlines()]
        files = {Path(p).name: [p, s] for p, _, s in lines[1:]}
        events, detector = {}, {}
        for text in re.findall(r"^== FILE out/\S+\.done$\n(.*?)^== END", self.git("show", f"{MADE}:{there}receipts/fetch-20261227T135552Z/s.out.txt"), re.M | re.S):
            r = json.loads(text)
            if r["kind"] == "weights" or r.get("central"):                          # checks: nothing in them is an input
                continue
            if any(files[n][1] != s for n, s in r["files"].items()):
                raise SystemExit(f"a record and products.tsv differ: {sorted(r['files'])}")
            if r["kind"] == "detector":
                detector.update({n: files[n] for n in r["files"]})
                continue
            bkg, = [n for n in r["files"] if n.endswith("_bkg.npz")]
            npz, = [n for n in r["files"] if n != bkg]
            if bkg != npz.replace(".npz", "_bkg.npz") or r["old_npz_sha256"] in events:
                raise SystemExit(f"not one record per event file: {npz} {bkg}")
            events[r["old_npz_sha256"]] = (r["old_bkg_sha256"], files[npz], files[bkg], r["simulated"])
        return events, detector

    def argvs(self, folder):
        names = [n for n in self.git("ls-tree", "-r", "--name-only", M, T + folder + "/").split() if n.endswith("/argv.json")]
        return {n.split("/")[-2]: json.loads(self.show(n)) for n in names}

    def columns(self, report, root):
        """{run: [path of its 5D weight file, sha256]}, from the class report; for the response, which has none, from the receipt of its fetch."""
        if report is None:
            log = self.show(E + "arrays-a-run-20261211/fetch-20261222T065228Z/s.out.txt")
            return {m[3]: [m[2], m[1]] for m in re.finditer(rf"^([0-9a-f]{{64}})  (?=({PS}{root}/main/\S+/ensemble-columns/(\S+)\.w\.npz)$)", log, re.M)}
        lines = self.show(R + report + "/class-manifest.tsv").splitlines()
        head = lines[1].split("\t")
        rows = [dict(zip(head, x.split("\t"), strict=True)) for x in lines[2:]]
        return {r["member"][:-len(".npz")]: [f"{PS}{root}/{r['column']}", r["column_sha256"]] for r in rows}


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


def generators(rec):
    """The rows whose prior is another generator. Tune v1 is the simulation's own prior, weight 1 for every event: it must give the central value."""
    for x in json.loads(rec.show(G))["attempts"]:
        cmd = x["cmd"]
        argv, name = cmd[cmd.index("--") + 1:], x["attempt"].removeprefix("ms139_")
        if "--closure" in argv:
            continue
        argv, (ratio, ratio_sha, out) = take(argv, "--ratio", "--expect-ratio-sha256", "--out")
        if out != f"{{OUT}}/L-5D-PV_e_{name}.npz" or Path(ratio).name != f"{name}.json":
            raise SystemExit(f"{name}: {out} {ratio}")
        yield row(x["attempt"], "generator", name == "tune_v1", "pvl_unfold", [*argv, "--out", "$OUT/product"], CENTRAL, more=[["--ratio", ratio, ratio_sha]])


def row(run, kind, first, writer, argv, released, own=(), more=(), made=None, variables="pt,pz", known=(False, None)):
    rest, (npz, bkg, npz_sha, bkg_sha, out) = take(argv, "--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256", "--out")
    if out != "$OUT/product" or [x for x in rest if "/" in x or "$" in x]:
        raise SystemExit(f"{run}: another output folder, or a path that isn't listed: {out} {rest}")
    if kind in CLASSES:                                                             # the file made again with every event, found by the old one's sha256
        old_bkg, (npz, npz_sha), (bkg, new_bkg_sha), n = made[npz_sha]
        if old_bkg != bkg_sha:
            raise SystemExit(f"{run}: its background file isn't the one that was made again")
        bkg_sha, released = new_bkg_sha, {"rows": n}
    return [run, kind, str(int(first)), writer, variables, str(int(kind == "weight")), "null", json.dumps(dict(zip(("weights", "xsec"), known))), json.dumps([["--npz", npz, npz_sha], ["--bkg", bkg, bkg_sha], *more]), json.dumps(list(own)), json.dumps(released), json.dumps(rest)]


def table(repo):
    rec, rows = Records(repo), []
    events, detectors = rec.made()
    sums = {x["name"]: x["sha256"] for x in json.loads(rec.show(E + "inputs-139-20261211/inputs-139.json"))["inputs"]}
    for run, argv in sorted(rec.argvs("attempts-139").items()):
        if run.startswith("anchor-"):
            continue
        detector = "--weights-dir" in argv
        rest, (bank, flux) = take(argv, "--bank", "--flux-universe-file")
        folder = bank
        if detector:
            rest, (folder,) = take(rest, "--weights-dir")
        tag, base = run.removeprefix("S1_"), Path(folder).name
        if rest[-2:] != ["--universes", ":".join(tag.rsplit("_", 1))]:
            raise SystemExit(f"{run}: {rest[-2:]}")
        own = [[f"{tag}_{k}.npy", f"{folder}/{tag}_{k}.npy", sums[f"{base}/{tag}_{k}.npy"]] for k in ("wt", "wr", "denom_nd" if detector else "tdw", "bkgw")]
        if detector:                                                                # with these events' own weights; the other two files stay
            own[:2] = [[n, *detectors.pop(n)] for n, _, _ in own[:2]]
        fname, = [n for n in sums if n.endswith("/" + Path(flux).name)]
        more = [["--bank", bank + "/cv.npz", sums["bank_v2/cv.npz"]], ["--flux-universe-file", flux, sums[fname]]]
        kind = "detector-weight" if detector else "weight"
        rows.append(row(run, kind, run in ("S1_Flux_0", "S1_GEANT_Neutron_0"), "s5p_universe", rest, CENTRAL, own, more))
    if len(rows) != 175:
        raise SystemExit(f"{len(rows)} weight variations, not 175")
    for kind, (folder, report, root, count, first) in CLASSES.items():
        argvs, cols = rec.argvs(folder), rec.columns(report, root)
        runs = sorted(r for r in argvs if r in cols)
        if len(runs) != count or set(cols) - set(runs):
            raise SystemExit(f"{kind}: {len(runs)} runs with arguments and weights, {len(cols)} weight files, not {count}")
        rows += [row(r, kind, r == first, "s5p_numerics", argvs[r], cols[r], made=events) for r in runs]
    used = {x[1] for r in rows if r[1] in CLASSES for x in json.loads(r[8])}
    if detectors or used != {f[0] for x in events.values() for f in x[1:3]}:
        raise SystemExit(f"files made again that no run reads: {sorted(detectors)}, or {len(used)} of {2 * len(events)} event files")
    others = list(generators(rec))
    if sorted(r[0] for r in others) != [f"ms139_{x}" for x in ("genie_mec", "gibuu", "nuwro", "tune_v1")]:
        raise SystemExit(f"other generators: {[r[0] for r in others]}")
    rows += others
    template = json.loads(rec.show(T + "setA-139-argv-template.json"))
    report, root, xsec = FIVE_CHECK                                                  # the first row, so that it starts at once
    rows.insert(0, row("five_b1_j101", "five-check", True, "s5p_numerics", [x.replace("{PAIR}", "1:101") for x in template], rec.columns(report, root)["data_b1_j101"],
                       variables="pt,pz,eavail,q3,W", known=(True, xsec)))
    rows.append(row("data_b{B}_j{J}", "replica", True, "s5p_numerics", [x.replace("{PAIR}", "{B}:{J}") for x in template], CENTRAL))
    if len({r[0] for r in rows}) != len(rows) or sum(r[2] == "1" for r in rows) != 9:
        raise SystemExit("a run is there twice, or a class has no first run")
    return "run\tclass\tfirst\twriter\tvariables\tswap\tlimit\tknown\tshared\town\treleased\targv\n" + "".join("\t".join(r) + "\n" for r in rows)


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--repo" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_runs.py --repo <clone> [--check]")
    p, text = HERE / "runs.tsv", table(argv[1])
    same = p.is_file() and p.read_text() == text
    if not argv[2:]:
        p.write_text(text)
    print("wrote" if not argv[2:] else "OK" if same else "DIFFERS", p.name, text.count("\n") - 1, "runs", hashlib.sha256(text.encode()).hexdigest())
    return int(bool(argv[2:]) and not same)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
