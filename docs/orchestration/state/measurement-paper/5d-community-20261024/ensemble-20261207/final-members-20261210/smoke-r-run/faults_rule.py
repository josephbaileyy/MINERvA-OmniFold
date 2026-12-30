"""Planted faults in check_reval.py's corrected flag rule. python3 -I -B faults_rule.py <final-members folder> <scratch folder>
Each fault goes into a copy of the two files beside links to the rest; test_check_reval.py must fail there by an assertion.
The unchanged copy must pass. A timeout or a crash without an assertion counts as inconclusive, never as noticed."""
import shutil
import subprocess
import sys
from pathlib import Path

H, S = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
E = H.parent
ROOT = next(p for p in H.parents if (p / "nd-unfolding").is_dir())
LINE = 'if flags != FLAGS.get(a, "ABSENT"):'
M4E = '"m4e": ["--expectation", "--mc-fraction", "--no-nuisance"]}'
FAULTS = [
    ("control", None, None),
    ("the check is off", LINE, "if False:"),
    ("the old rule: m4e must have none", M4E, '"m4e": []}'),
    ("one flag missing", M4E, '"m4e": ["--expectation", "--no-nuisance"]}'),
    ("one flag too many", M4E, '"m4e": ["--alternative", "--expectation", "--mc-fraction", "--no-nuisance"]}'),
    ("m4e may have any flags", LINE, 'if a != "m4e" and flags != FLAGS.get(a, "ABSENT"):'),
    ("m4e may also have fewer", LINE, 'if not (a == "m4e" and set(flags) <= set(FLAGS[a])) and flags != FLAGS.get(a, "ABSENT"):'),
    ("m4e may also have more", LINE, 'if not (a == "m4e" and set(flags) >= set(FLAGS[a])) and flags != FLAGS.get(a, "ABSENT"):'),
    ("m5 may have m4e's flags", LINE, 'if not (a == "m5" and flags == FLAGS["m4e"]) and flags != FLAGS.get(a, "ABSENT"):'),
    ("m6 and m7 may have the key", LINE, 'if flags != FLAGS.get(a, "ABSENT") and not (a in ("m6", "m7") and flags == []):'),
    ("a missing key is accepted", LINE, 'if flags != FLAGS.get(a, "ABSENT") and flags != "ABSENT":'),
    ("only the main pass is checked", LINE, 'if p == "main" and flags != FLAGS.get(a, "ABSENT"):'),
]
bad = 0
for n, (name, old, new) in enumerate(FAULTS):
    top = S / f"fault{n}"
    d = top / E.relative_to(ROOT) / H.name
    d.mkdir(parents=True)
    (top / "nd-unfolding").symlink_to(ROOT / "nd-unfolding")
    for x in E.iterdir():
        if x.name != H.name:
            (d.parent / x.name).symlink_to(x)
    for x in H.iterdir():
        if x.name not in ("check_reval.py", "test_check_reval.py", "__pycache__"):
            (d / x.name).symlink_to(x)
    t = (H / "check_reval.py").read_text()
    if old:
        assert t.count(old) == 1, (name, t.count(old))
        t = t.replace(old, new)
    (d / "check_reval.py").write_text(t)
    shutil.copy(H / "test_check_reval.py", d)
    try:
        r = subprocess.run([sys.executable, "-B", str(d / "test_check_reval.py")], capture_output=True, text=True, timeout=60)
        failed = [x.split()[1] for x in r.stderr.splitlines() if x.startswith("FAIL: ")]
        errors = [x.split()[1] for x in r.stderr.splitlines() if x.startswith("ERROR: ")]
        ok = (r.returncode == 0) if not old else (r.returncode == 1 and bool(failed))
        say = ("passes" if ok else "BAD") if not old else ("noticed" if ok else "NOT NOTICED or inconclusive")
        print(f"{n}\t{name}\t{say}\trc={r.returncode}\tFAIL {failed} ERROR {errors}", flush=True)
    except subprocess.TimeoutExpired:
        ok = False
        print(f"{n}\t{name}\tINCONCLUSIVE: timeout", flush=True)
    bad += not ok
print(f"{len(FAULTS) - 1} faults and the control: {len(FAULTS) - bad} of {len(FAULTS)} as wanted")
sys.exit(bool(bad))
