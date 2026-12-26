"""Stands in for `python3 ... t3p139_probe.py ...` in test_truew139.py: the REAL program from the clone at "NERSC", pointed at the made-up files that
test_t3p139.py builds. $T/settings.json has the names and sums that the program's constants get; $CHANGE is one thing that goes wrong."""
import importlib.util
import json
import os
import sys
from pathlib import Path

T = Path(os.environ["T"])
s = json.loads((T / "settings.json").read_text())
sys.path.insert(0, s["stubs"])
prog, argv = Path(sys.argv[1]).resolve(), sys.argv[2:]
change, _, what = os.environ.get("CHANGE", "").partition(":")
spec = importlib.util.spec_from_file_location("t3p139_probe", prog)
N = importlib.util.module_from_spec(spec)
sys.modules["t3p139_probe"] = N
spec.loader.exec_module(N)
for k in ("EVENTS", "BACKGROUND", "BANK_CV"):
    setattr(N, k, tuple(s[k]))
N.HYBRID, N.HYBRID_ARRAY = s["HYBRID"], s["HYBRID_ARRAY"]
N.CODE_PINS = s["CODE_PINS"]
N.PAIRS = {int(k): v for k, v in s["PAIRS"].items()}
N.noatime139.install()
if argv[0] == "run":
    a = dict(zip(argv[1::2], argv[2::2]))
    name = N.T.task_id(a["--arm"], a["--truth"], int(a["--split"]))
    if (change, what) == ("fail", name):
        print("made-up failure at line 12, 0.123456 against -1.5e-07, 3e-9 and nan", file=sys.stderr)
        sys.exit(7)
if argv[0] == "compare" and change == "pair":
    N.PAIRS[int(what)] = "0" * 64
if argv[0] == "compare" and change == "zero":
    N.ZERO_LIMIT = 0.0
sys.exit(N.main(argv))
