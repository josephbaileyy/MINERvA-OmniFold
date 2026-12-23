"""compare_measures.py passes when only the shares differ, and fails on anything else.    test_compare_measures.py PROJECTION_DIR (a rehearsal's)"""
import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_measures as cm  # noqa: E402

OLD = Path(sys.argv[1]).resolve()


def run(arrays=None, words=None, controls=None, rehash=True):
    with tempfile.TemporaryDirectory() as t:
        new = Path(t) / "new"
        shutil.copytree(OLD, new)
        a = dict(np.load(new / "projection.npz"))
        d, c = (json.loads((new / f).read_text()) for f in ("projection.json", "controls.json"))
        for change, x in ((arrays, a), (words, d), (controls, c)):
            if change:
                change(x)
        np.savez(new / "projection.npz", **a)
        (new / "projection.json").write_text(json.dumps(d))
        if rehash:
            c["outputs_sha256"] = {f: hashlib.sha256((new / f).read_bytes()).hexdigest() for f in c["outputs_sha256"]}
        (new / "controls.json").write_text(json.dumps(c))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cm.main(OLD, new)
        return rc, out.getvalue()


def shares(d):
    for b in ("M205", "P-pT", "P-pz", "TOT"):
        d["views"][b]["added_share"] = [x * (1 + 1e-12) + 1e-300 for x in d["views"][b]["added_share"]]
    d["left_out_share_other_binnings"] *= 1 + 1e-12


def one_bit(a):
    a["M205/f"] = a["M205/f"].copy()
    a["M205/f"][7] = np.nextafter(a["M205/f"][7], np.inf)


def ok(what, cond, said=""):
    print(("ok   " if cond else "FAIL ") + what, said if not cond else "")
    if not cond:
        raise SystemExit(1)


r = run()
ok("the same numbers pass", r[0] == 0 and " 0 shares differ, 0 others" in r[1], r[1])
r = run(words=shares)
ok("only the five shares differ: pass", r[0] == 0 and " 5 shares differ, 0 others" in r[1], r[1])
r = run(arrays=one_bit, words=shares)
ok("one bit of one central value: fail", r[0] == 3 and "M205/f: not the same bits" in r[1], r[1])
r = run(arrays=lambda a: a.pop("M205/V"))
ok("an array is missing: fail", r[0] == 3 and "M205/V: only in one" in r[1], r[1])
r = run(words=lambda d: d.update(schema="other"))
ok("another entry of projection.json: fail", r[0] == 3 and "projection.json schema" in r[1], r[1])
r = run(controls=lambda c: c["code_sha256"].update({"v2_union_cells.py": "0"}))
ok("another program's sha256: fail", r[0] == 3 and "v2_union_cells.py" in r[1], r[1])
r = run(words=shares, rehash=False)
ok("a file that its controls.json doesn't name: fail", r[0] == 3 and "is not the file" in r[1], r[1])
print("PASS")
