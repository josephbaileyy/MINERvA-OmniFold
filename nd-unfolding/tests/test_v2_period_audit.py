"""v2_period_audit.py on the made-up audit inputs of version 1's own tests (test_fd_ct_5b_audit.ATree). No real value is read."""
import contextlib
import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import test_fd_ct_5b_audit as old  # noqa: E402
import v2_period_audit as pa  # noqa: E402
import v2_run_periods as built  # noqa: E402

digest, cp, au, sa = old.digest, old.cp, old.au, old.sa
NPZ, BKG, SOURCE = (old.TR.fake(k) for k in ("npz139", "bkg139", "source"))


def rewrite(p: Path, **over) -> None:
    a = dict(np.load(p, allow_pickle=False))
    a.update(over)
    np.savez(p, **a)


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """One tree: version 1's audit of it, then the same numbers in version 2's files."""
        cls.top = Path(tempfile.mkdtemp(prefix="v2-audit-"))
        cls.addClassCleanup(shutil.rmtree, cls.top, True)
        (cls.top / "tree/out").mkdir(parents=True)
        cls.a = a = old.ATree(cls.top / "tree")
        assert a.run() == 0, a.stderr
        cls.v1 = a.readout()
        central, s1 = a.root / "s1" / "data_b-_j-.npz", a.t.s1
        m = json.loads(str(np.load(central)["meta"]))
        rewrite(central, meta=json.dumps({**m, "input_npz_sha256": NPZ, "bkg_dump_sha256": BKG}))
        rewrite(s1, meta=json.dumps({**json.loads(str(np.load(s1)["meta"])), "definition": "139",
                                     "converted_from": {"schema": "v2-s1-assembly/1", "npz_sha256": SOURCE}}))
        cls.unf = {P: {str(b): cp.unf_path(a.pt.B, P, b) for b in (None, *cp.BOOT[P])} for P in cp.PER}
        for P in cp.PER:                                            # version 1's fixture names no producer file but s5p_numerics.py
            for b in map(str, cp.BOOT[P]):
                m = json.loads(str(np.load(cls.unf[P][b])["meta"]))
                rewrite(cls.unf[P][b], meta=json.dumps({**m, "code_sha256": {**m["code_sha256"], **pa.REPLICA_CODE}}))
        cls.truth = {P: a.pt.B / "truth" / f"truth_{P}.npz" for P in cp.PER}

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="case-", dir=self.top))
        a = self.a
        self.ro = json.loads(a.readout_5b.read_text())
        self.rows = [[p.name, str(p.relative_to(a.pt.B)), digest(p)] for P in cp.PER for p in self.unf[P].values()]
        self.ro.update(definition="139")
        self.ro["inputs_sha256"] = {
            "s1_npz": digest(a.t.s1), "source_assembly": SOURCE, "cresp": digest(a.t.cresp), "readout_5a": digest(a.readout_5a),
            "definition": sa.DEFINITION_SHA256, "unfolds": {P: {b: digest(p) for b, p in self.unf[P].items()} for P in cp.PER},
            "input_npz": {P: digest(a.pt.dumps[P][0]) for P in cp.PER}, "truths": {P: digest(p) for P, p in self.truth.items()}}
        pj = {"playlist_npz": a.root / "s1" / "playlist_term.npz", "playlist_json": a.root / "s1" / "playlist_term.json", "analysis_2d": a.analysis}
        self.fixed = {"h2_definition": sa.DEFINITION_SHA256, **{k: digest(p) for k, p in pj.items()}}
        self.files = {"h2_definition": old.TP.DEFINITION, "assembly": a.t.s1, "cresp": a.t.cresp, "cmodel_json": a.cmodel,
                      "readout_5a": a.readout_5a, "central": a.root / "s1" / "data_b-_j-.npz", **pj}
        self.over, self.moved = {}, {}
        self.roots = dict.fromkeys(pa.PARTS, str(a.pt.B))
        # the 2D unfolds under another folder than the recorded one
        self.here = self.dir / "2d-here"
        shutil.copytree(a.root / "2d", self.here)
        self.where = {"recorded": str(a.root / "2d"), "here": str(self.here)}

    def inputs(self):
        mf = {k: self.dir / f"manifest-{k}.tsv" for k in pa.PARTS}
        for k, p in mf.items():
            rows = [r for r in self.rows if self.moved.get(r[0], "centrals" if "_b-_" in r[0] else "replicas") == k]
            p.write_text("# ensemble-class-manifest/2\nmember\tproduct\tproduct_sha256\n" + "".join("\t".join(r) + "\n" for r in rows))
        self.ro["inputs_sha256"].setdefault("manifest", {k: digest(p) for k, p in mf.items()})
        rp = self.dir / "5b.json"
        rp.write_text(json.dumps(self.ro))
        files = {**self.files, "readout_5b": rp}
        return {"schema": pa.SCHEMA, "definition": "139", "source_assembly_sha256": SOURCE,
                "central_made_from": {"input_npz_sha256": NPZ, "bkg_dump_sha256": BKG},
                "unfolds_2d": self.where,
                "manifests": {k: {"path": str(p), "sha256": digest(p), "root": self.roots[k]} for k, p in mf.items()},
                "truths": {P: {"path": str(p), "sha256": digest(p)} for P, p in self.truth.items()},
                **{k: {"path": str(p), "sha256": digest(p)} for k, p in files.items()}, **self.over}

    def run_it(self, extra=()):
        ip, self.out = self.dir / "INPUTS.json", self.dir / "audit.json"
        ip.write_text(json.dumps(self.inputs()))
        pl = {k: self.fixed[k] for k in ("playlist_npz", "playlist_json")}
        with contextlib.ExitStack() as st:
            for p in (mock.patch.dict(pa.FIXED, self.fixed), mock.patch.dict(pa.ct.PINS, pl),
                      mock.patch.object(au, "ANALYSIS_2D_SHA256", self.fixed["analysis_2d"]),
                      mock.patch.object(pa, "load_2d", self.stored), *extra):
                st.enter_context(p)
            return pa.run(ip, digest(ip), self.out)

    def stored(self, p, cells):
        self.assertTrue(p.is_relative_to(self.here), p)
        return {k: v.copy() for k, v in self.a.store[str(self.a.root / "2d" / p.relative_to(self.here))].items()}

    def refuses(self, text):
        with self.assertRaises(SystemExit) as c:
            self.run_it()
        self.assertIn(text, str(c.exception))
        self.assertFalse(self.out.exists())
        self.assertEqual(list(self.dir.glob(".v2-audit-*")), [])

    def changed(self, P, b, **over):
        """The unfold P b with other content, listed with its new digest in the manifest and the readout."""
        src, name = self.unf[P][b], self.unf[P][b].name
        new = self.dir / name
        shutil.copy(src, new)
        rewrite(new, **over)
        for r in self.rows:
            if r[0] == name:
                r[1:] = [str(new), digest(new)]
        self.ro["inputs_sha256"]["unfolds"][P][b] = digest(new)
        self.ro["inputs_sha256"].pop("manifest", None)
        return self

    # ------------------------------------------------------------
    def close(self, a, b, at=""):
        if isinstance(a, dict):
            self.assertEqual(set(a), set(b), at)
            for k in a:
                self.close(a[k], b[k], f"{at}/{k}")
        elif isinstance(a, list):
            self.assertEqual(len(a), len(b), at)
            for i, (x, y) in enumerate(zip(a, b)):
                self.close(x, y, f"{at}/{i}")
        elif isinstance(a, float):
            self.assertAlmostEqual(a, b, delta=1e-7 * max(abs(a), abs(b)) + 1e-12, msg=at)
        else:
            self.assertEqual(a, b, at)

    def test_the_audit_is_version_1s_on_the_same_numbers(self):
        before = (dict(pa.ct.PINS), sa.INPUT_NPZ_SHA256, au.READOUT_5B_SHA256, cp.READOUT_5A_SHA256, au.load_5b)
        r = self.run_it()
        self.assertEqual((dict(pa.ct.PINS), sa.INPUT_NPZ_SHA256, au.READOUT_5B_SHA256, cp.READOUT_5A_SHA256, au.load_5b), before)
        new = json.loads(self.out.read_text())
        self.assertEqual((r["sha256"], r["stop"]), (digest(self.out), self.v1["stop_condition"]["stop"]))
        same = set(self.v1) - {"argv", "inputs_sha256", "code_sha256"}
        self.assertEqual(set(new) - {"inputs_sha256", "code_sha256"}, same | {"status", "definition"})
        for k in same:
            self.close(self.v1[k], new[k], k)
        self.assertEqual((new["status"], new["definition"]), ("PRELIMINARY", "139"))
        self.assertEqual(new["inputs_sha256"]["readout_5b"], digest(self.dir / "5b.json"))
        self.assertIn("v2_period_audit.py", new["code_sha256"])

    def test_a_planted_change_in_the_readout_is_found(self):
        plants = {"C_PL,5D rebuilt": lambda r: r["C_PL5D"]["C_PL5D_rel"][3].__setitem__(5, r["C_PL5D"]["C_PL5D_rel"][3][5] * (1 + 1e-6)),
                  "noise floor": lambda r: r["C_PL5D"]["noise_floor_sigma_rel"].__setitem__(2, r["C_PL5D"]["noise_floor_sigma_rel"][2] * (1 + 1e-9)),
                  "sigma_M": lambda r: r["sigma_rel_M"].__setitem__(1, r["sigma_rel_M"][1] * (1 + 1e-9)),
                  "exposure shares": lambda r: r["constants"]["exposure_share"].__setitem__("PB", r["constants"]["exposure_share"]["PB"] + 1e-9),
                  "each offset": lambda r: r["g_vs_5A"]["periods"]["PC"]["g_5b"].__setitem__(7, r["g_vs_5A"]["periods"]["PC"]["g_5b"][7] + 1e-9),
                  "its noise sigma": lambda r: r["g_vs_5A"]["periods"]["PA"]["g_5b_noise_sigma"].__setitem__(
                      0, r["g_vs_5A"]["periods"]["PA"]["g_5b_noise_sigma"][0] * (1 + 1e-9))}
        clean = copy.deepcopy(self.ro)
        for text, edit in plants.items():
            with self.subTest(text):
                self.ro = copy.deepcopy(clean)
                edit(self.ro)
                self.refuses(text)

    def test_a_changed_unfold_is_found_though_every_digest_agrees(self):
        x = np.load(self.unf["PB"]["None"])["xsec_flat"]
        self.changed("PB", "None", xsec_flat=x * 1.001).refuses("C_PL,5D rebuilt")

    def test_a_readout_of_other_inputs_is_refused(self):
        clean = copy.deepcopy(self.ro)
        for k in ("s1_npz", "source_assembly", "cresp", "readout_5a", "definition"):
            with self.subTest(k):
                self.ro = copy.deepcopy(clean)
                self.ro["inputs_sha256"][k] = old.TR.fake("x")
                self.refuses("the 5B readout is fd-ct-5b-periods/1")
        for k in pa.PARTS:
            with self.subTest(k):
                self.ro = copy.deepcopy(clean)
                now = {p: v["sha256"] for p, v in self.inputs()["manifests"].items()}
                self.ro["inputs_sha256"]["manifest"] = {**now, k: old.TR.fake("x")}
                self.refuses("the 5B readout is fd-ct-5b-periods/1")

    def test_a_member_from_the_other_parts_manifest_is_refused(self):
        for name, to in ((self.unf["PB"]["None"].name, "replicas"), (self.unf["PA"][str(cp.BOOT["PA"][2])].name, "centrals")):
            with self.subTest(to):
                self.moved = {name: to}
                self.ro["inputs_sha256"].pop("manifest", None)
                self.refuses("hold the 33 period unfolds")

    def test_a_replica_without_the_completeness_fix_is_refused(self):
        """Every digest agrees: only the producer files that the product itself names tell the superseded replica."""
        clean, rows = copy.deepcopy(self.ro), copy.deepcopy(self.rows)
        b = str(cp.BOOT["PB"][3])
        m = json.loads(str(np.load(self.unf["PB"][b])["meta"]))
        code = m["code_sha256"]
        for what, c in {**{k: {**code, k: old.TR.fake("old")} for k in pa.REPLICA_CODE},
                        "not named": {k: v for k, v in code.items() if k != "s5c_unfold.py"}}.items():
            with self.subTest(what):
                self.ro, self.rows = copy.deepcopy(clean), copy.deepcopy(rows)
                self.changed("PB", b, meta=json.dumps({**m, "code_sha256": c})).refuses("without the fix of KNOWN_ISSUES 113")

    def test_malformed_manifests_are_refused(self):
        good = self.inputs()["manifests"]
        for name, bad in {"one part": {"centrals": good["centrals"]}, "no root": {**good, "replicas": {k: good["replicas"][k] for k in ("path", "sha256")}}}.items():
            with self.subTest(name):
                self.over = {"manifests": bad}
                self.refuses("manifests is not the centrals' and the replicas'")

    def test_a_missing_an_extra_or_another_unfold_is_refused(self):
        rows = copy.deepcopy(self.rows)
        for name, r in {"missing": rows[:-1], "extra": rows + [["x", "unf/PA/x.npz", old.TR.fake("x")]],
                        "extra, with a listed digest": rows + [["x", "unf/PA/x.npz", rows[0][2]]],
                        "another digest": rows[:-1] + [[*rows[-1][:2], old.TR.fake("x")]]}.items():
            with self.subTest(name):
                self.rows = r
                self.ro["inputs_sha256"].pop("manifest", None)
                self.refuses("hold the 33 period unfolds")

    def test_bytes_that_are_not_the_manifests_are_refused(self):
        bad = self.dir / "bad"
        shutil.copytree(self.a.pt.B, bad)
        self.roots["replicas"] = str(bad)
        p = bad / self.rows[4][1]
        p.write_bytes(p.read_bytes() + b"x")
        self.refuses(f"{self.rows[4][0]}: ")

    def test_an_unfold_with_another_seed_or_input_is_refused(self):
        m = json.loads(str(np.load(self.unf["PC"][str(cp.BOOT["PC"][0])])["meta"]))
        b = str(cp.BOOT["PC"][0])
        self.changed("PC", b, meta=json.dumps({**m, "bootstrap_seed": 999})).refuses("not the declared unfold")
        self.changed("PC", b, meta=json.dumps({**m, "bkg_dump_sha256": old.TR.fake("x")})).refuses("one input and one background file")
        other = json.loads(str(np.load(self.unf["PB"]["None"])["meta"]))
        self.changed("PC", b, meta=json.dumps({**m, **{k: other[k] for k in ("input_npz_sha256", "bkg_dump_sha256")}})).refuses(
            "one input and one background file")

    def test_a_truth_from_another_period_is_refused(self):
        self.over = {"truths": {P: {"path": str(self.truth[Q]), "sha256": digest(self.truth[Q])} for P, Q in
                                (("PA", "PB"), ("PB", "PA"), ("PC", "PC"))}}
        self.ro["inputs_sha256"]["truths"] = {P: v["sha256"] for P, v in self.over["truths"].items()}
        self.refuses("PA's MC truth is not the readout's")

    def test_another_2d_file_is_refused(self):
        for k in pa.FIXED:
            with self.subTest(k):
                want = self.fixed[k]
                self.fixed[k] = old.TR.fake("x")
                self.refuses(f"not version 1's file: ['{k}']")
                self.fixed[k] = want

    def test_the_fixed_2d_files_are_version_1s(self):
        self.assertEqual({k: v[:8] for k, v in pa.FIXED.items()}, {"h2_definition": "b6790761", "playlist_npz": "c1723cb5",
                                                                    "playlist_json": "5b023478", "analysis_2d": "05edff61"})

    def test_the_parts_are_the_blocks_and_the_fixed_files_are_pinned(self):
        self.assertEqual(set(pa.PARTS), set(built.PARTS))
        self.assertLessEqual(set(pa.REPLICA_CODE), set(built.PRODUCT_CODE))
        self.assertEqual({k: v[:8] for k, v in pa.REPLICA_CODE.items()},
                         {"s5n_pseudo.py": "c25b7534", "s5c_pseudo.py": "b2b6de98", "s5c_unfold.py": "1e25d57b"})

    def test_an_assembly_from_another_source_is_refused(self):
        self.over = {"source_assembly_sha256": old.TR.fake("x")}
        self.refuses("converted from source_assembly_sha256")

    def test_a_central_made_from_other_files_is_refused(self):
        self.over = {"central_made_from": {"input_npz_sha256": old.TR.fake("x"), "bkg_dump_sha256": BKG}}
        self.refuses("input digests")
        self.over = {"central_made_from": {"input_npz_sha256": sa.INPUT_NPZ_SHA256, "bkg_dump_sha256": BKG}}
        self.refuses("names version 1's input")

    def test_another_schema_definition_or_key_is_refused(self):
        for over in ({"schema": "x"}, {"definition": "135"}, {"extra": 1}):
            with self.subTest(over):
                self.over = over
                self.refuses("other keys, another schema or another definition")

    def test_a_2d_unfold_with_other_bytes_is_refused(self):
        p = next(self.here.rglob("*.root"))
        p.write_bytes(p.read_bytes() + b"x")
        self.refuses("not at its analysis.json digest")

    def test_folders_that_are_not_absolute_are_refused(self):
        self.where = {**self.where, "here": "2d"}
        self.refuses("not two absolute folders")

    def test_the_2d_reader_by_the_formula(self):
        import uproot
        pt, pz = np.array(pa.ct.PT_2D, float), np.array(pa.ct.PZ_2D, float)
        rng, shape = np.random.default_rng(4), (len(pt) - 1, len(pz) - 1)
        x, T, c = (rng.uniform(0.1, 1, shape) for _ in range(3))
        c[2, 3], phi = 0.0, rng.uniform(1, 2, shape[0])
        phi[5] = 0.0
        p, cells = self.dir / "one.root", np.array([0, 17, 2 * shape[1] + 3, 5 * shape[1] + 1, x.size - 1])

        def write(edges):
            with uproot.recreate(p) as f:
                for k, v in (("hXSec2D", x), ("hTruth2D", T), ("hOFCompleteness2D", c)):
                    f[k] = (v, *edges)
                f["hFlux_pt"] = (phi, pt)
        write((pt, pz))
        with mock.patch.object(pa, "parameter", lambda f, n: {"dataPOT": 1.1e21, "nNucleons": 3.2e30}[n]):
            got = pa.load_2d(p, cells)
            for i, cell in enumerate(cells):
                a, b = divmod(int(cell), shape[1])
                want = 0.0 if c[a, b] == 0 or phi[a] == 0 else (
                    T[a, b] / (c[a, b] * phi[a] * 3.2e30 * 1.1e21 * (pt[a + 1] - pt[a]) * (pz[b + 1] - pz[b])) * 1e4)
                self.assertEqual(got["x"][i], x[a, b])
                self.assertAlmostEqual(got["t"][i], want, delta=1e-13 * want)
            write((pt, pz * 1.001))
            with self.assertRaises(SystemExit) as e:
                pa.load_2d(p, cells)
            self.assertIn("axes differ", str(e.exception))

    def test_an_existing_output_is_kept(self):
        self.out = self.dir / "audit.json"
        self.out.write_text("mine")
        with self.assertRaises(SystemExit):
            self.run_it()
        self.assertEqual(self.out.read_text(), "mine")


if __name__ == "__main__":
    unittest.main()
