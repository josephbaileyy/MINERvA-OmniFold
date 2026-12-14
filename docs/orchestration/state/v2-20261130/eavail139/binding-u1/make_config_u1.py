#!/usr/bin/env python3
"""EAVAIL139 binding U1: write the U-A job's lane configs (2c Set A, 2c' O5, 2a the S1 pilot) from committed records.

Usage: make_config_u1.py ua REPO OUTDIR            (REPO: a clean checkout at the binding's commit M; OUTDIR new)
       make_config_u1.py ub REPO FETCH OUTDIR      (FETCH: the COMMITTED P fetch directory, repo-relative, holding
                                                    out/<family>/out/SHA256SUMS and the patch receipts)

U-B (section 4): 2e reruns s5p_numerics.py @ 4e4b4f56 per MP-1 variant (the mp1_s1_tables.py unfold form) on P's
mp1_<v>_v2.npz with the unchanged lat_<v>_bkg.npz; 2f job A runs fd_ct_check_v2.py per period (nd-dir: the 2c960659
worktree) and then fd_ct_period_inputs.py @ 2c960659 `unfold --period ALL` on check_ALL's receipt. P's products are
pinned by the fetch's SHA256SUMS AND their receipts' out_sha256 (which must agree); every fetch file read must be
tracked in REPO (the build is deterministic from committed bytes; the director re-runs it and matches the shas).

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
A1, BANK, DET = f"{RUN2}/of_inputs_5d_v2.npz", f"{RUN2}/bank_v2", f"{RUN2}/bank_detector_v2"
OLD_DET = f"{P}/s5p-20260926/bank_detector"
OLD_BANK = f"{P}/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware"
FU = f"{P}/MINERvA-OmniFold/2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root"
N5_OLD = f"{P}/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz"
B5_OLD = f"{P}/s5c-20260924/runs/p2/bkg_dump.npz"
ROOTS = ["nd-unfolding/eavail139_patch.py", f"{BINDING}/eavail139_u1_job.py",
         "docs/orchestration/state/v2-20261130/eavail139/binding3/eavail139_b3_job.py"]
# each producer runs at its HISTORICAL pin (the inventory read, verified): its own detached worktree of the deploy
# clone, $ROOT/deploy-<sha8>, with its import closure at that pin in the code map (binding 2's deploy-hist rule)
PINS = {"s5p_numerics.py": "abdc88c5", "s5p_universe.py": "d5617470", "s5c_dump_bkg.py": "fc8d1ee8"}
# read u1-r1 (BLOCKER 2): B5 embeds the npz it was made against (meta.npz_sha256), and the historical producers refuse a
# mismatch, so binding 1's byte copy (paired to the ORIGINAL N5) cannot serve A1. Each lane first reruns B5's own
# producer, s5c_dump_bkg.py (s5c/p2-tasks.tsv:2; the P2 step's deploy fc8d1ee8, s5c/p2/bkg_dump_step.log), on the CV
# omnifile and A1; every rerun's --bkg is that lane's product, its --expect-bkg-sha256 filled at run time (__SHA__).
TASKS_BKG = "docs/orchestration/state/s5c/p2-tasks.tsv"
CVOMNI = mb3.CVOMNI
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
    man = {}                                          # read u1-r1: exact rows of run2's manifest, never a suffix
    for r in open(os.path.join(repo, B1MAN)).read().splitlines():
        f = r.split("\t")
        if len(f) == 3 and f[0] == "fetch-run2-20261203/out/of_inputs_5d_v2.npz":
            if f[0] in man:                            # read u1-r2: keyed by the full row path, so a repeat refuses
                sys.exit(f"REFUSED: {f[0]} is recorded twice in {B1MAN}")
            man[f[0]] = f[2].strip()
    if sorted(man) != ["fetch-run2-20261203/out/of_inputs_5d_v2.npz"]:
        sys.exit(f"REFUSED: run2's manifest does not record A1 exactly once")
    man = {"of_inputs_5d_v2.npz": man["fetch-run2-20261203/out/of_inputs_5d_v2.npz"]}
    a2 = json.loads(open(os.path.join(repo, B1OUT, "A2.stdout.txt")).read())
    if a2.get("source_dir") != OLD_BANK or a2.get("out_dir") != BANK:
        sys.exit("REFUSED: binding 1's A2 receipt is not the copy of the original bank into bank_v2")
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
    dj = json.load(open(os.path.join(repo, B1OUT, "bank_detector_v2", "detector-dump.json.txt")))
    if dj.get("npz_sha256") != man["of_inputs_5d_v2.npz"] or dj.get("eavail139", {}).get("source_dir") != OLD_DET:
        sys.exit("REFUSED: A3's detector-dump.json was not made against A1 from the original detector bank")
    fu = json.load(open(os.path.join(repo, mb3.FLUXJ)))["files"][FU]
    return {"a1": man["of_inputs_5d_v2.npz"], "bank_cv": a2["cv_sha256"], "bank": sf1, "det": dj["files_sha256"],
            "fu": fu, "cvomni": mb3.pin(mb3.inventory(repo), CVOMNI)}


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


def retarget(name, entry, argv, pin, od, fu_copy, bkg):
    """only the input paths, pins and the output directory change; every other token is the historical one"""
    a = list(argv)
    swaps = {N5_OLD: A1, B5_OLD: bkg, OLD_BANK: BANK, OLD_DET: DET, FU: fu_copy}
    a = [swaps.get(x, x) for x in a]
    a[a.index("--expect-npz-sha256") + 1] = pin["a1"]
    a[a.index("--expect-bkg-sha256") + 1] = "__SHA__"            # the lane's own paired B5, filled at run time
    a[a.index("--out") + 1] = od
    left = [x for x in a if x.startswith(P) and not (x.startswith(RUN2) or x in (fu_copy, od, bkg))]
    if left:
        sys.exit(f"REFUSED: {name} still names {left}")
    return a


def step_for(name, entry, argv, pin, deploy, lane_ns, fu_copy, hist, bkg):
    od = f"{lane_ns}/out/{name}"
    a = retarget(name, entry, argv, pin, od, fu_copy, bkg)
    flags = [t.split("=", 1)[0] for t in a if t.startswith("--")]
    ins, files, dirs, absent = ["--npz", "--bkg"], [], [], []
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
                absent.append(f"{BANK}/{tag}_denom_nd.npy")   # read u1-r1: its presence would switch the loader
        outs = [f"{od}/{flag(a, '--tag')}_{tag}.npz"]
    inputs = [flag(a, f) for f in ins] + files
    hd = f"{ROOT_A}/deploy-{hist[entry][:8]}"
    return {"name": f"rerun-{name}", "kind": "rerun", "tool": f"{hd}/nd-unfolding/{entry}", "tool_cwd": hd,
            "argv": a, "flags": flags, "input_flags": ins, "input_files": files, "input_dirs": dirs, "absent_files": absent,
            "sha_flags": {"--expect-npz-sha256": "--npz", "--expect-bkg-sha256": "--bkg"}, "out_flag": "--out",
            "out_dir": od, "outputs": outs, "inputs": inputs}


def bkg_step(entry_argv, pin, lane_ns, hist):
    """B5's historical row (s5c/p2-tasks.tsv:2) with --npz -> A1 and --out -> the lane's own product"""
    entry, a = entry_argv
    od = f"{lane_ns}/out/bkg"
    out = f"{od}/bkg_dump.npz"
    a = [A1 if x == N5_OLD else out if x == "{OUT}" else x for x in a]
    if a != ["--omnifile", CVOMNI, "--npz", A1, "--out", out] or entry != "s5c_dump_bkg.py":
        sys.exit(f"REFUSED: the B5 row is not the historical s5c_dump_bkg form: {entry} {a}")
    hd = f"{ROOT_A}/deploy-{hist[entry][:8]}"
    return {"name": "rerun-bkg", "kind": "rerun", "tool": f"{hd}/nd-unfolding/{entry}", "tool_cwd": hd, "argv": a,
            "flags": ["--omnifile", "--npz", "--out"], "input_flags": ["--omnifile", "--npz"], "input_files": [],
            "input_dirs": [], "absent_files": [], "sha_flags": {}, "out_flag": None, "out_dir": od, "outputs": [out],
            "inputs": [CVOMNI, A1]}, out


def lane_config(k, tasks, allrows, pin, prot, pl, plsha, code, deploy, hist, bkgrow):
    ns = f"{ROOT_A}/lane{k}"
    stage = f"{ns}/stage"
    fu_copy = f"{stage}/flux_integral_universes_MEFHC.root"
    bstep, bkg = bkg_step(bkgrow, pin, ns, hist)
    reruns = [bstep] + [step_for(t, *allrows[t], pin, deploy, ns, fu_copy, hist, bkg) for t in tasks]
    need = sorted({p for s in reruns for p in s["inputs"] if p not in (fu_copy, bkg)})
    shas = {A1: pin["a1"], CVOMNI: pin["cvomni"], f"{BANK}/cv.npz": pin["bank_cv"]}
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
                      "out_field": "sha256", "protected_reads": [FU]})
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
            "hist_pins": {f"{ROOT_A}/deploy-{v[:8]}": v for v in sorted(set(hist.values()))},
            "records": {"b1": B1MAN, "sf1": SF1MAN, "fu": mb3.FLUXJ, "tasks_2c": "@".join(TASKS_2C[::-1]),
                        "tasks_2a": TASKS_2A, "tasks_bkg": TASKS_BKG, "inventory": mb3.INV}}


ROOT_B = f"{P}/eav139-u1b"
PINS_B = {"s5p_numerics.py": "4e4b4f56", "fd_ct_period_inputs.py": "2c960659"}
MP1 = f"{P}/measurement-paper/phase1/mp1/s1"
B5 = f"{P}/fd-ct-5b-20261030"
P_ROOT = mb3.ROOT                     # P rev 2 (#1848): binding 3's own job root (P rev 3: eav139-b3-p3); never a copy
MP1_VARIANTS = ["zero", "proton_m1", "proton_p1", "meson_m1", "meson_p1", "em_m1", "em_p1", "other_m1", "other_p1",
                "xtalk_m1", "xtalk_p1"]
PERIODS = ["PA", "PB", "PC", "ALL"]                   # ALL last: its check needs MP-1 zero's patch, not the others
LANES_B = [["2f"], ["zero", "proton_m1"], ["proton_p1", "meson_m1"], ["meson_p1", "em_m1"], ["em_p1", "other_m1"],
           ["other_p1"], ["xtalk_m1"], ["xtalk_p1"]]


def p_fetch_pins(repo, fetch):
    """{P product path: sha} from the committed fetch: SHA256SUMS row == the receipt's out_sha256; the receipt's own
    sha (its SHA256SUMS row) is pinned too."""
    out = {}
    for fam, names in (("mp1", [f"mp1_{v}_v2.npz" for v in MP1_VARIANTS]), ("b5", [f"b5_{x}_v2.npz" for x in PERIODS])):
        d = os.path.join(fetch, "out", fam, "out")
        for f in ("SHA256SUMS",) + tuple(n + ".eavail139.json" for n in names):
            rel = os.path.join(d, f)
            if subprocess.run(["git", "-C", repo, "ls-files", "--error-unmatch", rel], capture_output=True).returncode:
                sys.exit(f"REFUSED: {rel} is not a committed file of {repo}")
        sums = {}
        for line in open(os.path.join(repo, d, "SHA256SUMS")).read().splitlines():
            m = re.fullmatch(r"([0-9a-f]{64})  ([^/]+)", line)
            if not m:
                sys.exit(f"REFUSED: SHA256SUMS row {line!r}")
            sums[m.group(2)] = m.group(1)
        for n in names:
            rec = json.load(open(os.path.join(repo, d, n + ".eavail139.json")))
            prod = f"{P_ROOT}/{fam}/out/{n}"
            if rec.get("out") != prod or rec.get("out_sha256") != sums.get(n) or n not in sums:
                sys.exit(f"REFUSED: {n}: the receipt and SHA256SUMS disagree, or name another product")
            if sums.get(n + ".eavail139.json") is None:
                sys.exit(f"REFUSED: {n}'s receipt is not in SHA256SUMS")
            out[prod] = sums[n]
            out[prod + ".eavail139.json"] = sums[n + ".eavail139.json"]
    return out


REBIND = "eavail139_bkg_rebind.py"


def rebind_step(name, bkg, patched, source, lane_ns):
    """read u1-r1 (the director's option A): the unchanged, reco-level background re-paired to the patched npz; read
    u1-r2: the patched npz's own provenance must equal the PINNED original dump (source, verified in-job)"""
    od = f"{lane_ns}/out/{name}"
    out = f"{od}/{os.path.basename(bkg)}"
    a = ["--bkg", bkg, "--bkg-sha256", "__SHA__", "--patched", patched, "--patched-sha256", "__SHA__",
         "--source-sha256", "__SHA__", "--out", out]
    return {"name": f"rerun-{name}", "kind": "rerun", "tool": f"{ROOT_B}/deploy/{BINDING}/{REBIND}",
            "tool_cwd": f"{ROOT_B}/deploy", "argv": a, "flags": ["--bkg", "--bkg-sha256", "--patched",
            "--patched-sha256", "--source-sha256", "--out"], "input_flags": ["--bkg", "--patched"],
            "input_files": [source], "input_dirs": [], "absent_files": [],
            "sha_flags": {"--bkg-sha256": "--bkg", "--patched-sha256": "--patched", "--source-sha256": source},
            "out_flag": None, "out_dir": od, "outputs": [out], "inputs": [bkg, patched, source]}, out


def unfold_step(name, hd, npz, bkg, tag, od, seed_flag):
    """an s5p_numerics.py data unfold, the historical row form (mp1_s1_tables.py; run_unfold @ 2c960659), with the
    bkg re-paired; both expect-shas filled at run time from the verified npz and the rebound bkg"""
    a = ["--npz", npz, "--bkg", bkg, "--expect-npz-sha256", "__SHA__", "--expect-bkg-sha256", "__SHA__",
         "--config", "R", "--iters", "5", "--construction", "data", "--pairs=-:-"] + seed_flag + \
        ["--tag", tag, "--threads", "32", "--out", od]
    return {"name": f"rerun-{name}", "kind": "rerun", "tool": f"{hd}/nd-unfolding/s5p_numerics.py", "tool_cwd": hd,
            "argv": a, "flags": [t.split("=", 1)[0] for t in a if t.startswith("--")], "input_flags": ["--npz", "--bkg"],
            "input_files": [], "input_dirs": [], "absent_files": [],
            "sha_flags": {"--expect-npz-sha256": "--npz", "--expect-bkg-sha256": "--bkg"}, "out_flag": "--out",
            "out_dir": od, "outputs": [f"{od}/{tag}_b-_j-.npz"], "inputs": [npz, bkg]}


def ub_steps(task, inv, ppin, hist, lane_ns):
    pin = lambda q: mb3.pin(inv, q)
    if task != "2f":
        v = task
        npz, bkg = f"{P_ROOT}/mp1/out/mp1_{v}_v2.npz", f"{MP1}/lateral/lat_{v}_bkg.npz"
        hd = f"{ROOT_B}/deploy-{hist['s5p_numerics.py'][:8]}"
        src = f"{MP1}/lateral/lat_{v}.npz"
        rb, rbkg = rebind_step(f"bkg_{v}", bkg, npz, src, lane_ns)
        return [rb, unfold_step(f"mp1s1_{v}", hd, npz, rbkg, f"mp1s1_{v}", f"{lane_ns}/out/mp1s1_{v}", [])], \
            {npz: ppin[npz], bkg: pin(bkg), src: pin(src)}
    hd = f"{ROOT_B}/deploy-{hist['fd_ct_period_inputs.py'][:8]}"
    glue = f"{ROOT_B}/deploy/docs/orchestration/state/v2-20261130/eavail139/binding3/fd_ct_check_v2.py"
    steps, shas = [], {}
    for x in PERIODS:
        od = f"{lane_ns}/out/check_{x}"
        merged, flux = f"{B5}/merged/runEventLoopOmniFold_5D_{x}_zero.root", f"{B5}/flux/runEventLoopMC_{x}.root"
        nn, src, bkg = f"{B5}/dumps/nn_{x}.npz", f"{B5}/dumps/lat_{x}.npz", f"{B5}/dumps/lat_{x}_bkg.npz"
        patched = f"{P_ROOT}/b5/out/b5_{x}_v2.npz"
        rec = patched + ".eavail139.json"
        a = ["--nd-dir", f"{hd}/nd-unfolding", "--period", x, "--merged", merged, "--flux", flux, "--nn-npz", nn,
             "--source", src, "--lat-bkg", bkg, "--patched", patched, "--truth-out", f"{od}/truth_{x}.npz",
             "--out", f"{od}/check_{x}.json", "--merged-sha256", pin(merged), "--nn-sha256", pin(nn),
             "--source-sha256", pin(src), "--lat-bkg-sha256", pin(bkg), "--patch-receipt-sha256", ppin[rec]]
        flags_in = ["--merged", "--flux", "--nn-npz", "--source", "--lat-bkg", "--patched"]
        files = [rec, merged + ".json"]
        sf = {"--merged-sha256": "--merged", "--nn-sha256": "--nn-npz", "--source-sha256": "--source",
              "--lat-bkg-sha256": "--lat-bkg", "--patch-receipt-sha256": rec}
        for q in (merged, flux, nn, src, bkg, merged + ".json"):
            shas[q] = pin(q)
        shas[patched], shas[rec] = ppin[patched], ppin[rec]
        if x == "ALL":
            zp = f"{P_ROOT}/mp1/out/mp1_zero_v2.npz"
            zs, zm, zb = f"{MP1}/lateral/lat_zero.npz", f"{MP1}/merged/runEventLoopOmniFold_5D_MEFHC_zero.root", \
                f"{MP1}/lateral/lat_zero_bkg.npz"
            a += ["--mp1-zero-patched", zp, "--mp1-zero-source", zs, "--mp1-zero-merged", zm, "--mp1-lat-bkg", zb,
                  "--mp1-zero-receipt-sha256", ppin[zp + ".eavail139.json"], "--mp1-zero-merged-sha256", pin(zm)]
            flags_in += ["--mp1-zero-patched", "--mp1-zero-source", "--mp1-zero-merged", "--mp1-lat-bkg"]
            files += [zp + ".eavail139.json"]
            sf.update({"--mp1-zero-receipt-sha256": zp + ".eavail139.json", "--mp1-zero-merged-sha256": "--mp1-zero-merged"})
            for q in (zs, zm, zb):
                shas[q] = pin(q)
            shas[zp], shas[zp + ".eavail139.json"] = ppin[zp], ppin[zp + ".eavail139.json"]
        ins = [a[a.index(f) + 1] for f in flags_in] + files
        steps.append({"name": f"rerun-check_{x}", "kind": "rerun", "tool": glue, "tool_cwd": f"{ROOT_B}/deploy",
                      "argv": a, "flags": [t for t in a if t.startswith("--")], "input_flags": flags_in,
                      "input_files": files, "input_dirs": [], "aux_dirs": [f"{hd}/nd-unfolding"], "absent_files": [],
                      "sha_flags": sf, "out_flag": None, "out_dir": od,
                      "outputs": [f"{od}/check_{x}.json", f"{od}/truth_{x}.npz"], "inputs": ins})
    # job A's unfold row (ct5b_unfold_ALL_s42) runs fd_ct_period_inputs.py unfold, whose run_unfold (@2c960659:309-328)
    # only builds this s5p_numerics.py argv from check_ALL's receipt; with the bkg re-paired it is run directly, at the
    # same pin, so the reviewed check_v2 receipt is not edited (check_v2 still runs per period as the validation)
    patched_all, bkg_all = f"{P_ROOT}/b5/out/b5_ALL_v2.npz", f"{B5}/dumps/lat_ALL_bkg.npz"
    rb, rbkg = rebind_step("bkg_ALL", bkg_all, patched_all, f"{B5}/dumps/lat_ALL.npz", lane_ns)
    steps += [rb, unfold_step("unfold_ALL", hd, patched_all, rbkg, "5b_ALL", f"{lane_ns}/out/unf_ALL",
                              ["--estimator-seed", "42"])]
    return steps, shas


def main_ub(repo, fetch, outdir):
    mb3.clean_at(repo)
    if os.path.exists(outdir):
        sys.exit(f"REFUSED: {outdir} exists")
    prot = mb3.protected(repo)
    for q in prot:
        if mb3.related(ROOT_B, q):
            sys.exit(f"REFUSED: {ROOT_B} is related to the protected path {q}")
    inv, ppin = mb3.inventory(repo), p_fetch_pins(repo, fetch)
    deploy = f"{ROOT_B}/deploy"
    pl = f"{deploy}/{BINDING}/protected-list.txt"
    roots = ROOTS + ["docs/orchestration/state/v2-20261130/eavail139/binding3/fd_ct_check_v2.py", f"{BINDING}/{REBIND}"]
    code = {f"{deploy}/{r}": mb3.sha256(os.path.join(repo, r)) for r in mb3.closure(repo, roots)}
    hist = {e: full_sha(repo, s8) for e, s8 in PINS_B.items()}
    import hashlib
    for e, rev in hist.items():
        extra = ["nd-unfolding/s5p_mc_truth_pred.py"] if e == "fd_ct_period_inputs.py" else []
        for r in closure_at(repo, rev, [f"nd-unfolding/{e}"] + extra):
            code[f"{ROOT_B}/deploy-{rev[:8]}/{r}"] = hashlib.sha256(
                subprocess.run(["git", "-C", repo, "show", f"{rev}:{r}"], capture_output=True, check=True).stdout).hexdigest()
    os.makedirs(outdir)
    plf = os.path.join(outdir, "protected-list.txt")
    with open(plf, "w") as f:
        f.write("# cov2d_protected_paths from " + mb3.PROTECTED_JSON + "\n" + "\n".join(prot) + "\n")
    plsha = mb3.sha256(plf)
    for k, tasks in enumerate(LANES_B):
        ns = f"{ROOT_B}/lane{k}"
        steps, shas = [], {}
        for t in tasks:
            st, sh = ub_steps(t, inv, ppin, hist, ns)
            steps += st
            shas.update(sh)
        need = sorted(shas)
        for q in need:
            if any(mb3.related(q, r) for r in prot):
                sys.exit(f"REFUSED: the reused input {q} is related to a protected path")
        verify = [{"name": f"verify-{i:02d}", "kind": "verify", "path": q, "sha256": shas[q]} for i, q in enumerate(need)]
        cfg = {"schema": "eavail139-b3/1", "pilot": False, "env_check": "record", "env_prefix": mb3.ENV_PREFIX,
               "family": f"lane{k}", "python": mb3.PYTHON, "python_version": "3.11.14", "compute_host_prefix": "nid",
               "pscratch_root": P, "ns": ns, "out": f"{ns}/out", "stage_dir": f"{ns}/stage",
               "cfs_dir": "/nonexistent-no-cfs-in-binding-u1", "deploy": deploy, "protected": prot,
               "protected_list_file": pl, "protected_list_sha256": plsha, "root_opener": "ROOT",
               "reused_unprotected": need, "code": code, "steps": verify + steps,
               "env": {"OMP_NUM_THREADS": "32", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1",
                       "EAV139_ND": f"{deploy}/nd-unfolding", "PYTHONPYCACHEPREFIX": f"{ns}/stage/no-pycache"},
               "hist_pins": {f"{ROOT_B}/deploy-{v[:8]}": v for v in sorted(set(hist.values()))},
               "records": {"p_fetch": fetch, "inventory": mb3.INV, "tables_2e": "measurement-paper/phase1/mp1/mp1_s1_tables.py",
                           "steps_2f": "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ct/5b/5b-inputs-steps.tsv"}}
        with open(os.path.join(outdir, f"config-ub-lane{k}.json"), "w") as f:
            json.dump(cfg, f, indent=1, sort_keys=True)
            f.write("\n")
    print(f"wrote {len(LANES_B)} U-B lane configs under {ROOT_B} from the P fetch {fetch}; and protected-list.txt")


def main(argv):
    if len(argv) == 4 and argv[0] == "ub":
        return main_ub(*argv[1:])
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
    bk = [l.split("\t") for l in open(os.path.join(repo, TASKS_BKG)).read().splitlines() if l.startswith("bkg_dump\t")]
    if len(bk) != 1:
        sys.exit(f"REFUSED: {TASKS_BKG} has no single bkg_dump row")
    bkgrow = (bk[0][1], bk[0][2:])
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
        cfg = lane_config(k, tasks, allrows, pin, prot, pl, plsha, code, deploy, hist, bkgrow)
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
