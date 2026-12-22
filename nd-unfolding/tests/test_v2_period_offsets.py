"""v2_period_offsets.py on the made-up inputs of version 1's own reader tests (test_fd_ct_readers.Tree). No real value is read."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import test_fd_ct_readers as old  # noqa: E402
import v2_period_offsets as po  # noqa: E402

NPZ, BKG, SOURCE = old.fake("npz139"), old.fake("bkg139"), old.fake("source")


class Offsets(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)

    def make(self, central=(NPZ, BKG), meta=None, prior=None, **kw):
        t = self.t = old.Tree(self.dir / "tree").write_common()
        a = dict(np.load(t.s1))
        a["meta"] = json.dumps({"schema": "s1-assembly/1", "definition": "139",
                                "converted_from": {"schema": "v2-s1-assembly/1", "npz_sha256": SOURCE}, **(meta or {})})
        np.savez(t.s1, **a)
        t.write_period(central_meta_extra={"input_npz_sha256": central[0], "bkg_dump_sha256": central[1]}, **kw)
        p = t.root / "mnvtune_v1_xsec5d.npz"
        z = dict(np.load(p))
        z["meta_json"] = json.dumps({"schema": "s5p-mc-truth-pred/1", "npz_sha256": NPZ,
                                     "code_sha256": old.digest(old.ND / "s5p_mc_truth_pred.py"), **(prior or {})})
        np.savez(p, **z)
        files = {"h2_definition": old.DEFINITION, "assembly": t.s1, "cresp": t.cresp, "central": t.root / "data_b-_j-.npz",
                 "prior": p, "playlist_npz": t.root / "playlist_term.npz", "playlist_json": t.root / "playlist_term.json"}
        self.d = {"schema": po.SCHEMA, "definition": "139", "source_assembly_sha256": SOURCE,
                  "central_made_from": {"input_npz_sha256": NPZ, "bkg_dump_sha256": BKG},
                  **{k: {"path": str(v), "sha256": old.digest(v)} for k, v in files.items()}}
        return self

    def run_it(self, own_offsets=False):
        ip = self.dir / "INPUTS.json"
        ip.write_text(json.dumps(self.d))
        self.out = self.dir / "5a.json"
        lists = {k: self.d[k]["sha256"] for k in po.PLAYLIST}
        with mock.patch.dict(po.PLAYLIST, {} if own_offsets else lists), \
                mock.patch.dict(po.ct.PINS, {} if own_offsets else lists):
            return po.run(ip, old.digest(ip), self.out)

    def refuses(self, text, **kw):
        with self.assertRaises(SystemExit) as c:
            self.run_it(**kw)
        self.assertIn(text, str(c.exception))
        self.assertEqual([p for p in self.dir.iterdir() if p.name not in ("tree", "INPUTS.json")], [], "a refused run left a file")

    def test_the_readout_is_version_1s_readers_with_what_was_run(self):
        pins, inputs = dict(po.ct.PINS), po.sa.INPUT_NPZ_SHA256
        self.make()
        r = self.run_it()
        self.assertEqual(r["sha256"], old.digest(self.out))
        self.assertEqual((po.ct.PINS, po.sa.INPUT_NPZ_SHA256), (pins, inputs), "the reader's pins were not put back")
        new = json.loads(self.out.read_text())
        # the reader itself, on the same numbers with version 1's digests in the central's meta
        t = old.Tree(self.dir / "v1").write_common().write_period()
        argv = list(t.argv_period)
        with mock.patch.dict(po.ct.PINS, t.pins), mock.patch("builtins.print"):
            self.assertEqual(po.ct.main(argv), 0)
        v1 = json.loads((t.out / "period.json").read_text())
        for k in ("schema", "variants", "constants", "cells", "controls_passed", "assertions_passed"):
            self.assertEqual(new[k], v1[k], k)
        self.assertEqual({k: v for k, v in new["labels"].items() if k != "offsets_from"}, v1["labels"])
        for word in ("purity-subtracted", "c1723cb5", "dbb067aa", "5A and 5B"):
            self.assertIn(word, new["labels"]["offsets_from"])
        self.assertEqual((new["status"], new["definition"]), ("PRELIMINARY", "139"))
        self.assertNotIn("argv", new)
        for k in ("central", "prior", "cresp", "playlist_npz", "playlist_json"):
            self.assertEqual(new["inputs_sha256"][k], self.d[k]["sha256"])
        self.assertEqual(new["inputs_sha256"]["s1_npz"], self.d["assembly"]["sha256"])
        self.assertEqual(new["inputs_sha256"]["prior_made_from"], {"input_npz_sha256": NPZ, "is_the_centrals": True})

    def test_a_prior_from_another_input_is_named(self):
        self.make(prior={"npz_sha256": old.fake("other")}).run_it()
        self.assertEqual(json.loads(self.out.read_text())["inputs_sha256"]["prior_made_from"],
                         {"input_npz_sha256": old.fake("other"), "is_the_centrals": False})

    def test_nothing_is_printed(self):
        self.make()
        with mock.patch("sys.stdout") as so, mock.patch("sys.stderr") as se:
            self.run_it()
        self.assertEqual((so.write.call_count, se.write.call_count), (0, 0))

    def test_other_2d_offsets_are_refused(self):
        self.make().refuses("offsets are not version 1's", own_offsets=True)

    def test_version_1s_offsets_are_the_ones_named(self):
        self.assertEqual({k: v[:8] for k, v in po.PLAYLIST.items()}, {"playlist_npz": "c1723cb5", "playlist_json": "5b023478"})

    def test_a_central_made_from_other_files_is_refused(self):
        for bad in ((old.fake("x"), BKG), (NPZ, old.fake("x"))):
            with self.subTest(bad):
                self.make(central=bad).refuses("input digests")

    def test_version_1s_input_is_refused(self):
        self.make(central=(po.sa.INPUT_NPZ_SHA256, po.sa.BKG_SHA256))
        self.d["central_made_from"] = {"input_npz_sha256": po.sa.INPUT_NPZ_SHA256, "bkg_dump_sha256": po.sa.BKG_SHA256}
        self.refuses("names version 1's input")

    def test_a_central_that_is_not_the_assemblys_is_refused(self):
        self.make(central_scale=1.001).refuses("cell integrals are S1's f")

    def test_an_assembly_that_is_not_version_2s_at_139_is_refused(self):
        for bad in ({"definition": "135"}, {"converted_from": None},
                    {"converted_from": {"schema": "v2-s1-assembly/1", "npz_sha256": old.fake("x")}}):
            with self.subTest(bad):
                self.make(meta=bad).refuses("converted from source_assembly_sha256")

    def test_a_prior_not_made_by_the_tool_is_refused(self):
        self.make(prior={"code_sha256": old.fake("x")}).refuses("this checkout's s5p_mc_truth_pred.py")
        self.make(prior={"npz_sha256": None}).refuses("its input's digest")

    def test_changed_bytes_are_refused(self):
        for k in po.FILES:
            with self.subTest(k):
                self.make()
                self.d[k]["sha256"] = old.fake("x")
                self.refuses("sha256" if k != "h2_definition" else "not the definition")

    def test_another_definition_or_an_unknown_key_is_refused(self):
        self.make()
        self.d["definition"] = "135"
        self.refuses("definition '135'")
        self.make()
        self.d["extra"] = 1
        self.refuses("the inputs file")

    def test_an_existing_output_is_kept(self):
        self.make()
        (self.dir / "5a.json").write_text("mine")
        with self.assertRaises(SystemExit):
            self.run_it()
        self.assertEqual((self.dir / "5a.json").read_text(), "mine")


if __name__ == "__main__":
    unittest.main()
