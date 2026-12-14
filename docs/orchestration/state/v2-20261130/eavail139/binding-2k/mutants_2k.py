#!/usr/bin/env python3
"""Mutants of step 2k's stage-2 package: one per refusal and fail-closed gate of the NEW blocks of the derived prep
connect (make_connect_2k.py) and of the derivations (make_connect_2k.py, make_prep139.py E6). The scoring is binding 3's
(named-target), as order 3's mutants_order3.py.

Each run makes ONE `git clone --shared` of this checkout's HEAD into a temporary directory, sparse to the paths the
tests read (the source tree is never written; a test that needs a missing file fails the control). Each mutant is
applied to that clone's copy of its file (the connect harness generates its connect from that file, so a mutated block
reaches the connect under test), the named test's CLASS runs there through a unittest result class that records every
test's outcome, and the file is restored. A mutant counts as killed only if:
- its anchor occurs exactly once in its target file (and the mutated .py file compiles);
- its NAMED test reports FAIL (an assertion), not merely some test;
- no test reports ERROR and no line starts with a broken-class name.
The BASELINE (the unmutated clone) must pass every test of each test file first; the one allowed SKIP is the
committed-connect check while config-139.json is not committed.

    mutants_2k.py [--names A,B] OUT.json        (a fleet host: the connect harness's own terms; under an ops slot)
exit 0 only if every baseline passes and every selected mutant is killed.
"""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
K = "docs/orchestration/state/v2-20261130/eavail139/binding-2k"
E = "docs/orchestration/state/v2-20261130/eavail139"
SPARSE = [f"{E}/", "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/",
          "nd-unfolding/pv-ladder/", "nd-unfolding/mnv_guarded_run.py", "nd-unfolding/s5e_deform.py",
          "nd-unfolding/xsec_nd.py", "3d-unfolding/genie/", "3d-unfolding/unfold_3d_omnifold_unbinned.py",
          "2d-unfolding/pv2d/ratios/projections.json", "docs/orchestration/state/s5c/contract.json",
          "docs/orchestration/state/2d-closeout/preservation-20261014/outputs/showquota_hpss.txt",
          "docs/orchestration/fleet-power/", "docs/orchestration/fleet-hosts.txt"]
BROKEN = re.compile(r"^(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b",
                    re.M)
TARGETS = {"connect": ("make_connect_2k.py", "test_connect_2k.py"),
           "prep": ("make_prep139.py", "test_binding_2k.py"),
           "prep_sh": ("sbatch_pvl_prep139.sh", "test_binding_2k.py")}
ALLOWED_SKIPS = {"test_committed_connect_is_the_derivation"}     # until config-139.json is committed
WRAPPER = r"""
import json, sys, unittest
sys.path.insert(0, ".")
t = __import__(sys.argv[1])
res = {}
class R(unittest.TextTestResult):
    def addSuccess(self, x): super().addSuccess(x); res[x._testMethodName] = "ok"
    def addFailure(self, x, e): super().addFailure(x, e); res[x._testMethodName] = "FAIL"
    def addError(self, x, e): super().addError(x, e); res[getattr(x, "_testMethodName", str(x))] = "ERROR"
    def addSkip(self, x, r): super().addSkip(x, r); res[x._testMethodName] = "SKIP"
    def addSubTest(self, x, sub, e):
        super().addSubTest(x, sub, e)
        if e is not None:
            res[x._testMethodName] = "FAIL" if issubclass(e[0], x.failureException) else "ERROR"
L = unittest.defaultTestLoader
suite = L.loadTestsFromName(sys.argv[2], t) if sys.argv[2] else L.loadTestsFromModule(t)
r = unittest.TextTestRunner(resultclass=R, verbosity=0).run(suite)
json.dump(res, open(sys.argv[3], "w"))
sys.exit(0 if r.wasSuccessful() else 1)
"""

# (target, name, old, new, named test). Each `old` occurs exactly once in the target file.
M = [
    # --- deploy: a NEW root only, made under umask 077 without -p
    ("connect", "ROOT_EXISTS_OK", "test ! -e $ROOT && test ! -L $ROOT || exit 9; mkdir $ROOT;", "mkdir -p $ROOT;",
     "test_deploy_requires_a_new_root"),
    ("connect", "UMASK_OFF", "set -eC; umask 077; P=", "set -eC; P=", "test_deploy_requires_a_new_root"),
    # --- paths: the canonical and purge lists are what pvl_ratios.py reads plus the env script
    ("connect", "NO_VERTICES", 'ps |= {v["path"] for v in d["vertices"].values()}\n', "",
     "test_canonical_and_purge_lists_are_the_inputs_read"),
    ("connect", "NO_ENVSH", 'ps = {"/pscratch/sd/j/josephrb", sys.argv[2], r["npz"]["path"]',
     'ps = {"/pscratch/sd/j/josephrb", r["npz"]["path"]', "test_canonical_and_purge_lists_are_the_inputs_read"),
    ("connect", "NO_CV", 'r["nc"]["e"]["path"], d["reference"]["path"]}', 'd["reference"]["path"]}',
     "test_canonical_and_purge_lists_are_the_inputs_read"),
    ("connect", "PURGE_LISTS_ROOTDIR", '[ "$p" = /pscratch/sd/j/josephrb ] || REUSED=', 'REUSED=',
     "test_canonical_and_purge_lists_are_the_inputs_read"),
    # --- test-only reads the committed launcher
    ("connect", "TEST_ONLY_NO_STDIN", '\\"sbatch --test-only $SBOPTS\\"" < "$R/$SBT"',
     '\\"sbatch --test-only $SBOPTS\\"" < /dev/null', "test_good_submit"),
    # --- remote sha of every pinned file
    ("connect", "REMOTE_SHA_ALWAYS_OK", 'sys.exit(0 if got == want else "remote digests differ',
     'sys.exit(0 if True else "remote digests differ', "test_remote_digest_mismatch"),
    # --- CPU gate reads the launcher's nodes
    ("connect", "CPU_NODES_ZERO", 'nodes = [l.split("=", 1)[1] for l in sb', 'nodes = ["0" for l in sb',
     "test_cpu_gate_reads_the_launcher_nodes"),
    # --- the job's argv and flags
    ("connect", "SUBMIT_NO_OUT", "$ROOT/deploy/$SBT $ROOT/deploy $M $ROOT/out", "$ROOT/deploy/$SBT $ROOT/deploy $M",
     "test_good_submit"),
    ("connect", "QOS_REGULAR", 'SBOPTS="--qos=debug', 'SBOPTS="--qos=regular', "test_good_submit"),
    ("connect", "TIME_30", "LIMIT, LIMIT_S = \"00:20:00\", \"1200\"", "LIMIT, LIMIT_S = \"00:30:00\", \"1200\"",
     "test_good_submit"),
    # --- fetch: tar and extract
    ("connect", "TAR_FROM_ROOT", "      cd $ROOT/out || exit 1;", "      cd $ROOT || exit 1;", "test_good_fetch"),
    ("connect", "EXTRACT_ANY_SUFFIX", " or not n.endswith(DIRS[n.split(\"/\")[0]])", "", "test_tar_members_refused"),
    # --- fetch: the evidence
    ("connect", "EV_NO_CONFIG_LINE", 'if not one(r"\\[pvl\\] config-139 sha256 %s"', 'if False and one(r"\\[pvl\\] config-139 sha256 %s"',
     "test_prep_lines"),
    ("connect", "EV_NO_RC_LINE", 'if not one(r"\\[pvl\\] prep rc=0 end=" + U):', 'if False:', "test_prep_lines"),
    ("connect", "EV_NO_FAILED_LINE", 'if any(l.startswith("[pvl] refusing")', 'if False and any(l.startswith("[pvl] refusing")',
     "test_prep_lines"),
    ("connect", "EV_ANY_FILE_SET", 'if got_files != {"ratios/%s/%s" % (rung, f) for f in want}:', "if False:",
     "test_a_cells_file_is_refused"),
    ("connect", "EV_LISTED_NOT_CHECKED", "    if listed.get(f) != digest[f]:", "    if False:", "test_listed_sha_must_match"),
    ("connect", "EV_INPUTS_NOT_CHECKED", ' or R.get("rung") != rung or R.get("inputs") != wi:', ' or R.get("rung") != rung:',
     "test_ratios_inputs_must_be_the_config_pins"),
    ("connect", "EV_VERTEX_SOURCE_NOT_CHECKED", ' or r.get("source") != wi[n] \\', " \\",
     "test_ratios_inputs_must_be_the_config_pins"),
    # --- the derivation
    ("connect", "DERIVE_DROPS_A_KEPT_LINE", "        k = j + 1\n", "        k = j + 2\n", "test_kept_lines_byte_for_byte_in_order"),
    ("connect", "DERIVE_ANCHOR_AT_LEAST_ONCE", "        if len(hits) != 1:", "        if len(hits) < 1:",
     "test_an_anchor_that_is_not_once_refuses"),
    ("connect", "PARENT_PIN_OFF", "    if got != PARENT_SHA256:\n        raise Stop(f\"{PARENT} is {got}",
     "    if False:\n        raise Stop(f\"{PARENT} is {got}", "test_parent_drift_refuses"),
    ("connect", "PIN_DROPS_XSEC_ND", '             "nd-unfolding/xsec_nd.py"]', "             ]",
     "test_pinned_files_cover_the_job_imports"),
    ("connect", "NEED_NO_OUTPUT_MARGIN", "OUT_BYTES = 64 * 2 ** 20", "OUT_BYTES = 0", "test_need_bytes_from_the_deploy_receipt"),
    # --- E6: ratios only
    ("prep", "E6_OFF_IN_THE_DERIVATION", '"    for step in ratios; do   # ratios only',
     '"    for step in cells ratios; do   # ratios only', "test_committed_launcher_is_the_derivation"),
    ("prep_sh", "E6_OFF_IN_THE_LAUNCHER", "    for step in ratios; do", "    for step in cells ratios; do", "test_ratios_only"),
]
# Not mutants, by design (equivalent): the extract's top-level refusal (`"/" not in n`) is subsumed by its DIRS check
# (a top-level name's first component is never prep/inventory/logs); and the evidence's plain-name check is subsumed by the exact-set check (the set's names come
# from config-139.json's vertices, which the generator requires to be plain), so dropping it changes no outcome.


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(cdir, test, res, only=None):
    if res.exists():
        res.unlink()
    argv = [sys.executable, "-I", "-B", "-c", WRAPPER, test[:-3], only or "", str(res)]
    p = subprocess.run(argv, cwd=cdir, capture_output=True, text=True)
    out = p.stdout + p.stderr
    try:
        r = json.loads(res.read_text())
    except (OSError, ValueError):
        r = {}
    return p.returncode, out, r


def class_of(test_file_text, name):
    cls = None
    for line in test_file_text.splitlines():
        m = re.match(r"class (\w+)\(", line)
        if m:
            cls = m.group(1)
        if re.match(rf"    def {name}\(", line):
            return cls
    return None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    names = None
    if argv[:1] == ["--names"]:
        names = argv[1].split(",")
        argv = argv[2:]
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[-2], file=sys.stderr)
        return 2
    out = Path(argv[0])
    if out.exists() or out.is_symlink():
        print(f"refusing to overwrite {out}", file=sys.stderr)
        return 2
    top = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                              check=True).stdout.strip())
    head = subprocess.run(["git", "-C", str(top), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    mutants = [m for m in M if names is None or m[1] in names]
    if names is not None and sorted(m[1] for m in mutants) != sorted(names):
        print(f"unknown mutant names: {sorted(set(names) - {m[1] for m in mutants})}", file=sys.stderr)
        return 2
    if len({m[1] for m in M}) != len(M):
        print("duplicate mutant names", file=sys.stderr)
        return 2
    rec = {"schema": "eav139-2k-mutation/1", "head": head, "names": names, "harness_sha256": sha(Path(__file__)),
           "files": {f: sha(HERE / f) for t in TARGETS.values() for f in t}, "baseline": {}, "mutants": []}
    with tempfile.TemporaryDirectory(prefix="k2-mut-") as td:
        clone = Path(td) / "clone"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(top), str(clone)], check=True)
        subprocess.run(["git", "-C", str(clone), "sparse-checkout", "set", "--no-cone", *SPARSE], check=True)
        subprocess.run(["git", "-C", str(clone), "checkout", "-q", "--detach", head], check=True)
        cdir = clone / K
        RES = Path(td) / "results.json"
        baseline, ok = {}, True
        for test in sorted({t[1] for t in TARGETS.values()}):
            rc, output, res = run(cdir, test, RES)
            baseline[test] = res
            skipped_ok = sorted(k for k, v in res.items() if v == "SKIP" and k in ALLOWED_SKIPS)
            not_ok = sorted(k for k, v in res.items() if v != "ok" and k not in skipped_ok)
            rec["baseline"][test] = {"rc": rc, "tests": len(res), "not_ok": not_ok, "skipped_allowed": skipped_ok,
                                     "tail": output.splitlines()[-3:]}
            print(f"baseline {test}: rc={rc} tests={len(res)} not_ok={not_ok}", flush=True)
            if rc != 0 or not res or not_ok:
                ok = False
        if not ok:
            out.write_text(json.dumps(rec, indent=1) + "\n")
            print("a baseline failed", file=sys.stderr)
            return 3
        killed = 0
        for t, name, old, new, target in mutants:
            src, test = TARGETS[t]
            text = (cdir / src).read_text()
            n = text.count(old)
            cls = class_of((cdir / test).read_text(), target)
            v = why = None
            if n != 1:
                v, why = "INVALID", f"anchor occurs {n} times"
            elif target not in baseline[test] or cls is None:
                v, why = "INVALID", f"no test named {target}"
            mt = text.replace(old, new, 1)
            if v is None and src.endswith(".py"):
                try:
                    compile(mt, src, "exec")
                except SyntaxError as e:
                    v, why = "INVALID", f"does not compile: {e}"
            if v is None:
                (cdir / src).write_text(mt)
                try:
                    rc, output, res = run(cdir, test, RES, only=cls)
                finally:
                    (cdir / src).write_text(text)
                b = BROKEN.search(output)
                fails = sorted(k for k, x in res.items() if x == "FAIL")
                errors = sorted(k for k, x in res.items() if x == "ERROR")
                if rc == 0:
                    v, why = "SURVIVED", "every test passed"
                elif b:
                    v, why = "INVALID", f"the output names {b.group(0)}"
                elif errors:
                    v, why = "INVALID", f"ERROR in {errors[:3]}"
                elif res.get(target) == "FAIL":
                    v, why = "killed", f"{target} FAIL" + (f" (+{len(fails) - 1} more)" if len(fails) > 1 else "")
                else:
                    v, why = "INVALID", f"{target} is {res.get(target)!r}, not FAIL"
            killed += v == "killed"
            rec["mutants"].append({"target": t, "name": name, "test": target, "verdict": v, "why": why})
            print(f"{t}:{name}: {v} ({why})", flush=True)
        st = subprocess.run(["git", "-C", str(clone), "status", "--porcelain"], capture_output=True, text=True).stdout
        rec["clone_clean_after"] = st == ""
    rec["summary"] = {"mutants": len(mutants), "killed": killed}
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"mutants: {killed}/{len(mutants)} killed; clone clean after: {rec['clone_clean_after']}")
    return 0 if killed == len(mutants) and rec["clone_clean_after"] else 1


if __name__ == "__main__":
    sys.exit(main())
