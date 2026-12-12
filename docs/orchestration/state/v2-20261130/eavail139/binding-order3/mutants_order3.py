#!/usr/bin/env python3
"""Mutants of the order 3 package: one per STOP, refusal and fail-closed gate of the stage script, the driver, the job
script and the two connects. The scoring is binding 3's (named-target).

Each run makes ONE `git clone --shared` of this checkout's HEAD into a temporary directory, sparse to the paths the
tests read (the source tree is never written; a test that needs a missing file fails the control). Each mutant is
applied to that clone's copy of its file, the target's test file runs there through a unittest result class that
records every test's outcome, and the file is restored. A mutant counts as killed only if:
- its anchor occurs exactly once in its target file (and a mutated .py file compiles);
- its NAMED test reports FAIL (an assertion), not merely some test;
- no test reports ERROR and no line starts with a broken-class name.
The control (the unmutated clone) must pass every test of each target first.

Targets: stage (eav139_order3_stage.sh; its tests need GNU tar/stat and O_NOATIME: run on the VM), build
(eav139_order3_build.py), sbatch (eav139_order3.sbatch), both with test_eav139_order3_build.py (VM or laptop); connect
(the two generated connects, test_connect_order3.py: macOS only, the laptop under an ops slot). For the connect target
only the named test's CLASS runs per mutant (the whole file is 90 s); its control runs the whole file.

    mutants_order3.py [--discover] [--only stage,build,sbatch|connect] OUT.json
exit 0 only if every control passes and every selected mutant is killed.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = "docs/orchestration/state/v2-20261130/eavail139/binding-order3"
E = "docs/orchestration/state/v2-20261130/eavail139"
SPARSE = [f"{B}/", f"{E}/binding3/", f"{E}/scoping-order3/", f"{E}/binding-u1/", "3d-unfolding/genie/",
          "3d-unfolding/unfold_3d_omnifold_unbinned.py", "nd-unfolding/s5p_mc_truth_pred.py",
          "docs/orchestration/state/s5p/gen5d/", "reproduction/s5p/reports/",
          "docs/orchestration/state/2d-closeout/preservation-20261014/outputs/showquota_hpss.txt"]
BROKEN = re.compile(r"^(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b",
                    re.M)
TARGETS = {"stage": ("eav139_order3_stage.sh", "test_eav139_order3_stage.py"),
           "build": ("eav139_order3_build.py", "test_eav139_order3_build.py"),
           "sbatch": ("eav139_order3.sbatch", "test_eav139_order3_build.py"),
           "stagec": ("eav139_order3_stage_connect.sh", "test_connect_order3.py"),
           "jobc": ("eav139_order3_connect.sh", "test_connect_order3.py")}
GROUPS = {"stage": ["stage"], "build": ["build"], "sbatch": ["sbatch"], "connect": ["stagec", "jobc"]}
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
L = unittest.defaultTestLoader
suite = L.loadTestsFromName(sys.argv[2], t) if sys.argv[2] else L.loadTestsFromModule(t)
r = unittest.TextTestRunner(resultclass=R, verbosity=0).run(suite)
json.dump(res, open(sys.argv[3], "w"))
sys.exit(0 if r.wasSuccessful() else 1)
"""

M = [
    # --- the stage script (condition (1): the tar's own digest first; named members only; no abs/../links)
    ("stage", "TAR_SHA_OFF", '[ "${s:0:64}" = "$TAR_SHA" ] || { rm', 'true || { rm',
     "test_a_wrong_tar_digest_stops_before_extracting"),
    ("stage", "MEMBER_LINK_OFF", "        if m.issym() or m.islnk() or not (m.isreg() or m.isdir()):",
     "        if False:", "test_a_link_member_anywhere_stops"),
    ("stage", "MEMBER_DOTDOT_OFF", '        if n.startswith("/") or any(c == ".." for c in n.split("/")):',
     '        if n.startswith("/"):', "test_a_dotdot_member_stops"),
    ("stage", "MEMBER_ABS_OFF", '        if n.startswith("/") or any(c == ".." for c in n.split("/")):',
     '        if any(c == ".." for c in n.split("/")):', "test_an_absolute_member_stops"),
    ("stage", "NAMED_MISSING_OFF", "if bad or miss:", "if bad:", "test_a_named_member_absent_from_the_archive_stops"),
    ("stage", "SUMS_OFF", '( cd "$ROOT" && sha256sum --strict -c "$I/sums.sha256" )',
     '( cd "$ROOT" && sha256sum -c "$I/sums.sha256" | sed "s/: FAILED$/: OK/" )',
     "test_a_member_off_its_digest_stops"),
    ("stage", "LIST_SHA_OFF", '[ "${s:0:64}" = "$w" ] || bail "$n is ${s:0:64}, not $w"', "true",
     "test_a_list_off_its_sha_stops"),
    ("stage", "LIST_PLAIN_OFF", "bad = [m for m in mem if not plain(m)]", "bad = []",
     "test_a_dotdot_list_entry_stops"),
    ("stage", "LOGIN_OFF", 'case "$(hostname -s)" in login[0-9][0-9]) ;;', 'case x in x) ;;',
     "test_not_a_login_node_stops"),
    ("stage", "ROOT_PATTERN_OFF", '[[ "$ROOT" =~ ^/pscratch/sd/j/josephrb/eav139-order3-20[0-9]{2}[01][0-9][0-3][0-9]$ ]]',
     '[[ "$ROOT" =~ ^/ ]]', "test_a_root_outside_the_pattern_stops"),
    ("stage", "HSI_STDIN", 'hsi -q "get $T : $HTAR" < /dev/null', 'hsi -q "get $T : $HTAR"',
     "test_hsi_and_tar_never_read_the_script_from_stdin"),
    ("stage", "REFS_NOATIME_OFF", "os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW", "os.O_RDONLY | os.O_NOFOLLOW",
     "test_originals_keep_their_atime"),
    ("stage", "REFS_DIGEST_OFF", '        if t["sha256"] != want:', "        if False:",
     "test_a_missing_original_uses_a_fallback_with_the_digest"),
    ("stage", "REFS_GONE_OFF", "if gone:\n    sys.exit(", "if False:\n    sys.exit(",
     "test_a_reference_with_no_good_copy_stops_before_hpss"),
    ("stage", "REFS_LINK_OFF", 'or os.path.realpath(src) != src:', ':', "test_a_symlinked_source_is_refused"),
    # --- the driver (C-ORIGINALS, C-INPUT, C-WRITE)
    ("build", "GUARD_OFF", '            if (p == pre or p.startswith(pre + "/")) and not',
     '            if False and (p == pre or p.startswith(pre + "/")) and not',
     "test_an_original_is_refused_and_staged_a1_and_outside_files_open"),
    ("build", "GUARD_NO_REALPATH", "                p = os.path.realpath(os.fsdecode(t))",
     "                p = os.path.abspath(os.fsdecode(t))", "test_a_symlink_inside_new_to_an_original_is_refused"),
    ("build", "GUARD_A1_ALWAYS", "                    and p not in allow:",
     '                    and p not in allow and not p.endswith("of_inputs_5d_v2.npz"):',
     "test_a1_is_allowed_only_when_named"),
    ("build", "EXEC_NO_GUARD", "    guard(new, allow)\n    sys.argv = [script, *args]", "    sys.argv = [script, *args]",
     "test_exec_mode_runs_a_script_under_the_guard"),
    ("build", "OUT_UNDER_OFF", '            if not under(o, new):\n                raise Stop(f"{name}: output',
     '            if False:\n                raise Stop(f"{name}: output', "test_an_output_outside_new_stops"),
    ("build", "OVERWRITE_OFF", "            if os.path.exists(o):", "            if False:",
     "test_an_existing_output_is_not_overwritten"),
    ("build", "RC_OFF", "        if rc != 0 or missing:", "        if missing:", "test_a_nonzero_rc_stops"),
    ("build", "MISSING_OFF", "        if rc != 0 or missing:", "        if rc != 0:", "test_a_missing_output_stops"),
    ("build", "VERIFY_OFF", '        if got != x["sha256"]:\n            bad.append(p)', '        if False:\n            bad.append(p)',
     "test_a_changed_staged_file_stops"),
    ("build", "VERIFY_CNULL_OFF", '    for x in doc["inputs"] + list(doc["cnull"].values()):\n        p = at(new, x)',
     '    for x in doc["inputs"]:\n        p = at(new, x)', "test_a_changed_cnull_ref_stops"),
    ("build", "SCHEMA_OFF", '    if doc.get("schema") != "eav139-order3-inputs/2":', "    if False:",
     "test_schema_1_is_refused"),
    ("build", "CHECK_NEW_SLASH_OFF", ' and "/" not in rest and', " and", "test_new_must_be_an_order3_dir"),
    ("build", "REDIRECT_PATHS_OFF", '        if not (under(p, new) or p.startswith("/cvmfs/")):', "        if False:",
     "test_a_new_module_path_global_would_be_seen"),
    ("build", "REDIRECT_FLUX_OFF", '    if gfr.DEFAULTS["gibuu_flux"] != entry(doc, "GiBUU flux (CVMFS)")["at"]:',
     "    if False:", "test_a_wrong_cvmfs_flux_refuses"),
    ("build", "REDIRECT_NUWRO_SUPP_ORIGINAL",
     '"nuwro": f"{new}/gen5d_fluxfix/supp/nuwro/nuwro_supp_flat5d.root"}',
     '"nuwro": f"{P}/{S5P_REL}/gen5d_fluxfix/supp/nuwro/nuwro_supp_flat5d.root"}',
     "test_the_real_modules_read_only_staged_copies"),
    ("build", "PLAN_GENIE_ORIGINAL", 'args = ["--generator", g, "--genie-dir", G,',
     'args = ["--generator", g, "--genie-dir", f"{P}/{G_REL}",', "test_builds_read_the_staged_genie_dir"),
    ("build", "RECEIPT_STAGED", 'for d in ("gen5d", "gen5d_fluxfix") for p in Path(new, d).rglob("*.npz")',
     'for d in ("gen5d", "gen5d_fluxfix", "staged") for p in Path(new, d).rglob("*.npz")',
     "test_the_receipt_omits_staged_npz"),
    # --- the job script
    ("sbatch", "QOS_REGULAR", "#SBATCH -q debug", "#SBATCH -q regular", "test_the_job_is_one_debug_node_for_30_min"),
    ("sbatch", "GS_ORIGINAL", "GS=$NEW/staged/MINERvA-OmniFold/3d-unfolding/genie",
     "GS=/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie",
     "test_c_originals_the_job_names_no_original_root"),
    ("sbatch", "VERIFY_AFTER_OFF",
     '  "${DRV[@]}" verify --inputs "$NEW/inputs.json" --new "$NEW" --tree "$T" --tag after || exit 3\n', "",
     "test_the_driver_runs_verify_before_build_verify_after"),
    ("sbatch", "CNULL_SUPP_OFF",
     '[ "$(sha256sum cnull_supp.root | cut -c1-64)" = "$REF_SUPP" ] || { echo "[STOP] C-NULL FAIL supp', 'true || { echo "[STOP] C-NULL FAIL supp',
     "test_cnull_compares_both_files_to_the_inputs_refs"),
    # --- the stage connect
    ("stagec", "PREFLIGHT_HOST_ANY", 'host = [l.strip() for l in t if re.fullmatch(r"login\\d\\d", l.strip())]',
     'host = [l.strip() for l in t[:1]]', "test_preflight_not_a_login_node"),
    ("stagec", "PREFLIGHT_SIZE_OFF", 'if len(row) != 1 or row[0][4] != sys.argv[3]:', "if len(row) != 1:",
     "test_archive_size_or_listing_wrong"),
    ("stagec", "PREFLIGHT_TOOL_OFF", 'if len(host) != 1 or any(l.startswith(("NO-TOOL", "ROOT-EXISTS")) for l in t):',
     "if len(host) != 1:", "test_preflight_missing_tool"),
    ("stagec", "STAGE_RC_IGNORED", 'if [ -s "$OUT/STOP-LINES.txt" ] || [ "$src" != 0 ]; then',
     'if [ -s "$OUT/STOP-LINES.txt" ]; then', "test_stage_nonzero_without_stop_line"),
    ("stagec", "PASS_COUNT_OFF", "[ \"$(grep -c '^STAGE PASS ' \"$OUT/stage.out\")\" = 1 ] || refuse 7",
     "true || refuse 7", "test_stage_pass_line_count"),
    ("stagec", "PASS_FILE_OFF", "    || refuse 7 \"STAGE-PASS.txt does not say STAGE PASS\"", "    || true",
     "test_stage_pass_file_not_pass"),
    ("stagec", "REFS_COUNT_OFF", 'ok = len(rows) == 8 and all("copied_from" in x for x in rows)', "ok = True",
     "test_refs_not_all_copied"),
    ("stagec", "STAGE_LOGIN_ENV_TO_RB", 'ssh_live "$HOST" "bash -s -- $ROOT', 'ssh_live "$HOST" "${RB[*]} bash -s -- $ROOT',
     "test_call_order_and_environments"),
    ("stagec", "STAGE_STDIN_OTHER", '$HTAR" < "$STAGE" >', '$HTAR" < "$R/$B/stage-members.txt" >', "test_good_stage"),
    ("stagec", "MKROOT_P", "mkdir -m 700 $ROOT; test ! -L $ROOT;", "mkdir -p -m 700 $ROOT; test ! -L $ROOT;",
     "test_call_order_and_environments"),
    # --- the job connect
    ("jobc", "STAGE_PASS_UNCHECKED", "grep -qx 'STAGE PASS' $ROOT/STAGE-PASS.txt; \\", "true; \\",
     "test_call_order_and_scope"),
    ("jobc", "QOS_ANY", 'and rows[0][6] == "debug" and', "and", "test_wrong_qos_or_state"),
    ("jobc", "PASS_LINES_ANY", '[ "$(grep -c "$l" "$OUT/job.out")" = 1 ] || refuse 7', 'grep -q "$l" "$OUT/job.out" || refuse 7',
     "test_pass_lines_exactly_once"),
    ("jobc", "VERIFY_ROWS_OFF", 'or any(r.get("got") != r.get("want") for r in v["rows"]):', ":",
     "test_verify_not_clean"),
    ("jobc", "PHI_OFF", 'if prods.get(root + "/gen5d_fluxfix/phi_t.npz") != phi:', "if False:", "test_phi_t_digest"),
    ("jobc", "PRODUCTS_OFF", "if miss:\n    bad.append(", "if False:\n    bad.append(", "test_missing_product"),
    ("jobc", "TAR_TOP_ANY", "or not (n in TOP if \"/\" not in n else n.split(\"/\")[0] in DIRS) \\", "\\",
     "test_tar_members_refused"),
    ("jobc", "INPUTS_SHA_OFF", "want[inp] = insha", "want[inp] = got.get(inp)", "test_remote_digest_mismatch"),
    ("jobc", "PURGE_STAGED_OFF", 'ps |= {root + "/" + x["at"] for x in d["inputs"] + list(d["cnull"].values()) if x["stage"] in ("hpss", "scratch")}',
     "ps |= set()", "test_purge_listing_names_exactly_the_reused_inputs"),
    ("jobc", "FENCE_RECHECK_OFF", "  squeue_fence -2                       # read b3-p-r1", "  :                                    # read b3-p-r1",
     "test_fence"),
]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(cdir, test, res, only=None):
    """Run a test file (or one class of it) inside the clone's package dir; return rc, output, {test: outcome}.
    The outcomes go to ``res``, outside the clone."""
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
    discover = "--discover" in argv
    argv = [a for a in argv if a != "--discover"]
    only = ["stage", "build", "sbatch"]
    if argv[:1] == ["--only"]:
        only = [t for g in argv[1].split(",") for t in GROUPS[g]]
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
    mutants = [m for m in M if m[0] in only]
    rec = {"schema": "eav139-order3-mutation/1", "head": head, "harness_sha256": sha(Path(__file__)), "targets": only,
           "files": {f: sha(HERE / f) for t in only for f in TARGETS[t]}, "controls": {}, "mutants": []}
    with tempfile.TemporaryDirectory(prefix="o3-mut-") as td:
        clone = Path(td) / "clone"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(top), str(clone)], check=True)
        subprocess.run(["git", "-C", str(clone), "sparse-checkout", "set", "--no-cone", *SPARSE], check=True)
        subprocess.run(["git", "-C", str(clone), "checkout", "-q", "--detach", head], check=True)
        cdir = clone / B
        RES = Path(td) / "results.json"
        GIT = ["git", "-C", str(clone), "-c", "user.name=mutant", "-c", "user.email=mutant@invalid", "-c",
               "core.hooksPath=/dev/null"]
        controls, ok = {}, True
        for test in sorted({TARGETS[t][1] for t in only}):
            rc, output, res = run(cdir, test, RES)
            controls[test] = res
            not_ok = sorted(k for k, v in res.items() if v != "ok")
            rec["controls"][test] = {"rc": rc, "tests": len(res), "not_ok": not_ok,
                                     "tail": output.splitlines()[-3:]}
            print(f"control {test}: rc={rc} tests={len(res)} not_ok={not_ok}", flush=True)
            if rc != 0 or not res or not_ok:
                ok = False
        if not ok:
            out.write_text(json.dumps(rec, indent=1) + "\n")
            print("a control failed", file=sys.stderr)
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
            elif not discover and target not in controls[test]:
                v, why = "INVALID", f"no test named {target}"
            mt = text.replace(old, new, 1)
            if v is None and src.endswith(".py"):
                try:
                    compile(mt, src, "exec")
                except SyntaxError as e:
                    v, why = "INVALID", f"does not compile: {e}"
            if v is None:
                (cdir / src).write_text(mt)
                connect = t in ("stagec", "jobc")
                try:
                    if connect:   # the harness runs the connect from a clean clone at HEAD: commit it (local, temporary)
                        subprocess.run(GIT + ["commit", "-q", "-a", "-m", f"mutant {name}"], check=True)
                    rc, output, res = run(cdir, test, RES, only=cls if connect else None)
                finally:
                    if connect:
                        subprocess.run(GIT + ["checkout", "-q", "--detach", head], check=True)
                    (cdir / src).write_text(text)
                b = BROKEN.search(output)
                fails = sorted(k for k, x in res.items() if x == "FAIL")
                errors = sorted(k for k, x in res.items() if x == "ERROR")
                if discover:
                    v, why = "DISCOVERED", {"FAIL": fails, "ERROR": errors}
                elif rc == 0:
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
