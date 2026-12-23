#!/usr/bin/env python3
"""Tests of runfile139.py: the setup file is made from the committed lists, and setupjobs139.py runs from it.

    python3 -B nd-unfolding/joint139/test_runfile139.py [-v]
"""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import runfile139 as M  # noqa: E402

G4 = M.setup139.GENERATORS[1:]
R = M.ratios139


class Inputs(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((M.REPO / M.INPUTS).read_text())

    def test_the_committed_list(self):
        got = M.pinned(self.doc)
        names = [p.removeprefix(M.PSCRATCH + "/") for p in got]
        self.assertEqual(len(got), 669 + 32 + 2)
        self.assertEqual(sum(n.startswith("eav139-b1-run2/out/bank_v2/Flux_") for n in names), 400)
        self.assertEqual(sum(n.startswith("eav139-b1-run2/out/bank_detector_v2/") for n in names), 32)
        self.assertEqual(got[f"{M.PSCRATCH}/{M.NPZ}"], R.EVENTS_SHA)

    def test_another_list_is_refused(self):
        for change in ({"definition": "135"}, {"schema": "x"}):
            self.assertRaises(R.Stop, M.pinned, self.doc | change)
        self.assertRaisesRegex(R.Stop, "two sums", M.pinned, self.doc | {"inputs": self.doc["inputs"] + [{"name": M.BKG, "sha256": "0" * 64}]})
        rows = [r | {"sha256": "0" * 64} if r["name"] == M.NPZ else r for r in self.doc["inputs"]]
        self.assertRaisesRegex(R.Stop, "another event file", M.pinned, self.doc | {"inputs": rows})
        self.assertRaises(KeyError, M.pinned, self.doc | {"inputs": [r for r in self.doc["inputs"] if r["name"] != M.BKG]})


class SetupFile(unittest.TestCase):
    """A made-up checkout with the real list of inputs."""

    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = Path(td.name)
        c = self.c = self.d / "checkout"
        here = c / M.FROZEN
        for folder in (here / "ratios", here / "ratios-for-r", (c / M.INPUTS).parent, (c / M.FLUX).parent, (c / M.BANK).parent):
            folder.mkdir(parents=True)
        (c / M.INPUTS).write_bytes((M.REPO / M.INPUTS).read_bytes())
        (c / M.BANK).write_bytes((M.REPO / M.BANK).read_bytes())
        (c / M.FLUX).write_text("weights")
        (here / "cells139.json").write_text("cells")
        (here / M.SECOND).write_text("lists")
        (here / "ratios/F-genie_cv-139.json").write_text("ratio")
        (here / "ratios/rho-F-genie_cv-139.npz").write_text("values")
        (here / "ratios-for-r/F-genie_mec-for-r-139.json").write_text("changed")
        self.git("init", "-q"), self.git("add", "-f", "."), self.git("commit", "-q", "-m", "x")
        self.count = {"genie_cv": (0, False), "genie_mec": (3, False), "nuwro_cv": (40, True), "gibuu_cv": (0, False)}
        p = mock.patch.object(M.rfiles139, "affected", self.affected)
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(M.rfiles139, "same_lists")
        self.compared = p.start()
        self.addCleanup(p.stop)

    def affected(self, g, ratios, cells):
        self.assertEqual((ratios, cells), (self.c / M.FROZEN / "ratios", self.c / M.FROZEN / "cells139.json"))
        return {"affected": list(range(self.count[g][0])), "no_claim": self.count[g][1]}

    def git(self, *a):
        return subprocess.run(["git", "-C", str(self.c), "-c", "user.name=t", "-c", "user.email=t@t.invalid", *a], check=True, capture_output=True, text=True).stdout.strip()

    def test_the_file(self):
        s = M.setup("/repo", "/root", self.c)
        self.assertEqual((s["commit"], s["for_r"], s["root"], s["repo"]), (self.git("rev-parse", "HEAD"), ["genie_mec"], "/root", "/repo"))
        own = {p.removeprefix("/repo/"): h for p, h in s["pinned"].items() if p.startswith("/repo/")}
        self.assertEqual(own, {str(p.relative_to(self.c)): M.cells139.file_sha(p) for p in self.c.rglob("*")
                               if p.is_file() and ".git" not in p.parts and p not in (self.c / M.INPUTS, self.c / M.BANK)})
        grids = {p.removeprefix(M.GRIDS + "/") for p in s["pinned"] if p.startswith(M.GRIDS)}
        self.assertEqual(grids, {R.MNVTUNE, *R.FULL.values()})
        self.assertEqual(len(s["pinned"]), 703 + 5 + 6)
        self.assertEqual({k for k in s["queue_factor"]}, {"regular", "regular_1"})            # Slurm's records say regular_1
        path = self.d / "setup.json"
        path.write_text(json.dumps(s))
        steps = [x for _, nodes in M.S.Setup(path).slots().values() for n in nodes for x in n]
        self.assertEqual(sum("--for-r" in x["command"] for x in steps), 3)
        used = {x["command"][x["command"].index(o) + 1] for x in steps for o in ("--npz", "--bkg", "--flux-weights", "--cells") if o in x["command"]}
        self.assertLessEqual(used, set(s["pinned"]))
        self.assertEqual({x["command"][x["command"].index("--bank") + 1] for x in steps if "--bank" in x["command"]}, {s["folders"][0]})
        self.assertEqual({x["command"][x["command"].index("--detector-dir") + 1] for x in steps if "--detector-dir" in x["command"]}, {s["folders"][1]})
        self.assertEqual({x["command"][x["command"].index("--expect-bkg-sha256") + 1] for x in steps if "--bkg" in x["command"]}, {s["pinned"][s["inputs"]["bkg"]]})
        self.assertLessEqual(M.STEP_GB * M.S.STEPS, 480)
        small = (M.REPO / M.INPUTS).parents[1] / "small139-20261222/job.sh"                       # the job that already ran in this environment
        self.assertIn(f'ENV_WANT="{s["environment"]}"', small.read_text())
        ours = (HERE / "job139.sh").read_text()
        for name in ("ENVP=", "CONDA="):
            line = next(ln for ln in small.read_text().splitlines() if ln.startswith(name))
            self.assertIn(line + "\n", ours)

    def test_the_folders_hold_the_pinned_files_and_the_unread_ones(self):
        """The real bank as its own record names it: the first job's check passes on it, and on no other. The first submission's list had only the pinned files."""
        s = M.setup("/repo", "/root", self.c)
        self.assertEqual([len(g["files"]) for g in s["unread"]], [24, 8])
        self.assertEqual({Path(p).name.rsplit("_", 2)[0] for p in s["unread"][1]["files"]}, {"Rvp1pi"})
        self.assertEqual({Path(p).name.rsplit("_", 2)[0] for p in s["unread"][0]["files"]}, {"GEANT_Neutron", "GEANT_Pion", "GEANT_Proton"})
        self.assertFalse({p for g in s["unread"] for p in g["files"]} & set(s["pinned"]))
        dets = {Path(p).name for p in s["pinned"] if "/bank_detector_v2/" in p}
        self.assertLessEqual({Path(p).name for p in s["unread"][0]["files"] if not p.endswith("_tdw.npy")}, dets)                  # what the experiments read instead
        there = self.d / "scratch"
        text = json.dumps(s | {"root": str(self.d / "run")}).replace(M.PSCRATCH, str(there))
        made = json.loads((self.c / M.BANK).read_text())
        for name in [Path(r["path"]).name for r in made["reads"] if str(Path(r["path"]).parent) == made["source_dir"]]:
            p = there / Path(M.RUN2).relative_to(M.PSCRATCH) / "bank_v2" / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.touch()
        for name in dets:
            p = there / Path(M.RUN2).relative_to(M.PSCRATCH) / "bank_detector_v2" / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.touch()
        (self.d / "run").mkdir()

        def first(change=lambda c: c):
            (self.d / "setup.json").write_text(json.dumps(change(json.loads(text))))
            (self.d / "run/start.json").unlink(missing_ok=True)
            with mock.patch.object(M.S.rounds, "changed_files", return_value=[]), contextlib.redirect_stdout(io.StringIO()) as out:
                return M.S.start(M.S.Setup(self.d / "setup.json")), out.getvalue()
        self.assertEqual(first(), (0, f"OK {len(s['pinned'])} inputs\n"))
        rc, said = first(lambda c: c | {"unread": []})
        self.assertEqual((rc, "bank_v2: 32 arrays that are not in the list, 0 missing" in said), (5, True))                          # the stop of 2026-12-23

    def test_a_bank_file_without_a_reason_is_refused(self):
        real = json.loads((M.REPO / M.BANK).read_text())
        files = M.pinned(json.loads((M.REPO / M.INPUTS).read_text()))
        row = lambda n: {"path": f"{real['source_dir']}/{n}"}  # noqa: E731
        self.assertEqual(sum(len(g["files"]) for g in M.unread(real, files)), 32)
        for reads in (real["reads"] + [row("Other_0_wt.npy")], real["reads"] + [row("Rvp1pi_2_wt.npy")], [r for r in real["reads"] if not r["path"].endswith("/cv.npz")],
                      [r for r in real["reads"] if not r["path"].endswith("/Rvp1pi_1_wt.npy")]):
            self.assertRaisesRegex(R.Stop, "record and the list differ", M.unread, real | {"reads": reads}, files)
        self.assertRaisesRegex(R.Stop, "1 files are both", M.unread, real, files | {f"{M.RUN2}/bank_v2/Rvp1pi_0_wt.npy": "x"})
        self.assertRaisesRegex(R.Stop, "not the record of", M.unread, real | {"out_dir": "/other"}, files)

    def test_the_second_programs_lists_come_first(self):
        here = self.c / M.FROZEN
        s = M.setup("/repo", "/root", self.c)
        self.compared.assert_called_once_with(here / M.SECOND, here / "ratios", here / "cells139.json")
        self.assertIn(s["second_lists"], s["pinned"])
        self.compared.side_effect = R.Stop("another list")
        self.assertRaisesRegex(R.Stop, "another list", M.setup, "/repo", "/root", self.c)

    def test_without_affected_cells_no_changed_file_is_named(self):
        self.count["genie_mec"] = (0, False)
        s = M.setup("/repo", "/root", self.c)
        self.assertEqual((s["for_r"], [p for p in s["pinned"] if "ratios-for-r" in p]), ([], []))

    def test_a_changed_checkout_is_refused(self):
        (self.c / "new").write_text("x")
        self.assertRaisesRegex(R.Stop, "changes", M.setup, "/repo", "/root", self.c)

    def test_a_file_is_not_replaced(self):
        out = self.d / "s.json"
        out.write_text("old")
        with mock.patch.object(M, "setup", lambda *a: {}):
            self.assertEqual(M.main(["setup", "--repo", "r", "--root", "x", "--out", str(out)]), 3)
        self.assertEqual(out.read_text(), "old")


if __name__ == "__main__":
    unittest.main()
