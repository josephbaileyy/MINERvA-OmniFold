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
    ("an outside file isn't hashed", "return h if h == P.LATER else h[:n]", "return P.LATER"),
    ("an outside file that isn't there passes", "return h if h == P.LATER else h[:n]", "return h[:n] if h != P.LATER else d8 * (n // 8)"),
    ("version 1's file passes in a new place", "    if sha(f)[:8] in old:\n", "    if False:\n"),
    ("a set of predictions isn't looked at", '    prediction_set(scratch / "run-e/pred", "ch")\n', ""),
    ("the figure's set isn't looked at", '    prediction_set(scratch / "predictions/fig10", "fig10")\n', ""),
    ("a set at 135 passes", '(rec.get("set"), rec.get("def")) != (which, "139")', 'rec.get("set") != which'),
    ("the other set passes", '(rec.get("set"), rec.get("def")) != (which, "139")', 'rec.get("def") != "139"'),
    ("a set without its record passes", 'if (d / "predictions.json").is_file() else {}', 'if (d / "predictions.json").is_file() else {"set": which, "def": "139"}'),
    ("version 1's predictions stay", '"path": n["path"], "sha256": P.LATER', '"sha256": P.LATER'),
    ("the predictions' label stays version 1's meta", '"meta": {"$tuple": ["prediction", n["name"]]}, ', ""),
    ("a prediction that is there isn't hashed", 'p["sha256"] = new_file(scratch / "predictions/fig10" / p["path"], old)', 'p["sha256"] = P.LATER'),
    ("Tune v1 only in one place", '    mods["fd_gencmp_e"]["TUNE"] = {**base["modules"]["fd_gencmp_e"]["TUNE"], **TUNE}\n', ""),
    ("the CH set in place of the figure's", 'G.SETS["fig10"]', 'G.SETS["ch"]'),
    ("the paper's chi2 stays", "return x.replace(*CHI2)", "return x"),
    ("the reference label stays", '    mods["fd_deposit_candidate"]["REFERENCE_LABEL"] = REFERENCE\n', ""),
    ("version 1's words for the run-period block", '["fd_cpl_addition"]["LABELS"] = "$todo"', '["fd_cpl_addition"]["LABELS"] = base["modules"]["fd_cpl_addition"]["LABELS"]'),
    ("version 1's words for V_F", '= vf_label(base["modules"]["fd_vf_addition"])', '= base["modules"]["fd_vf_addition"]["LABELS"]'),
    ("another text for V_F passes", "if hashlib.sha256(raw).hexdigest() != VF_LABEL[1]:", "if False:"),
    ("an entry of V_F's text is lost", '"; ".join(first), last', 'first[0], last'),
    ("the band factors aren't looked at", "    factors_applied(vf)\n", ""),
    ("a factor that isn't applied passes", 'any(b["active"] is not True for b in bands.values())', "False"),
    ("a truthy factor passes", 'b["active"] is not True', 'not b["active"]'),
    ("two bands pass", "len(bands) != 3 or ", ""),
    ("another record of the bands passes", 'hashlib.sha256(raw).hexdigest() != vf["PINS"]["blocks5d_json"] or ', ""),
    ("V_F's files don't name the run-period block", '            "period_labels_in_vf": True, ', '            "period_labels_in_vf": False, '),
    ("the data products carry no notes", '            "product_notes": NOTES,\n', ""),
    ("the deposit names a readout that doesn't exist", "    names[VF_READOUT[0]] = VF_READOUT[1]\n", ""),
    ("a missing input isn't named", '"run-e/inputs/s1/s1_assembly.npz", ', ""),
    ("every input is called missing", "if not (a.scratch / x).is_file())", ")"),
    ("Tune at version 1's path", '"path": "tune139/mnvtune_v1_xsec5d.npz"', '"path": "gen5d/mnvtune_v1_xsec5d.npz"'),
    ("the ch set where the figure's belongs", 'S + "predictions/fig10",', 'S + "predictions/ch",'),
    ("C_resp's path isn't its digest's", 'S + "cresp/cresp.npz",', 'S + "cresp139/cresp.npz",'),
    ("run-e elsewhere", 'S + "run-e",', 'S + "rune",'),
    ("V_F.csv at vf_inputs.json's place", '/record/V_F.csv": f"{V2}/fd/with-vf/inputs/V_F.csv"', '/record/V_F.csv": f"{V2}/fd/with-vf/inputs/vf_inputs.json"'),
    ("the sums of the other set", "{PRED}/fig10-SHA256SUMS", "{PRED}/ch-SHA256SUMS"),
    ("cresp.json at the report's place", '/cresp.json": f"{V2}/cresp/cresp.json"', '/cresp.json": f"{V2}/cresp/CRESP-REPORT.md"'),
    ("another folder for version 2", 'state/v2-5d-20261222"', 'state/v2-5d-20261223"'),
    ("two files at one place", "new = V2 + old[len(V1):]", 'new = V2 + old[len(V1):].replace("/nopl/", "/with/")'),
    ("a wrong target in the reference label", "NuWro and GiBUU on carbon (GiBUU in eight cells)", "NuWro and GiBUU on hydrocarbon"),
    ("a table entry nobody names passes", "if set(MOVED) | set(OUTSIDE) != used:", "if False:"),
    ("another processor's code passes", 'if here["core"] != "Zen":', "if False:"),
    ("a step isn't left out", '    "vatlas": "it reads F0b\'s readout, which version 2 doesn\'t make",\n', ""),
    ("the figures are left out", '    "eav": "not', '    "figures": "no", "eav": "not'),
    ("the machine only where the step runs", '({} if c in P.FRESH else {"upstream_made_on": here})', "{}"),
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
