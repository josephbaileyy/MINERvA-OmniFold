#!/usr/bin/env python3
"""The class verifier hook for the laterals: §8 run 3's PW, written as the class manifest and repeats TSVs for
ensemble_class_verify.py (the director's ruling, 2026-12-11: a `latredump` verify mode, approved as designed).

    python3 -I -B class_manifest_latredump.py --pw PW --class laterals --out DIR

The laterals class (C_lat, 10 members) was captured by the §8 lateral re-dump's run 3
(`../lateral-redump-20261209/`, README "Run 3 passed"): PW `ensemble-latredump-20261210b`, jobs 62963094 (dump),
62963095 (main), 62963096 (repeat), every endpoint's (iv) C-BIND PASS and C-REPEAT PASS. Its re-unfolds ran under the
data wrapper `ensemble_data.py`, so each endpoint's output directory has the (A) layout the class verifier reads:
`ensemble_data.done`, `SHA256SUMS`, `run.json`, the product, one union side file, one column.

PW must resolve to exactly `PW_PATH`. Every file this hook reads is PINNED to the committed run-3 fetch
(`FETCH`, its '== FILE' blocks): the three run records (`RECORDS`), the table (`TABLE_SHA`, latredump_login.sh's
TSPEC) and, for each of the 20 endpoint directories, its done marker, SHA256SUMS and run.json (`ENDPOINT_FILES`).
Each is read once (`read_pinned`), through descriptors walked from `/`: every component of the PW and below it is
opened relative to its parent (O_DIRECTORY | O_NOFOLLOW), the leaf O_NOFOLLOW | O_NONBLOCK, which must be a regular
file with one link; the bytes hashed are the bytes parsed.
Then, for each of the table's ten endpoints, in table order:
- the main and repeat records each name it, with step rc 0 and (iv) PASS, on two different named nodes in the two
  passes' (different, named) Slurm jobs; c-repeat.json's row for it passes, with those nodes and jobs;
- each pass's run.json names that pass's job and the endpoint's node, and each done marker names its own directory's
  pinned run.json and SHA256SUMS digests;
- each done marker's side file and column are at the digests C-REPEAT compared bitwise (main first, repeat second);
- its manifest row: member = the table's reference file name, reference_sha256 = its pin, attempt `main/<E>`;
- its witness row: attempt `repeat/<E>` (every endpoint was repeated, so every member has a witness).
Anything else refuses (exit 2); nothing is left out or substituted (the PW is one finished run). rejected_attempts
and rerun_sha256 are "-" (an (A) class; each endpoint ran once per pass). The output files and the printed lines are
exactly class_manifest_arrays_a's, so verify_guard checks them the same way.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "arrays-a-20261210"))
import class_manifest_arrays_a as cm  # noqa: E402

CLASS = "laterals"
PW_NAME = "ensemble-latredump-20261210b"            # run 3's PW (lateral-redump README, "Run 3 passed")
RECORD_PW = f"/pscratch/sd/j/josephrb/{PW_NAME}"    # the PW as run 3's (pinned) records name it
PW_PATH = RECORD_PW                                 # the PW the hook takes, resolved (a test may point it elsewhere)
FETCH = "lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out"
#: the run records at the bytes the committed run-3 fetch holds (FETCH's '== FILE' blocks)
RECORDS = {"main/main-run.json": "14eb944094003ccbc485a3096f2a294a5db7eeb4d656b06f305ea6f68a3d4efc",
           "repeat/repeat-run.json": "79ac69c0c5ce370e5fb217332fe34d28273d238dd0d547c80500a1fd25af5802",
           "repeat/c-repeat.json": "f01281afab28a5d257010632e9dd54cdcf41830fdd97e023f464c2a3b85b37bb"}
JOBS = ("62963095", "62963096")                    # main, repeat (FETCH's sacct block; the records name them)
RUN_SCHEMA = "ensemble-latredump-run/1"
CREPEAT_SCHEMA = "ensemble-latredump-c-repeat/1"
TABLE_REL = ("deploy/wrapper/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
             "lateral-redump-20261209/tables/latredump.json")
TABLE_SHA = "1bbb5fc0297a1d0d207dd6e7cb6c04746600b5dfb05a13f4b19f9eab86dce959"   # latredump_login.sh TSPEC
N_ENDPOINTS = 10
ENDPOINT_FILES = {   # generated from FETCH's '== FILE' blocks (each re-hashed): 10 endpoints x 2 passes x 3 files
    "main/BeamAngleX_0/SHA256SUMS": "db0377c5f194fc59da912476e87f9b0c50ee8136b83846234665ec7768c61c67",
    "main/BeamAngleX_0/ensemble_data.done": "95bb2a43e794c8c201ab56cb45dac22ed3c4e010c1fd096282d7397a7adf2d17",
    "main/BeamAngleX_0/run.json": "685dc45f9a804313ef29677aa539f89fe3f2f68d69e70561488ad2e78d9324e7",
    "main/BeamAngleX_1/SHA256SUMS": "fa7cc6c27de26904c0b923fc85372802e14f223931f8bda29d183b1dc6602e88",
    "main/BeamAngleX_1/ensemble_data.done": "f17405118c668e6591f90e40434338060e493276252a4126f4bff74251cd54b1",
    "main/BeamAngleX_1/run.json": "fb4748686ce88d511f6b14a4e1cfed7db005108feae3681ceed44966dfd8ce73",
    "main/BeamAngleY_0/SHA256SUMS": "fa96870875f61c7afbe0c6827a62428a64b672d0975bb259970cc9a7fd12a9ca",
    "main/BeamAngleY_0/ensemble_data.done": "14ceacc5b53e5a9a42c515714ebe14841ee359d2f7fcf9e1d95c6237a21fa3d7",
    "main/BeamAngleY_0/run.json": "be36ea313181cb89a7dfc8fd7e077b187c1bdbfaf405da2b9e176f933f44dc7a",
    "main/BeamAngleY_1/SHA256SUMS": "68f3b355de61e1874a421cfe8f81ff8940e982c67b08e4dcc56a4714555869be",
    "main/BeamAngleY_1/ensemble_data.done": "a1002d5ba93aad19bc155b33e7b08891da4ddeffeb3c10738f76d2b848ba8db7",
    "main/BeamAngleY_1/run.json": "459cef7b4bd0018d2b8245a414cf151f4b5b745c3310acc07f0b0bc238da83e5",
    "main/MuonResolution_0/SHA256SUMS": "863035d0e6d15dd923df0f5f0c19dc673a30cc1fdc10bbbb2cc4f2549bc14b6a",
    "main/MuonResolution_0/ensemble_data.done": "0be215498680208279e57bb874c53014c55abdc2d0bca60d32521c18c534b06a",
    "main/MuonResolution_0/run.json": "ca7b97e896eb624cebfc135e822397e273571d4b604d46b2dbd8e694c1a0b2d4",
    "main/MuonResolution_1/SHA256SUMS": "c167b3a8dc461ba2207f5cea4295e540ce60e9295d834a1b0b84db36e1d3fffe",
    "main/MuonResolution_1/ensemble_data.done": "1a18b12b34f08e165e64bf40cb60a0e98791923d0e03fa4499187f7c8b516921",
    "main/MuonResolution_1/run.json": "c4ae1625e5308d03109c3df6fe65b613754007f336bdf847d90a0537187fadee",
    "main/Muon_Energy_MINERvA_0/SHA256SUMS": "83a9e9b1fe95cf2166a765ccad3638685e39e64444f64788d968092b6c62010f",
    "main/Muon_Energy_MINERvA_0/ensemble_data.done": "29607008d08ea947106e158247f33a1fea84ba5ef910110851bf4bbf6dd2dc1d",
    "main/Muon_Energy_MINERvA_0/run.json": "cc7c798a6b9b755f3233df5bb8b83dbfbfd09982cd05e3602dae70ad4a4f33bd",
    "main/Muon_Energy_MINERvA_1/SHA256SUMS": "fd667161bf6d19fddd4005eb45749500b43adba4746a4583ed7212954f51b4ff",
    "main/Muon_Energy_MINERvA_1/ensemble_data.done": "3ae2cfe465342aab08425ee4132329d9261ec70fb3f83f06e426a947aeb8132a",
    "main/Muon_Energy_MINERvA_1/run.json": "21f2638040ad03f73855629661f72640d54e1db5bb6d17ff123058a6680b73da",
    "main/Muon_Energy_MINOS_0/SHA256SUMS": "4687736a7aa79e667a3d732684e73de375084e43fbd8a536dfa936c7ee0b5427",
    "main/Muon_Energy_MINOS_0/ensemble_data.done": "86efcb57ba6ea5dcf7a0348c293e2dae44e34fada254ade25202b1c4308245ed",
    "main/Muon_Energy_MINOS_0/run.json": "8d487585d39dcfffb1788f2030b1d085d60f286b900b757928e95f4380209ca4",
    "main/Muon_Energy_MINOS_1/SHA256SUMS": "4fe656a9b88c6b911f2981251a8af198f9afec80b32ea7ee0a3e3894d18f783a",
    "main/Muon_Energy_MINOS_1/ensemble_data.done": "3df1997b17aab09f41ee35a89ce46924965aff29fd71004cd5be39f701ad2069",
    "main/Muon_Energy_MINOS_1/run.json": "414489624a3437ce15733d9a3f27d647b6f489540c10640f6a6ad4f8d976a85a",
    "repeat/BeamAngleX_0/SHA256SUMS": "b192407161b7de2879fd38f015eaa90879ba3fa6edebebbc6db1cbcdcd5823f6",
    "repeat/BeamAngleX_0/ensemble_data.done": "0b0e998f6b77cf131192114b58ce8b1f4079bc5fdd995ec84a9f4316fcca9769",
    "repeat/BeamAngleX_0/run.json": "d85e3b009bd37db6b6a9c7eeab51ba70e76fbccca0d70d59c4bc77392faf31f8",
    "repeat/BeamAngleX_1/SHA256SUMS": "950292510e03ba483729562d7dae928905c31fdf53032b25b32d042c93cfe27a",
    "repeat/BeamAngleX_1/ensemble_data.done": "8296e3cbc6358910d2537c6ab22e9c1ce61248171d8725694ce0dc0791af981d",
    "repeat/BeamAngleX_1/run.json": "998469d90633d3233455d77ba9eac26e15cc37f0969e3aa697d2d805edcaed7f",
    "repeat/BeamAngleY_0/SHA256SUMS": "4389c45ff2c61045dc3f35740f004f91bdb9057a0365cea2e7377afb09670e75",
    "repeat/BeamAngleY_0/ensemble_data.done": "e53c30c92afaba6f8ecf6fe425a76e3ac8714dff40729a6088b3eac1e6a211d7",
    "repeat/BeamAngleY_0/run.json": "c34324bb89b93ff2c7d34a24915f7923256f440dc350400308a1fb5c5beb0797",
    "repeat/BeamAngleY_1/SHA256SUMS": "6837ebe879576082602c2f65f0443340e4478b2f4c7e1362e87527b020bc9423",
    "repeat/BeamAngleY_1/ensemble_data.done": "9bdaf7fc9a8d0bf7b66c32e1dde4a5c5551d2a0ee9dc656416d568f496cbd7f6",
    "repeat/BeamAngleY_1/run.json": "b67fb8b050147af304acb16c7b734752b4875f81678edfd5639e00bf433b34c4",
    "repeat/MuonResolution_0/SHA256SUMS": "633aba3ae0835f2009be5199f3208b89df17498c58627c94ed5ef472ed806401",
    "repeat/MuonResolution_0/ensemble_data.done": "09fffbab6d6e3394d3ba3a8a75bb31babe10ca32ea0add35bcdf330eb7d3cff4",
    "repeat/MuonResolution_0/run.json": "163bb738cf7c4f60997847c4947fa17ac8ab4659d76cacce68a6f5632f4aa4b8",
    "repeat/MuonResolution_1/SHA256SUMS": "e031166725eb4805446aa03fa627b5081f49cf7f9cde932f854727b091f31668",
    "repeat/MuonResolution_1/ensemble_data.done": "94bd65dc69352b3e854803f53f9709db3acb241c18ca7553745aced98855aa80",
    "repeat/MuonResolution_1/run.json": "491a4251e356de26841c936ff892434e47f3a58c78dc3dce61ef2a77379769c2",
    "repeat/Muon_Energy_MINERvA_0/SHA256SUMS": "ab25628e9a5d59d98d7be55fdb54fcc3461725a865e03d27d8794e6a657880e1",
    "repeat/Muon_Energy_MINERvA_0/ensemble_data.done": "6a5be671e69572af2fc3d4086e71952dd62426eef18c6dddfa1bec2eaa99b1df",
    "repeat/Muon_Energy_MINERvA_0/run.json": "12b8a992436a337d7c5ce98eda9e6ea98495070071647a2325615f05219d8cad",
    "repeat/Muon_Energy_MINERvA_1/SHA256SUMS": "1a6ebcab8290ffcc28ed452e1d0827fa77459758df35e56953571fd74a7cea5e",
    "repeat/Muon_Energy_MINERvA_1/ensemble_data.done": "6bbba0996050ca62b8dc974e90660c07148936c38554ad5dd1a46503d94e87c4",
    "repeat/Muon_Energy_MINERvA_1/run.json": "1dec8c9f3d67b34a58dd8072deb35a8160417b767c5165da5eb074a97ae09248",
    "repeat/Muon_Energy_MINOS_0/SHA256SUMS": "75c8034a6511ba6753d116c61643b57b0bcf2c85e6f3f7965d401ebf8e1a2dbb",
    "repeat/Muon_Energy_MINOS_0/ensemble_data.done": "e94e9e487cf24b657685cef39628a5a87fa4b31a582d82c6be30f69eac679277",
    "repeat/Muon_Energy_MINOS_0/run.json": "cae89fb1861f833b612dc84fb46c169969e7a20a1d720a56e316e49477504d42",
    "repeat/Muon_Energy_MINOS_1/SHA256SUMS": "3975f669624470dd360071868d293fdf1800055133fdabfa6baef2318de51d0b",
    "repeat/Muon_Energy_MINOS_1/ensemble_data.done": "692332717c9d9b02d0af94c7423731302d63d573f0fdffc427e07cf139ebbf3e",
    "repeat/Muon_Energy_MINOS_1/run.json": "89133b26f75bde1a4d2aa15e8115844eb800a33d7af13db7a1619ddb54da207a",
}
#: the directory walk's flags: O_PATH on Linux needs only search permission on each directory, as a path lookup does
#: (a 0711 ancestor such as /pscratch/sd/<x> stays walkable); O_RDONLY where there is no O_PATH (macOS, the tests)
DIR_FLAGS = getattr(os, "O_PATH", os.O_RDONLY) | os.O_DIRECTORY
Refused = cm.Refused
obj = cm.obj


def read_pinned(pw: Path, rel: str, digest: str) -> bytes:
    """rel's bytes at digest, read through descriptors from the filesystem root: every component of the (resolved,
    absolute) PW and of rel is opened relative to its parent's descriptor (directories O_DIRECTORY | O_NOFOLLOW, the
    leaf O_NOFOLLOW | O_NONBLOCK), so no symlink at ANY level, even one swapped in mid-read, is followed, and a FIFO is
    never waited on. The leaf must be a regular file with one link; the bytes hashed are the bytes returned. Every
    descriptor taken is closed, each close attempted even if another fails. Read-only opens: the guard's audit hook
    admits them (it checks dir_fd on write-path events only)."""
    parts = rel.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise Refused(f"{rel} is not a clean relative path")
    if not pw.is_absolute() or any(p in ("", ".", "..") for p in pw.parts[1:]):
        raise Refused(f"{pw} is not a clean absolute path")
    dirs = [*pw.parts[1:], *parts[:-1]]
    fds = [-1] * (len(dirs) + 2)                     # every slot allocated before the first open
    try:
        fds[0] = os.open("/", DIR_FLAGS)
        for i, p in enumerate(dirs, 1):
            fds[i] = os.open(p, DIR_FLAGS | os.O_NOFOLLOW, dir_fd=fds[i - 1])
        fds[-1] = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fds[-2])
        st = os.fstat(fds[-1])
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise Refused(f"{pw / rel} is not a regular file with one link")
        chunks = []
        while True:
            b = os.read(fds[-1], 1 << 20)
            if not b:
                break
            chunks.append(b)
    finally:
        for fd in reversed(fds):
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass
    raw = b"".join(chunks)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise Refused(f"{pw / rel} is not the file the committed run-3 fetch holds ({digest})")
    return raw


def pinned_json(pw: Path, rel: str, digest: str) -> dict:
    d = json.loads(read_pinned(pw, rel, digest))
    if not isinstance(d, dict):
        raise Refused(f"{pw / rel} is not a JSON object")
    return d


def step_ok(row: dict) -> bool:
    return obj(row.get("step")).get("rc") == 0 and obj(row.get("test_iv")).get("pass") is True


def attempt_files(pw: Path, attempt: str, ref_name: str, job: str, node: str, bitwise: dict, side: int) -> dict:
    """One endpoint directory's row, from its pinned done marker (class_manifest_arrays_a.files_of's columns)."""
    done_rel = f"{attempt}/{cm.DONE}"
    marker = pinned_json(pw, done_rel, ENDPOINT_FILES[done_rel])
    run = pinned_json(pw, f"{attempt}/run.json", ENDPOINT_FILES[f"{attempt}/run.json"])
    read_pinned(pw, f"{attempt}/SHA256SUMS", ENDPOINT_FILES[f"{attempt}/SHA256SUMS"])
    if run.get("slurm_job") != job or run.get("node") != node:
        raise Refused(f"{attempt}: run.json names job {run.get('slurm_job')!r} on {run.get('node')!r}, not {job} on {node}")
    products = marker.get("products")
    if not isinstance(products, dict) or not all(isinstance(v, str) and cm.HEX.fullmatch(v) for v in products.values()):
        raise Refused(f"{attempt}: the done marker has no products map of sha256s")
    if (products.get("run.json"), marker.get("sha256sums_sha256")) != (
            ENDPOINT_FILES[f"{attempt}/run.json"], ENDPOINT_FILES[f"{attempt}/SHA256SUMS"]):
        raise Refused(f"{attempt}: the done marker does not name its own directory's pinned run.json and SHA256SUMS")
    product, product_sha = cm.one(products, re.escape(f"product/{ref_name}"), "products", attempt)
    sfile, side_sha = cm.one(products, r"product/ensemble-union/[^/]+\.npz", "side files", attempt)
    column, column_sha = cm.one(products, r"product/ensemble-columns/[^/]+\.npz", "columns", attempt)
    for rel, got in ((sfile, side_sha), (column, column_sha)):
        pair = bitwise.get(rel)
        if not (isinstance(pair, list) and len(pair) == 2 and pair[side] == got):
            raise Refused(f"{attempt}: {rel} is at {got}, not the digest C-REPEAT compared ({pair!r})")
    return {"done": done_rel, "done_sha256": ENDPOINT_FILES[done_rel], "product": f"{attempt}/{product}",
            "product_sha256": product_sha, "side": f"{attempt}/{sfile}", "side_sha256": side_sha,
            "column": f"{attempt}/{column}", "column_sha256": column_sha, "attempt": attempt}


def build(pw: Path) -> tuple[list[dict], list[dict]]:
    main = pinned_json(pw, "main/main-run.json", RECORDS["main/main-run.json"])
    rep = pinned_json(pw, "repeat/repeat-run.json", RECORDS["repeat/repeat-run.json"])
    crep = pinned_json(pw, "repeat/c-repeat.json", RECORDS["repeat/c-repeat.json"])
    want_table = {"path": f"{RECORD_PW}/{TABLE_REL}", "sha256": TABLE_SHA}
    for rec, which, job in ((main, "main", JOBS[0]), (rep, "repeat", JOBS[1])):
        if not (rec.get("schema") == RUN_SCHEMA and rec.get("pass") == which and rec.get("pass_all") is True
                and rec.get("table") == want_table and rec.get("slurm_job") == job):
            raise Refused(f"the {which} record is not a passing {which} pass of job {job} over the bound table")
    if not (crep.get("schema") == CREPEAT_SCHEMA and crep.get("pass") is True):
        raise Refused("c-repeat.json is not a passing C-REPEAT")
    table = pinned_json(pw, TABLE_REL, TABLE_SHA)
    ends = table.get("endpoints")
    names = [obj(e).get("endpoint") for e in ends] if isinstance(ends, list) else []
    if len(names) != N_ENDPOINTS or len(set(names)) != N_ENDPOINTS or not all(
            isinstance(n, str) and cm.NAME.fullmatch(n) for n in names):
        raise Refused(f"the table's endpoints {names} are not {N_ENDPOINTS} plain, unique names")
    for rec, what in ((main, "main"), (rep, "repeat"), (crep, "c-repeat")):
        if sorted(obj(rec.get("endpoints"))) != sorted(names):
            raise Refused(f"the {what} record's endpoints are not the table's")
    jobs = list(JOBS)
    rows, reps = [], []
    for e, name in zip(ends, names):
        m, r, c = obj(main["endpoints"][name]), obj(rep["endpoints"][name]), obj(crep["endpoints"][name])
        nodes = [m.get("node"), r.get("node")]
        if not (step_ok(m) and step_ok(r) and all(isinstance(n, str) and n for n in nodes)
                and nodes[0] != nodes[1] and c.get("pass") is True and c.get("nodes") == nodes
                and c.get("jobs") == jobs and isinstance(c.get("bitwise"), dict)):
            raise Refused(f"{name}: its main and repeat steps, nodes or C-REPEAT row do not all pass")
        ref = obj(e.get("reference"))
        ref_name, ref_sha = ref.get("name"), ref.get("sha256")
        if not (isinstance(ref_name, str) and cm.NAME.fullmatch(ref_name) and ref_name.endswith(".npz")
                and cm.HEX.fullmatch(str(ref_sha))):
            raise Refused(f"{name}: the table's reference {ref!r} is not a plain .npz name with a sha256")
        row = attempt_files(pw, f"main/{name}", ref_name, jobs[0], nodes[0], c["bitwise"], 0)
        rows.append({"member": ref_name, "reference_sha256": ref_sha, **row,
                     "rejected_attempts": "-", "rerun_sha256": "-"})
        wit = attempt_files(pw, f"repeat/{name}", ref_name, jobs[1], nodes[1], c["bitwise"], 1)
        reps.append({"member": ref_name, **{k: wit[k] for k in cm.REPEATS_COLUMNS if k != "member"}})
    return rows, reps


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pw", type=Path, required=True)
    ap.add_argument("--class", dest="cls", required=True, choices=(CLASS,))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        pw = a.pw.resolve()
        if str(pw) != PW_PATH:
            raise Refused(f"{pw} is not run 3's PW {PW_PATH}")
        rows, reps = build(pw)
        a.out.mkdir(parents=True, exist_ok=True)
        man, rep = a.out / "class-manifest.tsv", a.out / "class-repeats.tsv"
        for path, text in ((man, cm.tsv(cm.MANIFEST_SCHEMA, cm.MANIFEST_COLUMNS, rows)),
                           (rep, cm.tsv(cm.REPEATS_SCHEMA, cm.REPEATS_COLUMNS, reps))):
            with path.open("x", encoding="ascii") as fh:
                fh.write(text)
        ms, rs = cm.sha256(man), cm.sha256(rep)
        print(json.dumps({"members": len(rows), "witnesses": len(reps), "manifest": f"{man}:{ms}",
                          "repeats": f"{rep}:{rs}"}))
        print(" ".join(["python3", "-I", "-B", str(cm.VERIFIER), "--class", a.cls, "--manifest", str(man),
                        "--expect-manifest-sha256", ms, "--root", str(pw), "--repeats", str(rep),
                        "--expect-repeats-sha256", rs, "--report", str(a.out / "class-verify.json")]))
        return 0
    except (Refused, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
