#!/usr/bin/env python3
"""Planted faults for check_moved.py: each must make test_check_moved.py fail."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE / "check_moved.py").read_text()
FAULTS = [
    ("the range isn't applied", "        ok &= (c[:, j] >= lo) & (c[:, j] <= hi)\n", "        pass\n"),
    ("coordinates not rounded as saved", '    new = {p: keys(*(f32(t[p][f"reco_{a}"][ok[p]])', '    new = {p: keys(*((t[p][f"reco_{a}"][ok[p]])'),
    ("weights without the POT ratio", 't[p]["w_reco"][ok[p]] * pot)', 't[p]["w_reco"][ok[p]])'),
    ("W left out", "for j in range(5)), z[\"bkg_w\"])\n        record", "for j in (0, 1, 2, 3, 3)), z[\"bkg_w\"])\n        record"),
    ("only the first row of a block compared", "if np.array_equal(saved[i:i + len(k)], k)]", "]"),
    # either of the two checks finds a gap; they differ only for blocks that overlap
    ("a gap between the blocks accepted", "        if at[p] != end:\n            return None, f\"{p} starts at row {at[p]}, not {end}\"\n        end += len(files[p])\n", "        end = n\n"),
    ("rows left over at the end accepted", "if end == n else", "if True else"),
    ("one period passes as the whole", '"partial": partial', '"partial": False'),
    ("the whole file is compared as if one period were missing", 'partial = set(files) < set(cfg["periods"])', "partial = True"),
    ("an unknown period accepted", 'if not files or not set(files) <= set(cfg["periods"]):', "if not files:"),
    ("one period may have more shifted rows than there are", "rows > len(saved) if partial else", "False if partial else"),
    ("the marked rows not compared", '        if not np.array_equal(moved[p]["entry"], t[p]["entry"][may]):', "        if False:"),
    ("a variation read at the wrong rows", "at[p] + (np.cumsum(ok[p]) - 1)[may][inside]", "at[p] + np.cumsum(ok[p])[may][inside]"),
    ("a difference in the bank isn't counted", "        if d:\n", "        if d > 5:\n"),
    ("not-a-number on one side accepted", "~(np.isnan(x) & np.isnan(y))", "~(np.isnan(x) | np.isnan(y))"),
    ("not-a-number on both sides refused", " & ~(np.isnan(x) & np.isnan(y))", ""),
    ("a shifted version's weight not compared", '["w_reco"][m] * pot))\n        want', '["w_reco"][m] * 0 + saved.view(float).reshape(len(saved), -1)[0, 5]))\n        want'),
    ("another shifted version compared", '(lat[p]["u"] == u)', '(lat[p]["u"] == (u + 1) % 10)'),
    ("the number of shifted rows not compared", "if (rows > len(saved) if partial else rows != len(saved)) or lost:", "if lost:"),
    ("shifted rows that aren't found accepted", "rows != len(saved)) or lost:", "rows != len(saved)):"),
    ("the order isn't compared", 'k = np.searchsorted(places, at, "right")', "k = 0"),
    ("true coordinates of the signal not compared", '"MCgen"]\n', '"MCgen"] * 0\n'),
    ("signal rows that aren't found accepted", "if lost or far or not len(want):", "if far or not len(want):"),
    ("the saved files' sums not compared", "if pins.get(str(path)) != h.hexdigest():", "if False:"),
    ("the POT ratio upside down", 'record["data_pot"] / record["mc_pot"]', 'record["mc_pot"] / record["data_pot"]'),
    ("another true E_avail accepted", "if lost or far or not len(want):", "if lost or not len(want):"),
    ("one step counts as wrong", "(~near & (a != b))", "(a != b)"),
    ("one step only upwards", " | (a == np.nextafter(b, f32(-np.inf)))", ""),
    ("true q3 left out as well", "np.delete(gen, 2, 1).T", "np.delete(gen, 2, 1)[:, [0, 1, 1, 3]].T"),
    ("a partly read file accepted", "all_ != got", "False"),
    ("another pion mass accepted", 'or pion != "139.57"', ""),
    ("another period's file accepted", "if name != p or", "if"),
    ("a missing variation accepted", 'if sorted(map(short, names)) != sorted(cfg["bank"]) or', "if"),
    ("the second part of the prefix kept", "^GENIE_(D2_|EP_)?", "^GENIE_"),
    ("one file for two variations accepted", 'or len(set(cfg["bank"].values())) != 175', ""),
    ("writes over a report", 'open(argv[1], "x")', 'open(argv[1], "w")'),
    ("always passes", "return int(bool(bad))", "return 0"),
]
bad = 0
for n, (name, a, b) in enumerate(FAULTS, 1):
    if SRC.count(a) != 1:
        print(f"{n:2d} NOT PLANTED ({SRC.count(a)} places)  {name}", flush=True)
        bad += 1
        continue
    with tempfile.TemporaryDirectory() as d:
        (p := Path(d) / "check_moved.py").write_text(SRC.replace(a, b))
        r = subprocess.run([sys.executable, "-B", str(HERE / "test_check_moved.py")], capture_output=True, text=True, env={**os.environ, "CHECK_MOVED": str(p)})
    by = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", r.stderr, re.M)))
    bad += not by
    print(f"{n:2d} {'found' if by else 'NOT FOUND'}  {name}: {', '.join(by)}", flush=True)
print(f"{len(FAULTS) - bad} of {len(FAULTS)} found")
sys.exit(bool(bad))
