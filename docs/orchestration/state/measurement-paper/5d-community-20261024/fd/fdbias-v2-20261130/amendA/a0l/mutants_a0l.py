"""Mutants for a0l.py v2.1: each mutates a copy outside the repository, runs test_a0l.py on it (A0L_MODULE, A0L_REPO), and
is KILLED only if its named target test (Class.method) FAILS: an assertion failure. An ERROR is never credited, and the
tests let an unexpected exception propagate as an ERROR, so each mutant breaks its property silently. The read-boundary mutants run a second
time with the Survey class skipped (A0L_NO_SURVEY=1), and their target must still fail. Banned or outside paths in
mutants are never read: readset refuses them before git or the filesystem is touched, and the test guard raises before
open()/os.open()/a subprocess acts. Exact-count anchors; exit 0 only if every mutant is killed. Needs a clean tree.
v2.3: a BASELINE per pass must pass first, and an infrastructure error (an errno-bearing OSError or a full disk in a
run's output, an incomplete run, or an OSError while preparing or running a mutant) is INVALID and stops the campaign
(exit 3); test_mutant_runner.py tests this without running test_a0l."""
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
sys.path.insert(0, str(HERE.parent / "manifest"))
import readset  # noqa: E402  (only for the denylist families below)

ALLOW = "STATIC_ALLOW = frozenset({AMENDMENT, readset.MANIFEST_REL, *CODE_PINS})"
SURVEY_TOP = "    by_name = {t[\"name\"]: t for t in regrade.TRUTHS}\n"
RUN_TOP = "    rs = readset.ReadSet(REPO, readset.head(REPO), STATIC_ALLOW)\n"
NOMINAL_OK = 'ok = name == "nominal" and model == "nominal" and not pinned and not found'
FALLBACK = "    raise Refusal(f\"regrade AST ({where}): {type(n).__name__} at line {getattr(n, 'lineno', '?')} is outside the allowlist\")\n"
MUTANTS = [
    # classification
    ("native-any-schema", "Classify.test_table", 'if model == "ratio_nd" and schema == NATIVE_SCHEMA:', 'if model == "ratio_nd":'),
    # v2.3: ADAPTER-III (closure_nuwro, model closure, schema pvl-ratio/1)
    ("adapter3-native", "Classify.test_table", 'if (model, schema) == ADAPTER_III:\n        return "ADAPTER-III"',
     'if (model, schema) == ADAPTER_III:\n        return "NATIVE"'),
    ("adapter3-any-model", "Classify.test_table", "    if (model, schema) == ADAPTER_III:\n", "    if schema == ADAPTER_III[1]:\n"),
    ("adapter3-gone", "Classify.test_table", '    if (model, schema) == ADAPTER_III:\n        return "ADAPTER-III"\n', ""),
    ("sums-name-unpinned-only", "Survey.test_full_record", '"sums_name": sums_name(pin, sums_text) if pin else None,',
     '"sums_name": sums_name(pin, sums_text) if pin and not paths else None,'),
    ("cap-drops-pvl", "Controls.test_cap_names_the_pvl_loader",
     "    \"nd-unfolding/pv-ladder/pvl_lib.py\": ('RATIO_SCHEMA = \"pvl-ratio/1\"', \"def row_weight(gen, names, ratio, pass_truth):\"),\n", ""),
    ("eavail-native", "Classify.test_table", 'if (model, schema) == ADAPTER_I:\n        return "ADAPTER-I"',
     'if (model, schema) == ADAPTER_I:\n        return "NATIVE"'),
    ("unknown-as-native", "Classify.test_table", 'if not found:\n        return "UNKNOWN-NOT-COMMITTED"',
     'if not found:\n        return "NATIVE"'),
    ("adapter2-any", "Classify.test_table", 'if model == "f4" and schema in ADAPTER_II_SCHEMAS:', 'if model == "f4":'),
    ("nominal-label-ignored", "Nominal.test_nominal_model_under_another_label_is_rejected", NOMINAL_OK,
     'ok = model == "nominal" and not pinned and not found'),
    ("nominal-pin-ignored", "Nominal.test_pinned_nominal_is_rejected_via_survey", NOMINAL_OK,
     'ok = name == "nominal" and model == "nominal" and not found'),
    ("family-unknown-counts", "Family.test_status",
     'if "UNKNOWN-NOT-COMMITTED" in v:\n        return "NO-NATIVE-MEMBER-UNLESS-UNKNOWN-RESOLVES"',
     'if "UNKNOWN-NOT-COMMITTED" in v:\n        return "HAS-NATIVE-MEMBER"'),
    ("build-drops-gibuu-a7", "Family.test_build_set_is_the_amendments", '"GiBUU": ("stage0c_gibuu", "A7_gibuu")',
     '"GiBUU": ("stage0c_gibuu",)'),
    ("family-swap-w1-w2", "Survey.test_full_record",
     '"GENIE": ("nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv"),\n         "NuWro": ("W1", "W3",',
     '"GENIE": ("nominal", "A7_mnvtune", "W1", "A7_genie_mec", "A7_genie_cv"),\n         "NuWro": ("W2", "W3",'),
    ("closure-pin-floor", "Spec.test_real_regrade_mapping", 'return "closure", ratio[entry["name"]]',
     'return "closure", ratio.get("floor", "x")'),
    ("sums-first-line", "Lookup.test_sums_name_resolves_closure_and_floor",
     "        if sha == pin:\n            return name.removeprefix(\"./\")", "        return name.removeprefix(\"./\")"),
    # the regrade AST evaluator (each guard), the import ban, and drift
    ("ast-call-any", "Regrade.test_refuses_call_other_than_dict", 'n.func.id == "dict" and not n.args', 'not n.args'),
    ("ast-positional-args", "Regrade.test_refuses_dict_with_positional_args",
     'n.func.id == "dict" and not n.args \\\n', 'n.func.id == "dict" \\\n'),
    ("ast-kwargs-unpack", "Regrade.test_refuses_dict_with_kwargs_unpack",
     "            and all(kw.arg is not None for kw in n.keywords):\n", "            and True:\n"),
    ("ast-bare-name", "Regrade.test_refuses_bare_name", FALLBACK,
     "    if isinstance(n, ast.Name):\n        return env.get(n.id)\n" + FALLBACK),
    ("ast-subscript-any-name", "Regrade.test_refuses_subscript_of_other_name",
     'isinstance(n.value, ast.Name) and n.value.id == "RATIO" and "RATIO" in env', 'isinstance(n.value, ast.Name) and "RATIO" in env'),
    ("ast-subscript-nonconstant", "Regrade.test_refuses_subscript_with_nonconstant_key",
     "            and isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str):\n",
     "            and True:\n"),
    ("ast-fallback-none", "Regrade.test_refuses_attribute", FALLBACK, "    return None\n"),
    # ast-dict-unpacking and ast-walrus-unscanned are retired as EQUIVALENT (round 4): with either check removed, the
    # expression evaluator's default refusal still refuses every such input, so no input is ever accepted.
    ("ast-swaps-ratio-hyp", "Regrade.test_values_equal_the_production_import", "    return Regrade(truths, ratio, hyp)\n",
     "    return Regrade(truths, hyp, ratio)\n"),
    # the module scanner: each rule against a fixture that only it refuses
    ("scan-unchecked", "Regrade.test_refuses_augmented_assignment",
     "        if why:\n            raise Refusal(f\"regrade AST: line {node.lineno}: {why}\")\n", ""),
    ("scan-store-one-hop", "Regrade.test_refuses_a_nested_store_in_a_function",
     "        while isinstance(n, (ast.Subscript, ast.Attribute, ast.Starred)):\n            n = n.value\n",
     "        if isinstance(n, (ast.Subscript, ast.Attribute, ast.Starred)):\n            n = n.value\n"),
    ("scan-store-ok", "Regrade.test_refuses_a_nested_store_in_a_function",
     "                and isinstance(getattr(n, \"ctx\", None), (ast.Store, ast.Del)) and root(n) in names:\n",
     "                and isinstance(getattr(n, \"ctx\", None), (ast.Store, ast.Del)) and False:\n"),
    ("scan-delete-ok", "Regrade.test_refuses_delete",
     "                and isinstance(getattr(n, \"ctx\", None), (ast.Store, ast.Del)) and root(n) in names:\n",
     "                and isinstance(getattr(n, \"ctx\", None), ast.Store) and root(n) in names:\n"),
    ("scan-annotated-ok", "Regrade.test_refuses_annotated_rebinding", "    def walk(n, in_function: bool):\n",
     "    def walk(n, in_function: bool):\n        if isinstance(n, ast.AnnAssign):\n            return None\n"),
    ("scan-tuple-target-ok", "Regrade.test_refuses_tuple_target", "    def walk(n, in_function: bool):\n",
     "    def walk(n, in_function: bool):\n        if isinstance(n, ast.Tuple) and isinstance(n.ctx, ast.Store):\n            return None\n"),
    ("scan-method-ok", "Regrade.test_refuses_a_method_call_in_a_function",
     "        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and root(n.func) in names:\n",
     "        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and False:\n"),
    ("scan-method-in-function-ok", "Regrade.test_refuses_a_method_call_in_a_function",
     "        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and root(n.func) in names:\n",
     "        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and root(n.func) in names and not in_function:\n"),
    ("scan-method-one-hop", "Regrade.test_refuses_a_nested_method_call_in_a_function",
     "        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and root(n.func) in names:\n",
     "        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and root(n.func) in names:\n"),
    ("scan-global-ok", "Regrade.test_refuses_global_in_a_function",
     "        if isinstance(n, (ast.Global, ast.Nonlocal)):\n            return list(n.names)\n", ""),
    ("scan-import-ok", "Regrade.test_refuses_an_import_rebinding",
     "        if isinstance(n, (ast.Import, ast.ImportFrom)):\n            return [(a.asname or a.name).split(\".\")[0] for a in n.names]\n", ""),
    ("scan-def-name-ok", "Regrade.test_refuses_a_def_named_like_one",
     "        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):\n            return [n.name]\n", ""),
    ("scan-alias-read-ok", "Regrade.test_refuses_an_alias_read_at_module_level",
     "            if isinstance(n, ast.Name) and n.id in names and isinstance(n.ctx, ast.Load):\n", "            if False:\n"),
    ("scan-call-allowlist-gone", "Regrade.test_refuses_calling_a_local_function_at_module_level",
     "and n.func.id not in module_calls:", "and False:"),
    ("scan-call-allowlist-widened", "Regrade.test_refuses_globals_at_module_level",
     'module_calls = {"dict", "tuple", "range", "str", "Path"}', 'module_calls = {"dict", "tuple", "range", "str", "Path", "globals"}'),
    ("scan-functions-scanned-for-reads", "Regrade.test_function_bodies_may_read",
     "            deferred = in_function or (field == \"body\" and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)))\n",
     "            deferred = in_function\n"),
    ("scan-def-header-deferred", "Regrade.test_refuses_a_read_in_a_default",
     "            deferred = in_function or (field == \"body\" and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)))\n",
     "            deferred = in_function or isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))\n"),
    ("scan-main-block-scanned", "Regrade.test_main_block_is_not_scanned",
     "                and stmt.test.comparators[0].value == \"__main__\" and not stmt.orelse:\n            return None\n",
     "                and stmt.test.comparators[0].value == \"__main__\" and not stmt.orelse:\n            pass\n"),
    ("scan-main-any-op", "Regrade.test_refuses_a_store_under_not_main",
     " and len(stmt.test.ops) == 1 and isinstance(stmt.test.ops[0], ast.Eq)", ""),
    ("scan-statement-allowlist-gone", "Regrade.test_refuses_a_for_at_module_level",
     "        if type(stmt).__name__ not in module_statements:\n", "        if False:\n"),
    ("scan-decorator-ok", "Regrade.test_refuses_a_decorator",
     "                if not (isinstance(d, ast.Name) and d.id in module_decorators):\n", "                if False:\n"),
    ("scan-decorator-allowlist-empty", "Regrade.test_class_staticmethod_is_allowed",
     '    module_decorators = {"staticmethod"}\n', "    module_decorators = set()\n"),
    ("scan-values-scanned-for-reads", "Regrade.test_assignment_values_may_read_ratio",
     "            why = _changes(node.value, value_only=True)\n", "            why = _changes(node.value)\n"),
    ("ast-order-unchecked", "Regrade.test_refuses_truths_before_ratio",
     '    if position["RATIO"] > position["TRUTHS"]:\n', "    if False:\n"),
    ("scan-order-by-line", "Regrade.test_refuses_same_line_reversal",
     '    if position["RATIO"] > position["TRUTHS"]:\n', '    if found["RATIO"].lineno > found["TRUTHS"].lineno:\n'),
    ("ast-twice-ok", "Regrade.test_refuses_a_second_assignment", "            if node.targets[0].id in found:\n", "            if False:\n"),
    ("ast-missing-ok", "Regrade.test_refuses_a_missing_name", "    if missing:\n        raise Refusal(f\"regrade AST: {sorted(missing)} not found\")\n",
     "    for k in missing:\n        found[k], position[k] = ast.Tuple(elts=[], ctx=ast.Load()), 10 ** 9\n"),
    ("ast-unhashable-ok", "Regrade.test_refuses_an_unhashable_key",
     "            try:\n                hash(key)\n            except TypeError:\n                raise Refusal(f\"regrade AST ({where}): an unhashable dict key at line {n.lineno}\") from None\n"
     "            out[key] = _ast_value(v, env, where)\n",
     "            out[repr(key)] = _ast_value(v, env, where)\n"),
    ("ast-ratio-key-default", "Regrade.test_refuses_an_undefined_ratio_key",
     '        if not isinstance(env["RATIO"], dict) or key not in env["RATIO"]:\n'
     '            raise Refusal(f"regrade AST ({where}): RATIO[{key!r}] at line {n.lineno} is not defined")\n'
     '        return env["RATIO"][key]\n', '        return env["RATIO"].get(key)\n'),
    ("ast-constant-any", "Regrade.test_refuses_bytes_ellipsis_and_list",
     "    if isinstance(n, ast.Constant) and isinstance(n.value, (str, int, float, bool, type(None))):\n",
     "    if isinstance(n, ast.Constant):\n"),
    ("imports-regrade", "Regrade.test_a0l_never_imports_regrade",
     '    plain top-level assignment, RATIO\'s before TRUTHS\'s, and no other top-level statement may change it."""\n',
     '    plain top-level assignment, RATIO\'s before TRUTHS\'s, and no other top-level statement may change it."""\n'
     '    sys.path.insert(0, str(REPO / "nd-unfolding"))\n    import fd_f0_regrade  # noqa: F401\n'),
    # the controls, at the start and at the end
    ("no-clean", "Controls.test_clean_refuses_a_dirty_tree",
     '    if not readset.clean(REPO, CLEAN_PATHSPECS):\n        raise Refusal("C-CLEAN: the tree has', '    if False:\n        raise Refusal("C-CLEAN: the tree has'),
    ("no-blind", "Controls.test_blind_refuses_another_amendment", 'raise Refusal(f"C-BLIND: {e}") from None', 'pass'),
    ("clean-pathspecs-widened", "Controls.test_clean_pathspecs_are_the_running_code",
     'CLEAN_PATHSPECS = ("nd-unfolding", AMENDA)', 'CLEAN_PATHSPECS = ("nd-unfolding", AMENDA, "docs/analysis-note")'),
    ("no-pin", "Controls.test_pin_refuses_a_changed_input", 'raise Refusal(f"C-PIN: {e}") from None',
     'text[rel] = rs.read(rel).decode()'),
    ("pin-drops-s5e-candidate", "Controls.test_pin_covers_the_native_install",
     '    "nd-unfolding/s5e_candidate.py": "bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7",\n', ''),
    ("pin-drops-s5e-deform", "Controls.test_pin_covers_the_native_install",
     '    "nd-unfolding/s5e_deform.py": "6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f",\n', ''),
    ("no-cap", "Controls.test_cap_refuses_a_missing_capability", "            if n not in text[rel]:", "            if False:"),
    ("cap-drops-install-schema-needle", "Controls.test_cap_names_install_ratio_truth_schema_check",
     "                                   '        if name == \"ratio_nd\":',\n"
     "                                   'if r is None or r.get(\"schema\") != \"s5e-shape-ratio/1\":'),",
     "                                   '        if name == \"ratio_nd\":'),"),
    ("end-clean-gone", "Controls.test_end_clean_refuses_a_tree_dirtied_during_the_run",
     "    if not readset.clean(REPO, CLEAN_PATHSPECS) or readset.head(REPO) != rs.commit:\n", "    if readset.head(REPO) != rs.commit:\n"),
    ("end-head-gone", "Controls.test_end_head_check_refuses_a_moved_head",
     "    if not readset.clean(REPO, CLEAN_PATHSPECS) or readset.head(REPO) != rs.commit:\n", "    if not readset.clean(REPO, CLEAN_PATHSPECS):\n"),
    ("log-allow-gone", "Controls.test_run_refuses_an_unread_allowlisted_path",
     "    if set(rs.log) != rs.allow or len(rs.log) != len(set(rs.log)):\n", "    if False:\n"),
    ("pin-agreement-gone", "Controls.test_manifest_pin_must_agree_with_regrade", "                if msha != pin:\n",
     "                if False:\n"),
    ("unpinned-with-ratio-ok", "Controls.test_unpinned_truth_with_a_manifest_ratio_is_refused",
     '            elif pin is None and manifest.get(name, (None, None)) != (None, None):\n', "            elif False:\n"),
    ("nominal-manifest-pin-ignored", "Controls.test_nominal_with_a_manifest_ratio_is_rejected",
     "                pin = pin or manifest[name][1]\n", "                pass\n"),
    ("classify-default-native", "Classify.test_table", '        return "ADAPTER-III"\n    return "REJECTED"\n',
     '        return "ADAPTER-III"\n    return "NATIVE"\n'),
    # the read set: allowlist, bypass and outside-repo
    ("allowlist-extra-scan", "Boundary.test_survey_reads_only_manifest_paths", SURVEY_TOP, SURVEY_TOP + '    rs.read("AGENTS.md")\n'),
    ("allowlist-grows", "Boundary.test_static_allowlist_is_exactly_the_pinned_set", ALLOW, ALLOW[:-2] + ', "AGENTS.md"})'),
    ("bypass-direct-read", "Survey.test_no_read_bypasses_readset", RUN_TOP, RUN_TOP + '    (REPO / "AGENTS.md").read_bytes()\n'),
    ("bypass-os-open", "Survey.test_no_read_bypasses_readset", RUN_TOP, RUN_TOP + '    os.open(str(REPO / "AGENTS.md"), os.O_RDONLY)\n'),
    ("bypass-subprocess", "Survey.test_no_read_bypasses_readset", RUN_TOP,
     RUN_TOP + '    subprocess.run(["cat", str(REPO / "AGENTS.md")], capture_output=True)\n'),
    ("outside-direct-ibucov-data", "Survey.test_no_read_bypasses_readset", RUN_TOP,
     RUN_TOP + '    open(os.path.expanduser("~/ibucov-data/mutant-probe"))\n'),
    ("outside-dotdot-allow", "Boundary.test_static_allowlist_paths_are_inside_repo", ALLOW, ALLOW[:-2] + ', "../mutant-probe"})'),
    ("outside-absolute-allow", "Boundary.test_static_allowlist_paths_are_inside_repo", ALLOW, ALLOW[:-2] + ', "/etc/hosts"})'),
]
# one mutant per denylist family: the path is added to the allowlist; readset refuses it at construction, unread
for i, p in enumerate(readset.DENY_PREFIXES):
    probe = p if p.endswith(".md") else p + "mutant-probe.json"
    MUTANTS.append((f"deny-family-{i}:{p.rstrip('/').rsplit('/', 1)[-1]}", f"Boundary.test_allowlist_excludes_deny_family_{i}", ALLOW,
                    ALLOW[:-2] + f', "{probe}"}})'))
# the director (2026-12-02): these kills must come from a test of the boundary itself, not from run() completing.
NO_SURVEY_PASS = {m[0] for m in MUTANTS if m[1].startswith("Boundary.")}
src = (HERE / "a0l.py").read_text()
# v2.3 (the director's rule of 2026-12-04): an infrastructure error is never a verdict. Any errno-bearing OSError line
# ("<Name>: [Errno N] ..."; the test guard raises PermissionError without an errno) or a full disk anywhere in a run's
# output, or a run that did not run exactly the baseline's tests (per pass), is INVALID, and the campaign stops there.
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
PASSES = {"": {}, " [Survey skipped]": {"A0L_NO_SURVEY": "1"}}


def classify(r: subprocess.CompletedProcess, n_base: int, target: str, low=None) -> tuple[str, list]:
    """("KILLED" | "SURVIVED" | "INVALID", failing tests); KILLED only by an assertion FAILURE of the target."""
    rans = re.findall(r"^Ran (\d+) tests?", r.stderr, re.M)    # the LAST tally is this run's own; a child's may be embedded
    if infra(r.stderr) or infra(r.stdout) or not rans or int(rans[-1]) != n_base \
            or (low is not None and low < FLOOR):
        return "INVALID", []
    failed = [f"{c}.{t}" for t, c in re.findall(r"^FAIL: (\w+) \(__main__\.(\w+)\.", r.stderr, re.M)]
    return ("KILLED" if target in failed else "SURVIVED"), failed


def run_tests(module: Path, extra: dict) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(HERE / "test_a0l.py")], capture_output=True, text=True,
                          env={**os.environ, "A0L_MODULE": str(module), "A0L_REPO": REPO, "OPENBLAS_NUM_THREADS": "1",
                               "OMP_NUM_THREADS": "1", **extra})


def campaign(mutants, src: str, td: Path, n_base: dict, runner=run_tests, out=print, watch=None) -> int:
    """Run each mutant (twice for the read-boundary ones); stop at the first INVALID (an OSError while preparing or
    running it counts too). Exit 0 every mutant killed, 1 a survivor or anchor error, 3 stopped INVALID."""
    surv = err = 0
    for name, target, old, new in mutants:
        if src.count(old) != 1:
            out(f"MUTANT {name}: ERROR (anchor count {src.count(old)})"); err += 1; continue
        labels = [""] + ([" [Survey skipped]"] if name in NO_SURVEY_PASS else [])
        for label in labels:
            try:
                m = td / "a0l.py"
                m.write_text(src.replace(old, new))
                r, low = (watch or watched)(runner, m, PASSES[label])
                verdict, failed = classify(r, n_base[label], target, low)
            except (OSError, subprocess.TimeoutExpired) as e:
                verdict, failed, r = "INVALID", [], subprocess.CompletedProcess([], -1, "", f"{type(e).__name__}: {e}")
            if verdict == "INVALID":
                out(f"MUTANT {name}{label}: INVALID (an infrastructure error or an incomplete run: "
                    f"{(r.stderr.strip() or r.stdout.strip()).splitlines()[-1:]})")
                out(f"CAMPAIGN STOPPED at {name}{label}: INVALID; nothing after it is run or credited")
                return 3
            if verdict == "KILLED":
                out(f"MUTANT {name}{label}: KILLED by {target} ({len(failed) - 1} other failing tests)")
            else:
                out(f"MUTANT {name}{label}: SURVIVED (target {target}; failing: {sorted(set(failed))})"); surv += 1
    out(f"MUTANTS {len(mutants)}; not killed by their target: {surv}; anchor errors: {err}")
    return 1 if surv or err else 0


def main() -> int:
    if free_now() < START_GATE:
        print(f"START GATE: {free_now()} bytes free on {WATCH}, below {START_GATE}; refusing to start")
        print("RC=2")
        return 2
    n_base = {}
    with tempfile.TemporaryDirectory() as td:
        b = Path(td) / "a0l.py"
        b.write_text(src)
        for label, extra in PASSES.items():     # v2.3: a baseline per pass, run exactly as the mutants are
            base, low = watched(run_tests, b, extra)
            ran = (re.findall(r"^Ran (\d+) tests?", base.stderr, re.M) or [None])[-1]
            if base.returncode != 0 or not ran or not re.search(r"^OK", base.stderr, re.M) or infra(base.stderr) or low < FLOOR:
                print(f"BASELINE{label}: FAILED (rc {base.returncode}); {base.stderr.strip().splitlines()[-3:]}")
                print("RC=2")
                return 2
            n_base[label] = int(ran)
            print(f"BASELINE{label}: {ran} tests, all OK")
        return campaign(MUTANTS, src, Path(td), n_base)


if __name__ == "__main__":
    sys.exit(main())
