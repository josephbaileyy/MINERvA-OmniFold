#!/usr/bin/env python3
"""Mutation check of the step (iv) P1 probe's tests (tests/test_fs4_p1_probe.py), in the pattern of
tests/fb_pilot_s_mutation.py.

Each mutation plants one defect in a copy of the probe or its launcher, and must make the NAMED test fail. The run is
on a mirror tree outside the live one: the mutated files and the test files are copies, everything else is a symlink.
Exit 0 only if the unmutated suite passes in the mirror with the expected test count (none skipped), and every
mutation is killed by its named test.

    nice -n 19 python3 -B nd-unfolding/tests/fs4_p1_mutation.py [--only LABEL] [--jobs 1]
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
FILES = ("fs4_p1_probe.py", "fs4_p1_launch.sh")
PR, LA = FILES
T = "test_fs4_p1_probe"
COPIED_TESTS = (f"{T}.py", "fs4_p1_mutation.py", "fb_pilot_s_derived.py")
EXPECTED_TESTS = 23
RELOC = REPO / ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-package/"
                "newpins-20261208/relocation.json")
# The detector dir's parent, read from the committed relocation map (no literal copy of a protected path here)
DET_PARENT = str(Path(json.loads(RELOC.read_text())["detector_dir"][0]).parent) + "/"
PIN = "f4f236b7a14bfb1c81e23220d3f10347804e87f51017bb041e118eeb319d4a55"
MUTATIONS = [
    # 1. the list
    ("a LIST pin changed", PR, f'nominal_a0_s800000.npz", "{PIN}"', f'nominal_a0_s800000.npz", "{PIN[:-1]}6"',
     "test_list_is_the_families_committed_sums"),
    ("a LIST row dropped", PR,
     '    ("S", "/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j1.npz", '
     '"e0f9180380843f8d212ba3113ff839a3e2db56dac937b3b61d5882e55990a59b"),\n', "",
     "test_list_is_the_families_committed_sums"),
    ("the probe names the detector dir's parent", PR, 'SCHEMA = "fs4-p1-probe/1"\n',
     f'SCHEMA = "fs4-p1-probe/1"\n# {DET_PARENT}\n', "test_no_protected_path_and_no_discovery_call_in_the_package"),
    # 2. the refusals
    ("a duplicate path passes", PR, '        if path in seen:\n            raise Stop(4, "the path %s is listed twice" % path)\n',
     "", "test_a_duplicate_path_refuses"),
    ("a path outside its root passes", PR, "if not path.startswith(root) or not NAME", "if not NAME",
     "test_a_path_outside_its_root_refuses"),
    ("a '..' path passes", PR, ' or ".." in path:', ":", "test_a_dotdot_path_refuses"),
    ("a glob character passes", PR, 'NAME = re.compile(r"^[A-Za-z0-9_.+-]+(', 'NAME = re.compile(r"^[A-Za-z0-9_.+*-]+(',
     "test_a_glob_character_refuses"),
    ("a bad pin passes", PR, '        if not HEX.match(pin):\n            raise Stop(4, "the pin of %s is not 64 lowercase hex digits" % path)\n',
     "", "test_a_bad_pin_refuses"),
    ("a wrong count passes", PR, "    if n != counts:\n", "    if False:\n", "test_a_wrong_count_refuses"),
    ("no O_NOATIME falls back to a plain open", PR, "        if not noatime:\n            raise Stop(3,",
     "        if not noatime:\n            noatime = 0\n        if False:\n            raise Stop(3,", "test_no_o_noatime_opens_nothing"),
    ("LIST is not checked before the reads", PR, "        check_list(LIST)\n", "", "test_a_bad_list_stops_before_any_open"),
    ("probe takes an extra argument", PR, '    if argv == ["probe"]:', '    if argv[:1] == ["probe"]:',
     "test_usage_takes_no_path_and_no_extra_argument"),
    # 3. the rows
    ("UNEQUAL reads as EQUAL", PR, 'status="EQUAL" if got == pin else "UNEQUAL"', 'status="EQUAL"', "test_each_status"),
    ("a symlink is followed", PR, "        p0 = os.lstat(path)\n", "        p0 = os.stat(path)\n", "test_each_status"),
    ("the open drops O_NOFOLLOW", PR, "os.O_RDONLY | os.O_NOFOLLOW | noatime", "os.O_RDONLY | noatime",
     "test_every_open_carries_the_noatime_flag"),
    ("the open drops O_NOATIME", PR, "os.O_RDONLY | os.O_NOFOLLOW | noatime", "os.O_RDONLY | os.O_NOFOLLOW",
     "test_every_open_carries_the_noatime_flag"),
    ("a refused O_NOATIME open is retried without it", PR,
     '    except OSError as exc:\n        return dict(rec, status="UNREADABLE", error="open O_NOATIME: %s" % exc)',
     '    except PermissionError:\n        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)\n'
     '    except OSError as exc:\n        return dict(rec, status="UNREADABLE", error="open O_NOATIME: %s" % exc)',
     "test_a_refused_noatime_open_is_unreadable_and_not_retried"),
    ("a moved file reads as EQUAL", PR, '    if moved:\n        return dict(rec, status="MOVED", moved=moved)\n', "",
     "test_a_file_that_changes_during_its_read_is_moved"),
    ("atime is not compared", PR, '"st_ctime_ns", "st_atime_ns", ', '"st_ctime_ns", ', "test_a_moved_atime_is_moved"),
    ("an unreadable row is FALLBACK", PR,
     'if any(s in ("NOT-REGULAR", "UNREADABLE", "MOVED") for s in st) or len(st) != counts[fam]:',
     "if len(st) != counts[fam]:", "test_the_verdicts"),
    ("a short family is not INCOMPLETE", PR, " or len(st) != counts[fam]:", ":", "test_the_verdicts"),
    # 4. read only, no discovery
    ("the probe writes a cache file", PR, "    got = h.hexdigest()\n",
     '    got = h.hexdigest()\n    open(path + ".sha256", "w").write(got)\n',
     "test_the_probe_writes_nothing_and_lists_no_directory"),
    ("the probe lists each product's directory", PR, '    rec = {"path": path, "pin": pin}\n',
     '    rec = {"path": path, "pin": pin}\n    os.listdir(os.path.dirname(path) or ".")\n',
     "test_the_probe_writes_nothing_and_lists_no_directory"),
    # 5. verify
    ("verify trusts the families' verdicts", PR, '    if not bad and doc.get("families") != verdicts(rows):',
     "    if False:", "test_each_inconsistency_is_found"),
    ("verify checks only the row count", PR,
     '    if [(r.get("family"), r.get("path"), r.get("pin")) for r in rows] != [tuple(x) for x in LIST]:',
     "    if len(rows) != len(LIST):", "test_each_inconsistency_is_found"),
    ("verify ignores a stop", PR, '    if "stop" in doc:', "    if False:", "test_each_inconsistency_is_found"),
    ("main verify exits 0 on a problem", PR, "        if bad:\n            return 6", "        if False:\n            return 6",
     "test_a_consistent_document_verifies_and_main_reports_it"),
    # 6. the launcher
    ("the launcher's pin is another sha", LA, "; SHA=", "; SHA=0", "test_the_launcher_pins_the_probe_and_reuses_the_bound_bootstrap_and_hops"),
    ("the launcher skips the capture check", LA,
     '[ "$got" = "$SHA" ] || { echo "STOP: the captured probe is not the approved one (sha256 $got)"; exit 8; }\n', "",
     "test_the_launcher_refuses_other_bytes_and_runs_the_pinned_ones_through_the_bootstrap"),
    ("the launcher's hop skips host keys", LA, "-o StrictHostKeyChecking=yes", "-o StrictHostKeyChecking=no",
     "test_the_launcher_pins_the_probe_and_reuses_the_bound_bootstrap_and_hops"),
    ("the launcher passes another mode", LA, '$BOOT $SHA probe"', '$BOOT $SHA verify"',
     "test_the_launcher_pins_the_probe_and_reuses_the_bound_bootstrap_and_hops"),
]


def mirror(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir()
    for e in REPO.iterdir():
        if e.name != "nd-unfolding":
            (repo / e.name).symlink_to(e)
    nd = repo / "nd-unfolding"
    nd.mkdir()
    # No __pycache__ is linked in: a stale .pyc of an unmutated file can pass Python's mtime+size check against a
    # same-size mutant written in the same second, and the suite would then test the unmutated code.
    for e in ND.iterdir():
        if e.name in FILES or e.name in ("tests", "__pycache__"):
            continue
        (nd / e.name).symlink_to(e)
    for f in FILES:
        (nd / f).write_bytes((ND / f).read_bytes())
        (nd / f).chmod((ND / f).stat().st_mode & 0o777)
    tests = nd / "tests"
    tests.mkdir()
    for e in HERE.iterdir():
        if e.name == "__pycache__":
            continue
        if e.name in COPIED_TESTS:
            (tests / e.name).write_bytes(e.read_bytes())  # a copy: a symlink would resolve back to the live tree
        else:
            (tests / e.name).symlink_to(e)
    return nd


def run_suite(nd: Path) -> tuple:
    p = subprocess.run([sys.executable, "-B", "-W", "ignore", "-m", "unittest", f"nd-unfolding/tests/{T}.py"],
                       cwd=nd.parent, capture_output=True, text=True, timeout=600,
                       env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"})
    return p.returncode, p.stdout + p.stderr


def failing(out: str) -> set:
    return set(re.findall(r"^(?:FAIL|ERROR): (\w+)", out, re.M))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    with tempfile.TemporaryDirectory() as d:
        rc, out = run_suite(mirror(Path(d)))
    ran = re.search(r"^Ran (\d+) tests?", out, re.M)
    if rc != 0 or not ran or int(ran.group(1)) != EXPECTED_TESTS or "skipped" in out:
        print(f"UNMUTATED SUITE: rc {rc}, ran {ran.group(1) if ran else '?'} of {EXPECTED_TESTS} expected tests\n" + out[-3000:])
        return 1
    print(f"unmutated suite: {ran.group(1)} tests OK, none skipped, in the mirrored tree")
    named = set(re.findall(r"^    def (test_\w+)", (HERE / f"{T}.py").read_text(), re.M))
    unmutated = sorted(named - {m[4] for m in MUTATIONS} - {"test_a_good_list_passes"})
    if unmutated:
        print(f"TESTS WITH NO MUTANT: {unmutated}")
        return 1
    todo = [m for m in MUTATIONS if not a.only or a.only in m[0]]
    ok = True

    def one(m):
        label, fname, old, new, test = m
        src = (ND / fname).read_text()
        if src.count(old) != 1:
            return label, test, None, f"anchor occurs {src.count(old)} times"
        with tempfile.TemporaryDirectory() as d:
            nd = mirror(Path(d))
            (nd / fname).write_text(src.replace(old, new))
            _, out = run_suite(nd)
        return label, test, failing(out), ""

    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for label, test, fails, why in ex.map(one, todo):
            if fails is None:
                print(f"MUTATION NOT APPLIED  {label}: {why}", flush=True)
                ok = False
                continue
            killed = test in fails
            ok &= killed
            print(f"{'KILLED' if killed else 'SURVIVED':8s}  {label:48s} by {test}"
                  + ("" if killed else f"  (failing: {sorted(fails)})"), flush=True)
    print("MUTATION CHECK ::", "PASS" if ok else "FAIL", f"({len(todo)} mutations)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
