"""Tests of read_g0.py on synthetic G0 OUT files. No network, no NERSC, no real data.
usage: python3 -I -B test_read_g0.py [-v]"""
import os
import re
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
    L = ["== G0-OUT v1 2027-01-02T00:00:00Z", "S\tall\tfiles=60\tchecked=1400\tdiffer=0"]
    for pl in R.PLAYLISTS:
        for s in R.SAMPLES:
            L.append("A\t%s\t%s\tfile\tpresent" % (pl, s))
            for b, t in R.expected_branches(s).items():
                L.append("A\t%s\t%s\tbr\t%s\t%s" % (pl, s, b, t))
    n = {"mc": 1000, "data": 400}
    for s in R.SAMPLES:
        L.append("U\t1B\t%s\tn_sel=%d\tn_dup_sel=0\tn_dup_anatuple=0\tn_unmatched=0\tdump_sha256=%s" % (s, n[s], SHA))
        if s == "data":  # 400 selected rows, 380 graded
            L.append("G\t1B\tdata\tn_alone=200\tn_by_vertex=180\tn_out_no_vertex=12\tn_out_same_vertex=8\t"
                     "n_alone_vtx_differs=2")
            n[s] = 380
        for b in R.scalars_for(s):
            L.append("B\t1B\t%s\t%s\tn_sel=%d\tn_nonfinite=0\tn_distinct=37\ttop=-9999:%d,1:10,2:5\tmin=0\tmax=3.5"
                     % (s, b, n[s], n[s] // 2))
        for b in R.LISTS:  # 200 + 2 * 70 + 100 entries: the 30 longest lists hold 100
            L.append("V\t1B\t%s\t%s\tn_sel=%d\tn_values=440\tn_len_mismatch=0\tsz_hist=0:%d,1:200,2:70,3+:30\t"
                     "n_nonfinite=0\tn_distinct=5\ttop=1:300,2:90,0:20\tmin=0\tmax=4" % (s, b, n[s], n[s] - 300))
        for a in R.ARRAYS:
            h = [n[s] - 300, 200, 70, 30]
            L.append("C\t1B\t%s\t%s\tn_sel=%d\tn_len_mismatch=0\tn_cross_mismatch=0\tsz_hist=0:%d,1:%d,2:%d,3+:%d"
                     % ((s, a, n[s]) + tuple(h)))
    L.append("R\t1B\tselset_mc\tbkg=20\tsig_pass=980")
    L.append("R\t1B\tselset_data\tdata=400")
    L.append("R\t1B\tbkgaware\tstate=present\tsha256=%s\tdata=400\tsig_pass=980" % SHA)
    L.append("R\t1B\tmergejson\tstate=found\tsha256=%s\tbkg=20\tfile=/p/m.json" % SHA)
    L.append("D\tgenie_cv\t/x/genie_cv.root\tpresent\tsize=10\tmtime=5")
    L.append("D\tnuwro\t/x/nuwro.root\tpresent\tsize=11\tmtime=6")
    L.append("== G0-END rc=0")
    return L


def text(lines):
    return "\n".join(lines) + "\n"


GRADED = ("data rows graded 380 of 400 (95.0%): alone in their gate 200 (another vertex in 2), by vertex 180; left out: "
          "no equal vertex 12, vertex not unique 8; ")
DECL = HERE / "G0-DECLARATION-DRAFT.md"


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
        self.assertEqual(set(res), {"G0-S", "G0-A", "G0-U", "G0-U-REPORT", "G0-B", "G0-C", "G0-D"})

    def test_branch_counts(self):
        self.assertEqual(len(R.expected_branches("mc")), 21)
        self.assertEqual(len(R.expected_branches("data")), 20)
        self.assertEqual(len(R.PLAYLISTS), 12)

    def test_repeated_data_gates_pass_and_the_edges_of_u6_and_u7(self):
        lines = rep("U\t1B\tdata\t", "n_dup_sel=0\tn_dup_anatuple=0", "n_dup_sel=30\tn_dup_anatuple=900")(good_lines())
        self.assertEqual(run(lines)[1], "PASS")  # n_alone_vtx_differs=2 of 200 is exactly 1%
        self.assertEqual(run(regrade(good_lines(), 60, 40))[1], "PASS")  # exactly a quarter of 400
        fallback = rep("G\t1B\tdata\t", "n_alone_vtx_differs=0", "n_alone_vtx_differs=150")(regrade(good_lines(), 150, 0))
        self.assertEqual(run(fallback)[1], "PASS")  # no vertex agrees: the gate rule alone

    def test_no_generators_incomplete(self):
        res, v = run(good_lines(), gens=None)
        self.assertEqual(res["G0-D"][0], "INCOMPLETE")
        self.assertEqual(v, "INCOMPLETE")


def rep(prefix, old, new):
    """a plant: in the first line starting with prefix, replace old by new"""
    return lambda L: sub(L, lambda l: l.startswith(prefix), lambda l: l.replace(old, new))


def put_line(prefix, line):
    """a plant: replace the first line starting with prefix by line"""
    return lambda L: sub(L, lambda l: l.startswith(prefix), line)


def add_line(line):
    return lambda L: L[:1] + [line] + L[1:]


def regrade(L, alone, by_vertex):
    """the same file with other numbers of graded data rows, in its G, B, V and C lines; the rest is left out"""
    n = alone + by_vertex
    out = []
    for l in L:
        f = l.split("\t")
        if f[:3] == ["G", "1B", "data"]:
            l = "G\t1B\tdata\tn_alone=%d\tn_by_vertex=%d\tn_out_no_vertex=%d\tn_out_same_vertex=0\t" \
                "n_alone_vtx_differs=0" % (alone, by_vertex, 400 - n)
        elif f[:3] == ["B", "1B", "data"]:
            l = "\t".join(f[:4] + ["n_sel=%d" % n] + f[5:7] + ["top=-9999:9,1:5"] + f[8:])
        elif f[:3] == ["C", "1B", "data"]:
            l = "\t".join(f[:4] + ["n_sel=%d" % n] + f[5:7] + ["sz_hist=0:%d,1:0,2:0,3+:0" % n])
        elif f[:3] == ["V", "1B", "data"]:
            l = "\t".join(f[:4] + ["n_sel=%d" % n, "n_values=20", f[6], "sz_hist=0:%d,1:20,2:0,3+:0" % (n - 20), f[8], f[9],
                                   "top=1:15,2:5"] + f[11:])
        out.append(l)
    return out


BLOB = "MasterAnaDev_BlobNTracks\t"
EMPTY = ("n_sel=1000\tn_values=0\tn_len_mismatch=0\tsz_hist=0:1000,1:0,2:0,3+:0\tn_nonfinite=0\tn_distinct=0\ttop=\t"
         "min=NA\tmax=NA")


# One row per planted case: (rule ID of the declaration's section 3a table, check, plant).
# Every ID of the table has at least one row. Two-plant rules (B2, B3, C3, D1) have one row per way the rule fires.
# A case stops only its own check, except where CASCADE names the downstream checks it also stops, and why.
STOP_CASES = [
    ("A1", "G0-A", put_line("A\t1P\tdata\tfile\t", "A\t1P\tdata\tfile\tabsent")),
    ("A2", "G0-A", put_line("A\t1L\tmc\tbr\tMasterAnaDev_proton_score1\t",
                            "A\t1L\tmc\tbr\tMasterAnaDev_proton_score1\tMISSING")),
    ("A3", "G0-A", put_line("A\t1C\tdata\tbr\tmultiplicity\t", "A\t1C\tdata\tbr\tmultiplicity\tDouble_t")),
    ("A4", "G0-A", add_line("A\t1A\tdata\tbr\ttruth_N_proton\tInt_t")),
    ("U1", "G0-U", rep("U\t1B\tmc\t", "n_sel=1000", "n_sel=0")),
    ("U2", "G0-U", rep("U\t1B\tmc\t", "n_dup_sel=0", "n_dup_sel=3")),
    ("U3", "G0-U", rep("U\t1B\tmc\t", "n_dup_anatuple=0", "n_dup_anatuple=2")),
    ("U4", "G0-U", rep("U\t1B\tmc\t", "n_unmatched=0", "n_unmatched=1")),
    ("U5a", "G0-U", rep("R\t1B\tbkgaware\t", "data=400", "data=401")),
    ("U5a", "G0-U", rep("R\t1B\tselset_data\t", "data=400", "data=399")),
    ("U5b", "G0-U", rep("R\t1B\tbkgaware\t", "sig_pass=980", "sig_pass=981")),
    ("U5c", "G0-U", rep("R\t1B\tmergejson\t", "bkg=20", "bkg=19")),
    ("U4", "G0-U", lambda L: rep("U\t1B\tdata\t", "n_unmatched=0", "n_unmatched=1")(
        rep("G\t1B\tdata\t", "n_out_no_vertex=12", "n_out_no_vertex=11")(L))),
    ("U6", "G0-U", lambda L: regrade(L, 60, 39)),
    ("U7", "G0-U", rep("G\t1B\tdata\t", "n_alone_vtx_differs=2", "n_alone_vtx_differs=3")),
    ("U7", "G0-U", rep("G\t1B\tdata\t", "n_alone_vtx_differs=2", "n_alone_vtx_differs=199")),
    ("B1", "G0-B", rep("B\t1B\tmc\tMasterAnaDev_proton_theta\t", "n_nonfinite=0", "n_nonfinite=2")),
    ("B2", "G0-B", rep("B\t1B\tdata\tVertexTrackMultiplicity\t", "n_distinct=37", "n_distinct=1")),
    ("B2", "G0-B", rep("B\t1B\tdata\tmultiplicity\t", "top=-9999:190,1:10,2:5", "top=-9999:380")),
    ("B3", "G0-B", rep("B\t1B\tmc\tmultiplicity\t", "n_sel=1000", "n_sel=999")),
    ("B3", "G0-B", rep("B\t1B\tdata\tmultiplicity\t", "n_sel=380", "n_sel=400")),
    ("B3", "G0-B", rep("B\t1B\tmc\tMasterAnaDev_proton_score\t", "1:10,2:5", "1:600,2:5")),
    ("B1", "G0-B", rep("V\t1B\tmc\t" + BLOB, "n_nonfinite=0", "n_nonfinite=1")),
    ("B2", "G0-B", rep("V\t1B\tdata\t" + BLOB, "n_distinct=5", "n_distinct=1")),
    ("B2", "G0-B", rep("V\t1B\tdata\t" + BLOB, "top=1:300,2:90,0:20", "top=1:440")),
    ("B3", "G0-B", rep("V\t1B\tmc\t" + BLOB, "top=1:300", "top=1:331")),
    ("B3", "G0-B", rep("V\t1B\tmc\t" + BLOB, "n_values=440", "n_values=429")),
    ("B3", "G0-B", rep("V\t1B\tmc\t" + BLOB, "0:700,1:200,2:70,3+:30", "0:700,1:230,2:70,3+:0")),
    ("B3", "G0-B", rep("V\t1B\tmc\t" + BLOB, "0:700,1:200,2:70,3+:30", "0:1000,1:0,2:0,3+:0")),
    ("B4", "G0-B", put_line("V\t1B\tmc\t" + BLOB, "V\t1B\tmc\t" + BLOB + EMPTY)),
    ("C1", "G0-C", rep("V\t1B\tdata\t" + BLOB, "n_len_mismatch=0", "n_len_mismatch=1")),
    ("C3", "G0-C", rep("V\t1B\tdata\t" + BLOB, "0:80,1:200", "0:81,1:200")),
    ("C1", "G0-C", rep("C\t1B\tmc\tMasterAnaDev_sec_protons_prongType\t", "n_len_mismatch=0", "n_len_mismatch=4")),
    ("C2", "G0-C", rep("C\t1B\tdata\tMasterAnaDev_sec_protons_T_fromdEdx\t", "n_cross_mismatch=0",
                       "n_cross_mismatch=1")),
    ("C3", "G0-C", rep("C\t1B\tdata\tMasterAnaDev_sec_protons_proton_scores\t", "1:200", "1:201")),
    ("C3", "G0-C", rep("C\t1B\tdata\tMasterAnaDev_sec_protons_proton_scores\t", "n_sel=380\tn_len_mismatch=0\t"
                       "n_cross_mismatch=0\tsz_hist=0:80", "n_sel=400\tn_len_mismatch=0\tn_cross_mismatch=0\tsz_hist=0:100")),
    ("C3", "G0-C", rep("C\t1B\tmc\tMasterAnaDev_sec_protons_proton_scores1\t", "n_sel=1000\t", "n_sel=1001\t")),
    ("D1", "G0-D", put_line("D\tnuwro\t", "D\tnuwro\t/y/nuwro.root\tpresent\tsize=11\tmtime=6")),
    ("D1", "G0-D", lambda L: L[:-1] + ["D\tgibuu\t/x/gibuu.root\tpresent\tsize=1\tmtime=1", L[-1]]),
]
# U1's plant zeroes U's n_sel only; the untouched B, V and C rows then disagree with U, which is B3 and C3 by design.
CASCADE = {"U1": {"G0-B": "B3", "G0-C": "C3"}}
CHECKS = ("G0-A", "G0-U", "G0-B", "G0-C", "G0-D")


def declaration_rules():
    """{ID: check} from the section 3a table of the declaration draft"""
    rows = {}
    for line in DECL.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\| ([ABCDU][0-9][a-z]?) \| (G0-[ABCDU]) \| (.+) \|$", line)
        if m:
            assert m.group(1) not in rows, "duplicate ID in the declaration: " + m.group(1)
            rows[m.group(1)] = m.group(2)
    return rows


class StopRules(unittest.TestCase):
    def test_declaration_reader_and_cases_name_the_same_rules(self):
        decl = declaration_rules()
        self.assertEqual(len(decl), 21)
        self.assertEqual(decl, {k: v[0] for k, v in R.STOP_RULES.items()})
        self.assertEqual(decl, {rid: chk for rid, chk, _ in STOP_CASES})

    def test_each_planted_case_stops_its_check_with_its_rule_id(self):
        for n, (rid, check, plant) in enumerate(STOP_CASES):
            with self.subTest(case=n, rule=rid):
                res, v = run(plant(good_lines()))
                self.assertEqual(v, "STOP")
                self.assertEqual(res[check][0], "STOP", res)
                ids = [item.split(" ", 1)[0] for item in re.split(r"; ", res[check][1].split(" (+")[0])]
                self.assertEqual(set(ids), {rid}, res[check])
                others = {c: res[c][1].split(" ", 1)[0] for c in CHECKS
                          if c != check and c in res and res[c][0] == "STOP"}
                self.assertEqual(others, CASCADE.get(rid, {}), res)
                if check == "G0-A":
                    self.assertEqual(set(res) - {"G0"}, {"G0-S", "G0-A"})  # nothing after A is graded

    def test_every_reader_stop_reason_has_a_known_id(self):
        src = (HERE / "read_g0.py").read_text(encoding="utf-8")
        used = set(re.findall(r'"([ABCDU][0-9][a-z]?) ', src)) | set(re.findall(r'\("([ABCDU][0-9][a-z]?)", ', src))
        self.assertEqual(used, set(R.STOP_RULES))


class Incomplete(unittest.TestCase):
    def inc(self, lines, check):
        res, v = run(lines)
        self.assertEqual(res[check][0], "INCOMPLETE", res)
        self.assertEqual(v, "INCOMPLETE")

    def test_playlist_row_missing(self):
        self.inc(sub(good_lines(), lambda l: l == "A\t1G\tmc\tfile\tpresent", None), "G0-A")

    def test_b_row_missing(self):
        self.inc(sub(good_lines(), lambda l: l.startswith("B\t1B\tmc\ttruth_N_proton\t"), None), "G0-B")

    def test_v_row_missing(self):
        lines = sub(good_lines(), lambda l: l.startswith("V\t1B\tdata\t"), None)
        self.inc(lines, "G0-B")
        self.inc(lines, "G0-C")

    def test_a_list_with_another_number_of_graded_rows_is_b3(self):
        lines = rep("V\t1B\tdata\t", "n_sel=380", "n_sel=379")(good_lines())
        res, _ = run(lines)
        self.assertIn("B3 data MasterAnaDev_BlobNTracks n_sel=379, graded rows 380", res["G0-B"][1])

    def test_shapes(self):
        """a difference, a missing or an impossible summary make G0 incomplete, never PASS, and are not a STOP"""
        diff = "S\tf.root\tMasterAnaDev\tmultiplicity\twant=one\tgot=var:multiplicity_sz"
        self.inc(sub(good_lines(), lambda l: l.startswith("S\t"), None), "G0-S")
        self.inc(rep("S\tall", "differ=0", "differ=1")(good_lines()), "G0-S")
        self.inc(rep("S\tall", "checked=1400", "checked=0")(good_lines()), "G0-S")
        self.inc(add_line(diff)(good_lines()), "G0-S")
        res, _ = run(add_line(diff)(rep("S\tall", "differ=0", "differ=1")(good_lines())))
        self.assertEqual(res["G0-S"], ("INCOMPLETE", "1 of 1400 branch shapes in 60 files differ from the expected ones "
                                       "(1 lines): f.root MasterAnaDev multiplicity want one got var:multiplicity_sz"))
        self.assertEqual(R.grade(R.parse(text(good_lines())), GENS)[0][:2], ("G0-S", "PASS"))  # printed first

    def test_c_row_missing(self):
        self.inc(sub(good_lines(), lambda l: l.startswith("C\t1B\tdata\t"), None), "G0-C")

    def test_u_row_missing(self):
        self.inc(sub(good_lines(), lambda l: l.startswith("U\t1B\tdata\t"), None), "G0-U")

    def test_g_row_missing(self):
        self.inc(sub(good_lines(), lambda l: l.startswith("G\t"), None), "G0-U")

    def test_g_rows_that_do_not_add_up(self):
        for old, new in (("n_out_same_vertex=8", "n_out_same_vertex=7"), ("n_by_vertex=180", "n_by_vertex=181"),
                         ("n_out_no_vertex=12", "n_out_no_vertex=13")):
            with self.subTest(new=new):
                res, _ = run(rep("G\t1B\tdata\t", old, new)(good_lines()))
                self.assertEqual(res["G0-U"][0], "INCOMPLETE", res)
        res, _ = run(rep("G\t1B\tdata\t", "n_alone_vtx_differs=2", "n_alone_vtx_differs=201")(good_lines()))
        self.assertEqual(res["G0-U"][0], "INCOMPLETE", res)

    def test_more_alone_rows_than_the_repeated_gates_allow(self):
        # 200 repeats: at least 201 rows share a gate, so at most 199 can be alone
        self.inc(rep("U\t1B\tdata\t", "n_dup_sel=0", "n_dup_sel=200")(good_lines()), "G0-U")
        res, v = run(rep("U\t1B\tdata\t", "n_dup_sel=0", "n_dup_sel=199")(good_lines()))
        self.assertEqual(v, "PASS", res)

    def test_rows_by_vertex_although_no_vertex_agrees(self):
        self.inc(rep("G\t1B\tdata\t", "n_alone_vtx_differs=2", "n_alone_vtx_differs=200")(good_lines()), "G0-U")

    def test_generator_row_missing(self):
        self.inc(sub(good_lines(), lambda l: l.startswith("D\tnuwro\t"), None), "G0-D")

    def test_no_bkgaware_reference_is_incomplete(self):
        res, v = run(sub(good_lines(), lambda l: l.startswith("R\t1B\tbkgaware\t"),
                         "R\t1B\tbkgaware\tstate=absent\tsha256=NA\tdata=NA\tsig_pass=NA"))
        self.assertEqual(res["G0-U"][0], "INCOMPLETE")
        self.assertEqual(v, "INCOMPLETE")

    def test_r_rows_inconsistent_with_u_are_incomplete(self):
        # selset_mc bkg and mergejson bkg agree (no U5c), but sig_pass + bkg != U mc n_sel.
        lines = rep("R\t1B\tselset_mc\t", "bkg=20", "bkg=10")(good_lines())
        lines = rep("R\t1B\tmergejson\t", "bkg=20", "bkg=10")(lines)
        res, v = run(lines)
        self.assertEqual(res["G0-U"][0], "INCOMPLETE")

    def test_inclusions_hold_pass_and_report_the_differences(self):
        # FPS: 10 more signal rows, 10 fewer background rows than v2 (the wider split); plain bkg 25: union -5
        lines = rep("R\t1B\tselset_mc\t", "bkg=20\tsig_pass=980", "bkg=10\tsig_pass=990")(good_lines())
        lines = rep("R\t1B\tmergejson\t", "bkg=20", "bkg=25")(lines)
        res, v = run(lines)
        self.assertEqual(res["G0-U"][0], "PASS", res["G0-U"])
        self.assertEqual(res["G0-U-REPORT"], ("REPORT", GRADED + "FPS - bkgaware sim_pass signal-reco rows = +10; "
                                              "FPS - plain background rows = -15; "
                                              "union FPS (sig+bkg) - (bkgaware sig + plain bkg) = -5"))

    def test_report_never_gates_and_has_no_union_without_the_json(self):
        lines = sub(good_lines(), lambda l: l.startswith("R\t1B\tmergejson\t"),
                    "R\t1B\tmergejson\tstate=absent\tsha256=NA\tbkg=NA\tfile=NA")
        res, v = run(lines)
        self.assertEqual(v, "PASS")
        self.assertEqual(res["G0-U-REPORT"], ("REPORT", GRADED + "FPS - bkgaware sim_pass signal-reco rows = +0"))

    def test_r_data_rows_inconsistent_with_u_are_incomplete(self):
        # selset_data and bkgaware agree (no U5a), but neither is U's data n_sel
        lines = rep("R\t1B\tselset_data\t", "data=400", "data=399")(good_lines())
        lines = rep("R\t1B\tbkgaware\t", "data=400", "data=399")(lines)
        res, v = run(lines)
        self.assertEqual(res["G0-U"][0], "INCOMPLETE")

    def test_missing_r_line_is_incomplete(self):
        res, v = run(sub(good_lines(), lambda l: l.startswith("R\t1B\tselset_mc\t"), None))
        self.assertEqual(res["G0-U"][0], "INCOMPLETE")

    def test_merge_json_absent_is_not_checkable_but_passes(self):
        res, v = run(sub(good_lines(), lambda l: l.startswith("R\t1B\tmergejson\t"),
                         "R\t1B\tmergejson\tstate=absent\tsha256=NA\tbkg=NA\tfile=NA"))
        self.assertEqual(res["G0-U"][0], "PASS")
        self.assertIn("U5c NOT CHECKABLE", res["G0-U"][1])
        self.assertEqual(v, "PASS")

    def test_producer_rc_nonzero(self):
        res, v = run(good_lines()[:-1] + ["== G0-END rc=3"])
        self.assertEqual(v, "INCOMPLETE")


class Carry(unittest.TestCase):
    ABSENT = "D\tnuwro\t/x/nuwro.root\tabsent\tsize=NA\tmtime=NA"

    def lines(self, h):
        out = sub(good_lines(), lambda l: l.startswith("D\tnuwro\t"), self.ABSENT)
        return out if h is None else out[:-1] + [h] + out[-1:]

    def test_absent_with_tar_at_its_size_is_carried_with_a_known_source(self):
        res, v = run(self.lines("H\t%s\tpresent\tsize=%d" % (R.HPSS_TAR, R.HPSS_TAR_SIZE)))
        self.assertEqual(res["G0-D"][0], "CARRY")
        self.assertIn("known HPSS source", res["G0-D"][1])
        self.assertEqual(v, "PASS")

    def test_absent_with_tar_absent_or_resized_is_a_regeneration(self):
        for h in ("H\t%s\tabsent\tsize=NA" % R.HPSS_TAR, "H\t%s\tpresent\tsize=%d" % (R.HPSS_TAR, R.HPSS_TAR_SIZE - 1),
                  "H\t/home/j/josephrb/other.tar\tpresent\tsize=%d" % R.HPSS_TAR_SIZE):
            with self.subTest(h=h):
                res, v = run(self.lines(h))
                self.assertEqual(res["G0-D"][0], "CARRY")
                self.assertIn("REGENERATION", res["G0-D"][1])
                self.assertEqual(v, "PASS")

    def test_absent_without_tar_line_is_incomplete(self):
        res, v = run(self.lines(None))
        self.assertEqual(res["G0-D"][0], "INCOMPLETE")
        self.assertEqual(v, "INCOMPLETE")

    def test_two_tar_lines_are_malformed(self):
        h = "H\t%s\tpresent\tsize=%d" % (R.HPSS_TAR, R.HPSS_TAR_SIZE)
        lines = self.lines(h)
        with self.assertRaises(R.Malformed):
            run(lines[:-1] + [h] + lines[-1:])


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

    def test_second_g_line_or_mc_g_line(self):
        L = good_lines()
        g = [l for l in L if l.startswith("G\t")][0]
        self.bad(L[:-1] + [g, L[-1]])
        self.bad(sub(L, lambda l: l == g, g.replace("\tdata\t", "\tmc\t")))

    def test_second_shape_summary_or_v_line(self):
        L = good_lines()
        for tag in ("S\tall\t", "V\t1B\tmc\t"):
            line = [l for l in L if l.startswith(tag)][0]
            self.bad(L[:-1] + [line, L[-1]])

    def test_list_sizes_have_four_bins(self):
        self.bad(rep("V\t1B\tmc\t", ",3+:30", "")(good_lines()))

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
