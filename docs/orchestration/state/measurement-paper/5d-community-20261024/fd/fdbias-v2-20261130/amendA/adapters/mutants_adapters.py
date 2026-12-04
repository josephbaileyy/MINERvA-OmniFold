"""Mutants for the adapter package v2.2: each copies fdbias_core.py, adapter_i.py and adapter_ii.py outside the repository,
mutates one, runs test_adapters.py on the copies (FDBIAS_ADAPTERS_DIR, FDBIAS_TRUTHS_REPO, FDBIAS_TEST_COPY_DIR), and is KILLED only if its
named target test (Class.method) FAILS: an assertion failure, never an ERROR. The guard tests run each in a fresh
subprocess (GuardFresh). Exact-count anchors; exit 0 only if every mutant is killed. Needs a clean tree.
v2.3: a BASELINE (the unmutated copies, run the same way) must pass first, and an infrastructure error (an errno-bearing
OSError or a full disk in a run's output, an incomplete run, or an OSError while preparing or running a mutant) is
INVALID: the campaign stops there (exit 3). test_mutant_runners.py tests this without running the harness."""
import errno
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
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
    ("pair-check-gone", C, "Binding.test_wrong_payload_refused",
     "        if canon(ratio) != self._entry(truth)[0]:\n", "        if False:\n"),
    ("experiment-wrapper-unchecked", C, "Binding.test_wrong_payload_refused", EXP,
     "            return orig_exp(mode, d, seed, inputs, bkg, truth, ratio, bank, det_dir, cache)\n"),
    ("half-truth-wrapper-unchecked", C, "Binding.test_half_truth_wrapper_refuses_wrong_payload",
     "            return orig_half(seed, inputs, truth, snap.check_pair(truth, ratio))\n",
     "            return orig_half(seed, inputs, truth, ratio)\n"),
    ("nominal-ratio-ok", C, "Binding.test_nominal_with_ratio_refused",
     '            if ratio is not None:\n                raise Refusal("nominal takes no ratio")\n', ''),
    ("unbound-nominal-ok", C, "Binding.test_session_ratio_refuses_unbound",
     '            if not self._nominal:\n                raise Refusal("nominal is not bound in this scope")\n', ''),
    ("unbound-truth-served", C, "Binding.test_session_ratio_refuses_unbound",
     '        if truth not in self._store:\n            raise Refusal(f"{truth} is not bound in this scope")\n        return self._store[truth]\n',
     '        return self._store.get(truth) or next(iter(self._store.values()))\n'),
    ("seal-unchecked", C, "Binding.test_forged_ratio_with_recomputed_canon_refused",
     '    elif rec is None or rec.ratio is not r:\n        raise Refusal(f"{t}: a Ratio not sealed by open_bound()")\n',
     '    elif rec is None or rec.ratio is not r:\n        rec = _Seal(r, None)\n'),
    ("other-truths-ratio-ok", C, "Binding.test_ratio_for_another_truth_refused",
     '    if rec.truth != t:\n        raise Refusal(f"{t}: not a Ratio bound to {t}")\n', ''),
    ("synthetic-ok", C, "Binding.test_synthetic_refused_outside_harness",
     '        if not allow_synthetic:\n            raise Refusal(f"{t}: a synthetic ratio outside the harness")\n', ''),
    ("snapshot-follows-mapping", C, "Binding.test_post_entry_mapping_change_has_no_effect", EXP,
     "            return orig_exp(mode, d, seed, inputs, bkg, truth, _Snapshot({k: (r.canon, r.blob) for k, r in bound.items() "
     "if r is not None}, nominal).check_pair(truth, ratio), bank, det_dir, cache)\n"),
    ("payload-shared", C, "GuardFresh.test_two_reads_are_independent_fresh", "        data = json.loads(blob)\n",
     '        data = _SEALED.setdefault(("payload", truth), json.loads(blob))\n'),
    ("canon-recheck-gone", C, "Binding.test_snapshot_rechecks_canon",
     '        if canon(data) != want:\n            raise Refusal(f"{truth}: the snapshot\'s payload no longer matches its canonical sha256")\n', ''),
    ("store-writable", C, "Binding.test_snapshot_store_is_read_only", 'object.__setattr__(self, "_store", types.MappingProxyType(dict(entries)))',
     'object.__setattr__(self, "_store", dict(entries))'),
    ("seal-reinit-ok", C, "Binding.test_sealed_ratio_cannot_be_reinitialised",
     '        else:\n            raise Refusal("Ratio is immutable: an initialised Ratio cannot be re-initialised")\n', ''),
    ("seal-compare-gone", C, "Binding.test_changed_since_sealed_refused",
     "    if (r.truth, r.blob, r.canon, r.path) != (rec.truth, rec.blob, rec.canon, rec.path):\n", "    if False:\n"),
    ("mapping-read-twice", C, "Binding.test_mapping_is_read_once",
     "    snap = _Snapshot({t: (rec.canon, rec.blob) for t, rec in seals.items()}, nominal)\n",
     "    snap = _Snapshot({t: (r.canon, r.blob) for t, r in bound.items() if r is not None}, nominal)\n"),
    ("truth-model-fallback", C, "Binding.test_truth_model_refuses_unbound_truth",
     '            if truth not in bound_truths:\n                raise Refusal(f"truth_model: {truth} is not bound in this scope")\n', ''),
    ("tw-ratio-unchecked", C, "AdapterII.test_truth_weight_refuses_unbound_ratio",
     "                if ratio is not None and canon(ratio) not in canons:\n", "                if False:\n"),
    ("tw-not-wrapped", C, "AdapterII.test_truth_weight_refuses_unbound_ratio",
     '        if any(a.NAME in ("II", "III") for a in adapters):   # adapter II\'s or III\'s dispatch: check its direct callers too\n',
     "        if False:\n"),
    ("tw-none-ok", C, "AdapterII.test_truth_weight_refuses_none_without_nominal",
     "                if ratio is None and not nominal:\n", "                if False:\n"),
    ("synthetic-real-rho-ok", C, "AdapterII.test_synthetic_fine_naming_real_rho_refused",
     '            if (isinstance(path, str) and os.path.normpath(path) in REAL_RHO) or npz.get("sha256") in REAL_RHO.values():\n', "            if False:\n"),
    ("synthetic-real-rho-by-path-only", C, "AdapterII.test_synthetic_fine_naming_real_rho_refused",
     '            if (isinstance(path, str) and os.path.normpath(path) in REAL_RHO) or npz.get("sha256") in REAL_RHO.values():\n',
     '            if isinstance(path, str) and os.path.normpath(path) in REAL_RHO:\n'),
    # the guard (each target runs in a fresh process)
    ("no-lock", C, "GuardFresh.test_nesting_refused", "    if not _LOCK.acquire(blocking=False):\n",
     "    if not (_LOCK.acquire(blocking=False) or True):\n"),
    ("thread-check-gone", C, "GuardFresh.test_other_thread_refused", "    if threading.get_ident() != _OWNER[0]:\n", "    if False:\n"),
    ("truth-model-unchecked", C, "GuardFresh.test_other_thread_refused",
     "            _check_live(token)\n            if truth not in bound_truths:\n", "            if truth not in bound_truths:\n"),
    ("tw-live-unchecked", C, "GuardFresh.test_other_thread_refused",
     "                _check_live(token)\n                if ratio is None and not nominal:", "                if ratio is None and not nominal:"),
    ("lock-not-released", C, "GuardFresh.test_lock_released_after_exit_and_error", "        _LOCK.release()\n", "        pass\n"),
    ("stale-allowed", C, "GuardFresh.test_stale_session_during_a_newer_scope_refused", "    if _ACTIVE[0] is not token:\n",
     "    if False:\n"),
    ("exit-thread-unchecked", C, "GuardFresh.test_exit_from_other_thread_refused", "        if other_thread:\n", "        if False:\n"),
    # undo, one attribute at a time, and the exit and entry checks
    ("no-restore-truth-model", C, "Undo.test_restored_after_exit", "        fd_1b_toys.truth_model = saved[0]\n", ""),
    ("no-restore-experiment", C, "Undo.test_restored_after_exit", "        fd_1b_toys.experiment = saved[1]\n", ""),
    ("no-restore-half-truth", C, "Undo.test_restored_after_exit", "        fd_1b_toys.half_truth = saved[2]\n", ""),
    ("no-restore-truth-weight", C, "Undo.test_restored_after_exit", "        s5n_pseudo.truth_weight = saved[3]\n", ""),
    ("no-restore-truths", C, "Undo.test_restored_after_exit", "        s5n_pseudo.TRUTHS = saved[4]\n", ""),
    ("exit-clean-gone", C, "Undo.test_exit_clean_check",
     '        if not readset.clean(REPO, clean_pathspecs()):\n            raise Refusal("C-CLEAN: the tree changed', '        if False:\n            raise Refusal("C-CLEAN: the tree changed'),
    ("exit-clean-skipped-on-exception", C, "Undo.test_exit_clean_check_on_exception",
     '        if not readset.clean(REPO, clean_pathspecs()):\n            raise Refusal("C-CLEAN: the tree changed',
     '        if failure is None and not readset.clean(REPO, clean_pathspecs()):\n            raise Refusal("C-CLEAN: the tree changed'),
    ("exit-head-skipped-on-exception", C, "Undo.test_exit_head_check_on_exception",
     "        if readset.head(REPO) != entry_head:\n", "        if failure is None and readset.head(REPO) != entry_head:\n"),
    ("exit-modules-unchecked", C, "Undo.test_exit_rechecks_loaded_modules",
     "        check_modules(adapters)            # modules imported lazily inside the scope are checked too\n", ""),
    ("other-thread-skips-checks", C, "GuardFresh.test_exit_from_other_thread_still_checks_the_tree_refused",
     '        if not readset.clean(REPO, clean_pathspecs()):\n            raise Refusal("C-CLEAN: the tree changed',
     '        if other_thread:\n            raise Refusal("other thread") from failure\n        if not readset.clean(REPO, clean_pathspecs()):\n            raise Refusal("C-CLEAN: the tree changed'),
    ("entry-clean-gone", C, "Undo.test_entry_clean_check",
     '    if not readset.clean(REPO, clean_pathspecs()):\n        raise Refusal("C-CLEAN: the tree has uncommitted changes to tracked files (scope entry)")\n', ""),
    ("exit-head-gone", C, "Undo.test_exit_head_check", "        if readset.head(REPO) != entry_head:\n", "        if False:\n"),
    ("entry-head-gone", C, "Undo.test_entry_head_must_be_open_bound_commit", "    if commits and entry_head not in commits:\n",
     "    if False:\n"),
    # reads, pins, modules and adapters
    ("second-hash-dropped", C, "Pins.test_bytes_not_matching_pin_refused",
     "        data = json.loads(rs.read_pinned(rel, pin))\n", "        data = json.loads(rs.read(rel))\n"),
    ("manifest-pin-unchecked", C, "Pins.test_tampered_pin_refused", "        if msha != pin:\n", "        if False:\n"),
    ("schema-unchecked", C, "Pins.test_wrong_schema_refused", "        if data.get(\"schema\") not in schemas[t]:\n", "        if False:\n"),
    ("code-pin-unchecked", C, "Pins.test_code_pin_mismatch_refused",
     "    text = {rel: rs.read_pinned(rel, want) for rel, want in pins.items()}\n",
     "    text = {rel: rs.read(rel) for rel, want in pins.items()}\n"),
    ("s5p-pin-unchecked", C, "Pins.test_s5p_truths_code_pin_refused",
     "    text = {rel: rs.read_pinned(rel, want) for rel, want in pins.items()}\n",
     "    text = {rel: rs.read_pinned(rel, want) if rel != \"nd-unfolding/s5p_truths.py\" else rs.read(rel) for rel, want in pins.items()}\n"),
    ("adapter-file-unpinned", C, "Pins.test_adapter_file_pin_refused",
     '        pins[KNOWN_ADAPTERS[a.NAME]["file"]] = KNOWN_ADAPTERS[a.NAME]["sha256"]\n', ''),
    ("code-pins-unread", C, "Reads.test_open_bound_read_set_is_exact",
     "    text = {rel: rs.read_pinned(rel, want) for rel, want in pins.items()}\n",
     "    text = {rel: rs.read_pinned(rel, want) for rel, want in pins.items() if rel in (REGRADE, A0L)}\n"),
    ("extra-scan", C, "Reads.test_open_bound_read_set_is_exact", LOAD,
     LOAD + "    object.__setattr__(rs, \"_allow\", rs.allow | {\"AGENTS.md\"})\n    rs.read(\"AGENTS.md\")\n"),
    ("bypass-direct-read", C, "Reads.test_no_direct_reads", LOAD, LOAD + "    (REPO / \"AGENTS.md\").read_bytes()\n"),
    ("bypass-os-open", C, "Reads.test_no_direct_reads", LOAD, LOAD + "    os.open(str(REPO / \"AGENTS.md\"), os.O_RDONLY)\n"),
    ("bypass-subprocess", C, "Reads.test_no_direct_reads", LOAD,
     LOAD + "    subprocess.run([\"cat\", str(REPO / \"AGENTS.md\")], capture_output=True)\n"),
    ("outside-direct-read", C, "Reads.test_no_direct_reads", LOAD,
     LOAD + "    open(os.path.expanduser(\"~/ibucov-data/mutant-probe\"))\n"),
    ("parse-disk-not-verified", C, "Reads.test_no_direct_reads",
     "    regrade = _regrade_values(text[A0L], text[REGRADE].decode())\n",
     "    regrade = _regrade_values(text[A0L], (REPO / REGRADE).read_text())\n"),
    ("live-evaluator", C, "Pins.test_evaluator_runs_from_the_given_bytes", '    return ns["regrade_values"](regrade_src)\n',
     "    import importlib.util\n    spec = importlib.util.spec_from_file_location(\"a0l_disk\", REPO / A0L)\n"
     "    m = importlib.util.module_from_spec(spec)\n    spec.loader.exec_module(m)\n    return m.regrade_values(regrade_src)\n"),
    ("open-bound-end-gone", C, "Pins.test_open_bound_end_head_check",
     "    if not readset.clean(REPO, clean_pathspecs()) or readset.head(REPO) != rs.commit:\n", "    if not readset.clean(REPO, clean_pathspecs()):\n"),
    ("open-bound-end-clean-gone", C, "Pins.test_open_bound_start_and_end_clean",
     "    if not readset.clean(REPO, clean_pathspecs()) or readset.head(REPO) != rs.commit:\n", "    if readset.head(REPO) != rs.commit:\n"),
    ("open-bound-start-clean-gone", C, "Pins.test_open_bound_start_and_end_clean",
     '    if not readset.clean(REPO, clean_pathspecs()):\n        raise Refusal("C-CLEAN: the tree has uncommitted changes to tracked files")\n    check_modules(adapters)\n',
     "    check_modules(adapters)\n"),
    ("scope-pins-unverified", C, "Pins.test_scope_reverifies_its_enabled_pins",
     "    for rel, want in scope_pins(adapters).items():       # this scope's enabled code, verified at the entry HEAD\n        rs.read_pinned(rel, want)\n", ""),
    ("nominal-only-unchecked", C, "Pins.test_nominal_only_scope_needs_the_boundset",
     '    if not seals and not (isinstance(bound, BoundSet) and getattr(bound, "commit", None) == entry_head):\n', "    if False:\n"),
    ("multi-commit-ok", C, "Pins.test_ratios_from_different_commits_refused", "    if len(commits) > 1:\n", "    if False:\n"),
    ("evaluator-twice-ok", C, "Pins.test_evaluator_definition_twice_refused",
     "            if name in picked:\n                raise Refusal(f\"a0l.py defines the evaluator's {name} twice\")\n", ""),
    ("evaluator-runs-everything", C, "Pins.test_evaluator_runs_from_the_given_bytes",
     "    module = ast.Module(body=[picked[n] for n in names], type_ignores=[])\n", "    module = ast.parse(a0l_src)\n"),
    ("here-unchecked", C, "Pins.test_core_outside_its_directory_refused",
     '    if not TEST_COPY and HERE != (REPO / AMENDA / "adapters").resolve():\n', "    if False:\n"),
    ("test-copy-one-variable", C, "Pins.test_test_copy_needs_both_variables",
     'TEST_COPY = bool(os.environ.get("FDBIAS_TRUTHS_REPO")) and os.environ.get("FDBIAS_TEST_COPY_DIR") == str(HERE)\n',
     'TEST_COPY = bool(os.environ.get("FDBIAS_TRUTHS_REPO"))\n'),
    ("preinstalled-s5p-ok", C, "GuardFresh.test_preinstalled_s5p_refused_fresh",
     '    if getattr(s5n_pseudo.truth_weight, "_s5p_truths", False):     # for ANY scope: s5p\'s dispatch is never pre-installed\n',
     "    if False:\n"),
    ("preinstalled-gated-on-ii", C, "GuardFresh.test_preinstalled_s5p_refused_fresh",
     '    if getattr(s5n_pseudo.truth_weight, "_s5p_truths", False):     # for ANY scope',
     '    if any(a.NAME == "II" for a in adapters) and getattr(s5n_pseudo.truth_weight, "_s5p_truths", False):     # for ANY scope'),
    ("clean-pathspecs-dirs-only", C, "Pins.test_clean_covers_loaded_modules_outside_the_dirs",
     "    return CLEAN_PATHSPECS + tuple(extra)\n", "    return CLEAN_PATHSPECS\n"),
    ("boundset-lookalike-ok", C, "Pins.test_no_ratio_scope_needs_a_real_boundset",
     '    if not seals and not (isinstance(bound, BoundSet) and getattr(bound, "commit", None) == entry_head):\n',
     '    if not seals and getattr(bound, "commit", None) != entry_head:\n'),
    ("real-rho-raw-path", C, "AdapterII.test_synthetic_fine_naming_real_rho_by_another_spelling_refused",
     "(isinstance(path, str) and os.path.normpath(path) in REAL_RHO)", "(path in REAL_RHO)"),
    ("core-imports-regrade", C, "Reads.test_core_never_imports_regrade", LOAD, LOAD + "    import fd_f0_regrade  # noqa: F401\n"),
    ("table-truths-unchecked", C, "Separate.test_each_table_field_is_checked",
     'tuple(a.TRUTHS) != k["truths"] or ', ""),
    ("table-schemas-unchecked", C, "Separate.test_each_table_field_is_checked",
     'tuple(a.SCHEMAS) != k["schemas"] or ', ""),
    ("install-origin-unchecked", C, "Separate.test_replaced_install_refused",
     '        for fn in ("model_for", "install"):\n', '        for fn in ("model_for",):\n'),
    ("module-path-unchecked", C, "Pins.test_module_from_wrong_path_refused",
     "        if Path(mod.__file__).resolve() != (REPO / rel).resolve():\n", "        if False:\n"),
    ("ii-module-mismatch-ok", C, "Pins.test_ii_s5p_truths_must_be_the_loaded_module",
     '        if ii.s5p_truths is not sys.modules.get("s5p_truths"):\n', "        if False:\n"),
    ("untracked-ok", C, "Pins.test_untracked_module_refused", "    if untracked:\n", "    if False:\n"),
    ("route-ignores-enable", C, "Separate.test_ii_truth_refused_without_ii",
     "        if t not in route:\n            raise Refusal(f\"{t} needs an adapter", "        if False:\n            raise Refusal(f\"{t} needs an adapter"),
    ("known-adapter-pins-unchecked", C, "Separate.test_widened_adapter_pins_refused",
     '        if k is None or tuple(a.TRUTHS) != k["truths"] or tuple(a.SCHEMAS) != k["schemas"] or dict(a.CODE_PINS) != k["pins"]:\n',
     '        if k is None:\n'),
    # unknown-adapter-ok is retired as EQUIVALENT (round 4): without the name check, every later KNOWN_ADAPTERS[a.NAME]
    # lookup (scope_pins, the routes, the schemas) raises KeyError for an unknown NAME, so no input is ever accepted.
    ("adapter-identity-unchecked", C, "Separate.test_impostor_adapter_refused",
     "        if not isinstance(a, types.ModuleType) or sys.modules.get(mod) is not a \\\n"
     "                or Path(a.__file__).resolve() != HERE / f\"{mod}.py\":\n"
     "            raise Refusal(f\"adapter {a.NAME!r} is not the module {mod} loaded from {HERE / (mod + '.py')}\")\n"
     "        for fn in (\"model_for\", \"install\"):\n",
     "        for fn in ():\n"),
    ("adapter-functions-unchecked", C, "Separate.test_replaced_model_for_refused",
     '        for fn in ("model_for", "install"):\n', "        for fn in ():\n"),
    ("adapters-not-materialised", C, "Separate.test_generator_of_adapters_is_checked",
     "    adapters = tuple(adapters)\n    names", "    names"),
    ("adapter-twice-ok", C, "Separate.test_adapter_enabled_twice_refused", "    if len(set(names)) != len(names):\n", "    if False:\n"),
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
# v2.3 (the director's rule of 2026-12-04): an infrastructure error is never a verdict. Any errno-bearing OSError line
# ("<Name>: [Errno N] ..."; the harness's own read guard raises PermissionError without an errno) or a full disk anywhere
# in a run's output, or a run that did not run exactly the baseline's tests, is INVALID, and the campaign stops there.
DISK_FULL = re.compile(r"No space left on device|Disk quota exceeded|\bENOSPC\b")
# Only an INFRASTRUCTURE errno makes an errno line INVALID (the director's ruling (a), 2026-12-04): resolved by symbolic
# name from this platform's errno module (an unknown name fails loudly), plus any negative errno. Any other errno line
# (ENOENT, EACCES, ...; mutants here cause them on purpose) counts nowhere: neither INVALID nor evidence of a kill.
INFRA_ERRNO_NAMES = ("EIO", "ENOMEM", "ENFILE", "EMFILE", "EFBIG", "ENOSPC", "EROFS", "ENOBUFS", "EDQUOT", "EAGAIN")
INFRA_ERRNOS = frozenset(getattr(errno, n) for n in INFRA_ERRNO_NAMES)
ERRNO_LINE = re.compile(r"^[\w.]+: \[Errno (-?\d+)\]", re.M)


def infra(text: str) -> bool:
    """A full disk or exceeded quota named anywhere, or an exception line with an infrastructure or negative errno."""
    return bool(DISK_FULL.search(text)) or any(int(n) < 0 or int(n) in INFRA_ERRNOS for n in ERRNO_LINE.findall(text))
# round 2 (the director, 2026-12-04): a statvfs monitor, a floor and a start gate, as in mutants-crd.py
FLOOR = 2 * 1024 ** 3               # bytes; the least free space a run may see
START_GATE = 30 * 1024 ** 3         # bytes; the campaign refuses to start below this
WATCH = tuple(dict.fromkeys(("/tmp", tempfile.gettempdir(), str(HERE))))   # the temporary trees and the worktree
POLL = 0.5


def free_now(paths=WATCH) -> int:
    try:
        return min(shutil.disk_usage(p).free for p in paths)
    except OSError:
        return 0


def watched(fn, *a, poll=POLL):
    """(fn(*a), the least free space seen on WATCH, sampled before, every `poll` seconds during, and after the call)."""
    low, stop = [free_now()], threading.Event()

    def loop():
        while not stop.wait(poll):
            low.append(free_now())
    th = threading.Thread(target=loop, daemon=True)
    th.start()
    try:
        out = fn(*a)
    finally:
        stop.set()
        th.join()
    return out, min(low + [free_now()])


def classify(r: subprocess.CompletedProcess, n_base: int, target: str, low=None) -> tuple[str, list]:
    """("KILLED" | "SURVIVED" | "INVALID", failing tests); KILLED only by an assertion FAILURE of the target."""
    rans = re.findall(r"^Ran (\d+) tests?", r.stderr, re.M)    # the LAST tally is this run's own; a child's may be embedded
    if infra(r.stderr) or infra(r.stdout) or not rans or int(rans[-1]) != n_base \
            or (low is not None and low < FLOOR):
        return "INVALID", []
    failed = [f"{c}.{t}" for t, c in re.findall(r"^FAIL: (\w+) \(__main__\.(\w+)\.", r.stderr, re.M)]
    return ("KILLED" if target in failed else "SURVIVED"), failed


def run(d: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(HERE / "test_adapters.py")], capture_output=True, text=True,
                          env={**os.environ, "FDBIAS_ADAPTERS_DIR": str(d), "FDBIAS_TRUTHS_REPO": REPO,
                               "FDBIAS_TEST_COPY_DIR": str(d.resolve()),
                               "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"})


def campaign(mutants, src: dict, td: Path, n_base: int, runner=run, out=print, watch=None) -> int:
    """Run each mutant; stop at the first INVALID (an OSError while preparing or running it counts too). Exit code:
    0 every mutant killed, 1 a survivor or anchor error, 3 stopped INVALID (nothing after it is run or credited)."""
    surv = err = 0
    for name, f, target, old, new in mutants:
        if src[f].count(old) != 1:
            out(f"MUTANT {name}: ERROR (anchor count {src[f].count(old)} in {f})"); err += 1; continue
        try:
            d = td / name
            d.mkdir()
            for g in FILES:
                (d / g).write_text(src[g].replace(old, new) if g == f else src[g])
            r, low = (watch or watched)(runner, d)
            verdict, failed = classify(r, n_base, target, low)
            shutil.rmtree(d)
        except (OSError, subprocess.TimeoutExpired) as e:
            verdict, failed, r = "INVALID", [], subprocess.CompletedProcess([], -1, "", f"{type(e).__name__}: {e}")
        if verdict == "INVALID":
            out(f"MUTANT {name}: INVALID (an infrastructure error or an incomplete run: "
                f"{(r.stderr.strip() or r.stdout.strip()).splitlines()[-1:]})")
            out(f"CAMPAIGN STOPPED at {name}: INVALID; nothing after it is run or credited")
            return 3
        if verdict == "KILLED":
            out(f"MUTANT {name}: KILLED by {target} ({len(failed) - 1} other failing tests)")
        else:
            out(f"MUTANT {name}: SURVIVED (target {target}; failing: {sorted(set(failed))})"); surv += 1
    out(f"MUTANTS {len(mutants)}; not killed by their target: {surv}; anchor errors: {err}")
    return 1 if surv or err else 0


def main() -> int:
    if free_now() < START_GATE:
        print(f"START GATE: {free_now()} bytes free on {WATCH}, below {START_GATE}; refusing to start")
        print("RC=2")
        return 2
    src = {f: (HERE / f).read_text() for f in FILES}
    with tempfile.TemporaryDirectory() as td:
        base_dir = Path(td) / "baseline"           # v2.3: the unmutated copies, run as the mutants are, pass first
        base_dir.mkdir()
        for g in FILES:
            (base_dir / g).write_text(src[g])
        base, low = watched(run, base_dir)
        ran = (re.findall(r"^Ran (\d+) tests?", base.stderr, re.M) or [None])[-1]
        if base.returncode != 0 or not ran or not re.search(r"^OK", base.stderr, re.M) or infra(base.stderr) or low < FLOOR:
            print(f"BASELINE: FAILED (rc {base.returncode}); {base.stderr.strip().splitlines()[-3:]}")
            print("RC=2")
            return 2
        print(f"BASELINE: {ran} tests, all OK")
        shutil.rmtree(base_dir)
        return campaign(MUTANTS, src, Path(td), int(ran))


if __name__ == "__main__":
    sys.exit(main())
