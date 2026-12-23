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


def scalar_values(n, seed):
    rng = np.random.default_rng(seed)
    out = {}
    for b in P.SCALARS + P.MC_ONLY_SCALARS:
        if b in ("MasterAnaDev_proton_prongType", "VertexTrackMultiplicity", "multiplicity",
                 "MasterAnaDev_BlobNTracks", "truth_N_proton"):
            out[b] = rng.integers(0, 4, n).astype(np.int32)
        else:
            v = rng.normal(size=n)
            v[::5] = -9999.0  # a default value on some events, as in real AnaTuples
            out[b] = v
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
    cols.update(scalar_values(rows, run))
    if sample == "data":
        cols.pop("truth_N_proton")
    sz = (np.arange(rows) % 4).astype(np.int32)
    if gates is not None:
        cols[ident[2]] = np.asarray(gates, np.int32)
    types = {k: v.dtype for k, v in cols.items()}
    if sample == "data":
        cols["vtx"] = vertex(run, rows) if vtx is None else vtx
        types["vtx"] = (np.float64, (4,))
    for a in P.ARRAYS:
        dt = np.int32 if a.endswith("prongType") else np.float64
        if fixed:
            types[a] = (dt, (3,))
            cols[a] = np.zeros((rows, 3), dt)
            types[a + "_sz"] = np.int32
            cols[a + "_sz"] = np.minimum(sz, 3)
        else:
            types[a] = "var * " + ("int32" if dt is np.int32 else "float64")
            cols[a] = ak.Array([[dt(1)] * int(k) for k in sz])
    for k, v in (override or {}).items():
        cols[k] = v
        types[k] = v.dtype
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


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.mdir = self.d / "manifests"
        self.mdir.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, mc_kw=None, data_kw=None, other_drop=(), sel=None):
        """12 playlists; 1B has N_MC_FILES / N_DATA_FILES files, every other playlist one shared file"""
        other = {s: self.d / ("other_%s.root" % s) for s in ("mc", "data")}
        write_anatuple(other["mc"], "mc", 999000, drop=other_drop)
        write_anatuple(other["data"], "data", 9000)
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

    def produce(self):
        out = self.d / "g0.out"
        rc = P.produce(str(out), str(self.mdir), str(self.selset), uproot.open, now="20261221T000000Z",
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
            if len(parts) >= 2 and parts[0] in ("G0-A", "G0-U", "G0-B", "G0-C", "G0-D", "G0"):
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
        for c in ("G0-A", "G0-U", "G0-B", "G0-C", "G0-D"):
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

    def test_fixed_overflow_c1(self):
        over = (np.arange(ROWS) % 5).astype(np.int32)  # 4 > capacity 3
        kw = {i: {"fixed": True, "override": {"MasterAnaDev_sec_protons_proton_scores_sz": over}}
              for i in range(N_MC_FILES)}
        self.build(mc_kw=kw)
        _, out = self.produce()
        text = out.read_text()
        self.assertIn("kind=fixed\tcap=3\tcount=NA", text)
        _, v, _ = self.grade(out)
        self.assertEqual(v["G0-C"][0], "STOP")
        self.assertIn("C1", v["G0-C"][1])


    def test_var_length_differs_from_sz_c1(self):
        # the first 1B file (which sets the L kind) is var; the second stores every array at fixed length 3,
        # so on its selected rows (k even: _sz 0 or 2) the stored length 3 differs from _sz
        self.build(mc_kw={1: {"fixed": True}})
        _, out = self.produce()
        text = out.read_text()
        self.assertIn("kind=var\tcap=NA", text)
        self.assertIn("n_len_mismatch=%d\t" % (ROWS // 2), text)
        self.assertIn("n_cross_mismatch=0\t", text)
        _, v, _ = self.grade(out)
        self.assertEqual(v["G0-C"][0], "STOP")
        self.assertIn("C1", v["G0-C"][1])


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
        self.assertIn("# producer stopped (A-U-B-R-C):", text)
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
