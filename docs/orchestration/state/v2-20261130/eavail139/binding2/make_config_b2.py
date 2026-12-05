#!/usr/bin/env python3
"""EAVAIL139 binding 2: write a job config (pilot or production) and protected-list.txt from committed records,
every sha by command, never typed.

Usage: make_config_b2.py {pilot|prod} REPO REPO_HIST OUTDIR
  REPO       a clean checkout at the binding's commit M (driver, patch tool, C-EXACT tool, records)
  REPO_HIST  a clean checkout at c1cba7bfb214a82abde5580c72c9ef3c4704e73f (the dump code, R2)
  OUTDIR     must not exist

Sources (each read here):
- cov2d's 36 protected paths: d2s0e1-20261127/production-config.ready.json, key cov2d_protected_paths;
- the ten omnifiles and their sha256: state/2d-closeout/stageB/diagnostics/copy/SHA256SUMS.active.src;
- C-NULL references: state/s5p/s3-latunfold-tasks.tsv, --expect-npz-sha256 per endpoint;
- of_inputs_5d.npz's recorded sha256: sf1 manifest/inputs-sha256.txt line 1 (as binding 1);
- runEventLoopMC_MEFHC.root's: stageB/evidence/b-flux/flux_files.json, which must equal re1_env.sh's FLUX_SHA;
- the CV omnifile's (C-EXACT): eavail_step0.py's OMNI_SHA, which must equal mp2_s1_dump.py's OMNI5D_SHA;
- code shas: the files in REPO and REPO_HIST; each tree's local import closure by an AST walk.
"""
import ast
import hashlib
import json
import os
import re
import subprocess
import sys

P = "/pscratch/sd/j/josephrb"
HIST = "c1cba7bfb214a82abde5580c72c9ef3c4704e73f"
ENV_PREFIX = "/global/homes/j/josephrb/.conda/envs/root_6_28"      # the env the job script activates
PYTHON = ENV_PREFIX + "/bin/python3"
ND = f"{P}/MINERvA-OmniFold/nd-unfolding"
OFI = f"{ND}/of_inputs_5d.npz"
MCFILE = f"{P}/MINERvA-OmniFold/2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root"
CVOMNI = f"{ND}/runEventLoopOmniFold_5D_MEFHC.root"
CFSDIR = "/global/cfs/cdirs/m3246/josephrb/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged"
PROTECTED_JSON = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/d2s0e1-20261127/"
                  "production-config.ready.json")
SF1 = "docs/orchestration/state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt"
ACTIVE = "docs/orchestration/state/2d-closeout/stageB/diagnostics/copy/SHA256SUMS.active.src"
LATUNF = "docs/orchestration/state/s5p/s3-latunfold-tasks.tsv"
FLUXJ = "docs/orchestration/state/2d-closeout/stageB/evidence/b-flux/flux_files.json"
RE1ENV = "docs/orchestration/state/2d-closeout/stageF/methods/re1/run2/launch/re1_env.sh"
STEP0 = "docs/orchestration/state/eavail-switch-pricing-20261031/step0/eavail_step0.py"
MP2 = "measurement-paper/phase1/mp2/mp2_s1_dump.py"
BINDING = "docs/orchestration/state/v2-20261130/eavail139/binding2"
ENDPOINTS = [f"{b}_{k}" for b in ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA",
                                  "Muon_Energy_MINOS") for k in (0, 1)]
PILOT = "BeamAngleX_1"            # the first line of s3-latdump-tasks.tsv, a c1cba7bf product
ROOTS_M = ["nd-unfolding/eavail139_patch.py", f"{BINDING}/eavail139_cexact.py", f"{BINDING}/eavail139_b2_job.py"]
ROOTS_H = ["nd-unfolding/s5p_input_dumps.py"]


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


def records(repo):
    active = {}
    for line in open(os.path.join(repo, ACTIVE)):
        sha, name = line.split()
        m = re.fullmatch(r"runEventLoopOmniFold_5D_MEFHC_active_(.+)\.root", name)
        if not m or len(sha) != 64:
            sys.exit(f"REFUSED: bad SHA256SUMS.active.src line {line!r}")
        if m.group(1) in active:
            sys.exit(f"REFUSED: endpoint {m.group(1)} appears twice in SHA256SUMS.active.src")
        active[m.group(1)] = (name, sha)
    ref = {}
    for line in open(os.path.join(repo, LATUNF)):
        if line.startswith("#"):
            continue
        f = line.rstrip("\n").split("\t")
        name = f[0].removeprefix("latunf_")
        if name in ref:
            sys.exit(f"REFUSED: endpoint {name} appears twice in s3-latunfold-tasks.tsv")
        ref[name] = f[f.index("--expect-npz-sha256") + 1]
    if sorted(active) != sorted(ENDPOINTS) or sorted(ref) != sorted(ENDPOINTS):
        sys.exit(f"REFUSED: endpoint sets differ: active {sorted(active)} ref {sorted(ref)}")
    ofi = [l.split()[0] for l in open(os.path.join(repo, SF1)) if l.split()[1:2] == [OFI]]
    if len(ofi) != 1:
        sys.exit(f"REFUSED: {OFI} is recorded {len(ofi)} times in sf1")
    mc1 = json.load(open(os.path.join(repo, FLUXJ)))["files"][MCFILE]
    mc2 = re.search(r"FLUX_SHA=([0-9a-f]{64})", open(os.path.join(repo, RE1ENV)).read()).group(1)
    if mc1 != mc2:
        sys.exit("REFUSED: the two records of runEventLoopMC_MEFHC.root disagree")
    o1 = re.search(r'OMNI_SHA = "([0-9a-f]{64})"', open(os.path.join(repo, STEP0)).read()).group(1)
    o2 = re.search(r'OMNI5D_SHA\s*=\s*"([0-9a-f]{64})"', open(os.path.join(repo, MP2)).read()).group(1)
    if o1 != o2:
        sys.exit("REFUSED: the two records of the CV omnifile disagree")
    return active, ref, ofi[0], mc1, o1


def endpoint_steps(e, ns, active, ref, deploy, hist, pl, opener):  # noqa: ARG001
    out, stage = f"{ns}/out", f"{ns}/stage"
    name, sha = active[e]
    staged = f"{stage}/{name}"
    lat, bkg, v2 = f"{out}/lat_{e}.npz", f"{out}/lat_{e}_bkg.npz", f"{out}/lat_{e}_v2.npz"
    tool, cx = f"{deploy}/nd-unfolding/eavail139_patch.py", f"{deploy}/{BINDING}/eavail139_cexact.py"
    return [
        {"name": f"stage-{e}", "kind": "stage", "src": f"{CFSDIR}/{name}", "dst": staged, "sha256": sha,
         "outputs": [staged]},
        {"name": f"dump-{e}", "kind": "dump", "tool": f"{hist}/nd-unfolding/s5p_input_dumps.py",
         "tool_cwd": f"{hist}/nd-unfolding",
         "argv": ["lateral", "--omnifile", staged, "--cv-npz", f"{stage}/of_inputs_5d.npz",
                  "--mcfile", f"{stage}/runEventLoopMC_MEFHC.root", "--out", lat, "--out-bkg", bkg],
         "inputs": [staged], "outputs": [lat, bkg]},
        {"name": f"cnull-{e}", "kind": "cnull", "npz": lat, "expect_sha256": ref[e]},
        {"name": f"bkg-{e}", "kind": "bkgrec", "bkg": bkg, "npz": lat, "out_json": f"{out}/lat_{e}_bkg.arrays.json",
         "outputs": [f"{out}/lat_{e}_bkg.arrays.json"]},
        {"name": f"patch-{e}", "kind": "tool", "tool": tool, "tool_cwd": f"{deploy}/nd-unfolding",
         "argv": ["npz", "--dump", lat, "--omnifile", staged, "--rows", "current", "--out", v2,
                  "--protected-list", pl, "--pins", f"{out}/pins-patch-{e}.json"],
         "pins": {lat: ref[e]}, "pins_file": f"{out}/pins-patch-{e}.json",
         "inputs": [lat, staged], "outputs": [v2], "receipt": f"{v2}.eavail139.json", "out_field": "out_sha256",
         "exempt_root_inputs": [staged]},
        {"name": f"cexact-{e}", "kind": "tool", "tool": cx, "tool_cwd": f"{deploy}/{BINDING}",
         "argv": ["--lateral", staged, "--cv", CVOMNI, "--cv-sha256", "__CVOMNI_SHA__",
                  "--out", f"{out}/cexact-{e}.json"],
         "inputs": [staged, CVOMNI], "receipt": f"{out}/cexact-{e}.json", "require_verdict": "EQUAL"},
        {"name": f"unstage-{e}", "kind": "unstage", "path": staged, "of_step": f"stage-{e}"},
    ]


def main(argv):
    if len(argv) != 4 or argv[0] not in ("pilot", "prod"):
        sys.exit(__doc__)
    mode, repo, repo_h, outdir = argv
    clean_at(repo)
    clean_at(repo_h, HIST)
    if os.path.exists(outdir):
        sys.exit(f"REFUSED: {outdir} exists")
    prot = protected(repo)
    active, ref, ofi_sha, mc_sha, cvomni_sha = records(repo)
    root = f"{P}/eav139-b2-{mode}"                  # the job's root; each endpoint runs in root/<E> (its own NS)
    for q in prot:
        if related(root, q):
            sys.exit(f"REFUSED: the namespace root {root} is related to the protected path {q}")
    deploy, hist = f"{root}/deploy", f"{root}/deploy-hist"
    pl = f"{deploy}/{BINDING}/protected-list.txt"
    eps = [PILOT] if mode == "pilot" else [e for e in ENDPOINTS if e != PILOT]
    os.makedirs(outdir)
    plf = os.path.join(outdir, "protected-list.txt")
    with open(plf, "w") as f:
        f.write("# cov2d_protected_paths from " + PROTECTED_JSON + "\n" + "\n".join(prot) + "\n")
    code = {f"{deploy}/{r}": sha256(os.path.join(repo, r)) for r in closure(repo, ROOTS_M)}
    code.update({f"{hist}/{r}": sha256(os.path.join(repo_h, r)) for r in closure(repo_h, ROOTS_H)})
    opener = root_opener(repo)
    names = []
    for e in eps:
        ns = f"{root}/{e}"
        stage, out = f"{ns}/stage", f"{ns}/out"
        tool = f"{deploy}/nd-unfolding/eavail139_patch.py"
        steps = [
            {"name": "copy-cv", "kind": "tool", "tool": tool, "tool_cwd": f"{deploy}/nd-unfolding",
             "argv": ["copy", "--src", OFI, "--dst", f"{stage}/of_inputs_5d.npz", "--sha256", ofi_sha,
                      "--protected-list", pl],
             "inputs": [OFI], "outputs": [f"{stage}/of_inputs_5d.npz"],
             "receipt": f"{stage}/of_inputs_5d.npz.eavail139.json", "out_field": "sha256", "protected_reads": [OFI]},
            {"name": "copy-mc", "kind": "tool", "tool": tool, "tool_cwd": f"{deploy}/nd-unfolding",
             "argv": ["copy", "--src", MCFILE, "--dst", f"{stage}/runEventLoopMC_MEFHC.root", "--sha256", mc_sha,
                      "--protected-list", pl],
             "inputs": [MCFILE], "outputs": [f"{stage}/runEventLoopMC_MEFHC.root"],
             "receipt": f"{stage}/runEventLoopMC_MEFHC.root.eavail139.json", "out_field": "sha256",
             "protected_reads": [MCFILE]},
        ] + endpoint_steps(e, ns, active, ref, deploy, hist, pl, opener)
        v2 = f"{out}/lat_{e}_v2.npz"
        steps.append({"name": "check", "kind": "tool", "tool": tool, "tool_cwd": f"{deploy}/nd-unfolding",
                      "argv": ["check", "--target-mev", "139.57", "--pins", f"{out}/pins-check.json", v2],
                      "pins": {v2: {"from_step": f"patch-{e}", "field": "out_sha256"}},
                      "consumes": [{"step": f"patch-{e}", "field": "out", "out": v2}],
                      "pins_file": f"{out}/pins-check.json", "inputs": [v2]})
        for s_ in steps:
            s_["argv"] = [cvomni_sha if x == "__CVOMNI_SHA__" else x for x in s_.get("argv", [])]
        cfg = {"schema": "eavail139-b2/1", "pilot": mode == "pilot", "endpoint": e, "hist": HIST,
               "python": PYTHON, "env_prefix": ENV_PREFIX, "python_version": "3.11.14", "compute_host_prefix": "nid", "pscratch_root": P,
               "ns": ns, "out": out, "stage_dir": stage, "cfs_dir": CFSDIR, "deploy": deploy, "deploy_hist": hist,
               "protected": prot, "protected_list_file": pl, "protected_list_sha256": sha256(plf),
               "root_opener": opener, "code": code, "steps": steps,
               "env": {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                       "PYTHONDONTWRITEBYTECODE": "1"},
               "records": {"active": ACTIVE, "c_null": LATUNF, "ofi": SF1, "mcfile": [FLUXJ, RE1ENV],
                           "cv_omnifile": [STEP0, MP2]}}
        name = f"config-{mode}-{e}.json"
        with open(os.path.join(outdir, name), "w") as f:
            json.dump(cfg, f, indent=1, sort_keys=True)
            f.write("\n")
        names.append(name)
    print(f"wrote {len(names)} config(s) for {mode} under {root}: {' '.join(names)}; and protected-list.txt")


if __name__ == "__main__":
    main(sys.argv[1:])
