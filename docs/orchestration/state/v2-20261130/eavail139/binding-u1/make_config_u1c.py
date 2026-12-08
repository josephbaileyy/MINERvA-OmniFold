#!/usr/bin/env python3
"""EAVAIL139 binding U1, U-C (2b): write the three U-C jobs' lane configs from committed records.

Usage: make_config_u1c.py REPO OUTDIR      (REPO: a clean checkout at the binding's commit M; OUTDIR new)

2b is S1's production and seed block (the v1 declaration's order 2b; the director adopted option A, 2026-12-08: its
own U job on U1's pattern, binding 1 run2's inputs only). It reproduces the historical job shapes, one job per
historical job, one lane per historical task line (EAVAIL139-BINDING-U1.md section 9):

- uc1 = S1 P1 (job 60233152): s1/tasks-prod.tsv lines s1_prod_0-7;
- uc2 = S1 P2 (job 60233153): s1_prod_8-15;
- uc3 = the S1 seed block (job 60233154): s1/tasks-seed.tsv lines 0-7.

Every row is the historical one with only input paths, pins and the output directory changed (make_config_u1's
retarget). Each lane first re-makes its own B5 against A1 (U-A's rule, read u1-r1 BLOCKER 2). Each producer runs at
the S1 deploy's pin, d5617470, the deploy that ran all three historical jobs (each job's first timing line names it,
s1/receipts-S1/logs/s1{prodA,prodB,seed}_*.out:1). The task tables must be byte-identical to that deploy's copies, as
its deploy.log records them. The pins of A1, bank_v2, bank_detector_v2, the CV omnifile and F_u are U-A's
(make_config_u1.pins), read from committed records and never typed.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_config_u1 as mu1  # noqa: E402

mb3 = mu1.mb3
P = mu1.P
S1 = "docs/orchestration/state/measurement-paper/5d-community-20261024/s1"
TASKS = {"prod": f"{S1}/tasks-prod.tsv", "seed": f"{S1}/tasks-seed.tsv"}
DEPLOY_LOG = f"{S1}/receipts-S1/logs/deploy.log"
DEPLOY_HIST = "/pscratch/sd/j/josephrb/s1-20261024/deploy/d5617470"
JOB_LOGS = {"uc1": f"{S1}/receipts-S1/logs/s1prodA_60233152.out", "uc2": f"{S1}/receipts-S1/logs/s1prodB_60233153.out",
            "uc3": f"{S1}/receipts-S1/logs/s1seed_60233154.out"}
S1_PIN = "d5617470"
PINS = {"s5p_numerics.py": S1_PIN, "s5p_universe.py": S1_PIN, "s5c_dump_bkg.py": "fc8d1ee8"}
JOBS = {"uc1": ("prod", [f"s1_prod_{i}" for i in range(0, 8)]),
        "uc2": ("prod", [f"s1_prod_{i}" for i in range(8, 16)]),
        "uc3": ("seed", [f"s1_seed{s}_{h}" for s in (45, 48, 51, 54) for h in (0, 1)])}
ROOTS = {j: f"{P}/eav139-{j.replace('uc', 'u1c')}" for j in JOBS}     # /pscratch/.../eav139-u1c1 .. -u1c3


def sha256_text(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


def deploy_pin(repo):
    """the S1 deploy: its HEAD (deploy.log:2) and its task-table shas; each historical job ran from it"""
    lines = open(os.path.join(repo, DEPLOY_LOG)).read().splitlines()
    m = re.fullmatch(r"HEAD ([0-9a-f]{40})", lines[1]) if len(lines) > 1 else None
    if not m or not m.group(1).startswith(S1_PIN):
        sys.exit(f"REFUSED: {DEPLOY_LOG}:2 is not the S1 deploy's HEAD {S1_PIN}")
    head = m.group(1)
    for job, log in JOB_LOGS.items():
        first = open(os.path.join(repo, log)).readline()
        if f" deploy={DEPLOY_HIST} pin={head} " not in first:
            sys.exit(f"REFUSED: {log}:1 does not name the S1 deploy at {head}")
    for kind, rel in TASKS.items():
        want = [l.split()[0] for l in lines if re.fullmatch(rf"[0-9a-f]{{64}}  {re.escape(DEPLOY_HIST)}/{re.escape(rel)}", l)]
        got = mb3.sha256(os.path.join(repo, rel))
        if want != [got]:
            sys.exit(f"REFUSED: {rel} (sha256 {got}) is not the S1 deploy's copy {want}")
    return head


def rows(repo):
    """{name: (entry, argv)} for every U-C task row, from the historical tables"""
    out = {}
    for rel in TASKS.values():
        for line in open(os.path.join(repo, rel)).read().splitlines():
            f = line.split("\t")
            if f[0].startswith(("s1_prod_", "s1_seed")):
                if f[0] in out:
                    sys.exit(f"REFUSED: {f[0]} appears twice")
                out[f[0]] = (f[1], f[2:])
    want = sorted(t for _, names in JOBS.values() for t in names)
    if sorted(out) != want:
        sys.exit(f"REFUSED: the historical rows found are {sorted(out)}")
    return out


def universe_files(u, a):
    """(input files, input dirs, must-be-absent files, product tags) for one s5p_universe row's universes, as the
    pinned loader opens them (s5p_universe @d5617470:86, 184, 221)"""
    files, dirs, absent, tags = [f"{mu1.BANK}/cv.npz"], [mu1.BANK], [], []
    det = "--weights-dir" in a
    if det:
        dirs.append(mu1.DET)
    for item in u.split(","):
        band, _, idx = item.partition(":")
        if not band or not idx.isdigit():
            sys.exit(f"REFUSED: universe {item!r}")
        tag = f"{band}_{idx}"
        if det:
            files += [f"{mu1.DET}/{tag}_{k}.npy" for k in ("wt", "wr", "denom_nd", "bkgw")]
        else:
            files += [f"{mu1.BANK}/{tag}_{k}.npy" for k in ("wt", "wr", "tdw", "bkgw")]
            absent.append(f"{mu1.BANK}/{tag}_denom_nd.npy")   # read u1-r1: its presence would switch the loader
        tags.append(tag)
    return files, dirs, absent, tags


def step_for(root, name, entry, argv, pin, lane_ns, fu_copy, hist, bkg):
    od = f"{lane_ns}/out/{name}"
    a = mu1.retarget(name, entry, argv, pin, od, fu_copy, bkg)
    flags = [t.split("=", 1)[0] for t in a if t.startswith("--")]
    ins, files, dirs, absent = ["--npz", "--bkg"], [], [], []
    if entry == "s5p_numerics.py":
        pairs = [t for t in a if t.startswith("--pairs=")]
        if len(pairs) != 1 or "--pairs" in a:
            sys.exit(f"REFUSED: {name} has no single --pairs= token")
        tag = mu1.flag(a, "--tag")
        outs = [f"{od}/{tag}_b{b}_j{j}.npz" for b, j in (p.split(":") for p in pairs[0].split("=", 1)[1].split(","))]
    elif entry == "s5p_universe.py":
        files, dirs, absent, tags = universe_files(mu1.flag(a, "--universes"), a)
        ins.append("--flux-universe-file")
        outs = [f"{od}/{mu1.flag(a, '--tag')}_{t}.npz" for t in tags]
    else:
        sys.exit(f"REFUSED: {name}'s producer {entry}")
    hd = f"{root}/deploy-{hist[entry][:8]}"
    return {"name": f"rerun-{name}", "kind": "rerun", "tool": f"{hd}/nd-unfolding/{entry}", "tool_cwd": hd,
            "argv": a, "flags": flags, "input_flags": ins, "input_files": files, "input_dirs": dirs, "absent_files": absent,
            "sha_flags": {"--expect-npz-sha256": "--npz", "--expect-bkg-sha256": "--bkg"}, "out_flag": "--out",
            "out_dir": od, "outputs": outs, "inputs": [mu1.flag(a, f) for f in ins] + files}


def bkg_step(root, entry_argv, lane_ns, hist):
    """U-A's B5 step (make_config_u1.bkg_step), its producer worktree under this job's root"""
    st, out = mu1.bkg_step(entry_argv, None, lane_ns, hist)
    old = f"{mu1.ROOT_A}/deploy-{hist['s5c_dump_bkg.py'][:8]}"
    if st["tool_cwd"] != old or st["tool"] != f"{old}/nd-unfolding/s5c_dump_bkg.py":
        sys.exit("REFUSED: make_config_u1.bkg_step's producer path is not the expected U-A form")
    hd = f"{root}/deploy-{hist['s5c_dump_bkg.py'][:8]}"
    st.update(tool=f"{hd}/nd-unfolding/s5c_dump_bkg.py", tool_cwd=hd)
    return st, out


def lane_config(job, k, task, allrows, pin, prot, pl, plsha, code, deploy, hist, bkgrow):
    root = ROOTS[job]
    ns = f"{root}/lane{k}"
    stage = f"{ns}/stage"
    fu_copy = f"{stage}/flux_integral_universes_MEFHC.root"
    bstep, bkg = bkg_step(root, bkgrow, ns, hist)
    reruns = [bstep, step_for(root, task, *allrows[task], pin, ns, fu_copy, hist, bkg)]
    need = sorted({p for s in reruns for p in s["inputs"] if p not in (fu_copy, bkg)})
    shas = {mu1.A1: pin["a1"], mu1.CVOMNI: pin["cvomni"], f"{mu1.BANK}/cv.npz": pin["bank_cv"]}
    for p in need:
        if p.startswith(mu1.BANK + "/") and p not in shas:
            if os.path.basename(p) not in pin["bank"]:
                sys.exit(f"REFUSED: {p} is not in the original bank's manifest")
            shas[p] = pin["bank"][os.path.basename(p)]
        if p.startswith(mu1.DET + "/"):
            if os.path.basename(p) not in pin["det"]:
                sys.exit(f"REFUSED: {p} is not in A3's detector-dump.json")
            shas[p] = pin["det"][os.path.basename(p)]
    if set(need) - set(shas):
        sys.exit(f"REFUSED: unpinned inputs {sorted(set(need) - set(shas))}")
    steps = [{"name": f"verify-{i:02d}", "kind": "verify", "path": p, "sha256": shas[p]} for i, p in enumerate(need)]
    if any(fu_copy in s["inputs"] for s in reruns):
        steps.append({"name": "copy-fu", "kind": "tool", "tool": f"{deploy}/nd-unfolding/eavail139_patch.py",
                      "tool_cwd": f"{deploy}/nd-unfolding",
                      "argv": ["copy", "--src", mu1.FU, "--dst", fu_copy, "--sha256", pin["fu"], "--protected-list", pl],
                      "inputs": [mu1.FU], "outputs": [fu_copy], "receipt": f"{fu_copy}.eavail139.json",
                      "out_field": "sha256", "protected_reads": [mu1.FU]})
    steps += reruns
    return {"schema": "eavail139-b3/1", "pilot": False, "env_check": "record", "env_prefix": mb3.ENV_PREFIX,
            "family": f"lane{k}", "python": mb3.PYTHON, "python_version": "3.11.14", "compute_host_prefix": "nid",
            "pscratch_root": P, "ns": ns, "out": f"{ns}/out", "stage_dir": stage,
            "cfs_dir": "/nonexistent-no-cfs-in-binding-u1", "deploy": deploy, "protected": prot,
            "protected_list_file": pl, "protected_list_sha256": plsha, "root_opener": "ROOT",
            "reused_unprotected": need, "code": code, "steps": steps,
            "reused_dirs": sorted({d for st in steps for d in st.get("input_dirs", [])}),
            "env": {"OMP_NUM_THREADS": "32", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1",
                    "EAV139_ND": f"{deploy}/nd-unfolding", "PYTHONPYCACHEPREFIX": f"{stage}/no-pycache"},
            "hist_pins": {f"{root}/deploy-{v[:8]}": v for v in sorted(set(hist.values()))},
            "records": {"b1": mu1.B1MAN, "sf1": mu1.SF1MAN, "fu": mb3.FLUXJ, "tasks": TASKS[JOBS[job][0]],
                        "deploy_log": DEPLOY_LOG, "job_log": JOB_LOGS[job], "tasks_bkg": mu1.TASKS_BKG,
                        "inventory": mb3.INV}}


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    repo, outdir = argv
    mb3.clean_at(repo)
    if os.path.exists(outdir):
        sys.exit(f"REFUSED: {outdir} exists")
    prot = mb3.protected(repo)
    for root in ROOTS.values():
        for q in prot:
            if mb3.related(root, q):
                sys.exit(f"REFUSED: {root} is related to the protected path {q}")
    head = deploy_pin(repo)
    pin, allrows = mu1.pins(repo), rows(repo)
    bk = [l.split("\t") for l in open(os.path.join(repo, mu1.TASKS_BKG)).read().splitlines() if l.startswith("bkg_dump\t")]
    if len(bk) != 1:
        sys.exit(f"REFUSED: {mu1.TASKS_BKG} has no single bkg_dump row")
    bkgrow = (bk[0][1], bk[0][2:])
    hist = {e: mu1.full_sha(repo, s8) for e, s8 in PINS.items()}
    if hist["s5p_universe.py"] != head or hist["s5p_numerics.py"] != head:
        sys.exit("REFUSED: the S1 producers' pin is not the S1 deploy's HEAD")
    os.makedirs(outdir)
    plf = os.path.join(outdir, "protected-list.txt")
    with open(plf, "w") as f:
        f.write("# cov2d_protected_paths from " + mb3.PROTECTED_JSON + "\n" + "\n".join(prot) + "\n")
    plsha = mb3.sha256(plf)
    names = []
    for job, (_, tasks) in JOBS.items():
        root = ROOTS[job]
        deploy = f"{root}/deploy"
        pl = f"{deploy}/{mu1.BINDING}/protected-list.txt"
        code = {f"{deploy}/{r}": mb3.sha256(os.path.join(repo, r)) for r in mb3.closure(repo, mu1.ROOTS)}
        for e, rev in hist.items():
            for r in mu1.closure_at(repo, rev, [f"nd-unfolding/{e}"]):
                code[f"{root}/deploy-{rev[:8]}/{r}"] = hashlib.sha256(
                    subprocess.run(["git", "-C", repo, "show", f"{rev}:{r}"], capture_output=True,
                                   check=True).stdout).hexdigest()
        for k, task in enumerate(tasks):
            cfg = lane_config(job, k, task, allrows, pin, prot, pl, plsha, code, deploy, hist, bkgrow)
            for q in cfg["reused_unprotected"]:
                if any(mb3.related(q, r) for r in prot):
                    sys.exit(f"REFUSED: the reused input {q} is related to a protected path")
            name = f"config-{job}-lane{k}.json"
            with open(os.path.join(outdir, name), "w") as f:
                json.dump(cfg, f, indent=1, sort_keys=True)
                f.write("\n")
            names.append(name)
    print(f"wrote {len(names)} lane configs ({', '.join(f'{j} under {r}' for j, r in ROOTS.items())}) "
          f"and protected-list.txt")


if __name__ == "__main__":
    main(sys.argv[1:])
