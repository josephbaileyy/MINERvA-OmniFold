#!/usr/bin/env python3
"""Planted faults in copies of this package: each must make tests/test_movedpass.py fail. usage: python3 -B tests/mutants.py
The copy lies beside the package, inside the repository, and is removed again."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
COPY = PKG.with_name(PKG.name + "-fault")
FAULTS = [
    ("mk_movedpass.py", "the size isn't compared", 'and size in ("-", str(s.st_size))', ""),
    ("mk_movedpass.py", "links accepted", "s = os.lstat(path)", "s = os.stat(path)"),
    ("mk_movedpass.py", "a missing row isn't noticed", " or len(rows) != int(sys.argv[2])", " or False"),
    ("mk_movedpass.py", "a missing file goes on", "sys.exit(bool(wrong) or", "sys.exit(False or"),
    ("mk_movedpass.py", "a wildcard on scratch", """\nold=$(awk""", """\ncompgen -G "$P/x*"\nold=$(awk"""),
    ("mk_movedpass.py", "a second job after a finished one", """'$2 == j && $4 != "0"'""", """'$2 == j && $4 == "x"'"""),
    ("mk_movedpass.py", "a job that never started stops the next", """'$2 == j && $4 != "0"'""", """'$2 == j'"""),
    ("mk_movedpass.py", "more memory than the CPUs' share", "MEM=29G", "MEM=30G"),
    ("mk_movedpass.py", "more time than the price", "TL=01:30:00", "TL=03:00:00"),
    ("mk_movedpass.py", "less room asked", "NEED_KIB=2097152", "NEED_KIB=1097152"),
    ("mk_movedpass.py", "fewer files asked", "NEED_KIB=2097152; NEED_INODES=1000", "NEED_KIB=2097152; NEED_INODES=10"),
    ("mk_movedpass.py", "the event files aren't listed", 'rows |= dict.fromkeys(events, "-")', "pass"),
    ("mk_movedpass.py", "the sizes are left out", 'str(w[p]["size"]) if p in w else "-"', '"-"'),
    ("job.sh", "the setup script isn't compared", '[ "${s%% *}" = "$SETUP_SHA" ]', "true"),
    ("job.sh", "the environment isn't compared", '[ "$(head -n 1 <<< "$env")" = "$ENV_WANT" ]', "true"),
    ("job.sh", "the sent files aren't compared", "sha256sum -c --quiet --strict sent.sha256", "true"),
    ("job.sh", "the code copy isn't compared", '[ "$h" = "$C" ] && [ -z "$st" ]', "true"),
    ("job.sh", "nothing is compared at the end", "same || rc=9", "true"),
    ("job.sh", "the return code is lost", 'exit "$rc"', "exit 0"),
    ("job.sh", "the job may run twice", "mkdir tmp work work/logs", "mkdir -p tmp work work/logs"),
    ("job.sh", "temporary files elsewhere", "export TMPDIR=$PW/tmp ", "export "),
    ("job.sh", "all periods", '"${periods[@]}"', "1L 1M"),
    ("fetch_remote.sh", "it doesn't wait for the end", '! grep -qx "$id" <<< "$sq"', "true"),
    ("fetch_remote.sh", "a missing file isn't said", 'echo "MISSING $f"; RC=3', "true"),
    ("fetch_remote.sh", "a long log in full", "-gt 2000000", "-gt 200000000"),
    ("fetch_remote.sh", "another folder", "^movedpass-[0-9]{8}T", "^[a-z0-9]+-[0-9]{8}T"),
    ("fetch_remote.sh", "the rows are printed", "stat -c '%n %s bytes' \"work/$p.root\"", "stat -c '%n %s bytes' \"work/$p.root\" && cat \"work/$p.root\""),
    ("fetch_remote.sh", "the job's state isn't looked at", '[ "$st" = "COMPLETED 0:0" ]', "true"),
    ("mk_movedpass.py", "November's counts of selected events", "selected \\d+ to_bkg (\\d+) ", "selected (\\d+) to_bkg \\d+ "),
    ("cone.txt", "the comparison isn't in the clone", "/nd-unfolding/moved_pass/\n", "/nd-unfolding/moved_pass/*.cpp\n/nd-unfolding/moved_pass/run_moved.py\n"),
    ("cone.txt", "a header isn't in the clone", "/MINERvA101/MINERvA-101-Cross-Section/cuts/MaxPtMu.h\n", ""),
    ("cone.txt", "the lists aren't in the clone", "/2d-unfolding/playlist_manifests/*_MC.txt\n", "/2d-unfolding/playlist_manifests/1L_MC.txt\n"),
]


def main():
    bad = 0
    if COPY.exists():
        sys.exit(f"{COPY} is there already")
    for n, (file, name, a, b) in enumerate(FAULTS, 1):
        src = (PKG / file).read_text()
        if src.count(a) != 1:
            print(f"{n:2d} NOT PLANTED ({src.count(a)} places)  {name}", flush=True)
            bad += 1
            continue
        try:
            shutil.copytree(PKG, COPY)
            (COPY / file).write_text(src.replace(a, b))
            r = subprocess.run([sys.executable, "-B", str(COPY / "tests/test_movedpass.py"), "Remote", "Generated.test_the_files", "Generated.test_the_charge_and_the_memory",
                                "Generated.test_nothing_deletes_and_no_wildcard_on_scratch"], capture_output=True, text=True)
        finally:
            shutil.rmtree(COPY)
        by = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", r.stderr, re.M)))
        bad += not by
        print(f"{n:2d} {'found' if by else 'NOT FOUND'}  {name}: {', '.join(by)}", flush=True)
    print(f"{len(FAULTS) - bad} of {len(FAULTS)} found")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
