"""Plants one error at a time in v2_newcov_check_plain.py and runs its tests: each must fail. python faults_plain.py <nd-unfolding of a checkout>"""
import shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ND = Path(sys.argv[1]).resolve(); NAME = "v2_newcov_check_plain.py"; src = (ND / NAME).read_text()
F = [
("scaling kept in the cells", 'cells["C_e"] + cells["C_model_abs"]', 'cells["C_e_infl"] + cells["C_model_abs"]'),
("scaling kept in the bins", 'N.projections(z, new, cells["C_e"], cells["C_e"])', 'N.projections(z, new, cells["C_e"], cells["C_e_infl"])'),
("no response", ' + cells["C_resp"]', ""), ("no run periods", ' + cells["C_PL5D"]', ""), ("no model part", ' + cells["C_model_abs"]', ""),
("first set unread", 'need(Q.bits(a, b) == 0, f"{k}: not', 'need(True, f"{k}: not'),
("growth allowed", 'need(np.all(np.diag(a) <=', 'need(True or np.all(np.diag(a) <='),
("none shrinks", "and np.trace(a) < np.trace(b)", ""),
("scaling left", 'need(not bins[f"{k}/sigma/inflation"].any()', "need(True"),
("other arrays", "need(set(bins) == set(bins1)", "need(True"),
("missing there", "need(want <= set(t)", "need(True"),
("f16 unread", 'Q.bits(cells["f"], t["f16"])', "0.0"),
("total unread", 'N.over_matrix(cells["C_plain"], t["C16_total"], cells["C_plain"])', "0.0"),
("cells unread", 'if not np.array_equal(bins[f"{k}/cells"], t[f"{k}/cells"]):', "if False:"),
("g unread", 'for x in ("f", "g")}}\n        out', 'for x in ("f",)}}\n        out'),
("f unread", 'for x in ("f", "g")}}\n        out', 'for x in ("g",)}}\n        out'),
("V unread", 'N.over_matrix(bins[f"{k}/V"], t[f"{k}/V"], bins[f"{k}/V"])', "0.0"),
("exit 0", "return 3 if over", "return 0 if over"),
("overwrites", 'need(not a.out.exists(), f"{a.out} exists")\n    cells1', "cells1"),
("open folder", "os.mkdir(a.out, 0o700)", "os.mkdir(a.out); os.chmod(a.out, 0o755)"),
]


def one(f):
    n, a, b = f
    if src.count(a) != 1:
        return n, "NOT APPLIED"
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        for p in ND.glob("*.py"):
            shutil.copy(p, d / p.name)
        (d / "ensemble").symlink_to(ND / "ensemble")
        (d / "tests").mkdir()
        for k in ("test_v2_newcov_check.py", "test_v2_newcov_check_plain.py"):
            shutil.copy(ND / "tests" / k, d / "tests" / k)
        (d / NAME).write_text(src.replace(a, b))
        r = subprocess.run([sys.executable, "-B", "tests/test_v2_newcov_check_plain.py"], cwd=d, capture_output=True, text=True, timeout=300)
    last = [x for x in r.stderr.splitlines() if x.strip()][-1]
    return n, "caught" if r.returncode and "FAILED" in last else f"BROKEN {last}" if r.returncode else "SURVIVED"


with ThreadPoolExecutor(4) as ex:
    got = list(ex.map(one, F))
for n, how in got:
    if how != "caught":
        print(n, how, sep=": ")
print(len(got), "errors planted,", sum(h == "caught" for _, h in got), "caught")
