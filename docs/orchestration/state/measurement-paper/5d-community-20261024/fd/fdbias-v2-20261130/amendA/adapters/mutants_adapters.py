"""Mutants for the adapter package v2.1: each copies fdbias_core.py, adapter_i.py and adapter_ii.py outside the repository,
mutates one, runs test_adapters.py on the copies (FDBIAS_ADAPTERS_DIR, FDBIAS_TRUTHS_REPO), and is KILLED only if its
named target test (Class.method) FAILS: an assertion failure, never an ERROR. The guard tests run each in a fresh
subprocess (GuardFresh). Exact-count anchors; exit 0 only if every mutant is killed. Needs a clean tree."""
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
LOAD = "    manifest = rs.load_manifest(MANIFEST_SHA256)\n"
EXP = "            return orig_exp(mode, d, seed, inputs, bkg, truth, snap.check_pair(truth, ratio), bank, det_dir, cache)\n"
MUTANTS = [
    # the checked call path and the snapshot
    ("pair-check-gone", C, "Binding.test_wrong_payload_refused", "        if canon(ratio) != self.store[truth][0]:\n", "        if False:\n"),
    ("experiment-wrapper-unchecked", C, "Binding.test_wrong_payload_refused", EXP,
     "            return orig_exp(mode, d, seed, inputs, bkg, truth, ratio, bank, det_dir, cache)\n"),
    ("half-truth-wrapper-unchecked", C, "Binding.test_half_truth_wrapper_refuses_wrong_payload",
     "            return orig_half(seed, inputs, truth, snap.check_pair(truth, ratio))\n",
     "            return orig_half(seed, inputs, truth, ratio)\n"),
    ("nominal-ratio-ok", C, "Binding.test_nominal_with_ratio_refused",
     '            if ratio is not None:\n                raise Refusal("nominal takes no ratio")\n', ''),
    ("unbound-nominal-ok", C, "Binding.test_unbound_nominal_refused",
     '            if not self.nominal:\n                raise Refusal("nominal is not bound in this scope")\n', ''),
    ("unbound-truth-ok", C, "Binding.test_unbound_truth_refused",
     '        if truth not in self._snap.store:\n            raise Refusal(f"{truth} is not bound in this scope")\n        return self._snap.payload(truth)\n',
     '        return self._snap.payload(truth)\n'),
    ("seal-unchecked", C, "Binding.test_forged_ratio_with_recomputed_canon_refused",
     '        elif _SEALED.get(id(r)) is not r:\n            raise Refusal(f"{t}: a Ratio not sealed by open_bound()")\n', ''),
    ("other-truths-ratio-ok", C, "Binding.test_ratio_for_another_truth_refused",
     "if not isinstance(r, Ratio) or r.truth != t:", "if not isinstance(r, Ratio):"),
    ("synthetic-ok", C, "Binding.test_synthetic_refused_outside_harness",
     '            if not allow_synthetic:\n                raise Refusal(f"{t}: a synthetic ratio outside the harness")\n', ''),
    ("snapshot-follows-mapping", C, "Binding.test_post_entry_mapping_change_has_no_effect", EXP,
     "            return orig_exp(mode, d, seed, inputs, bkg, truth, _Snapshot(bound).check_pair(truth, ratio), bank, det_dir, cache)\n"),
    ("payload-shared", C, "Binding.test_payload_edits_do_not_reach_the_driver", "        data = json.loads(blob)\n",
     '        data = self.__dict__.setdefault("_c_" + truth, json.loads(blob))\n'),
    ("canon-recheck-gone", C, "Binding.test_truth_weight_rechecks_the_snapshot",
     '        if canon(data) != want:\n            raise Refusal(f"{truth}: the snapshot\'s payload no longer matches its canonical sha256")\n', ''),
    # the guard (each target runs in a fresh process)
    ("no-lock", C, "GuardFresh.test_nesting_refused", "    if not _LOCK.acquire(blocking=False):\n",
     "    if not (_LOCK.acquire(blocking=False) or True):\n"),
    ("thread-check-gone", C, "GuardFresh.test_other_thread_refused", "    if threading.get_ident() != _OWNER[0]:\n", "    if False:\n"),
    ("truth-model-unchecked", C, "GuardFresh.test_other_thread_refused",
     "            _check_live(token)\n            return table[truth] if truth in table else orig_model(truth)\n",
     "            return table[truth] if truth in table else orig_model(truth)\n"),
    ("lock-not-released", C, "GuardFresh.test_lock_released_after_exit_and_error", "        _LOCK.release()\n", "        pass\n"),
    ("stale-allowed", C, "GuardFresh.test_stale_session_refused", "    if _ACTIVE[0] is not token:\n", "    if False:\n"),
    # undo, one attribute at a time, and the exit check
    ("no-restore-truth-model", C, "Undo.test_restored_after_exit", "        fd_1b_toys.truth_model = saved[0]\n", ""),
    ("no-restore-experiment", C, "Undo.test_restored_after_exit", "        fd_1b_toys.experiment = saved[1]\n", ""),
    ("no-restore-half-truth", C, "Undo.test_restored_after_exit", "        fd_1b_toys.half_truth = saved[2]\n", ""),
    ("no-restore-truth-weight", C, "Undo.test_restored_after_exit", "        s5n_pseudo.truth_weight = saved[3]\n", ""),
    ("no-restore-truths", C, "Undo.test_restored_after_exit", "        s5n_pseudo.TRUTHS = saved[4]\n", ""),
    ("exit-clean-gone", C, "Undo.test_exit_clean_check", "    if ok and not readset.clean(REPO):\n", "    if False:\n"),
    # reads, pins, modules and adapters
    ("second-hash-dropped", C, "Pins.test_bytes_not_matching_pin_refused",
     "        data = json.loads(rs.read_pinned(rel, pin))\n", "        data = json.loads(rs.read(rel))\n"),
    ("manifest-pin-unchecked", C, "Pins.test_tampered_pin_refused", "        if msha != pin:\n", "        if False:\n"),
    ("schema-unchecked", C, "Pins.test_wrong_schema_refused", "        if data.get(\"schema\") not in schemas[t]:\n", "        if False:\n"),
    ("code-pin-unchecked", C, "Pins.test_code_pin_mismatch_refused",
     "    text = {rel: rs.read_pinned(rel, want) for rel, want in pins.items()}\n",
     "    text = {rel: rs.read(rel) for rel, want in pins.items()}\n"),
    ("code-pins-unread", C, "Reads.test_open_bound_read_set_is_exact",
     "    text = {rel: rs.read_pinned(rel, want) for rel, want in pins.items()}\n",
     "    text = {rel: rs.read_pinned(rel, want) for rel, want in pins.items() if rel == REGRADE}\n"),
    ("extra-scan", C, "Reads.test_open_bound_read_set_is_exact", LOAD, LOAD + "    rs.read(\"AGENTS.md\")\n"),
    ("bypass-direct-read", C, "Reads.test_no_direct_reads", LOAD, LOAD + "    (REPO / \"AGENTS.md\").read_bytes()\n"),
    ("bypass-os-open", C, "Reads.test_no_direct_reads", LOAD, LOAD + "    os.open(str(REPO / \"AGENTS.md\"), os.O_RDONLY)\n"),
    ("outside-direct-read", C, "Reads.test_no_direct_reads", LOAD,
     LOAD + "    open(os.path.expanduser(\"~/ibucov-data/mutant-probe\"))\n"),
    ("module-path-unchecked", C, "Pins.test_module_from_wrong_path_refused",
     "        if Path(mod.__file__).resolve() != (REPO / rel).resolve():\n", "        if False:\n"),
    ("route-ignores-enable", C, "Separate.test_ii_truth_refused_without_ii",
     "        if t not in route:\n            raise Refusal(f\"{t} needs an adapter", "        if False:\n            raise Refusal(f\"{t} needs an adapter"),
    ("known-adapter-pins-unchecked", C, "Separate.test_widened_adapter_pins_refused",
     '        if k is None or tuple(a.TRUTHS) != k["truths"] or tuple(a.SCHEMAS) != k["schemas"] or dict(a.CODE_PINS) != k["pins"]:\n',
     '        if k is None:\n'),
    ("unknown-adapter-ok", C, "Separate.test_unknown_adapter_refused",
     '        k = KNOWN_ADAPTERS.get(getattr(a, "NAME", None))\n',
     '        k = KNOWN_ADAPTERS.get(getattr(a, "NAME", None), KNOWN_ADAPTERS["I"])\n'),
    ("external-npz-ungated", C, "AdapterII.test_real_fine_ratio_needs_external_npz",
     'and external_npz != "A0-N":', 'and False:'),
    # the adapters
    ("i-imports-s5p", I, "Separate.test_adapter_i_never_imports_or_installs_s5p", "import fdbias_core  # noqa: E402\n",
     "import fdbias_core  # noqa: E402\nimport s5p_truths  # noqa: E402,F401\n"),
    ("i-installs-s5p", I, "Separate.test_i_only_scope_installs_nothing_of_ii",
     "    \"\"\"Nothing to install: eavail_shape is s5n_pseudo.truth_weight's own branch.\"\"\"\n",
     "    import s5p_truths\n    s5p_truths.install(fdbias_core.s5n_pseudo)\n"),
    ("i-model-ratio-nd", I, "AdapterI.test_eavail_truths_weight_is_s5n_eavail_weight", "    return \"eavail_shape\", 1.0\n",
     "    return \"ratio_nd\", 1.0\n"),
    ("ii-fine-as-coarse", II, "AdapterII.test_fine_truths_map_to_fine_ratio", '"s5p-fine-ratio/1": "fine_ratio"}',
     '"s5p-fine-ratio/1": "coarse_ratio"}'),
    ("ii-coarse-as-fine", II, "AdapterII.test_synthetic_coarse_ratio", '{"s5p-coarse-ratio/1": "coarse_ratio",',
     '{"s5p-coarse-ratio/1": "fine_ratio",'),
    ("ii-no-install", II, "AdapterII.test_mnvtune_weight_is_s5p_hypothesis_weight",
     "    s5p_truths.install(fdbias_core.s5n_pseudo)\n", "    pass\n"),
    ("native-hijack", C, "Identity.test_native_truth_model_answer_unchanged",
     "            return table[truth] if truth in table else orig_model(truth)\n",
     "            return table.get(truth, (\"eavail_shape\", 1.0))\n"),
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
        failed = [f"{c}.{t}" for t, c in re.findall(r"^FAIL: (\w+) \(__main__\.(\w+)\.", r.stderr, re.M)]
        if target in failed:
            print(f"MUTANT {name}: KILLED by {target} ({len(failed) - 1} other failing tests)")
        else:
            print(f"MUTANT {name}: SURVIVED (target {target}; failing: {sorted(set(failed))})"); surv += 1
        shutil.rmtree(d)
print(f"MUTANTS {len(MUTANTS)}; not killed by their target: {surv}; anchor errors: {err}")
sys.exit(1 if surv or err else 0)
