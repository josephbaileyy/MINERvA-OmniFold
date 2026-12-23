"""Tests for g0_produce.py on real (small) ROOT files written with uproot, graded by read_g0.py.

Run: python3 -I -B test_g0_produce.py   (needs numpy, awkward, uproot; no network, no NERSC)
"""
import builtins
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import awkward as ak
import numpy as np
import uproot

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import g0_produce as P  # noqa: E402
import read_g0 as RD  # noqa: E402

N_MC_FILES, N_DATA_FILES, ROWS = 2, 2, 40
MC_RUN0, DATA_RUN0 = 111000, 10068


# {sample: {branch: (type, shape)}}: what the committed survey says (test_generators.py checks this file against it). The
# made-up files take their shapes from here and never from the code under test: the first run stopped at a branch that
# both the code and these tests took for one number per event.
SHAPES = {"mc": {}, "data": {}}
for _line in (HERE / "survey_shapes.tsv").read_text(encoding="utf-8").splitlines():
    if not _line.startswith("#"):
        _sample, _branch, *_rest = _line.split("\t")
        SHAPES[_sample][_branch] = tuple(_rest)
BLOB = "MasterAnaDev_BlobNTracks"


def branch_values(sample, rows, run):
    """{branch: one value or one list per row}, by the survey's type and shape; no identity, no vertex, no _sz of a list"""
    rng = np.random.default_rng(run)
    out = {}
    for b, (t, shape) in SHAPES[sample].items():
        if b in P.IDENTITY[sample] or b == "vtx" or b.endswith("_sz"):
            continue
        n = rows
        if shape == "list":  # the secondary-candidate lists have one length per event, the blobs another
            size = np.arange(rows) % 4 if "sec_protons" in b else (np.arange(rows) // 2) % 5
            n = int(size.sum())
        if t == "Int_t":
            v = rng.integers(0, 4, n).astype(np.int32)
        else:
            v = rng.normal(size=n)
            v[::5] = -9999.0  # a default value on some events, as in real AnaTuples
        out[b] = v if shape == "one" else ak.unflatten(v, size)
    return out


def vertex(run, rows=ROWS):
    """x, y, z and t of each row of a data file: different numbers in every row"""
    return np.random.default_rng([run, 7]).normal(size=(rows, 4)) * 1000.0


def write_anatuple(path, sample, run, rows=ROWS, drop=(), override=None, fixed=False, dup_last=False, gates=None,
                   vtx=None):
    ident = P.IDENTITY[sample]
    cols = {ident[0]: np.full(rows, run, np.int32), ident[1]: np.full(rows, 1, np.int32),
            ident[2]: np.arange(rows, dtype=np.int32)}
    if dup_last:
        cols[ident[2]][-1] = cols[ident[2]][-2]
    cols.update(branch_values(sample, rows, run))
    if gates is not None:
        cols[ident[2]] = np.asarray(gates, np.int32)
    if sample == "data":
        cols["vtx"] = vertex(run, rows) if vtx is None else vtx
    if fixed:
        for a in P.ARRAYS:
            dt = np.int32 if a.endswith("prongType") else np.float64
            cols[a] = np.zeros((rows, 3), dt)
            cols[a + "_sz"] = np.minimum(np.arange(rows) % 4, 3).astype(np.int32)
    cols.update(override or {})
    types = {k: (v.dtype, v.shape[1:]) if isinstance(v, np.ndarray) else str(ak.type(v)).split(" * ", 1)[1]
             for k, v in cols.items()}
    for d in drop:
        cols.pop(d, None)
        types.pop(d, None)
    with uproot.recreate(path) as f:
        f.mktree(P.TREE, types, counter_name=lambda n: n + "_sz")
        f[P.TREE].extend(cols)


def write_selset(path, mc_ids, data_ids, mc_fail=(), extra_run_mc=(), bkg_ids=(), data_vtx=None):
    """data_vtx: one x, y, z per data row; without it, the vertex of the AnaTuple row whose number is the gate"""
    def tree(ids, names):
        a = np.asarray(ids, np.int32).reshape(-1, 3)
        return {names[i]: a[:, i] for i in range(3)}
    sig = tree(list(mc_ids) + list(mc_fail) + list(extra_run_mc), P.IDENTITY["mc"])
    sig["sim_pass"] = np.array([1] * len(mc_ids) + [0] * len(mc_fail) + [1] * len(extra_run_mc), np.uint8)
    with uproot.recreate(path) as f:
        f["mc_signal_reco"] = sig
        f["mc_background"] = tree(bkg_ids, P.IDENTITY["mc"])
        if data_vtx is None:
            data_vtx = [vertex(r[0], max(ROWS, r[2] + 1))[r[2], :3] for r in data_ids]
        xyz = np.asarray(data_vtx, np.float64).reshape(-1, 3)
        f["data"] = dict(tree(data_ids, P.IDENTITY["data"]), **{k: xyz[:, i] for i, k in enumerate(P.SEL_VERTEX)})


def write_bkgaware(path, n_data, n_sig, n_fail=3, n_bkg=0):
    """the bkgaware 1B reference: data rows, mc_signal_reco sim_pass, mc_background rows"""
    with uproot.recreate(path) as f:
        f["data"] = {"ev_run": np.zeros(n_data, np.int32)}
        f["mc_signal_reco"] = {"sim_pass": np.array([1] * n_sig + [0] * n_fail, np.int32)}
        f["mc_background"] = {"mc_run": np.zeros(n_bkg, np.int32)}


class Altered:
    """an open file, a tree or a branch whose entries of the named branches go through a function. The file's own
    description of the branches stays, so the S lines see nothing. change: {branch: function of the array}"""
    def __init__(self, obj, change, name=None):
        self.obj, self.change, self.name = obj, change, name

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.obj.close()

    def __contains__(self, k):
        return k in self.obj

    def __getitem__(self, k):
        return Altered(self.obj[k], self.change, k)

    def __getattr__(self, k):
        return getattr(self.obj, k)

    def array(self, **kw):
        a = self.obj.array(**kw)
        return self.change[self.name](a) if self.name in self.change else a


def altering(file_part, change):
    """uproot.open, but the entries of the files whose name has file_part are changed"""
    return lambda path: Altered(uproot.open(path), change) if file_part in str(path) else uproot.open(path)


def broken(_):
    raise OSError("a damaged basket")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.mdir = self.d / "manifests"
        self.mdir.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, mc_kw=None, data_kw=None, other_drop=(), sel=None, other_kw=None):
        """12 playlists; 1B has N_MC_FILES / N_DATA_FILES files, every other playlist one shared file"""
        other = {s: self.d / ("other_%s.root" % s) for s in ("mc", "data")}
        other_kw = other_kw or {}
        write_anatuple(other["mc"], "mc", 999000, drop=other_drop, **other_kw.get("mc", {}))
        write_anatuple(other["data"], "data", 9000, **other_kw.get("data", {}))
        files = {"mc": [], "data": []}
        for s, n, run0, kw in (("mc", N_MC_FILES, MC_RUN0, mc_kw), ("data", N_DATA_FILES, DATA_RUN0, data_kw)):
            for i in range(n):
                p = self.d / ("MasterAnaDev_%s_AnaTuple_run%08d_Playlist.root" % (s, run0 + i))
                write_anatuple(p, s, run0 + i, **((kw or {}).get(i, {})))
                files[s].append(p)
        for pl in P.PLAYLISTS:
            for s in ("mc", "data"):
                paths = files[s] if pl == "1B" else [other[s]]
                (self.mdir / P.MANIFEST[s].format(pl)).write_text("".join("%s\n" % p for p in paths))
        if sel is None:
            sel = {"mc_ids": [(MC_RUN0 + i, 1, k) for i in range(N_MC_FILES) for k in range(0, ROWS, 2)],
                   "data_ids": [(DATA_RUN0 + i, 1, k) for i in range(N_DATA_FILES) for k in range(ROWS)]}
        self.selset = self.d / "selset.root"
        write_selset(self.selset, **sel)
        self.n_mc = len(sel["mc_ids"])
        self.n_data = len(sel["data_ids"])
        self.bkgaware = self.d / "bkgaware_1B.root"
        write_bkgaware(self.bkgaware, self.n_data, self.n_mc)
        self.merge_dir = self.d / "merge"
        self.merge_dir.mkdir()
        (self.merge_dir / "completeness.json").write_text(
            '{"playlists": {"1A": {"mc_background": 7}, "1B": {"mc_background": 0, "data": 9}}}')
        self.gen_files = [self.d / "genie_a.gst.root", self.d / "nuwro_b.root"]
        for g in self.gen_files:
            g.write_bytes(b"x" * 7)
        self.generators = self.d / "generators.tsv"
        self.generators.write_text("# a comment\n" + "".join("%s\t%s\n" % (g.stem, g) for g in self.gen_files))
        self.hsi = self.d / "hsi-ls.txt"
        self.write_hsi(RD.HPSS_TAR_SIZE)

    def write_hsi(self, size=None, rc=None, text=None):
        if text is None:
            if size is None:
                text = "*** hpss_Lstat: No such file or directory [-2: HPSS_ENOENT]\n    %s\nhsi_rc=72\n" % P.HPSS_TAR
            else:
                text = "%s:\n-rw-r-----    1 josephrb  josephrb  %d Dec  6 09:31 %s\nhsi_rc=%d\n" % (
                    P.HPSS_TAR.rsplit("/", 1)[0], size, P.HPSS_TAR.rsplit("/", 1)[1], 0 if rc is None else rc)
        self.hsi.write_text(text)

    def produce(self, open_file=uproot.open):
        out = self.d / "g0.out"
        rc = P.produce(str(out), str(self.mdir), str(self.selset), open_file, now="20261221T000000Z",
                       bkgaware=str(self.bkgaware), merge_dir=str(self.merge_dir),
                       generators=str(self.generators), hsi=str(self.hsi))
        return rc, out

    def grade(self, out):
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "read_g0.py"), str(out),
                            "--generators", str(self.generators)],
                           capture_output=True, text=True)
        verdicts = {}
        for line in r.stdout.splitlines():
            parts = line.split(" ", 2)
            if len(parts) >= 2 and parts[0] in ("G0-S", "G0-A", "G0-U", "G0-B", "G0-C", "G0-D", "G0"):
                verdicts[parts[0]] = (parts[1], parts[2] if len(parts) > 2 else "")
        return r.returncode, verdicts, r.stdout


class HappyPath(Base):
    def test_all_checks_pass(self):
        self.build()
        rc, out = self.produce()
        self.assertEqual(rc, 0)
        text = out.read_text()
        self.assertTrue(text.startswith("== G0-OUT v1 20261221T000000Z\n"))
        self.assertTrue(text.endswith("== G0-END rc=0\n"))
        grc, v, stdout = self.grade(out)
        for c in ("G0-S", "G0-A", "G0-U", "G0-B", "G0-C", "G0-D"):
            self.assertEqual(v[c][0], "PASS", (c, stdout))
        self.assertIn("G0 VERDICT PASS", stdout)
        self.assertEqual(grc, 0)

    def test_a_lines_cover_12_playlists_and_types(self):
        self.build()
        _, out = self.produce()
        lines = [l.split("\t") for l in out.read_text().splitlines()]
        files = [l for l in lines if l[0] == "A" and l[3] == "file"]
        self.assertEqual(len(files), 24)
        br = {(l[1], l[2], l[4]): l[5] for l in lines if l[0] == "A" and l[3] == "br"}
        self.assertEqual(br[("1A", "mc", "MasterAnaDev_proton_score")], "Double_t")
        self.assertEqual(br[("1P", "data", "multiplicity")], "Int_t")
        self.assertNotIn(("1B", "data", "truth_N_proton"), br)
        shapes = [l for l in lines if l[0] == "L" and l[1] == "1B" and l[2] == "mc"]
        self.assertEqual(len(shapes), 4)
        self.assertTrue(all(l[4] == "kind=var" and l[6].endswith("_sz") for l in shapes))

    def test_u_counts_exclude_failed_reco_and_other_runs(self):
        sel = {"mc_ids": [(MC_RUN0, 1, k) for k in range(10)], "data_ids": [(DATA_RUN0, 1, 0)],
               "mc_fail": [(MC_RUN0, 1, 20)], "extra_run_mc": [(777000, 1, 0)]}
        self.build(sel=sel)
        _, out = self.produce()
        u = [l.split("\t") for l in out.read_text().splitlines() if l.startswith("U\t1B\tmc")][0]
        self.assertEqual(u[3], "n_sel=10")
        self.assertEqual(u[6], "n_unmatched=0")
        self.assertEqual(u[7], "dump_sha256=" + P.sha256_file(self.selset))

    def test_other_runs_are_left_out_of_every_tree(self):
        sel = {"mc_ids": [(MC_RUN0, 1, k) for k in range(10)], "data_ids": [(DATA_RUN0, 1, 0), (9000, 1, 3)],
               "bkg_ids": [(MC_RUN0, 1, 11), (777000, 1, 0)]}
        self.build(sel=sel)
        _, out = self.produce()
        text = out.read_text()
        self.assertIn("R\t1B\tselset_mc\tbkg=1\tsig_pass=10\n", text)
        self.assertIn("R\t1B\tselset_data\tdata=1\n", text)


class StopCases(Base):
    def test_missing_branch_a2(self):
        self.build(other_drop=("MasterAnaDev_proton_theta",))
        _, out = self.produce()
        _, v, _ = self.grade(out)
        self.assertEqual(v["G0-A"][0], "STOP")
        self.assertIn("A2", v["G0-A"][1])

    def test_type_mismatch_a3(self):
        self.build(mc_kw={0: {"override": {"multiplicity": np.zeros(ROWS, np.float64)}}})
        _, out = self.produce()
        _, v, _ = self.grade(out)
        self.assertEqual(v["G0-A"][0], "STOP")
        self.assertIn("A3", v["G0-A"][1])

    def test_unmatched_u4(self):
        sel = {"mc_ids": [(MC_RUN0, 1, 5), (MC_RUN0, 1, ROWS + 7)], "data_ids": [(DATA_RUN0, 1, 0)]}
        self.build(sel=sel)
        _, out = self.produce()
        _, v, _ = self.grade(out)
        self.assertEqual(v["G0-U"][0], "STOP")
        self.assertIn("U4", v["G0-U"][1])

    def test_duplicate_in_anatuple_u3(self):
        self.build(mc_kw={1: {"dup_last": True}})
        _, out = self.produce()
        _, v, _ = self.grade(out)
        self.assertEqual(v["G0-U"][0], "STOP")
        self.assertIn("U3", v["G0-U"][1])

    def test_duplicate_in_selected_set_u2(self):
        ids = [(MC_RUN0 + i, 1, k) for i in range(N_MC_FILES) for k in range(0, ROWS, 2)]
        sel = {"mc_ids": ids + [ids[3]],
               "data_ids": [(DATA_RUN0 + i, 1, k) for i in range(N_DATA_FILES) for k in range(ROWS)]}
        self.build(sel=sel)
        _, out = self.produce()
        self.assertIn("n_dup_sel=1\t", out.read_text())
        _, v, _ = self.grade(out)
        self.assertEqual(v["G0-U"][0], "STOP")
        self.assertIn("U2", v["G0-U"][1])

    def u_after(self, data=0, sig=0, bkg=None, sel=None):
        self.build(sel=sel)
        write_bkgaware(self.bkgaware, self.n_data + data, self.n_mc + sig)
        if bkg is not None:
            (self.merge_dir / "completeness.json").write_text('{"1B": {"mc_background": %d}}' % bkg)
        _, out = self.produce()
        return self.grade(out)[1]["G0-U"]

    def test_data_count_differs_from_bkgaware_u5a(self):
        u = self.u_after(data=1)
        self.assertEqual(u[0], "STOP")
        self.assertIn("U5a", u[1])

    def test_fewer_sig_pass_rows_than_bkgaware_u5b(self):
        u = self.u_after(sig=1)
        self.assertEqual(u[0], "STOP")
        self.assertIn("U5b", u[1])

    def test_more_background_rows_than_plain_u5c(self):
        sel = {"mc_ids": [(MC_RUN0, 1, k) for k in range(0, ROWS, 2)], "data_ids": [(DATA_RUN0, 1, 0)],
               "bkg_ids": [(MC_RUN0, 1, k) for k in (1, 3, 5)]}
        u = self.u_after(bkg=2, sel=sel)
        self.assertEqual(u[0], "STOP")
        self.assertIn("U5c", u[1])

    def test_wider_fps_split_passes_with_the_differences_reported(self):
        sel = {"mc_ids": [(MC_RUN0, 1, k) for k in range(0, ROWS, 2)], "data_ids": [(DATA_RUN0, 1, 0)],
               "bkg_ids": [(MC_RUN0, 1, k) for k in (1, 3, 5)]}
        self.build(sel=sel)
        write_bkgaware(self.bkgaware, self.n_data, self.n_mc - 2)
        (self.merge_dir / "completeness.json").write_text('{"1B": {"mc_background": 5}}')
        _, out = self.produce()
        _, v, stdout = self.grade(out)
        self.assertEqual(v["G0-U"][0], "PASS", stdout)
        self.assertIn("G0-U-REPORT REPORT data rows graded 1 of 1 (100.0%): alone in their gate 1 (another vertex in 0), "
                      "by vertex 0; left out: no equal vertex 0, vertex not unique 0; FPS - bkgaware sim_pass signal-reco rows = +2; "
                      "FPS - plain background rows = -2; union FPS (sig+bkg) - (bkgaware sig + plain bkg) = +0", stdout)

    def test_constant_branch_b2(self):
        kw = {i: {"override": {"MasterAnaDev_proton_score2": np.full(ROWS, -9999.0)}} for i in range(N_MC_FILES)}
        self.build(mc_kw=kw)
        _, out = self.produce()
        _, v, _ = self.grade(out)
        self.assertEqual(v["G0-B"][0], "STOP")
        self.assertIn("B2", v["G0-B"][1])

    def test_nonfinite_b1(self):
        vals = np.linspace(0, 1, ROWS)
        vals[4] = np.nan
        self.build(data_kw={0: {"override": {"MasterAnaDev_proton_theta": vals}}})
        _, out = self.produce()
        _, v, _ = self.grade(out)
        self.assertEqual(v["G0-B"][0], "STOP")
        self.assertIn("B1", v["G0-B"][1])

    def test_var_length_differs_from_sz_c1(self):
        # in the second 1B file every _sz of the arrays is read as one more than the stored length
        self.build()
        _, out = self.produce(altering("_mc_AnaTuple_run%08d_" % (MC_RUN0 + 1), {a + "_sz": lambda x: x + 1 for a in P.ARRAYS}))
        text = out.read_text()
        self.assertIn("kind=var\tcap=NA", text)
        self.assertIn("n_len_mismatch=%d\t" % (ROWS // 2), text)
        self.assertIn("n_cross_mismatch=0\t", text)
        _, v, _ = self.grade(out)
        self.assertEqual(v["G0-S"][0], "PASS")
        self.assertEqual(v["G0-C"][0], "STOP")
        self.assertIn("C1", v["G0-C"][1])


def v_s(text):
    return [l.split("\t") for l in text.splitlines() if l.startswith("S\t")]


class Lists(Base):
    """a list branch has its own number of entries in each event"""
    def lists(self, per_row):
        """the two MC files get these lists; the selected rows are the even ones"""
        blob = ak.values_astype(ak.Array(per_row), np.int32)
        self.build(mc_kw={i: {"override": {BLOB: blob}} for i in range(N_MC_FILES)})
        _, out = self.produce()
        line = [l for l in out.read_text().splitlines() if l.startswith("V\t1B\tmc\t")]
        self.assertEqual(len(line), 1)
        return line[0].split("\t")[4:], self.grade(out)[1]

    def test_the_v_line_counts_entries_of_the_selected_rows_only(self):
        rows = [[9, 9, 9]] * ROWS  # odd rows are not selected
        rows[0::2] = [[]] * 15 + [[1], [1, 2], [3, 1, 1], [2, 5, 1, 1], [7]]
        got, v = self.lists(rows)
        self.assertEqual(got, ["n_sel=40", "n_values=22", "n_len_mismatch=0", "sz_hist=0:30,1:4,2:2,3+:4", "n_nonfinite=0",
                               "n_distinct=5", "top=1:12,2:4,3:2", "min=2", "max=7"])
        self.assertEqual((v["G0-B"][0], v["G0-C"][0]), ("PASS", "PASS"), v)

    def test_no_entry_in_any_selected_row_stops_b4(self):
        rows = [[1, 2]] * ROWS
        rows[0::2] = [[]] * (ROWS // 2)
        got, v = self.lists(rows)
        self.assertEqual(got[1], "n_values=0")
        self.assertEqual(v["G0-B"][0], "STOP")
        self.assertEqual(v["G0-B"][1], "B4 mc %s no entry in any of 40 events" % BLOB)

    def test_one_value_in_every_entry_stops_b2(self):
        _, v = self.lists([[4] * (k % 3) for k in range(ROWS)])
        self.assertIn("B2 mc " + BLOB, v["G0-B"][1])

    def test_a_stored_length_other_than_sz_is_counted(self):
        row = P.list_row(ak.Array([[1, 2], [], [3]]), np.array([2, 1, 1]))
        self.assertEqual(row[:4], ["n_sel=3", "n_values=3", "n_len_mismatch=1", "sz_hist=0:0,1:2,2:1,3+:0"])

    def test_the_reader_and_the_producer_name_the_same_branches(self):
        for s in ("mc", "data"):
            self.assertEqual(sorted(P.branches(s)), sorted(RD.expected_branches(s)))
            self.assertEqual(P.scalars(s), tuple(RD.scalars_for(s)))
        self.assertEqual((P.LISTS, P.ARRAYS), (tuple(RD.LISTS), tuple(RD.ARRAYS)))


class Shapes(Base):
    """the S lines, and what is left of the output when a branch has another shape than expected"""
    AS_LIST = {"override": {"multiplicity": ak.values_astype(ak.Array([[1] * (k % 3) for k in range(ROWS)]), np.int32)}}

    def fails_only(self, out, sample, branch, shapes="INCOMPLETE"):
        """every B, V and C line is there, except this branch's"""
        want = {(t, s, b) for s in ("mc", "data") for t, names in (("B", P.scalars(s)), ("V", P.LISTS), ("C", P.ARRAYS))
                for b in names} - {("BVC"[0 if branch in P.scalars(sample) else 1 if branch in P.LISTS else 2], sample, branch)}
        lines = [l.split("\t") for l in out.read_text().splitlines()]
        self.assertEqual({(l[0], l[2], l[3]) for l in lines if l[0] in "BVC"}, want)
        _, v, stdout = self.grade(out)
        self.assertIn("G0 VERDICT INCOMPLETE", stdout)
        self.assertEqual(v["G0-S"][0], shapes)
        self.assertNotIn(" STOP", stdout)
        return v

    def notes(self, out):
        return [l for l in out.read_text().splitlines() if l.startswith("# producer stopped")]

    def refused(self, sample, *names):
        return ["# producer stopped (%s %s): ValueError: another shape than expected (S lines)" % (sample, b) for b in names]

    def test_the_summary_is_the_first_line_and_counts_everything(self):
        self.build()
        _, out = self.produce()
        n = (N_MC_FILES * len(SHAPES["mc"]) + N_DATA_FILES * len(SHAPES["data"])  # the 1B AnaTuples
             + 4 + 3 + 6 + 1  # the selected set's three trees; the reference's sim_pass
             + len(SHAPES["mc"]) + len(SHAPES["data"]))  # the other playlists, which share one file per sample here
        self.assertEqual(out.read_text().splitlines()[1], "S\tall\tfiles=8\tchecked=%d\tdiffer=0" % n)

    def test_a_list_read_as_one_number_leaves_the_other_branches(self):
        """the first run's fault, in either file of the playlist"""
        for i in range(N_MC_FILES):
            with self.subTest(file=i):
                self.build(mc_kw={i: self.AS_LIST})
                rc, out = self.produce()
                text = out.read_text()
                self.assertEqual(rc, 1)
                self.assertEqual(v_s(text)[0], ["S", "MasterAnaDev_mc_AnaTuple_run%08d_Playlist.root" % (MC_RUN0 + i),
                                                P.TREE, "multiplicity", "want=one", "got=var:multiplicity_sz"])
                self.assertIn("differ=1\n", text)
                self.assertEqual(text.count("# producer stopped"), 1)
                self.assertIn("# producer stopped (mc multiplicity): ", text)
                self.fails_only(out, "mc", "multiplicity")
                self.tearDown()
                self.setUp()

    def test_one_number_read_as_a_list_leaves_the_other_branches(self):
        self.build(data_kw={i: {"override": {BLOB: np.arange(ROWS, dtype=np.int32), BLOB + "_sz": np.ones(ROWS, np.int32)}}
                            for i in range(N_DATA_FILES)})
        rc, out = self.produce()
        self.assertEqual(rc, 1)
        self.assertIn("\t%s\twant=var:%s_sz\tgot=one\n" % (BLOB, BLOB), out.read_text())
        self.fails_only(out, "data", BLOB)

    def test_a_branch_missing_from_a_later_file_leaves_the_others(self):
        a = P.ARRAYS[0]
        for b, sample in (("MasterAnaDev_proton_theta", "mc"), ("multiplicity", "data"), (BLOB, "mc"), (a, "data")):
            with self.subTest(branch=b):
                kw = {1: {"drop": (b,)}}
                self.build(**{sample + "_kw": kw})
                rc, out = self.produce()
                self.assertEqual(rc, 1)
                self.assertIn("\t%s\twant=%s\tgot=MISSING\n" % (b, P.expected_shapes(sample)[b]), out.read_text())
                # a list or an array takes its _sz along: the made-up file has it only as the count
                self.assertEqual(self.notes(out), self.refused(sample, *([b] if b in P.scalars(sample) else [b, b + "_sz"])))
                self.fails_only(out, sample, b)
                self.tearDown()
                self.setUp()

    def test_a_missing_count_leaves_out_the_line_that_needs_it(self):
        """the later file's _sz has another shape: three numbers per event. uproot can't write a list without its count"""
        three = np.zeros((ROWS, 3), np.int32)
        real = P.shape_of
        for b, sample in ((BLOB, "mc"), (P.ARRAYS[0], "data")):
            with self.subTest(branch=b):
                self.build(**{sample + "_kw": {1: {"override": {b: three, b + "_sz": three}}}})
                hide = lambda x: "var:%s_sz" % b if x.name == b else real(x)  # noqa: B023, E731  only the _sz differs
                with mock.patch.object(P, "shape_of", side_effect=hide):
                    rc, out = self.produce()
                self.assertEqual(rc, 1)
                self.assertIn("\t%s_sz\twant=one\tgot=fixed:3\n" % b, out.read_text())
                self.assertEqual(self.notes(out), self.refused(sample, b + "_sz"))
                self.fails_only(out, sample, b)
                self.tearDown()
                self.setUp()

    def test_a_wrong_shape_that_can_be_read_is_never_a_stop(self):
        """the review of #2827: a branch of another shape gave a wrong count, and that count a STOP"""
        rng = np.random.default_rng(1)
        three = rng.integers(0, 4, (ROWS, 3)).astype(np.int32)
        two = ak.from_regular(ak.Array(rng.integers(0, 4, (ROWS, 2)).astype(np.int32)))
        for b, change, got in (("multiplicity", {"multiplicity": three}, "fixed:3"),
                               ("multiplicity", {"multiplicity": two}, "var:multiplicity_sz"),
                               (BLOB, {BLOB: three, BLOB + "_sz": (np.arange(ROWS) % 4).astype(np.int32)}, "fixed:3")):
            for files in (range(N_MC_FILES), (1,)):
                with self.subTest(branch=b, got=got, files=list(files)):
                    self.build(mc_kw={i: {"override": change} for i in files})
                    rc, out = self.produce()
                    self.assertEqual(rc, 1)
                    self.assertEqual([(l[3], l[5]) for l in v_s(out.read_text())[:-1]], [(b, "got=" + got)] * len(files))
                    self.assertEqual(self.notes(out), self.refused("mc", b))
                    self.fails_only(out, "mc", b)
                    self.tearDown()
                    self.setUp()

    def test_the_arrays_must_be_lists_in_every_file(self):
        for files in ((0,), (1,), (0, 1)):
            with self.subTest(fixed_in=files):
                self.build(data_kw={i: {"fixed": True} for i in files})
                _, out = self.produce()
                self.assertEqual([l[3:] for l in v_s(out.read_text())[:-1]],
                                 [[a, "want=var:%s_sz" % a, "got=fixed:3"] for a in P.ARRAYS] * len(files))
                self.assertEqual(self.notes(out), self.refused("data", *sorted(P.ARRAYS)))
                self.assertEqual([l for l in out.read_text().splitlines() if l.startswith("C\t1B\tdata")], [])
                _, v, _ = self.grade(out)
                self.assertEqual((v["G0-C"][0], v["G0"][1]), ("INCOMPLETE", "INCOMPLETE"))
                self.tearDown()
                self.setUp()

    def test_a_wrong_shape_in_another_playlist_is_incomplete_and_leaves_1b(self):
        """the review of #2827: part A compares only names and types there, so G0 passed"""
        three = np.zeros((ROWS, 3), np.int32)
        for sample, change, branch in (("mc", {"multiplicity": three}, "multiplicity"),
                                       ("data", {BLOB: three, BLOB + "_sz": np.zeros(ROWS, np.int32)}, BLOB),
                                       ("mc", {"mc_run": three}, "mc_run")):
            with self.subTest(sample=sample, branch=branch):
                self.build(other_kw={sample: {"override": change}})
                rc, out = self.produce()
                self.assertEqual((rc, self.notes(out)), (0, []))
                self.assertEqual([l[1:4] + l[5:] for l in v_s(out.read_text())[:-1]],
                                 [["other_%s.root" % sample, P.TREE, branch, "got=fixed:3"]])
                _, v, _ = self.grade(out)
                self.assertEqual({k: v[k][0] for k in ("G0-S", "G0-A", "G0-U", "G0-B", "G0-C")},
                                 {"G0-S": "INCOMPLETE", "G0-A": "PASS", "G0-U": "PASS", "G0-B": "PASS", "G0-C": "PASS"})
                self.assertEqual(v["G0"][1], "INCOMPLETE")
                self.tearDown()
                self.setUp()

    def test_an_absent_file_of_another_playlist_stays_a1(self):
        self.build()
        (self.d / "other_data.root").unlink()
        _, out = self.produce()
        self.assertIn("files=7\t", out.read_text())
        _, v, _ = self.grade(out)
        self.assertEqual((v["G0-S"][0], v["G0-A"][0], v["G0-A"][1][:2]), ("PASS", "STOP", "A1"))

    def test_a_wrong_shape_that_the_match_needs_leaves_out_the_whole_sample(self):
        def sel(tree, branch):
            """the selected set, or the reference, with one branch as [2]"""
            path = self.bkgaware if tree == "reference" else self.selset
            with uproot.open(path) as f:
                cols = {t: f[t].arrays(library="np") for t in ("mc_signal_reco", "mc_background", "data")}
            t = "mc_signal_reco" if tree == "reference" else tree
            cols[t][branch] = np.stack([cols[t][branch]] * 2, axis=1)
            with uproot.recreate(path) as f:
                for k, c in cols.items():
                    f[k] = c

        two = np.zeros((ROWS, 2), np.int32)
        for name, kw, tree, branch, without in (
                ("mc run", {"mc_kw": {1: {"override": {"mc_run": two}}}}, None, None, "mc"),
                ("vertex", {"data_kw": {1: {"override": {"vtx": np.zeros((ROWS, 3))}}}}, None, None, "data"),
                ("sim_pass", {}, "mc_signal_reco", "sim_pass", "mc"),
                ("background", {}, "mc_background", "mc_subrun", "mc"),
                ("selected gate", {}, "data", "ev_gate", "data"),
                ("reference", {}, "reference", "sim_pass", "bkgaware")):
            with self.subTest(name):
                self.build(**kw)
                if tree:
                    sel(tree, branch)
                rc, out = self.produce()
                self.assertEqual(rc, 1)
                self.assertEqual(len(v_s(out.read_text())), 2, out.read_text()[:900])
                self.assertEqual(self.notes(out), ["# producer stopped (%s): ValueError: %s" % (
                    ("R bkgaware", "another shape than expected (S lines)") if without == "bkgaware" else
                    ("fill " + without, "what the match needs has another shape than expected (S lines)"))])
                lines = [l.split("\t") for l in out.read_text().splitlines()]
                self.assertEqual({l[2] for l in lines if l[0] in "RUBVC"} & {"mc", "data", "bkgaware"},
                                 {"mc", "data", "bkgaware"} - {without})
                _, v, stdout = self.grade(out)
                self.assertEqual(v["G0"][1], "INCOMPLETE")
                self.assertNotIn(" STOP", stdout)
                self.tearDown()
                self.setUp()

    def test_without_the_comparison_nothing_is_graded(self):
        self.build()
        with mock.patch.object(P, "g0_s", side_effect=OSError("no")):
            rc, out = self.produce()
        self.assertEqual(rc, 1)
        self.assertEqual([l for l in out.read_text().splitlines() if l.startswith(("U\t", "B\t", "V\t", "C\t"))], [])
        self.assertNotIn("state=present", out.read_text())
        self.assertIn("G0 VERDICT INCOMPLETE", self.grade(out)[2])

    def test_a_branch_that_cannot_be_read_leaves_the_others(self):
        """its shape is right, but the later file's entries can't be read"""
        a = P.ARRAYS[0]
        for b, bad, sample in (("multiplicity", "multiplicity", "mc"), (BLOB, BLOB, "data"), (BLOB, BLOB + "_sz", "mc"),
                               (a, a + "_sz", "data")):
            with self.subTest(unreadable=bad):
                self.build()
                run = MC_RUN0 + 1 if sample == "mc" else DATA_RUN0 + 1
                rc, out = self.produce(altering("_%s_AnaTuple_run%08d_" % (sample, run), {bad: broken}))
                self.assertEqual(rc, 1)
                self.assertEqual(self.notes(out), ["# producer stopped (%s read %s): OSError: a damaged basket" % (sample, bad)])
                self.fails_only(out, sample, b, shapes="PASS")
                self.tearDown()
                self.setUp()

    def test_a_line_that_cannot_be_made_leaves_the_others(self):
        self.build()
        rc, out = self.produce(altering("_mc_AnaTuple_", {"multiplicity": lambda x: ak.Array([[1] * (k % 3) for k in range(ROWS)])}))
        self.assertEqual(rc, 1)
        self.assertEqual(len(self.notes(out)), 1)
        self.assertIn("# producer stopped (mc multiplicity): ", self.notes(out)[0])
        self.fails_only(out, "mc", "multiplicity", shapes="PASS")

    def test_every_difference_is_listed_at_once(self):
        self.build(mc_kw={0: self.AS_LIST, 1: {"drop": ("MasterAnaDev_proton_theta",)}},
                   data_kw={1: {"override": {"vtx": np.zeros((ROWS, 3)), "ev_gate": np.zeros((ROWS, 2), np.int32)}}})
        with uproot.recreate(self.bkgaware) as f:
            f["mc_signal_reco"] = {"sim_pass": np.ones((5, 2), np.int32)}
        _, out = self.produce()
        self.assertEqual([l[2:] for l in v_s(out.read_text())], [
            [P.TREE, "multiplicity", "want=one", "got=var:multiplicity_sz"],
            [P.TREE, "MasterAnaDev_proton_theta", "want=one", "got=MISSING"],
            [P.TREE, "ev_gate", "want=one", "got=fixed:2"],
            [P.TREE, "vtx", "want=fixed:4", "got=fixed:3"],
            ["mc_signal_reco", "sim_pass", "want=one", "got=fixed:2"],
            ["files=8", mock.ANY, "differ=5"]])

    def test_an_absent_reference_is_not_a_shape(self):
        self.build()
        self.bkgaware.unlink()
        _, out = self.produce()
        self.assertIn("\nS\tall\tfiles=7\t", out.read_text())
        self.assertIn("differ=0\n", out.read_text())

    def test_an_unreadable_file_is_a_difference(self):
        self.build()
        name = (self.mdir / "1B_Data.txt").read_text().split()[1]
        Path(name).write_bytes(b"not a ROOT file")
        rc, out = self.produce()
        self.assertEqual(rc, 1)
        s = v_s(out.read_text())
        self.assertEqual(s[0][:5], ["S", os.path.basename(name), "-", "-", "want=readable"])
        self.assertTrue(s[0][5].startswith("got="))
        v = self.grade(out)[1]
        self.assertEqual((v["G0-S"][0], v["G0-A"][0]), ("INCOMPLETE", "PASS"))

    def test_a_file_unreadable_only_at_first_is_not_graded_later(self):
        """the comparison could not see its branches, so nothing vouches for them"""
        for part, without in (("_data_AnaTuple_run%08d_" % DATA_RUN0, "data"), ("selset", "both"), ("bkgaware", "bkgaware")):
            with self.subTest(file=part):
                self.build()
                failed = []

                def once(path):
                    if part in str(path) and not failed:  # noqa: B023
                        failed.append(path)  # noqa: B023
                        raise OSError("busy")
                    return uproot.open(path)
                rc, out = self.produce(once)
                self.assertEqual((rc, len(failed)), (1, 1))
                have = {l.split("\t")[2] for l in out.read_text().splitlines() if l[:2] in ("U\t", "R\t")}
                self.assertEqual({"mc", "data", "bkgaware"} & have,
                                 {"data": {"mc", "bkgaware"}, "both": {"bkgaware"}, "bkgaware": {"mc", "data"}}[without])
                self.assertNotIn(" STOP", self.grade(out)[2])
                self.tearDown()
                self.setUp()

    def test_a_branch_of_two_leaves_has_no_shape(self):
        leaf = mock.Mock(classname="TLeafI")
        self.assertEqual(P.shape_of(mock.Mock(member=lambda k: [leaf, leaf])), "other:TLeafI,TLeafI")


class RepeatedGates(Base):
    """a data identity names a beam gate, which may hold several events, selected or not"""
    # the first 1B data file: gates 0 to 3 hold 2, 3, 2 and 3 events, every later gate holds one
    GATES = [0, 0, 1, 1, 1, 2, 2, 3, 3, 3] + list(range(4, 4 + ROWS - 10))
    SELECTED = [0, 1, 2, 3, 4, 6, 8] + list(range(10, ROWS))  # rows: all of gates 0 and 1, one event of gates 2 and 3
    MC = [(MC_RUN0, 1, k) for k in range(0, ROWS, 2)]

    def gated(self, rows=None, gates=None, shift=(), vtx=None, override=None):
        """build and produce with these selected rows of the first file; shift: selected rows whose vertex is changed"""
        rows, gates = self.SELECTED if rows is None else rows, self.GATES if gates is None else gates
        xyz = (vertex(DATA_RUN0) if vtx is None else vtx)[:, :3].copy()
        for r in shift:
            xyz[r, 2] = np.nextafter(xyz[r, 2], np.inf)
        self.build(data_kw={0: {"gates": gates, "vtx": vtx, "override": override}},
                   sel={"mc_ids": self.MC,  # the first data row is of a run outside 1B, with its own vertex
                        "data_ids": [(99999, 1, 0)] + [(DATA_RUN0, 1, gates[r]) for r in rows],
                        "data_vtx": np.vstack([[[7.0, 8.0, 9.0]], xyz[rows]])})
        self.bkgaware.unlink()
        write_bkgaware(self.bkgaware, len(rows), self.n_mc)  # the reference holds 1B's rows only
        _, out = self.produce()
        g = [l for l in out.read_text().splitlines() if l.startswith("G\t")]
        self.assertEqual(len(g), 1)
        self.g = dict(kv.split("=") for kv in g[0].split("\t")[3:])
        self.g = {k: int(v) for k, v in self.g.items()}
        return self.grade(out)[1], out

    def test_events_of_one_gate_are_told_apart_by_their_vertex(self):
        v, out = self.gated()
        self.assertEqual(self.g, {"n_alone": 30, "n_by_vertex": 7, "n_out_no_vertex": 0, "n_out_same_vertex": 0,
                                  "n_alone_vtx_differs": 0})
        text = out.read_text()
        self.assertIn("U\t1B\tdata\tn_sel=37\tn_dup_sel=3\tn_dup_anatuple=6\tn_unmatched=0\t", text)
        for c in ("G0-A", "G0-U", "G0-B", "G0-C"):
            self.assertEqual(v[c][0], "PASS", v)

    def test_the_selected_event_of_a_gate_is_graded_and_the_other_is_not(self):
        for row, state in ((5, "PASS"), (6, "STOP"), (7, "PASS"), (8, "STOP"), (0, "STOP"), (12, "STOP")):
            with self.subTest(row=row):  # 5 and 7 are events of gates 2 and 3 that were not selected
                vals = np.linspace(0, 1, ROWS)
                vals[row] = np.nan
                v, _ = self.gated(override={"MasterAnaDev_proton_theta": vals})
                self.assertEqual(v["G0-B"][0], state, v)
                self.tearDown()
                self.setUp()

    def test_one_vertex_twice_in_a_gate_is_left_out(self):
        vtx = vertex(DATA_RUN0)
        vtx[1, :3] = vtx[0, :3]    # gate 0: both events selected
        vtx[5, :3] = vtx[6, :3]    # gate 2: only one of the two selected
        v, _ = self.gated(vtx=vtx)
        self.assertEqual((self.g["n_by_vertex"], self.g["n_out_same_vertex"], self.g["n_out_no_vertex"]), (4, 3, 0))
        self.assertEqual(v["G0-U"][0], "PASS", v)

    def test_two_selected_rows_with_the_vertex_of_one_event_are_left_out(self):
        rows = self.SELECTED + [6]
        self.gated(rows=rows)
        self.assertEqual((self.g["n_by_vertex"], self.g["n_out_same_vertex"]), (6, 2))

    def test_one_event_selected_twice_is_not_alone_in_its_gate(self):
        self.gated(rows=self.SELECTED + [20])
        self.assertEqual((self.g["n_alone"], self.g["n_out_same_vertex"]), (29, 2))

    def test_a_vertex_that_no_event_of_the_gate_has_is_left_out(self):
        v, _ = self.gated(shift=(3, 8))
        self.assertEqual((self.g["n_by_vertex"], self.g["n_out_no_vertex"]), (5, 2))
        self.assertEqual(v["G0-U"][0], "PASS", v)

    def test_each_coordinate_of_the_vertex_counts(self):
        for c in range(3):
            vtx = vertex(DATA_RUN0)
            vtx[5, :3] = vtx[6, :3]
            vtx[5, c] += 1.0  # the two events of gate 2 differ only here
            self.gated(vtx=vtx)
            self.assertEqual((self.g["n_by_vertex"], self.g["n_out_same_vertex"]), (7, 0), c)
            self.tearDown()
            self.setUp()

    def test_some_alone_rows_with_another_vertex_stop_u7(self):
        v, _ = self.gated(shift=(20,))
        self.assertEqual((self.g["n_alone"], self.g["n_alone_vtx_differs"]), (30, 1))
        self.assertEqual(v["G0-U"][0], "STOP")
        self.assertIn("U7", v["G0-U"][1])

    def test_no_vertex_agrees_falls_back_to_the_gate_rule(self):
        # row 6 alone keeps its vertex: with no alone row to confirm the comparison, it is not used either
        v, out = self.gated(shift=[r for r in range(ROWS) if r != 6])
        self.assertEqual(self.g, {"n_alone": 30, "n_by_vertex": 0, "n_out_no_vertex": 7, "n_out_same_vertex": 0,
                                  "n_alone_vtx_differs": 30})
        self.assertIn("B\t1B\tdata\tmultiplicity\tn_sel=30\t", out.read_text())
        self.assertEqual(v["G0-U"][0], "PASS", v)

    def test_too_few_graded_rows_stop_u6(self):
        gates = [r // 2 for r in range(34)] + list(range(17, 23))  # 6 of 40 rows alone, and only they agree
        v, _ = self.gated(rows=list(range(ROWS)), gates=gates, shift=range(34))
        self.assertEqual((self.g["n_alone"], self.g["n_out_no_vertex"]), (6, 34))
        self.assertEqual(v["G0-U"][0], "STOP")
        self.assertIn("U6", v["G0-U"][1])

    def test_a_gate_that_the_anatuple_lacks_stops_u4(self):
        gates = list(self.GATES)
        self.build(data_kw={0: {"gates": gates}},
                   sel={"mc_ids": self.MC,
                        "data_ids": [(DATA_RUN0, 1, gates[r]) for r in self.SELECTED] + [(DATA_RUN0, 1, 900)],
                        "data_vtx": np.vstack([vertex(DATA_RUN0)[self.SELECTED, :3], [[1.0, 2.0, 3.0]]])})
        _, out = self.produce()
        v = self.grade(out)[1]
        self.assertEqual(v["G0-U"][0], "STOP")
        self.assertIn("U4 data n_unmatched=1", v["G0-U"][1])
        self.assertNotIn("INCOMPLETE", v["G0-U"][1])

    def test_match_data_returns_the_right_rows_in_any_order(self):
        rng = np.random.default_rng(5)
        gate, vtx = np.array(self.GATES), vertex(DATA_RUN0)[:, :3]
        ana, pick = rng.permutation(ROWS), rng.permutation(self.SELECTED)
        rows, n = P.match_data(gate[pick], vtx[pick], gate[ana], vtx[ana])
        self.assertEqual(sorted(ana[rows].tolist()), sorted(self.SELECTED))
        self.assertEqual(sum(n.values()), len(self.SELECTED))


class References(Base):
    def r_line(self, out, name):
        return [l.split("\t") for l in out.read_text().splitlines() if l.startswith("R\t1B\t%s\t" % name)][0]

    def test_r_lines_carry_counts_and_hashes(self):
        self.build()
        _, out = self.produce()
        b = self.r_line(out, "bkgaware")
        self.assertEqual(b[3:], ["state=present", "sha256=" + P.sha256_file(str(self.bkgaware)),
                                 "data=%d" % self.n_data, "sig_pass=%d" % self.n_mc])
        m = self.r_line(out, "mergejson")
        self.assertEqual(m[3:5], ["state=found", "sha256=" + P.sha256_file(str(self.merge_dir / "completeness.json"))])
        self.assertEqual(m[5], "bkg=0")

    def test_absent_bkgaware_reads_incomplete(self):
        self.build()
        self.bkgaware.unlink()
        _, out = self.produce()
        self.assertEqual(self.r_line(out, "bkgaware")[3], "state=absent")
        _, v, _ = self.grade(out)
        self.assertEqual(v["G0-U"][0], "INCOMPLETE")

    def test_absent_merge_json_passes_with_u5c_not_checkable(self):
        self.build()
        (self.merge_dir / "completeness.json").unlink()
        _, out = self.produce()
        self.assertEqual(self.r_line(out, "mergejson")[3], "state=absent")
        _, v, stdout = self.grade(out)
        self.assertEqual(v["G0-U"][0], "PASS", stdout)
        self.assertIn("U5c NOT CHECKABLE", stdout)

    def test_an_oversized_json_is_too_large(self):
        self.build()
        old = P.JSON_CAP
        P.JSON_CAP = 16
        try:
            _, out = self.produce()
        finally:
            P.JSON_CAP = old
        m = self.r_line(out, "mergejson")
        self.assertEqual(m[3], "state=too_large")
        self.assertEqual(m[4], "sha256=" + P.sha256_file(str(self.merge_dir / "completeness.json")))

    def test_two_json_or_two_counts_are_ambiguous(self):
        self.build()
        (self.merge_dir / "other.json").write_text("{}")
        _, out = self.produce()
        self.assertEqual(self.r_line(out, "mergejson")[3], "state=ambiguous:2_json")
        (self.merge_dir / "other.json").unlink()
        (self.merge_dir / "completeness.json").write_text('{"1B": {"mc_background": 1, "x": {"mc_background": 2}}}')
        out.unlink()
        _, out = self.produce()
        self.assertEqual(self.r_line(out, "mergejson")[3], "state=ambiguous:2_counts")
        _, v, stdout = self.grade(out)
        self.assertEqual(v["G0-U"][0], "PASS", stdout)
        self.assertIn("U5c NOT CHECKABLE", stdout)


class GeneratorsAndHpss(Base):
    def d_verdict(self):
        _, out = self.produce()
        return self.grade(out)[1]["G0-D"], out.read_text()

    def test_d_rows_carry_size_and_mtime(self):
        self.build()
        _, text = self.d_verdict()
        g = self.gen_files[0]
        self.assertIn("D\t%s\t%s\tpresent\tsize=7\tmtime=%d\n" % (g.stem, g, int(os.stat(g).st_mtime)), text)
        self.assertIn("H\t%s\tpresent\tsize=%d\n" % (RD.HPSS_TAR, RD.HPSS_TAR_SIZE), text)

    def test_absent_input_with_the_tar_is_carry_hpss(self):
        self.build()
        self.gen_files[1].unlink()
        v, text = self.d_verdict()
        self.assertIn("absent\tsize=NA\tmtime=NA", text)
        self.assertEqual(v[0], "CARRY")
        self.assertIn("known HPSS source", v[1])

    def test_absent_input_and_absent_tar_is_carry_regeneration(self):
        self.build()
        self.gen_files[1].unlink()
        self.write_hsi(None)
        v, text = self.d_verdict()
        self.assertIn("H\t%s\tabsent\tsize=NA" % P.HPSS_TAR, text)
        self.assertEqual(v[0], "CARRY")
        self.assertIn("REGENERATION", v[1])

    def test_directory_without_the_tar_is_absent(self):
        self.build()
        self.gen_files[1].unlink()
        self.write_hsi(text="%s:\n-rw-r-----    1 josephrb  josephrb  5 Dec  6 09:31 other.tar\nhsi_rc=0\n"
                       % P.HPSS_TAR.rsplit("/", 1)[0])
        v, text = self.d_verdict()
        self.assertIn("H\t%s\tabsent\tsize=NA" % P.HPSS_TAR, text)
        self.assertIn("REGENERATION", v[1])

    def test_tar_at_another_size_is_carry_regeneration(self):
        self.build()
        self.gen_files[1].unlink()
        self.write_hsi(RD.HPSS_TAR_SIZE - 1)
        v, _ = self.d_verdict()
        self.assertIn("REGENERATION", v[1])

    def test_unreadable_hsi_output_writes_no_h_line(self):
        row = "-rw-r----- 1 a b 5 Dec 6 09:31 eav139-a9-raw-20261206d.tar\n"
        for text in ("hsi_rc=0\n", "garbage\n", row + "hsi_rc=0\nx\n", "Permission denied\nhsi_rc=1\n",
                     row + "hsi_rc=0\n",  # a row but no "<dir>:" header
                     P.HPSS_TAR.rsplit("/", 1)[0] + ":\n" + row + "hsi_rc=0\nx\n"):  # rc line not last
            with self.subTest(text=text):
                self.build()
                self.gen_files[1].unlink()
                self.write_hsi(text=text)
                rc, out = self.produce()
                body = out.read_text()
                self.assertEqual(rc, 1)
                self.assertNotIn("\nH\t", body)
                self.assertIn("# producer stopped (H):", body)
                self.assertEqual(self.grade(out)[1]["G0-D"][0], "INCOMPLETE")
                self.tearDown()
                self.setUp()

    def test_relative_generator_path_stops_d_only(self):
        self.build()
        self.generators.write_text("genie\trelative/x.root\n")
        rc, out = self.produce()
        self.assertEqual(rc, 1)
        text = out.read_text()
        self.assertIn("# producer stopped (D):", text)
        self.assertIn("\nH\t", text)
        self.assertIn("\nR\t1B\tbkgaware\t", text)

    def test_generator_paths_reach_only_one_lstat_each(self):
        self.build()
        gens = {str(g) for g in self.gen_files}
        real = {"open": builtins.open, "stat": os.stat, "lstat": os.lstat, "listdir": os.listdir,
                "scandir": os.scandir}
        seen = []

        def name(p):
            return os.fspath(p) if isinstance(p, (str, os.PathLike)) else None

        def guard(fn):
            def f(p, *a, **k):
                if name(p) in gens:
                    raise AssertionError("%s on a generator path %s" % (fn, p))
                return real[fn](p, *a, **k)
            return f

        def lstat(p, *a, **k):
            if name(p) in gens:
                seen.append(name(p))
            return real["lstat"](p, *a, **k)

        rows = []
        with mock.patch("builtins.open", guard("open")), mock.patch("os.stat", guard("stat")), \
                mock.patch("os.listdir", guard("listdir")), mock.patch("os.scandir", guard("scandir")), \
                mock.patch("os.lstat", lstat):
            P.g0_d(lambda *f: rows.append(f), str(self.generators))
        self.assertEqual(sorted(seen), sorted(gens))  # each path exactly once
        self.assertEqual([r[3] for r in rows], ["present"] * len(gens))

    def test_symlinked_generator_input_stops_d(self):
        self.build()
        link = self.d / "linked.gst.root"
        link.symlink_to(self.gen_files[0])
        self.generators.write_text("linked\t%s\n" % link)
        rc, out = self.produce()
        self.assertEqual(rc, 1)
        text = out.read_text()
        self.assertIn("# producer stopped (D):", text)
        self.assertNotIn("\nD\t", text)
        self.assertIn("\nH\t", text)

    def test_hpss_tar_is_the_readers(self):
        self.assertEqual(P.HPSS_TAR, RD.HPSS_TAR)


class Robustness(Base):
    def test_producer_exception_ends_rc1_and_reads_incomplete(self):
        self.build()
        self.selset.unlink()
        rc, out = self.produce()
        self.assertEqual(rc, 1)
        text = out.read_text()
        for part in ("fill mc", "fill data"):
            self.assertIn("# producer stopped (%s):" % part, text)
        self.assertIn("\nR\t1B\tbkgaware\tstate=present\t", text)  # the references don't depend on it either
        self.assertIn("\nR\t1B\tmergejson\tstate=found\t", text)
        self.assertEqual(v_s(text), [["S", "selset.root", "-", "-", "want=readable", mock.ANY],
                                     ["S", "all", "files=8", mock.ANY, "differ=1"]])
        self.assertTrue(text.endswith("== G0-END rc=1\n"))
        grc, v, _ = self.grade(out)
        self.assertEqual(v["G0-A"][0], "PASS")
        self.assertEqual(v["G0-D"][0], "PASS")  # D and H do not depend on the selected set
        self.assertNotEqual(grc, 0)

    def test_never_overwrites(self):
        self.build()
        _, out = self.produce()
        with self.assertRaises(FileExistsError):
            self.produce()

    def test_absent_first_file_is_a1(self):
        self.build()
        (self.mdir / "1C_Data.txt").write_text("/nonexistent/MasterAnaDev_data_AnaTuple_run00000001_Playlist.root\n")
        _, out = self.produce()
        _, v, _ = self.grade(out)
        self.assertEqual(v["G0-A"][0], "STOP")
        self.assertIn("A1", v["G0-A"][1])

    def test_relative_manifest_path_stops_the_producer(self):
        self.build()
        (self.mdir / "1A_MC.txt").write_text("relative/file.root\n")
        rc, out = self.produce()
        self.assertEqual(rc, 1)
        _, v, stdout = self.grade(out)
        self.assertEqual((v["G0-A"][0], v["G0-B"][0], v["G0-C"][0]), ("INCOMPLETE", "PASS", "PASS"), stdout)

    def test_the_selected_set_is_hashed_once(self):
        self.build()
        with mock.patch.object(P, "sha256_file", side_effect=P.sha256_file) as sha:
            self.produce()
        self.assertEqual([c.args[0] for c in sha.call_args_list].count(str(self.selset)), 1)

    def test_an_error_text_stays_on_its_line(self):
        def fail(*a):
            raise ValueError("first\nU\t1B\tmc\tn_sel=1\n" + "x" * 400)
        self.build()
        with mock.patch.object(P, "g0_h", fail):
            rc, out = self.produce()
        self.assertEqual(rc, 1)
        note = [l for l in out.read_text().splitlines() if "stopped" in l]
        self.assertEqual(len(note), 1)
        self.assertTrue(note[0].startswith("# producer stopped (H): ValueError: first U 1B mc n_sel=1 xxx"), note)
        self.assertLess(len(note[0]), 330)

    def test_identity_packing_refuses_aliasing_values(self):
        with self.assertRaises(ValueError):
            P.ids([np.array([1 << 24]), np.array([0]), np.array([0])])
        with self.assertRaises(ValueError):
            P.ids([np.array([1]), np.array([-1]), np.array([0])])
        a = P.ids([np.array([5, 5]), np.array([1, 2]), np.array([3, 3])])
        self.assertNotEqual(a[0], a[1])
        b = P.ids([np.array([5, 5]), np.array([1, 0]), np.array([0, 1 << 16])])  # nth above 16 bits
        self.assertNotEqual(b[0], b[1])
        self.assertEqual(int(b[1]), (5 << 39) | (1 << 16))

    def test_usage(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "g0_produce.py"), "--out", "x"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)

    def test_leaf_type_unsigned(self):
        p = self.d / "u.root"
        with uproot.recreate(p) as f:
            f["T"] = {"u": np.array([1], np.uint32), "c": np.array([1], np.int16)}
        t = uproot.open(p)["T"]
        self.assertEqual(P.leaf_type(t["u"]), "UInt_t")
        self.assertEqual(P.leaf_type(t["c"]), "Short_t")


if __name__ == "__main__":
    unittest.main()
