#!/usr/bin/env python3
"""Tests of eavail139_cvread.py: the measuring logic on small synthetic npz files laid out like the inference under
test (legacy -9999 in truth pt/pz with a finite E_avail; NaN in the bank on those rows; the redump without them), the
protected-path refusal before any open, the O_NOATIME and regular-file refusals, and a change during the read.
The arrays are synthetic: these tests check the counting, not the answer (the read's real output is the answer)."""
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("cvread", HERE / "eavail139_cvread.py")
cvread = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cvread)

N, NS = 3000, 2801          # rows; the 2,801 legacy rows the binding expects


def build(d, eavail_mismatch=0, sentinel_in_eavail=False):
    rng = np.random.default_rng(7)
    g = rng.uniform(0.1, 5.0, (N, 5)).astype(np.float32)
    sent = np.zeros(N, bool)
    sent[rng.choice(N, NS, replace=False)] = True
    g_v = g.copy()
    g_v[sent, 0] = g_v[sent, 1] = np.float32(-9999.0)        # truth pt/pz, as patch.py:830-831 writes them
    if sentinel_in_eavail:
        g_v[sent, 2] = np.float32(-9999.0)
    g_b = g.copy()
    g_b[sent, 0] = g_b[sent, 1] = np.nan
    if eavail_mismatch:
        idx = np.flatnonzero(~sent)[:eavail_mismatch]
        g_b[idx, 2] = np.nextafter(g_b[idx, 2], np.float32(10))   # one ulp off, outside the sentinel rows
    reco = rng.uniform(0, 1, (N, 5)).astype(np.float32)
    pr, pt = rng.uniform(size=N) > 0.3, np.ones(N, bool)
    meas = rng.uniform(0, 1, (40, 5)).astype(np.float32)
    common = dict(MCreco=reco, pass_reco=pr, pass_truth=pt, measured=meas, axes=np.array(["eavail", "q3", "W"]))
    np.savez(d / "v2.npz", MCgen=g_v, **common)
    np.savez(d / "bank.npz", MCgen=g_b, **common)
    keep = ~sent
    np.savez(d / "rd.npz", MCgen=g[keep], MCreco=reco[keep], pass_reco=pr[keep], pass_truth=pt[keep], measured=meas,
             axes=common["axes"])
    return {"v2": str(d / "v2.npz"), "bank": str(d / "bank.npz"), "redump": str(d / "rd.npz")}


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(prefix="cvread-test-")
        self.addCleanup(self.td.cleanup)
        self.d = Path(self.td.name)
        self.addCleanup(mock.patch.stopall)
        if not hasattr(os, "O_NOATIME"):
            # macOS has no O_NOATIME: a stand-in flag value, and atime left out of the identity, which is what the real
            # flag guarantees on Linux (the change test moves mtime, so it is still detected)
            mock.patch.object(os, "O_NOATIME", 0, create=True).start()
            real_ident = cvread.ident
            mock.patch.object(cvread, "ident", lambda st: dict(real_ident(st), atime_ns=0)).start()

    def run_main(self, inputs):
        mock.patch.object(cvread, "INPUTS", inputs).start()
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cvread.main()
        return rc, json.loads(buf.getvalue())


class TestMeasure(Base):
    def test_legacy_rows_are_in_pt_pz_not_eavail(self):
        rc, out = self.run_main(build(self.d))
        self.assertEqual(rc, 0, out)
        r = out["result"]
        self.assertEqual([c["eq_minus9999"] for c in r["v2_cols"]], [NS, NS, 0, 0, 0])
        self.assertEqual([c["nonfinite"] for c in r["bank_cols"]], [NS, NS, 0, 0, 0])
        self.assertEqual(r["redump_overlap"]["col2_eq_minus9999"]["count"], 0)      # the equiv unit's mask finds none
        o = r["redump_overlap"]["col0_eq_minus9999"]
        self.assertEqual((o["count"], o["rows_left"]), (NS, N - NS))
        self.assertTrue(o["MCreco_equal_in_order"] and o["pass_reco_equal_in_order"] and o["pass_truth_equal_in_order"])
        self.assertEqual(o["mcgen_differ_per_col"], [0, 0, 0, 0, 0])
        self.assertEqual(r["redump_overlap"]["any_lt_minus9000"]["idx_sha256"], o["idx_sha256"])
        al = r["alignment_v2_bank"]
        self.assertEqual((al["sentinel_rows"], al["differ_outside_sentinel_rows"]), (NS, 0))
        self.assertTrue(al["check_alignment_would_pass_mcgen"] and al["MCreco_equal"] and al["measured_equal"])
        self.assertEqual(al["sentinel_idx_sha256"], o["idx_sha256"])

    def test_an_eavail_mismatch_outside_the_sentinel_rows_is_counted_per_column(self):
        rc, out = self.run_main(build(self.d, eavail_mismatch=5))
        al = out["result"]["alignment_v2_bank"]
        self.assertEqual(al["differ_outside_sentinel_per_col"], [0, 0, 5, 0, 0])
        self.assertFalse(al["check_alignment_would_pass_mcgen"])

    def test_sentinels_in_eavail_are_counted_there(self):
        rc, out = self.run_main(build(self.d, sentinel_in_eavail=True))
        self.assertEqual(out["result"]["redump_overlap"]["col2_eq_minus9999"]["count"], NS)

    def test_no_array_is_printed(self):
        rc, out = self.run_main(build(self.d))
        text = json.dumps(out)
        self.assertLess(len(text), 20000)
        self.assertNotIn("[[", text)


class TestRefusals(Base):
    def test_a_protected_relation_refuses_before_any_open(self):
        inputs = build(self.d)
        prot = cvread.protected_paths()[0]
        with mock.patch.object(os, "open", side_effect=AssertionError("opened")) as op:
            rc, out = self.run_main(dict(inputs, v2=prot))
            rc2, out2 = self.run_main(dict(inputs, v2=prot.rstrip("/") + "/x.npz"))
        self.assertEqual((rc, rc2), (3, 3))
        self.assertEqual(op.call_count, 0)
        self.assertIn("protected", out["refused"])

    def test_an_edited_protected_list_refuses(self):
        mock.patch.object(cvread, "PROTECTED", cvread.PROTECTED + "/pscratch/extra\n").start()
        rc, out = self.run_main(build(self.d))
        self.assertEqual(rc, 3)

    def test_no_o_noatime_refuses(self):
        inputs = build(self.d)
        mock.patch.object(cvread.os, "O_NOATIME", None, create=True).start()
        with self.assertRaises(SystemExit) as e:
            self.run_main(inputs)
        self.assertIn("O_NOATIME", str(e.exception))

    def test_a_symlink_input_refuses(self):
        inputs = build(self.d)
        os.symlink(inputs["v2"], self.d / "link.npz")
        with self.assertRaises(SystemExit) as e:
            self.run_main(dict(inputs, v2=str(self.d / "link.npz")))
        self.assertIn("not a regular file", str(e.exception))

    def test_a_change_during_the_read_exits_4(self):
        inputs = build(self.d)
        real = cvread.measure

        def touching(z, np_):
            os.utime(inputs["bank"], ns=(1, 1))
            return real(z, np_)
        mock.patch.object(cvread, "measure", touching).start()
        rc, out = self.run_main(inputs)
        self.assertEqual(rc, 4)
        self.assertEqual(out["changed_during_read"], ["bank"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
