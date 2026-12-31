"""Planted faults in this package's list and delete. Run: python3 -B mutants_three.py <empty scratch dir> [<processes>]
It copies this package and what its tests read there and never edits the tracked files. First the whole suite must pass; then each
fault runs against the ONE test named for it and is KILLED only if that test ran and failed. A fault in the shared block goes into
the file named here, so the list and the delete are each tested alone."""
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = Path(sys.argv[1]).resolve()
assert S.is_dir() and not any(S.iterdir()), f"{S} must be an empty dir"
D, L = "delete_deploy.sh", "list_deploy.sh"
orig = {f: (HERE / f).read_text() for f in (D, L)}
CLONE, WORK, EVERY = ("test_other_paths_in_a_clone_are_named_and_refuse", "test_other_paths_in_a_worktree_are_named_and_refuse",
                      "test_another_path_in_any_of_the_checkouts_refuses")
OWN, OUT = "test_own_commits_and_stashes_refuse", "test_something_unknown_outside_the_checkouts_is_named_and_refuses"
LINK, NOLINK, KINDS = "test_a_link_into_a_place_refuses", "test_a_link_elsewhere_is_none", "test_a_link_in_each_kind_of_run_folder_refuses"
BORROW, LOCK = "test_a_borrower_of_git_objects_refuses_and_its_list_keeps_its_time", "test_what_is_not_writable_is_counted_and_refuses"
TREE, GONE = "test_only_the_known_worktrees_are_accepted", "test_delete_removes_the_three_and_nothing_else"
NEAR, KEEP, RUN = ("test_a_near_name_refuses_even_if_every_check_would_pass", "test_keep_through_links_and_around", "test_the_whole_first_run_can_not_go")
FACTS, STAYS = "test_the_list_prints_every_fact_and_writes_nothing", "test_what_stays_of_the_first_run_is_counted_and_a_change_is_seen"
FAIL, PEND = "test_one_place_that_fails_does_not_hide_the_others", "test_pending_facts_no_target_and_an_unknown_one_refuse"
OTHER, UNREAD, BREAK = ("test_a_folder_of_another_name_is_only_counted", "test_what_cannot_be_read_around_is_counted_and_refuses",
                        "test_a_look_that_breaks_off_refuses")
COPY, PARENT, FILTER = ("test_a_copied_worktree_elsewhere_refuses", "test_a_shut_parent_refuses_before_anything_goes",
                        "test_a_filter_of_a_clone_never_runs")
AFTER, HEAD = "test_a_change_in_what_stays_stops_the_rest", "test_another_commit_refuses"


def line(f, start):
    [l] = [l for l in orig[f].split("\n") if l.startswith(start)]
    return l + "\n"


# name: (file, old, new, the test that must find it)
RM = '\n  rm -rf --one-file-system -- "${PW:?}"'
MUTS = {
    "K1 a near name not on KEEP": (D, "\n/pscratch/sd/j/josephrb/ensemble-final-smoke-20261211\n", "\n", NEAR),
    "K2 no guard at the start": (D, ' keep_guard "$PW"; done\n', " done\n", NEAR),
    "K3 no guard before the rm": (D, '\n  keep_guard "${PW:?}"\n', "\n", NEAR),
    "K4 no contains case": (D, line(D, '      case "$k" in'), "", RUN),
    "K5 no linked case": (D, line(D, '    case "$rp" in'), "", KEEP),
    "K6 no resolves-inside case": (D, line(D, '    case "$rk" in'), "", KEEP),
    "K7 any spelling of a path": (D, line(D, '  case "$p" in *//*'), "", KEEP),
    "K8 a part of the first run not on KEEP": (D, "\n/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/main\n", "\n", RUN),
    "K9 an old line dropped from KEEP": (D, "\n/pscratch/sd/j/josephrb/fs4-20261210b\n", "\n", "test_the_keep_list"),
    "M1 not writable passes": (D, "  echo 'KIND all [0-9]+ LOCKED 0'\n", "", LOCK),
    "M2 unknown files pass": (D, "  echo 'OUTSIDE 0'\n", "", OUT),
    "M3 other paths in the clone pass": (D, 'for c in "${CO[@]##*/}"', 'for c in $(printf "producer-%s " $PC)', CLONE),
    "M4 other paths in the last worktree pass": (D, 'for c in "${CO[@]##*/}"', 'for c in $(printf "%s\\n" "${CO[@]##*/}" | sed \\$d)', EVERY),
    "M5 other paths pass": (D, 'do echo "OTHER $c 0"; ', "do ", WORK),
    "M6 own commits pass": (D, ' echo "UNPUSHED $c 0";', "", OWN),
    "M7 another commit in the clone": (D, '  echo "HEAD wrapper $WM"\n', "", HEAD),
    "M8 another commit in a worktree": (D, 'do echo "HEAD producer-$c $c"; ', "do ", HEAD),
    "M9 any worktree path": (D, ' echo "WORKTREE $DD/producer-$c/[.]git";', "", TREE),
    "M10 one more worktree": (D, line(D, '  [ "$(grep -c '), "", TREE),
    "M11 links pass": (D, "  echo 'LINKS-IN 0'\n", "", LINK),
    "M12 borrowers pass": (D, "  echo 'BORROWERS 0'\n", "", BORROW),
    "M13 any number may stay": (D, "KEPT 105 [0-9a-f]{64}", "KEPT [0-9]+ [0-9a-f]{64}", STAYS),
    "F1 the facts aren't compared": (D, line(D, '[ "$all" = "$FACTS" ]'), "", "test_any_fact_that_differs_from_the_list_refuses"),
    "F2 PENDING passes": (D, line(D, '[ "$FACTS" != PENDING ]'), "", PEND),
    "F3 facts that can't be made out pass": (D, 'have=$(facts "$t") || stop', 'have=$(facts "$t") || true', TREE),
    "F4 an rm of more": (D, RM, RM + ' "$SCR/other"', GONE),
    "F5 no look after the rm": (D, line(D, '  [ ! -e "$PW" ] && [ ! -L "$PW" ]'), "", "test_a_removal_that_fails_stops_the_rest"),
    "F6 a failed rm passes": (D, ' || stop "rm $PW failed"', "", "test_a_removal_that_fails_stops_the_rest"),
    "F7 what stays isn't read again": (D, line(D, '  grep -qxF -- "KEPT $x"'), "", AFTER),
    "F8 the first run goes whole": (D, "PW=$TR/deploy; DD=$PW;", "PW=$TR; DD=$PW/deploy;", GONE),
    "F9 no target is fine": (D, line(D, '[ -n "$TARGETS" ]'), "", PEND),
    "F10 an unknown target is fine": (D, 'target "$t" || stop "unknown target"; ', 'target "$t"; ', PEND),
    "F11 only the first place is checked": (D, "  all+=${all:+$'\\n'}$have\n", "  all+=${all:+$'\\n'}$have; all=$FACTS; break\n", "test_a_fault_in_the_last_place_saves_all_three"),
    "F12 a removal right after its own check": (D, "  all+=${all:+$'\\n'}$have\n", "  all+=${all:+$'\\n'}$have; [ $t = resmoke2 ] && command rm -rf \"$PW\"\n",
                                                "test_a_fault_in_the_last_place_saves_all_three"),
    "F13 a target too many": (D, "for t in $TARGETS; do target \"$t\"; echo \"PRECHECK OK $PW\"; done\n",
                              "for t in $TARGETS; do target \"$t\"; echo \"PRECHECK OK $PW\"; done; TARGETS='resmoke2 smoke-r submit-r'\n",
                              "test_a_place_taken_out_of_the_targets_stays"),
    "L1 the list hides unknown files": (L, 'echo "OUTSIDE $(lines "$x")"', 'echo "OUTSIDE 0"', OUT),
    "L2 a size isn't compared": (L, r"""-printf '%y\t%s\t%P\n' \) \( "${p""", r"""-printf '%y\t0\t%P\n' \) \( "${p""", FACTS),
    "L3 missing files unseen": (L, "s/^</MISSING/p; ", "", OUT),
    "L4 new files unseen": (L, "; s/^>/EXTRA/p", "", OUT),
    "L5 ignored files unseen": (L, "--no-renames --ignored", "--no-renames", WORK),
    "L6 empty folders unseen": (L, r"\( -type d -empty -o ! -type f ! -type d ! -type l \)", "! -type f ! -type d ! -type l", CLONE),
    "L7 pipes unseen": (L, " -o ! -type f ! -type d ! -type l", "", CLONE),
    "L8 anything in a cache folder": (L, r"""__pycache__\/[^\/"]+[.]pyc$/'""", "__pycache__/'", CLONE),
    "L9 the reflog isn't asked": (L, "--all --reflog HEAD", "--all HEAD", OWN),
    "L10 the list may rewrite the index": (L, " GIT_OPTIONAL_LOCKS=0\n", "\n", FACTS),
    "L11 a repository's helper runs": (L, " -c core.fsmonitor=false", "", "test_a_repository_helper_never_runs"),
    "L12 only the first links": (L, '"$SCR" "${c[@]}" "${p[@]}" -ignore', '"$SCR" "${p[@]}" -ignore', LINK),
    "L13 a link's own text decides": (L, '$(readlink -m -- "$l")', '$(readlink -- "$l")', LINK),
    "L14 every link counts": (L, '"$r"|"$r"/*) echo "$l"', '*) echo "$l"', NOLINK),
    "L15 a near name counts": (L, '"$r"|"$r"/*) echo "$l"', '"$r"*) echo "$l"', NOLINK),
    "L16 no borrower in deploy": (L, 'while IFS= read -r d; do s+=("$d"); done <<< "$q"', ":", BORROW),
    "L17 no borrower one level down": (L, 'for d in "${c[@]}" "${s[@]}"; do\n    [ -n', 'for d in "${c[@]}"; do\n    [ -n', BORROW),
    "L18 no borrower at the top": (L, 'for d in "${c[@]}" "${s[@]}"; do\n    [ -n', 'for d in "${s[@]}"; do\n    [ -n', BORROW),
    "L19 every borrower counts": (L, '*"${TR##*/}"*) echo', '*) echo', BORROW),
    "L20 the borrowers' lists get a new time": (L, " iflag=noatime", "", BORROW),
    "W1 no ensemble folders": (L, "'ensemble-*' ", "", LINK),
    "W2 no fs4 folders": (L, "'fs4-*' ", "", KINDS),
    "W3 no eav139 folders": (L, "'eav139-*' ", "", KINDS),
    "W4 no folders of 11 to 19 December": (L, "'*2026121[1-9]*' ", "", KINDS),
    "W5 none from 20 December on": (L, " '*202612[23]*'", "", KINDS),
    "W6 none of next year": (L, " '*2027*'", "", KINDS),
    "W7 any folder of ours": (L, "'*2027*')", "'*')", OTHER),
    "W8 a linked folder is entered": (L, '[ -d "$d" ] && [ ! -L "$d" ]; then echo', '[ -d "$d" ]; then echo', OTHER),
    "W9 the others aren't counted": (L, "$((n - LOOKED))", "0", OTHER),
    "W10 a shut folder is passed over": (L, 'then c+=("$d"); else UNREAD=$((UNREAD + 1)); fi', 'then c+=("$d"); fi', UNREAD),
    "W11 a shut deploy is passed over": (L, 'then p+=("$d"); else UNREAD=$((UNREAD + 1)); fi', 'then p+=("$d"); fi', UNREAD),
    "W12 a shut checkout is passed over": (L, 'then UNREAD=$((UNREAD + 1)); continue 2; fi', "then continue 2; fi", UNREAD),
    "W13 a shut .git/objects/info is passed over": (L, ' "$d/.git/objects" "$d/.git/objects/info"; do', ' "$d/.git/objects"; do', UNREAD),
    "W14 a shut list is passed over": (L, 'ALTS+=("$q"); else UNREAD=$((UNREAD + 1)); fi', 'ALTS+=("$q"); fi', UNREAD),
    "W15 a look that breaks off passes": (L, "survey || UNREAD=$((UNREAD + 1))", "survey", BREAK),
    "W16 a look that breaks off passes the delete": (D, "survey || UNREAD=$((UNREAD + 1))", "survey", BREAK),
    "M14 unread places pass": (D, "  echo 'UNREAD 0'\n", "", UNREAD),
    "L21 the mode isn't looked at": (L, " -o -type d ! -perm -u=rwx", "", LOCK),
    "L22 the owner isn't looked at": (D, '! -user "$(id -u)" -o ', "", "test_another_owner_refuses"),
    "L23 no limit of names": (L, "++n <= 200", "++n", "test_the_list_names_at_most_200_and_counts_all"),
    "L24 ends 0 after a fault": (L, 'exit "$rc"', "exit 0", FAIL),
    "L25 a link passes as the place": (L, '[ ! -L "$TR" ] && [ ! -L "$PW" ] && ', '[ ! -L "$TR" ] && ', FAIL),
    "L26 a linked first run passes": (L, '[ ! -L "$TR" ] && [ ! -L "$PW" ] && ', '[ ! -L "$PW" ] && ', FAIL),
    "L27 the list ends at the first fault": (L, 'echo "FAILED $t"; rc=1;', 'echo "FAILED $t"; rc=1; break;', FAIL),
    "L28 the borrower's place by its last name": (L, '*"${TR##*/}"*) echo', '*"${PW##*/}"*) echo', BORROW),
    "L29 deep links of the first run unseen": (L, '"$TR" -xdev -path "$PW" -prune -o -type l -print', '"$TR" -maxdepth 1 -type l -print', LINK),
    "L30 what stays: sizes unseen": (L, r"%y\t%s\t%P\t%l\n", r"%y\t%P\t%l\n", STAYS),
    "L31 what stays: names unseen": (L, r"%y\t%s\t%P\t%l\n", r"%y\t%s\t%l\n", STAYS),
    "L32 what stays holds deploy too": (L, 'find "$TR" -xdev -path "$PW" -prune -o \\( -type d', 'find "$TR" -xdev \\( -type d', FACTS),
    "L33 links in deploy unseen": (L, '"$SCR" "${c[@]}" "${p[@]}" -ignore', '"$SCR" "${c[@]}" -ignore', LINK),
    "L34 the place's own path isn't resolved": (L, 'r=$(readlink -m -- "$PW")', "r=$PW", "test_a_link_is_seen_if_the_scratch_path_itself_runs_through_one"),
    "L35 own refs unseen": (L, "--all --reflog HEAD", "--branches --reflog HEAD", OWN),
    "L36 copied worktrees unseen": (L, line(L, '    [ ! -f "$d/.git" ]'), "", COPY),
    "L37 the place's own worktrees count": (L, line(L, '    case "$a" in "$PW"/*)'), "", FACTS),
    "L38 a clone's filter runs": (L, line(L, '    [ -z "$(g "$c" config'), "", FILTER),
    "L39 a clone's filter runs in the delete": (D, line(D, '    [ -z "$(g "$c" config'), "", FILTER),
    "L40 the parent isn't looked at": (L, 'echo "PARENT LOCKED $l"', 'echo "PARENT LOCKED 0"', PARENT),
    "M15 a shut parent passes": (D, "  echo 'PARENT LOCKED 0'\n", "", PARENT),
    "S1 the blocks differ": (L, "++n <= 200", "++n <= 201", "test_both_scripts_ask_the_same_questions"),
    "S2 a known file is dropped": (L, "f\t10629\tmain/m5/ensemble-union/RUN-s5p_nullexp-63944357-63149.json\n", "", "test_the_known_files_are_those_of_the_fetches"),
    "S3 a wrong commit": (D, "b5ee4f7fde9f60e590c2e6565de74afd3232e956\n              PC=$FOUR; EXPECT=$EXPECT_SMOKE", "e52c0a888c64bb3e2446d03701aeaddfe8a599f5\n              PC=$FOUR; EXPECT=$EXPECT_SMOKE",
                          "test_the_places_and_the_commits"),
}
suite = (HERE / "test_cleanup.py").read_text()
CLASS = {t: c for c, body in re.findall(r"^class (\w+)\(unittest.TestCase\):\n(.*?)(?=^class |^if __name__)", suite, re.M | re.S)
         for t in re.findall(r"^    def (test_\w+)", body, re.M)}
STATE = HERE.parents[3]


def package(d: Path) -> Path:
    """The package at the same depth below a copy of docs/orchestration/state, whose other folders are links."""
    ens = d / HERE.parent.relative_to(STATE)
    ens.mkdir(parents=True)
    shutil.copytree(HERE, ens / HERE.name, ignore=shutil.ignore_patterns("__pycache__"))
    for n in ("deploy-cleanup-debug-20261226", "final-members-20261210", "ll5d-pilot-part-run-20261211"):
        (ens / n).symlink_to(HERE.parent / n)
    (d / "pscratch-listing-20261212").symlink_to(STATE / "pscratch-listing-20261212")
    return ens / HERE.name


def run(p, *tests):
    """The number of tests that ran, and those that failed; a run over 5 minutes counts as nothing (never as a kill)."""
    try:
        r = subprocess.run(["python3", "-B", "test_cleanup.py", *tests], cwd=p, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return None, []
    n = re.search(r"^Ran ([0-9]+) tests? ", r.stderr, re.M)
    return int(n.group(1)) if n else None, sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", r.stderr, re.M)))


def fault(k):
    i, (name, (f, a, b, by)) = k
    facts = re.findall(r"^FACTS='[^']*'$", orig[f], re.M)       # the faults go into the program, never into the pinned facts
    text = orig[f].replace(facts[0], "FACTS=@") if facts else orig[f]
    if text.count(a) != 1:
        return f"INVALID {name}: the pattern occurs {text.count(a)} times"
    p = package(S / str(i))
    (p / f).write_text(text.replace(a, b).replace("FACTS=@", facts[0] if facts else ""))
    n, fails = run(p, f"{CLASS[by]}.{by}")
    return f"{f'INVALID (ran {n})' if n != 1 else 'KILLED' if fails == [by] else 'SURVIVED'} {name}: {by}"


with ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 1) as ex:
    p = package(S / "base")
    base = list(ex.map(lambda t: (t, *run(p, f"{CLASS[t]}.{t}")), CLASS))
    bad = [t for t, n, fails in base if n != 1 or fails]
    print(f"BASELINE ran {sum(n or 0 for _, n, _ in base)} of {len(CLASS)}, failures {bad}", flush=True)
    if bad:
        sys.exit("the baseline is not clean: no fault is meaningful")
    out = list(ex.map(fault, enumerate(MUTS.items())))
print("\n".join(out))
killed = sum(o.startswith("KILLED") for o in out)
print(f"killed {killed} of {len(MUTS)}")
sys.exit(0 if killed == len(MUTS) else 1)
