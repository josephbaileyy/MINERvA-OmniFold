#!/usr/bin/env python3
"""Planted faults in copies of this package: each must make tests/test_movedrest.py fail. usage: python3 -B tests/mutants.py [first last]
Each copy lies beside the package, inside the repository, and is removed again, so parts of the list can run side by side. A copy's tests stop at the first failure."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
FAULTS = [
    ("mk_movedrest.py", "more memory than the CPUs' share", "MEM=104G", "MEM=112G"),
    ("mk_movedrest.py", "more time than the price", "TL=04:00:00", "TL=05:00:00"),
    ("mk_movedrest.py", "less room asked", "NEED_KIB=5242880", "NEED_KIB=2242880"),
    ("mk_movedrest.py", "fewer files asked", "NEED_KIB=5242880; NEED_INODES=3000", "NEED_KIB=5242880; NEED_INODES=30"),
    ("mk_movedrest.py", "1L's file isn't listed", " + [[ROOT_FILE, str(ROOT_SIZE)]]", ""),
    ("mk_movedrest.py", "1L's size isn't compared", "str(ROOT_SIZE)]]", '"-"]]'),
    ("mk_movedrest.py", "the first package's period is listed", "M.HERE = HERE  ", "M.HERE = M.HERE  "),
    ("mk_movedrest.py", "the first run's job name", 'b"J=movedrest; ACC=m5425\\n"', 'b"J=movedpass; ACC=m5425\\n"'),
    ("periods.txt", "a period is left out", "1M\n", ""),
    ("periods.txt", "1L is read again", "1G\n", "1G\n1L\n"),
    ("job.sh", "1L's file isn't compared", '[ "${s%% *}" = "$ROOT_SHA" ]', "true"),
    ("job.sh", "another 1L file", "movedpass-20261231T201141Z/work/1L.root", "movedpass-20261231T201142Z/work/1L.root"),
    ("job.sh", "1L isn't in the comparison of all", 'all=("1L=$ROOT_FILE")', "all=()"),
    ("job.sh", "a failed period is forgotten", '[ "$r" = 0 ] || rc=1', "true"),
    ("job.sh", "only the last period counts", '[ "$r" = 0 ] || rc=1', "rc=$r"),
    ("job.sh", "a failed period stops the others", '[ "$r" = 0 ] || rc=1', '[ "$r" = 0 ] || exit 1'),
    ("job.sh", "the twelve are compared after a failure", 'if [ "$rc" = 0 ]; then', "if true; then"),
    ("job.sh", "the last comparison's code is lost", "rc=$?\n", "rc=0\n"),
    ("job.sh", "all periods in one folder", '"$PW/work/$p" "$p" >', '"$PW/work/1A" "$p" >'),
    ("job.sh", "the periods' output is lost", '> "logs/run-$p.txt" 2>&1 &', "> /dev/null 2>&1 &"),
    ("job.sh", "the setup script isn't compared", '[ "${s%% *}" = "$SETUP_SHA" ]', "true"),
    ("job.sh", "the environment isn't compared", '[ "$(head -n 1 <<< "$env")" = "$ENV_WANT" ]', "true"),
    ("job.sh", "the sent files aren't compared", "sha256sum -c --quiet --strict sent.sha256", "true"),
    ("job.sh", "the code copy isn't compared", '[ "$h" = "$C" ] && [ -z "$st" ]', "true"),
    ("job.sh", "nothing is compared at the end", "same || rc=9", "true"),
    ("job.sh", "the return code is lost", 'exit "$rc"', "exit 0"),
    ("job.sh", "the job may run twice", "mkdir tmp work ||", "mkdir -p tmp work ||"),
    ("job.sh", "temporary files elsewhere", "export TMPDIR=$PW/tmp ", "export "),
    ("job.sh", "the last report has no sum", "*/moved_dump check-all.json)", "*/moved_dump)"),
    ("fetch_remote.sh", "it doesn't wait for the end", '! grep -qx "$id" <<< "$sq"', "true"),
    ("fetch_remote.sh", "a missing file isn't said", 'echo "MISSING $f"; RC=3', "true"),
    ("fetch_remote.sh", "a long log in full", "-gt 2000000", "-gt 200000000"),
    ("fetch_remote.sh", "another folder", "^movedrest-[0-9]{8}T", "^[a-z0-9]+-[0-9]{8}T"),
    ("fetch_remote.sh", "the rows are printed", "stat -c '%n %s bytes' \"work/$p/$p.root\"", "stat -c '%n %s bytes' \"work/$p/$p.root\" && cat \"work/$p/$p.root\""),
    ("fetch_remote.sh", "the job's state isn't looked at", '[ "$st" = "COMPLETED 0:0" ]', "true"),
    ("fetch_remote.sh", "the comparison of all isn't shown", " work/check-all.json)", ")"),
    ("cone.txt", "the comparison isn't in the clone", "/nd-unfolding/moved_pass/\n", "/nd-unfolding/moved_pass/*.cpp\n/nd-unfolding/moved_pass/run_moved.py\n"),
    ("cone.txt", "the lists aren't in the clone", "/2d-unfolding/playlist_manifests/*_MC.txt\n", "/2d-unfolding/playlist_manifests/1L_MC.txt\n"),
]


def main():
    first, last = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) == 3 else (1, len(FAULTS))
    bad = 0
    for n, (file, name, a, b) in enumerate(FAULTS, 1):
        if not first <= n <= last:
            continue
        src, copy = (PKG / file).read_text(), PKG.with_name(f"{PKG.name}-fault{n}")
        if src.count(a) != 1:
            print(f"{n:2d} NOT PLANTED ({src.count(a)} places)  {name}", flush=True)
            bad += 1
            continue
        shutil.copytree(PKG, copy)                               # stops if it is there already
        try:
            (copy / file).write_text(src.replace(a, b))
            r = subprocess.run([sys.executable, "-B", str(copy / "tests/test_movedrest.py"), "-f", "Generated.test_the_files", "Generated.test_the_charge_and_the_memory",
                                "Generated.test_nothing_deletes_and_no_wildcard_on_scratch", "Remote"], capture_output=True, text=True)
        finally:
            shutil.rmtree(copy)
        by = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", r.stderr, re.M)))
        bad += not by
        print(f"{n:2d} {'found' if by else 'NOT FOUND'}  {name}: {', '.join(by)}", flush=True)
    print(f"{last - first + 1 - bad} of {last - first + 1} found")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
