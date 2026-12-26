"""Planted faults in this package's list and delete. Run: python3 -B mutants_debug.py <empty scratch dir>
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
OTHER, OWN = "test_other_paths_in_either_checkout_are_named_and_refuse", "test_own_commits_and_stashes_refuse"
OUT, LINK = "test_something_unknown_outside_the_checkouts_is_named_and_refuses", "test_a_link_into_the_folder_refuses"
BORROW, LOCK = "test_a_borrower_of_git_objects_refuses_and_its_list_keeps_its_time", "test_what_is_not_writable_is_counted_and_refuses"
TREE, GONE = "test_only_the_one_worktree_is_accepted", "test_delete_removes_the_folder_and_nothing_else"
PROD, KEEP = "test_the_production_folder_refuses_even_if_every_check_would_pass", "test_keep_through_links_and_around"
FACTS = "test_the_list_prints_every_fact_and_writes_nothing"


def line(f, start):
    [l] = [l for l in orig[f].split("\n") if l.startswith(start)]
    return l + "\n"


# name: (file, old, new, the test that must find it)
MUTS = {
    "K1 production not on KEEP": (D, "\n/pscratch/sd/j/josephrb/ensemble-arraysa-universes-20261211T033148Z'", "'", PROD),
    "K2 no guard at the start": (D, '\nkeep_guard "$PW"\n', "\n", PROD),
    "K3 no guard before the rm": (D, '\nkeep_guard "${PW:?}"\n', "\n", PROD),
    "K4 no contains case": (D, line(D, '      case "$k" in'), "", KEEP),
    "K5 no linked case": (D, line(D, '    case "$rp" in'), "", KEEP),
    "K6 no resolves-inside case": (D, line(D, '    case "$rk" in'), "", KEEP),
    "K7 any spelling of a path": (D, line(D, '  case "$p" in *//*'), "", KEEP),
    "M1 not writable passes": (D, "KIND all [0-9]+ LOCKED 0\n", "", LOCK),
    "M2 unknown files pass": (D, '\nOUTSIDE 0\n', "\n", OUT),
    "M3 other paths in the clone pass": (D, "\nOTHER wrapper 0\n", "\n", OTHER),
    "M4 other paths in the worktree pass": (D, "\nOTHER producer 0\n", "\n", OTHER),
    "M5 own commits in the clone pass": (D, "\nUNPUSHED wrapper 0\n", "\n", OWN),
    "M7 another commit in the clone": (D, "\nHEAD wrapper 87277f098637c26f3431ec92467e1909e93faef1\n", "\n", "test_another_commit_refuses"),
    "M8 another commit in the worktree": (D, "\nHEAD producer 4231b14de5ea693e92cb31b1358a816b5c2f6625\n", "\n", "test_another_commit_refuses"),
    "M9 any worktree path": (D, "\nWORKTREE $P/[.]git\n", "\n", TREE),
    "M10 a second worktree": (D, line(D, '[ "$(grep -c '), "", TREE),
    "M11 links into the folder pass": (D, "\nLINKS-IN 0\n", "\n", LINK),
    "M12 borrowers pass": (D, "\nBORROWERS 0\"", '"', BORROW),
    "F1 the facts aren't compared": (D, line(D, '[ "$have" = "$FACTS" ]'), "", "test_any_fact_that_differs_from_the_list_refuses"),
    "F2 PENDING passes": (D, line(D, '[ "$FACTS" != PENDING ]'), "", "test_pending_facts_refuse"),
    "F3 facts that can't be made out pass": (D, 'have=$(facts) || stop', 'have=$(facts) || true', TREE),
    "F4 an rm of more": (D, '\nrm -rf --one-file-system -- "${PW:?}"', '\nrm -rf --one-file-system -- "${PW:?}" "$SCR/other"', GONE),
    "F5 no look after the rm": (D, '\nrm -rf --one-file-system -- "${PW:?}" ||', '\n: ||', GONE),
    "L1 the list hides unknown files": (L, 'echo "OUTSIDE $(lines "$x")"', 'echo "OUTSIDE 0"', OUT),
    "L2 a size isn't compared": (L, r"-printf '%y\t%s\t%P\n' \)", r"-printf '%y\t0\t%P\n' \)", FACTS),
    "L3 missing files unseen": (L, "s/^</MISSING/p; ", "", OUT),
    "L4 new files unseen": (L, "; s/^>/EXTRA/p", "", OUT),
    "L5 ignored files unseen": (L, "--no-renames --ignored", "--no-renames", OTHER),
    "L6 empty folders unseen": (L, r"\( -type d -empty -o ! -type f ! -type d ! -type l \)", "! -type f ! -type d ! -type l", OTHER),
    "L7 pipes unseen": (L, " -o ! -type f ! -type d ! -type l", "", OTHER),
    "L8 anything in a cache folder": (L, r"""__pycache__\/[^\/"]+[.]pyc$/'""", "__pycache__/'", OTHER),
    "L9 the reflog isn't asked": (L, "--branches --reflog HEAD", "--branches HEAD", OWN),
    "L10 the list may rewrite the index": (L, " GIT_OPTIONAL_LOCKS=0\n", "\n", FACTS),
    "L11 a repository's helper runs": (L, " -c core.fsmonitor=false", "", "test_a_repository_helper_never_runs"),
    "L12 only the first links": (L, '"$SCR" "$SCR"/ensemble-* -ignore', '"$SCR" -ignore', LINK),
    "L13 a link's own text decides": (L, '$(readlink -m -- "$l")', '$(readlink -- "$l")', LINK),
    "L14 every link counts": (L, '"$PW"|"$PW"/*) echo "$l"', '*) echo "$l"', "test_a_link_elsewhere_is_none"),
    "L15 a near name counts": (L, '"$PW"|"$PW"/*) echo "$l"', '"$PW"*) echo "$l"', "test_a_link_elsewhere_is_none"),
    "L16 no borrower one level down": (L, ' "$SCR"/ensemble-*/deploy/*/.git', "", BORROW),
    "L17 no borrower in deploy": (L, ' "$SCR"/ensemble-*/deploy/.git', "", BORROW),
    "L18 no borrower at the top": (L, '"$SCR"/*/.git ', "", BORROW),
    "L19 every borrower counts": (L, '*"${PW##*/}"*) echo', '*) echo', BORROW),
    "L20 the borrowers' lists get a new time": (L, " iflag=noatime", "", BORROW),
    "L21 the mode isn't looked at": (L, " -o -type d ! -perm -u=rwx", "", LOCK),
    "L22 the owner isn't looked at": (D, '! -user "$(id -u)" -o ', "", "test_another_owner_refuses"),
    "L23 no limit of names": (L, "++n <= 200", "++n", "test_the_list_names_at_most_200_and_counts_all"),
    "L24 ends 0 after a fault": (L, 'exit "$rc"', "exit 0", "test_missing_linked_or_unreadable_ends_1"),
    "L25 a link passes as the folder": (L, '[ ! -L "$PW" ] && [ -d "$PW" ]', '[ -d "$PW" ]', "test_missing_linked_or_unreadable_ends_1"),
    "S1 the blocks differ": (L, "++n <= 200", "++n <= 201", "test_both_scripts_ask_the_same_questions"),
    "S2 a known file is dropped": (L, "f\t9\tdebug.jobid\n", "", "test_the_known_files_are_those_of_the_fetch"),
}
suite = (HERE / "test_cleanup.py").read_text()
CLASS = {t: c for c, body in re.findall(r"^class (\w+)\(unittest.TestCase\):\n(.*?)(?=^class |^if __name__)", suite, re.M | re.S)
         for t in re.findall(r"^    def (test_\w+)", body, re.M)}


def package(d: Path) -> Path:
    shutil.copytree(HERE, d / HERE.name, ignore=shutil.ignore_patterns("__pycache__"))
    for n in ("deploy-cleanup-fs4-20261225", "arrays-a-run-20261211"):
        (d / n).symlink_to(HERE.parent / n)
    return d / HERE.name


def run(p, *tests):
    r = subprocess.run(["python3", "-B", "test_cleanup.py", *tests], cwd=p, capture_output=True, text=True, timeout=600)
    n = re.search(r"^Ran ([0-9]+) tests? ", r.stderr, re.M)
    return int(n.group(1)) if n else None, sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", r.stderr, re.M)))


def fault(k):
    i, (name, (f, a, b, by)) = k
    facts = re.findall(r"^FACTS='[^']*'$", orig[f], re.M)       # some of MUST's lines stand there too; the faults go into the program
    text = orig[f].replace(facts[0], "FACTS=@") if facts else orig[f]
    if text.count(a) != 1:
        return f"INVALID {name}: the pattern occurs {text.count(a)} times"
    p = package(S / str(i))
    (p / f).write_text(text.replace(a, b).replace("FACTS=@", facts[0] if facts else ""))
    n, fails = run(p, f"{CLASS[by]}.{by}")
    return f"{f'INVALID (ran {n})' if n != 1 else 'KILLED' if fails == [by] else 'SURVIVED'} {name}: {by}"


base = run(package(S / "base"))
print(f"BASELINE ran {base[0]}, failures {base[1]}", flush=True)
if base[0] != len(CLASS) or base[1]:
    sys.exit("the baseline is not clean: no fault is meaningful")
with ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 1) as ex:
    out = list(ex.map(fault, enumerate(MUTS.items())))
print("\n".join(out))
killed = sum(o.startswith("KILLED") for o in out)
print(f"killed {killed} of {len(MUTS)}")
sys.exit(0 if killed == len(MUTS) else 1)
