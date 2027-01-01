#!/usr/bin/env python3
"""Plants one fault at a time in the package's scripts and runs its tests; every fault must be noticed.   python3 -B tests/mutants_ibu5d.py [numbers]"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
ROOT = PKG.parents[6]
JOB, MK, UN = "sbatch_ibu5d.sh", "mk_ibu5d.py", "unpack_ibu5d.py"
FAULTS = [(JOB, "variations that failed count as passed", ' || bad="not all variations passed, see part-0.tsv; "', ""),
          (JOB, "replicas that failed count as passed", ' || bad+="not all replicas passed, see part-replicas-$NUM.tsv; "', ""),
          (JOB, "the results aren't kept", 'tar -C "$MEM" -cf "$OUT/results.tar" .', 'tar -cf "$OUT/results.tar" -T /dev/null'),
          (JOB, "a changed clone runs", '[ "$h" = "$C" ] && [ -z "$st" ]', '[ "$h" = "$C" ]'),
          (JOB, "the 2D program runs the variations", '--member "$D/nd-unfolding/ibu_5d/ibu5_data.py"', '--member "$D/nd-unfolding/ibu_2d/ibu2.py"'),
          (JOB, "the 2D program runs the replicas", '"$D/nd-unfolding/ibu_5d/ibu5_data.py" replicas', '"$D/nd-unfolding/ibu_2d/ibu2.py" replicas'),
          (JOB, "the 2D list", 'ibu5d-20261231/variations.tsv', 'ibu2d-20261230/variations.tsv'),
          (MK, "another number of events than the list's", 'r["variables"] = FIVE', 'r["variables"] = FIVE; r["released"] = "{}"'),
          (MK, "the number of events of the files in two observables", 'm["simulated"] - m["on_top"]', 'm["simulated"]'),
          (MK, "the periods get the whole exposure's number of events", 'events[f["old_npz"]["sha256"]]', 'max(events.values()) - 2801'),
          (MK, "two observables", 'r["variables"] = FIVE', 'pass'),
          (MK, "every source of the energy response", 'if kind == "response" and name.split("_")[1] not in RESPONSE:', 'if False:'),
          (MK, "the shifted runs with their files in two observables", 'if kind in ("shifted", "response", "period"):', 'if kind in ("response", "period"):'),
          (MK, "the background in the place of the events", 'f["old_npz"]["path"], f["old_npz"]["sha256"]', 'f["old_bkg"]["path"], f["old_bkg"]["sha256"]'),
          (MK, "no run of a kind in the trial", 'str(int(kind not in seen))', 'str(int(kind not in seen and kind != "response"))'),
          (MK, "the main step without the trial", 'STEPS[step][6:]\n', 'STEPS[step][6:]\n    t = re.sub(r"before=.*\\n.*\\n", "", t)\n'),
          (MK, "the main step leaves out a replica", '"rest", "4-2000"', '"rest", "5-2000"'),
          (MK, "a longer trial", '"00:30:00"', '"01:30:00"'),
          (MK, "the program isn't in the clone", 'nd-unfolding/ibu_5d/ibu5_data.py\nnd', 'nd'),
          (MK, "the program that chose the grid isn't in the clone", 'nd-unfolding/ibu_5d/ibu5_grid.py\n', ''),
          (MK, "a queued job of the 2D package isn't seen", """'met_ ll5d139 ibu2d_ cover139_ ibu5d_"'""", """'met_ ll5d139 cover139_ ibu5d_"'"""),
          (MK, "a queued job of OmniFold's coverage test isn't seen by the login step", """'met_ ll5d139 ibu2d_ cover139_ ibu5d_"'""", """'met_ ibu2d_ cover139_ ibu5d_"'"""),
          (JOB, "nor by the job", "met_ ll5d139 ibu2d_ cover139_", "met_ ibu2d_ cover139_"),
          (MK, "fewer tests than there are", "N_TESTS = 16, 48, 13", "N_TESTS = 16, 48, 12"),
          (UN, "a changed byte accepted", "if hashlib.sha256(raw).hexdigest() != digest or len(raw) != size:", "if False:"),
          (UN, "a cut output accepted", "if not found or list(found) != [n for n in want if n not in absent]:", "if not found:"),
          (UN, "a missing file isn't named", "return int(bool(absent))", "return 0")]
ONLY = {int(x) for x in sys.argv[1:]}                              # some of them alone


def main():
    missed = []
    with tempfile.TemporaryDirectory() as t:
        copy = Path(t) / "repo"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns("__pycache__", "receipts", "objects", "worktrees"), symlinks=True)
        record = (PKG.parent / "inputs2d-20261226/receipts/fetch-20261227T135552Z/s.out.txt").relative_to(ROOT)          # the generator reads the numbers of events there
        (copy / record).parent.mkdir(parents=True)
        shutil.copy(ROOT / record, copy / record)
        shutil.rmtree(copy / ".git", ignore_errors=True)
        (copy / ".git").symlink_to(ROOT / ".git")                  # the tests read pinned bytes from it
        here = copy / PKG.relative_to(ROOT)
        for i, (file, name, old, new) in enumerate(FAULTS, 1):
            if ONLY and i not in ONLY:
                continue
            text = (PKG / file).read_text()
            if text.count(old) != 1:
                raise SystemExit(f"{name}: its place is there {text.count(old)} times")
            (here / file).write_text(text.replace(old, new))
            if file == JOB:                                        # after the commit is pinned the job script comes from there: plant it in the test's view, too
                (here / MK).write_text((PKG / MK).read_text().replace('\nC = "', '\nC = "0" * 40  # was "'))
            r = subprocess.run([sys.executable, "-B", str(here / "tests/test_ibu5d.py")], capture_output=True, text=True, timeout=600)
            out = r.stderr
            for f in {file, MK}:
                (here / f).write_text((PKG / f).read_text())
            failed = sorted({x.split()[1] for x in out.splitlines() if x.startswith(("FAIL:", "ERROR:"))} - ({"test_the_files_are_the_generators_and_the_launcher_is_omnifolds"} if file != UN else set()))
            print(f"{i:3d} {'noticed' if failed else 'NOT NOTICED'}  {name}  {failed}", flush=True)
            if not failed:
                missed.append(name)
    print(f"{len(ONLY or FAULTS)} planted, {len(missed)} not noticed: {missed}")
    return int(bool(missed))


if __name__ == "__main__":
    sys.exit(main())
