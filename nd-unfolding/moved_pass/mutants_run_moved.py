#!/usr/bin/env python3
"""Planted faults for run_moved.py: each must make test_run_moved.py fail. usage: mutants_run_moved.py [first last]"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE / "run_moved.py").read_text()
FAULTS = [
    ("the flux file is linked", "                if e.name != way[depth]:\n", "                if e.name != way[depth] or depth == 2:\n"),
    ("the whole data folder is linked", "for depth in range(len(way)):", "for depth in range(1):"),
    ("other files are left out", "(to / here / e.name).symlink_to(original / here / e.name)", "pass"),
    ("read in the ordinary way", "os.O_RDONLY | os.O_NOATIME)", "os.O_RDONLY)"),
    ("the flux file's sum isn't compared", "if hashlib.sha256(raw).hexdigest() != want:", "if False:"),
    ("MPARAMFILES not set", '"MPARAMFILES": str(work / "MParamFiles/data"), ', ""),
    ("MPARAMFILESROOT not set", '"MPARAMFILESROOT": str(work / "MParamFiles"), ', ""),
    ("a failed build goes on", "env=env).returncode:\n", "env=env).returncode and False:\n"),
    ("the old folder's headers first", 'f"-I{OURS}", f"-I{src}"', 'f"-I{src}", f"-I{OURS}"'),
    ("the headers' sums aren't compared", 'if theirs != cfg["headers"]["sha256"]:', 'if set(theirs) != set(cfg["headers"]["sha256"]):'),
    ("more headers accepted", 'if theirs != cfg["headers"]["sha256"]:', 'if any(theirs.get(k) != v for k, v in cfg["headers"]["sha256"].items()):'),
    ("only the first period runs", "    for p in periods:\n        manifest", "    for p in periods[:1]:\n        manifest"),
    ("a period with another's list", '{p}_MC.txt"', '{periods[0]}_MC.txt"'),
    ("the return code is lost", '"rc": c.returncode', '"rc": 0'),
    ("the child's object is dropped", "todo[c.pid] = p, c ", "todo[c.pid] = p, type(\"C\", (), {}) "),
    ("no last look at the protected file after a failed build", "    finally:  ", "    except ZeroDivisionError:  "),
    ("this repository's MaxPtMu.h not asked for", '("event/CVUniverse.h", "cuts/MaxPtMu.h") if', '("event/CVUniverse.h",) if'),
    ("another environment accepted", 'if prefix != cfg["prefix"] or', "if"),
    ("another parameter folder accepted", 'if not os.path.samefile(env.get("MPARAMFILESROOT", original), original):', "if False:"),
    ("the folder's name compared as text", 'if not os.path.samefile(env.get("MPARAMFILESROOT", original), original):', 'if env.get("MPARAMFILESROOT", str(original)) != str(original):'),
    ("moved times accepted", "    if after != before:\n", "    if False:\n"),
    ("a failed period accepted", 'if r["rc"]]:', "if False]:"),
    ("the comparison's answer is lost", "    return rc\n\n\nif", "    return 0\n\n\nif"),
    ("only one period compared", 'for p in periods)]).returncode', "for p in periods[:1])]).returncode"),
    ("an unknown period accepted", 'if not set(periods) <= set(cfg["periods"]):', "if False:"),
    ("a period twice", "or len(set(argv[2:])) != len(argv[2:])", ""),
]
first, last = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) == 3 else (1, len(FAULTS))
bad = 0
for n, (name, a, b) in enumerate(FAULTS, 1):
    if not first <= n <= last:
        continue
    if SRC.count(a) != 1:
        print(f"{n:2d} NOT PLANTED ({SRC.count(a)} places)  {name}", flush=True)
        bad += 1
        continue
    with tempfile.TemporaryDirectory() as d:
        (p := Path(d) / "run_moved.py").write_text(SRC.replace(a, b))
        r = subprocess.run([sys.executable, "-B", str(HERE / "test_run_moved.py"), "-f"], capture_output=True, text=True, env={**os.environ, "RUN_MOVED": str(p)})
    by = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", r.stderr, re.M)))
    bad += not by
    print(f"{n:2d} {'found' if by else 'NOT FOUND'}  {name}: {', '.join(by)}", flush=True)
print(f"{last - first + 1 - bad} of {last - first + 1} found")
sys.exit(bool(bad))
