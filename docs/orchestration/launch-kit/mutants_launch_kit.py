#!/usr/bin/env python3
"""Plant one fault at a time in a copy of the kit and show that the named test, run alone, fails.

    python3 -B mutants_launch_kit.py            all, one after the other
    python3 -B mutants_launch_kit.py 04 compare only the faults whose name contains one of the words

The first twelve take out one check of the launcher each (the ten before the connection, the two just before it). Every
one must be caught by that check's own test, not only by the test of the order. The others take out a rule of the text
file, of --check, of the rerun list or of the stand-ins. One line per fault; exit 0 only if every one is caught.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
if str(KIT_DIR) not in sys.path:
    sys.path.insert(0, str(KIT_DIR))
import kit_test_support as kts  # noqa: E402

SHARED, KIT, PKG = "SharedExampleLauncherTests", "WholeRunAndKitTests", "PackageValidationAndCompareTests"
T, K, S, L = "launcher.template", "launch_kit.py", "kit_test_support.py", "example/login.sh.txt"


def one(old: str, new: str):
    def change(text: str) -> str:
        if text.count(old) != 1:
            raise RuntimeError(f"the text to change occurs {text.count(old)} times, not once: {old[:80]!r}")
        return text.replace(old, new)
    return change


def between(start: str, end: str, new: str):
    def change(text: str) -> str:
        if text.count(start) != 1:
            raise RuntimeError(f"the text to change occurs {text.count(start)} times, not once: {start[:80]!r}")
        i = text.index(start)
        return text[:i] + new + text[text.index(end, i):]
    return change


NO_POWER = ("rendered = _load_render_power().apply(text)\n    return re.sub("
            "r'# >>> fleet power predicate:.*?# <<< fleet power predicate\\n', "
            "'PP_MID=/etc/machine-id\\nPP_PSU=/sys/class/power_supply\\npower=\"none\"\\n', rendered, flags=re.S)")

#: (name, file, change, the test that must catch it)
MUTANTS = [
    ("check-01-arguments", K, one('[ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || {', 'true || {'), f"{SHARED}.test_check_01_usage"),
    ("check-02-token-family", T, between('[[ "$TOKEN" =~', "l=$(shasum", ""), f"{SHARED}.test_check_02_token_family"),
    ("check-03-go-sha256", T, between('[ "${l%% *}" = "$GOSHA" ]', '[ ! -e "$STOPFILE" ]', ""), f"{SHARED}.test_check_03_go_names_this_launcher"),
    ("check-04-stop-file", T, between('[ ! -e "$STOPFILE" ]', "SNAPDIR=\n", ""), f"{SHARED}.test_check_04_stop_file"),
    ("check-05-pinned-script", T, one('  [ "${s%% *}" = "$3" ] ||', "  true ||"), f"{SHARED}.test_check_05_script_is_the_pinned_one"),
    ("check-06-power", K, one("return _load_render_power().apply(text)", NO_POWER), f"{SHARED}.test_check_06_power"),
    ("check-07-window", T, between('[ -f "$LOCK" ]', "certleft() {", "lb=2099-01-01T00:00:00Z; fams=-\n"), f"{SHARED}.test_check_07_window"),
    ("check-08-certificate", T, one('[ "$left" -ge $(( WALL + 1800 )) ] ||', "true ||"), f"{SHARED}.test_check_08_certificate"),
    ("check-09-tape-path", T, one('[ "$rc" -eq 1 ] || { echo "REFUSED: blinding', 'true || { echo "REFUSED: blinding'), f"{SHARED}.test_check_09_no_tape_path"),
    ("check-10-bound-files", T, between('if [ "$ARGKIND" = commit ]; then\n  M=$ARG', "GATES=", ""), f"{SHARED}.test_check_10_bound_files_at_m"),
    ("check-11-stop-file-again", T, one('  if [ -e "$STOPFILE" ] || [ -L "$STOPFILE" ]; then', "  if false; then"), f"{SHARED}.test_pre_connect_checks"),
    ("check-12-certificate-again", T, one('[ "$lft" -ge $(( wall + 300 )) ]; }; then', "true; }; then"), f"{SHARED}.test_pre_connect_checks"),
    ("key-time-900", T, one('"$left" -ge $(( WALL + 1800 ))', '"$left" -ge $(( WALL + 900 ))'), f"{SHARED}.test_check_08_certificate"),
    ("stop-file-link", T, one('[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ]', '[ ! -e "$STOPFILE" ]'), f"{SHARED}.test_check_04_stop_file"),
    ("sends-the-original", T, one('step "$X" "$HOST_L" "$RCMD" "$SNAP" "$WALL"', 'step "$X" "$HOST_L" "$RCMD" "$SCRIPT" "$WALL"'), f"{SHARED}.test_a_script_changed_after_the_check_is_not_sent"),
    ("shows-remote-output", T, one("  rc=$?\n  echo \"$rc\" >", "  rc=$?; cat \"$OUT/$so\"\n  echo \"$rc\" >"), f"{SHARED}.test_a_step_sends_the_checked_copy_and_records_itself"),
    ("fetch-list", T, one('[[ "$mb" =~ $MRE ]] &&', "true &&"), f"{SHARED}.test_fetch_pass_check_and_refusals"),
    ("fetch-links", T, one('[ "$ty" = - ] || { fetch_end', 'true || { fetch_end'), f"{SHARED}.test_fetch_pass_check_and_refusals"),
    ("fetch-count", T, one('[ "$said" = "$nm" ] &&', ""), f"{SHARED}.test_fetch_pass_check_and_refusals"),
    ("text-file-unknown-field", K, one("raise PackageError(f\"line {lineno}: unknown field {key!r}\")", "pass"), f"{PKG}.test_package_text_strict_validation"),
    ("text-file-shared-family", K, one("if len(set(families)) != len(families):", "if False:"), f"{PKG}.test_package_text_strict_validation"),
    ("text-file-scripts-contradict", K, one("if got[3] not in known[got[0]]:", "if False:"), f"{PKG}.test_package_text_strict_validation"),
    ("text-file-other-forms", K, one("elif not line.lstrip().startswith(\"#\") and other.search(line):", "elif False:"), f"{PKG}.test_a_setting_has_one_form"),
    ("fetch-result-file", T, one("  printf '%s\\n' \"$2\" > \"$OUT/fetch-result.txt\"", "  true"), f"{SHARED}.test_fetch_pass_check_and_refusals"),
    ("fetch-ignored-by-git", T, one('"$GIT" -C "$ROOT" check-ignore --no-index --stdin', "cat /dev/null"), f"{SHARED}.test_fetch_pass_check_and_refusals"),
    ("compare-deletes-elsewhere", K, one("elif k in FOLDER_KEYS and deletes:", "elif False:"), f"{PKG}.test_compare_refuses_every_other_change"),
    ("compare-remote-base", K, one('tuple(k for k in FOLDER_KEYS if k != "remote_base")', "FOLDER_KEYS"), f"{PKG}.test_compare_refuses_every_other_change"),
    ("compare-unset-memory", K, one("elif k in JOB_SETTINGS and k not in new.names_set:", "elif False:"), f"{PKG}.test_compare_refuses_every_other_change"),
    ("check-says-ok", K, one("            return False, f\"DRIFT", "            return True, f\"DRIFT"), f"{PKG}.test_check_finds_change_in_launcher_pin_or_bound_file"),
    ("compare-reads-the-folder", K, one('return _git(repo, "cat-file", "blob", entry[2].decode())', "return (repo / path).read_bytes()"), f"{PKG}.test_compare_reads_the_commits_not_the_working_folder"),
    ("compare-strict-kinds", K, one("elif not same and ok in BOUND_KINDS:", "elif False:"), f"{PKG}.test_compare_refuses_every_other_change"),
    ("compare-kind-other", K, one("elif not same and ok in BOUND_KINDS:", 'elif not same and ok in BOUND_KINDS and ok != "other":'), f"{PKG}.test_compare_refuses_every_other_change"),
    ("compare-settings-pass", K, one('elif not same and ok in ("settings", "login script", "fetch script"):', 'elif not same and ok == "settings":\n            pass\n        elif not same and ok in ("login script", "fetch script"):'), f"{PKG}.test_compare_refuses_every_other_change"),
    ("compare-scripts-pass", K, one('elif not same and ok in ("settings", "login script", "fetch script"):', 'elif not same and ok == "settings":'), f"{PKG}.test_compare_refuses_every_other_change"),
    ("compare-any-line", K, one('            return f"line {n} is not a permitted setting"', "            continue"), f"{PKG}.test_compare_refuses_every_other_change"),
    ("compare-any-setting", K, one("            if not _permitted_setting(k, ov, nv):", "            if False:"), f"{PKG}.test_compare_refuses_every_other_change"),
    ("compare-foreign-launcher", K, one("fetch, launcher, tuple(stale), ", "fetch, launcher, (), "), f"{PKG}.test_compare_refuses_files_the_kit_did_not_write"),
    ("compare-refuses-rows", K, one('        return new.startswith("mem=")', '        return False and new.startswith("mem=")'), f"{PKG}.test_compare_allows_each_permitted_setting"),
    ("compare-silent-about-unbound", K, one("    lines += warnings\n", "    warnings = []\n"), f"{PKG}.test_compare_warns_about_changed_files_that_are_not_bound"),
    ("compare-exit-code", K, one("return 0 if allowed else 1", "return 0"), f"{PKG}.test_compare_exit_codes"),
    ("job-ignores-the-memory", L, one('--mem="$MEMORY"', "--mem=4G"), f"{SHARED}.test_the_job_gets_the_memory_and_time_of_the_text_file"),
    ("job-ignores-the-time-limit", L, one('--time="$SLURM_TIME_LIMIT"', "--time=00:10:00"), f"{SHARED}.test_the_job_gets_the_memory_and_time_of_the_text_file"),
    ("standin-hold-runs", S, one(' or meta["Reason"] == "JobHeldUser":', ":"), f"{KIT}.test_slurm_standin_holds_and_releases_a_job"),
    ("standin-runs-the-changed-script", S, one('["/bin/bash", str(state_dir / "jobs" / f"{jid}.sh"), ', '["/bin/bash", meta["Script"], '), f"{KIT}.test_slurm_standin_holds_and_releases_a_job"),
    ("standin-leaves-the-rest-running", S, one("        _end_job(mark, proc.pid)\n", "        pass\n"), f"{KIT}.test_slurm_standin_kills_a_run_midway"),
    ("standin-ends-only-the-group", S, one("state, _, _, session = ", "state, _, session, _ = "), f"{KIT}.test_slurm_standin_kills_a_run_midway"),
    ("standin-ends-only-the-session", S, one('(int(session) == sid or want in b"\\0" + (p / "environ").read_bytes())', "int(session) == sid"), f"{KIT}.test_slurm_standin_kills_a_run_midway"),
    ("cleanup-leaves-jobs-running", S, one("        _end_job(_mark(self.slurm))", "        pass"), f"{KIT}.test_cleanup_ends_a_job_left_running"),
    ("standin-ignores-hold-in-the-script", S, one('"JobHeldUser" if "hold" in merged', '"JobHeldUser" if "hold" in opts'), f"{KIT}.test_slurm_standin_holds_and_releases_a_job"),
    ("standin-a-failed-job-counts-as-killed", S, one("proc.wait() == -signal.SIGKILL if", "proc.wait() != 0 if"), f"{KIT}.test_a_job_that_ends_by_itself_was_not_killed"),
    ("standin-a-clean-stop-is-no-kill", S, one("if sig == signal.SIGKILL else alive", "if sig == signal.SIGKILL else proc.wait() != 0"), f"{KIT}.test_slurm_standin_kills_a_run_midway"),
    ("scancel-lets-the-job-run", S, one("                _end_job(_mark(state_dir, jid))\n", ""), f"{KIT}.test_scancel_ends_a_running_job"),
    ("scancel-is-forgotten", S, one('["State"] == "CANCELLED":\n            return', '["State"] == "x":\n            return'), f"{KIT}.test_scancel_ends_a_running_job"),
    ("typed-short-option-passes", S, one("                if short and _SLURM_COMMAND", "                if False and _SLURM_COMMAND"), f"{KIT}.test_a_typed_number_in_place_of_a_setting_is_found"),
    ("standin-too-late-is-fine", S, one("        return 3\n    return 0\n", "        return 0\n    return 0\n"), f"{KIT}.test_slurm_standin_kills_a_run_midway"),
    ("access-times-anywhere", S, one("    if outside and not _in_closed_box():", "    if False:"), f"{KIT}.test_old_access_times_show_a_read"),
    ("access-times-miss-a-read", S, one("if not Path(f).is_file() or Path(f).stat().st_atime_ns != t]", "if not Path(f).is_file()]"), f"{KIT}.test_old_access_times_show_a_read"),
    ("support-second-connection", S, one("        if n > 1:", "        if False:"), f"{KIT}.test_a_second_connection_is_noticed"),
    ("support-real-login", S, one('        if self.ssh_mode == "exec":', "        if False:"), f"{KIT}.test_support_refuses_real_paths_or_ssh_before_start"),
]


def prepare_copy(tmp: Path) -> Path:
    orch = tmp / "repo/docs/orchestration"
    shutil.copytree(KIT_DIR, orch / "launch-kit", ignore=shutil.ignore_patterns("__pycache__"))
    (orch / "fleet-power").mkdir()
    for f in ("render_power.py", "render_portable.py", "power_linux.sh", "portable.sh", "awake_linux.sh", "ledger_linux.sh"):
        shutil.copy2(KIT_DIR.parent / "fleet-power" / f, orch / "fleet-power" / f)
    kts.git(tmp / "repo", "init", "-q", "-b", "main")
    return orch / "launch-kit"


def run_test(kit: Path, *tests: str) -> tuple[bool, str]:
    """(passed, the first FAIL or ERROR line)"""
    r = subprocess.run(["/usr/bin/python3", "-B", str(kit / "test_launch_kit.py"), *tests], capture_output=True, text=True, timeout=300)
    lines = (r.stdout + r.stderr).splitlines()
    first = next((ln for ln in lines if re.match(r"(FAIL|ERROR): ", ln)), "")
    if not any(re.match(r"Ran [1-9]\d* tests? in ", ln) for ln in lines):
        raise RuntimeError("no test ran:\n" + "\n".join(lines[-15:]))
    return r.returncode == 0, first


def main(argv: list[str]) -> int:
    chosen = [m for m in MUTANTS if not argv or any(w in m[0] for w in argv)]
    if not chosen:
        raise SystemExit("no such fault")
    survived = 0
    tmp = Path(kts.mkdtemp("lk-mut-"))
    try:
        kit = prepare_copy(tmp)
        for _, file, change, _ in chosen:   # an outdated fault stops the run at once, not after minutes
            change((kit / file).read_text(encoding="utf-8"))
        ok, first = run_test(kit, *sorted({m[3] for m in chosen}))
        if not ok:
            raise SystemExit(f"the tests fail without any planted fault: {first}")
        for name, file, change, test in chosen:
            keep = (kit / file).read_text(encoding="utf-8")
            (kit / file).write_text(change(keep), encoding="utf-8")
            t0 = time.monotonic()
            ok, first = run_test(kit, test)
            (kit / file).write_text(keep, encoding="utf-8")
            caught = not ok and first.startswith("FAIL: ")   # an ERROR would only show that the copy is broken
            survived += not caught
            print(f"{name}: {'caught' if caught else 'NOT CAUGHT'} by {test.split('.')[1]} ({time.monotonic() - t0:.1f} s)"
                  + ("" if caught else f" {first}"), flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(chosen) - survived} of {len(chosen)} planted faults caught")
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
