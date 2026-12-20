"""Tests of read_g0.py on synthetic G0 OUT files. No network, no NERSC, no real data.
usage: python3 -I -B test_read_g0.py [-v]"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import read_g0 as R  # noqa: E402

SHA = "ab" * 32
GENS = {"genie_cv": "/x/genie_cv.root", "nuwro": "/x/nuwro.root"}


def good_lines():
    L = ["== G0-OUT v1 2027-01-02T00:00:00Z"]
    for pl in R.PLAYLISTS:
        for s in R.SAMPLES:
            L.append("A\t%s\t%s\tfile\tpresent" % (pl, s))
            for b, t in R.expected_branches(s).items():
                L.append("A\t%s\t%s\tbr\t%s\t%s" % (pl, s, b, t))
    n = {"mc": 1000, "data": 400}
    for s in R.SAMPLES:
        L.append("U\t1B\t%s\tn_sel=%d\tn_dup_sel=0\tn_dup_anatuple=0\tn_unmatched=0\tdump_sha256=%s" % (s, n[s], SHA))
        for b in R.scalars_for(s):
            L.append("B\t1B\t%s\t%s\tn_sel=%d\tn_nonfinite=0\tn_distinct=37\ttop=-9999:%d,1:10,2:5\tmin=0\tmax=3.5"
                     % (s, b, n[s], n[s] // 2))
        for a in R.ARRAYS:
            h = [n[s] - 300, 200, 70, 30]
            L.append("C\t1B\t%s\t%s\tn_sel=%d\tn_len_mismatch=0\tn_cross_mismatch=0\tsz_hist=0:%d,1:%d,2:%d,3+:%d"
                     % ((s, a, n[s]) + tuple(h)))
    L.append("D\tgenie_cv\t/x/genie_cv.root\tpresent\tsize=10\tmtime=5")
    L.append("D\tnuwro\t/x/nuwro.root\tpresent\tsize=11\tmtime=6")
    L.append("== G0-END rc=0")
    return L


def text(lines):
    return "\n".join(lines) + "\n"


def run(lines, gens=GENS):
    rec = R.parse(text(lines))
    res = R.grade(rec, gens)
    return {n: (s, w) for n, s, w in res}, R.overall(res, rec["rc"])


def sub(lines, pred, new):
    """replace the first line matching pred with new (None deletes it)"""
    out, done = [], False
    for l in lines:
        if not done and pred(l):
            done = True
            if new is not None:
                out.append(new(l) if callable(new) else new)
            continue
        out.append(l)
    assert done, "no line matched"
    return out


class Good(unittest.TestCase):
    def test_pass(self):
        res, v = run(good_lines())
        self.assertEqual(v, "PASS", res)
        self.assertEqual(set(res), {"G0-A", "G0-U", "G0-B", "G0-C", "G0-D"})

    def test_branch_counts(self):
        self.assertEqual(len(R.expected_branches("mc")), 20)
        self.assertEqual(len(R.expected_branches("data")), 19)
        self.assertEqual(len(R.PLAYLISTS), 12)

    def test_no_generators_incomplete(self):
        res, v = run(good_lines(), gens=None)
        self.assertEqual(res["G0-D"][0], "INCOMPLETE")
        self.assertEqual(v, "INCOMPLETE")


class Stops(unittest.TestCase):
    def stop(self, lines, check):
        res, v = run(lines)
        self.assertEqual(res[check][0], "STOP", res)
        self.assertEqual(v, "STOP")
        return res

    def test_file_absent_in_one_playlist(self):
        res = self.stop(sub(good_lines(), lambda l: l == "A\t1P\tdata\tfile\tpresent", "A\t1P\tdata\tfile\tabsent"),
                        "G0-A")
        self.assertNotIn("G0-B", res)  # nothing after A is graded

    def test_branch_missing(self):
        self.stop(sub(good_lines(), lambda l: l.startswith("A\t1L\tmc\tbr\tMasterAnaDev_proton_score1\t"),
                      "A\t1L\tmc\tbr\tMasterAnaDev_proton_score1\tMISSING"), "G0-A")

    def test_type_differs(self):
        self.stop(sub(good_lines(), lambda l: l.startswith("A\t1C\tdata\tbr\tmultiplicity\t"),
                      "A\t1C\tdata\tbr\tmultiplicity\tDouble_t"), "G0-A")

    def test_truth_branch_in_data_is_unexpected(self):
        L = good_lines()
        L.insert(2, "A\t1A\tdata\tbr\ttruth_N_proton\tInt_t")
        self.stop(L, "G0-A")

    def test_duplicate_identity(self):
        self.stop(sub(good_lines(), lambda l: l.startswith("U\t1B\tdata\t"),
                      lambda l: l.replace("n_dup_sel=0", "n_dup_sel=3")), "G0-U")

    def test_unmatched_identity(self):
        self.stop(sub(good_lines(), lambda l: l.startswith("U\t1B\tmc\t"),
                      lambda l: l.replace("n_unmatched=0", "n_unmatched=1")), "G0-U")

    def test_zero_selected(self):
        self.stop(sub(good_lines(), lambda l: l.startswith("U\t1B\tmc\t"),
                      lambda l: l.replace("n_sel=1000", "n_sel=0")), "G0-U")

    def test_nonfinite(self):
        self.stop(sub(good_lines(), lambda l: l.startswith("B\t1B\tmc\tMasterAnaDev_proton_theta\t"),
                      lambda l: l.replace("n_nonfinite=0", "n_nonfinite=2")), "G0-B")

    def test_constant_branch(self):
        self.stop(sub(good_lines(), lambda l: l.startswith("B\t1B\tdata\tVertexTrackMultiplicity\t"),
                      lambda l: l.replace("n_distinct=37", "n_distinct=1")), "G0-B")

    def test_one_value_on_every_event(self):
        self.stop(sub(good_lines(), lambda l: l.startswith("B\t1B\tdata\tmultiplicity\t"),
                      lambda l: l.replace("top=-9999:200,1:10,2:5", "top=-9999:400")), "G0-B")

    def test_b_nsel_disagrees_with_u(self):
        self.stop(sub(good_lines(), lambda l: l.startswith("B\t1B\tmc\tmultiplicity\t"),
                      lambda l: l.replace("n_sel=1000", "n_sel=999")), "G0-B")

    def test_len_mismatch(self):
        self.stop(sub(good_lines(), lambda l: l.startswith("C\t1B\tmc\tMasterAnaDev_sec_protons_prongType\t"),
                      lambda l: l.replace("n_len_mismatch=0", "n_len_mismatch=4")), "G0-C")

    def test_cross_mismatch(self):
        self.stop(sub(good_lines(), lambda l: l.startswith("C\t1B\tdata\tMasterAnaDev_sec_protons_T_fromdEdx\t"),
                      lambda l: l.replace("n_cross_mismatch=0", "n_cross_mismatch=1")), "G0-C")

    def test_sz_hist_sum(self):
        self.stop(sub(good_lines(), lambda l: l.startswith("C\t1B\tdata\tMasterAnaDev_sec_protons_proton_scores\t"),
                      lambda l: l.replace("1:200", "1:201")), "G0-C")

    def test_generator_wrong_path(self):
        self.stop(sub(good_lines(), lambda l: l.startswith("D\tnuwro\t"),
                      "D\tnuwro\t/y/nuwro.root\tpresent\tsize=11\tmtime=6"), "G0-D")


class Incomplete(unittest.TestCase):
    def inc(self, lines, check):
        res, v = run(lines)
        self.assertEqual(res[check][0], "INCOMPLETE", res)
        self.assertEqual(v, "INCOMPLETE")

    def test_playlist_row_missing(self):
        self.inc(sub(good_lines(), lambda l: l == "A\t1G\tmc\tfile\tpresent", None), "G0-A")

    def test_b_row_missing(self):
        self.inc(sub(good_lines(), lambda l: l.startswith("B\t1B\tmc\ttruth_N_proton\t"), None), "G0-B")

    def test_c_row_missing(self):
        self.inc(sub(good_lines(), lambda l: l.startswith("C\t1B\tdata\t"), None), "G0-C")

    def test_u_row_missing(self):
        self.inc(sub(good_lines(), lambda l: l.startswith("U\t1B\tdata\t"), None), "G0-U")

    def test_generator_row_missing(self):
        self.inc(sub(good_lines(), lambda l: l.startswith("D\tnuwro\t"), None), "G0-D")

    def test_producer_rc_nonzero(self):
        res, v = run(good_lines()[:-1] + ["== G0-END rc=3"])
        self.assertEqual(v, "INCOMPLETE")


class Carry(unittest.TestCase):
    def test_generator_absent_is_carried_not_stopped(self):
        res, v = run(sub(good_lines(), lambda l: l.startswith("D\tnuwro\t"),
                         "D\tnuwro\t/x/nuwro.root\tabsent\tsize=NA\tmtime=NA"))
        self.assertEqual(res["G0-D"][0], "CARRY")
        self.assertEqual(v, "PASS")


class Malformed(unittest.TestCase):
    def bad(self, lines):
        with self.assertRaises(R.Malformed):
            R.parse(text(lines))

    def test_no_begin(self):
        self.bad(good_lines()[1:])

    def test_no_end(self):
        self.bad(good_lines()[:-1])

    def test_duplicate_row(self):
        L = good_lines()
        self.bad(L[:-1] + [L[1], L[-1]])

    def test_unknown_playlist(self):
        self.bad(sub(good_lines(), lambda l: l == "A\t1A\tmc\tfile\tpresent", "A\t2B\tmc\tfile\tpresent"))

    def test_bad_sha(self):
        self.bad(sub(good_lines(), lambda l: l.startswith("U\t1B\tmc\t"), lambda l: l.replace(SHA, "xyz")))

    def test_key_order(self):
        self.bad(sub(good_lines(), lambda l: l.startswith("B\t1B\tmc\tmultiplicity\t"),
                     lambda l: l.replace("n_nonfinite=0\tn_distinct=37", "n_distinct=37\tn_nonfinite=0")))

    def test_nonfinite_min(self):
        self.bad(sub(good_lines(), lambda l: l.startswith("B\t1B\tmc\tmultiplicity\t"),
                     lambda l: l.replace("min=0", "min=nan")))

    def test_unknown_line(self):
        L = good_lines()
        self.bad(L[:-1] + ["Z\tjunk", L[-1]])


class Cli(unittest.TestCase):
    def cli(self, lines, gens=True):
        with tempfile.TemporaryDirectory() as d:
            o = os.path.join(d, "out.txt")
            Path(o).write_text(text(lines))
            cmd = [sys.executable, "-I", "-B", str(HERE / "read_g0.py"), o]
            if gens:
                g = os.path.join(d, "gens.tsv")
                Path(g).write_text("".join("%s\t%s\n" % kv for kv in GENS.items()))
                cmd += ["--generators", g]
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            return p.returncode, p.stdout

    def test_exit_codes(self):
        rc, out = self.cli(good_lines())
        self.assertEqual((rc, out.splitlines()[-1]), (0, "G0 VERDICT PASS"))
        rc, out = self.cli(sub(good_lines(), lambda l: l == "A\t1B\tmc\tfile\tpresent", "A\t1B\tmc\tfile\tabsent"))
        self.assertEqual((rc, out.splitlines()[-1]), (1, "G0 VERDICT STOP"))
        rc, out = self.cli(good_lines(), gens=False)
        self.assertEqual((rc, out.splitlines()[-1]), (2, "G0 VERDICT INCOMPLETE"))
        rc, out = self.cli(good_lines()[1:])
        self.assertEqual(rc, 2)
        self.assertIn("G0 MALFORMED", out)


if __name__ == "__main__":
    unittest.main()
