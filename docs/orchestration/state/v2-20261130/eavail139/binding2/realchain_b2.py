#!/usr/bin/env python3
"""EAVAIL139 binding 2, PRE-GO item 3 (the director, 2026-12-09): run the GENERATED chain locally, with no NERSC.

Usage: realchain_b2.py REPO ROOT RECEIPT_DIR CX_PYTHON
  REPO         a clean checkout at the binding's commit M
  ROOT         an empty directory on a noatime mount (realchain_b2.sh makes one: an APFS image attached noatime)
  RECEIPT_DIR  must not exist; receives RESULT.json, the config, the driver's stdout and every file in out/
  CX_PYTHON    C-EXACT's own interpreter (AMENDMENT 2): a --copies venv's bin/python whose prefix holds a conda-meta
               stand-in (realchain_b2.sh makes it); the generator's CX_PYTHON / CX_ENV_PREFIX are repointed to it

What is real here:
- the config comes from make_config_b2.make_cfg / endpoint_steps (the generator itself, imported from REPO) for the
  pilot endpoint. Only the module's path constants are repointed into ROOT, and only the stand-in inputs' shas are
  supplied. RESULT.json's config_vs_production builds the PRODUCTION config from the same records with a fresh
  instance of the generator (constants untouched), maps the local paths back, blanks every 64-hex string, and
  requires that the two differ only in the protected list and python_version (both declared below). It also lists
  the committed config-*.json that predate AMENDMENT 1 (they still name deploy_hist): those are refilled at GO;
- the driver (eavail139_b2_job.py), the patch tool (nd-unfolding/eavail139_patch.py) and C-EXACT
  (binding2/eavail139_cexact.py) run from a deploy copy of M's import closure, pinned by sha as in production. The
  driver is the job's entry point, main(), and every tool runs as [its step's python (else cfg python), -B, tool]
  + argv: C-EXACT under CX_PYTHON, without the driver's PYTHONPATH, after the driver's P11 probe of both
  interpreters (AMENDMENT 2);
- section 8's two dumps per endpoint come from section 8's dumper (s5p_input_dumps.py lateral) at M.

What is a stand-in (each one is also listed in RESULT.json "deviations"):
- the omnifiles are stub omnifiles (nd-unfolding/tests/eavail139_stub.py make_pair). The lateral endpoint is the
  135 MeV loop. The CV omnifile is the same events with every reco branch shifted and the rows permuted, so the
  truth tuples are equal as multisets and C-EXACT should say EQUAL;
- macOS has no O_NOATIME. realchain_b2.sh installs a one-line .pth in the run's venv that sets os.O_NOATIME = 0 (a
  plain O_RDONLY|O_NOFOLLOW open), and ROOT sits on a noatime mount, so no read moves an atime: the mount does
  what the flag does on Linux. The tools' own refusal without O_NOATIME is tested elsewhere (test_eavail139_patch,
  test_eavail139_cexact); this run does not test it;
- the 36 protected paths are NERSC paths, so two local stand-ins (one file, one directory) take their place;
- the driver is called in-process as main([config], env, host) with SLURM_JOB_ID=realchain-local and host
  nid-realchain-local. The config's python_version is this interpreter's, and env_prefix holds a conda-meta
  stand-in (one name per pip package) because a venv has none;
- section 8's record is written here in section 8's schema (not committed): this run consumes the dumps, it does
  not test the bind-time record checks (test_fill_b2 does).

Checks (all must hold for verdict PASS): the driver exits 0; C-EXACT's receipt says EQUAL; the patched v2 npz
equals a native 139.57 MeV dump of the v2 stub loop (the patch suite's own rule: every array exact, except the
truth E_avail column, within 1 float32 ulp, and denom_nd, within rtol 1e-12); and a control C-EXACT run on the v2
loop against the same CV says DIFFER (exit 3); and the config differs from the production one only in the declared
fields (above).

MEASURES: that the generated chain runs end to end with the real tools on real-shaped inputs. CANNOT AUTHORIZE:
any NERSC contact (that needs the director's GO naming a sha).
"""
import hashlib
import importlib.util
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from contextlib import redirect_stdout
from pathlib import Path

E = "BeamAngleX_1"
BINDING = "docs/orchestration/state/v2-20261130/eavail139/binding2"
CV_NAME = "runEventLoopOmniFold_5D_MEFHC.root"
RECO = ("sim", "sim_pz", "sim_eavail", "sim_q3", "sim_W")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def run(argv, cwd=None):
    p = subprocess.run([str(x) for x in argv], cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return {"argv": [str(x) for x in argv], "rc": p.returncode, "stdout_tail": p.stdout[-4000:],
            "stderr_tail": p.stderr[-4000:]}


def must(rec, what):
    if rec["rc"] != 0:
        sys.exit(f"REFUSED: {what} failed rc {rec['rc']}: {rec['stderr_tail'][-1500:]}")
    return rec


def mount_options(path):
    """The mount options of the filesystem holding path (the longest mount point that is a prefix of it)."""
    best, opts = "", ""
    for line in subprocess.run(["mount"], capture_output=True, text=True, check=True).stdout.splitlines():
        m = re.match(r"^\S+ on (.+) \((.*)\)$", line)
        if m and (path == m.group(1) or path.startswith(m.group(1).rstrip("/") + "/")) and len(m.group(1)) > len(best):
            best, opts = m.group(1), m.group(2)
    return best, [o.strip() for o in opts.split(",")]


def make_cv(src, dst, repo):
    """The CV stand-in: src's events with every reco branch scaled by 1.02 and the rows permuted; truth unchanged."""
    import numpy as np
    import ROOT
    import uproot
    sys.path.insert(0, str(Path(repo) / "nd-unfolding" / "tests"))
    import eavail139_stub as stub
    code = {np.dtype("float64"): "D", np.dtype("int32"): "I", np.dtype("uint8"): "b", np.dtype("bool"): "b"}
    with uproot.open(src) as f:
        trees = {t: f[t].arrays(library="np") for t in ("mc_signal_reco", "mc_truth_denom")}
    rng = np.random.default_rng(20261209)
    fin = ROOT.TFile.Open(str(src))
    out = ROOT.TFile(str(dst), "RECREATE")
    keep = []
    for name in ("mc_background", "data"):
        out.cd()
        c = fin.Get(name).CloneTree(-1)
        c.Write()
        keep.append(c)
    for name, arr in trees.items():
        n = len(next(iter(arr.values())))
        perm = rng.permutation(n)
        spec = {b: code[v.dtype] for b, v in arr.items()}
        rows = []
        for i in perm:
            r = {}
            for b, v in arr.items():
                x = v[i].item()
                r[b] = x * 1.02 if b in RECO else (int(x) if spec[b] in ("I", "b") else x)
            rows.append(r)
        out.cd()
        t = stub._tree(name, spec, rows)
        t.Write()
        keep.append(t)
    out.cd()
    for p in ("mcPOTUsed", "dataPOTUsed"):
        fin.Get(p).Write(p)
    out.Close()
    fin.Close()


def v2_equal(got, want, ea_col=2, hist="denom_nd"):
    """test_eavail139_patch.assert_v2_equal's rule, returning the first failing key (None when equal)."""
    import numpy as np

    def eq(a, b):
        a, b = np.asarray(a), np.asarray(b)
        if a.dtype.kind in "fc" and b.dtype.kind in "fc":
            return a.shape == b.shape and bool(np.array_equal(a, b, equal_nan=True))
        return a.shape == b.shape and bool(np.array_equal(a, b))

    for k in want:
        if k in ("MCgen", hist):
            continue
        if k not in got or not eq(got[k], want[k]):
            return k
    g, w = np.asarray(got["MCgen"]), np.asarray(want["MCgen"])
    if g.shape != w.shape:
        return "MCgen shape"
    other = [c for c in range(g.shape[1]) if c != ea_col]
    if not eq(g[:, other], w[:, other]):
        return "MCgen non-E_avail columns"
    a, b = g[:, ea_col].astype(np.float32), w[:, ea_col].astype(np.float32)
    fin = np.isfinite(a) & np.isfinite(b)
    if not np.array_equal(np.isfinite(a), np.isfinite(b)):
        return "MCgen E_avail finiteness"
    ia, ib = a[fin].view(np.int32).astype(np.int64), b[fin].view(np.int32).astype(np.int64)
    if fin.any() and int(np.abs(ia - ib).max()) > 1:
        return "MCgen E_avail > 1 ulp"
    if not np.allclose(got[hist], want[hist], rtol=1e-12, atol=0.0):
        return hist
    return None


def main(argv):
    if len(argv) == 4 and argv[0] == "--make-cv":
        make_cv(*argv[1:])
        return 0
    if len(argv) != 4:
        sys.exit(__doc__)
    repo, root, rdir = (os.path.realpath(x) for x in argv[:3])
    cx_py = os.path.abspath(argv[3])
    cx_envp = os.path.dirname(os.path.dirname(cx_py))
    if os.path.realpath(cx_py) != cx_py or not os.path.isdir(os.path.join(cx_envp, "conda-meta")):
        sys.exit(f"REFUSED: {cx_py} is not a --copies venv python with {cx_envp}/conda-meta (realchain_b2.sh makes it)")
    t0 = time.time()
    sys.path.insert(0, os.path.join(repo, BINDING))
    import make_config_b2 as m
    head = m.clean_at(repo)
    if os.path.exists(rdir):
        sys.exit(f"REFUSED: {rdir} exists")
    if not os.path.isdir(root) or os.listdir(root):
        sys.exit(f"REFUSED: {root} is not an empty directory")
    mnt, opts = mount_options(root)
    if "noatime" not in opts:
        sys.exit(f"REFUSED: {root} is on {mnt} ({opts}), not a noatime mount")
    if getattr(os, "O_NOATIME", None) is None:
        sys.exit("REFUSED: os.O_NOATIME is undefined in this interpreter (realchain_b2.sh installs the .pth)")
    py = os.path.abspath(sys.executable)          # the venv's own path: its realpath would skip the venv's site-packages
    nd, tests = os.path.join(repo, "nd-unfolding"), os.path.join(repo, "nd-unfolding", "tests")
    sys.path.insert(0, nd)
    import eavail_pion_mass as epm
    old = epm.MARKER_REQUIRED_SINCE_EPOCH - 30 * 86400.0          # the patch suite's OLD: an unmarked v1 loop
    R = Path(root)
    gen, cfs, s8d, ndd, prot, envp = (R / d for d in ("gen", "cfs", "s8", "nd", "prot", "env"))
    for d in (gen, cfs, s8d, ndd, prot, envp / "conda-meta"):
        d.mkdir(parents=True)
    steps = {}
    # ---- inputs (stand-ins), made with M's own code
    steps["stub"] = must(run([py, "-B", f"{tests}/eavail139_stub.py", "make_pair", gen, "--seed", "7"], cwd=tests),
                         "the stub omnifiles")
    lat_omni = cfs / f"runEventLoopOmniFold_5D_MEFHC_active_{E}.root"
    shutil.copyfile(gen / "omni_v1.root", lat_omni)
    cv_omni = ndd / CV_NAME
    steps["cv"] = must(run([py, "-B", os.path.abspath(__file__), "--make-cv", lat_omni, cv_omni, repo]),
                       "the CV stand-in")
    for p in (lat_omni, cv_omni, gen / "omni_v1.root"):
        os.utime(p, (old, old))
    mc = gen / "mc.root"
    steps["cv_npz"] = must(run([py, "-B", f"{nd}/nn_dump_inputs.py", "--omnifile", cv_omni, "--mcfile", mc,
                                "--axes", "eavail,q3,W", "--out", gen / "cv.npz"], cwd=nd), "the CV npz")
    lat, bkg = s8d / f"lat_{E}.npz", s8d / f"lat_{E}_bkg.npz"
    s8cmd = [py, "-B", f"{nd}/s5p_input_dumps.py", "lateral", "--omnifile", lat_omni, "--cv-npz", gen / "cv.npz",
             "--mcfile", mc, "--out", lat, "--out-bkg", bkg]
    steps["s8_dump"] = must(run(s8cmd, cwd=nd), "section 8's dumper")
    steps["native_v2"] = must(run([py, "-B", f"{nd}/nn_dump_inputs.py", "--omnifile", gen / "omni_v2.root",
                                   "--mcfile", mc, "--axes", "eavail,q3,W", "--eavail-pion-mass-mev", "139.57",
                                   "--out", gen / "native_v2.npz"], cwd=nd), "the native v2 dump")
    held = prot / "held.npz"
    held.write_bytes(b"a protected file stand-in")
    (prot / "area").mkdir()
    protected = [str(held), str(prot / "area")]
    pkgs = subprocess.run([py, "-m", "pip", "list", "--format=freeze"], capture_output=True, text=True,
                          check=True).stdout.split()
    for p in pkgs:
        (envp / "conda-meta" / (p.replace("==", "-") + ".json")).write_text("{}")
    # ---- the generator, with its path constants repointed into ROOT
    m.P, m.CFSDIR, m.S8_DUMPS = str(R / "ps"), str(cfs), str(s8d)
    m.CVOMNI, m.PYTHON, m.ENV_PREFIX = str(cv_omni), py, str(envp)
    m.CX_PYTHON, m.CX_ENV_PREFIX = cx_py, cx_envp
    jroot = m.job_root("pilot")
    deploy = f"{jroot}/deploy"
    code = {}
    for r in m.closure(repo, m.ROOTS_M):
        dst = Path(deploy) / r
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(os.path.join(repo, r), dst)
        code[str(dst)] = m.sha256(os.path.join(repo, r))
        if m.sha256(dst) != code[str(dst)]:
            sys.exit(f"REFUSED: the deploy copy of {r} differs from M")
    pl = Path(deploy) / BINDING / "protected-list.txt"
    pl.write_text("# cov2d_protected_paths stand-ins (realchain_b2.py)\n" + "\n".join(protected) + "\n")
    rec = {"endpoint": E, "verdict": "PASS", "test_i": {"pass": True},
           "test_ii": {"equal": True, "new": sha(lat), "pin": sha(lat)},
           "outputs_sha256": {lat.name: sha(lat), bkg.name: sha(bkg)}, "cmd": [str(x) for x in s8cmd]}
    recf = gen / f"{E}.json"
    recf.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    active = {E: (lat_omni.name, sha(lat_omni))}
    ref = {E: sha(lat)}
    s8 = {E: (sha(lat), sha(bkg), f"(local) {recf}", sha(recf))}
    cfg = m.make_cfg("pilot", E, jroot, protected, sha(pl), code, m.root_opener(repo), active, ref, sha(cv_omni), s8)
    cfg["python_version"] = platform.python_version()
    os.makedirs(cfg["out"])
    cfgf = Path(jroot) / f"config-pilot-{E}.json"
    cfgf.write_text(json.dumps(cfg, indent=1, sort_keys=True) + "\n")
    # ---- the config against the committed one: map local paths back, blank every sha
    back = [(str(cv_omni), m_const("CVOMNI", repo)), (str(s8d), m_const("S8_DUMPS", repo)),
            (str(cfs), m_const("CFSDIR", repo)), (str(envp), m_const("ENV_PREFIX", repo)), (py, m_const("PYTHON", repo)),
            (cx_py, m_const("CX_PYTHON", repo)), (cx_envp, m_const("CX_ENV_PREFIX", repo)),
            (m.P, m_const("P", repo))]
    # the production config from the same records: a fresh instance of the generator, its constants untouched
    spec = importlib.util.spec_from_file_location("make_config_b2_prod", os.path.join(repo, BINDING, "make_config_b2.py"))
    mp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mp)
    proot = mp.job_root("pilot")
    pcode = {f"{proot}/deploy/{k[len(deploy) + 1:]}": v for k, v in code.items()}
    prod = mp.make_cfg("pilot", E, proot, mp.protected(repo), sha(pl), pcode, mp.root_opener(repo), active, ref,
                       sha(cv_omni), s8)
    diffs = sorted(set(flat(blank(cfg, back))) ^ set(flat(blank(prod, []))))
    declared = [d for d in diffs if not re.match(r"^/(protected\[\d+\]|python_version) = ", d)]
    stale = sorted(f.name for f in Path(repo, BINDING).glob("config-*.json") if "deploy_hist" in json.loads(f.read_text()))
    # ---- the driver: the job's entry point, from the deploy copy, in-process (P8: it runs under cfg python)
    spec = importlib.util.spec_from_file_location("eavail139_b2_job_deploy", f"{deploy}/{BINDING}/eavail139_b2_job.py")
    job = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(job)
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = job.main([str(cfgf)], env={"SLURM_JOB_ID": "realchain-local", "EAV139_EXPECT_ENV_SHA256": "none"},
                      host="nid-realchain-local")
    out = Path(cfg["out"])
    cx = json.loads((out / f"cexact-{E}.json").read_text()) if (out / f"cexact-{E}.json").is_file() else {}
    import numpy as np
    v2 = out / f"lat_{E}_v2.npz"
    first_diff = v2_equal(dict(np.load(v2, allow_pickle=True)), dict(np.load(gen / "native_v2.npz", allow_pickle=True))) \
        if v2.is_file() else "no v2 npz"
    control = run([cx_py, "-B", f"{deploy}/{BINDING}/eavail139_cexact.py", "--lateral", gen / "omni_v2.root", "--cv",
                   cv_omni, "--cv-sha256", sha(cv_omni), "--out", gen / "cexact-control.json"],
                  cwd=f"{deploy}/{BINDING}")
    checks = {"driver_rc_0": rc == 0, "cexact_EQUAL": cx.get("verdict") == "EQUAL",
              "patched_v2_equals_native_v2": first_diff is None, "control_cexact_DIFFER_rc3": control["rc"] == 3,
              "config_equals_production_but_declared_fields": not declared}
    os.makedirs(rdir)
    (Path(rdir) / "driver-stdout.txt").write_text(buf.getvalue())
    (Path(rdir) / "config-pilot-local.json").write_text(cfgf.read_text())
    os.makedirs(Path(rdir) / "out")
    for f in sorted(out.iterdir()):                 # every file the job wrote (the npz are small on stub inputs)
        shutil.copyfile(f, Path(rdir) / "out" / f.name)
    shutil.copyfile(gen / "cexact-control.json", Path(rdir) / "cexact-control.json") \
        if (gen / "cexact-control.json").is_file() else None
    import numpy, uproot, ROOT  # noqa: E401
    result = {
        "schema": "eavail139-b2-realchain/1", "M": head, "endpoint": E, "utc_end": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                                                                time.gmtime()),
        "seconds": round(time.time() - t0, 1), "verdict": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
        "driver_rc": rc, "cexact_verdict": cx.get("verdict"), "patched_vs_native_first_diff": first_diff,
        "control": control,
        "interpreter": {"python": py, "version": platform.python_version(), "numpy": numpy.__version__,
                        "uproot": uproot.__version__, "ROOT": ROOT.gROOT.GetVersion(), "O_NOATIME": os.O_NOATIME},
        "cexact_interpreter": json.loads(must(run([cx_py, "-B", "-c", CX_VERSIONS]), "C-EXACT's interpreter")
                                         ["stdout_tail"]),
        "mount": {"point": mnt, "options": opts},
        "config_vs_production": {
            "how": "make_cfg from a fresh make_config_b2 (production constants, cov2d's 36 paths) on the same records; "
                   "local paths mapped back, every 64-hex string blanked; the multiset difference of leaf lines",
            "differences": sorted(re.sub(r"^(/protected\[\d+\]) = .*", r"\1 = <a protected path>", d) for d in diffs),
            "undeclared_differences": declared,
            "committed_configs_predating_amendment_1": stale},
        "inputs_sha256": {str(p.relative_to(R)): sha(p) for p in (lat_omni, cv_omni, gen / "omni_v2.root", mc,
                                                                    gen / "cv.npz", lat, bkg, gen / "native_v2.npz")},
        "out_sha256": {f"out/{f.name}": sha(f) for f in sorted(out.iterdir()) if f.is_file()},
        "code_sha256": {k[len(deploy) + 1:]: v for k, v in sorted(code.items())},
        "input_steps": steps,
        "deviations": [
            "inputs: stub omnifiles (nd-unfolding/tests/eavail139_stub.py make_pair, seed 7); CV = the lateral stub "
            "with reco branches x1.02 and rows permuted (truth unchanged)",
            "O_NOATIME: macOS has none; a .pth sets os.O_NOATIME = 0 and ROOT is on a noatime mount",
            "protected: 2 local stand-ins replace cov2d's 36 NERSC paths",
            "driver: main() in-process with SLURM_JOB_ID=realchain-local, host nid-realchain-local",
            "config: python_version is this interpreter's; env_prefix/conda-meta is a pip-list stand-in",
            "C-EXACT's interpreter: a local --copies venv (CX_PYTHON) for omnifold_py310; its conda-meta is a pip-list "
            "stand-in",
            "section 8's record: written here in its schema, not committed; the bind-time record checks are not tested"],
    }
    (Path(rdir) / "RESULT.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({"verdict": result["verdict"], "checks": checks, "driver_rc": rc, "diffs": len(diffs)}))
    return 0 if result["verdict"] == "PASS" else 1


CX_VERSIONS = ("import json, os, platform, sys, numpy, uproot; print(json.dumps({'python': os.path.realpath(sys.executable), "
               "'version': platform.python_version(), 'numpy': numpy.__version__, 'uproot': uproot.__version__, "
               "'O_NOATIME': os.O_NOATIME}))")


def m_const(name, repo):
    """The committed make_config_b2's constant, read from source (the imported module's were repointed)."""
    src = Path(repo, BINDING, "make_config_b2.py").read_text()
    ns = {}
    for line in src.splitlines():
        if re.match(r"^(P|ENV_PREFIX|PYTHON|ND|CVOMNI|S8_DUMPS|CFSDIR|CX_ENV_PREFIX|CX_PYTHON) = ", line):
            exec(line.split("#", 1)[0], {}, ns)  # noqa: S102  (module-level string constants only)
    return ns[name]


def blank(obj, back):
    """obj with each local prefix mapped back (longest first) and every 64-hex string replaced by <sha>."""
    def s(x):
        for a, b in back:
            x = x.replace(a, b)
        return re.sub(r"\b[0-9a-f]{64}\b", "<sha>", x)
    if isinstance(obj, dict):
        return {s(k): blank(v, back) for k, v in obj.items()}
    if isinstance(obj, list):
        return [blank(v, back) for v in obj]
    return s(obj) if isinstance(obj, str) else obj


def flat(obj, pre=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from flat(v, f"{pre}/{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from flat(v, f"{pre}[{i}]")
    else:
        yield f"{pre} = {json.dumps(obj)}"


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
