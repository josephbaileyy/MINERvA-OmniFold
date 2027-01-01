#!/usr/bin/env python3
"""Planted faults for check_moved.py: each must make test_check_moved.py fail. usage: mutants_check_moved.py [first last]"""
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
    ("W left out", "for j in range(5)), z[\"bkg_w\"])\n    record", "for j in (0, 1, 2, 3, 3)), z[\"bkg_w\"])\n    record"),
    ("only the first row of a block compared", "if np.array_equal(saved[i:i + len(k)], k)]", "]"),
    # either of the two checks finds a gap; they differ only for blocks that overlap
    ("a gap between the blocks accepted", "        if at[p] != end:\n            return None, f\"{p} starts at row {at[p]}, not {end}\"\n        end += len(files[p])\n", "        end = n\n"),
    ("rows left over at the end accepted", "if end == n else", "if True else"),
    ("one period passes as the whole", '"partial": partial', '"partial": False'),
    ("the whole file is compared as if one period were missing", 'partial = set(files) < set(cfg["periods"])', "partial = True"),
    ("an unknown period accepted", 'if not files or not set(files) <= set(cfg["periods"]):', "if not files:"),
    ("the marked rows not compared", '        if not np.array_equal(moved[p]["entry"], t[p]["entry"][may]):', "        if False:"),
    ("a variation read at the wrong rows", "at[p] + (np.cumsum(ok[p]) - 1)[may][inside]", "at[p] + np.cumsum(ok[p])[may][inside]"),
    ("a difference in the bank isn't counted", "        if d:\n            out[\"bank\"]", "        if d > 5:\n            out[\"bank\"]"),
    ("not-a-number on one side accepted", "~(np.isnan(x) & np.isnan(y))", "~(np.isnan(x) | np.isnan(y))"),
    ("not-a-number on both sides refused", " & ~(np.isnan(x) & np.isnan(y))", ""),
    ("a shifted version's weight not compared", 'lat[p]["w_reco"][m] * pot\n', 'lat[p]["w_reco"][m] * 0 + old.view(float).reshape(len(old), -1)[0, 5]\n'),
    ("the new shifted rows rounded to float32", 'np.column_stack([lat[p][f"reco_{a}"][m] for a in AXES])', 'np.column_stack([f32(lat[p][f"reco_{a}"][m]) for a in AXES]).astype(float)'),
    ("both sides of the shifted rows rounded", [('old = keys(*(z["bkg_reco"][:, j] for j in range(5)), z["bkg_w"])\n        new, both = {}, {}', 'old = keys(*(f32(z["bkg_reco"][:, j]) for j in range(5)), z["bkg_w"])\n        new, both = {}, {}'), ('np.column_stack([lat[p][f"reco_{a}"][m] for a in AXES])', 'np.column_stack([f32(lat[p][f"reco_{a}"][m]) for a in AXES]).astype(float)')], None),
    ("a shifted weight rounded on both sides", [('old = keys(*(z["bkg_reco"][:, j] for j in range(5)), z["bkg_w"])\n        new, both = {}, {}', 'old = keys(*(z["bkg_reco"][:, j] for j in range(5)), f32(z["bkg_w"]))\n        new, both = {}, {}'), ('lat[p]["w_reco"][m] * pot\n', 'f32(lat[p]["w_reco"][m] * pot).astype(float)\n')], None),
    ("another number format accepted", "if d[k].dtype != want:", "if False:"),
    ("the shifted files expected in float32", '"shifted": {"bkg_reco": "float64"', '"shifted": {"bkg_reco": "float32"'),
    ("another shifted version compared", 'm = (lat[p]["u"] == u)', 'm = (lat[p]["u"] == (u + 1) % 10)'),
    ("shifted rows that differ accepted", '            bad.append(f"shifted: {n}: {why}")', "            pass"),
    ("weights that differ aren't counted", "int((a != b).sum())", "0"),
    ("the ratio of the weights upside down", "a[b != 0] / b[b != 0]", "b[b != 0] / a[b != 0]"),
    ("coordinates that differ called the same", '"coordinates": why or "agree"', '"coordinates": "agree"'),
    ("the entries not compared with November", 'if all_ != cfg["counts"][p][0]:', "if False:"),
    ("the background rows not compared with November", 'if len(may) != cfg["counts"][p][1]:', "if False:"),
    ("the marks not made again", "if not may.any() or not np.array_equal(may, moves(t[p])):", "if not may.any():"),
    ("no row to move accepted", "if not may.any() or not np.array_equal", "if not np.array_equal"),
    ("the shifted marks not made again", 'if not np.array_equal(lat[p]["may_move"] == 1, moves(lat[p])):', "if False:"),
    ("marks without the neutrino", '(t["nu_pdg"] == 14) & (t["current"] == 1)', '(t["current"] == 1)'),
    ("marks without the current", '(t["nu_pdg"] == 14) & (t["current"] == 1)', '(t["nu_pdg"] == 14)'),
    ("marks without the lower edges", 'ok &= (t[f"true_{a}"] >= lo) & (t[f"true_{a}"] <= hi)', 'ok &= (t[f"true_{a}"] <= hi)'),
    ("marks without the upper edges", 'ok &= (t[f"true_{a}"] >= lo) & (t[f"true_{a}"] <= hi)', 'ok &= (t[f"true_{a}"] >= lo)'),
    ("recoil that isn't finite accepted", "or not all(np.isfinite(m[k]).all() for k in recoil)", ""),
    ("E_avail from the blobs not looked at", "EAVAIL_SCALE * (m[\"blob_all\"] - m[\"fuzz\"]) / 1000 - ea", "ea - ea"),
    ("q0 not looked at", "np.sqrt(q3 ** 2 + W ** 2) - m[\"q0\"] / 1000 - NUCLEON", "q3 - q3"),
    ("rows without W compared as well", "- NUCLEON)[W > 0]", "- NUCLEON)[W > -1]"),
    ("a wide limit for the recoil", "0.938272013) / 2.5, 1e-9", "0.938272013) / 2.5, 1e-3"),
    ("the blobs' sum not reported", 'if k.startswith("blob_") and k != "blob_all") - m["blob_all"]).max()', 'if k.startswith("blob_") and k != "blob_all") * 0).max()'),
    ("the parts' order not reported", "(q < np.maximum.accumulate(q)).sum()", "0"),
    ("a missing truth-mode weight accepted", "if (np.isfinite(wr) & ~np.isfinite(wt)).any():", "if False:"),
    ("the central truth-mode weight not looked at", 'for n in ["cv", *names]:', "for n in names:"),
    ("other ratios not reported", "            if d:\n                out", "            if False:\n                out"),
    ("true values not reported", '(~np.isfinite(t[p][f"true_{a}"][may])).sum()', "0"),
    ("a broken file isn't refused", "    except OSError:\n        f = None\n", "    except ZeroDivisionError:\n        f = None\n"),
    ("a file that can't be opened isn't refused", '        stop(f"{path}: {e}")\n', "        raise\n"),
    ("empty lists not looked at", "    if not len(want) or not len(have):\n", "    if False:\n"),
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
first, last = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) == 3 else (1, len(FAULTS))
bad = 0
for n, (name, a, b) in enumerate(FAULTS, 1):
    if not first <= n <= last:
        continue
    pairs, text = a if isinstance(a, list) else [(a, b)], SRC
    if any(SRC.count(x) != 1 for x, _ in pairs):
        print(f"{n:2d} NOT PLANTED ({[SRC.count(x) for x, _ in pairs]} places)  {name}", flush=True)
        bad += 1
        continue
    for x, y in pairs:
        text = text.replace(x, y)
    with tempfile.TemporaryDirectory() as d:
        (p := Path(d) / "check_moved.py").write_text(text)
        r = subprocess.run([sys.executable, "-B", str(HERE / "test_check_moved.py"), "-f"], capture_output=True, text=True, env={**os.environ, "CHECK_MOVED": str(p)})
    by = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", r.stderr, re.M)))
    bad += not by
    print(f"{n:2d} {'found' if by else 'NOT FOUND'}  {name}: {', '.join(by)}", flush=True)
print(f"{last - first + 1 - bad} of {last - first + 1} found")
sys.exit(bool(bad))
