#!/usr/bin/env python3
"""Broken copies of nd-unfolding/v2_profile.py, each run against tests/test_v2_profile.py. The broken text is handed to the tests in memory;
no file is changed.
    python3 -B mutants_v2_profile.py        exit 0 when the tests pass and every broken copy fails them"""
import subprocess
import sys
from pathlib import Path

ND = Path(__file__).resolve().parents[4] / "nd-unfolding"
SRC = ND / "v2_profile.py"
M = [
    ("version 1's C_model stays", '    "nd-unfolding/pv-ladder/readouts/cmodel_5d.json": CMODEL,\n', ""),
    ("the C_model digest is left for later", "sha(REPO / new)[:len(x)] if new == CMODEL else P.LATER", "P.LATER"),
    ("a replaced file keeps its digest", "return x if new is None else sha(REPO / new)", "return x if new is None or new != CMODEL else sha(REPO / new)"),
    ("a carried digest is left for later", "return x if new is None else sha(REPO / new)", "return P.LATER if new is None else sha(REPO / new)"),
    ("the period readouts stay version 1's", '"fd/readout/fd_f1", ', '"fd/readout/fd_f1", "fd/readout/fd_ct", '),
    ("all readouts without C_PL stay version 1's", '"fd/readout/fd_f0", ', '"fd/readout/fd_", '),
    ("F0b moves", '"fd/readout/fd_f0", "fd/readout/fd_f1", ', '"fd/readout/fd_f1", '),
    ("the V_F inputs stay version 1's", '    f"{B5D}/record/V_F.csv": f"{V2}/fd/with-vf/inputs/V_F.csv",\n', ""),
    ("C_resp's report stays version 1's", '    f"{CRESP}/CRESP-REPORT.md": f"{V2}/cresp/CRESP-REPORT.md",\n', ""),
    ("the assembly's digest stays version 1's", '"db000707": "s1/s1_assembly.npz", ', ""),
    ("an outside file isn't hashed", "return sha(f)[:n] if f.is_file() else P.LATER", "return P.LATER"),
    ("an outside file that isn't there passes", "return sha(f)[:n] if f.is_file() else P.LATER", "return sha(f)[:n] if f.is_file() else d8 * (n // 8)"),
    ("version 1's predictions stay", '"path": n["path"], "sha256": P.LATER', '"sha256": P.LATER'),
    ("the predictions' label stays version 1's meta", '"meta": {"$tuple": ["prediction", n["name"]]}, ', ""),
    ("a prediction that is there isn't hashed", 'p["sha256"] = sha(f) if f.is_file() else P.LATER', 'p["sha256"] = P.LATER'),
    ("Tune v1 only in one place", '    mods["fd_gencmp_e"]["TUNE"] = {**base["modules"]["fd_gencmp_e"]["TUNE"], **TUNE}\n', ""),
    ("the CH set in place of the figure's", 'G.SETS["fig10"]', 'G.SETS["ch"]'),
    ("the paper's chi2 stays", "return x.replace(*CHI2)", "return x"),
    ("the reference label stays", '    mods["fd_deposit_candidate"]["REFERENCE_LABEL"] = REFERENCE\n', ""),
    ("version 1's words fill in for missing ones", 'texts.get(m, "$todo")', 'texts.get(m, base["modules"][m]["LABELS"])'),
    ("a table entry nobody names passes", "if set(MOVED) | set(OUTSIDE) != used:", "if False:"),
    ("another processor's code passes", 'if here["core"] != "Zen":', "if False:"),
    ("a step isn't left out", '    "vatlas": "it reads F0b\'s readout, which version 2 doesn\'t make",\n', ""),
    ("the figures are left out", '    "eav": "not', '    "figures": "no", "eav": "not'),
    ("the machine only where the step runs", '({} if c in P.FIRST else {"upstream_made_on": here})', "{}"),
]
RUN = """import sys, types, unittest
sys.path[:0] = [{nd!r}, {nd!r} + '/tests']
m = types.ModuleType('v2_profile'); m.__file__ = {src!r}; sys.modules['v2_profile'] = m
exec(compile(sys.stdin.read(), {src!r}, 'exec'), m.__dict__)
import test_v2_profile as T
assert T.M is m
unittest.main(module=T, argv=['x'])
"""


def run(text: str, whole: bool = False) -> tuple[int, list]:
    code = RUN.format(nd=str(ND), src=str(SRC))
    r = subprocess.run([sys.executable, "-B", "-c", code], input=text, capture_output=True, text=True, timeout=120)
    return r.returncode, [ln for ln in r.stderr.splitlines() if ln.startswith(("FAIL:", "ERROR:", "Ran"))] or r.stderr.splitlines()[-1:]


src = SRC.read_text()
rc, said = run(src)
print("unbroken:", rc, said)
bad = rc
for name, a, b in M:
    if src.count(a) != 1:
        sys.exit(f"STOP: {name}: its text is there {src.count(a)} times")
    rc, said = run(src.replace(a, b))
    ok = rc != 0 and said and said[-1].startswith("Ran")
    bad += not ok
    print("CAUGHT  " if ok else "MISSED  ", name, "|", said[0][:120] if said else "")
print("all caught" if not bad else "NOT all caught", f"({len(M)} broken copies)")
sys.exit(bool(bad))
