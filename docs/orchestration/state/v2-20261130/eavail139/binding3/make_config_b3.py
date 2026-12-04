#!/usr/bin/env python3
"""EAVAIL139 binding 3: write the P job's four family configs (CV unit, MP-1, 5B, RE-1) and protected-list.txt from
committed records, every sha by command, never typed.

Usage: make_config_b3.py REPO OUTDIR      (REPO: a clean checkout at the binding's commit M; OUTDIR must not exist)

Records read here:
- cov2d's 36 protected paths: d2s0e1-20261127/production-config.ready.json (as bindings 1 and 2);
- every reused dump and omnifile, with sha256 and size: the EAVAIL139 inventory, run-20261201/inventory.jsonl;
- binding 1 run2's A1 (the 5D CV unit's patched member): fetch-run2-20261203/manifest.txt;
- F0 (runEventLoopMC_MEFHC.root, the re-dumps' --mcfile, route (A)): stageB flux_files.json = re1_env.sh FLUX_SHA;
- code shas: the files in REPO, and the import closure by an AST walk (binding 2's make_config_b2.closure).

Each family's chain: verify its reused inputs (condition (b)) -> copy F0 (route (A)) -> the equivalence unit (patch the
member, re-dump it at 139.57 through D4, compare: binding 3 section 1b) -> patch the remaining members -> check. The
unit runs FIRST; a family driver STOPs at its first failure, and the four drivers run concurrently (PAR = 4), so a
failing family stops only itself.
"""
import json
import os
import sys

import ast
import hashlib
import re
import subprocess

P = "/pscratch/sd/j/josephrb"
ROOT = f"{P}/eav139-b3-p"
INV = "docs/orchestration/state/v2-20261130/eavail139/inventory/run-20261201/inventory.jsonl"
B1MAN = "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/manifest.txt"
BINDING = "docs/orchestration/state/v2-20261130/eavail139/binding3"
ND = f"{P}/MINERvA-OmniFold/nd-unfolding"
A1 = f"{P}/eav139-b1-run2/out/of_inputs_5d_v2.npz"
CVOMNI = f"{ND}/runEventLoopOmniFold_5D_MEFHC.root"
MP1 = f"{P}/measurement-paper/phase1/mp1/s1"
B5 = f"{P}/fd-ct-5b-20261030"
RE1 = f"{P}/methods-paper/re1-20261022/out"
OMNI3D = f"{P}/MINERvA-OmniFold/3d-unfolding/runEventLoopOmniFold_MEFHC_3D.root"
OMNI4D = f"{P}/MINERvA-OmniFold/nd-unfolding/runEventLoopOmniFold_4D_MEFHC.root"
MP1_VARIANTS = ["em_p1", "zero", "proton_m1", "proton_p1", "meson_m1", "meson_p1", "em_m1", "other_m1", "other_p1",
                "xtalk_m1", "xtalk_p1"]                       # em_p1 first: it is the unit member
# ALL too, against its OWN merge (the director, 2026-12-04): the 5B ALL merge and MP-1's zero merge are different
# bytes, so MP-1 zero's patch is not ALL's; 2f then compares the two independent patches (binding 3 section 3)
B5_PERIODS = ["PA", "PB", "PC", "ALL"]
ROOTS_M = ["nd-unfolding/eavail139_patch.py", "nd-unfolding/nn_dump_inputs.py", f"{BINDING}/eavail139_equiv.py",
           f"{BINDING}/eavail139_b3_job.py"]


ENV_PREFIX = "/global/homes/j/josephrb/.conda/envs/root_6_28"      # the env the job script activates
PYTHON = ENV_PREFIX + "/bin/python3"
PROTECTED_JSON = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/d2s0e1-20261127/"
                  "production-config.ready.json")
FLUXJ = "docs/orchestration/state/2d-closeout/stageB/evidence/b-flux/flux_files.json"
RE1ENV = "docs/orchestration/state/2d-closeout/stageF/methods/re1/run2/launch/re1_env.sh"
MCFILE = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root"


# helpers carried verbatim from binding 2's make_config_b2.py (its branch is not on this one)
def root_opener(repo):
    """The patch tool's ROOT_OPENER string, read from its source by AST: exactly one module-level assignment."""
    tree = ast.parse(open(os.path.join(repo, "nd-unfolding/eavail139_patch.py")).read())
    hits = [n.value.value for n in tree.body if isinstance(n, ast.Assign) and len(n.targets) == 1
            and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "ROOT_OPENER"
            and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)]
    if len(hits) != 1:
        sys.exit(f"REFUSED: ROOT_OPENER is assigned {len(hits)} times in eavail139_patch.py")
    return hits[0]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def clean_at(repo, want=None):
    head = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    st = subprocess.run(["git", "-C", repo, "status", "--porcelain"], capture_output=True, text=True, check=True).stdout
    if st.strip():
        sys.exit(f"REFUSED: {repo} is dirty")
    if want and head != want:
        sys.exit(f"REFUSED: {repo} is at {head}, not {want}")
    return head


def closure(repo, roots):
    """Local import closure: modules found as nd-unfolding/<m>.py or 2d-unfolding/<m>.py, from each root's imports."""
    dirs = ["nd-unfolding", "2d-unfolding"]
    seen, todo = set(), list(roots)
    while todo:
        rel = todo.pop()
        if rel in seen:
            continue
        seen.add(rel)
        tree = ast.parse(open(os.path.join(repo, rel)).read())
        names = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                names.update(a.name.split(".")[0] for a in n.names)
            elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                names.add(n.module.split(".")[0])
        for m in sorted(names):
            for d in dirs:
                cand = f"{d}/{m}.py"
                if os.path.isfile(os.path.join(repo, cand)):
                    todo.append(cand)
                    break
    return sorted(seen)


def protected(repo):
    d = json.load(open(os.path.join(repo, PROTECTED_JSON)))
    prot = d["cov2d_protected_paths"]
    if len(prot) != 36 or len(set(prot)) != 36:
        sys.exit(f"REFUSED: {len(prot)} protected paths, not 36 distinct")
    return prot


def related(p, q):
    return p == q or p.startswith(q.rstrip("/") + "/") or q.startswith(p.rstrip("/") + "/")


def mc_sha(repo):
    """runEventLoopMC_MEFHC.root's sha256 by two independent records (binding 2's rule); refuse if they disagree."""
    mc1 = json.load(open(os.path.join(repo, FLUXJ)))["files"][MCFILE]
    mc2 = re.search(r"FLUX_SHA=([0-9a-f]{64})", open(os.path.join(repo, RE1ENV)).read()).group(1)
    if mc1 != mc2:
        sys.exit("REFUSED: the two records of runEventLoopMC_MEFHC.root disagree")
    return mc1


def inventory(repo):
    """{absolute path: (sha256, size)} for every file entry of the inventory."""
    out = {}
    for line in open(os.path.join(repo, INV)):
        d = json.loads(line)
        p = str(d.get("path", ""))
        ents = d.get("entries")
        if ents:
            for k, v in ents.items():
                if len(str(v.get("sha256") or "")) == 64:
                    out[f"{p}/{k}"] = (v["sha256"], v["stat"]["size"])
        elif len(str(d.get("sha256") or "")) == 64:
            out[p] = (d["sha256"], d["stat"]["size"])
    return out


def pin(inv, path):
    if path not in inv:
        sys.exit(f"REFUSED: {path} has no sha256 in the inventory")
    return inv[path][0]


def a1_pin(repo):
    rows = [l.split("\t") for l in open(os.path.join(repo, B1MAN)) if l.strip()]
    hits = [r[2].strip() for r in rows if r[0].endswith("/out/of_inputs_5d_v2.npz")]
    if len(hits) != 1:
        sys.exit("REFUSED: A1 is not recorded exactly once in binding 1's fetch manifest")
    return hits[0]


def family(name, ns, deploy, pl, opener, units, patches, mc_sha, reused):
    """units: [(member, dump_or_A1, omnifile, axes, rows_or_None, align)] ; patches: [(member, dump, omnifile, rows)]."""
    out, stage = f"{ns}/out", f"{ns}/stage"
    tool = f"{deploy}/nd-unfolding/eavail139_patch.py"
    steps = []
    for i, (p_, sha) in enumerate(reused):
        # a neutral step name: a file name here reads as a citation to the receipt checks (the path is in "path")
        steps.append({"name": f"verify-{i:02d}", "kind": "verify", "path": p_, "sha256": sha})
    mcdst = f"{stage}/runEventLoopMC_MEFHC.root"
    mcsrc = f"{P}/MINERvA-OmniFold/2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root"
    steps.append({"name": "copy-mc", "kind": "tool", "tool": tool, "tool_cwd": f"{deploy}/nd-unfolding",
                  "argv": ["copy", "--src", mcsrc, "--dst", mcdst, "--sha256", mc_sha, "--protected-list", pl],
                  "inputs": [mcsrc], "outputs": [mcdst], "receipt": f"{mcdst}.eavail139.json", "out_field": "sha256",
                  "protected_reads": [mcsrc]})
    v2s = []

    def patch_step(member, dump, omni, rows, dump_sha):
        v2 = f"{out}/{member}_v2.npz"
        v2s.append((member, v2))
        return {"name": f"patch-{member}", "kind": "tool", "tool": tool, "tool_cwd": f"{deploy}/nd-unfolding",
                "argv": ["npz", "--dump", dump, "--omnifile", omni, "--rows", rows, "--out", v2,
                         "--protected-list", pl, "--pins", f"{out}/pins-patch-{member}.json"],
                "pins": {dump: dump_sha}, "pins_file": f"{out}/pins-patch-{member}.json",
                "inputs": [dump, omni], "outputs": [v2], "receipt": f"{v2}.eavail139.json", "out_field": "out_sha256",
                "exempt_root_inputs": [omni]}

    shas = dict(reused)
    for member, src, omni, axes, rows, align in units:
        if rows is not None:                                  # patch the unit's member first
            steps.append(patch_step(member, src, omni, rows, shas[src]))
            patched = f"{out}/{member}_v2.npz"
            consumes = [{"step": f"patch-{member}", "field": "out", "out": patched}]
            psha = {"from_step": f"patch-{member}", "field": "out_sha256"}
        else:                                                 # the 5D CV unit: the patched member is binding 1's A1
            patched, consumes, psha = src, [], shas[src]
        red = f"{out}/{member}_redump139.npz"
        steps.append({"name": f"redump-{member}", "kind": "redump", "tool": f"{deploy}/nd-unfolding/nn_dump_inputs.py",
                      "tool_cwd": f"{deploy}/nd-unfolding",
                      "argv": ["--omnifile", omni, "--mcfile", mcdst, "--axes", axes, "--out", red,
                               "--eavail-pion-mass-mev", "139.57"]})
        argv = ["--patched", patched, "--patched-sha256", "__PATCHED_SHA__", "--redump", red,
                "--redump-sha256", "__REDUMP_SHA__", "--omnifile", omni, "--out", f"{out}/equiv-{member}.json",
                "--protected-list", pl]
        if align:
            argv.append("--align-sentinels")
        steps.append({"name": f"equiv-{member}", "kind": "tool", "tool": f"{deploy}/{BINDING}/eavail139_equiv.py",
                      "tool_cwd": f"{deploy}/{BINDING}", "argv": argv, "receipt": f"{out}/equiv-{member}.json",
                      "inputs": [patched, red, omni],
                      "require_verdict": "PASS", "unit": {"patched_sha": psha, "redump_from": f"redump-{member}"},
                      "consumes": consumes, "exempt_root_inputs": [omni]})
    for member, dump, omni, rows in patches:
        steps.append(patch_step(member, dump, omni, rows, shas[dump]))
    if v2s:
        steps.append({"name": "check", "kind": "tool", "tool": tool, "tool_cwd": f"{deploy}/nd-unfolding",
                      "argv": ["check", "--target-mev", "139.57", "--pins", f"{out}/pins-check.json"] + [v for _, v in v2s],
                      "pins": {v: {"from_step": f"patch-{m}", "field": "out_sha256"} for m, v in v2s},
                      "consumes": [{"step": f"patch-{m}", "field": "out", "out": v} for m, v in v2s],
                      "pins_file": f"{out}/pins-check.json", "inputs": [v for _, v in v2s]})
    return steps


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    repo, outdir = argv
    clean_at(repo)
    if os.path.exists(outdir):
        sys.exit(f"REFUSED: {outdir} exists")
    prot = protected(repo)
    inv = inventory(repo)
    a1 = a1_pin(repo)
    mcsha = mc_sha(repo)                              # binding 2's two-record check of runEventLoopMC_MEFHC.root
    for q in prot:
        if related(ROOT, q):
            sys.exit(f"REFUSED: {ROOT} is related to the protected path {q}")
    deploy = f"{ROOT}/deploy"
    pl = f"{deploy}/{BINDING}/protected-list.txt"
    opener = root_opener(repo)
    fams = {}
    # 1. the 5D CV unit (binding 1's family): A1 against a fresh D4 re-dump of the CV omnifile
    reused = [(A1, a1), (CVOMNI, pin(inv, CVOMNI))]
    fams["cv"] = (reused, [("cv5d", A1, CVOMNI, "eavail,q3,W", None, True)], [])
    # 2. MP-1 lateral: unit em_p1, then the other ten
    reused = []
    for v in MP1_VARIANTS:
        for p_ in (f"{MP1}/lateral/lat_{v}.npz", f"{MP1}/merged/runEventLoopOmniFold_5D_MEFHC_{v}.root"):
            reused.append((p_, pin(inv, p_)))
    unit = [("mp1_em_p1", f"{MP1}/lateral/lat_em_p1.npz", f"{MP1}/merged/runEventLoopOmniFold_5D_MEFHC_em_p1.root",
             "eavail,q3,W", "current", False)]
    rest = [(f"mp1_{v}", f"{MP1}/lateral/lat_{v}.npz", f"{MP1}/merged/runEventLoopOmniFold_5D_MEFHC_{v}.root", "current")
            for v in MP1_VARIANTS[1:]]
    fams["mp1"] = (reused, unit, rest)
    # 3. 5B periods: unit PA, then PB and PC
    reused = []
    for x in B5_PERIODS:
        for p_ in (f"{B5}/dumps/lat_{x}.npz", f"{B5}/merged/runEventLoopOmniFold_5D_{x}_zero.root"):
            reused.append((p_, pin(inv, p_)))
    unit = [("b5_PA", f"{B5}/dumps/lat_PA.npz", f"{B5}/merged/runEventLoopOmniFold_5D_PA_zero.root", "eavail,q3,W",
             "current", False)]
    rest = [(f"b5_{x}", f"{B5}/dumps/lat_{x}.npz", f"{B5}/merged/runEventLoopOmniFold_5D_{x}_zero.root", "current")
            for x in B5_PERIODS[1:]]
    fams["b5"] = (reused, unit, rest)
    # 4. RE-1: unit 3D (axes eavail), then 4D (axes eavail,q3)
    reused = [(f"{RE1}/3d/of_inputs_3d.npz", pin(inv, f"{RE1}/3d/of_inputs_3d.npz")), (OMNI3D, pin(inv, OMNI3D)),
              (f"{RE1}/4d/of_inputs_4d.npz", pin(inv, f"{RE1}/4d/of_inputs_4d.npz")), (OMNI4D, pin(inv, OMNI4D))]
    unit = [("re1_3d", f"{RE1}/3d/of_inputs_3d.npz", OMNI3D, "eavail", "current", False)]
    rest = [("re1_4d", f"{RE1}/4d/of_inputs_4d.npz", OMNI4D, "current")]
    fams["re1"] = (reused, unit, rest)

    code = {f"{deploy}/{r}": sha256(os.path.join(repo, r)) for r in closure(repo, ROOTS_M)}
    os.makedirs(outdir)
    plf = os.path.join(outdir, "protected-list.txt")
    with open(plf, "w") as f:
        f.write("# cov2d_protected_paths from " + PROTECTED_JSON + "\n" + "\n".join(prot) + "\n")
    names = []
    for fam, (reused, units, rest) in fams.items():
        ns = f"{ROOT}/{fam}"
        for q, _ in reused:
            for r in prot:
                if related(q, r):
                    sys.exit(f"REFUSED: the reused input {q} is related to the protected path {r}")
        steps = family(fam, ns, deploy, pl, opener, units, rest, mcsha, reused)
        cfg = {"schema": "eavail139-b3/1", "pilot": False, "env_check": "record", "env_prefix": ENV_PREFIX, "family": fam, "python": PYTHON,
               "python_version": "3.11.14",
               "compute_host_prefix": "nid", "pscratch_root": P, "ns": ns, "out": f"{ns}/out", "stage_dir": f"{ns}/stage",
               "cfs_dir": "/nonexistent-no-cfs-in-binding-3", "deploy": deploy, "protected": prot,
               "protected_list_file": pl, "protected_list_sha256": sha256(plf), "root_opener": opener,
               "reused_unprotected": [q for q, _ in reused], "code": code, "steps": steps,
               "env": {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                       "PYTHONDONTWRITEBYTECODE": "1", "EAV139_ND": f"{deploy}/nd-unfolding"},
               "records": {"inventory": INV, "a1": B1MAN, "mcfile": [FLUXJ, RE1ENV]}}
        name = f"config-p-{fam}.json"
        with open(os.path.join(outdir, name), "w") as f:
            json.dump(cfg, f, indent=1, sort_keys=True)
            f.write("\n")
        names.append(name)
    print(f"wrote {len(names)} family configs under {ROOT}: {' '.join(names)}; and protected-list.txt")


if __name__ == "__main__":
    main(sys.argv[1:])
