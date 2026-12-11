import shutil, subprocess, sys, tempfile
from pathlib import Path
src = Path("docs/orchestration")
MUT = [
    ("both markers -> either marker", "return all(m in text for m in MARKERS)", "return any(m in text for m in MARKERS)"),
    ("exempt ignores a changed blob", "if p in EXEMPT and base_exempt is not None and base_exempt(p) == data:", "if p in EXEMPT:"),
    ("check never refuses", "        return 1\n    return 0\n\n\ndef self_test", "        return 0\n    return 0\n\n\ndef self_test"),
    ("staged scan drops added files", '"--diff-filter=ACMR"', '"--diff-filter=MR"'),
    ("exempt count unpinned", "if len(EXEMPT) != 33:", "if False:"),
    ("one marker dropped", 'MARKERS = (SIGNING, KEY_ID)', 'MARKERS = (SIGNING,)'),
]
lines = [f"# cert_output_lint mutation, {len(MUT)} mutants, on a copy"]
base = None
for name, old, new in [("baseline", "", "")] + MUT:
    with tempfile.TemporaryDirectory() as t:
        d = Path(t).resolve() / "o"
        d.mkdir()
        for n in ("cert_output_lint.py", "test_cert_output_lint.py"):
            shutil.copy(src / n, d / n)
        f = d / "cert_output_lint.py"
        s = f.read_text()
        if old:
            assert s.count(old) == 1, name
            f.write_text(s.replace(old, new))
        r1 = subprocess.run([sys.executable, str(f), "--self-test"], capture_output=True)
        r2 = subprocess.run([sys.executable, str(d / "test_cert_output_lint.py")], capture_output=True)
        ok = r1.returncode == 0 and r2.returncode == 0
        if not old:
            lines.append(f"BASELINE {'PASS' if ok else 'FAIL'}")
            base = ok
        else:
            lines.append(f"{'SURVIVED' if ok else 'KILLED'}  {name}")
killed = sum(l.startswith("KILLED") for l in lines)
lines.append(f"MUTATION CHECK :: {'PASS' if base and killed == len(MUT) else 'FAIL'} ({killed}/{len(MUT)} killed)")
print("\n".join(lines))
