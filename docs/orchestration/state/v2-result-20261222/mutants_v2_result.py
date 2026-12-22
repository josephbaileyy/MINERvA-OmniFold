#!/usr/bin/env python3
"""Broken copies of nd-unfolding/v2_result.py, each run against tests/test_v2_result.py. The broken text is handed to the tests in memory;
no file is changed.
    python3 -B mutants_v2_result.py        exit 0 when the tests pass and every broken copy fails them"""
import subprocess
import sys
from pathlib import Path

ND = Path(__file__).resolve().parents[4] / "nd-unfolding"
SRC = ND / "v2_result.py"
M = [
    ("a file isn't checked", 'need(hashlib.sha256(raw).hexdigest() == want, f"{path} is not the pinned file")', "pass"),
    ("another readout passes", 'rec.get("schema") == "fd-cpl-block/1" and ', ""),
    ("a missing control passes", 'rec["controls_passed"] == CONTROLS and ', ""),
    ("other cells pass", ' and rec["cells"] == A.CELLS', ""),
    ("the readout of another block passes", '    need(rec["npz"]["sha256"] == block[1], "the readout is of another block")\n', ""),
    ("a block made with another C_resp passes", '    need(rec["inputs_sha256"]["cresp_npz"] == cresp[1], "the block was made with another C_resp")\n', ""),
    ("a run that didn't end with 0 passes", ' r["rc"]) == ("v2", "cpl-block", 0)', ') == ("v2", "cpl-block")'),
    ("another command's record passes", '(r["profile"], r["command"], r["rc"]) == ("v2", "cpl-block", 0)', '(r["profile"], r["rc"]) == ("v2", 0)'),
    ("another profile's record passes", '(r["profile"], r["command"], r["rc"]) == ("v2", "cpl-block", 0)', '(r["command"], r["rc"]) == ("cpl-block", 0)'),
    ("files from two places pass", "need(all(Path(x)", "need(True or all(Path(x)"),
    ("a file of version 1 passes", '    need(not set(rec["inputs_sha256"].values()) & set(V1.values()), "the block was made with a file of version 1")\n', ""),
    ("the run's record isn't looked at", "    one_run(record, block[0], block_json[0])\n", ""),
    ("C_resp's own array isn't compared", 'np.array_equal(b["C_resp"], c["C_resp"])', "True"),
    ("single precision passes", "all(v.dtype == np.float64 for v in R.values()) and ", ""),
    ("the two matrices are swapped", '"reported": b[A.REPORTED], "nopl": c["C_total_resp"]', '"reported": c["C_total_resp"], "nopl": b[A.REPORTED]'),
    ("nopl is C_resp", '"nopl": c["C_total_resp"]', '"nopl": c["C_resp"]'),
    ("the difference isn't checked", '<= TOL * float(np.abs(np.diag(R["reported"])).max())', "<= np.inf"),
    ("the difference is checked loosely", "TOL = 1e-12", "TOL = 1e-6"),
    ("its reader's checks don't run", "        W.v2_result(p, h) ", "        pass "),
    ("it writes over a file", '    need(not os.path.lexists(a.out), f"{a.out} exists already")\n', ""),
    ("it writes over a file made meanwhile", "        os.link(p, a.out)", "        os.replace(p, a.out)"),
    ("the printed sha256 is another", "wrote {a.out} {h}", "wrote {a.out} {h[::-1]}"),
]
RUN = """import sys, types, unittest
sys.path[:0] = [{nd!r}, {nd!r} + '/tests']
m = types.ModuleType('v2_result'); m.__file__ = {src!r}; sys.modules['v2_result'] = m
exec(compile(sys.stdin.read(), {src!r}, 'exec'), m.__dict__)
import test_v2_result as T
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
