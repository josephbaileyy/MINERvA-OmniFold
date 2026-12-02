"""Mutants for a0l.py v2: each mutates a copy outside the repository, runs test_a0l.py on it (A0L_MODULE, A0L_REPO), and
is KILLED only if its named target test (Class.method) fails. Exact-count anchors; exit 0 only if every mutant is killed.
Banned or outside paths in mutants are never read: readset refuses them before git or the filesystem is touched, and
the direct-read guard raises before open() runs. Needs a clean tree."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                      check=True).stdout.strip()
sys.path.insert(0, str(HERE.parent / "manifest"))
import readset  # noqa: E402  (only for the denylist families below)

ALLOW = "STATIC_ALLOW = frozenset({AMENDMENT, readset.MANIFEST_REL, *CODE_PINS})"
SURVEY_TOP = "    by_name = {t[\"name\"]: t for t in regrade.TRUTHS}\n"
RUN_TOP = "    rs = readset.ReadSet(REPO, readset.head(REPO), STATIC_ALLOW)\n"
MUTANTS = [
    ("native-any-schema", "Classify.test_table", 'if model == "ratio_nd" and schema == NATIVE_SCHEMA:', 'if model == "ratio_nd":'),
    ("eavail-native", "Classify.test_table", 'if (model, schema) == ADAPTER_I:\n        return "ADAPTER-I"',
     'if (model, schema) == ADAPTER_I:\n        return "NATIVE"'),
    ("unknown-as-native", "Classify.test_table", 'if not found:\n        return "UNKNOWN-NOT-COMMITTED"',
     'if not found:\n        return "NATIVE"'),
    ("adapter2-any", "Classify.test_table", 'if model == "f4" and schema in ADAPTER_II_SCHEMAS:', 'if model == "f4":'),
    ("nominal-with-pin-native", "Classify.test_table", 'return "REJECTED" if pinned or found else "NATIVE"', 'return "NATIVE"'),
    ("family-unknown-counts", "Family.test_status",
     'if "UNKNOWN-NOT-COMMITTED" in v:\n        return "NO-NATIVE-MEMBER-UNLESS-UNKNOWN-RESOLVES"',
     'if "UNKNOWN-NOT-COMMITTED" in v:\n        return "HAS-NATIVE-MEMBER"'),
    ("build-drops-gibuu-a7", "Family.test_build_set_is_the_amendments", '"GiBUU": ("stage0c_gibuu", "A7_gibuu")',
     '"GiBUU": ("stage0c_gibuu",)'),
    ("family-swap-w1-w2", "Survey.test_full_result",
     '"GENIE": ("nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv"),\n         "NuWro": ("W1", "W3",',
     '"GENIE": ("nominal", "A7_mnvtune", "W1", "A7_genie_mec", "A7_genie_cv"),\n         "NuWro": ("W2", "W3",'),
    ("closure-pin-floor", "Spec.test_real_regrade_mapping", 'return "closure", ratio[entry["name"]]',
     'return "closure", ratio.get("floor", "x")'),
    ("sums-first-line", "Lookup.test_sums_name_resolves_closure_and_floor",
     "        if sha == pin:\n            return name.removeprefix(\"./\")", "        return name.removeprefix(\"./\")"),
    ("no-clean", "Controls.test_clean_refuses_a_dirty_tree",
     '    if not readset.clean(REPO):\n        raise Refusal("C-CLEAN: the tree has', '    if False:\n        raise Refusal("C-CLEAN: the tree has'),
    ("no-blind", "Controls.test_blind_refuses_another_amendment", 'raise Refusal(f"C-BLIND: {e}") from None', 'pass'),
    ("no-pin", "Controls.test_pin_refuses_a_changed_input", 'raise Refusal(f"C-PIN: {e}") from None', 'continue'),
    ("pin-drops-s5e-deform", "Controls.test_pin_covers_the_native_install",
     '    "nd-unfolding/s5e_deform.py": "6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f",\n', ''),
    ("no-cap", "Controls.test_cap_refuses_a_missing_capability", "            if n not in text[rel]:", "            if False:"),
    ("cap-drops-install-schema-needle", "Controls.test_cap_names_install_ratio_truth_schema_check",
     "                                   '        if name == \"ratio_nd\":',\n"
     "                                   'if r is None or r.get(\"schema\") != \"s5e-shape-ratio/1\":'),",
     "                                   '        if name == \"ratio_nd\":'),"),
    # the read set: allowlist, bypass and outside-repo
    ("allowlist-extra-scan", "Boundary.test_survey_reads_only_manifest_paths", SURVEY_TOP, SURVEY_TOP + '    rs.read("AGENTS.md")\n'),
    ("allowlist-grows", "Boundary.test_static_allowlist_is_exactly_the_pinned_set", ALLOW, ALLOW[:-2] + ', "AGENTS.md"})'),
    ("bypass-direct-read", "Survey.test_no_read_bypasses_readset", RUN_TOP, RUN_TOP + '    (REPO / "AGENTS.md").read_bytes()\n'),
    ("outside-direct-ibucov-data", "Survey.test_no_read_bypasses_readset", RUN_TOP,
     RUN_TOP + '    open(os.path.expanduser("~/ibucov-data/mutant-probe"))\n'),
    ("outside-via-readset", "Boundary.test_survey_reads_only_manifest_paths", SURVEY_TOP, SURVEY_TOP + '    rs.read("~/ibucov-data/mutant-probe")\n'),
    ("outside-dotdot-allow", "Boundary.test_static_allowlist_paths_are_inside_repo", ALLOW, ALLOW[:-2] + ', "../mutant-probe"})'),
    ("outside-absolute-allow", "Boundary.test_static_allowlist_paths_are_inside_repo", ALLOW, ALLOW[:-2] + ', "/etc/hosts"})'),
]
# one mutant per denylist family: the path is added to the allowlist; readset refuses it at construction, unread
for i, p in enumerate(readset.DENY_PREFIXES):
    probe = p if p.endswith(".md") else p + ("mutant-probe.json" if p.endswith("/") else "mutant-probe.json")
    MUTANTS.append((f"deny-family-{i}:{p.rstrip('/').rsplit('/', 1)[-1]}", f"Boundary.test_allowlist_excludes_deny_family_{i}", ALLOW,
                    ALLOW[:-2] + f', "{probe}"}})'))

# the director (2026-12-02): these kills must come from a test of the boundary itself, not from run() completing. Each is
# run twice: normally, and with the Survey class skipped (A0L_NO_SURVEY=1); the target must fail in both.
NO_SURVEY_PASS = {m[0] for m in MUTANTS if m[1].startswith("Boundary.")}
src = (HERE / "a0l.py").read_text()
surv = err = 0
with tempfile.TemporaryDirectory() as td:
    for name, target, old, new in MUTANTS:
        if src.count(old) != 1:
            print(f"MUTANT {name}: ERROR (anchor count {src.count(old)})"); err += 1; continue
        m = Path(td) / "a0l.py"; m.write_text(src.replace(old, new))
        passes = [("", {})] + ([(" [Survey skipped]", {"A0L_NO_SURVEY": "1"})] if name in NO_SURVEY_PASS else [])
        for label, extra in passes:
            r = subprocess.run([sys.executable, "-I", str(HERE / "test_a0l.py")], capture_output=True, text=True,
                               env={**os.environ, "A0L_MODULE": str(m), "A0L_REPO": REPO, "OPENBLAS_NUM_THREADS": "1",
                                    "OMP_NUM_THREADS": "1", **extra})
            failed = [f"{c}.{t}" for t, c in re.findall(r"^(?:FAIL|ERROR): (\w+) \(__main__\.(\w+)\.", r.stderr, re.M)]
            if target in failed:
                print(f"MUTANT {name}{label}: KILLED by {target} ({len(failed) - 1} other failing tests)")
            else:
                print(f"MUTANT {name}{label}: SURVIVED (target {target}; failing: {sorted(set(failed))})"); surv += 1
print(f"MUTANTS {len(MUTANTS)}; not killed by their target: {surv}; anchor errors: {err}")
sys.exit(1 if surv or err else 0)
