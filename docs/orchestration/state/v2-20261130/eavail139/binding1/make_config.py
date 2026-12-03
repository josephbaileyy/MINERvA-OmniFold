#!/usr/bin/env python3
"""EAVAIL139 binding 1: write config.json and protected-list.txt from committed records, every sha by command.

Usage: make_config.py REPO OUTDIR      (REPO: a clean checkout at the binding's commit; OUTDIR must not exist)

Sources (each read here, never typed):
- cov2d's 36 protected paths: d2s0e1-20261127/production-config.ready.json, key cov2d_protected_paths;
- the recorded sha256s of of_inputs_5d.npz, bkg_dump.npz and bank_sweep_5d_bkgaware/cv.npz: sf1's
  manifest/inputs-sha256.txt (lines 1, 2 and 110);
- the code files' sha256s: the files in REPO, which the job's pre-flight compares in the deploy clone;
- amendment 2: the three ROOT-opened omnifiles binding 1 declared unprotected (EAVAIL139-BINDING-1.md:66-68), and
  ROOT_OPENER parsed from eavail139_patch.py (never typed). It refuses if any of the three is a protected path or lies under one.
"""
import ast
import hashlib
import json
import os
import sys

P = "/pscratch/sd/j/josephrb"
NS = f"{P}/eav139-b1-run2"      # amendment 2: a new namespace; run1 (job 62433042) is left untouched as evidence
DEPLOY = f"{NS}/deploy"
OUT = f"{NS}/out"
PYTHON = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"     # ibucov_f_decide.py:240
ND = f"{P}/MINERvA-OmniFold/nd-unfolding"
OFI = f"{ND}/of_inputs_5d.npz"
MEFHC = f"{ND}/runEventLoopOmniFold_5D_MEFHC.root"
UFULL = f"{ND}/runEventLoopOmniFold_5D_MEFHC_universes_full.root"
BKGAW = f"{ND}/runEventLoopOmniFold_5D_MEFHC_universes_full_bkgaware.root"
BANK = f"{ND}/bank_sweep_5d_bkgaware"
DET = f"{P}/s5p-20260926/bank_detector"
BKG = f"{P}/s5c-20260924/runs/p2/bkg_dump.npz"
PROTECTED_JSON = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/d2s0e1-20261127/"
                  "production-config.ready.json")
SF1 = "docs/orchestration/state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt"
BINDING = "docs/orchestration/state/v2-20261130/eavail139/binding1"
CODE = ["nd-unfolding/eavail139_patch.py", "nd-unfolding/eavail_pion_mass.py",
        "nd-unfolding/unfold_nd_omnifold_unbinned.py", "nd-unfolding/flux_universe.py",
        "nd-unfolding/seed_offset_policy.py", "nd-unfolding/xsec_nd.py",
        "2d-unfolding/unfold_2d_omnifold_unbinned.py"]      # the tool's local import closure (an AST walk)
FREE_A2 = 100 * 10**9     # >= with_margin(71.58 GB); the login side also checks showquota
FREE_A3 = 10 * 10**9


def protected_clash(paths, prot):
    """The paths that are a protected entry or lie under one (cov2d, 12-02: a file protected only through an ancestor
    directory is protected)."""
    return sorted(p for p in paths if any(p == q or p.startswith(q.rstrip("/") + "/") for q in prot))


def root_opener(repo):
    """The patch tool's ROOT_OPENER string, read from its source by AST: exactly one module-level assignment."""
    tree = ast.parse(open(os.path.join(repo, "nd-unfolding/eavail139_patch.py")).read())
    hits = [n.value.value for n in tree.body if isinstance(n, ast.Assign) and len(n.targets) == 1
            and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "ROOT_OPENER"
            and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)]
    if len(hits) != 1:
        sys.exit(f"REFUSED: ROOT_OPENER is assigned {len(hits)} times in eavail139_patch.py")
    return hits[0]


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def recorded(repo):
    """The sf1 manifest's sha256 for each protected npz this binding loads or copies."""
    want = {OFI: None, BKG: None, f"{BANK}/cv.npz": None}
    for line in open(os.path.join(repo, SF1)):
        parts = line.split()
        if len(parts) == 2 and parts[1] in want:
            if want[parts[1]] is not None:
                sys.exit(f"{parts[1]} is listed twice in {SF1}")
            want[parts[1]] = parts[0]
    missing = [k for k, v in want.items() if v is None]
    if missing:
        sys.exit(f"no recorded sha256 for {missing} in {SF1}")
    return want


def main(argv):
    if len(argv) != 2:
        sys.exit("usage: make_config.py REPO OUTDIR")
    repo, outdir = argv
    os.mkdir(outdir)
    prot = json.load(open(os.path.join(repo, PROTECTED_JSON)))["cov2d_protected_paths"]
    if len(prot) != 36 or len(set(prot)) != 36:
        sys.exit(f"expected 36 distinct protected paths, got {len(prot)}")
    pl_text = "# cov2d_protected_paths from " + PROTECTED_JSON + "\n" + "".join(p + "\n" for p in prot)
    with open(os.path.join(outdir, "protected-list.txt"), "x") as f:
        f.write(pl_text)
    rec = recorded(repo)
    a1_out = f"{OUT}/of_inputs_5d_v2.npz"
    a1_rec = a1_out + ".eavail139.json"
    bank_cv = f"{OUT}/bank_v2/cv.npz"
    pl = f"{DEPLOY}/{BINDING}/protected-list.txt"
    pins = lambda n: f"{OUT}/pins-{n}.json"   # noqa: E731
    steps = [
        {"name": "copy", "argv": ["copy", "--src", BKG, "--dst", f"{OUT}/bkg_dump.npz", "--sha256", rec[BKG],
                                  "--protected-list", pl],
         "inputs": [BKG], "outputs": [f"{OUT}/bkg_dump.npz"], "receipt": f"{OUT}/bkg_dump.npz.eavail139.json",
         "out_field": "sha256", "pins": None, "protected_reads": [BKG]},
        {"name": "A1", "argv": ["npz", "--dump", OFI, "--omnifile", MEFHC, UFULL, "--rows", "legacy", "--out", a1_out,
                                "--protected-list", pl, "--pins", pins("A1")],
         "inputs": [OFI, MEFHC, UFULL], "outputs": [a1_out, pins("A1")], "receipt": a1_rec,
         "out_field": "out_sha256", "pins": {OFI: rec[OFI]}, "pins_file": pins("A1"), "protected_reads": [OFI]},
        {"name": "A2", "argv": ["bank", "--bankdir", BANK, "--omnifile", BKGAW, "--out-dir", f"{OUT}/bank_v2",
                                "--require-free-bytes", str(FREE_A2), "--protected-list", pl, "--pins", pins("A2")],
         "inputs": [BANK, BKGAW], "outputs": [f"{OUT}/bank_v2", pins("A2")],
         "receipt": f"{OUT}/bank_v2/cv.npz.eavail139.json", "out_field": "cv_sha256",
         "pins": {f"{BANK}/cv.npz": rec[f"{BANK}/cv.npz"]}, "pins_file": pins("A2"),
         "protected_reads": [BANK + "/ (its listing and all 701 files: cv.npz loaded, the other 700 copied)"]},
        {"name": "A3", "argv": ["detector", "--detector-dir", DET, "--omnifile", BKGAW, "--npz-v1", OFI, "--npz-v2",
                                a1_out, "--out-dir", f"{OUT}/bank_detector_v2", "--require-free-bytes", str(FREE_A3),
                                "--protected-list", pl, "--pins", pins("A3")],
         "inputs": [DET, BKGAW, OFI, a1_out], "outputs": [f"{OUT}/bank_detector_v2", pins("A3")],
         "receipt": f"{OUT}/bank_detector_v2/detector-dump.json.eavail139.json",
         "out_field": "source_receipt_sha256", "consumes": [{"step": "A1", "out": a1_out}],
         "pins": {a1_out: {"receipt": a1_rec}}, "pins_file": pins("A3"),
         "protected_reads": [DET + "/ (all 33 files)", OFI]},
        {"name": "size", "argv": ["size", "--v1", OFI, "--v2", a1_out, "--pins", pins("size")],
         "inputs": [OFI, a1_out], "outputs": [pins("size")], "consumes": [{"step": "A1", "out": a1_out}],
         "pins": {OFI: rec[OFI], a1_out: {"receipt": a1_rec}}, "pins_file": pins("size"), "protected_reads": [OFI]},
        # the bank's v2 cv.npz too (the director, 12-02): its pin is A2's checked cv_sha256, taken by the driver
        {"name": "check", "argv": ["check", "--target-mev", "139.57", "--pins", pins("check"), a1_out, bank_cv],
         "inputs": [a1_out, bank_cv], "outputs": [pins("check")],
         "consumes": [{"step": "A1", "out": a1_out}, {"step": "A2", "field": "out_dir", "out": f"{OUT}/bank_v2"}],
         "pins": {a1_out: {"receipt": a1_rec}, bank_cv: {"from_step": "A2", "field": "cv_sha256"}},
         "pins_file": pins("check"), "protected_reads": []},
    ]
    roots = [MEFHC, UFULL, BKGAW]
    clash = protected_clash(roots, prot)
    if clash:
        sys.exit(f"REFUSED: a declared ROOT input is a protected path: {clash}")
    cfg = {"schema": "eavail139-b1/2", "ns": NS, "out": OUT, "deploy": DEPLOY, "pscratch_root": P,
           "compute_host_prefix": "nid", "python": PYTHON, "python_version": "3.11.14", "tool": f"{DEPLOY}/nd-unfolding/eavail139_patch.py",
           "tool_cwd": f"{DEPLOY}/nd-unfolding",
           "env": {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                   "PYTHONDONTWRITEBYTECODE": "1"},
           "protected": prot, "protected_list_file": pl, "protected_list_sha256": hashlib.sha256(pl_text.encode()).hexdigest(),
           "code": {f"{DEPLOY}/{c}": sha(os.path.join(repo, c)) for c in CODE},
           "recorded_sha256_source": SF1, "protected_source": PROTECTED_JSON, "steps": steps,
           "root_unprotected_inputs": roots, "root_opener": root_opener(repo)}
    with open(os.path.join(outdir, "config.json"), "x") as f:
        f.write(json.dumps(cfg, indent=1) + "\n")
    print(json.dumps({"config_sha256": sha(os.path.join(outdir, "config.json")),
                      "protected_list_sha256": cfg["protected_list_sha256"], "steps": [s["name"] for s in steps]}))


if __name__ == "__main__":
    main(sys.argv[1:])
