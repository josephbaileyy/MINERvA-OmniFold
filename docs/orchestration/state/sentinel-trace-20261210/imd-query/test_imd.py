"""Tests of imd_remote.py (the reader), imd_verify.py (verifier and readout) and the pins, on synthetic S1 dumps.

Run: python3 -I -B test_imd.py -v   (stdlib unittest + numpy; macOS has no O_NOATIME, so run() takes allow_atime)
The synthetic dumps carry every member the reader loads, with the S1 dtypes; the reference values come from the
generator's own arrays row by row, not from the reader's code.
"""
import contextlib
import copy
import hashlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import imd_remote as R  # noqa: E402
import imd_verify as V  # noqa: E402

REPO = HERE.parents[4]
MP2 = "docs/orchestration/state/measurement-paper/phase1/mp2"
ORIG = {k: copy.deepcopy(getattr(R, k)) for k in ("S1_PINS", "ROW_PINS", "N_MCGEN", "S1_DIR")}
M_E = V.M_E


def sha(b):
    return hashlib.sha256(b).hexdigest()


def make_dumps(root, nper=40, seed=7):
    """Twelve s1_<pl>.npz with q3 NaN on 2 rows and W NaN on 3 rows each (disjoint). q3 rows are built as inverse
    muon decay (FS mu-, nu_e; E_nu + m_e = E_mu + E_nue); others carry a proton and a pi+."""
    rng = np.random.default_rng(seed)
    pins, truth, row0 = {}, {"q3_undefined": [], "W_undefined": []}, 0
    for p in R.PLAYLISTS:
        n = nper
        pt = rng.uniform(0.01, 2.0, n); pz = rng.uniform(1.6, 50.0, n)
        q3 = rng.uniform(0.1, 3.0, n); W = rng.uniform(0.9, 3.0, n); ea = rng.uniform(0.0, 2.0, n)
        iq, iw = np.array([3, 17]), np.array([5, 6, 30])
        q3[iq] = np.nan; W[iw] = np.nan; ea[iq] = 0.0
        it = rng.choice([1, 2, 3, 8], n).astype(np.int32); it[iq] = 7
        enu = rng.uniform(2000.0, 60000.0, n); enu[iq] = rng.uniform(11000.0, 40000.0, iq.size)
        pdgs, Es = [], []
        for i in range(n):
            if i in iq:
                emu = enu[i] * 0.9
                pdgs.append([13, 12]); Es.append([emu, enu[i] + M_E - emu])
            else:
                pdgs.append([13, 2212, 211]); Es.append([enu[i] * 0.5, 1000.0, 400.0])
        cnt = np.array([len(x) for x in pdgs], np.int32)
        off = np.zeros(n + 1, np.int64); np.cumsum(cnt, out=off[1:])
        fs_pdg = np.concatenate([np.array(x, np.int32) for x in pdgs])
        fs_E = np.concatenate([np.array(x, np.float64) for x in Es])
        rec = {"mcgen_row0": np.int64(row0), "n_rows": np.int64(n),
               "mc_run": np.arange(n, dtype=np.int32) + 110000, "mc_subrun": np.full(n, 3, np.int32),
               "mc_nthEvtInFile": np.arange(n, dtype=np.int32), "mc_intType": it,
               "mc_current": np.ones(n, np.int32), "mc_incoming": np.full(n, 14, np.int32), "mc_incomingE": enu,
               "mc_targetZ": np.full(n, 6, np.int32), "mc_targetA": np.full(n, 12, np.int32),
               "mc_targetNucleon": np.where(np.isin(np.arange(n), iq), 0, 2112).astype(np.int32),
               "mc_Q2": rng.uniform(0, 1e6, n), "mc_nFSPart": cnt,
               "g2_MC": pt, "g2_MC_pz": pz, "g2_MC_eavail": ea, "g2_MC_q3": q3, "g2_MC_W": W,
               "mc_primFSLepton": rng.normal(size=(n, 4)), "mc_incomingPartVec": rng.normal(size=(n, 4)),
               "fs_offsets": off, "fs_pdg": fs_pdg, "fs_E": fs_E, "fs_px": fs_E * 0.1, "fs_py": fs_E * 0.2,
               "fs_pz": fs_E * 0.9, "pass_truth": np.ones(n, bool)}
        f = Path(root) / f"s1_{p}.npz"
        np.savez(f, **rec)
        pins[p] = (sha(f.read_bytes()), f.stat().st_size, n, row0)
        for pop, idx in (("q3_undefined", iq), ("W_undefined", iw)):
            for i in idx:
                truth[pop].append({"row": row0 + int(i), "playlist": p, "pt": pt[i], "pz": pz[i],
                                   "intType": int(it[i]), "incomingE": float(enu[i]),
                                   "pdg": [int(x) for x in pdgs[i]], "E": [float(x) for x in Es[i]],
                                   "run": 110000 + int(i), "lep": rec["mc_primFSLepton"][i].tolist()})
        row0 += n
    row_pins = {}
    for pop, rows in truth.items():
        r = np.array([x["row"] for x in rows], "<i8")
        pp = np.column_stack([[x["pt"] for x in rows], [x["pz"] for x in rows]]).astype("<f4")
        row_pins[pop] = (len(rows), sha(r.tobytes()), sha(pp.tobytes()))
    return pins, row_pins, truth, row0


class Synthetic(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="imdt", dir=os.environ.get("TMPDIR"))).resolve()   # /var -> /private/var
        self.s1 = self.tmp / "s1"
        self.s1.mkdir()
        self.pins, self.row_pins, self.truth, n = make_dumps(self.s1)
        R.S1_PINS, R.ROW_PINS, R.N_MCGEN, R.S1_DIR = self.pins, self.row_pins, n, str(self.s1)
        self.msgs = []

    def tearDown(self):
        for k, v in ORIG.items():
            setattr(R, k, copy.deepcopy(v))
        shutil.rmtree(self.tmp)

    def run_reader(self, **kw):
        kw.setdefault("allow_atime", True)
        return R.run(str(self.s1), self.pins, self.row_pins, log=self.msgs.append, **kw)

    def refused(self, rc_want, text, **kw):
        rc, res = self.run_reader(**kw)
        self.assertEqual(rc, rc_want, self.msgs)
        self.assertIsNone(res)
        self.assertTrue(any(text in m for m in self.msgs), self.msgs)

    # --- the values
    def test_values_against_reference(self):
        rc, res = self.run_reader()
        self.assertEqual(rc, 0, self.msgs)
        for pop, rows in self.truth.items():
            d = res["populations"][pop]
            self.assertEqual(d["n"], len(rows))
            self.assertEqual(d["row"], [x["row"] for x in rows])
            self.assertEqual(d["playlist"], [x["playlist"] for x in rows])
            self.assertEqual(d["mc_intType"], [x["intType"] for x in rows])
            self.assertEqual(d["mc_incomingE"], [x["incomingE"] for x in rows])
            self.assertEqual(d["mc_run"], [x["run"] for x in rows])
            self.assertEqual(d["mc_primFSLepton"], [x["lep"] for x in rows])
            off = d["fs_offsets"]
            self.assertEqual([d["fs_pdg"][off[i]:off[i + 1]] for i in range(len(rows))], [x["pdg"] for x in rows])
            self.assertEqual([d["fs_E"][off[i]:off[i + 1]] for i in range(len(rows))], [x["E"] for x in rows])
        self.assertNotIn("g2_MC_q3", res["populations"]["q3_undefined"])
        self.assertNotIn("g2_MC_W", res["populations"]["W_undefined"])
        self.assertIn("g2_MC_W", res["populations"]["q3_undefined"])
        self.assertEqual(sum(res["intType_census_all_rows"].values()), R.N_MCGEN)
        self.assertEqual(res["intType_census_all_rows"]["7"], 24)
        for p in R.PLAYLISTS:
            self.assertEqual(res["inputs"][p]["atime_ns_before"], res["inputs"][p]["atime_ns_after"])
        self.assertEqual(res["nonfinite_output_values"], 0)
        json.dumps(res, allow_nan=False)

    def test_nonfinite_output_is_null_and_counted(self):
        f = self.s1 / "s1_1B.npz"
        z = dict(np.load(f)); z["mc_Q2"] = z["mc_Q2"].copy(); z["mc_Q2"][3] = np.inf
        np.savez(f, **z)
        self.pins["1B"] = (sha(f.read_bytes()), f.stat().st_size) + self.pins["1B"][2:]
        rc, res = self.run_reader()
        self.assertEqual(rc, 0, self.msgs)
        self.assertEqual(res["nonfinite_output_values"], 1)
        self.assertIsNone(res["populations"]["q3_undefined"]["mc_Q2"][2])   # 1A's two rows, then 1B row 3

    # --- the refusals
    def test_Q0_no_noatime(self):
        if getattr(os, "O_NOATIME", None) is not None:
            self.skipTest("this platform has O_NOATIME")
        self.refused(3, "Q0", allow_atime=False)

    def test_Q1_sha(self):
        self.pins["1C"] = ("0" * 64,) + self.pins["1C"][1:]
        self.refused(3, "Q1: ")

    def test_Q1_bytes(self):
        self.pins["1C"] = (self.pins["1C"][0], self.pins["1C"][1] + 1) + self.pins["1C"][2:]
        self.refused(3, "pinned")

    def test_Q1_symlink(self):
        f = self.s1 / "s1_1D.npz"
        real = self.tmp / "real_1D.npz"
        f.rename(real); f.symlink_to(real)
        self.refused(3, "a symlink in the path")

    def test_Q1_not_regular(self):
        f = self.s1 / "s1_1D.npz"
        f.unlink(); f.mkdir()
        self.refused(3, "not a regular file")

    def test_Q1_missing(self):
        (self.s1 / "s1_1P.npz").unlink()
        self.refused(3, "cannot lstat")

    def test_Q1_changed_while_read(self):
        real = R.load_member

        def touch(z, name):
            if name == "g2_MC_W":
                f = self.s1 / "s1_1E.npz"
                st = f.stat()
                os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))
            return real(z, name)
        R.load_member = touch
        try:
            self.refused(3, "changed while it was read")
        finally:
            R.load_member = real

    def test_atime_moved_is_exit_4(self):
        real = R.load_member

        def touch(z, name):
            if name == "fs_pz":
                f = self.s1 / "s1_1G.npz"
                st = f.stat()
                os.utime(f, ns=(st.st_atime_ns + 10 ** 9, st.st_mtime_ns))
            return real(z, name)
        R.load_member = touch
        try:
            self.refused(4, "atime or identity changed")
        finally:
            R.load_member = real

    def test_Q2_rows(self):
        self.pins["1F"] = self.pins["1F"][:2] + (self.pins["1F"][2] + 1, self.pins["1F"][3])
        self.refused(3, "Q2")

    def test_Q2_not_contiguous(self):
        self.pins["1F"] = self.pins["1F"][:3] + (self.pins["1F"][3] + 1,)
        self.refused(3, "Q2")

    def test_Q3_row_digest(self):
        n, _, pp = self.row_pins["q3_undefined"]
        self.row_pins["q3_undefined"] = (n, "f" * 64, pp)
        self.refused(3, "row indices do not reproduce")

    def test_Q3_ptpz_digest(self):
        n, rs, _ = self.row_pins["W_undefined"]
        self.row_pins["W_undefined"] = (n, rs, "e" * 64)
        self.refused(3, "(pT, p_par) do not reproduce")

    def test_Q3_count(self):
        n, rs, pp = self.row_pins["W_undefined"]
        self.row_pins["W_undefined"] = (n + 1, rs, pp)
        self.refused(3, "rows, not")

    def rewrite(self, p, fn):
        f = self.s1 / f"s1_{p}.npz"
        z = {k: np.array(v) for k, v in np.load(f).items()}
        fn(z)
        np.savez(f, **z)
        self.pins[p] = (sha(f.read_bytes()), f.stat().st_size) + self.pins[p][2:]

    def test_Q3_overlap(self):
        self.rewrite("1L", lambda z: z["g2_MC_W"].__setitem__(3, np.nan))
        self.refused(3, "both q3 and W non-finite")

    def test_Q3_nonfinite_pt(self):
        self.rewrite("1M", lambda z: z["g2_MC"].__setitem__(9, np.nan))
        self.refused(3, "g2_MC is not finite")

    def test_Q4_offsets_vs_nfspart(self):
        self.rewrite("1N", lambda z: z["mc_nFSPart"].__setitem__(3, 5))
        self.refused(3, "disagree with mc_nFSPart")

    def test_Q4_offsets_end(self):
        self.rewrite("1O", lambda z: z["fs_offsets"].__setitem__(-1, z["fs_offsets"][-1] + 1))
        self.refused(3, "fs_offsets inconsistent")

    def test_Q2_member_rows_vs_pin(self):
        self.rewrite("1C", lambda z: z.__setitem__("n_rows", np.int64(int(z["n_rows"]) + 1)))
        self.refused(3, "n_rows/mcgen_row0")

    def test_Q2_check_pins_alone(self):
        bad = dict(self.pins)
        bad["1F"] = bad["1F"][:3] + (bad["1F"][3] + 1,)
        with self.assertRaises(R.Refused):
            R.check_pins(bad)
        short = {k: v for k, v in self.pins.items() if k != "1P"}
        with self.assertRaises(R.Refused):
            R.check_pins(short)
        R.check_pins(self.pins)

    def test_open_flags(self):
        seen = []
        real = R.os.open

        def rec(path, flags, *a):
            seen.append(flags)
            return real(path, flags, *a)
        R.os.open = rec
        try:
            rc, _ = self.run_reader()
        finally:
            R.os.open = real
        self.assertEqual(rc, 0, self.msgs)
        self.assertEqual(len(seen), 12)
        want = os.O_RDONLY | os.O_NOFOLLOW | (getattr(os, "O_NOATIME", 0) or 0)
        self.assertTrue(all(f == want for f in seen), seen)

    def test_open_input_refuses_without_noatime(self):
        if getattr(os, "O_NOATIME", None) is not None:
            self.skipTest("this platform has O_NOATIME")
        with self.assertRaises(R.Refused):
            R.open_input(str(self.s1 / "s1_1A.npz"), False)

    def test_main_usage(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(R.main(["x"]), 2)

    # --- the verifier on an OUT built from a real run of the reader
    def make_out(self, mutate=None):
        rc, res = self.run_reader()
        self.assertEqual(rc, 0, self.msgs)
        if mutate:
            mutate(res)
        out = self.tmp / "out"
        if out.exists():
            shutil.rmtree(out)
        out.mkdir()
        (out / "s.out").write_text(json.dumps(res, sort_keys=True, separators=(",", ":")) + "\n")
        raw = (out / "s.out").read_bytes()
        (out / "s.err").write_text(f"1A done\njson bytes {len(raw)} sha256 {hashlib.sha256(raw).hexdigest()}\n" + R.DONE + "\n")
        (out / "s-rc.txt").write_text("0\n")
        (out / "script-sha256.txt").write_text(f"{V.READER_SHA}  imd_remote.py (sent as its verified snapshot)\n")
        return out

    def test_verify_ok_and_readout(self):
        out = self.make_out()
        res = V.verify(out)
        lines = V.readout(res)
        rule = [ln for ln in lines if ln.startswith("  IMD rule")]
        self.assertEqual(len(rule), 1)
        self.assertTrue(rule[0].startswith("  IMD rule (README 4): 24 of 24 rows"), rule)
        r1 = [ln for ln in lines if "R1 mc_intType" in ln]
        self.assertEqual(r1[0], "  R1 mc_intType {7: 24}")

    def test_imd_rule_parts(self):
        def flip(r):
            r["populations"]["q3_undefined"]["mc_incoming"][0] = -14
        res = V.verify(self.make_out(flip))
        rule = [ln for ln in V.readout(res) if ln.startswith("  IMD rule")]
        self.assertTrue(rule[0].startswith("  IMD rule (README 4): 23 of 24 rows"), rule)

        def energy(r):
            d = r["populations"]["q3_undefined"]
            d["fs_E"][d["fs_offsets"][1]] += 2.0                  # row 1's energy balance off by 2 MeV
        res = V.verify(self.make_out(energy))
        rule = [ln for ln in V.readout(res) if ln.startswith("  IMD rule")]
        self.assertTrue(rule[0].startswith("  IMD rule (README 4): 23 of 24 rows"), rule)

    def redigest(self, o, text):
        (o / "s.out").write_text(text)
        raw = text.encode()
        lines = (o / "s.err").read_text().splitlines()
        lines[-2] = f"json bytes {len(raw)} sha256 {hashlib.sha256(raw).hexdigest()}"
        (o / "s.err").write_text("\n".join(lines) + "\n")

    def test_imd_rule_null_energy_not_counted(self):
        def null(r):                          # row 2's mu energy null, its nu_e carrying the total: a sum that
            d = r["populations"]["q3_undefined"]  # skipped the null would still balance, so the rule must refuse it
            a = d["fs_offsets"][2]
            d["fs_E"][a + 1] += d["fs_E"][a]
            d["fs_E"][a] = None
        res = V.verify(self.make_out(null))
        lines = V.readout(res)
        rule = [ln for ln in lines if ln.startswith("  IMD rule")]
        self.assertTrue(rule[0].startswith("  IMD rule (README 4): 23 of 24 rows"), rule)
        self.assertIn("  R5 rows with a null FS energy or E_nu (not counted by the rule): 1", lines)

    def test_Q1_symlinked_parent(self):
        real = self.tmp / "real_s1"
        self.s1.rename(real)
        self.s1.symlink_to(real)
        self.refused(3, "a symlink in the path")

    def test_verify_refusals(self):
        cases = [
            ("V1", lambda o: (o / "s-rc.txt").write_text("1\n")),
            ("V1", lambda o: (o / "s.err").write_text("1A done\n")),
            ("V1", lambda o: (o / "s.err").write_text((o / "s.err").read_text().replace(R.DONE, "IMD-DONE q3=1327 W=1473"))),
            ("V2", lambda o: (o / "script-sha256.txt").write_text("abc  x\n")),
            ("V1", lambda o: (o / "s.out").write_text((o / "s.out").read_text().replace(
                '"mc_incoming":[14', '"mc_incoming":[12'))),
            ("V3", lambda o: self.redigest(o, (o / "s.out").read_text().replace(
                '"nonfinite_output_values":0', '"nonfinite_output_values":NaN'))),
            ("V3", lambda o: self.redigest(o, (o / "s.out").read_text() + "{}\n")),
        ]
        for tag, fn in cases:
            out = self.make_out()
            fn(out)
            with self.assertRaises(V.Bad) as cm:
                V.verify(out)
            self.assertIn(tag, str(cm.exception))
        muts = [
            ("V3", lambda r: r["controls"].__setitem__("Q3", "true")),
            ("V4", lambda r: r["inputs"]["1A"].__setitem__("atime_ns_after", r["inputs"]["1A"]["atime_ns_after"] + 1)),
            ("V4", lambda r: r["inputs"]["1B"].__setitem__("sha256", "0" * 64)),
            ("V5", lambda r: r["populations"]["q3_undefined"]["row"].__setitem__(0, 1)),
            ("V5", lambda r: r["populations"]["W_undefined"]["mc_intType"].pop()),
            ("V5", lambda r: r["intType_census_all_rows"].__setitem__("7", 0)),
        ]
        for tag, fn in muts:
            out = self.make_out(fn)
            with self.assertRaises(V.Bad) as cm:
                V.verify(out)
            self.assertIn(tag, str(cm.exception))


class Pins(unittest.TestCase):
    def git_show(self, path):
        return subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{path}"], capture_output=True, check=True).stdout

    def test_s1_pins_equal_the_receipt_and_sha_list(self):
        rc = json.loads(self.git_show(f"{MP2}/s1_receipt.json"))
        shas = dict(reversed(ln.split()) for ln in self.git_show(f"{MP2}/s1_npz_sha256.txt").decode().splitlines())
        self.assertEqual(sorted(ORIG["S1_PINS"]), sorted(rc["playlists"]))
        for p, (s, nbytes, nrows, row0) in ORIG["S1_PINS"].items():
            pl = rc["playlists"][p]
            self.assertEqual((s, nbytes, nrows, row0),
                             (shas[f"s1_{p}.npz"], pl["bytes"], pl["g2_in_kinematic_ps"], pl["mcgen_row0"]))
            self.assertEqual(pl["sha256"], s)
            self.assertEqual(pl["file"], f"{ORIG['S1_DIR']}/s1_{p}.npz")
        self.assertEqual(rc["controls"]["C1_admission"]["n_mcgen_rows"], ORIG["N_MCGEN"])

    def test_row_pins_equal_pins_txt(self):
        lines = (HERE / "pins.txt").read_text().splitlines()
        self.assertEqual(lines[0].split()[1], "0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6")
        self.assertEqual(int(lines[0].split()[3]), ORIG["N_MCGEN"])
        got = {}
        for ln in lines[1:]:
            name, n, rs, ps = ln.split()
            got[{"q3": "q3_undefined", "W": "W_undefined"}[name]] = (int(n), rs, ps)
        self.assertEqual(got, ORIG["ROW_PINS"])

    def test_reader_sha_pinned_in_verifier_and_connect(self):
        s = sha((HERE / "imd_remote.py").read_bytes())
        self.assertEqual(V.READER_SHA, s)
        c = [ln for ln in (HERE / "connect_imd.sh").read_text().splitlines() if ln.startswith("READER_SHA=")]
        self.assertEqual(c, [f"READER_SHA={s}"])

    def test_threshold_matches_record(self):
        t = (HERE.parent / "imd-threshold.txt").read_text()
        self.assertIn(f"E_nu = (m_mu^2 - m_e^2)/(2 m_e) = {V.E_TH / 1000:.4f} GeV", t)
        self.assertIn("m_mu = 105.6583755 MeV, m_e = 0.51099895 MeV", t)


if __name__ == "__main__":
    unittest.main()
