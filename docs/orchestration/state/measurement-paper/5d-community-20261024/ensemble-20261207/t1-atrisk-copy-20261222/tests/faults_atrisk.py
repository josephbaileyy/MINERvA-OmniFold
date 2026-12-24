"""Plants faults, each in its own copy of this package, and expects the tests to fail.

    python3 -B tests/faults_atrisk.py <this package, absolute>
"""
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

P = Path(sys.argv[1])
R, U = "remote_head.sh", "unpack.py"
FAULTS = [
    (R, " iflag=noatime", ""),
    (R, "--atime-preserve=system ", ""),
    (R, '[ "$want" = - ] || [ "$s" = "$want" ] ||', "true ||"),
    (R, '[ -L "$f" ] || [ ! -f "$f" ]', '[ ! -f "$f" ]'),
    (R, 'then RC=0; else RC=5; fi', 'then RC=0; else RC=0; fi'),
    (R, '[ -d "${f%/*}" ] && [ ! -x "${f%/*}" ]', "false"),
    (R, '[ -d "$P" ] && [ -x "$P" ] ||', "true ||"),
    (R, 'MISS=$((MISS + 1)); continue', 'break'),
    (U, 'path in got or path in gone or path in failed', 'False'),
    (U, 'if len(got) + len(gone) + len(failed) != len(want):', 'if False:'),
    (U, '(hashlib.sha256(b).hexdigest(), str(len(b))) != (s, n)', 'False'),
    (U, 'want[path][1:] not in (("-", "-"), (s, n))', 'False'),
    (U, 'return 0 if len(rows) == len(want) else 5', 'return 0'),
    (U, 'want[path][0] != kind or ', ''),
]


def one(x):
    i, (f, a, b) = x
    q = P.parent / f"{P.name}.fault{i}"
    shutil.copytree(P, q)
    try:
        s = (q / f).read_text()
        assert s.count(a) == 1, (f, a)
        (q / f).write_text(s.replace(a, b))
        subprocess.run([sys.executable, "-I", "-B", str(q / "mk_atrisk.py")], stdout=subprocess.DEVNULL, check=True)
        r = subprocess.run([sys.executable, "-B", str(q / "tests/test_atrisk.py"), "Copy"], capture_output=True)
        return r.returncode != 0
    finally:
        shutil.rmtree(q)


with ThreadPoolExecutor(6) as ex:
    res = list(ex.map(one, enumerate(FAULTS)))
for (f, a, _), k in zip(FAULTS, res):
    print("CAUGHT" if k else "MISSED", f, a)
print(sum(res), "of", len(res))
sys.exit(not all(res))
