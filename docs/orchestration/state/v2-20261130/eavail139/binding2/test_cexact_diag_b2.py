"""eavail139_cexact_diag.py (the C-EXACT diagnostic, read-only) on synthetic omnifiles: it names the differing column
and rows, reproduces C-EXACT's own multiset digest, tells a reordered file (multiset equal, positions differ) from a
changed one, prints ONE stdout JSON object, and refuses a wrong CV pin, an existing report and a lateral that is the CV
without writing anything.

    python3 -B test_cexact_diag_b2.py
"""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eavail139_cexact as cx  # noqa: E402
import eavail139_cexact_diag as dg  # noqa: E402

try:
    import uproot
except ImportError:                                  # the binding's local venv has it; skip loudly elsewhere
    uproot = None


@unittest.skipIf(uproot is None, "uproot is not installed")
class Diag(unittest.TestCase):
    def setUp(self):
        self._open = cx.open_noatime
        cx.open_noatime = lambda p: open(p, "rb")   # macOS: no O_NOATIME (the job runs cexact's real opener)

    def tearDown(self):
        cx.open_noatime = self._open

    def test_the_diagnostic(self):
        so = io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(io.StringIO()):
            self.run_cases()
        for line in so.getvalue().splitlines():         # each call printed exactly one JSON object
            self.assertIsInstance(json.loads(line), dict)
        self.assertEqual(len(so.getvalue().splitlines()), 7)

    def run_cases(self):
        rng = np.random.default_rng(1)
        n = 1000
        base = {k: rng.normal(size=n) for k in cx.TUPLE}
        base["MC_npip"] = rng.integers(0, 3, n).astype(np.int32)
        def write(path, cols):
            with uproot.recreate(path) as f:
                for t in cx.TREES:
                    f[t] = cols
        d = tempfile.mkdtemp()
        cvp, l1, l2 = (os.path.join(d, x) for x in ("cv.root", "l1.root", "l2.root"))
        write(cvp, base)
        lat = dict(base); w = base["w_truth"].copy(); w[[3, 50, 700]] *= 1.1; lat["w_truth"] = w
        write(l1, lat)
        write(l2, base)
        cvsha = hashlib.sha256(open(cvp, "rb").read()).hexdigest()
        out = os.path.join(d, "r.json")
        rc = dg.main(["--cv", cvp, "--cv-sha256", cvsha, "--lateral", l1, "--lateral", l2, "--out", out])
        assert rc == 0, rc
        r = json.load(open(out))
        t = r["laterals"][l1]["mc_signal_reco"]
        assert t["columns_positional_differ"] == ["w_truth"], t["columns_positional_differ"]
        assert t["columns_multiset_differ"] == ["w_truth"]
        c = t["columns"]["w_truth"]
        assert c["positional_rows_differ"] == 3 and [e["row"] for e in c["examples"]] == [3, 50, 700], c
        assert abs(c["ratio_lateral_over_cv_quantiles"]["0.5"] - 1.1) < 1e-12
        assert t["row_alignment"]["rows_equal_in_all_of_them"] == n
        assert t["digest_equal"] is False and r["laterals"][l2]["mc_signal_reco"]["digest_equal"] is True
        # C-EXACT's digest is reproduced
        assert t["digest"]["cv"] == cx.multiset_digest(cx.canonical_rows([base[k] for k in cx.TUPLE]))
        assert r["laterals"][l2]["mc_truth_denom"]["columns_positional_differ"] == []
        assert r["cv_within"]["trees_positionally_identical"] is True
        # a reordered lateral: multiset equal, positional differ, alignment says so
        perm = rng.permutation(n); l3 = os.path.join(d, "l3.root")
        write(l3, {k: v[perm] for k, v in base.items()})
        out3 = os.path.join(d, "r3.json")
        assert dg.main(["--cv", cvp, "--cv-sha256", cvsha, "--lateral", l3, "--out", out3]) == 0
        t3 = json.load(open(out3))["laterals"][l3]["mc_signal_reco"]
        assert t3["columns_multiset_differ"] == [] and len(t3["columns_positional_differ"]) == 7, t3["columns_positional_differ"]
        # Copilot MINOR 1: one column's values exchanged between two rows: every column multiset is equal, yet the
        # tuples (and C-EXACT's digest) differ; the positional comparison and digest_equal say so
        l4 = os.path.join(d, "l4.root"); sw = dict(base); e = base["MC_q3"].copy(); e[[10, 20]] = e[[20, 10]]
        sw["MC_q3"] = e
        write(l4, sw)
        out4 = os.path.join(d, "r4.json")
        assert dg.main(["--cv", cvp, "--cv-sha256", cvsha, "--lateral", l4, "--out", out4]) == 0
        t4 = json.load(open(out4))["laterals"][l4]["mc_signal_reco"]
        assert t4["columns_multiset_differ"] == [] and t4["columns_positional_differ"] == ["MC_q3"], t4
        assert t4["digest_equal"] is False and t4["columns"]["MC_q3"]["positional_rows_differ"] == 2
        # Copilot MINOR 2: a NaN against a number: the report is strict JSON, the NaN written as "nan"
        l5 = os.path.join(d, "l5.root"); nn = dict(base); w5 = base["w_truth"].copy(); w5[7] = np.nan
        nn["w_truth"] = w5
        write(l5, nn)
        out5 = os.path.join(d, "r5.json")
        assert dg.main(["--cv", cvp, "--cv-sha256", cvsha, "--lateral", l5, "--out", out5]) == 0
        def strict(c):
            raise ValueError(f"non-standard JSON constant {c}")
        c5 = json.loads(open(out5).read(), parse_constant=strict)["laterals"][l5]["mc_signal_reco"]["columns"]["w_truth"]
        assert c5["examples"] == [{"row": 7, "cv": float(base["w_truth"][7]), "lateral": "nan"}], c5["examples"]
        assert c5["positional_rows_nan_against_a_number"] == 1 and c5["positional_max_abs_delta"] == "nan", c5
        # refusals: a wrong pin, an existing report, a lateral that is the CV
        assert dg.main(["--cv", cvp, "--cv-sha256", "0"*64, "--lateral", l1, "--out", os.path.join(d, "x.json")]) == 2
        assert dg.main(["--cv", cvp, "--cv-sha256", cvsha, "--lateral", l1, "--out", out]) == 2
        assert dg.main(["--cv", cvp, "--cv-sha256", cvsha, "--lateral", cvp, "--out", os.path.join(d, "y.json")]) == 2
        assert not os.path.exists(os.path.join(d, "x.json")) and not os.path.exists(os.path.join(d, "y.json"))


if __name__ == "__main__":
    unittest.main()
