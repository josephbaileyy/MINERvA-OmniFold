#!/usr/bin/env python3
"""Plants one fault at a time in a copy of the package and runs the tests: each must be caught. python3 -B tests/plant_faults.py [> faults.txt]

The launcher's and home_remote.sh's faults go in through their sources, so that `--check` alone can't catch them: the copy is generated again.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[5]
REL = PKG.relative_to(REPO)
FAULTS = [
    ("home_head.sh", '[ "$#" -eq 1 ] && [ "$1" = home ]', '[ "$1" = home ]'),
    ("home_head.sh", '[ "$#" -eq 1 ] && [ "$1" = home ]', '[ "$#" -eq 1 ]'),
    ("home_head.sh", "PW=wstudy-20261226T020924Z", "PW=wstudy-20261226T020925Z"),
    ("home_head.sh", 'say() { echo "$@" >&2; }', 'say() { echo "$@"; }'),
    ("home_tail.sh", ' || [ -L "$f" ]', "", "no effect: stat gives the link's own length, so the size differs"),
    ("home_tail.sh", '[ "$size" = "$n" ] && [ "${got%% *}" = "$s" ]', '[ "${got%% *}" = "$s" ]'),
    ("home_tail.sh", '[ "$size" = "$n" ] && [ "${got%% *}" = "$s" ]', '[ "$size" = "$n" ]'),
    ("home_tail.sh", 'dd if="$f" iflag=noatime bs=4M', 'dd if="$f" bs=4M'),
    ("home_tail.sh", "--atime-preserve=system ", ""),
    ("home_tail.sh", 'cannot read"; BAD=1; continue; }\n', 'cannot read"; continue; }\n', "no effect: the count of 33 stops it"),
    ("home_tail.sh", '[ "$BAD" -eq 0 ] && [ "${#LIST[@]}" -eq 33 ]', "true"),
    ("home_tail.sh", 'LIST+=("$PW/products/$name")', 'LIST+=("$PW/products/$n")'),
    ("home_tail.sh", '--files-from=<(printf \'%s\\0\' "${LIST[@]}") && RC=0', '--files-from=<(printf \'%s\\0\' "${LIST[@]}"); RC=0'),
    ("home_tail.sh", "RC=3\n", "RC=0\n"),
    ("home_tail.sh", ' && [ ! -L "$P/$path" ]', ""),
    ("home_tail.sh", "'%s %X %Y'", "'%s %Y %X'"),
    ("home_tail.sh", "GONE=$((GONE + 1))", ":"),
    ("home_tail.sh", '[ "$RC" -ne 0 ] || { [ "$GONE" -eq 0 ] && [ "$SEEN" -eq 72 ]; } || RC=4', ""),
    ("home_tail.sh", 'exit "$RC"', "exit 0"),
    ("files.tsv", "\t4D-bump.npz\n", "\t4D-bumq.npz\n"),
    ("closures.tsv", "T1R\tfs4-t1-20261222/runs/T1R/closure/W1/fs4_T1R_W1_s991000.npz", "T1R\tfs4-t1-20261222/runs/T1R/closure/W9/fs4_T1R_W1_s991000.npz"),
    ("mk_wproducts.py", 'b"SF=$HERE/home_remote.sh\\nSF_SHA=" + sha(remote).encode()', 'b"SF=$HERE/home_remote.sh\\nSF_SHA=" + sha(b).encode()'),
    ("mk_wproducts.py", '[ "$#" -eq 4 ] && [ "$4" = --check-only ]', '[ "$#" -eq 4 ]'),
    ("mk_wproducts.py", "nice -n 19 bash -s home", "nice -n 19 bash -s"),
    ("unpack.py", "not m.isreg() or ", ""),
    ("unpack.py", "m.name in got or ", ""),
    ("unpack.py", " or m.name not in want", "", "no effect: the comparison of the two sets stops it"),
    ("unpack.py", "if set(got) != set(want) or len(want) != 33:", "if False:"),
    ("unpack.py", "(hashlib.sha256(b).hexdigest(), len(b)) != want[n]", "len(b) != want[n][1]"),
    ("unpack.py", "out.mkdir(mode=0o700)", "out.mkdir(mode=0o700, exist_ok=True)"),
]

# only the classes that read the changed file; a fault that others alone would see counts as missed
CLASSES = {"unpack.py": ["Unpack"], "home_head.sh": ["Remote"], "home_tail.sh": ["Remote"]}


def tree(d):
    t = Path(d) / "repo"
    for x in (REL, REL.parent / "w-launch-20261224", Path("docs/orchestration/fleet-power")):
        shutil.copytree(REPO / x, t / x, ignore=shutil.ignore_patterns("__pycache__"))
    for f in (REPO / "docs/orchestration").iterdir():
        if f.is_file():
            shutil.copy(f, t / "docs/orchestration")
    return t / REL


def run(fault):
    name, old, new, *note = fault or (None, None, None)
    with tempfile.TemporaryDirectory() as d:
        pkg = tree(d)
        if fault:
            s = (pkg / name).read_text()
            if s.count(old) != 1:
                return f"NOT PLANTED ({s.count(old)}) {name}: {old!r}", False
            (pkg / name).write_text(s.replace(old, new))
        g = subprocess.run([sys.executable, "-B", str(pkg / "mk_wproducts.py")], capture_output=True, text=True)
        r = subprocess.run([sys.executable, "-B", str(pkg / "tests/test_wproducts.py"), *CLASSES.get(name, ())], capture_output=True, text=True, timeout=300,
                           env={**os.environ, "FLEET_HOSTS_REPO": str(REPO)})  # the copy is no checkout of its own
        seen = g.returncode != 0 or r.returncode != 0
    if not fault:
        return f"{'FAILED' if seen else 'PASS'} the package as it is", not seen
    line = " ".join(f"{name}: {old!r} -> {new!r}".split())
    if note:
        return f"{'CAUGHT' if seen else 'SAME'} {line} ({note[0]})", True
    return f"{'CAUGHT' if seen else 'MISSED'} {line}", seen


if __name__ == "__main__":
    with ThreadPoolExecutor(5) as ex:
        res = list(ex.map(run, [None, *FAULTS]))
    print("\n".join(x for x, _ in res))
    print(f"{sum(x.startswith('CAUGHT') for x, _ in res)} caught, {sum(x.startswith('SAME') for x, _ in res)} without effect, {sum(not ok for _, ok in res)} missed or wrong")
    sys.exit(not all(ok for _, ok in res))
