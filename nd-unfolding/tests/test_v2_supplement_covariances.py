"""v2_supplement_covariances.py on version 1's committed files: they pass, and each control stops a copy made to break it."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(ND))
import fd_deposit_candidate as fdc  # noqa: E402
import v2_supplement_covariances as sup  # noqa: E402

FD = ND.parent / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
PROFILE = ND / "profiles/v1.json"
NAMES = [f[0] for f in sup.FILES] + [sup.MANIFEST, sup.README]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class Supplement(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="v2-sup-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        shutil.copytree(FD / "with-vf/data-product", self.tmp / "dp")
        self.dp, self.profile, self.pkg = self.tmp / "dp/fd_data_product_vf.json", self.tmp / "profile.json", self.tmp / "pkg"
        shutil.copy(PROFILE, self.profile)
        self.pkg.mkdir()
        shutil.copy(FD / "with-vf/deposit-candidate/covariance.csv", self.pkg)

    def run_it(self, cmd="build", dp_sha=None, profile_sha=None):
        """-> exit code, what it said on stdout and stderr"""
        o, e = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
            rc = sup.main([cmd, "--product", str(self.dp), dp_sha or sha(self.dp), "--profile", str(self.profile), profile_sha or sha(self.profile),
                           "--package", str(self.pkg)])
        return rc, o.getvalue(), e.getvalue()

    def stops(self, control, words, cmd="build", **k):
        rc, _, err = self.run_it(cmd, **k)
        self.assertEqual(rc, 1)
        self.assertRegex(err, rf"^\[STOP\] {control}: .*{words}")
        if cmd == "build":
            self.assertEqual([p.name for p in self.pkg.iterdir() if p.name in NAMES[:3]], [])

    def edit(self, change, csvs=()):
        """Change the data product, and write the CSVs of ``csvs`` anew with their digests, so that only the control meant can stop it."""
        d = json.loads(self.dp.read_text())
        change(d)
        for key in csvs:
            p = self.dp.parent / f"{self.dp.stem}_{key}.csv"
            p.write_text(fdc.matrix_csv(np.array(d["matrices"][key], float)))
            d["files_sha256"][p.name] = sha(p)
        self.dp.write_text(json.dumps(d))

    def test_version_1s_files_pass_and_the_files_are_byte_copies(self):
        rc, out, _ = self.run_it()
        self.assertEqual(rc, 0)
        for name, key, _ in sup.FILES:
            self.assertEqual((self.pkg / name).read_bytes(), (self.dp.parent / f"{self.dp.stem}_{key}.csv").read_bytes())
        self.assertEqual(self.run_it("check")[0], 0)
        man = json.loads((self.pkg / sup.MANIFEST).read_text())
        self.assertEqual([f["name"] for f in man["files"] if f["reported"]], ["covariance-reported.csv"])
        self.assertEqual(man["charged_pion_mass_mev"], 135)
        for f in man["files"]:
            self.assertRegex(f["label"], r"^PRELIMINARY: .*; charged-pion mass 135 MeV$")
        for words in ("V_F", "DeltaC_e"):                       # names of our records, not the note's
            self.assertNotIn(words, (self.pkg / sup.README).read_text().replace(self.dp.name, ""))
            self.assertFalse([f for f in man["files"] if words in f["label"]])
        self.assertNotRegex(out, r"e-[78]\d")                    # no covariance value on the screen

    def test_the_mass_follows_from_the_profile(self):
        p = json.loads(self.profile.read_text())
        self.profile.write_text(json.dumps({**p, "name": "v2"}))
        self.assertEqual(self.run_it()[0], 0)
        self.assertEqual(json.loads((self.pkg / sup.MANIFEST).read_text())["charged_pion_mass_mev"], 139.57)
        self.assertIn("mass of 139.57 MeV", (self.pkg / sup.README).read_text())

    def test_a_profile_of_another_product_or_name_stops(self):
        text = self.profile.read_text()
        for key in sup.MADE_FROM:
            self.profile.write_text(text.replace(json.loads(self.dp.read_text())["inputs_sha256"][key], "0" * 64))
            self.stops("S0", "the profile is v1 or v2")
        self.profile.write_text(json.dumps({**json.loads(text), "name": "v3"}))
        self.stops("S0", "the profile is v1 or v2")
        self.profile.write_text(text)
        self.edit(lambda d: d["inputs_sha256"].pop("block_npz"))
        self.stops("S0", "the profile is v1 or v2")

    def test_the_outdated_total_is_never_the_reported_one(self):
        """The product before the added fluctuation term, as it is; then this product with that term taken out in three ways."""
        old = self.dp
        self.dp = FD / "with-cpl/data-product/fd_data_product_cpl.json"
        shutil.copy(FD / "with-cpl/deposit-candidate/covariance.csv", self.pkg)
        self.stops("S1", "with the added fluctuation term")
        self.dp = Path(shutil.copytree(self.dp.parent, self.tmp / "cpl")) / self.dp.name
        self.edit(lambda d: d.update(schema=sup.PRODUCT_SCHEMA))
        self.stops("S1", "with the added fluctuation term")
        self.dp = old
        shutil.copy(FD / "with-vf/deposit-candidate/covariance.csv", self.pkg)

        def without_term(d):
            m = {k: np.array(v, float) for k, v in d["matrices"].items()}
            for k in (sup.REPORTED, sup.WITHOUT):
                d["matrices"][k] = (m[k] - m["DeltaC_e"]).tolist()
        self.edit(without_term, (sup.REPORTED, sup.WITHOUT))     # the outdated total under the new name
        self.stops("S1", "reported = C_e")

        def zero_term(d):
            d["matrices"]["C_e_infl"], d["matrices"]["DeltaC_e"] = d["matrices"]["C_e"], np.zeros((16, 16)).tolist()
        self.edit(zero_term)                                     # and with a term of zero, so that the sums hold
        self.stops("S1", "isn't zero for any cell")

    def test_a_term_that_isnt_the_difference_or_a_bad_matrix_stops(self):
        text = self.dp.read_text()

        def put(key, value):
            def change(d):
                d["matrices"][key][2][3] = value(d["matrices"][key][2][3])
            return change
        for key, value, words in (("DeltaC_e", lambda x: x * 1.001, "DeltaC_e = "), ("C_resp", lambda x: float("nan"), "16 x 16 and finite")):
            self.edit(put(key, value))
            self.stops("S1", words)
            self.dp.write_text(text)
        self.edit(lambda d: d["matrices"].update({sup.BLOCK: [r[:15] for r in d["matrices"][sup.BLOCK][:15]]}))
        self.stops("S1", "16 x 16 and finite")

    def test_reported_isnt_without_plus_block(self):
        text = self.dp.read_text()
        for size, ok in ((0.5e-15, True), (3e-15, False)):       # either side of the limit, far below S1's
            def change(d):
                d["matrices"][sup.WITHOUT][0][0] -= size * d["matrices"][sup.REPORTED][0][0]
            self.edit(change, (sup.WITHOUT,))
            if ok:
                self.assertEqual(self.run_it()[0], 0)
                for n in NAMES:
                    (self.pkg / n).unlink()
            else:
                self.stops("S3", "reported = without")
            self.dp.write_text(text)

    def test_other_bytes_stop(self):
        self.stops("S0", "the data product is the pinned file", dp_sha="0" * 64)
        self.stops("S0", "the profile is the pinned file", profile_sha="0" * 64)
        p = self.dp.parent / f"{self.dp.stem}_{sup.BLOCK}.csv"
        raw = p.read_bytes()
        p.write_bytes(raw + b"\n")
        self.stops("S0", "the one that the data product records")
        p.write_bytes(raw)
        rows = raw.decode().splitlines()
        first = rows[1].split(",")
        rows[1] = ",".join([first[0], repr(float(first[1]) * (1 + 1e-15)), *first[2:]])
        p.write_text("\n".join(rows) + "\n")                     # another value in the CSV, at its recorded digest
        self.edit(lambda d: d["files_sha256"].update({p.name: sha(p)}))
        self.stops("S2", "bit for bit")

    def test_another_covariance_in_the_package_or_a_file_there_already_stops(self):
        cov = self.pkg / "covariance.csv"
        raw = cov.read_bytes()
        shutil.copy(FD / "with-cpl/deposit-candidate/covariance.csv", cov)
        self.stops("S4", "covariance.csv")
        cov.write_bytes(raw)
        (self.pkg / sup.README).write_text("an old text")
        self.stops("S5", "none of the files is there yet")
        self.assertEqual((self.pkg / sup.README).read_text(), "an old text")

    def test_check_sees_a_change_in_each_file(self):
        self.assertEqual(self.run_it()[0], 0)
        for n in NAMES:
            raw = (self.pkg / n).read_bytes()
            (self.pkg / n).write_bytes(raw.replace(b"R00", b"R01", 1) if b"R00" in raw else raw + b" ")
            self.stops("S5", "is what build writes", "check")
            (self.pkg / n).unlink()
            self.stops("S5", "is what build writes", "check")
            (self.pkg / n).write_bytes(raw)
        self.assertEqual(self.run_it("check")[0], 0)


if __name__ == "__main__":
    unittest.main()
