"""Tests of the final same-code pilot's member table (local; no NERSC). Run: python3 -B test_final_tables.py [-v]

- make_final_tables.py --check: the committed table is what the generator makes from the pilot's table now;
- run_pilot.load_tables (the pilot's loader) takes it with repilot-table.json for the five attempts, and refuses it with
  every attempt in one wave (the lane cap) or for another roster;
- every attempt carries --class before its first "--", with its class (one class per validation);
- m7b is m7 apart from the attempt name, note, wave and class; m7g differs from m7 exactly in the data-mode tokens,
  the ratio, the product, the record and STOP names and the reference, each value from its committed source;
- pilot_refs.entries takes the table (m7 and m7b share one reference; m7g's is pvl_products.tar's);
- every attempt's product is listed in the pinned 135 release manifest UNDER ITS CLASS, at its reference's digest and
  size: C-SAMECODE's validation check (ens_capture.validation_rerun, the class and saved-digest rule) will hold.
"""
import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "pilot-20261208"
REPO = HERE.parents[6]
sys.path[:0] = [str(HERE), str(PILOT)]
import make_final_tables as mft  # noqa: E402
import pilot_refs  # noqa: E402
import run_pilot  # noqa: E402

ROSTER = ["m5", "m6", "m7", "m7b", "m7g"]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load():
    return json.loads(mft.OUT.read_text())


class Final(unittest.TestCase):
    def specs(self, final_bytes=None):
        tmp = Path(tempfile.mkdtemp(prefix="final-tables-"))
        final = tmp / "final-members.json"
        final.write_bytes(final_bytes if final_bytes is not None else mft.OUT.read_bytes())
        table = HERE / "tables/repilot-table.json"
        return [f"{final}:{sha(final.read_bytes())}", f"{table}:{sha(table.read_bytes())}"]

    def test_check_is_clean(self):
        self.assertEqual(mft.main(["--check"]), 0)

    def test_the_pilot_loader_takes_the_five(self):
        attempts, _, table, fence = run_pilot.load_tables(self.specs(), ROSTER)
        self.assertEqual(sorted(a["attempt"] for a in attempts), sorted(ROSTER))
        self.assertIsNotNone(table)
        self.assertTrue(fence)
        self.assertEqual({a["attempt"]: a["wave"] for a in attempts}, mft.WAVES)

    def test_one_wave_of_five_is_over_the_lane_cap(self):
        doc = load()
        for a in doc["attempts"]:
            a["wave"] = 2
        raw = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()
        with self.assertRaisesRegex(run_pilot.Refused, "over 4 lanes"):
            run_pilot.load_tables(self.specs(raw), ROSTER)

    def test_another_roster_is_refused(self):
        with self.assertRaises(run_pilot.Refused):
            run_pilot.load_tables(self.specs(), ["m5", "m6", "m7"])

    def test_every_attempt_has_its_class_before_the_run_separator(self):
        for a in load()["attempts"]:
            cmd = a["cmd"]
            k = cmd.index("--")
            self.assertEqual(cmd[:k].count("--class"), 1, a["attempt"])
            self.assertEqual(cmd[cmd.index("--class") + 1], mft.CLASSES[a["attempt"]], a["attempt"])
            self.assertEqual(cmd[k - 2:k], ["--class", mft.CLASSES[a["attempt"]]], a["attempt"])
            self.assertNotIn("--class", cmd[k:])
        self.assertEqual(set(mft.CLASSES.values()), {"closure and coverage (F0, 8,545)", "model spread"})

    def test_m5_m7_are_the_pilots_attempts_plus_the_class(self):
        pilot = {a["attempt"]: a for a in json.loads(mft.SOURCE.read_text())["attempts"]}
        ours = {a["attempt"]: a for a in load()["attempts"]}
        for name in ("m5", "m6", "m7"):
            a, b = copy.deepcopy(ours[name]), pilot[name]
            k = a["cmd"].index("--class")
            del a["cmd"][k:k + 2]
            self.assertEqual(a, b, name)

    def test_m7b_is_m7_with_another_class(self):
        ours = {a["attempt"]: a for a in load()["attempts"]}
        a, b = copy.deepcopy(ours["m7b"]), copy.deepcopy(ours["m7"])
        for x in (a, b):
            x.pop("note")
            x.pop("attempt")
            x.pop("wave")
            k = x["cmd"].index("--class")
            del x["cmd"][k:k + 2]
        self.assertEqual(a, b)

    def test_m7g_differs_from_m7_only_in_the_data_member(self):
        ours = {a["attempt"]: a for a in load()["attempts"]}
        g, m7 = ours["m7g"], ours["m7"]
        prep = mft.sums((REPO / mft.PREP_SUMS).read_text(), "  ")
        self.assertNotIn("--closure", g["cmd"])
        self.assertEqual(len(g["cmd"]), len(m7["cmd"]) - 1)
        self.assertEqual(g["cmd"][g["cmd"].index("--expect-ratio-sha256") + 1], prep["./ratios/L-5D-PV/genie_mec.json"])
        self.assertTrue(g["cmd"][g["cmd"].index("--ratio") + 1].endswith("/prep/ratios/L-5D-PV/genie_mec.json"))
        self.assertEqual(g["cmd"][-1], "{OUT}/L-5D-PV_e_genie_mec.npz")
        changed = [(x, y) for x, y in zip([t for t in m7["cmd"] if t != "--closure"], g["cmd"]) if x != y]
        self.assertEqual(len(changed), 5, changed)          # code reference, class, ratio, its digest, --out
        for k in ("product", "stop_file", "reference_tape", "reads", "repeat", "note", "attempt", "member", "wave",
                  "cmd"):
            g.pop(k)
            m7.pop(k)
        self.assertEqual(g, m7)

    def test_m7g_reference_is_the_archives_manifests(self):
        g = {a["attempt"]: a for a in load()["attempts"]}["m7g"]
        man = REPO / mft.ARCHIVE / "manifests"
        path = mft.PRODUCTS + "L-5D-PV_e_genie_mec.npz"
        self.assertEqual(g["reference_tape"], {
            "hpss_tar": mft.PVL_TAR, "member": path.lstrip("/"),
            "sha256": mft.sums((man / "SHA256SUMS.pvl_products").read_text(), "  ")[path],
            "bytes": int(mft.sums((man / "stat.pvl_products.tsv").read_text(), "\t")[path])})
        self.assertEqual(g["cmd"][g["cmd"].index("--code-reference") + 1], "{REF}/" + path.lstrip("/"))

    def test_the_refs_step_takes_the_table(self):
        ent = pilot_refs.entries([self.specs()[0]])
        self.assertEqual(len(ent), 4)                      # m5, m6, m7 = m7b, m7g
        self.assertEqual({e["hpss_tar"].rsplit("/", 1)[-1] for e in ent.values()}, {"f0b.tar", "pvl_products.tar"})

    def test_every_product_is_its_class_in_the_release_manifest(self):
        import csv
        sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
        import ens_capture
        raw = Path(ens_capture.RELEASE).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), ens_capture.RELEASE_SHA)
        rows = [r for r in csv.DictReader(raw.decode().splitlines(), delimiter="\t")
                if r["content"] == ens_capture.RELEASE_CONTENT]
        listed = {(r["ensemble"], r["file_name"]): (r["sha256"], int(r["bytes"])) for r in rows}
        for a in load()["attempts"]:
            key = (mft.CLASSES[a["attempt"]], a["product"])
            with self.subTest(attempt=a["attempt"]):
                self.assertIn(key, listed)
                self.assertEqual(listed[key], (a["reference_tape"]["sha256"], a["reference_tape"]["bytes"]))
                self.assertIn(key[0], ens_capture.B_CLASSES[a["cmd"][0].rsplit("/ens_", 1)[-1][:-3]])

    def test_the_generator_refuses_a_class_twice(self):
        with self.assertRaises(mft.Refused):
            mft.with_class(["run", "--class", "x", "--", "a"], "y")


if __name__ == "__main__":
    unittest.main()
