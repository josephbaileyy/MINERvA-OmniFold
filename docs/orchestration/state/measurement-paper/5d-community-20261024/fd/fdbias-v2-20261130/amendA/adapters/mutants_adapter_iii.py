"""Mutants for adapter (iii) and its hooks in the core (package v2.3). Each copies fdbias_core.py and the three adapters
outside the repository, mutates one file, runs test_adapter_iii.py on the copies (FDBIAS_ADAPTERS_DIR, FDBIAS_TRUTHS_REPO,
FDBIAS_TEST_COPY_DIR), and is KILLED only if its named target test (Class.method) FAILS: an assertion failure, never an
ERROR. A BASELINE comes first: the unmutated copies, run exactly as the mutants are, must pass every test, or nothing is
credited (exit 2). Exact-count anchors; exit 0 only if every mutant is killed. Needs a clean tree."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                      check=True).stdout.strip()
FILES = ("fdbias_core.py", "adapter_i.py", "adapter_ii.py", "adapter_iii.py")
C, I, II, III = FILES
MUTANTS = [
    # adapter (iii)
    ("iii-model-ratio-nd", III, "Route.test_model_for", "    return MODEL, 1.0\n", '    return "ratio_nd", 1.0\n'),
    ("iii-model-for-any-schema", III, "Route.test_model_for_refuses_other_schema",
     "    if ratio.get(\"schema\") not in SCHEMAS:\n        raise fdbias_core.Refusal(f\"adapter (iii): schema {ratio.get('schema')} is not {SCHEMAS}\")\n",
     ""),
    ("iii-amplitude-unchecked", III, "Guards.test_amplitude_refused", "    if amplitude != 1.0:\n", "    if False:\n"),
    ("iii-schema-unchecked", III, "Guards.test_schema_refused",
     '    if ratio is None or ratio.get("schema") not in SCHEMAS:\n', "    if False:\n"),
    ("iii-axes-unchecked", III, "Guards.test_axes_refused",
     '    if tuple(ratio.get("axes", ())) != pvl_lib.RUNGS["L-5D-PV"][1]:\n', "    if False:\n"),
    ("iii-edges-unchecked", III, "Guards.test_edges_refused",
     "    if len(edges) != len(names) or not all(np.array_equal(", "    if False and all(np.array_equal("),
    ("iii-edges-count-unchecked", III, "Guards.test_edges_count_refused",
     "    if len(edges) != len(names) or not all(np.array_equal(", "    if not all(np.array_equal("),
    ("iii-bridge-semantics", III, "Weight.test_weight_is_row_weight",
     '    return pvl_lib.row_weight(inputs["MCgen"], names, ratio, inputs["pass_truth"])\n',
     '    w = pvl_lib.row_weight(inputs["MCgen"], names, ratio, inputs["pass_truth"])\n    return w * (w.size / w.sum())\n'),
    ("iii-swallows-names", III, "Unchanged.test_dispatch_passes_other_names_through", "        if name == MODEL:\n",
     "        if True:\n"),
    ("iii-intercepts-eavail", III, "Unchanged.test_other_truths_weights_unchanged", "        if name == MODEL:\n",
     '        if name in (MODEL, "eavail_shape"):\n'),
    ("iii-install-twice-ok", III, "Scope.test_install_twice_refused",
     '    if getattr(original, "_pvl_truth", False):\n', "    if False:\n"),
    ("iii-no-marker", III, "Weight.test_install_adds_the_dispatch", "    dispatch._pvl_truth = True\n", ""),
    ("iii-no-install", III, "Weight.test_install_adds_the_dispatch", "    s5n.truth_weight = dispatch\n", "    pass\n"),
    # the core's hooks for adapter (iii)
    ("core-closure-pin-gone", C, "Route.test_open_bound_loads_the_placed_file_by_pin",
     '    if truth == "closure_nuwro":       # package v2.3: its ratio is committed (manifest v2.3) and read by adapter III\n'
     '        return regrade.RATIO["closure_nuwro"]\n', ""),
    ("core-closure-pin-wrong", C, "Route.test_other_pins_unchanged", '        return regrade.RATIO["closure_nuwro"]\n',
     '        return regrade.RATIO["floor"]\n'),
    ("core-pvl-module-unchecked", C, "Scope.test_pvl_lib_must_be_the_loaded_module",
     '        if iii.pvl_lib is not sys.modules.get("pvl_lib"):\n', "        if False:\n"),
    ("core-pvl-preinstalled-ok", C, "Scope.test_preinstalled_pvl_refused",
     '    if getattr(s5n_pseudo.truth_weight, "_pvl_truth", False):      # nor adapter III\'s\n', "    if False:\n"),
    ("core-iii-not-wrapped", C, "Scope.test_wrapper_refuses_unbound_ratio_under_iii",
     '        if any(a.NAME in ("II", "III") for a in adapters):', '        if any(a.NAME == "II" for a in adapters):'),
    ("core-pvl-marker-not-copied", C, "Weight.test_install_adds_the_dispatch",
     '            truth_weight._pvl_truth = getattr(installed, "_pvl_truth", False)\n', ""),
    ("core-adapter-pins-skipped", C, "Scope.test_pvl_lib_pin_refused",
     '        pins.update(KNOWN_ADAPTERS[a.NAME]["pins"])\n', ""),
    ("core-adapter-file-pin-skipped", C, "Scope.test_adapter_iii_file_pin_refused",
     '        pins[KNOWN_ADAPTERS[a.NAME]["file"]] = KNOWN_ADAPTERS[a.NAME]["sha256"]\n', ""),
    ("core-iii-schema-widened", C, "Route.test_open_bound_loads_the_placed_file_by_pin",
     '            "truths": ("closure_nuwro",), "schemas": ("pvl-ratio/1",),\n',
     '            "truths": ("closure_nuwro",), "schemas": ("pvl-ratio/1", "s5e-shape-ratio/1"),\n'),
]
# v2.3 round 2 (read v23-1, findings 11 and 12; the director's rulings of 2026-12-04): every run goes through
# ../unittest_json_shim.py with a real deadline, and its verdict comes from ../mutant_verdicts.py: the parent's exact JSON
# result, never stderr text; an ERROR of the target is INVALID; infrastructure checks on both streams, baseline included.
sys.path.insert(0, str(HERE.parent))
import mutant_verdicts as mv  # noqa: E402

TEST = "test_adapter_iii.py"
TIMEOUT = 600   # s. The measured baseline wall 15.819 s (receipts-v2.3-faeee6de/adapters/harness-iii-v2.3.txt) x3 = 47.5 s, below the 600 s floor.


def invalid_line(name, r, low):
    tail = (r.stderr.strip() or r.stdout.strip()).splitlines()[-1:]
    return f"MUTANT {name}: INVALID (an infrastructure error, an incomplete or abnormal run, or an ERROR of the target; rc {r.returncode}; least free {low}; {tail})"


def env_for(d: Path) -> dict:
    return {**os.environ, "FDBIAS_ADAPTERS_DIR": str(d), "FDBIAS_TRUTHS_REPO": REPO,
            "FDBIAS_TEST_COPY_DIR": str(d.resolve()), "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}


def run(d: Path):
    """(CompletedProcess, the shim's JSON result or None) for the copies in d."""
    return mv.run_suite(HERE / TEST, d / "result.json", env_for(d), TIMEOUT)


def campaign(mutants, src: dict, td: Path, n_base: int, runner=run, out=print, watch=None) -> int:
    """Run each mutant; stop at the first INVALID. Exit code: 0 every mutant killed, 1 a survivor or anchor error,
    3 stopped INVALID (nothing after it is run or credited)."""
    surv = err = 0
    for name, f, target, old, new in mutants:
        if src[f].count(old) != 1:
            out(f"MUTANT {name}: ERROR (anchor count {src[f].count(old)} in {f})"); err += 1; continue
        low = None
        try:
            d = td / name
            d.mkdir()
            for g in FILES:
                (d / g).write_text(src[g].replace(old, new) if g == f else src[g])
            (r, res), low = (watch or mv.watched)(runner, d, paths=(str(td), str(HERE)))
            verdict, failed = mv.classify(r, res, n_base, target, low)
            shutil.rmtree(d)
        except (OSError, subprocess.TimeoutExpired) as e:
            verdict, failed, r = "INVALID", [], subprocess.CompletedProcess([], -1, "", f"{type(e).__name__}: {e}")
        if verdict == "INVALID":
            out(invalid_line(name, r, low))
            out(f"CAMPAIGN STOPPED at {name}: INVALID; nothing after it is run or credited")
            return 3
        if verdict == "KILLED":
            out(f"MUTANT {name}: KILLED by {target} ({len(failed) - 1} other failing tests)")
        else:
            out(f"MUTANT {name}: SURVIVED (target {target}; failing: {sorted(set(failed))})"); surv += 1
    out(f"MUTANTS {len(mutants)}; not killed by their target: {surv}; anchor errors: {err}")
    return 1 if surv or err else 0


def main() -> int:
    src = {f: (HERE / f).read_text() for f in FILES}
    with tempfile.TemporaryDirectory() as td:
        ok, free = mv.start_ok((td, str(HERE)))
        if not ok:
            print(f"START GATE: {free[0]} bytes and {free[1]} inodes free, below {mv.START_GATE} / {mv.INODE_FLOOR}; refusing")
            print("RC=2")
            return 2
        base_dir = Path(td) / "baseline"
        base_dir.mkdir()
        for g in FILES:
            (base_dir / g).write_text(src[g])
        try:
            (base, res), low = mv.watched(run, base_dir, paths=(td, str(HERE)))
        except (OSError, subprocess.TimeoutExpired) as e:
            print(f"BASELINE: INVALID ({type(e).__name__}: {e})")
            print("RC=2")
            return 2
        if not mv.baseline_ok(base, res, low):
            print(f"BASELINE: FAILED (rc {base.returncode}; result {res}; least free {low}); {base.stderr.strip().splitlines()[-3:]}")
            print("RC=2")
            return 2
        print(f"BASELINE: {res['testsRun']} tests, all OK; least free {low[0]} bytes and {low[1]} inodes (f_favail)")
        shutil.rmtree(base_dir)
        return campaign(MUTANTS, src, Path(td), res["testsRun"])


if __name__ == "__main__":
    sys.exit(main())
