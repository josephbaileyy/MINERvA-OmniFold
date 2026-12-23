#!/usr/bin/env python3
"""Put what one step of version 2's chains wrote into its place, so that the next step finds it. Copies only; computes nothing.

    v2_place.py run STEP DIR --scratch SCRATCH [--block cpl_block.npz SHA256 --result R.npz SHA256]     DIR is the step's own output directory
    v2_place.py file NAME PATH SHA256 --scratch SCRATCH                           a file that another program made
    v2_place.py folder NAME PATH SHA256 --scratch SCRATCH                         a folder; SHA256 is that of the file in it that lists the rest
    v2_place.py committed                                                         is everything in version 2's folder committed?

It works only in the clone of a closed folder (v2_closed.py), so that no output can be pushed or fetched before the director's V2-OPEN line.

The places are RUNS, FILES and FOLDERS below, in version 2's folder in this repository or, for "$P/...", under SCRATCH. A run's directory is one of
the closed folder's runs and must hold the driver's PROFILE.json of that step, ended with 0, made with the profile that stands here now. Its files must
be as its chain.json recorded them, and a file that no place is known for stops (LEFT lists what may stay behind). ``cpl-chain`` also needs the block
that v2_result.py read, and R.npz: the chain's own block must be the same bytes, and R.npz must hold its f and its two covariances. A file must have the
schema of its name, and a readout the sha256 of the .npz it is about. Everything is checked first. Nothing is ever written over: one place that is taken stops the program before it copies
anything, and if a copy fails, the copies made so far are taken away. A run's PROFILE.json, and the list of what was placed with each sha256, go to
fd/receipts-v2/. Then commit all of it (``v2_closed.py commit``), and make the profile again. Nothing is placed while a file in version 2's folder isn't committed as it is:
the chains read the files on disk, so here they wouldn't notice one that git ignores or that someone forgot. ``committed`` asks the same after the last
step. It prints no value. CANNOT AUTHORIZE: a run, a number or a claim.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ND = Path(__file__).resolve().parent
sys.path[:0] = [] if str(ND) in sys.path else [str(ND)]
import fd_chain_profile as P  # noqa: E402
import v2_closed as C  # noqa: E402
import v2_profile as M  # noqa: E402

FD, CE = "fd/", "fd/gencmp-e/rerun1/chain/"
RECEIPTS = FD + "receipts-v2/"
# step: {what it wrote, in its own directory: the place}. A folder goes over whole, with every file and folder in it
RUNS = {
    "first-without": {f"without/{x}": FD + x for x in ("readout", "data-product", "deposit-candidate", "figures")}
    | {"without/figures.sha256": RECEIPTS + "first-without/figures.sha256", "chain.json": RECEIPTS + "first-without/chain.json"},
    "cpl-chain": {f"with/{x}": f"{FD}with-cpl/{x}" for x in ("block", "readout", "data-product", "deposit-candidate", "figures", "table")}
    | {"chain.json": FD + "receipts-ct/5b/addition/run/chain.json"},
    "vf-block": {x: f"{FD}with-vf/block/{x}" for x in ("vf_block.npz", "vf_block.json")},
    "first-ch": {f"{x}/readout": f"{CE}chdefs/{x}/readout" for x in ("with", "nopl")}
    | {"with/figures": CE + "chdefs/with/figures-a2", "with/figures.sha256": FD + "gencmp-e/a2/run/receipts/figures-a2.sha256",
       "pins/predictions-chdefs.json": CE + "pins/predictions-chdefs.json", "chain.json": CE + "chain.json"},
    "vf-chain": {f"{s}/vf-{x}/readout": f"{FD}with-vf/readout/vf-{x}-{s}" for s in "SE" for x in ("with", "nopl")}
    | {"E/vf-with/figures": FD + "with-vf/figures", "vf/data-product": FD + "with-vf/data-product",
       "vf/deposit-candidate": FD + "with-vf/deposit-candidate", "table": FD + "with-vf/table", "chain.json": RECEIPTS + "vf-chain/chain.json"},
    "p2": {f"{x}.vf.json": f"{FD}with-vf/p2/{x}.vf.json" for x in ("gdefs", "gnat", "gch")},
}
LEFT = {**dict.fromkeys(RUNS, ("logs/", "pins/", "mpl/", "tmp/"))}            # what a run may leave behind: each step's own words and pins,
LEFT["cpl-chain"] += ("without/",)                                             # and what the chains made again only to compare it
LEFT["vf-chain"] += ("S/old-", "E/old-", "vf/block/")
FILES = {
    "assembly": ("$P/s1/s1_assembly.npz", "$P/run-e/inputs/s1/s1_assembly.npz"),
    "assembly-readout": ("s1/readout/s1_assembly.json",),
    "cresp": ("$P/cresp/cresp.npz", "$P/run-e/inputs/cresp/cresp.npz"),
    "cresp-readout": ("cresp/cresp.json",),
    "cresp-table": ("cresp/CRESP-REPORT.md",),
    "periods": (FD + "readout/fd_ct_5b_periods.json",),
    "audit": (FD + "readout/fd_ct_5b_audit.json",),
    **{x: (f"{FD}gencmp/readout/{x}.json",) for x in ("defs", "native", "ch")},
}
# name: (its schema, {a field: the file under SCRATCH whose sha256 it must give})
KINDS = {"assembly-readout": ("s1-readout/1", {"assembly_sha256": "s1/s1_assembly.npz"}), "cresp-readout": ("cresp-readout/1", {"assembly_sha256": "cresp/cresp.npz"}),
         "periods": ("fd-ct-5b-periods/1", {}), "audit": ("fd-ct-5b-audit/1", {}), **{x: (f"fd-gencmp-{x}/1", {}) for x in ("defs", "native", "ch")}}
ARRAYS = {"assembly": {"f", "C_total", "C_model_abs"}, "cresp": {"C_resp"}}
# name: (the file that lists the others, {file or folder: its places})
FOLDERS = {
    "flux": ("s1_assembly.json", {f"S1_Flux_{i}.npz": (f"s1/readout/s1_assembly/S1_Flux_{i}.npz",) for i in range(100)}),
    "fig10": ("SHA256SUMS", {"SHA256SUMS": ("$P/predictions/fig10/SHA256SUMS", "predictions/fig10-SHA256SUMS")}),
    "ch-set": ("SHA256SUMS", {"SHA256SUMS": ("$P/run-e/pred/SHA256SUMS", FD + "gencmp-e/rerun1/pred/SHA256SUMS")}),
    "vf-inputs": ("vf_inputs.json", {x: (f"{FD}with-vf/inputs/{x}",) for x in ("V_F.csv", "vf_inputs.json")}),
}
SETS = {"fig10": ("fig10", "$P/predictions/fig10/", "predictions/fig10-predictions.json"),
        "ch-set": ("ch", "$P/run-e/pred/", FD + "gencmp-e/rerun1/pred/predictions.json")}


def need(ok, why: str) -> None:
    if not ok:
        raise SystemExit(f"STOP v2_place: {why}")


def read(p: Path, want: str | None = None) -> bytes:
    need(p.is_file() and not p.is_symlink(), f"{p} isn't a file")
    raw = p.read_bytes()
    need(want is None or hashlib.sha256(raw).hexdigest() == want, f"{p} isn't the file named")
    return raw


def committed(root: Path) -> None:
    r = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--ignored", "--untracked-files=all", "--", M.V2], capture_output=True, text=True)
    left = r.stdout.splitlines()
    need(r.returncode == 0, f"git can't say what is committed: {r.stderr.strip()[:200]}")
    need(not left, f"{len(left)} files in version 2's folder aren't committed as they are: {left[:3]}")


def tree(d: Path) -> list[Path]:
    """Every file under ``d``. A link, or a folder with nothing in it, stops: neither would be in a commit as it is here."""
    need(d.is_dir() and not d.is_symlink(), f"{d} isn't a folder")
    here = sorted(d.iterdir())
    need(here, f"{d} is empty")
    return [f for x in here for f in ([x] if x.is_file() and not x.is_symlink() else tree(x))]


def same_block(chain: Path, block, result) -> None:
    """R.npz was made from the very block that the chain made again."""
    read(Path(block[0]), block[1])
    need(hashlib.sha256(read(chain)).hexdigest() == block[1], "the chain's run-period block isn't the one version 2's result file was made from")
    import numpy as np
    read(Path(result[0]), result[1])
    with np.load(chain, allow_pickle=False) as c, np.load(result[0], allow_pickle=False) as r:
        need(set(r.files) == {"f", "reported", "nopl"}, "R.npz isn't v2_result.py's")
        for mine, theirs in (("f", c["f"]), ("reported", c["C_total_plus_C_resp_plus_C_PL5D"])):
            need(r[mine].dtype == theirs.dtype and r[mine].tobytes() == theirs.tobytes(), f"R.npz has another {mine} than the chain's run-period block")


def as_recorded(step: str, d: Path) -> None:
    """The files are those that the chain wrote down, and none is left without a place."""
    if "chain.json" in RUNS[step]:
        made = {k: v for s in json.loads(read(d / "chain.json"))["steps"] for k, v in (s.get("outputs") or {}).items()}
        need(made, f"{d}/chain.json names no output")
        for k, v in made.items():
            need(Path(k).is_relative_to(d), f"{k} isn't in this run's directory")
            read(Path(k), v)
    here = {str(f.relative_to(d)) for f in d.rglob("*") if f.is_file() or f.is_symlink()}
    folders = tuple(a + "/" for a in RUNS[step] if (d / a).is_dir()) + LEFT[step]
    lost = sorted(x for x in here - {*RUNS[step], "PROFILE.json"} if not x.startswith(folders))
    need(not lost, f"no place is known for {len(lost)} files of this run: {lost[:3]}")


def from_run(step: str, d: Path, block, result, runs: Path, profile: Path) -> dict:
    """{place: (its bytes, where they come from)} for one run of the driver."""
    need(d.resolve().parent == runs, f"{d} isn't one of the closed folder's runs")
    d = d.resolve()
    rec = json.loads(read(d / "PROFILE.json"))
    need((rec["profile"], rec["command"], rec["rc"]) == ("v2", step, 0), f"{d} isn't a {step} run of profile v2 that ended with 0")
    need(rec.get("profile_sha256") == hashlib.sha256(read(profile)).hexdigest(), f"{d} was made with another profile than the one here now")
    need({block is not None, result is not None} == {step == "cpl-chain"}, "--block and --result go with cpl-chain, and cpl-chain with both")
    as_recorded(step, d)
    if block is not None:
        same_block(d / "with/block/cpl_block.npz", block, result)
    out = {f"{RECEIPTS}{step}/PROFILE.json": d / "PROFILE.json"}
    for a, b in RUNS[step].items():
        if (d / a).is_dir():
            out.update({f"{b}/{f.relative_to(d / a)}": f for f in tree(d / a)})
        else:
            out[b] = d / a
    return {b: (read(f), str(f.relative_to(d))) for b, f in out.items()}


def from_file(name: str, p: Path, want: str, scratch: Path) -> dict:
    raw = read(p, want)
    if name in KINDS:
        schema, of = KINDS[name]
        rec = json.loads(raw)
        need(rec.get("schema") == schema, f"{p} isn't {name}: its schema isn't {schema}")
        for k, f in of.items():
            need(rec.get(k) == hashlib.sha256(read(scratch / f)).hexdigest(), f"{p} is about another file than {scratch / f}")
    if name in ARRAYS:
        import numpy as np
        with np.load(p, allow_pickle=False) as z:
            need(ARRAYS[name] <= set(z.files), f"{p} isn't {name}: it lacks {sorted(ARRAYS[name] - set(z.files))}")
    return {b: (raw, p.name) for b in FILES[name]}


def from_folder(name: str, d: Path, want: str) -> dict:
    """The same for a folder that another program made, each file at the digest that the folder's own list gives."""
    first, places = FOLDERS[name]
    raw = read(d / first, want)
    if name in SETS:
        which, scratch, record = SETS[name]
        sums = dict(reversed(ln.split("  ", 1)) for ln in raw.decode().splitlines())
        rec = json.loads(read(d / "predictions.json"))
        need((rec.get("set"), rec.get("def")) == (which, "139") and {p["path"]: p["sha256"] for p in rec["predictions"]} == sums,
             f"{d} isn't fd_g_predictions139.py's set {which} at 139, or its two lists differ")
        need({str(f.relative_to(d)) for f in tree(d)} == {*sums, "SHA256SUMS", "predictions.json"}, f"{d} holds another file than its list names")
        places = {**places, "predictions.json": (scratch + "predictions.json", record), **{x: (scratch + x,) for x in sums}}
    elif name == "flux":
        sums = json.loads(raw)["meta"]["inputs_sha256"]
        need(set(places) <= set(sums), "the assembly's readout doesn't name the 100 flux universes")
    else:
        sums = json.loads(raw)["matrices_sha256"]
        need(set(sums) == {"V_F.csv"}, "vf_inputs.json doesn't name V_F.csv")
    return {b: (raw if a == first else read(d / a, None if a == "predictions.json" else sums[a]), a) for a, to in places.items() for b in to}


def put(made: dict, name: str, scratch: Path, root: Path) -> list[str]:
    """Write every file, or none. The list of them is itself one of them."""
    def at(place: str) -> Path:
        return scratch / place[3:] if place.startswith("$P/") else root / M.V2 / place
    lines = [f"{hashlib.sha256(raw).hexdigest()}  {b}\t{src}" for b, (raw, src) in sorted(made.items())]
    files = {at(b): raw for b, (raw, _) in made.items()} | {at(f"{RECEIPTS}placed/{name}.tsv"): ("\n".join(lines) + "\n").encode()}
    taken = [str(p) for p in files if os.path.lexists(p)]
    need(not taken, f"{len(taken)} places are taken, nothing was copied: {taken[:3]}")
    done = []
    try:
        for p, raw in files.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "xb") as fh:
                done.append(p)
                fh.write(raw)
        for p, raw in files.items():
            need(p.read_bytes() == raw, f"{p} doesn't read back")
    except BaseException:
        for p in done:
            p.unlink(missing_ok=True)
        raise
    return lines


def main(argv=None, root: Path = P.REPO) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd, names in (("run", RUNS), ("file", FILES), ("folder", FOLDERS)):
        s = sub.add_parser(cmd, allow_abbrev=False)
        s.add_argument("name", choices=sorted(names))
        s.add_argument("path", type=Path)
        if cmd != "run":
            s.add_argument("sha256")
        else:
            s.add_argument("--block", nargs=2, metavar=("NPZ", "SHA256"))
            s.add_argument("--result", nargs=2, metavar=("NPZ", "SHA256"))
        s.add_argument("--scratch", type=Path, required=True)
    sub.add_parser("committed", allow_abbrev=False)
    a = ap.parse_args(argv)
    d = C.closed(root)
    committed(root)
    if a.cmd == "committed":
        print(f"PASS v2_place: everything in {M.V2} is committed", flush=True)
        return 0
    need(a.scratch.resolve() == d / "scratch", f"--scratch isn't the closed folder's own, {d / 'scratch'}")
    if a.cmd == "run":
        made = from_run(a.name, a.path, a.block, a.result, d / "runs", root / C.PROFILE)
    elif a.cmd == "file":
        made = from_file(a.name, a.path, a.sha256, a.scratch)
    else:
        made = from_folder(a.name, a.path, a.sha256)
    lines = put(made, a.name, a.scratch, root)
    print("\n".join(x.split("\t")[0] for x in lines), flush=True)
    print(f"PASS v2_place: {a.name}, {len(lines)} files placed. Commit what is in {M.V2}, then make the profile again.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
