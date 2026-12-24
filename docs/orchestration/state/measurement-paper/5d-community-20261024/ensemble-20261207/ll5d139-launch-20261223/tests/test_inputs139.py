"""The 139 input files (make_inputs139.py), read by the programs that use them. No input file is opened: only committed records are.

    python3 -B docs/.../ll5d139-launch-20261223/tests/test_inputs139.py
"""
import json
import re
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
for _p in (PKG, REPO / "nd-unfolding/ensemble/ll5d139", REPO / "nd-unfolding/ensemble", REPO / "nd-unfolding"):
    sys.path.insert(1, str(_p))
import bind139 as bd  # noqa: E402
import drive139 as d139  # noqa: E402
import ens_capture as cap  # noqa: E402
import ensemble_common as ec  # noqa: E402
import make_inputs139 as mk  # noqa: E402
import table139 as t139  # noqa: E402

OLD = PKG.parent / "ll5d-launch-20261209"


def rows(f: Path) -> set:
    return {x for x in f.read_text().splitlines() if x and not x.startswith("#")}


def entry(d, name: str) -> dict:
    """The one entry of this name in a nested record."""
    found, todo = [], [d]
    while todo:
        x = todo.pop()
        if isinstance(x, dict):
            found += [x[name]] if name in x else []
            todo += [v for k, v in x.items() if k != name]
        elif isinstance(x, list):
            todo += x
    if len(found) != 1:
        raise ValueError(f"{name} is there {len(found)} times")
    return found[0]


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.made = mk.build()
        cls.pins = bd.read_pins(bd.PINS)
        cls.w = t139.load_world(t139.WORLD, cls.pins, clip_prep=True)
        cls.entries = ec.input_manifest((REPO / cls.w["inputs"]["path"]).read_bytes(), "139")
        cls.weights = json.loads((REPO / cls.w["pins"]["path"]).read_text())
        cls.ll5d = bd.modules()["ll5d"]

    def test_the_committed_files_are_the_builders(self):
        for p, b in self.made.items():
            self.assertEqual((REPO / p).read_bytes(), b, p)

    def test_every_file_a_call_reads_has_one_entry_at_its_digest(self):
        self.assertEqual(t139.check_inputs(self.w, REPO), len(self.entries))
        self.assertEqual(len(self.entries), 736 + 4 + 10 + 2 + 2)
        for p, r in self.weights["files"].items():
            self.assertEqual(ec.match_input(p, self.entries)["sha256"], r["sha256"])

    def test_each_folder_is_listed_whole(self):
        have = {k: set(cap.dir_entries(Path(self.w[k]), self.entries)) for k in t139.DIRS}
        self.assertEqual({k: len(v) for k, v in have.items()}, {"bank": 702, "detector_dir": 34, "prep": 10})
        self.assertIn("cv.npz.eavail139.json", have["bank"])
        self.assertIn("detector-dump.json", have["detector_dir"])

    def test_every_receipt_is_committed_holds_the_digest_and_is_deployed(self):
        got = ec.check_receipts(self.entries, REPO)
        self.assertEqual(len(got), len(self.entries))
        deployed = rows(PKG / "sparse139.txt") | rows(OLD / "sparse-wrapper.txt") | rows(OLD / "sparse-required.txt")
        self.assertLessEqual(set(got.values()), deployed)

    def test_the_calibrations_list_is_whole_and_at_the_manifests_digests(self):
        lines = (PKG / "inputs/calib-reads139.txt").read_text().splitlines()
        got = dict(reversed(x.split("  ")) for x in lines if not x.startswith("#"))
        self.assertEqual(len(got), 701 + 6 + 4 + 2)
        for p, s in got.items():
            self.assertEqual(ec.match_input(p, self.entries)["sha256"], s)

    def test_ll5d_reads_the_six_geant_digests(self):
        listed = self.ll5d._read_manifest(REPO / self.w["manifest"]["path"])
        self.assertEqual(len(listed), 736)
        for tag in self.ll5d.GEANT_BANK_TAGS:
            self.assertEqual(listed[f"{self.w['bank']}/{tag}_tdw.npy"], self.ll5d.TDW_REF_SHA256)

    def test_ll5ds_own_check_takes_the_weights_and_refuses_a_changed_file(self):
        toys, bank, det = self.ll5d.toys, Path(self.w["bank"]), Path(self.w["detector_dir"])
        files = self.weights["files"]
        exists = lambda p: str(p) in files                                             # noqa: E731
        stat = lambda late: lambda p, **k: types.SimpleNamespace(                      # noqa: E731
            st_size=files[str(p)]["size"], st_mtime_ns=files[str(p)]["mtime_ns"] + (late and str(p).endswith("cv.npz")))
        with mock.patch.object(Path, "exists", exists), mock.patch.object(Path, "stat", stat(0)):
            toys.check_pins(self.weights, bank, det)
        with mock.patch.object(Path, "exists", exists), mock.patch.object(Path, "stat", stat(1)), self.assertRaisesRegex(Exception, "changed after it was pinned"):
            toys.check_pins(self.weights, bank, det)

    def test_the_calibration_is_bound_and_names_no_fenced_path(self):
        bd.require(self.pins, bd.NEEDS["calib"])
        cmd = t139.step_cmd(self.w, {"path": "nd-unfolding/ensemble/ll5d139/pins139.json", "sha256": self.pins["sha256"]}, "calib", REPO, Path("/producer"), Path("/pw/calib.json"))
        d139.no_blinded({"calib": cmd}, d139.reads_of(self.w), {"path": t139.FENCE, "sha256": ec.sha256_file(REPO / t139.FENCE)}, REPO)
        for x in ("vicheck", "gate-g18"):
            with self.subTest(x), self.assertRaisesRegex(t139.Refusal, "UNBOUND"):
                t139.step_cmd({**self.w, "cresp": None, "staged": None}, {"path": "p", "sha256": "0" * 64}, x, REPO, Path("/producer"), Path("/o"), ("a", "b", "c") if x != "vicheck" else None)

    def test_the_control_pins_are_the_accepted_class_manifests_rows(self):
        names = {"control_setA_b1": "data_b1_j101.npz", "control_MaRES_0": "S1_MaRES_0.npz", "control_Flux_0": "S1_Flux_0.npz", "control_GEANT_Pion_0": "S1_GEANT_Pion_0.npz"}
        for pin, name in names.items():
            p = self.pins["pins"][pin]
            f = REPO / p["source"]
            verify = json.loads((f.parent / "class-verify.json.txt").read_text())
            self.assertTrue(verify["C-COMPLETE"]["pass"] and verify["C-REPEAT"]["pass"] and not verify["failed"] and not verify["missing"], pin)
            row, = [x.split("\t") for x in f.read_text().splitlines() if x.startswith(name + "\t")]
            self.assertEqual(row[row.index(p["path"]) + 1], p["sha256"], pin)
            self.assertTrue(p["path"].endswith("/product/" + name), pin)

    def test_version_2s_three_pins_are_its_own_input_list(self):
        """Only the names, paths and digests of three entries are read."""
        listed = json.loads((REPO / "docs/orchestration/state/v2-5d-20261222/run-inputs/audit-inputs.json").read_text())
        for pin in ("assembly", "cresp", "cmodel_json"):
            p, e = self.pins["pins"][pin], entry(listed, pin)
            self.assertTrue(p["sha256"] == e["sha256"] and e["path"].endswith(p["path"]), pin)
        self.assertEqual(ec.sha256_file(REPO / self.pins["pins"]["cmodel_json"]["path"]), self.pins["pins"]["cmodel_json"]["sha256"])      # the repository's own copy

    def test_records_that_disagree_or_miss_a_file_refuse(self):
        good = {k: mk.text(v) for k, v in mk.RECORDS.items()}
        cv, tdw = f"{mk.BANK}/cv.npz", "bank/GEANT_Pion_0_tdw.npy"
        cv_sha, ratio = mk.census(good["census"])[cv]["sha256"], self.pins["pins"]["ratio_g18"]["sha256"]
        flux = self.w["files"]["--flux-table"]["sha256"]
        for what, k, a, b in (("another CV", "census", cv_sha, "0" * 64), ("a weight file less", "census", '"' + cv + '"', '"' + cv + 'x"'),
                              ("another ratio", "tunes", f"{ratio}  prep/", f"{'0' * 64}  prep/"), ("an unpinned file less", "staging", f"RECEIPT\t{mk.STAGE}{tdw}", "x"),
                              ("no flux table", "staging", f"RECEIPT\t{self.w['files']['--flux-table']['path']}", "x"),
                              ("a bank record less", "binding1", "out/bank_v2/cv.npz.eavail139.json", "out/x/cv.npz.eavail139.json")):
            with self.subTest(what):
                self.assertIn(a, good[k])
                with self.assertRaises(mk.Refused):
                    mk.build({**good, k: good[k].replace(a, b)})
        self.assertIn(flux, good["staging"])

    def test_the_clip_files_are_the_ones_the_two_gates_sealed(self):
        """world139.json and the input manifest against the gates' own records, read here without the builder. No program does this before the 1,060 unfolds."""
        calib = re.search(r"^== FILE step/calib/calib\.json sha256=([0-9a-f]{64}) ", mk.text(mk.RECORDS["calib"]), re.M)[1]
        for t in ("g18", "ar23"):
            log = mk.text(mk.RECORDS[t])
            at = re.search(rf"^== FILE step/gate-{t}/gate-{t}\.json sha256=([0-9a-f]{{64}}) bytes=\d+\n", log, re.M)
            g = json.JSONDecoder().raw_decode(log, at.end())[0]
            clip, w = g["clip_prep"], self.w["clip_prep"][t]
            self.assertEqual((g["truth"], g["verdict"], g["calibration_sha256"], g["gate_sample"]["seeds"][0]), (t, "PASS", calib, bd.TOY_SEEDS[t][0]))
            pw = re.search(r"^host=\S+ start=\S+ PW=(\S+)$", log, re.M)[1]
            self.assertEqual(w, {"path": f"{pw}/step/gate-{t}/{clip['path']}", "sha256": clip["sha256"]})
            self.assertEqual(ec.match_input(w["path"], self.entries), {"name": w["path"][len(mk.S):], "sha256": clip["sha256"], "receipt": mk.RECORDS[t]})
            self.assertIn(f'"{clip["path"]}": "{clip["sha256"]}"', log[log.index(f"== FILE step/gate-{t}/launch-run.json "):])

    def test_the_table_is_made_and_its_commands_name_no_fenced_path(self):
        """The table of the real entries, and the first member of each role through the driver's own check."""
        t, _ = t139.build(t139.WORLD, bd.PINS)
        self.assertEqual((len(t["members"]), len(t["tasks"]), t["inputs"]), (1060, 265, len(self.entries)))
        one = {(m["truth"], m["role"]): m for m in reversed(t["members"])}
        cmds = {m["name"]: t139.member_cmd(t, m, REPO, Path("/producer"), Path("/pw/tables"), {"path": "/pw/first/census.json", "sha256": "0" * 64}, Path("/pw/out")) for m in one.values()}
        for tune in ("g18", "ar23"):
            clip = self.w["clip_prep"][tune]
            cmd = cmds[one[tune, "clipmean"]["name"]]
            self.assertEqual(cmd[cmd.index("--clip-prep") + 1:][:3], [clip["path"], "--expect-clip-prep-sha256", clip["sha256"]])
        self.assertEqual({k for k, m in one.items() if "--clip-prep" in cmds[m["name"]]}, {("g18", "clipmean"), ("ar23", "clipmean")})
        d139.no_blinded(cmds, d139.reads_of(t["world"]), t["fence"], REPO)

    def test_a_changed_gate_log_or_another_gate_refuses(self):
        good = {k: mk.text(v) for k, v in mk.RECORDS.items()}
        clip = self.w["clip_prep"]["g18"]["sha256"]
        at = good["g18"].index("== FILE step/gate-g18/launch-run.json ")

        def again(log, name, change):
            """The log with one of its files changed, and that file's header made right again."""
            m = re.search(rf"^== FILE {re.escape(name)} sha256=[0-9a-f]{{64}} bytes=(\d+)\n", log, re.M)
            body = log[m.end():m.end() + int(m[1])]
            new = change(body)
            self.assertNotEqual(new, body)
            return f"{log[:m.start()]}== FILE {name} sha256={mk.sha(new.encode())} bytes={len(new.encode())}\n{new}{log[m.end() + len(body):]}"
        gate, run = "step/gate-g18/gate-g18.json", "step/gate-g18/launch-run.json"

        def field(k, v):
            return lambda b: json.dumps({**json.loads(b), k: v})
        for what, log, why in (("a digest in the gate's record", good["g18"].replace(clip, "0" * 64, 1), "not at its digest"),
                               ("a digest in the run's record", good["g18"][:at] + good["g18"][at:].replace(clip, "0" * 64), "not at its digest"),
                               ("the other tune's log", good["ar23"], "not of a folder of this gate"),
                               ("a record less", good["g18"].replace("== FILE step/gate-g18/launch-run.json ", "== FILE step/gate-g18/launch-no.json ", 1), "lacks one"), ("no folder", good["g18"].replace(" PW=", " XX=", 1), "name the run's folder"),
                               ("another folder", good["g18"].replace("ll5d139-gate-g18-2026", "ll5d139-gate-g18-x2026", 1), "not of a folder of this gate"),
                               ("the other gate's folder", good["g18"].replace("/ll5d139-gate-g18-", "/ll5d139-gate-ar23-", 1), "not of a folder of this gate"),
                               ("another place", good["g18"].replace("PW=/pscratch/", "PW=/x/pscratch/", 1), "not of a folder of this gate"),
                               ("a gate that stopped", again(good["g18"], gate, field("verdict", "STOP")), "did not pass"),
                               ("a run that failed", again(good["g18"], run, field("verdict", "FAIL")), "did not pass"),
                               ("another calibration", again(good["g18"], gate, field("calibration_sha256", "0" * 64)), "calibration, code or inputs"),
                               ("other code", again(good["g18"], gate, field("code_sha256", {})), "calibration, code or inputs"),
                               ("other inputs", again(good["g18"], gate, field("inputs", {})), "calibration, code or inputs"),
                               ("two digests", again(good["g18"], run, lambda b: b.replace(clip, "0" * 64)), "one clip file"),
                               ("another gate record", again(good["g18"], gate, field("n", 3001)), "another digest for the gate's record")):
            with self.subTest(what), self.assertRaisesRegex(mk.Refused, why):
                mk.build({**good, "g18": log})
        with self.assertRaisesRegex(mk.Refused, "has no calib.json"):
            mk.build({**good, "calib": good["g18"]})

    def test_staged_and_cresp_are_left_as_they_are(self):
        w, now = json.loads(self.made[mk.WORLD]), json.loads((REPO / mk.WORLD).read_text())
        self.assertEqual({k: w[k] for k in ("staged", "cresp")}, {k: now[k] for k in ("staged", "cresp")})


if __name__ == "__main__":
    unittest.main()
