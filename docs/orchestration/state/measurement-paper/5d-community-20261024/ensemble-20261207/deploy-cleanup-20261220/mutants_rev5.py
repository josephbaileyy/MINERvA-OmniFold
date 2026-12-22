"""Rev 5 mutants (the outside review of #2519: D2, D4, D6, D10, D11), rev 4's 14 again on the rev-5 scripts, and rev 9's
eight of the write-permission check (L1-L8).
Run: python3 -B mutants_rev5.py <empty scratch dir>. It copies this package and arrays-a's launcher there and never edits
the tracked files. A mutant is KILLED only if the suite reaches its "Ran N tests" line with the baseline's N and a FAIL or
ERROR names a test (review D13: a run that cannot start is INVALID, not a kill). Each rev-5 mutant must be killed by
the test named for it. A mutated launcher or script gets its pins and committed diff refilled first, so the pin test
cannot be what kills it."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = Path(sys.argv[1]).resolve()
assert S.is_dir() and not any(S.iterdir()), f"{S} must be an empty dir"
P, A = S / "deploy-cleanup-20261220", S / "arrays-a-20261210"
shutil.copytree(HERE, P, ignore=shutil.ignore_patterns("__pycache__"))
A.mkdir()
shutil.copy2(HERE.parent / "arrays-a-20261210/connect_arrays_a.sh", A)
D, C, LS = "delete_deploy.sh", "connect_cleanup.sh", "list_deploy.sh"
orig = {f: (P / f).read_text() for f in (D, C, LS)}
FS = "git -c core.hooksPath=/dev/null -c core.fsmonitor=false -C \"$1\" "
NOFS = "git -c core.hooksPath=/dev/null -C \"$1\" "
GUARD = """while IFS='|' read -r PW M PRODS; do keep_guard "$PW"; keep_guard "$PW/deploy"; done <<< "$ROWS"\n"""
RC = '  echo "$rc" > "$OUT/$x-rc.txt"'
tail = orig[C][orig[C].index(RC + " || "):].split("\n")[0]
# name: (file, old, new, the test that must kill it, or None for any)
MUTS = {
    "R1 D2 no KEEP-resolves-inside case": (D, '    case "$rk" in "$rp"/*) stop "KEEP: KEEP $k resolves inside $p" ;; esac\n', "",
                                           "test_a_keep_that_resolves_inside_a_row_refuses"),
    "R2 D4 an unresolvable KEEP is skipped": (D, 'rk=$(resolve "$k") || stop "KEEP: KEEP $k cannot be resolved"', 'rk=$(resolve "$k") || continue',
                                              "test_a_keep_that_cannot_be_resolved_refuses"),
    "R3 D4 an unresolvable row keeps its own name": (D, 'rp=$(resolve "$p") || stop "KEEP: $p cannot be resolved"', 'rp=$(resolve "$p") || rp=$p',
                                                     "test_a_row_that_cannot_be_resolved_refuses_in_the_guard"),
    "R4 D4 any realpath error counts as absent": (D, '[[ $r == *": No such file or directory" ]] && [ ! -e "$1" ]', '[ ! -e "$1" ]',
                                                  "test_a_keep_behind_an_unsearchable_directory_refuses"),
    "R5 D4 a dangling link counts as absent": (D, ' && [ ! -e "$1" ] && [ ! -L "$1" ]\n', ' && [ ! -e "$1" ]\n',
                                               "test_a_keep_that_cannot_be_resolved_refuses"),
    "R6 D6 status without fsmonitor=false": (D, FS + "status", NOFS + "status", "test_a_repository_fsmonitor_never_runs"),
    "R7 D6 rev-parse without fsmonitor=false": (D, FS + "rev-parse", NOFS + "rev-parse", "test_every_git_call_disables_hooks_and_fsmonitor"),
    "R8 D11 REMAINING not 0 does not stop": (D, '  [ "$n" -eq 0 ] || stop "$n children remain under ${PW}/deploy"\n', "",
                                             "test_a_child_left_after_the_removals_stops"),
    "R9 D10 a failed rc write is ignored": (C, tail, RC, "test_a_step_whose_rc_file_cannot_be_written_never_exits_0"),
    "R10 D10 a failed rc write returns ssh's 0": (C, "return 8; }", 'return "$rc"; }', "test_a_step_whose_rc_file_cannot_be_written_never_exits_0"),
    "L1 no write check of the children": (D, '    [ "$l" = 0 ] || stop "$X is LOCKED: $l of its directories are not ours or not writable"\n', "",
                                          "test_a_write_protected_folder_in_the_last_row_refuses_before_any_removal"),
    "L2 no write check of deploy itself": (D, '  [ "$l" = 0 ] || stop "$DD is LOCKED: it is not ours or not writable"\n', "", "test_a_write_protected_deploy_refuses"),
    "L3 an unmade count passes": (D, '|| stop "$X cannot be checked for write permission"', "|| l=0", "test_an_unreadable_folder_refuses"),
    "L4 the owner is not checked": (D, '! \\( -user "$(id -u)" -perm -u=rwx \\)', "! -perm -u=rwx", "test_a_folder_of_another_user_refuses"),
    "L5 the mode is not checked": (D, '! \\( -user "$(id -u)" -perm -u=rwx \\)', '! -user "$(id -u)"',
                                   "test_a_write_protected_folder_in_the_last_row_refuses_before_any_removal"),
    "L6 only the child's own directory is checked": (D, 'l=$(locked "$X")', 'l=$(locked "$X" -maxdepth 0)',
                                                     "test_a_write_protected_folder_in_the_last_row_refuses_before_any_removal"),
    "L7 the listing hides a locked count": (LS, 'echo "LOCKED $n $k"', 'echo "LOCKED $n 0"', "test_list_counts_locked_folders"),
    "L8 an unreadable folder lists rc 0": (LS, 'echo "LOCKED $n unreadable"; rc=1; continue;', 'echo "LOCKED $n unreadable"; continue;',
                                           "test_list_reports_an_unreadable_folder"),
    "M1 no ROWS guard": (D, GUARD, "", None),
    "M2 no per-target guard": (D, '    keep_guard "${PW:?}/deploy/${NAME:?}"\n', "", None),
    "M3 no inside case": (D, '      case "$q" in "$k"|"$k"/*) stop "KEEP: $p is or lies inside KEEP $k" ;; esac\n', "", None),
    "M4 no contains case": (D, '      case "$k" in "$q"/*) stop "KEEP: $p contains KEEP $k" ;; esac\n', "", None),
    "M5 no canonical case": (D, '  case "$p" in *//*|*/./*|*/../*|*/.|*/..|*/) stop "KEEP: $p is not a canonical path" ;; esac\n', "", None),
    "M6 no realpath of p": (D, '    for q in "$p" "$rp"; do\n', '    for q in "$p"; do\n', None),
    "M7 no linked-KEEP check": (D, '    case "$rp" in "$rk"|"$rk"/*) stop "KEEP: $p resolves into KEEP $k" ;; esac\n', "", None),
    "M8 ROWS guard after the precheck": (D, GUARD, "", None),
}
keeps = re.search(r"\nKEEP='([^']*)'\n", orig[D]).group(1).split("\n")
for i, k in enumerate(keeps):
    old, new = (k + "\n", "") if i == 0 else ("\n" + k + ("\n" if i < 5 else "'"), "\n" if i < 5 else "'")
    MUTS[f"K{i + 1} drop KEEP {k.rsplit('/', 1)[1]}"] = (D, old, new, None)


def run():
    subprocess.run(["python3", "-I", "-B", str(P / "fill_cleanup_pins.py")], capture_output=True, check=True)
    d = subprocess.run(["diff", "-u", "--label", "connect_arrays_a.sh", "--label", C, str(A / "connect_arrays_a.sh"), str(P / C)],
                       capture_output=True, text=True).stdout
    (P / "connect-vs-arrays-a.diff").write_text(d)
    r = subprocess.run(["nice", "-n", "19", "python3", "-B", "test_cleanup.py"], cwd=P, capture_output=True, text=True, timeout=600)
    n = re.search(r"^Ran ([0-9]+) tests", r.stderr, re.M)
    return int(n.group(1)) if n else None, sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", r.stderr, re.M)))


base_n, base_f = run()
print(f"BASELINE ran {base_n}, failures {base_f}", flush=True)
if not base_n or base_f:
    sys.exit("the baseline is not clean: no mutant is meaningful")
killed = 0
for name, (f, a, b, by) in MUTS.items():
    if orig[f].count(a) != 1:
        print(f"INVALID {name}: the pattern occurs {orig[f].count(a)} times")
        continue
    m = orig[f].replace(a, b)
    if name.startswith("M8"):
        m = m.replace("# --- removals:", GUARD + "# --- removals:", 1)
    (P / f).write_text(m)
    n, fails = run()
    for g, t in orig.items():
        (P / g).write_text(t)
    if n != base_n:
        verdict = f"INVALID (ran {n}, not {base_n})"
    elif not fails:
        verdict = "SURVIVED"
    elif by and by not in fails:
        verdict = f"WRONG-TEST (wanted {by})"
    else:
        verdict, killed = "KILLED", killed + 1
    print(f"{verdict} {name}: {fails}", flush=True)
print(f"killed {killed} of {len(MUTS)}")
sys.exit(0 if killed == len(MUTS) else 1)
