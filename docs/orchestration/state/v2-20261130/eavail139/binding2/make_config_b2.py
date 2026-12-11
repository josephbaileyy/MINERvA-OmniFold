#!/usr/bin/env python3
"""EAVAIL139 binding 2: write a job config (pilot or production) and protected-list.txt from committed records,
every sha by command, never typed.

Usage: make_config_b2.py {pilot|prod|diag|release|rerun} REPO S8_RECORDS OUTDIR
  REPO        a clean checkout at the binding's commit M (driver, patch tool, C-EXACT tool, records)
  S8_RECORDS  REPO-relative: the directory of ENSEMBLE section 8's fetched dump records, <E>.json, committed in REPO
  OUTDIR      must not exist

binding 2 AMENDMENT 1 (2026-12-09): the omnifiles are verified and read IN PLACE on CFS (no stage), and the two dumps
per endpoint are CONSUMED from section 8's run (no dump); binding 2 reads no protected path.

Sources (each read here):
- cov2d's 36 protected paths: d2s0e1-20261127/production-config.ready.json, key cov2d_protected_paths;
- the ten omnifiles and their sha256: state/2d-closeout/stageB/diagnostics/copy/SHA256SUMS.active.src;
- C-NULL references: state/s5p/s3-latunfold-tasks.tsv, --expect-npz-sha256 per endpoint;
- section 8's record for each endpoint (S8_RECORDS/<E>.json, tracked in REPO): verdict PASS, test_i pass, test_ii equal
  with new == pin == the C-NULL reference (the BIND-TIME C-NULL: a failing endpoint refuses here, before any
  connect), the two outputs' sha256, and the dumper argv writing both into S8_DUMPS;
- the CV omnifile's (C-EXACT): eavail_step0.py's OMNI_SHA, which must equal mp2_s1_dump.py's OMNI5D_SHA;
- code shas: the files in REPO; the local import closure by an AST walk.

diag (the director, 2026-12-10, after prod 62979872's C-EXACT DIFFER on Muon_Energy_MINOS_0 and _1): one config per
DIAG_ENDPOINTS entry, in its own namespace under eav139-b2-diag: verify-<E> (the CFS lateral hashed in place, as prod
does), then diag-<E>, eavail139_cexact_diag.py under C-EXACT's interpreter, reading the verified lateral and the CV
omnifile through C-EXACT's own reader (imported unchanged) and writing only its report. READ-ONLY: no consume, no
patch, no product. The section 8 records are not read for diag.

release (the director, 2026-12-11, EAVAIL139-BINDING-2.md 10.11): one config per RELEASE_ENDPOINTS entry (the two
WITHHELD bands), in its own namespace under eav139-b2-rel. READ-ONLY, like diag; nothing is written outside the new
root, and the kept v2 product is read IN PLACE in eav139-b2-prod. Steps:
- verify-<E>: the CFS lateral hashed in place (as diag and prod);
- check-<E>: step 9 exactly as the KEPT products ran it (`eavail139_patch.py check --target-mev 139.57 --pins`), with
  the v2 file pinned to its prod-kept sha256, which is therefore re-checked here (a pin mismatch refuses: STOP);
- ratio-<E>: eavail139_release_ratio.py under C-EXACT's interpreter (the diag's reader), pinned to the diag's committed
  digests (the reproduction gate) and ratio extremes, and to the v2 sha256; exit 3 (FAIL) is a STOP.
Pins come from committed receipts, by command: the v2 paths and sha256 from receipts/prod-kept-20261210.txt's WITHHELD
lines; the digests and extremes from the diag fetch's reports (DIAG_REPORTS). The section 8 records are not read.

rerun (the director, 2026-12-11, EAVAIL139-BINDING-2.md 10.13, after release 63009841 ended TIMEOUT with MINOS_0's
ratio still reading): the release check of RERUN_ENDPOINTS (Muon_Energy_MINOS_0 only), in its own namespace under
eav139-b2-rr0, with release's three steps unchanged and two more, the director's addition: lstat-before-<E> first and
lstat-after-<E> last (eavail139_lstat.py), an lstat of the kept v2 npz in the job's own receipts (its root,
eav139-b2-prod, is not in the protected list); the after step exits 3 (a STOP) if an identity field moved.
"""
import ast
import hashlib
import json
import os
import re
import subprocess
import sys

P = "/pscratch/sd/j/josephrb"
ENV_PREFIX = "/global/homes/j/josephrb/.conda/envs/root_6_28"      # the env the job script activates
PYTHON = ENV_PREFIX + "/bin/python3"
# AMENDMENT 2 (the director, 2026-12-10): C-EXACT reads with uproot, which root_6_28 does not have (pilot 62948219's
# STOP); it runs under omnifold_py310, whose uproot 5.6.9 a committed login receipt shows
# (measurement-paper/5d-community-20261024/fd/gencmp-e/c-r/environment.txt). The driver stays on root_6_28. The job's
# own P11 import probe on the compute node is the real receipt.
CX_ENV_PREFIX = "/global/homes/j/josephrb/.conda/envs/omnifold_py310"
CX_PYTHON = CX_ENV_PREFIX + "/bin/python"
# the modules each tool's interpreter must import (P11): the tool file's own imports at every level, and the module-level
# imports of its local closure (test_fill_b2's TestProbeImports holds these to an AST scan of the code)
PROBE = {"patch": ["numpy", "ROOT"], "cexact": ["numpy", "uproot"], "diag": ["numpy", "uproot"],
         "ratio": ["numpy", "uproot"]}
PROBE["lstat"] = ["json", "os", "stat", "sys"]     # the rerun's lstat tool: stdlib only (its own imports, exactly)
ND = f"{P}/MINERvA-OmniFold/nd-unfolding"
CVOMNI = f"{ND}/runEventLoopOmniFold_5D_MEFHC.root"
S8_DUMPS = f"{P}/ensemble-latredump-20261209/dump/dumps"     # ENSEMBLE section 8's dump directory (PR #1898)
CFSDIR = "/global/cfs/cdirs/m3246/josephrb/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged"
PROTECTED_JSON = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/d2s0e1-20261127/"
                  "production-config.ready.json")
ACTIVE = "docs/orchestration/state/2d-closeout/stageB/diagnostics/copy/SHA256SUMS.active.src"
LATUNF = "docs/orchestration/state/s5p/s3-latunfold-tasks.tsv"
STEP0 = "docs/orchestration/state/eavail-switch-pricing-20261031/step0/eavail_step0.py"
MP2 = "measurement-paper/phase1/mp2/mp2_s1_dump.py"
BINDING = "docs/orchestration/state/v2-20261130/eavail139/binding2"
ENDPOINTS = [f"{b}_{k}" for b in ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA",
                                  "Muon_Energy_MINOS") for k in (0, 1)]
PILOT = "BeamAngleX_1"            # the first line of s3-latdump-tasks.tsv, a c1cba7bf product
# AMENDMENT 2 (the director, 2026-12-10): a fresh pilot root; eav139-b2-pilot stays as job 62948219's incident record
ROOT_NAMES = {"pilot": "eav139-b2-pilot2", "prod": "eav139-b2-prod", "diag": "eav139-b2-diag",
              "release": "eav139-b2-rel"}
ROOT_NAMES["rerun"] = "eav139-b2-rr0"            # the director, 2026-12-11 (10.13): a fresh root for the rerun
#: the director (2026-12-10): the two endpoints whose C-EXACT returned DIFFER in prod 62979872
DIAG_ENDPOINTS = ["Muon_Energy_MINOS_0", "Muon_Energy_MINOS_1"]
#: the director (2026-12-11): the two WITHHELD bands whose release is checked
RELEASE_ENDPOINTS = list(DIAG_ENDPOINTS)
#: the director (2026-12-11, 10.13): the band release 63009841 left unchecked (TIMEOUT in its ratio step)
RERUN_ENDPOINTS = ["Muon_Energy_MINOS_0"]
PROD_KEPT = f"{BINDING}/receipts/prod-kept-20261210.txt"
DIAG_REPORTS = f"{BINDING}/receipts/diag-fetch-20261211T044301Z/out"      # <E>/out/diag-<E>.json


def job_root(mode):
    """The job's root on pscratch (P read at call time, so a repointed P moves it)."""
    return f"{P}/{ROOT_NAMES[mode]}"


ROOTS_M = ["nd-unfolding/eavail139_patch.py", f"{BINDING}/eavail139_cexact.py", f"{BINDING}/eavail139_b2_job.py"]
DIAG_TOOL = f"{BINDING}/eavail139_cexact_diag.py"
RATIO_TOOL = f"{BINDING}/eavail139_release_ratio.py"
LSTAT_TOOL = f"{BINDING}/eavail139_lstat.py"
#: the code each phase's configs pin (diag and release add their tool; pilot and prod are unchanged)
ROOTS = {"pilot": ROOTS_M, "prod": ROOTS_M, "diag": [*ROOTS_M, DIAG_TOOL], "release": [*ROOTS_M, RATIO_TOOL]}
ROOTS["rerun"] = [*ROOTS_M, RATIO_TOOL, LSTAT_TOOL]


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


def clean_at(repo):
    head = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    st = subprocess.run(["git", "-C", repo, "status", "--porcelain"], capture_output=True, text=True, check=True).stdout
    if st.strip():
        sys.exit(f"REFUSED: {repo} is dirty")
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


def latunf_refs(repo):
    """the C-NULL references: each endpoint's --expect-npz-sha256 in s3-latunfold-tasks.tsv"""
    ref = {}
    for line in open(os.path.join(repo, LATUNF)):
        if line.startswith("#"):
            continue
        f = line.rstrip("\n").split("\t")
        name = f[0].removeprefix("latunf_")
        if name in ref:
            sys.exit(f"REFUSED: endpoint {name} appears twice in s3-latunfold-tasks.tsv")
        ref[name] = f[f.index("--expect-npz-sha256") + 1]
    return ref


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
    ref = latunf_refs(repo)
    if sorted(active) != sorted(ENDPOINTS) or sorted(ref) != sorted(ENDPOINTS):
        sys.exit(f"REFUSED: endpoint sets differ: active {sorted(active)} ref {sorted(ref)}")
    o1 = re.search(r'OMNI_SHA = "([0-9a-f]{64})"', open(os.path.join(repo, STEP0)).read()).group(1)
    o2 = re.search(r'OMNI5D_SHA\s*=\s*"([0-9a-f]{64})"', open(os.path.join(repo, MP2)).read()).group(1)
    if o1 != o2:
        sys.exit("REFUSED: the two records of the CV omnifile disagree")
    return active, ref, o1


def tracked(repo, rel):
    p = subprocess.run(["git", "-C", repo, "ls-files", "--error-unmatch", "--", rel], capture_output=True, text=True)
    return p.returncode == 0


def s8_records(repo, rel_dir, eps, ref):
    """The BIND-TIME C-NULL: section 8's committed record for each endpoint must show the dump PASSED, the new signal
    npz EQUAL to its latunf pin, and both outputs written into S8_DUMPS. Returns {E: (npz sha, bkg sha, rel, sha)}."""
    if os.path.isabs(rel_dir) or ".." in rel_dir.split("/"):
        sys.exit(f"REFUSED: S8_RECORDS {rel_dir!r} is not a REPO-relative directory")
    got = {}
    for e in eps:
        rel = f"{rel_dir.rstrip('/')}/{e}.json"
        if not (os.path.isfile(os.path.join(repo, rel)) and not os.path.islink(os.path.join(repo, rel))
                and tracked(repo, rel)):
            sys.exit(f"REFUSED: section 8's record {rel} is not a tracked regular file in {repo}")
        with open(os.path.join(repo, rel), "rb") as f:          # read b2-a1-r1: ONE read, validated and pinned
            raw = f.read()
        try:
            r = json.loads(raw)
        except ValueError:
            sys.exit(f"REFUSED: {rel} is not JSON")
        names = [f"lat_{e}.npz", f"lat_{e}_bkg.npz"]
        outs = r.get("outputs_sha256") if isinstance(r, dict) else None
        t1, t2 = (r.get("test_i") or {}, r.get("test_ii") or {}) if isinstance(r, dict) else ({}, {})
        if not (isinstance(outs, dict) and sorted(outs) == sorted(names) and all(
                isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) for v in outs.values())):
            sys.exit(f"REFUSED: {rel}: outputs_sha256 is not exactly {names} with sha256s")
        if r.get("endpoint") != e or r.get("verdict") != "PASS" or t1.get("pass") is not True:
            sys.exit(f"REFUSED: {rel}: endpoint {r.get('endpoint')!r}, verdict {r.get('verdict')!r}, "
                     f"test_i.pass {t1.get('pass')!r}: not {e}, PASS, true")
        if not (t2.get("equal") is True and t2.get("new") == t2.get("pin") == ref[e] == outs[names[0]]):
            sys.exit(f"REFUSED: {rel}: BIND-TIME C-NULL fails: test_ii equal {t2.get('equal')!r}, new "
                     f"{t2.get('new')!r}, pin {t2.get('pin')!r}, outputs {outs[names[0]]!r}, latunf {ref[e]}")
        cmd = r.get("cmd") if isinstance(r.get("cmd"), list) else []
        flags = {cmd[i]: cmd[i + 1] for i in range(len(cmd) - 1) if cmd[i] in ("--out", "--out-bkg")}
        if flags != {"--out": f"{S8_DUMPS}/{names[0]}", "--out-bkg": f"{S8_DUMPS}/{names[1]}"} or \
                sum(x in ("--out", "--out-bkg") for x in cmd) != 2:
            sys.exit(f"REFUSED: {rel}: the dumper's --out/--out-bkg {flags} are not {S8_DUMPS}/{names}")
        got[e] = (outs[names[0]], outs[names[1]], rel, hashlib.sha256(raw).hexdigest())
    return got


def endpoint_steps(e, ns, active, ref, deploy, pl, s8):
    out = f"{ns}/out"
    name, sha = active[e]
    omni = f"{CFSDIR}/{name}"                       # AMENDMENT 1: read in place, never copied
    lat, bkg, v2 = f"{out}/lat_{e}.npz", f"{out}/lat_{e}_bkg.npz", f"{out}/lat_{e}_v2.npz"
    tool, cx = f"{deploy}/nd-unfolding/eavail139_patch.py", f"{deploy}/{BINDING}/eavail139_cexact.py"
    npz_sha, bkg_sha = s8[e][0], s8[e][1]
    return [
        {"name": f"verify-{e}", "kind": "verify", "src": omni, "sha256": sha},
        {"name": f"consume-npz-{e}", "kind": "consume", "role": "npz", "src": f"{S8_DUMPS}/lat_{e}.npz", "dst": lat,
         "sha256": npz_sha, "outputs": [lat]},
        {"name": f"consume-bkg-{e}", "kind": "consume", "role": "bkg", "src": f"{S8_DUMPS}/lat_{e}_bkg.npz",
         "dst": bkg, "sha256": bkg_sha, "outputs": [bkg]},
        {"name": f"cnull-{e}", "kind": "cnull", "npz": lat, "expect_sha256": ref[e]},
        {"name": f"bkg-{e}", "kind": "bkgrec", "bkg": bkg, "npz": lat, "out_json": f"{out}/lat_{e}_bkg.arrays.json",
         "outputs": [f"{out}/lat_{e}_bkg.arrays.json"]},
        {"name": f"patch-{e}", "kind": "tool", "tool": tool, "tool_cwd": f"{deploy}/nd-unfolding",
         "argv": ["npz", "--dump", lat, "--omnifile", omni, "--rows", "current", "--out", v2,
                  "--protected-list", pl, "--pins", f"{out}/pins-patch-{e}.json"],
         "pins": {lat: ref[e]}, "pins_file": f"{out}/pins-patch-{e}.json",
         "inputs": [lat, omni], "outputs": [v2], "receipt": f"{v2}.eavail139.json", "out_field": "out_sha256",
         "exempt_root_inputs": [omni], "probe_imports": list(PROBE["patch"])},
        {"name": f"cexact-{e}", "kind": "tool", "tool": cx, "tool_cwd": f"{deploy}/{BINDING}",
         "python": CX_PYTHON, "python_env_prefix": CX_ENV_PREFIX, "probe_imports": list(PROBE["cexact"]),
         "argv": ["--lateral", omni, "--cv", CVOMNI, "--cv-sha256", "__CVOMNI_SHA__",
                  "--out", f"{out}/cexact-{e}.json"],
         "inputs": [omni, CVOMNI], "receipt": f"{out}/cexact-{e}.json", "require_verdict": "EQUAL"},
    ]


def make_cfg(mode, e, root, prot, pl_sha, code, opener, active, ref, cvomni_sha, s8):
    """One endpoint's config. s8[e] = (npz sha, bkg sha, record path, record sha) from s8_records."""
    deploy = f"{root}/deploy"
    pl = f"{deploy}/{BINDING}/protected-list.txt"
    ns = f"{root}/{e}"
    out = f"{ns}/out"
    tool = f"{deploy}/nd-unfolding/eavail139_patch.py"
    steps = endpoint_steps(e, ns, active, ref, deploy, pl, s8)
    v2 = f"{out}/lat_{e}_v2.npz"
    steps.append({"name": "check", "kind": "tool", "tool": tool, "tool_cwd": f"{deploy}/nd-unfolding",
                  "argv": ["check", "--target-mev", "139.57", "--pins", f"{out}/pins-check.json", v2],
                  "pins": {v2: {"from_step": f"patch-{e}", "field": "out_sha256"}},
                  "consumes": [{"step": f"patch-{e}", "field": "out", "out": v2}],
                  "pins_file": f"{out}/pins-check.json", "inputs": [v2], "probe_imports": list(PROBE["patch"])})
    for s_ in steps:
        s_["argv"] = [cvomni_sha if x == "__CVOMNI_SHA__" else x for x in s_.get("argv", [])]
    return {"schema": "eavail139-b2/1", "pilot": mode == "pilot", "endpoint": e,
            "python": PYTHON, "env_prefix": ENV_PREFIX, "python_version": "3.11.14", "compute_host_prefix": "nid",
            "pscratch_root": P, "ns": ns, "out": out, "cfs_dir": CFSDIR, "s8_dump_dir": S8_DUMPS, "deploy": deploy,
            "protected": prot, "protected_list_file": pl, "protected_list_sha256": pl_sha,
            "root_opener": opener, "code": code, "steps": steps,
            "env": {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                    "PYTHONDONTWRITEBYTECODE": "1"},
            "records": {"active": ACTIVE, "c_null": LATUNF, "cv_omnifile": [STEP0, MP2],
                        "s8": {s8[e][2]: s8[e][3]}}}


def make_diag_cfg(e, root, prot, pl_sha, code, opener, active, cvomni_sha):
    """One diag config: verify-<E>, then diag-<E> (read-only; its report is its receipt, no verdict is required)."""
    deploy = f"{root}/deploy"
    ns = f"{root}/{e}"
    out = f"{ns}/out"
    name, sha = active[e]
    omni = f"{CFSDIR}/{name}"
    report = f"{out}/diag-{e}.json"
    steps = [
        {"name": f"verify-{e}", "kind": "verify", "src": omni, "sha256": sha},
        {"name": f"diag-{e}", "kind": "tool", "tool": f"{deploy}/{DIAG_TOOL}", "tool_cwd": f"{deploy}/{BINDING}",
         "python": CX_PYTHON, "python_env_prefix": CX_ENV_PREFIX, "probe_imports": list(PROBE["diag"]),
         "argv": ["--cv", CVOMNI, "--cv-sha256", cvomni_sha, "--lateral", omni, "--out", report],
         "inputs": [omni, CVOMNI], "receipt": report},
    ]
    return {"schema": "eavail139-b2/1", "pilot": False, "endpoint": e,
            "python": PYTHON, "env_prefix": ENV_PREFIX, "python_version": "3.11.14", "compute_host_prefix": "nid",
            "pscratch_root": P, "ns": ns, "out": out, "cfs_dir": CFSDIR, "s8_dump_dir": S8_DUMPS, "deploy": deploy,
            "protected": prot, "protected_list_file": f"{deploy}/{BINDING}/protected-list.txt",
            "protected_list_sha256": pl_sha, "root_opener": opener, "code": code, "steps": steps,
            "env": {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                    "PYTHONDONTWRITEBYTECODE": "1"},
            "records": {"active": ACTIVE, "cv_omnifile": [STEP0, MP2]}}


def withheld(repo):
    """{E: (v2 path, sha256)} from prod-kept's WITHHELD lines, for exactly RELEASE_ENDPOINTS."""
    got = {}
    if not tracked(repo, PROD_KEPT):
        sys.exit(f"REFUSED: {PROD_KEPT} is not tracked")
    with open(os.path.join(repo, PROD_KEPT)) as f:
        for line in f:                                # data rows are indented; the section header is not
            if not line.startswith("  WITHHELD "):
                continue
            m = re.fullmatch(r"  WITHHELD (\S+)  (\S+)  sha256 ([0-9a-f]{64})  C-EXACT DIFFER .*\n", line)
            if not m or m.group(1) in got:
                sys.exit(f"REFUSED: {PROD_KEPT}: a WITHHELD row is not '  WITHHELD E  PATH  sha256 HEX  C-EXACT "
                         f"DIFFER ...' (or repeats an endpoint): {line!r}")
            got[m.group(1)] = (m.group(2), m.group(3))
    if sorted(got) != sorted(RELEASE_ENDPOINTS):
        sys.exit(f"REFUSED: {PROD_KEPT} withholds {sorted(got)}, not {sorted(RELEASE_ENDPOINTS)}")
    for e, (path, _) in got.items():
        if path != f"{job_root('prod')}/{e}/out/lat_{e}_v2.npz":
            sys.exit(f"REFUSED: {PROD_KEPT}: {e}'s path {path} is not prod's {e}/out/lat_{e}_v2.npz")
    return got


def diag_pins(repo, e, omni, cv_sha):
    """The diag report's digests (both trees, cv and lateral) and its w_truth ratio extremes (q0.0, q1.0 to 5
    decimals), which must be the same in both trees. The report must be the diag of this band's lateral AND of the
    intended CV (CVOMNI at cv_sha; read r1, MINOR)."""
    rel = f"{DIAG_REPORTS}/{e}/out/diag-{e}.json"
    if not tracked(repo, rel):
        sys.exit(f"REFUSED: {rel} is not tracked")
    with open(os.path.join(repo, rel)) as f:
        d = json.load(f)
    if list(d.get("laterals", {})) != [omni]:
        sys.exit(f"REFUSED: {rel} is not the diag of {omni}")
    if (d.get("cv"), d.get("cv_sha256")) != (CVOMNI, cv_sha):
        sys.exit(f"REFUSED: {rel}'s CV {d.get('cv')!r} at {d.get('cv_sha256')!r} is not {CVOMNI} at {cv_sha}")
    lat = d["laterals"][omni]
    digests, ext = [], set()
    for t in ("mc_signal_reco", "mc_truth_denom"):
        for role in ("cv", "lateral"):
            g = lat[t]["digest"][role]
            if not (re.fullmatch(r"[0-9a-f]{64}", g["sha256"]) and isinstance(g["rows"], int) and g["rows"] > 0):
                sys.exit(f"REFUSED: {rel}: {t} {role} digest {g!r}")
            digests += ["--expect-digest", t, role, g["sha256"], str(g["rows"])]
        q = lat[t]["columns"]["w_truth"]["ratio_lateral_over_cv_quantiles"]
        ext.add((f"{q['0.0']:.5f}", f"{q['1.0']:.5f}"))
    if len(ext) != 1:
        sys.exit(f"REFUSED: {rel}: the two trees' ratio extremes differ {sorted(ext)}")
    return digests, ["--expect-extremes", *ext.pop()], rel, sha256(os.path.join(repo, rel))


def make_release_cfg(repo, e, root, prot, pl_sha, code, opener, active, cvomni_sha, kept, lstat=False):
    """One release config: verify-<E>, check-<E> (step 9, the v2 pinned to prod-kept), ratio-<E>; with lstat (rerun),
    lstat-before-<E> first and lstat-after-<E> last."""
    deploy = f"{root}/deploy"
    ns = f"{root}/{e}"
    out = f"{ns}/out"
    name, sha = active[e]
    omni = f"{CFSDIR}/{name}"
    v2, v2_sha = kept[e]
    digests, ext, drel, dsha = diag_pins(repo, e, omni, cvomni_sha)
    report = f"{out}/ratio-{e}.json"
    steps = [
        {"name": f"verify-{e}", "kind": "verify", "src": omni, "sha256": sha},
        {"name": f"check-{e}", "kind": "tool", "tool": f"{deploy}/nd-unfolding/eavail139_patch.py",
         "tool_cwd": f"{deploy}/nd-unfolding",
         "argv": ["check", "--target-mev", "139.57", "--pins", f"{out}/pins-check.json", v2],
         "pins": {v2: v2_sha}, "pins_file": f"{out}/pins-check.json", "inputs": [v2],
         "probe_imports": list(PROBE["patch"])},
        {"name": f"ratio-{e}", "kind": "tool", "tool": f"{deploy}/{RATIO_TOOL}", "tool_cwd": f"{deploy}/{BINDING}",
         "python": CX_PYTHON, "python_env_prefix": CX_ENV_PREFIX, "probe_imports": list(PROBE["ratio"]),
         "argv": ["--cv", CVOMNI, "--cv-sha256", cvomni_sha, "--lateral", omni, "--npz", v2, "--npz-sha256", v2_sha,
                  *digests, *ext, "--out", report],
         "inputs": [omni, CVOMNI, v2], "receipt": report},
    ]
    if lstat:
        lst = f"{deploy}/{LSTAT_TOOL}"
        before, after = f"{out}/lstat-before-{e}.json", f"{out}/lstat-after-{e}.json"
        steps = [{"name": f"lstat-before-{e}", "kind": "tool", "tool": lst, "tool_cwd": f"{deploy}/{BINDING}",
                  "probe_imports": list(PROBE["lstat"]), "argv": ["--path", v2, "--out", before],
                  "inputs": [v2], "receipt": before},
                 *steps,
                 {"name": f"lstat-after-{e}", "kind": "tool", "tool": lst, "tool_cwd": f"{deploy}/{BINDING}",
                  "probe_imports": list(PROBE["lstat"]), "argv": ["--path", v2, "--out", after, "--before", before],
                  # read rr0-1 (MAJOR): the driver re-hashes the before receipt and checks it names v2 first
                  "consumes": [{"step": f"lstat-before-{e}", "field": "path", "out": v2}],
                  "inputs": [v2], "receipt": after}]
    return {"schema": "eavail139-b2/1", "pilot": False, "endpoint": e,
            "python": PYTHON, "env_prefix": ENV_PREFIX, "python_version": "3.11.14", "compute_host_prefix": "nid",
            "pscratch_root": P, "ns": ns, "out": out, "cfs_dir": CFSDIR, "s8_dump_dir": S8_DUMPS, "deploy": deploy,
            "protected": prot, "protected_list_file": f"{deploy}/{BINDING}/protected-list.txt",
            "protected_list_sha256": pl_sha, "root_opener": opener, "code": code, "steps": steps,
            "env": {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                    "PYTHONDONTWRITEBYTECODE": "1"},
            "records": {"active": ACTIVE, "cv_omnifile": [STEP0, MP2],
                        "prod_kept": {PROD_KEPT: sha256(os.path.join(repo, PROD_KEPT))}, "diag": {drel: dsha}}}


def release_cfg(repo, e, pl_sha, mode="release"):
    """One release config, whole, exactly as main writes it (main calls this); the fill requires each release config
    to equal it (reads r2, r3), so no field (steps, records, env, ...) can hold a value the generator would not write.
    pl_sha is the sha256 of the protected-list.txt written beside the configs. mode "rerun" writes the rerun config
    (its own root and closure, and the two lstat steps)."""
    if mode not in ("release", "rerun"):
        sys.exit(f"REFUSED: release_cfg mode {mode!r}")
    root = job_root(mode)
    cl = closure(repo, ROOTS[mode])
    untracked = [r for r in (*cl, ACTIVE, STEP0, MP2, LATUNF, PROTECTED_JSON) if not tracked(repo, r)]
    if untracked:                                     # read r4 (MINOR): only tracked code and records shape a config
        sys.exit(f"REFUSED: the release config would read untracked files: {untracked}")
    active, _, cvomni_sha = records(repo)
    code = {f"{root}/deploy/{r}": sha256(os.path.join(repo, r)) for r in cl}
    return make_release_cfg(repo, e, root, protected(repo), pl_sha, code, root_opener(repo), active, cvomni_sha,
                            withheld(repo), lstat=mode == "rerun")


def main(argv):
    if len(argv) != 4 or argv[0] not in ("pilot", "prod", "diag", "release", "rerun"):
        sys.exit(__doc__)
    mode, repo, s8_dir, outdir = argv
    clean_at(repo)
    if os.path.exists(outdir):
        sys.exit(f"REFUSED: {outdir} exists")
    prot = protected(repo)
    active, ref, cvomni_sha = records(repo)
    root = job_root(mode)                           # the job's root; each endpoint runs in root/<E> (its own NS)
    for q in prot:
        if related(root, q):
            sys.exit(f"REFUSED: the namespace root {root} is related to the protected path {q}")
    for q in prot:
        if related(S8_DUMPS, q) or related(CFSDIR, q):
            sys.exit(f"REFUSED: {S8_DUMPS} or {CFSDIR} is related to the protected path {q}")
    deploy = f"{root}/deploy"
    eps = {"pilot": [PILOT], "diag": DIAG_ENDPOINTS, "release": RELEASE_ENDPOINTS}.get(
        mode, [e for e in ENDPOINTS if e != PILOT])
    if mode == "rerun":
        eps = RERUN_ENDPOINTS
    # the BIND-TIME C-NULL, before anything is written (diag and release consume no dump and read no section 8 record)
    s8 = None if mode in ("diag", "release", "rerun") else s8_records(repo, s8_dir, eps, ref)
    kept = withheld(repo) if mode in ("release", "rerun") else None
    if kept:
        for e, (v2, _) in kept.items():
            for q in prot:
                if related(v2, q):
                    sys.exit(f"REFUSED: the kept product {v2} is related to the protected path {q}")
    os.makedirs(outdir)
    plf = os.path.join(outdir, "protected-list.txt")
    with open(plf, "w") as f:
        f.write("# cov2d_protected_paths from " + PROTECTED_JSON + "\n" + "\n".join(prot) + "\n")
    code = {f"{deploy}/{r}": sha256(os.path.join(repo, r)) for r in closure(repo, ROOTS[mode])}
    opener = root_opener(repo)
    names = []
    for e in eps:
        if mode == "diag":
            cfg = make_diag_cfg(e, root, prot, sha256(plf), code, opener, active, cvomni_sha)
        elif mode == "release":
            cfg = release_cfg(repo, e, sha256(plf))
        elif mode == "rerun":
            cfg = release_cfg(repo, e, sha256(plf), "rerun")
        else:
            cfg = make_cfg(mode, e, root, prot, sha256(plf), code, opener, active, ref, cvomni_sha, s8)
        name = f"config-{mode}-{e}.json"
        with open(os.path.join(outdir, name), "w") as f:
            json.dump(cfg, f, indent=1, sort_keys=True)
            f.write("\n")
        names.append(name)
    print(f"wrote {len(names)} config(s) for {mode} under {root}: {' '.join(names)}; and protected-list.txt")


if __name__ == "__main__":
    main(sys.argv[1:])
