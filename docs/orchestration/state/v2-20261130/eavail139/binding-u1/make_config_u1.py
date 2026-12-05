#!/usr/bin/env python3
"""EAVAIL139 binding U1: write the U-A job's lane configs (2c Set A, 2c' O5, 2a the S1 pilot) from committed records.

Usage: make_config_u1.py ua REPO OUTDIR      (REPO: a clean checkout at the binding's commit M; OUTDIR must not exist)

Every pin is read from a committed record, never typed (EAVAIL139-BINDING-U1.md section 3):
- A1 (of_inputs_5d_v2.npz) and the B5 copy (bkg_dump.npz): binding 1 run2's fetch manifest (B1MAN);
- bank_v2/cv.npz: binding 1's A2 receipt (cv_sha256) AND its check-step pins, which must agree;
- the other bank_v2 members: byte copies of the original bank (binding 1's A2, copy_noatime), so the original's
  committed manifest (SF1MAN) pins them; the original cv.npz in that manifest must equal A2's source_cv_sha256;
- bank_detector_v2 members: binding 1's A3 detector-dump.json (files_sha256);
- the flux-universe file (under the protected baseline_flux directory): stageB flux_files.json; it is copied in-job
  by the patch tool's `copy` (cov2d's compute x read_noatime route) and every reader names the copy.
The task rows are the historical ones (2c: s2-num-tasks.tsv at abdc88c5, Set A's rep rows; 2c' O5: the historical
(e) CV analogue `--pairs=-:-`; 2a: s1/tasks-pilot.tsv rows 2-9), with only input paths, pins and output directories
changed.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "binding3"))
import make_config_b3 as mb3  # noqa: E402

P = mb3.P
ROOT_A = f"{P}/eav139-u1a"
BINDING = "docs/orchestration/state/v2-20261130/eavail139/binding-u1"
B1 = "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203"
B1MAN = f"{B1}/manifest.txt"
B1OUT = f"{B1}/fetch-run2-20261203/out"
SF1MAN = "docs/orchestration/state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt"
TASKS_2C = ("docs/orchestration/state/s5p/s2-num-tasks.tsv", "abdc88c5")
TASKS_2A = "docs/orchestration/state/measurement-paper/5d-community-20261024/s1/tasks-pilot.tsv"
RUN2 = f"{P}/eav139-b1-run2/out"
A1, B5C, BANK, DET = f"{RUN2}/of_inputs_5d_v2.npz", f"{RUN2}/bkg_dump.npz", f"{RUN2}/bank_v2", f"{RUN2}/bank_detector_v2"
OLD_BANK = f"{P}/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware"
FU = f"{P}/MINERvA-OmniFold/2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root"
N5_OLD = f"{P}/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz"
B5_OLD = f"{P}/s5c-20260924/runs/p2/bkg_dump.npz"
ROOTS = ["nd-unfolding/eavail139_patch.py", f"{BINDING}/eavail139_u1_job.py",
         "docs/orchestration/state/v2-20261130/eavail139/binding3/eavail139_b3_job.py"]
# each producer runs at its HISTORICAL pin (the inventory read, verified): its own detached worktree of the deploy
# clone, $ROOT/deploy-<sha8>, with its import closure at that pin in the code map (binding 2's deploy-hist rule)
PINS = {"s5p_numerics.py": "abdc88c5", "s5p_universe.py": "d5617470"}
# 8 lanes x 32 threads = the node's 256 (the historical lanes: 32 CPUs each). Lane work, measured analogues:
# a Set A row is 5 unfolds (~650 s each), O5 one (692.9 s), an S1 pilot universe ~722 s.
LANES = [["rep0", "rep6"], ["rep1", "rep7"], ["rep2", "rep8"], ["rep3", "rep9"], ["rep4", "o5"], ["rep5"],
         ["s1_pilot_0", "s1_pilot_1", "s1_pilot_2", "s1_pilot_3"], ["s1_pilot_4", "s1_pilot_5", "s1_pilot_6", "s1_pilot_7"]]


def full_sha(repo, short):
    sha = subprocess.run(["git", "-C", repo, "rev-parse", "--verify", f"{short}^{{commit}}"], capture_output=True,
                         text=True, check=True).stdout.strip()
    if len(sha) != 40:
        sys.exit(f"REFUSED: {short} is not one commit")
    return sha


def closure_at(repo, rev, roots):
    """make_config_b3.closure, read at a commit (git show), not the working tree"""
    import ast
    dirs, seen, todo = ["nd-unfolding", "2d-unfolding"], set(), list(roots)
    def exists(rel):
        return subprocess.run(["git", "-C", repo, "cat-file", "-e", f"{rev}:{rel}"], capture_output=True).returncode == 0
    while todo:
        rel = todo.pop()
        if rel in seen:
            continue
        seen.add(rel)
        names = set()
        for n in ast.walk(ast.parse(git_show(repo, rev, rel))):
            if isinstance(n, ast.Import):
                names.update(a.name.split(".")[0] for a in n.names)
            elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                names.add(n.module.split(".")[0])
        for m in sorted(names):
            for d in dirs:
                if exists(f"{d}/{m}.py"):
                    todo.append(f"{d}/{m}.py")
                    break
    return sorted(seen)


def git_show(repo, rev, path):
    return subprocess.run(["git", "-C", repo, "show", f"{rev}:{path}"], capture_output=True, text=True, check=True).stdout


def pins(repo):
    man = {r.split("\t")[0].split("/out/")[-1]: r.split("\t")[2].strip()
           for r in open(os.path.join(repo, B1MAN)).read().splitlines() if "/out/" in r}
    a2 = json.loads(open(os.path.join(repo, B1OUT, "A2.stdout.txt")).read())
    chk = json.load(open(os.path.join(repo, B1OUT, "pins-check.json.txt")))
    if a2["cv_sha256"] != chk[f"{BANK}/cv.npz"]:
        sys.exit("REFUSED: binding 1's A2 receipt and check pins disagree on bank_v2/cv.npz")
    sf1 = {}
    for line in open(os.path.join(repo, SF1MAN)):
        m = re.fullmatch(r"([0-9a-f]{64})  (\S+)\n?", line)
        if m and m.group(2).startswith(OLD_BANK + "/"):
            sf1[m.group(2)[len(OLD_BANK) + 1:]] = m.group(1)
    if sf1.get("cv.npz") != a2["source_cv_sha256"]:
        sys.exit("REFUSED: the original bank manifest's cv.npz is not binding 1's A2 source")
    det = json.load(open(os.path.join(repo, B1OUT, "bank_detector_v2", "detector-dump.json.txt")))["files_sha256"]
    fu = json.load(open(os.path.join(repo, mb3.FLUXJ)))["files"][FU]
    return {"a1": man["of_inputs_5d_v2.npz"], "b5c": man["bkg_dump.npz"], "bank_cv": a2["cv_sha256"],
            "bank": sf1, "det": det, "fu": fu}


def rows(repo):
    """{name: argv list after the entry script} for the U-A task rows, from the historical tables"""
    out = {}
    for line in git_show(repo, TASKS_2C[1], TASKS_2C[0]).splitlines():
        f = line.split("\t")
        if f[0].startswith("n1_data_rep"):
            out["rep" + f[0][len("n1_data_rep"):]] = (f[1], f[2:])
    for line in open(os.path.join(repo, TASKS_2A)).read().splitlines():
        f = line.split("\t")
        if f[0].startswith("s1_pilot_"):
            out[f[0]] = (f[1], f[2:])
    if sorted(out) != sorted(t for lane in LANES for t in lane if t != "o5"):
        sys.exit(f"REFUSED: the historical rows found are {sorted(out)}")
    entry, argv = out["rep0"]                          # O5: the (e) CV analogue, `--pairs=-:-` (the 8af5d746 form)
    i = argv.index("--pairs")
    out["o5"] = (entry, argv[:i] + ["--pairs=-:-"] + argv[i + 2:])
    return out


def flag(argv, k):
    return argv[argv.index(k) + 1]


def retarget(name, entry, argv, pin, od, fu_copy):
    """only the input paths, pins and the output directory change; every other token is the historical one"""
    a = list(argv)
    swaps = {N5_OLD: A1, B5_OLD: B5C, OLD_BANK: BANK, f"{P}/s5p-20260926/bank_detector": DET, FU: fu_copy}
    a = [swaps.get(x, x) for x in a]
    a[a.index("--expect-npz-sha256") + 1] = pin["a1"]
    a[a.index("--expect-bkg-sha256") + 1] = pin["b5c"]
    a[a.index("--out") + 1] = od
    left = [x for x in a if x.startswith(P) and not (x.startswith(RUN2) or x == fu_copy or x == od)]
    if left:
        sys.exit(f"REFUSED: {name} still names {left}")
    return a


def step_for(name, entry, argv, pin, deploy, lane_ns, fu_copy, hist):
    od = f"{lane_ns}/out/{name}"
    a = retarget(name, entry, argv, pin, od, fu_copy)
    flags = [t.split("=", 1)[0] for t in a if t.startswith("--")]
    ins, files, dirs = ["--npz", "--bkg"], [], []
    if entry == "s5p_numerics.py":
        pairs = (flag(a, "--pairs") if "--pairs" in a else [t for t in a if t.startswith("--pairs=")][0].split("=", 1)[1])
        tag = flag(a, "--tag")
        outs = []
        for pr in pairs.split(","):
            b, j = pr.split(":")
            outs.append(f"{od}/{tag}_b{b}_j{j}.npz")
    else:
        u = flag(a, "--universes")
        ins.append("--flux-universe-file")
        files.append(f"{BANK}/cv.npz")
        dirs.append(BANK)
        tag = "CV" if u == "CV" else u.replace(":", "_")
        if u != "CV":
            if "--weights-dir" in a:
                dirs.append(DET)
                files += [f"{DET}/{tag}_{k}.npy" for k in ("wt", "wr", "denom_nd", "bkgw")]
            else:
                files += [f"{BANK}/{tag}_{k}.npy" for k in ("wt", "wr", "tdw", "bkgw")]
        outs = [f"{od}/{flag(a, '--tag')}_{tag}.npz"]
    inputs = [flag(a, f) for f in ins] + files
    hd = f"{ROOT_A}/deploy-{hist[entry][:8]}"
    return {"name": f"rerun-{name}", "kind": "rerun", "tool": f"{hd}/nd-unfolding/{entry}", "tool_cwd": hd,
            "argv": a, "flags": flags, "input_flags": ins, "input_files": files, "input_dirs": dirs,
            "sha_flags": {"--expect-npz-sha256": "--npz", "--expect-bkg-sha256": "--bkg"}, "out_flag": "--out",
            "out_dir": od, "outputs": outs, "inputs": inputs}


def lane_config(k, tasks, allrows, pin, prot, pl, plsha, code, deploy, hist):
    ns = f"{ROOT_A}/lane{k}"
    stage = f"{ns}/stage"
    fu_copy = f"{stage}/flux_integral_universes_MEFHC.root"
    reruns = [step_for(t, *allrows[t], pin, deploy, ns, fu_copy, hist) for t in tasks]
    need = sorted({p for s in reruns for p in s["inputs"] if p != fu_copy})
    shas = {A1: pin["a1"], B5C: pin["b5c"], f"{BANK}/cv.npz": pin["bank_cv"]}
    for p in need:
        if p.startswith(BANK + "/") and p not in shas:
            shas[p] = pin["bank"][os.path.basename(p)]
        if p.startswith(DET + "/"):
            shas[p] = pin["det"][os.path.basename(p)]
    steps = [{"name": f"verify-{i:02d}", "kind": "verify", "path": p, "sha256": shas[p]} for i, p in enumerate(need)]
    if any(fu_copy in s["inputs"] for s in reruns):
        tool = f"{deploy}/nd-unfolding/eavail139_patch.py"
        steps.append({"name": "copy-fu", "kind": "tool", "tool": tool, "tool_cwd": f"{deploy}/nd-unfolding",
                      "argv": ["copy", "--src", FU, "--dst", fu_copy, "--sha256", pin["fu"], "--protected-list", pl],
                      "inputs": [FU], "outputs": [fu_copy], "receipt": f"{fu_copy}.eavail139.json",
                      "out_field": "sha256"})
    steps += reruns
    return {"schema": "eavail139-u1/1", "pilot": False, "env_check": "record", "env_prefix": mb3.ENV_PREFIX,
            "family": f"lane{k}", "python": mb3.PYTHON, "python_version": "3.11.14", "compute_host_prefix": "nid",
            "pscratch_root": P, "ns": ns, "out": f"{ns}/out", "stage_dir": stage,
            "cfs_dir": "/nonexistent-no-cfs-in-binding-u1", "deploy": deploy, "protected": prot,
            "protected_list_file": pl, "protected_list_sha256": plsha, "root_opener": "ROOT",
            "reused_unprotected": need, "code": code, "steps": steps,
            "env": {"OMP_NUM_THREADS": "32", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1",
                    "EAV139_ND": f"{deploy}/nd-unfolding"},
            "hist_pins": {f"{ROOT_A}/deploy-{v[:8]}": v for v in sorted(set(hist.values()))},
            "records": {"b1": B1MAN, "sf1": SF1MAN, "fu": mb3.FLUXJ, "tasks_2c": "@".join(TASKS_2C[::-1]),
                        "tasks_2a": TASKS_2A}}


def main(argv):
    if len(argv) != 3 or argv[0] != "ua":
        sys.exit(__doc__)
    _, repo, outdir = argv
    mb3.clean_at(repo)
    if os.path.exists(outdir):
        sys.exit(f"REFUSED: {outdir} exists")
    prot = mb3.protected(repo)
    for q in prot:
        if mb3.related(ROOT_A, q):
            sys.exit(f"REFUSED: {ROOT_A} is related to the protected path {q}")
    pin, allrows = pins(repo), rows(repo)
    deploy = f"{ROOT_A}/deploy"
    pl = f"{deploy}/{BINDING}/protected-list.txt"
    code = {f"{deploy}/{r}": mb3.sha256(os.path.join(repo, r)) for r in mb3.closure(repo, ROOTS)}
    hist = {e: full_sha(repo, s8) for e, s8 in PINS.items()}
    import hashlib
    for e, rev in hist.items():
        for r in closure_at(repo, rev, [f"nd-unfolding/{e}"]):
            code[f"{ROOT_A}/deploy-{rev[:8]}/{r}"] = hashlib.sha256(
                subprocess.run(["git", "-C", repo, "show", f"{rev}:{r}"], capture_output=True, check=True).stdout).hexdigest()
    os.makedirs(outdir)
    plf = os.path.join(outdir, "protected-list.txt")
    with open(plf, "w") as f:
        f.write("# cov2d_protected_paths from " + mb3.PROTECTED_JSON + "\n" + "\n".join(prot) + "\n")
    plsha = mb3.sha256(plf)
    names = []
    for k, tasks in enumerate(LANES):
        cfg = lane_config(k, tasks, allrows, pin, prot, pl, plsha, code, deploy, hist)
        for q in cfg["reused_unprotected"]:
            if any(mb3.related(q, r) for r in prot):
                sys.exit(f"REFUSED: the reused input {q} is related to a protected path")
        name = f"config-ua-lane{k}.json"
        with open(os.path.join(outdir, name), "w") as f:
            json.dump(cfg, f, indent=1, sort_keys=True)
            f.write("\n")
        names.append(name)
    print(f"wrote {len(names)} lane configs under {ROOT_A}: {' '.join(names)}; and protected-list.txt")


if __name__ == "__main__":
    main(sys.argv[1:])
