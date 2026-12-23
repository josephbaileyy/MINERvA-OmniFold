"""filescheck_planted.py FETCH_S_OUT: filescheck.py on the fetch (must PASS), then on two broken copies of it (must FAIL):
the repeat's column line removed from the MANIFEST; the main run's column size changed. The copies live in a temp dir."""
import re, subprocess, sys, tempfile
from pathlib import Path
check = Path(__file__).resolve().parent / "filescheck.py"
raw = open(sys.argv[1], "rb").read()
at = raw.rfind(b"\n== MANIFEST")
head, man = raw[:at], raw[at:]
col = rb"product/ensemble-columns/[^\n]*\.npz"
gone = re.sub(rb"\n[^\n]*\trepeat/task-0/[^\n]*" + col, b"", man, count=1)
size = re.sub(rb"(\n[^\t\n]*\t)\d+(\tmain/task-0/[^\n]*" + col + rb")", rb"\g<1>9\2", man, count=1)
ok = True
for what, body, want in (("the fetch itself", man, 0), ("BROKEN: the repeat's column gone", gone, 1),
                         ("BROKEN: the main run's column size changed", size, 1)):
    assert want == 0 or body != man, f"{what}: the edit changed nothing"
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "s.out").write_bytes(head + body)
        r = subprocess.run([sys.executable, "-I", "-B", str(check), str(Path(d) / "s.out")], capture_output=True, text=True)
    print(f"== {what}: rc {r.returncode}, wanted {want}\n{r.stdout}{r.stderr}", end="")
    ok &= r.returncode == want and ("FILES PASS" if want == 0 else "FILES FAIL") in r.stdout
print("ALL AS EXPECTED" if ok else "NOT AS EXPECTED")
sys.exit(0 if ok else 1)
