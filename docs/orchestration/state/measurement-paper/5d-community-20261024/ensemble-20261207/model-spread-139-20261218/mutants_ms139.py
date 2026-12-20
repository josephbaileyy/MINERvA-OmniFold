#!/usr/bin/env python3
"""Mutants of the model-spread packages' new code (DIR-RULING-MS139-VALIDATION-1218): the 135 fetch's RERUN-CHECK
section (model-spread-b-20261211/fetch_ms.sh, as generated, and make_ms.rerun_rows) and the 139 generator
(model-spread-139-20261218/make_ms139.py). One mutant per refusal, gate and re-binding. The scoring and the clone
are binding-2k's mutants_2k.py's, copied unchanged except where they name its package.

Each run makes ONE `git clone --shared` of this checkout's HEAD into a temporary directory, sparse to the paths the
tests read (the source tree is never written). Each mutant is applied to that clone's copy of its file, the named
test's CLASS runs there (in the test file's own directory) through a unittest result class that records every
test's outcome, and the file is restored. A mutant counts as killed only if:
- its anchor occurs exactly once in its target file (and the mutated .py file compiles);
- its NAMED test reports FAIL (an assertion), not merely some test;
- no test reports ERROR and no line starts with a broken-class name.
The BASELINE (the unmutated clone) must pass every test of each test file first; no SKIP is allowed (the fleet's
numpy interpreter runs the driver, so RerunFetch runs).

    /home/agent/miniconda3/bin/python3 -I -B mutants_ms139.py [--names A,B] OUT.json   (a fleet host; under an ops slot)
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
E = "docs/orchestration/state/measurement-paper/5d-community-20261024"
MSD = f"{E}/ensemble-20261207/model-spread-b-20261211"
D139 = f"{E}/ensemble-20261207/model-spread-139-20261218"
SPARSE = [f"{E}/", "docs/orchestration/state/v2-20261130/eavail139/", "nd-unfolding/ensemble/", "nd-unfolding/pv-ladder/",
          "nd-unfolding/tests/fixtures/e2a1_real/", "docs/orchestration/fleet-power/", "/docs/orchestration/fleet-hosts.txt",
          # the wrapper's UNION_B_FILES (ens_capture imports them) and the deploy file final-members' build hashes; the
          # 2026-12-18T07:55Z slot run's baseline refused without them (ModuleNotFoundError evw5d; setup_salloc_env.sh)
          "nd-unfolding/evw5d/", "nd-unfolding/ess_e/", "/setup_salloc_env.sh"]
BROKEN = re.compile(r"^(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b",
                    re.M)
TARGETS = {"ms": (f"{MSD}/make_ms.py", f"{MSD}/test_ms.py"),
           "ms_sh": (f"{MSD}/fetch_ms.sh", f"{MSD}/test_ms.py"),
           # the same fetch, judged by test_ms139's RealFetch: make_ms139.validation() on what it really prints
           # (mutant run 3 at fefc1625: the fetch printed each run record twice, and the validator refused it)
           "ms_sh139": (f"{MSD}/fetch_ms.sh", f"{D139}/test_ms139.py"),
           "m139": (f"{D139}/make_ms139.py", f"{D139}/test_ms139.py")}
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
    # --- the 135 fetch's RERUN-CHECK, as generated (behaviour on fake PWs with the real wrapper; read r1 B1)
    ("ms_sh", "RR_ONE_FIXED_DIR", "RS=$(date -u +%Y%m%dT%H%M%SZ); RD", "RS=20261218T000000Z; RD",
     "test_a_second_fetch_recomputes_into_a_new_dir_and_leaves_the_first"),
    ("ms_sh", "RR_LINK_FOLLOWED", 'if [ -L "$PW/rerun" ] || { [ -e "$PW/rerun" ]', 'if false || { [ -e "$PW/rerun" ]',
     "test_a_rerun_link_is_a_fetch_error_and_nothing_runs"),
    ("ms_sh", "RR_NO_PRODUCT_CHECK", 'if [ -L "$PW/main/$a/$p" ] || [ ! -f "$PW/main/$a/$p" ]; then', "if false; then",
     "test_an_attempt_without_its_product_is_skipped"),
    ("ms_sh", "RR_SAVED_ROOT", "SAVED=$PW/refs/pscratch/sd/j/josephrb/pv-ladder-20261024/products\n", "SAVED=$PW/refs\n",
     "test_smoke_rerun_passes_and_prints_each_record"),
    ("ms_sh", "RR_MANIFEST_NO_DIGEST", "printf '%s\\t%s\\n' \"$p\" \"$s\" >", "printf '%s\\t%s\\n' \"$p\" \"$a\" >",
     "test_smoke_rerun_passes_and_prints_each_record"),
    ("ms_sh", "RR_NOT_SHOWN", 'for f in "$RD"/*; do { [ -e "$f" ] || [ -L "$f" ]; } && show "$f"; done; fi',
     'for f in "$RD"/*; do { [ -e "$f" ] || [ -L "$f" ]; } && :; done; fi', "test_smoke_rerun_passes_and_prints_each_record"),
    ("ms_sh", "RR_DONE_NOT_SHOWN",
     '    for f in "$PW/main/$a"/RUN-*.done; do { [ -e "$f" ] || [ -L "$f" ]; } && show "$f"; done\n',
     "", "test_smoke_rerun_passes_and_prints_each_record"),
    # the run record is printed ONCE, by the per-attempt loop (mutant run 3: the old RERUN-CHECK print was its second)
    ("ms_sh", "RR_RECORD_NOT_SHOWN", ' "$d"ensemble-union/RUN-*.json "$d"ensemble-union/STOP-*.json', ' "$d"ensemble-union/STOP-*.json',
     "test_smoke_rerun_passes_and_prints_each_record"),
    ("ms_sh", "RR_RECORD_TWICE", '    for f in "$PW/main/$a"/RUN-*.done; do',
     '    for f in "$PW/main/$a"/RUN-*.done "$PW/main/$a"/ensemble-union/RUN-*.json; do',
     "test_smoke_rerun_passes_and_prints_each_record"),
    ("ms_sh139", "RR_RECORD_TWICE_E2E", '    for f in "$PW/main/$a"/RUN-*.done; do',
     '    for f in "$PW/main/$a"/RUN-*.done "$PW/main/$a"/ensemble-union/RUN-*.json; do',
     "test_the_real_fetch_of_a_good_135_run_is_accepted"),
    ("ms_sh139", "RR_DONE_NOT_SHOWN_E2E",
     '    for f in "$PW/main/$a"/RUN-*.done; do { [ -e "$f" ] || [ -L "$f" ]; } && show "$f"; done\n',
     "", "test_the_real_fetch_of_a_good_135_run_is_accepted"),
    ("ms_sh", "RR_EMPTY_RECORD_OK", ' && [ -s "$RD/$a.json" ]', "", "test_an_empty_record_is_a_fetch_error"),
    ("ms_sh", "RR_NO_RECORD_OK", '|| fail "rerun $a rc=$r left no record" ;;', "|| : ;;",
     "test_a_verdict_rc_without_a_record_is_a_fetch_error"),
    ("ms_sh", "RR_COLLISION_REUSED", '|| ! mkdir "$RD"; then', '|| ! mkdir -p "$RD"; then',
     "test_a_same_second_collision_fails_closed"),
    ("ms_sh", "RR_SMOKE_ARM_ROWS", "  smoke) RR=$'ms_tune_v1\\t", "  smoke) RR=$'ms_gibuu\\t",
     "test_the_block_holds_each_kinds_rows_from_its_table"),
    ("ms_sh", "RR_FAIL_IS_ERROR", "      0|9) {", "      0) {", "test_a_product_that_differs_is_a_failed_rerun_not_a_fetch_error"),
    ("ms_sh", "RR_INCOMPLETE_OK", '      *) fail "rerun $a did not complete (rc $r)" ;;\n', "      *) : ;;\n",
     "test_a_comparison_that_did_not_complete_is_a_fetch_error"),
    # --- make_ms.rerun_rows
    ("ms", "ROWS_ANY_REFERENCE", 'if refs != [REF_PREFIX + a["product"]] or not HEX64.fullmatch(', "if not HEX64.fullmatch(",
     "test_a_reference_of_another_product_is_refused"),
    ("ms", "ROWS_ANY_DIGEST", ' or not HEX64.fullmatch(a["reference_tape"]["sha256"]):', ":",
     "test_a_reference_digest_that_is_not_a_sha256"),
    # --- make_ms139: the validation read from the 135 fetch receipt (reads r1 B2/B3, r2 B1-B4)
    ("m139", "P_NO_CONSUME", "            i = j + 2 + size\n            continue\n", "            i = j + 1\n            continue\n",
     "test_a_printed_log_holding_fetch_lines_is_consumed_whole"),
    ("m139", "P_SIZE_OFF", '            if len(body) != size or raw[j + 1 + size:j + 2 + size] != b"\\n":\n', "            if False:\n",
     "test_a_file_section_shorter_than_its_declared_size"),
    ("m139", "P_MALFORMED_OK", '        if line.startswith(b"== FILE "):\n', "        if False:\n", "test_a_malformed_file_header"),
    ("m139", "V_RC_ANY", 'if not head or not tail or tail.group(2) != "0":', "if not head or not tail:",
     "test_a_fetch_that_did_not_end_rc0"),
    ("m139", "V_JOBS_ANYWHERE", "for ln in top[:first]) if m]", "for ln in top) if m]",
     "test_a_main_job_line_inside_a_tail_is_not_the_fetchs"),
    ("m139", "V_ONE_STAMP_OFF", "if len(jobs) != 1 or len(rc_at) != 1 or len(man_at) != 1 or not rc_at[0] < man_at[0]:",
     "if len(jobs) != 1 or not rc_at or len(man_at) != 1:", "test_two_rerun_check_sections"),
    ("m139", "V_STAMP_ANY_TIME", "if not st or not head.group(1) <= iso <= tail.group(1):", "if not st:",
     "test_a_rerun_dir_of_an_earlier_fetch"),
    ("m139", "V_RC_LINES_OFF", "if top[rc_at[0] + 1:man_at[0]] != want:", "if False:",
     "test_a_failed_rerun_line_beside_pass_evidence"),
    ("m139", "V_PASS_OFF", 'doc.get("pass") is True and doc.get("n_checked") == 1', 'doc.get("n_checked") == 1',
     "test_a_rerun_that_failed"),
    ("m139", "V_NCHECKED_OFF", ' and doc.get("n_checked") == 1', "", "test_a_rerun_that_checked_nothing"),
    ("m139", "V_MEMBERSET_OFF", 'and doc.get("member_set") == {"missing": [], "extra": []} ', "",
     "test_a_rerun_with_a_missing_member"),
    ("m139", "V_SAVED_OFF", 'and r.get("saved_sha256") == a["reference_tape"]["sha256"] and r.get("remade_sha256") == remade\n',
     'and r.get("remade_sha256") == remade\n', "test_a_rerun_against_another_reference"),
    ("m139", "V_REMADE_OFF", ' and r.get("remade_sha256") == remade\n', "\n", "test_a_rerun_of_another_product_than_the_listed_one"),
    ("m139", "V_MEMBERS_OFF", 'and r.get("members_equal") is True and r.get("meta_equal_minus_per_run")',
     'and r.get("meta_equal_minus_per_run")', "test_a_rerun_whose_members_differ"),
    ("m139", "V_META_OFF", ' and r.get("meta_equal_minus_per_run") is True\n', "\n", "test_a_rerun_whose_meta_differs"),
    ("m139", "V_PRESENCE_OFF", '            and r.get("per_run_presence_differs") == []\n', "",
     "test_a_rerun_whose_per_run_presence_differs"),
    ("m139", "V_ARRAYS_OFF", "and isinstance(arrays, dict) and arrays and all(v is True for v in arrays.values())",
     "and isinstance(arrays, dict) and arrays", "test_a_rerun_whose_array_differs"),
    ("m139", "V_ARRAYS_EMPTY_OK", "isinstance(arrays, dict) and arrays and all(", "isinstance(arrays, dict) and all(",
     "test_a_rerun_that_compared_no_array"),
    ("m139", "V_PATHS_OFF", 'and isinstance(paths, dict) and all(isinstance(v, dict) and v.get("pass") is True for v in paths.values())',
     "and isinstance(paths, dict)", "test_a_rerun_whose_path_content_failed"),
    ("m139", "V_A3_OFF", 'and isinstance(a3, dict) and "pins_pair" not in a3\n', 'and "pins_pair" not in (a3 or {})\n',
     "test_a_rerun_without_a_comparator_record"),
    ("m139", "V_PINS_PAIR_OK", ' and "pins_pair" not in a3\n', "\n", "test_a_rerun_that_accepted_a_pins_relocation"),
    ("m139", "V_A3_RULES_OFF", 'and all(isinstance(v, dict) and v.get("pass") is True for v in rules))', "and True)",
     "test_a_rerun_whose_comparator_rule_failed"),
    ("m139", "V_CBIND_VALIDATIONS_ONLY", "    for a in rows135:\n        att = a[\"attempt\"]\n",
     "    for a in [r for r in rows135 if r[\"attempt\"] in VALIDATION.values()]:\n        att = a[\"attempt\"]\n",
     "test_a_non_validation_row_that_did_not_reproduce"),
    ("m139", "V_NO_RERUN_SKIPPED", '            raise Refused(f"the 135 fetch lists no {rr} or no {prod}")\n', "            continue\n",
     "test_a_non_validation_row_without_a_rerun_check"),
    ("m139", "V_HASH_OFF", "    if sha(secs[0][2]) != digest:\n", "    if False:\n",
     "test_a_file_section_whose_bytes_are_not_its_digest"),
    ("m139", "V_HEADER_ANY_DIGEST", "    if [(d, n) for d, n, _ in secs] != [(digest, size)]:\n", "    if len(secs) != 1:\n",
     "test_a_file_header_digest_that_is_not_the_manifests"),
    ("m139", "V_SECTIONS_TWICE_OK", "    if [(d, n) for d, n, _ in secs] != [(digest, size)]:\n",
     "    if not secs or {(d, n) for d, n, _ in secs} != {(digest, size)}:\n", "test_a_run_record_printed_twice"),
    ("m139", "V_DONE_AT_LEAST_ONE",
     '        if len(done) != 1 or len([p for p in manifest if p.startswith(pre) and p.endswith(".done")]) != 1:\n',
     "        if len(done) < 1:\n", "test_two_done_markers"),
    ("m139", "V_DONE_ANOTHER_BESIDE", ' or len([p for p in manifest if p.startswith(pre) and p.endswith(".done")]) != 1:', ":",
     "test_a_done_marker_beside_another_main_marker"),
    ("m139", "V_DONE_ANY_JOB", r'-{jobs[0]}-[0-9]+\.done"', r'-[0-9]+-[0-9]+\.done"', "test_a_done_marker_of_the_repeat_job"),
    ("m139", "V_DONE_ANY_PASS", '        pre = f"main/{att}/"\n', '        pre = f"repeat/{att}/"\n',
     "test_a_repeat_pass_done_marker_is_not_the_validation"),
    ("m139", "V_MARKER_VERDICT_OFF", ' or marker.get("verdict") != "PASS"', "", "test_a_done_marker_whose_verdict_is_fail"),
    ("m139", "V_MARKER_RUNREC_OFF", '                or marker.get("run_record") != record\n', "",
     "test_a_done_marker_naming_another_run_record"),
    ("m139", "V_MARKER_PRODUCT_OFF", "                or products.get(a[\"product\"]) != manifest[f\"main/{att}/{a['product']}\"][0]\n", "",
     "test_a_done_marker_of_another_product"),
    ("m139", "V_MARKER_RECORD_OFF", 'or products.get(record) != manifest.get(f"{pre}{record}", (None,))[0] or ', "or ",
     "test_a_done_marker_of_another_run_record"),
    ("m139", "V_RECORD_DIGEST_NONE_OK", ' or not HEX64.fullmatch(products.get(record) or "")', "",
     "test_a_done_marker_and_manifest_without_the_record_digest"),
    ("m139", "V_RECORD_JOB_OFF", 'run.get("slurm_job") != jobs[0] or ', "", "test_a_run_record_of_the_repeat_job"),
    ("m139", "V_RECORD_VERDICT_OFF", ' or run.get("verdict") != "PASS"', "", "test_a_run_record_whose_verdict_is_fail"),
    ("m139", "V_RECORD_NOT_READ", '        run = json.loads(file_section(files, f"{PW135}/{pre}{record}", manifest, f"{pre}{record}"))\n',
     '        run = {"slurm_job": jobs[0], "verdict": "PASS"}\n', "test_a_run_record_not_printed"),
    # --- make_ms139: the rows
    ("m139", "ROLE_ALWAYS_DATA", '        role = "closure" if "--closure" in w else "data"\n', '        role = "data"\n',
     "test_each_row_differs_from_its_135_row_only_where_allowed"),
    ("m139", "NPZ_NOT_REBOUND", '(("--npz", files["npz"]), ("--bkg", files["bkg"]), ("--ratio", ratio))',
     '(("--bkg", files["bkg"]), ("--ratio", ratio))', "test_each_row_differs_from_its_135_row_only_where_allowed"),
    ("m139", "READS_KEEP_135", '            reads={files["npz"][0]: files["npz"][1]["sha256"], files["bkg"][0]',
     '            reads={**a["reads"], files["npz"][0]: files["npz"][1]["sha256"], files["bkg"][0]',
     "test_each_row_differs_from_its_135_row_only_where_allowed"),
    ("m139", "NO_INPUTS_REHASH", "            inputs_sha256={INPUT_MANIFEST.relative_to(REPO).as_posix(): im_sha,\n"
     "                           ROSTER139.relative_to(REPO).as_posix(): roster_sha},\n", "",
     "test_each_row_differs_from_its_135_row_only_where_allowed"),
    ("m139", "HEAD_ANY_REFERENCE", 'if head != want or head[7] != f"{{REF}}/pscratch/sd/j/josephrb/pv-ladder-20261024/products/{a[\'product\']}":',
     "if head != want:", "test_a_135_row_whose_reference_is_another_product"),
    ("m139", "READ_PIN_OFF", 'if (old_path not in a["reads"] or a["reads"][old_path] != old_pin or sum(t == old_path for t in w) != 1\n',
     "if (sum(t == old_path for t in w) != 1\n", "test_a_135_row_whose_read_is_not_at_its_pin"),
    ("m139", "EQ_FORM_OFF", 'if any(t.startswith((opt + "=", pin + "=")) for t in w):', "if False:",
     "test_a_135_row_with_a_second_input_in_the_equals_form"),
    ("m139", "PIN_TWICE_OFF", "\n                or sum(old_pin in t for t in w) != 1):", "):",
     "test_a_135_row_naming_an_input_digest_twice"),
    ("m139", "SMOKE_WAVE_3", '        a["wave"] = 2\n', '        a["wave"] = 3\n', "test_smoke_is_the_two_tune_v1_rows_in_one_wave"),
    ("m139", "PW_OVERLAP_OFF", "    if {m[1] for m in modes.values()} & used or", "    if False and {m[1] for m in modes.values()} & used or",
     "test_a_work_dir_of_the_135_package"),
    # --- make_ms139: the inputs
    ("m139", "CONFIG_CROSSCHECK_OFF", 'if e is None or cfg[role] != {"path": STAGE + name, "sha256": e["sha256"]}:',
     "if e is None:", "test_a_config_that_names_another_npz_digest"),
    ("m139", "RECEIPTS_AGREE_OFF", "    if local != remote:\n", "    if False:\n", "test_ratio_receipts_that_differ"),
    ("m139", "MANIFEST_ALL_RATIOS", "*(ratios[v][1] for v in sorted(set(used)))", "*(ratios[v][1] for v in sorted(ratios))",
     "test_check_is_clean_and_nothing_can_launch"),
    # --- make_ms139: nothing launches without the receipt
    ("m139", "NO_LAUNCH_GUARD", "        if present:\n            print(f\"model-spread-139: REFUSED",
     "        if False:\n            print(f\"model-spread-139: REFUSED", "test_a_job_file_without_validation_is_refused"),
]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(cdir, test, res, only=None):
    """``test`` is repository-relative; it runs in its own directory of the clone, as `python3 -I -B test_x.py`."""
    if res.exists():
        res.unlink()
    t = cdir / test
    argv = [sys.executable, "-I", "-B", "-c", WRAPPER, t.stem, only or "", str(res)]
    p = subprocess.run(argv, cwd=t.parent, capture_output=True, text=True)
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
    rec = {"schema": "model-spread-139-mutation/1", "head": head, "names": names, "harness_sha256": sha(Path(__file__)),
           "files": {}, "baseline": {}, "mutants": []}
    with tempfile.TemporaryDirectory(prefix="ms139-mut-") as td:
        clone = Path(td) / "clone"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(top), str(clone)], check=True)
        subprocess.run(["git", "-C", str(clone), "sparse-checkout", "set", "--no-cone", *SPARSE], check=True)
        subprocess.run(["git", "-C", str(clone), "checkout", "-q", "--detach", head], check=True)
        cdir = clone
        rec["files"] = {f: sha(cdir / f) for t in TARGETS.values() for f in t}   # the clone's bytes (read r2)
        rec["allowed_skips"] = []
        RES = Path(td) / "results.json"
        baseline, ok = {}, True
        for test in sorted({t[1] for t in TARGETS.values()}):
            rc, output, res = run(cdir, test, RES)
            baseline[test] = res
            skipped_ok = []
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
