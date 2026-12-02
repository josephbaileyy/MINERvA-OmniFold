"""Mutants for the adapter package v2: each copies fdbias_core.py, adapter_i.py and adapter_ii.py outside the repository,
mutates one, runs test_adapters.py on the copies (FDBIAS_ADAPTERS_DIR, FDBIAS_TRUTHS_REPO), and is KILLED only if its
named target test (Class.method) fails. Exact-count anchors; exit 0 only if every mutant is killed. Needs a clean tree."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                      check=True).stdout.strip()
FILES = ("fdbias_core.py", "adapter_i.py", "adapter_ii.py")
C, I, II = FILES
MUTANTS = [
    # the checked call path
    ("pair-check-gone", C, "Binding.test_wrong_payload_refused",
     "    if canon(ratio) != bound[truth].canon:\n        raise Refusal(f\"{truth}: the ratio passed",
     "    if False:\n        raise Refusal(f\"{truth}: the ratio passed"),
    ("nominal-ratio-ok", C, "Binding.test_nominal_with_ratio_refused",
     "    if truth == \"nominal\":\n        if ratio is not None:\n            raise Refusal(\"nominal takes no ratio\")\n        return",
     "    if truth == \"nominal\":\n        return"),
    ("content-change-ok", C, "Binding.test_tampered_content_refused", "        if canon(r.data) != r.canon:\n", "        if False:\n"),
    ("other-truths-ratio-ok", C, "Binding.test_ratio_for_another_truth_refused",
     "if not isinstance(r, Ratio) or r.truth != t:", "if not isinstance(r, Ratio):"),
    ("synthetic-ok", C, "Binding.test_synthetic_refused_outside_harness",
     "        if r.synthetic and not allow_synthetic:\n", "        if False:\n"),
    # the guard
    ("no-lock", C, "Guard.test_nesting_refused", "    if not _LOCK.acquire(blocking=False):\n", "    if not (_LOCK.acquire(blocking=False) or True):\n"),
    ("no-thread-check", C, "Guard.test_other_thread_refused",
     "    if _OWNER[0] is not None and threading.get_ident() != _OWNER[0]:\n", "    if False:\n"),
    ("lock-not-released", C, "Guard.test_lock_released_after_exit_and_error", "        _LOCK.release()\n", "        pass\n"),
    # undo
    ("no-restore", C, "Undo.test_restored_after_exit",
     "        (fd_1b_toys.truth_model, fd_1b_toys.experiment, fd_1b_toys.half_truth, s5n_pseudo.truth_weight,\n         s5n_pseudo.TRUTHS) = saved\n",
     ""),
    # reads and pins
    ("second-hash-dropped", C, "Pins.test_bytes_not_matching_pin_refused",
     "        data = json.loads(rs.read_pinned(rel, pin))\n", "        data = json.loads(rs.read(rel))\n"),
    ("manifest-pin-unchecked", C, "Pins.test_tampered_pin_refused", "        if msha != pin:\n", "        if False:\n"),
    ("schema-unchecked", C, "Pins.test_wrong_schema_refused", "        if data.get(\"schema\") not in schemas[t]:\n", "        if False:\n"),
    ("code-pins-unread", C, "Reads.test_open_bound_read_set_is_exact",
     "    for rel, want in pins.items():\n        rs.read_pinned(rel, want)\n", ""),
    ("code-pin-unchecked", C, "Pins.test_code_pin_mismatch_refused",
     "    for rel, want in pins.items():\n        rs.read_pinned(rel, want)\n",
     "    for rel, want in pins.items():\n        rs.read(rel)\n"),
    ("extra-scan", C, "Reads.test_no_direct_reads", "    manifest = rs.load_manifest(MANIFEST_SHA256)\n",
     "    manifest = rs.load_manifest(MANIFEST_SHA256)\n    rs.read(\"AGENTS.md\")\n"),
    ("bypass-direct-read", C, "Reads.test_no_direct_reads", "    manifest = rs.load_manifest(MANIFEST_SHA256)\n",
     "    manifest = rs.load_manifest(MANIFEST_SHA256)\n    (REPO / \"AGENTS.md\").read_bytes()\n"),
    ("outside-direct-read", C, "Reads.test_no_direct_reads", "    manifest = rs.load_manifest(MANIFEST_SHA256)\n",
     "    manifest = rs.load_manifest(MANIFEST_SHA256)\n    open(os.path.expanduser(\"~/ibucov-data/mutant-probe\"))\n"),
    # routing and separation
    ("route-ignores-enable", C, "Separate.test_ii_truth_refused_without_ii",
     "        if t not in route:\n            raise Refusal(f\"{t} needs an adapter", "        if False:\n            raise Refusal(f\"{t} needs an adapter"),
    ("i-imports-s5p", I, "Separate.test_adapter_i_never_imports_or_installs_s5p", "import fdbias_core  # noqa: E402\n",
     "import fdbias_core  # noqa: E402\nimport s5p_truths  # noqa: E402,F401\n"),
    ("i-installs-s5p", I, "Separate.test_i_only_scope_installs_nothing_of_ii",
     "    \"\"\"Nothing to install: eavail_shape is s5n_pseudo.truth_weight's own branch.\"\"\"\n",
     "    import s5p_truths\n    s5p_truths.install(fdbias_core.s5n_pseudo)\n"),
    # the adapters' models
    ("i-model-ratio-nd", I, "AdapterI.test_eavail_truths_weight_is_s5n_eavail_weight", "    return \"eavail_shape\", 1.0\n",
     "    return \"ratio_nd\", 1.0\n"),
    ("ii-fine-as-coarse", II, "AdapterII.test_synthetic_fine_npz", '"s5p-fine-ratio/1": "fine_ratio"}', '"s5p-fine-ratio/1": "coarse_ratio"}'),
    ("ii-coarse-as-fine", II, "AdapterII.test_synthetic_coarse_ratio", '{"s5p-coarse-ratio/1": "coarse_ratio",', '{"s5p-coarse-ratio/1": "fine_ratio",'),
    ("ii-no-install", II, "AdapterII.test_mnvtune_weight_is_s5p_hypothesis_weight", "    s5p_truths.install(fdbias_core.s5n_pseudo)\n", "    pass\n"),
    ("native-hijack", C, "Identity.test_native_truth_model_answer_unchanged",
     "            return table[truth] if truth in table else orig_model(truth)\n", "            return table.get(truth, (\"eavail_shape\", 1.0))\n"),
]
src = {f: (HERE / f).read_text() for f in FILES}
surv = err = 0
with tempfile.TemporaryDirectory() as td:
    for name, f, target, old, new in MUTANTS:
        if src[f].count(old) != 1:
            print(f"MUTANT {name}: ERROR (anchor count {src[f].count(old)} in {f})"); err += 1; continue
        d = Path(td) / name
        d.mkdir()
        for g in FILES:
            (d / g).write_text(src[g].replace(old, new) if g == f else src[g])
        r = subprocess.run([sys.executable, "-I", str(HERE / "test_adapters.py")], capture_output=True, text=True,
                           env={**os.environ, "FDBIAS_ADAPTERS_DIR": str(d), "FDBIAS_TRUTHS_REPO": REPO,
                                "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"})
        failed = [f"{c}.{t}" for t, c in re.findall(r"^(?:FAIL|ERROR): (\w+) \(__main__\.(\w+)\.", r.stderr, re.M)]
        if target in failed:
            print(f"MUTANT {name}: KILLED by {target} ({len(failed) - 1} other failing tests)")
        else:
            print(f"MUTANT {name}: SURVIVED (target {target}; failing: {sorted(set(failed))})"); surv += 1
        shutil.rmtree(d)
print(f"MUTANTS {len(MUTANTS)}; not killed by their target: {surv}; anchor errors: {err}")
sys.exit(1 if surv or err else 0)
