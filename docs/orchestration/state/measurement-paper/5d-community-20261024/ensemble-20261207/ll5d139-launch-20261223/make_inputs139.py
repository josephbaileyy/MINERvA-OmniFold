#!/usr/bin/env python3
"""Make the input files of the coverage test at 139.57 MeV from committed records, or check them:  python3 -B make_inputs139.py --write | --check

    inputs/weights139.json      LL5D's --pins (fd-1b-pins/1): sha256, size and mtime_ns of the 701 weight files
    inputs/manifest139.txt      LL5D's --manifest: every file of the two bank folders. ll5d.load_tdw_ref reads the six GEANT tdw digests from it
    inputs/inputs139.json       the input manifest (ensemble-inputs/1): every file a step or a member reads, with the committed record of its digest
    inputs/SHA256SUMS139.txt    the digests of the first two, and their record in the third
    inputs/calib-reads139.txt   for cov2d's fence: every input file that the calibration opens on scratch, and the folder it lists
    world139.json               the paths and digests of the above. staged, cresp and clip_prep are left as they are

No digest is typed here: each is parsed from one of RECORDS. Refuses if the records disagree, or if a file is missing from them.
MEASURES: nothing. It opens no input file; the job hashes them.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
B1 = "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/"
PKG = E + "ll5d139-launch-20261223/"
RECORDS = {
    # universes139's preflight, 2026-12-21: it hashed each file in place, and recorded its size and mtime_ns
    "census": E + "arrays-a-run-20261211/fetch-20261221T172333Z/s.out.txt",
    # the staging of 2026-12-08: the flux files, and the 32 bank files that LL5D does not pin (the 139 bank has copies of them)
    "staging": E + "staging-20261208/run-20261208T094415Z/c.out",
    "tunes": E + "tunes139-20261222/receipts/fetch-20261223T024551Z/s.out.txt",
    "binding1": B1 + "SHA256SUMS.txt",
}
PINS_135 = E + "ll5d-package/newpins-20261208/pins.json"
INPUTS_139 = E + "inputs-139-20261211/inputs-139.json"
PINS_139 = "nd-unfolding/ensemble/ll5d139/pins139.json"
WORLD = "nd-unfolding/ensemble/ll5d139/world139.json"
S = "/pscratch/sd/j/josephrb/"
STAGE = S + "ensemble-stage-20261208/"
V2 = S + "eav139-b1-run2/out/"
BANK, DET, PREP = V2 + "bank_v2", V2 + "bank_detector_v2", S + "tunes139-20261223T022822Z/out/prep"
FLUX = {"--flux-constraint": STAGE + "inputs/sorted_NuEConstraint_FHC_RHC_IMD.txt", "--flux-table": STAGE + "inputs/flux_universes.npz"}
SUMS = PKG + "inputs/SHA256SUMS139.txt"
HEX = r"[0-9a-f]{64}"


class Refused(Exception):
    pass


def need(ok, why: str) -> None:
    if not ok:
        raise Refused(why)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def text(rel: str) -> str:
    return (REPO / rel).read_text()


def dump(d) -> bytes:
    return (json.dumps(d, indent=1, sort_keys=True) + "\n").encode()


def census(t: str) -> dict:
    """The preflight's input_census: path -> {sha256, size, mtime_ns}."""
    need(t.count('"input_census"') == 1, "the preflight record does not have one input_census")
    return json.JSONDecoder().raw_decode(t, t.index("{", t.index('"input_census"')))[0]


def staging(t: str) -> dict:
    rows = re.findall(rf"^RECEIPT\t(\S+)\t\d+\t\d+\t({HEX})$", t, re.M)
    need(len(dict(rows)) == len(rows) > 0, "the staging record repeats a file")
    return dict(rows)


def prep(t: str) -> dict:
    """The tunes job's out.sha256, its prep/ part: path below prep -> sha256."""
    a, b = "== FILE out/out.sha256 ", "== END out/out.sha256"
    need(t.count(a) == t.count(b) == 1, "the tunes record does not have one out.sha256")
    return {n: s for s, n in re.findall(rf"^({HEX})  prep/(\S+)$", t[t.index(a):t.index(b)], re.M)}


def binding1(t: str) -> dict:
    """Binding 1's own records inside the two bank folders: path -> sha256."""
    out = {}
    for s, n in re.findall(rf"^({HEX})\s+\S*?out/(bank_v2/\S+|bank_detector_v2/\S+)$", t, re.M):
        out[V2 + n] = s
    return out


def calib_reads(files: dict, weights, bank: str, prep_dir: str) -> tuple[list, list]:
    """The input files the calibration opens, and the folders it lists. test_ll5d139.py compares this with a run on made-up files."""
    six = [f"{bank}/GEANT_{b}_{i}_tdw.npy" for b in ("Neutron", "Pion", "Proton") for i in (0, 1)]
    return sorted({*files, *weights, *six, *(f"{prep_dir}/bridged/genie_v3_{t}.json" for t in ("g18", "ar23"))}), [bank]


def build(records: dict | None = None) -> dict:
    """Every output's bytes, by its path in the repository. ``records``: the records' text (tests change it)."""
    r = records or {k: text(v) for k, v in RECORDS.items()}
    cen, stage, made, own = census(r["census"]), staging(r["staging"]), prep(r["tunes"]), binding1(r["binding1"])
    pins = json.loads(text(PINS_139))["pins"]
    known = {e["name"]: e["sha256"] for e in json.loads(text(INPUTS_139))["inputs"]}
    old = json.loads(text(PINS_135))

    # the weight files: the same 701 names as at 135
    weights = {p: {k: v[k] for k in ("sha256", "size", "mtime_ns")} for p, v in cen.items() if p.startswith((BANK + "/", DET + "/"))}
    names = {p.replace(old["bank"] + "/", BANK + "/").replace(old["detector_dir"] + "/", DET + "/") for p in old["files"]}
    need(set(weights) == names, "the preflight's weight files are not LL5D's 701")
    need(all(known.get(p[len(V2):]) == v["sha256"] for p, v in weights.items()), "a weight file's digest is not inputs-139.json's")

    # the two bank folders, file for file: the weights, the bank files LL5D does not pin, and binding 1's records
    rest = {p.replace(STAGE + "bank/", BANK + "/"): s for p, s in stage.items() if p.startswith(STAGE + "bank/")}
    rest = {p: s for p, s in rest.items() if p not in weights}
    need(len(rest) == 32 and sum(bool(re.search(r"/GEANT_(Neutron|Pion|Proton)_[01]_tdw\.npy$", p)) for p in rest) == 6, "the unpinned bank files are not the known 32")
    need({p.rpartition("/")[2] for p in own} == {"cv.npz.eavail139.json", "detector-dump.json", "detector-dump.json.eavail139.json"} and len(own) == 3,
         "binding 1's records in the bank folders are not the known three")
    folders = {**{p: (v["sha256"], RECORDS["census"]) for p, v in weights.items()}, **{p: (s, RECORDS["staging"]) for p, s in rest.items()},
               **{p: (s, RECORDS["binding1"]) for p, s in own.items()}}
    need(len(folders) == 701 + 32 + 3, "a file is in two records")

    need(len(made) == 10 and all(made.get(f"bridged/genie_v3_{t}.json") == pins[f"ratio_{t}"]["sha256"] and pins[f"ratio_{t}"]["path"] == f"{PREP}/bridged/genie_v3_{t}.json"
                                 for t in ("g18", "ar23")), "the prep folder is not the known ten files with the pinned ratios")
    files = {f: {"path": p, "sha256": stage.get(p)} for f, p in FLUX.items()}
    files.update({f: {k: pins[n][k] for k in ("path", "sha256")} for f, n in (("--npz", "input_npz"), ("--bkg", "bkg_dump"))})
    need(all(files.values()) and all(f["sha256"] for f in files.values()), "a flux file is not in the staging record")
    for f in ("--npz", "--bkg"):
        need((cen.get(files[f]["path"]) or {}).get("sha256") == files[f]["sha256"], f"{f}: the preflight has another digest than pins139.json")

    out = {}
    manifest = "".join(f"{s}  {p}\n" for p, (s, _) in sorted(folders.items())).encode()
    out[PKG + "inputs/manifest139.txt"] = manifest
    out[PKG + "inputs/weights139.json"] = dump({"schema": "fd-1b-pins/1", "bank": BANK, "detector_dir": DET, "manifest_sha256": sha(manifest),
                                                "receipt_sha256": own[DET + "/detector-dump.json"], "files": weights})
    out[SUMS] = "".join(f"{sha(out[p])}  {p}\n" for p in sorted(out)).encode()
    rows = [(p[len(S):], s, rec) for p, (s, rec) in folders.items()]
    rows += [(f["path"][len(S):], f["sha256"], RECORDS["staging" if flag in FLUX else "census"]) for flag, f in files.items()]
    rows += [(f"{PREP[len(S):]}/{n}", s, RECORDS["tunes"]) for n, s in made.items()]
    rows += [(p, sha(b), SUMS) for p, b in out.items() if p != SUMS]
    out[PKG + "inputs/inputs139.json"] = dump({"schema": "ensemble-inputs/1", "definition": "139",
                                               "inputs": [{"name": n, "sha256": s, "receipt": rec} for n, s, rec in sorted(rows)]})
    at = {**{p: s for p, (s, _) in folders.items()}, **{f["path"]: f["sha256"] for f in files.values()}, **{f"{PREP}/{n}": s for n, s in made.items()}}
    opened, listed = calib_reads([f["path"] for f in files.values()], weights, BANK, PREP)
    out[PKG + "inputs/calib-reads139.txt"] = (
        f"# The input files that the calibration opens on scratch, read only: {len(opened)}. It opens none on CFS. Made by make_inputs139.py.\n"
        + "".join(f"# It lists this folder (names only): {d}\n" for d in listed)
        + "# It looks up names in the detector folder, whose files are below, without listing it.\n"
        + "".join(f"{at[p]}  {p}\n" for p in opened)).encode()
    world = json.loads(text(WORLD))
    world.update(files={f: files[f] for f in ("--npz", "--bkg", "--flux-constraint", "--flux-table")}, bank=BANK, detector_dir=DET, prep=PREP)
    for k, n in (("pins", "weights139.json"), ("manifest", "manifest139.txt"), ("inputs", "inputs139.json")):
        world[k] = {"path": PKG + "inputs/" + n, "sha256": sha(out[PKG + "inputs/" + n])}
    out[WORLD] = (json.dumps(world, indent=1) + "\n").encode()
    return out


def main(argv) -> int:
    if argv not in (["--write"], ["--check"]):
        print(__doc__)
        return 2
    try:
        out = build()
    except Refused as exc:
        print(f"REFUSED: {exc}")
        return 1
    bad = []
    for p, b in out.items():
        f = REPO / p
        if argv == ["--write"]:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b)
        elif not f.is_file() or f.read_bytes() != b:
            bad.append(p)
        print(f"{sha(b)}  {p}")
    print(f"DIFFERS: {bad}" if bad else "OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
