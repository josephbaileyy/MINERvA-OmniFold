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
T0 = Path("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fs4-t0-fleet-20261214/receipts/fetch-full-20261220T062512Z/root/read")
FAULTS = [
    ("home_head.sh", '[ "$#" -eq 1 ] && [ "$1" = home ]', '[ "$1" = home ]'),
    ("home_head.sh", '[ "$#" -eq 1 ] && [ "$1" = home ]', '[ "$#" -eq 1 ]'),
    ("home_head.sh", 'say() { echo "$@" >&2; }', 'say() { echo "$@"; }'),
    ("home_head.sh", "set -o pipefail\n", ""),
    ("home_tail.sh", ' && [ ! -L "$f" ]; then say "MISSING', '; then say "MISSING'),
    ("home_tail.sh", 'say "MISSING $cell $path"; ', ""),
    ("home_tail.sh", "GONE=$((GONE + 1))", ":"),
    ("home_tail.sh", '[ ! -f "$f" ] || [ -L "$f" ]', '[ ! -f "$f" ]', "no effect: stat gives the link's own length, so the size differs"),
    ("home_tail.sh", 'not a regular file"; BAD=$((BAD + 1))', 'not a regular file"'),
    ("home_tail.sh", 'cannot read"; BAD=$((BAD + 1))', 'cannot read"'),
    ("home_tail.sh", 'not $n and $s"; BAD=$((BAD + 1))', 'not $n and $s"'),
    ("home_tail.sh", 'not $n and $s"; BAD=$((BAD + 1)); continue; }', 'not $n and $s"; BAD=$((BAD + 1)); }'),
    ("home_tail.sh", '[ "$size" = "$n" ] && [ "${got%% *}" = "$s" ]', '[ "${got%% *}" = "$s" ]'),
    ("home_tail.sh", '[ "$size" = "$n" ] && [ "${got%% *}" = "$s" ]', '[ "$size" = "$n" ]'),
    ("home_tail.sh", 'dd if="$f" iflag=noatime bs=4M', 'dd if="$f" bs=4M'),
    ("home_tail.sh", "--atime-preserve=system ", ""),
    ("home_tail.sh", '[ "${#LIST[@]}" -gt 0 ]', "true"),
    ("home_tail.sh", 'LIST+=("$path")', 'LIST+=("${path%.npz}")'),
    ("home_tail.sh", '--files-from=<(printf \'%s\\0\' "${LIST[@]}") && RC=0', '--files-from=<(printf \'%s\\0\' "${LIST[@]}"); RC=0'),
    ("home_tail.sh", "RC=3\n", "RC=0\n"),
    ("home_tail.sh", '[ "$RC" -ne 0 ] || [ "$GONE" -eq 0 ] || RC=4\n', ""),
    ("home_tail.sh", '[ "$RC" -ne 0 ] || [ "$GONE" -eq 0 ] || RC=4', '[ "$GONE" -eq 0 ] || RC=4'),
    ("home_tail.sh", '[ "$RC" -eq 3 ] || [ "$BAD" -eq 0 ] || RC=5\n', ""),
    ("home_tail.sh", '[ "$RC" -eq 3 ] || [ "$BAD" -eq 0 ] || RC=5', '[ "$BAD" -eq 0 ] || RC=5'),
    ("home_tail.sh", 'exit "$RC"', "exit 0"),
    ("files.tsv", "0667131a87685deb", "0667131a87685dec"),
    ("files.tsv", "\tfs4-t1-20261222/runs/T1R/closure/W1/fs4_T1R_W1_s991000.npz", "\tfs4-t1-20261222/runs/T1R/closure/W9/fs4_T1R_W1_s991000.npz"),
    ("mk_wclosures.py", 'b"SF_SHA=" + sha(remote).encode()', 'b"SF_SHA=" + sha(b).encode()'),
    ("unpack.py", "not m.isreg() or ", ""),
    ("unpack.py", "m.name in got or ", ""),
    ("unpack.py", " or m.name not in want", ""),
    ("unpack.py", "if not got or set(got) != sent:", "if not got:"),
    ("unpack.py", "if not got or set(got) != sent:", "if set(got) != sent:"),
    ("unpack.py", "(hashlib.sha256(b).hexdigest(), len(b)) != want[n]", "len(b) != want[n][1]"),
    ("unpack.py", "if out.exists() or out.is_symlink():", "if False:"),
    ("unpack.py", "part.mkdir(mode=0o700)", "part.mkdir(mode=0o700, exist_ok=True)", "no effect: a file in the way stops it all the same"),
    ("unpack.py", "if len(got) == len(want) else 4", "if got else 4"),
]

# only the classes that read the changed file; a fault that others alone would see counts as missed
CLASSES = {"unpack.py": ["Unpack"], "home_head.sh": ["Remote"], "home_tail.sh": ["Remote"]}


def tree(d):
    t = Path(d) / "repo"
    for x in (REL, REL.parent / "w-products-20270102", T0, Path("docs/orchestration/fleet-power")):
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
        g = subprocess.run([sys.executable, "-B", str(pkg / "mk_wclosures.py")], capture_output=True, text=True)
        r = subprocess.run([sys.executable, "-B", str(pkg / "tests/test_wclosures.py"), *CLASSES.get(name, ())], capture_output=True, text=True, timeout=300,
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
