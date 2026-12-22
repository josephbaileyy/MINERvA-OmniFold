"""Every ``need(...)`` of setA_gate.py disabled in turn (its condition made true), in a scratch copy of the three
directories the test reads; each must make test_setA_gate.py fail. Prints one line a mutant; exit 1 if one survives."""
import ast
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = (HERE / "setA_gate.py").read_text()
calls = [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "need"]
lines = src.splitlines(keepends=True)
off = [0]
for ln in lines:
    off.append(off[-1] + len(ln.encode()))
raw = src.encode()
bad = 0
with tempfile.TemporaryDirectory() as t:
    root = Path(t) / "ensemble"
    for d in ("setA-gates-20261222", "arrays-a-20261210", "arrays-a-run-20261211"):
        # the whole path below the repository, so parents[7] is the scratch root
        dst = root / Path(*HERE.parts[-7:-1]) / d
        shutil.copytree(HERE.parent / d, dst, ignore=shutil.ignore_patterns("read-*", "__pycache__"))
    here = root / Path(*HERE.parts[-7:])
    run = lambda: subprocess.run([sys.executable, "-B", "test_setA_gate.py"], cwd=here, capture_output=True, text=True)  # noqa: E731
    base = run()
    print("BASELINE", "PASS" if base.returncode == 0 else "FAIL\n" + base.stderr[-1500:])
    if base.returncode:
        sys.exit(1)
    for c in sorted(calls, key=lambda n: n.lineno):
        a = c.args[0]
        i, j = off[a.lineno - 1] + a.col_offset, off[a.end_lineno - 1] + a.end_col_offset
        (here / "setA_gate.py").write_bytes(raw[:i] + b"(" + raw[i:j] + b") or True" + raw[j:])
        r = run()
        verdict = "KILLED" if r.returncode else "SURVIVED"
        bad += r.returncode == 0
        print(f"{verdict} :{c.lineno} {raw[i:j].decode().split(chr(10))[0][:110]}")
print(f"{len(calls) - bad} of {len(calls)} killed")
sys.exit(bool(bad))
