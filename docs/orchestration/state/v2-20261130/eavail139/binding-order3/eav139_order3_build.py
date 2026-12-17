"""The order 3 job's conda-side driver (ORDER3-BINDING.md §3, steps 2-7, and the C-INPUT / C-ORIGINALS controls).

It runs inside the job, from the job's deploy clone of M (``--tree``), after the shell has re-flattened NuWro;
``cnull`` is the C-NULL control (rev 11) between the 135 and the 139 re-flattens. The stage connect STAGED the
inputs into ``<new>/staged/`` (the director, 2026-12-12). The job reads only:
* those staged copies;
* its deploy clone;
* A1 and the CVMFS GiBUU flux, in place.
It writes only under ``--new``.

    python3 -B eav139_order3_build.py verify --inputs NEW/inputs.json --new NEW --tree NEW/deploy --tag before
    python3 -B eav139_order3_build.py cnull  --inputs NEW/inputs.json --new NEW --tree NEW/deploy   (rev 11: MP-3b's C1)
    python3 -B eav139_order3_build.py build  --inputs NEW/inputs.json --new NEW --tree NEW/deploy
    python3 -B eav139_order3_build.py verify --inputs NEW/inputs.json --new NEW --tree NEW/deploy --tag after

``build`` runs the steps of ``plan()`` in order and STOPs (exit 3) on the first nonzero rc:
* the four ``gen_to_xsec5d.py`` builds;
* Tune v1;
* the phi_t copy;
* the three ``gen5d_flux_reweight.py reweight`` runs;
* the three supplements and GiBUU, in-process, with the fluxfix modules' globals pointed at the job (``redirect()``);
* the receipt.
The ``phi-t`` command is never in the plan (the director, 2026-12-04: the recorded phi_t is copied, not rebuilt).

C-ORIGINALS: every Python step runs under ``guard()``, an audit hook. It refuses to open, list, glob, copy, make or
remove any path under ``/pscratch/sd/j/josephrb`` other than the job root and A1. Paths are resolved with realpath,
so a symlink cannot point out. Subprocess steps get the same hook through ``exec`` mode. ROOT opens its files in
C++, which the hook does not see, so the tests check statically that every path the plan and ``redirect()`` hand to
ROOT lies under the job root or /cvmfs.
"""
import argparse
import hashlib
import json
import os
import runpy
import shutil
import stat
import subprocess
import sys
import time
import types
from pathlib import Path

P = "/pscratch/sd/j/josephrb"
G_REL = "MINERvA-OmniFold/3d-unfolding/genie"
S5P_REL = "s5p-20260926"
GENS = ("genie_cv", "genie_mec", "nuwro", "gibuu")
REWEIGHT = ("genie_cv", "genie_mec", "nuwro")
KEY = {"genie_cv": "genie_cv", "genie_mec": "genie_mec", "nuwro": "nuwro_cv", "gibuu": "gibuu_cv"}
GUARDED = ("open", "os.listdir", "os.scandir", "glob.glob", "shutil.copyfile", "shutil.copytree", "os.mkdir",
           "os.remove", "os.rename", "os.rmdir", "os.symlink", "os.link", "os.truncate", "os.chmod")
TWO_PATHS = ("shutil.copyfile", "shutil.copytree", "os.rename", "os.symlink", "os.link")
SPAWN = ("subprocess.Popen", "os.posix_spawn", "os.exec", "os.system")
EXIT_STOP = 3
# C-NULL (rev 11, DIR-RULING-ORDER3-R11-20261217). Job 63352965 compared the whole-file sha256 of a FRESH ROOT file with
# the frozen file's; a fresh file's bytes differ even when its trees are equal (MP-3b's own re-flatten: bfb84479 vs
# frozen 385d5ba6, runA/gen/output_sha256.txt:61). The compare is now MP-3b's control C1 (mp3b_build.py
# converter_control): these twelve branches, named from state/measurement-paper/phase1/mp3b/runA/out_r2/build_k0/
# mp3b_build.json stages/C1_converter (and the 135 macro's Branch() calls), plus nTotal. Named here, so the compare can
# never become "whatever branches exist". The FROZEN references keep their whole-file digest check.
C1_TREE = "nuwro_obs"
C1_BRANCHES = ("cc", "pt", "pz", "eavail", "W", "weight", "Enu", "Q2", "q0", "q3", "dyn", "hitnuc")
CNULL_FRESH = (("p1", "cnull/cnull_p1.root"), ("supp", "cnull/cnull_supp.root"))


class Stop(Exception):
    pass


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def under(path, root):
    rp, rr = os.path.realpath(path), os.path.realpath(root)
    return rp == rr or rp.startswith(rr.rstrip("/") + "/")


def guard(new, allow=(), prefix=P):
    """Install the C-ORIGINALS audit hook. It is permanent for this process."""
    allow = {os.path.realpath(a) for a in allow}
    pre, root = os.path.realpath(prefix), os.path.realpath(new)

    def hook(event, args):
        if event in SPAWN and args:        # a child does not inherit the hook: refuse any argv word naming an original
            words = args[1] if event != "os.system" else str(args[0]).split()
            for w in (words if isinstance(words, (list, tuple)) else [words]):
                for piece in os.fsdecode(w).replace("=", " ").split() if isinstance(w, (str, bytes)) else []:
                    q = os.path.realpath(piece) if piece.startswith("/") else None
                    if q and (q == pre or q.startswith(pre + "/")) and not (q == root or q.startswith(root + "/")) \
                            and q not in allow:
                        raise PermissionError(f"C-ORIGINALS: {event} argv names {q}, outside the job root")
            return
        if event not in GUARDED or not args:
            return
        for t in (args[:2] if event in TWO_PATHS else args[:1]):
            if isinstance(t, int) or t is None:
                continue
            try:
                p = os.path.realpath(os.fsdecode(t))
            except (TypeError, ValueError):
                continue
            if (p == pre or p.startswith(pre + "/")) and not (p == root or p.startswith(root + "/")) \
                    and p not in allow:
                raise PermissionError(f"C-ORIGINALS: {event} {p} is outside the job root")
    sys.addaudithook(hook)


def load_inputs(path):
    doc = json.loads(Path(path).read_text())
    if doc.get("schema") != "eav139-order3-inputs/2":
        raise Stop(f"{path} is not an eav139-order3-inputs/2 file")
    return doc


def at(new, x):
    """Where the job reads entry ``x``."""
    return x["at"] if x["stage"] == "in-place" else os.path.join(new, x["at"])


def entry(doc, name):
    hits = [x for x in doc["inputs"] if x["role"] == name]
    if len(hits) != 1:
        raise Stop(f"inputs.json has {len(hits)} entries with role {name!r}")
    return hits[0]


def in_place(doc):
    return [x["at"] for x in doc["inputs"] if x["stage"] == "in-place"]


def staged_g(new):
    return f"{new}/staged/{G_REL}"


def staged_s5p(new):
    return f"{new}/staged/{S5P_REL}"


def staged_tree(doc, new):
    """C-EXACT (read 1): staged/ holds exactly the manifest's staged files, each a regular single-link file, and
    nothing else (the converters glob, so an extra file would be read without a digest check)."""
    want = {at(new, x) for x in doc["inputs"] + list(doc["cnull"].values()) if x["stage"] in ("hpss", "scratch")}
    seen, odd = set(), []
    top = os.path.join(new, "staged")
    if not stat.S_ISDIR(os.lstat(top).st_mode):          # read 2: os.walk would follow a symlinked top
        raise Stop(f"{top} is not a directory")
    def walk_error(e):
        raise Stop(f"staged/ walk: {e}")
    for dp, dns, fns in os.walk(top, onerror=walk_error):
        for n in dns + fns:
            q = os.path.join(dp, n)
            st = os.lstat(q)
            if stat.S_ISDIR(st.st_mode):
                continue
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                odd.append(q)
            seen.add(q)
    return sorted(seen - want), sorted(want - seen), odd


def originals_atime(doc):
    """A detector for opens the audit hook cannot see (ROOT's C++ I/O, children): the stat-only atime of every
    original order-3 path (stat does not move atime). Recorded before and after; a moved atime is REPORTED, not a STOP
    (another lane may read a shared original meanwhile)."""
    out = {}
    for x in doc["inputs"] + list(doc["cnull"].values()):
        if x["stage"] in ("hpss", "scratch") and x.get("path"):
            try:
                out[x["path"]] = os.stat(x["path"]).st_atime_ns
            except OSError:
                out[x["path"]] = None
    return out


def verify(doc, tag, new):
    """C-INPUT: every input and both C-NULL references have their committed digest where the job reads them, and
    staged/ holds exactly those files (C-EXACT)."""
    rows, bad = [], []
    extra, missing, odd = staged_tree(doc, new)            # read 2: before any input is opened
    for x in doc["inputs"] + list(doc["cnull"].values()):
        p = at(new, x)
        if x["stage"] in ("hpss", "scratch"):          # read 3: only a file the walk itself saw as regular (a leaf
            ok = p not in missing and p not in odd      # behind a symlinked dir is "missing": the walk never enters it)
        else:
            ok = os.path.isfile(p) and not os.path.islink(p)
        got = sha256(p) if ok else None
        rows.append({"role": x["role"], "stage": x["stage"], "at": p, "want": x["sha256"], "got": got})
        if got != x["sha256"]:
            bad.append(p)
    bad += [f"extra {q}" for q in extra] + [f"missing {q}" for q in missing] \
        + [f"not a single-link regular file {q}" for q in odd]
    atimes = originals_atime(doc)
    moved = None
    prev = Path(new) / "verify-before.json"
    if tag == "after" and prev.is_file():
        before = json.loads(prev.read_text()).get("originals_atime_ns", {})
        moved = sorted(k for k, v in atimes.items() if v is not None and before.get(k) is not None and v != before[k])
    out = Path(new) / f"verify-{tag}.json"
    out.write_text(json.dumps({"tag": tag, "n": len(rows), "bad": bad, "rows": rows, "originals_atime_ns": atimes,
                               "originals_atime_moved": moved}, indent=1) + "\n")
    if moved:
        print(f"NOTE originals_atime_moved {len(moved)}: {moved[:3]} (reported; see verify-after.json)")
    if bad:
        raise Stop(f"verify {tag}: {len(bad)} file(s) off their committed digest, first {bad[0]}")
    return len(rows)


def plan(doc, new, tree):
    """The ordered steps: (name, kind, payload, outputs). Kind 'cmd' is a guarded script run (script, args);
    'copy' is (src, dst); 'call' is a supplement command run in-process after redirect()."""
    G = staged_g(new)
    gen5d, ff = f"{new}/gen5d", f"{new}/gen5d_fluxfix"
    steps = []
    for g in GENS:
        args = ["--generator", g, "--genie-dir", G, "--out", f"{gen5d}/{KEY[g]}_xsec5d.npz"]
        if g == "nuwro":
            args += ["--nuwro-flat5d-glob", f"{gen5d}/nuwro_flat5d/nuwro_flat5d_p*.root",
                     "--nuwro-raw-glob", f"{G}/work_nuwro_p*/nuwro_p*.root"]
        steps.append((f"build {g}", "cmd", (f"{tree}/3d-unfolding/genie/gen_to_xsec5d.py", args),
                      [f"{gen5d}/{KEY[g]}_xsec5d.npz"]))
    a1 = entry(doc, "A1 (Tune v1 input)")
    steps.append(("tune_v1", "cmd", (f"{tree}/nd-unfolding/s5p_mc_truth_pred.py",
                                     ["--npz", a1["at"], "--expect-npz-sha256", a1["sha256"],
                                      "--out", f"{gen5d}/mnvtune_v1_xsec5d.npz"]),
                  [f"{gen5d}/mnvtune_v1_xsec5d.npz"]))
    for name, role in (("phi_t.npz", "phi_t (recorded; copied, never rebuilt)"),
                       ("phi_t.json", "phi_t record (copied)")):
        steps.append((f"copy {name}", "copy", (at(new, entry(doc, role)), f"{ff}/{name}"), [f"{ff}/{name}"]))
    for g in REWEIGHT:
        steps.append((f"reweight {g}", "cmd",
                      (f"{tree}/3d-unfolding/genie/gen5d_flux_reweight.py",
                       ["reweight", "--generator", g, "--out-dir", ff, "--gen5d-dir", gen5d, "--gen5d-tree", tree,
                        "--genie-dir", G]),
                      [f"{ff}/{KEY[g]}_xsec5d.npz"]))
    for g in REWEIGHT:
        steps.append((f"supplement {g}", "call", ("supplement", g), [f"{ff}/{KEY[g]}_xsec5d_full.npz"]))
    steps.append(("gibuu", "call", ("gibuu", None), [f"{ff}/gibuu_cv_xsec5d_fluxfix.npz"]))
    return steps


def redirect(gfr, sup, doc, new, tree):
    """Point the unchanged fluxfix modules at the job: outputs under NEW, every input read from its staged copy."""
    S = staged_s5p(new)
    gfr.S5P, gfr.REPO = S, f"{new}/staged/MINERvA-OmniFold"
    gfr.DEFAULTS.update(out_dir=f"{new}/gen5d_fluxfix", gen5d_dir=f"{new}/gen5d", gen5d_tree=tree,
                        genie_dir=staged_g(new), gibuu_jobcard=at(new, entry(doc, "GiBUU jobcard")),
                        baseline_flux=f"{new}/unused/baseline_flux", mat_lib=f"{new}/unused/mat_lib")
    if gfr.DEFAULTS["gibuu_flux"] != entry(doc, "GiBUU flux (CVMFS)")["at"]:
        raise Stop(f"gfr.DEFAULTS gibuu_flux {gfr.DEFAULTS['gibuu_flux']} is not the recorded CVMFS flux")
    supp = f"{S}/gen5d_fluxfix/supp"
    sup.S5P, sup.OUT, sup.SUPP = S, f"{new}/gen5d_fluxfix", supp
    sup.FLUX_SUPP = f"{supp}/flux_phi_t_50_100.root"
    sup.GRAPHS_50, sup.GRAPHS_100 = f"{supp}/xsec_graphs_regen_e50.root", f"{supp}/xsec_graphs_regen_e100.root"
    sup.SUPP_FILES = {"genie_cv": f"{supp}/genie_cv/genie_supp_cv.gst.root",
                      "genie_mec": f"{supp}/genie_mec/genie_supp_mec.gst.root",
                      "nuwro": f"{new}/gen5d_fluxfix/supp/nuwro/nuwro_supp_flat5d.root"}
    staged = {at(new, x) for x in doc["inputs"]}
    for k in ("FLUX_SUPP", "GRAPHS_50", "GRAPHS_100"):
        if getattr(sup, k) not in staged:
            raise Stop(f"sup.{k} = {getattr(sup, k)} is not a staged input")
    for g in ("genie_cv", "genie_mec"):
        if sup.SUPP_FILES[g] not in staged:
            raise Stop(f"sup.SUPP_FILES[{g}] is not a staged input")
    for p in module_paths(gfr, sup):
        if not (under(p, new) or p.startswith("/cvmfs/")):
            raise Stop(f"a redirected module path {p} is outside the job root and /cvmfs")


def module_paths(gfr, sup):
    """Every path-valued global the fluxfix modules read at call time."""
    out = [v for v in gfr.DEFAULTS.values() if isinstance(v, str)] + [gfr.S5P, gfr.REPO]
    out += [sup.S5P, sup.OUT, sup.SUPP, sup.FLUX_SUPP, sup.GRAPHS_50, sup.GRAPHS_100, *sup.SUPP_FILES.values()]
    return out


def load_modules(tree):
    sys.path.insert(0, f"{tree}/3d-unfolding/genie")
    import gen5d_flux_reweight as gfr      # noqa: E402
    import gen5d_flux_supplement as sup    # noqa: E402
    return gfr, sup


def exec_guarded(new, allow, script, args):
    """``exec`` mode: run one script as __main__ under guard(). Returns its exit status."""
    guard(new, allow)
    sys.argv = [script, *args]
    sys.path.insert(0, os.path.dirname(script))
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    return 0


def guarded_runner(new, allow):
    def run(script, args):
        argv = [sys.executable, "-B", os.path.abspath(__file__), "exec", "--new", new]
        for a in allow:
            argv += ["--allow", a]
        return subprocess.run(argv + ["--", script, *args], cwd=new).returncode
    return run


def build(doc, new, tree, log=print, runner=None, install_guard=True):
    if install_guard:
        guard(new, in_place(doc))
    runner = runner or guarded_runner(new, in_place(doc))
    for name, kind, payload, outs in plan(doc, new, tree):
        for o in outs:
            if not under(o, new):
                raise Stop(f"{name}: output {o} is not under {new}")
            if os.path.exists(o):
                raise Stop(f"{name}: {o} exists; refusing to overwrite")
        log(f"STEP {name} start")
        if kind == "cmd":
            rc = runner(*payload)
        elif kind == "copy":
            src, dst = payload
            Path(dst).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            rc = 0 if sha256(src) == sha256(dst) else 1
        else:
            gfr, sup = load_modules(tree)
            redirect(gfr, sup, doc, new, tree)
            cmd, g = payload
            ns = types.SimpleNamespace(generator=g, parity_n=20000)
            try:
                (sup.cmd_supplement if cmd == "supplement" else sup.cmd_gibuu)(ns)
                rc = 0
            except SystemExit as e:
                rc = e.code if isinstance(e.code, int) else 1
        missing = [o for o in outs if not os.path.isfile(o)]
        log(f"STEP {name} rc={rc} missing={missing}")
        if rc != 0 or missing:
            raise Stop(f"{name}: rc={rc}, missing outputs {missing}")
    products = sorted(str(p) for d in ("gen5d", "gen5d_fluxfix") for p in Path(new, d).rglob("*.npz") if p.is_file())
    rec = {"schema": "eav139-order3-receipt/2", "tree": tree,
           "products": [{"path": p, "sha256": sha256(p), "bytes": os.path.getsize(p)} for p in products]}
    Path(new, "order3-receipt.json").write_text(json.dumps(rec, indent=1) + "\n")
    return rec


READ_ERRORS = (OSError, RuntimeError, ReferenceError, KeyError, TypeError, AttributeError, ValueError, IndexError)


def c1_read(ROOT, np, path):
    """One flat file: its nuwro_obs branch names, the twelve C1 branches as arrays, and nTotal. Every read failure is a
    Stop naming the path (read 1 of rev 11: PyROOT raises OSError on a failed open, AsNumpy raises on a missing
    column)."""
    try:
        f = ROOT.TFile.Open(path)
    except READ_ERRORS as e:
        raise Stop(f"ROOT cannot open {path}: {e}")
    if not f or f.IsZombie():
        raise Stop(f"ROOT cannot open {path}")
    try:
        t, nt = f.Get(C1_TREE), f.Get("nTotal")
        names = sorted(str(b.GetName()) for b in t.GetListOfBranches()) if t else None
        ntotal = float(nt.GetVal()) if nt else None
    except READ_ERRORS as e:
        raise Stop(f"cannot read {path}: {e}")
    finally:
        f.Close()
    if names is None:
        raise Stop(f"{path} has no {C1_TREE} tree")
    if ntotal is None:
        raise Stop(f"{path} has no nTotal")
    missing = [b for b in C1_BRANCHES if b not in names]
    if missing:
        raise Stop(f"{path} lacks the C1 branch(es) {missing}")
    try:
        d = ROOT.RDataFrame(C1_TREE, path).AsNumpy(list(C1_BRANCHES))
        arrays = {k: np.asarray(d[k]) for k in C1_BRANCHES}
    except READ_ERRORS as e:
        raise Stop(f"cannot read the C1 branches of {path}: {e}")
    return names, arrays, ntotal


def c1_compare(np, fresh, frozen):
    """C1 on two c1_read() results, as converter_control: every one of the twelve branches equal in dtype, shape and
    values (np.array_equal, equal_nan), and nTotal equal; plus at least one entry. Branches beyond the twelve are
    RECORDED, never gated (read 1 of rev 11: C1 proved the twelve, not the frozen files' whole schema)."""
    (fn, fa, ft), (zn, za, zt) = fresh, frozen
    eq = {k: bool(fa[k].dtype == za[k].dtype and fa[k].shape == za[k].shape
                  and np.array_equal(fa[k], za[k], equal_nan=True)) for k in C1_BRANCHES}
    n, nz = int(fa["cc"].size), int(za["cc"].size)
    res = {"branches_extra_fresh": sorted(set(fn) - set(C1_BRANCHES)),
           "branches_extra_frozen": sorted(set(zn) - set(C1_BRANCHES)), "n_entries": n, "n_entries_frozen": nz,
           "nTotal": ft, "nTotal_frozen": zt, "nTotal_equal": ft == zt, "branches_bitwise_equal": eq}
    res["pass"] = bool(n > 0 and n == nz and ft == zt and all(eq.values()))
    return res


def cnull(doc, new, ROOT=None, np=None):
    """The C-NULL control: each frozen reference at its inputs.json digest (whole file), then C1 between the job's
    fresh 135 re-flatten and that reference. Writes cnull/cnull.json (never over one); STOPs on any failure."""
    out = os.path.join(new, "cnull", "cnull.json")
    if os.path.lexists(out):                      # before ROOT opens anything
        raise Stop(f"{out} exists; refusing to overwrite")
    if np is None:
        import numpy as np
    if ROOT is None:
        try:
            import ROOT
            ROOT.gROOT.SetBatch(True)
        except (ImportError, OSError, RuntimeError, AttributeError) as e:
            raise Stop(f"C-NULL: PyROOT is not usable in this environment: {e!r}")
    rec = {"schema": "eav139-order3-cnull/1", "rule": "MP-3b C1 (mp3b_build.py converter_control)", "tree": C1_TREE,
           "branches": list(C1_BRANCHES), "files": {}}
    for k, rel in CNULL_FRESH:
        ref = doc["cnull"][k]
        frozen, mine = at(new, ref), os.path.join(new, rel)
        got = sha256(frozen)
        if got != ref["sha256"]:
            raise Stop(f"C-NULL FAIL {k}: the frozen reference {frozen} is {got}, not {ref['sha256']}")
        if not os.path.isfile(mine) or os.path.islink(mine):
            raise Stop(f"C-NULL FAIL {k}: no fresh {mine}")
        try:
            pair = c1_read(ROOT, np, mine), c1_read(ROOT, np, frozen)
        except Stop as e:
            raise Stop(f"C-NULL FAIL {k}: {e}")
        r = c1_compare(np, *pair)
        r.update({"fresh": mine, "fresh_sha256": sha256(mine), "frozen": frozen, "frozen_sha256": got})
        rec["files"][k] = r
    rec["pass"] = all(r["pass"] for r in rec["files"].values())
    try:
        fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        raise Stop(f"{out} exists; refusing to overwrite (O_EXCL)")
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(rec, indent=1) + "\n")
    for k, r in rec["files"].items():
        if not r["pass"]:
            off = [b for b, ok in r["branches_bitwise_equal"].items() if not ok]
            raise Stop(f"C-NULL FAIL {k}: branches differ {off}, entries {r['n_entries']} vs {r['n_entries_frozen']}, "
                       f"nTotal {r['nTotal']} vs {r['nTotal_frozen']} (cnull/cnull.json)")
    return rec


def check_new(new):
    rest = new[len(f"{P}/"):]
    return new.startswith(f"{P}/eav139-order3-") and "/" not in rest and os.path.isdir(new)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["exec"]:
        if "--" not in argv:
            print("[STOP] exec needs -- before the script")
            return EXIT_STOP
        i = argv.index("--")
        ap = argparse.ArgumentParser(prog="exec")
        ap.add_argument("--new", required=True)
        ap.add_argument("--allow", action="append", default=[])
        a = ap.parse_args(argv[1:i])
        if not check_new(a.new) or len(argv) < i + 2:
            print(f"[STOP] exec needs an existing {P}/eav139-order3-<date> --new and a script")
            return EXIT_STOP
        return exec_guarded(a.new, a.allow, argv[i + 1], argv[i + 2:])
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["verify", "cnull", "build"])
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--tree", required=True)
    ap.add_argument("--tag", choices=["before", "after"])
    a = ap.parse_args(argv)
    if not check_new(a.new):
        print(f"[STOP] --new must be an existing {P}/eav139-order3-<date> dir")
        return EXIT_STOP
    try:
        doc = load_inputs(a.inputs)
        if a.mode == "verify":
            if not a.tag:
                raise Stop("verify needs --tag")
            guard(a.new, in_place(doc))
            print(f"VERIFY {a.tag} OK n={verify(doc, a.tag, a.new)}")
        elif a.mode == "cnull":
            guard(a.new, in_place(doc))
            cnull(doc, a.new)
            c = doc["cnull"]
            print(f"C-NULL PASS p1 {c['p1']['sha256']} supp {c['supp']['sha256']} "
                  f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}")
        else:
            rec = build(doc, a.new, a.tree)
            print(f"BUILD OK products={len(rec['products'])}")
    except Stop as e:
        print(f"[STOP] {e}")
        return EXIT_STOP
    return 0


if __name__ == "__main__":
    sys.exit(main())
