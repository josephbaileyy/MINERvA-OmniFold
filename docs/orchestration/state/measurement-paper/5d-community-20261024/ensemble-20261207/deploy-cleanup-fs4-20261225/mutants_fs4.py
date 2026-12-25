"""Planted faults for this package's list and delete scripts, after deploy-cleanup-20261220/mutants_rev5.py.
Run: python3 -B mutants_fs4.py <empty scratch dir>. It copies this package there and never edits the tracked files. First the
whole suite must pass; then each fault runs against the ONE test named for it, and is KILLED only if that test ran and failed."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = Path(sys.argv[1]).resolve()
assert S.is_dir() and not any(S.iterdir()), f"{S} must be an empty dir"
P = S / HERE.name
shutil.copytree(HERE, P, ignore=shutil.ignore_patterns("__pycache__", "receipts"))
D, L = "delete_deploy.sh", "list_deploy.sh"
orig = {f: (P / f).read_text() for f in (D, L)}
GUARD = """while IFS='|' read -r DD M; do keep_guard "$DD"; done <<< "$ROWS"\n"""
OTHERS = "test_every_other_path_is_named_by_the_list_and_stops_the_delete"
OWN = "test_a_commit_or_stash_of_its_own_is_counted_and_stops"
WP = "test_a_write_protected_folder_is_listed_and_refuses"
CACHE = '!/^([?][?]|!!) ([^"]*\\/)?__pycache__\\/[^\\/"]+[.]pyc$/'
FIND = " \\( -type d -empty -o ! -type f ! -type d ! -type l \\)"
WHO = '! \\( -user "$(id -u)" -perm -u=rwx \\)'


def cut(f, start):
    """The one line of f that begins with start."""
    [l] = [l for l in orig[f].split("\n") if l.startswith(start)]
    return l + "\n"


# name: (file, old, new, the test that must find it)
MUTS = {
    # the mix-up and KEEP
    "K1 T0's results not on KEEP": (D, "\n/pscratch/sd/j/josephrb/fs4-20261210b'", "'", "test_the_results_refuse_even_if_every_check_would_pass"),
    "K2 no guard before the precheck": (D, GUARD, "", "test_the_results_in_place_of_the_clone_refuse"),
    "K3 no guard before the rm": (D, '  keep_guard "${DD:?}"\n', "", "test_the_guard_before_the_rm_alone_refuses"),
    "K4 no inside case": (D, cut(D, '      case "$q" in'), "", "test_the_results_refuse_even_if_every_check_would_pass"),
    "K5 no contains case": (D, cut(D, '      case "$k" in'), "", "test_inside_around_and_beside_the_canonical_path_refuse"),
    "K6 no canonical case": (D, cut(D, '  case "$p" in *//*'), "", "test_inside_around_and_beside_the_canonical_path_refuse"),
    "K7 no real path of the row": (D, 'for q in "$p" "$rp"; do', 'for q in "$p"; do', "test_the_clone_as_a_link_to_the_results_refuses"),
    "K8 no linked-KEEP case": (D, cut(D, '    case "$rp" in'), "", "test_the_results_as_a_link_to_the_clone_refuse"),
    "K9 no KEEP-resolves-inside case": (D, cut(D, '    case "$rk" in'), "", "test_the_results_as_a_link_into_the_clone_refuse"),
    "K10 an unresolvable KEEP is skipped": (D, '|| stop "KEEP: KEEP $k cannot be resolved"', "|| continue", "test_a_keep_that_cannot_be_resolved_refuses"),
    "K11 an unresolvable row keeps its name": (D, '|| stop "KEEP: $p cannot be resolved"', "|| rp=$p",
                                               "test_a_clone_path_that_cannot_be_resolved_refuses_in_the_guard"),
    "K12 any realpath error counts as absent": (D, '[[ $r == *": No such file or directory" ]] && [ ! -e "$1" ]', '[ ! -e "$1" ]',
                                                "test_a_keep_behind_an_unsearchable_directory_refuses"),
    "K13 a prefix of the name counts as KEEP": (D, 'case "$q" in "$k"|"$k"/*)', 'case "$q" in "$k"*)', "test_delete_removes_the_clone_and_nothing_else"),
    "K14 the row is the results": (D, "ROWS='/pscratch/sd/j/josephrb/fs4-20261210b-deploy|", "ROWS='/pscratch/sd/j/josephrb/fs4-20261210b|",
                                   "test_the_rows_the_keep_list_and_the_counts"),
    "K15 the rm takes every name that begins so": (D, '  rm -rf --one-file-system -- "${DD:?}"', '  rm -rf --one-file-system -- "${DD%-deploy}"*',
                                                   "test_delete_removes_the_clone_and_nothing_else"),
    "K16 the list reads the results": (L, "for DD in /pscratch/sd/j/josephrb/fs4-20261210b-deploy;", "for DD in /pscratch/sd/j/josephrb/fs4-20261210b;",
                                       "test_the_rows_the_keep_list_and_the_counts"),
    # what else lies in the clone
    "O1 other paths don't stop": (D, cut(D, '  [ -z "$o" ]'), "", OTHERS),
    "O2 every ignored file is allowed": (D, CACHE, "!/^!! /", OTHERS),
    "O3 every untracked file is allowed": (D, CACHE, "!/^([?][?]|!!) /", OTHERS),
    "O4 anything in a cache folder is allowed": (D, "[^\\/\"]+[.]pyc$/' <<<", "/' <<<", OTHERS),
    "O5 a .pyc anywhere is allowed": (D, '([^"]*\\/)?__pycache__\\/[^\\/"]+[.]pyc$', "[^\"]*[.]pyc$", OTHERS),
    "O6 empty folders and pipes unseen": (D, """ && awk 'NF {print "-- " $0}' <<< "$h\"""", "", OTHERS),
    "O7 pipes unseen": (D, FIND, " -type d -empty", OTHERS),
    "O8 empty folders unseen": (D, FIND, " ! -type f ! -type d ! -type l", OTHERS),
    "O9 no --ignored": (D, "--no-renames --ignored", "--no-renames", OTHERS),
    "O10 the list hides ignored files": (L, "--no-renames --ignored", "--no-renames", OTHERS),
    "O11 the list prints no names": (L, cut(L, "    awk 'NF && ++n"), "", OTHERS),
    "O12 the list has no limit": (L, "++n <= 2000", "++n", "test_list_prints_at_most_2000_other_paths_and_the_full_count"),
    "O13 cache files are other paths": (D, "awk 'NF && " + CACHE + "'", "awk 'NF'", "test_delete_removes_the_clone_and_nothing_else"),
    # commits of its own, worktrees
    "G1 own commits don't stop": (D, cut(D, '  [ "$u" = 0 ]'), "", OWN),
    "G2 the reflog is not asked": (D, "--branches --reflog HEAD", "--branches HEAD", OWN),
    "G3 the list hides own commits": (L, 'echo "UNPUSHED $k"', 'echo "UNPUSHED 0"', OWN),
    "G4 a remote's tag counts as own": (L, "--branches --reflog HEAD --not --remotes --tags", "--all --reflog HEAD --not --remotes",
                                       "test_a_tag_of_the_remote_is_no_commit_of_its_own"),
    "G5 a worktree doesn't stop": (D, cut(D, '  [ ! -e "$DD/.git/worktrees" ]'), "", "test_a_worktree_of_the_clone_elsewhere_stops"),
    # the counts, the commit, the clone
    "C1 the counts aren't compared": (D, cut(D, '  [ "$have_c" = "$want_c" ]'), "", "test_a_count_that_differs_from_the_list_refuses"),
    "C2 the commit isn't compared": (D, cut(D, '  [ "$(head_of "$DD")" = "$M" ]'), "", "test_another_commit_refuses"),
    "C3 a worktree passes as a clone": (D, cut(D, '  [ ! -L "$DD/.git" ] && [ -d "$DD/.git" ]'), "", "test_a_worktree_instead_of_a_clone_refuses"),
    "C4 a link passes as the clone": (D, '  [ ! -L "$DD" ] && [ -d "$DD" ]', '  [ -d "$DD" ]', "test_a_linked_clone_refuses"),
    "C5 PENDING passes": (D, cut(D, '[ "$COUNTS" != PENDING ]'), "", "test_unpinned_counts_refuse"),
    # ours and writable
    "L1 write-protected folders don't stop": (D, cut(D, '  [ "$l" = 0 ]'), "", WP),
    "L2 an unmade count passes": (D, '|| stop "$DD cannot be checked for write permission"', "|| l=0", "test_an_unreadable_folder_is_listed_and_refuses"),
    "L3 the owner isn't checked": (D, WHO, "! -perm -u=rwx", "test_a_folder_of_another_user_refuses"),
    "L4 the mode isn't checked": (D, WHO, '! -user "$(id -u)"', WP),
    "L5 only the clone's own folder is checked": (D, 'l=$(locked "$DD")', 'l=$(locked "$DD" -maxdepth 0)', WP),
    "L6 the list hides write-protected folders": (L, 'echo "LOCKED $k"', 'echo "LOCKED 0"', WP),
    "L7 the list ends 0 after an unreadable folder": (L, 'exit "$rc"', "exit 0", "test_an_unreadable_folder_is_listed_and_refuses"),
    # the list writes nothing
    "W1 the list may rewrite the index": (L, " GIT_OPTIONAL_LOCKS=0\n", "\n", "test_list_never_refreshes_a_stale_index"),
    "W2 the list runs a repository's own helper": (L, '-c core.fsmonitor=false -C "$DD" status', '-C "$DD" status', "test_a_repository_fsmonitor_never_runs"),
}


suite = (P / "test_cleanup.py").read_text()
CLASS = {t: c for c, body in re.findall(r"^class (\w+)\(unittest.TestCase\):\n(.*?)(?=^class |^if __name__)", suite, re.M | re.S)
         for t in re.findall(r"^    def (test_\w+)", body, re.M)}


def run(*tests):
    r = subprocess.run(["nice", "-n", "19", "python3", "-B", "test_cleanup.py", *tests], cwd=P, capture_output=True, text=True, timeout=600)
    n = re.search(r"^Ran ([0-9]+) tests? ", r.stderr, re.M)
    return int(n.group(1)) if n else None, sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", r.stderr, re.M)))


base_n, base_f = run()
print(f"BASELINE ran {base_n}, failures {base_f}", flush=True)
if base_n != len(CLASS) or base_f:
    sys.exit("the baseline is not clean: no fault is meaningful")
killed = 0
for name, (f, a, b, by) in MUTS.items():
    if orig[f].count(a) != 1:
        print(f"INVALID {name}: the pattern occurs {orig[f].count(a)} times", flush=True)
        continue
    (P / f).write_text(orig[f].replace(a, b))
    n, fails = run(f"{CLASS[by]}.{by}")
    (P / f).write_text(orig[f])
    verdict = f"INVALID (ran {n})" if n != 1 else "KILLED" if fails == [by] else "SURVIVED"
    killed += verdict == "KILLED"
    print(f"{verdict} {name}: {by}", flush=True)
print(f"killed {killed} of {len(MUTS)}")
sys.exit(0 if killed == len(MUTS) else 1)
