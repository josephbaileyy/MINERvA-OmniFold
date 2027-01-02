#!/usr/bin/env python3
"""What run_cov.py and check_old.py refuse: python3 -I -B test_run_cov.py. The chain itself is tested by the control, on version 2's own members."""
import ast
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_cov as R  # noqa: E402

FREE = "/home/agent/no-such-folder-of-run-cov"


class Refuses(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)
        self.f = self.t / "old.npz"
        self.f.write_bytes(b"x")
        self.own = self.t / "own.json"
        self.own.write_text("{}")
        self.answers = {"status": "", "rev-parse HEAD": "a" * 40, "fetch": "", "rev-parse FETCH_HEAD": "a" * 40}
        self.go, self.ran = b"no line\n", []

    def fake(self, argv, **k):
        self.ran.append(argv)
        return subprocess.CompletedProcess(argv, 0 if "show" in argv else 1, stdout=self.go, stderr=b"")

    def stop(self, text, *argv, env=None, old=None):
        git = lambda *a: next(v for k, v in self.answers.items() if " ".join(a).startswith(k))
        with mock.patch.dict(R.os.environ, R.ONE | (env or {})), mock.patch.object(R, "OLD", old or {self.f: R.sha(self.f)}), mock.patch.object(R, "git", git), \
                mock.patch.object(R.subprocess, "run", self.fake), mock.patch.object(sys, "argv", ["run_cov.py", *argv]), self.assertRaises(SystemExit) as c:
            R.main()
        self.assertIn(text, str(c.exception))

    def test_everything_before_the_closed_folder(self):
        new = ("--folder", FREE, "--members", "new", "--own", str(self.own), "--go", "docs/GO.md")
        old = ("--folder", FREE, "--members", "old")
        self.stop("STOP: set ", *old, env={"OPENBLAS_CORETYPE": "Haswell"})
        self.stop("directly below /home/agent", "--folder", str(self.t / "x"), "--members", "old")
        with mock.patch.object(R.os.path, "lexists", lambda p: True):
            self.stop("directly below /home/agent", *old)
        self.stop("needs both", *new[:6])
        self.stop("needs both", *old, "--go", "docs/GO.md")
        self.stop("is not the accepted one", *old, old={self.f: "0" * 64})
        self.stop("has no line", *new)
        self.go = b"No V2-PROJ FIRST NUMBER GO yet\n"                  # the words inside a sentence aren't the line
        self.stop("has no line", *new)
        self.answers["rev-parse FETCH_HEAD"] = "b" * 40
        self.stop("isn't the newest main", *new)
        self.answers["status"] = " M x"
        self.stop("isn't clean", *old)
        self.assertFalse([a for a in self.ran if "make" in a])

    def lines(self, own=None):
        sums = [R.sha(R.REPO / R.RR / n) for n in ("real_run.py", "real-inputs.json")] + [own or R.sha(self.own)]
        return f"text\n{R.WORDS}\n\nthe director: {R.WORDS} {' '.join(sums)}\n".encode()

    def test_the_directors_line_names_own_json(self):
        new = ("--folder", FREE, "--members", "new", "--own", str(self.own), "--go", "docs/GO.md")
        right = self.lines()
        for go in (f"{R.WORDS}\n".encode(), self.lines("0" * 64), right.replace(R.sha(self.own).encode(), b""),
                   right.replace(R.sha(R.REPO / R.RR / "real_run.py").encode(), b"0" * 64), right + right,
                   right.replace(R.sha(self.own).encode(), b"") + R.sha(self.own).encode() + b"\n"):               # its sum on a line of its own
            self.go = go
            self.stop("must have one line with", *new)
        self.go = right
        self.own.write_text('{"another": 1}')
        self.stop("must have one line with", *new)
        self.assertFalse([a for a in self.ran if "make" in a])

    def test_corrected_and_its_control(self):
        plain, new = self.own, self.t / "own-new.json"
        new.write_text('{"model": {"path": "x", "sha256": "y"}}')
        arg = lambda own, *more: ("--folder", FREE, "--members", "corrected", "--own", str(own), "--go", "docs/GO.md", *more)
        full, again = arg(new, "--before", str(self.f)), ("--folder", FREE, "--members", "own-again", "--own")
        record = mock.patch.object(R, "MODEL_RECORD", (self.f, R.sha(self.f)))
        record.start(); self.addCleanup(record.stop)
        line = self.lines(R.sha(new)).decode().rstrip("\n")
        for more in ("", " " + "b" * 64):                                 # without the patch's sum, or with another
            self.go = (line + more + "\n").encode()
            self.stop("and pins.patch.txt", *full)
        self.go = f"{line} {R.sha(R.PINS)}\n".encode()
        self.stop("--before belongs", *arg(new))
        self.stop("--before belongs", *arg(new, "--before", str(self.t / "none.npz")))
        self.stop("--before belongs", *again, str(plain), "--before", str(self.f))
        self.stop("key model", *arg(plain, "--before", str(self.f)))
        self.stop("key model", *again, str(new))
        self.stop("key model", "--folder", FREE, "--members", "new", "--own", str(new), "--go", "docs/GO.md")
        self.stop("needs --own alone", *again[:4])
        self.answers["rev-parse FETCH_HEAD"] = "b" * 40
        self.stop("isn't the newest main", *full)
        self.answers["rev-parse FETCH_HEAD"] = "a" * 40
        with mock.patch.object(R, "MODEL_RECORD", (self.f, "0" * 64)):
            self.stop("is not the accepted one", *full)
        self.assertFalse([a for a in self.ran if "make" in a])
        for argv, sparse in ((full, "sparse-corrected.txt"), ((*again, str(plain)), "sparse.txt")):
            self.ran = []
            self.stop("v2_closed make", *argv)
            self.assertEqual([Path(a[-1]).name for a in self.ran if "make" in a], [sparse])

    def test_the_patch_fits_this_checkout_and_changes_pins_only(self):
        r = subprocess.run(["git", "-C", str(R.REPO), "apply", "--check", "--numstat", str(R.PINS)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual({Path(x.split("\t")[2]).name for x in r.stdout.splitlines()}, {"mk_projection_inputs.py", "README.md", "real-inputs.json", "test_v2_profile.py", "test_v2_projection.py", "v2_closed.py", "v2_profile.py", "v2_projection.py"})

    def test_git_takes_the_new_folders_files(self):
        """The chain stops if a file of the result isn't in the commit, and .gitignore leaves out .npz files of every folder that it doesn't name."""
        new = next(x for x in R.PINS.read_text().splitlines() if x.startswith('+V2 = "')).split('"')[1]
        for f in ("s1/readout/s1_assembly/S1_Flux_0.npz", "projection/projection/projection.npz", "fd/with-vf/block/vf_block.npz"):
            r = subprocess.run(["git", "-C", str(R.REPO), "check-ignore", "-q", "--no-index", f"{new}/{f}"])
            self.assertEqual(r.returncode, 1, f)

    def test_go_md_holds_in_both_places(self):
        """GO.md has to pass run_cov.py's check, made on main's files, and real_run.py's, made in the closed clone after the patch:
        there real-inputs.json is another file."""
        go, own = (R.NEW / "GO.md").read_bytes(), R.NEW / "own-corrected.json.txt"
        argv = ("--folder", FREE, "--members", "corrected", "--own", str(own), "--go", "docs/GO.md", "--before", str(self.f))
        record = mock.patch.object(R, "MODEL_RECORD", (self.f, R.sha(self.f)))
        record.start(); self.addCleanup(record.stop)
        main = R.sha(R.REPO / R.RR / "real-inputs.json")
        self.go = go
        self.stop("v2_closed make", *argv)                                # every check before the closed folder is passed
        self.go = go.replace(main.encode(), b"")
        self.stop("must have one line with", *argv)
        program = R.REPO / R.RR / "real_run.py"                          # its own check, taken out of its text: the whole program needs more than this test has
        tree = ast.parse(program.read_text())
        parts = [x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name in ("sha", "stop") or isinstance(x, ast.Assign) and ast.unparse(x.targets[0]) == "GO"]
        parts += [x for c in tree.body if isinstance(c, ast.ClassDef) for x in c.body if isinstance(x, ast.FunctionDef) and x.name == "allowed"]
        self.assertEqual(len(parts), 4)
        with tempfile.TemporaryDirectory() as t:
            clone = Path(t) / "repo"
            git = lambda *a: subprocess.run(["git", "-C", str(clone), *a], check=True, capture_output=True)
            for x in [x[6:] for x in R.PINS.read_text().splitlines() if x.startswith("+++ b/")] + [R.RR + "real_run.py"]:
                (clone / x).parent.mkdir(parents=True, exist_ok=True)
                (clone / x).write_bytes((R.REPO / x).read_bytes())
            git("init", "-q"); git("config", "user.name", "t"); git("config", "user.email", "t"); git("add", "-A"); git("commit", "-q", "-m", "main's files")

            def real_run(text):
                (Path(t) / "GO.md").write_bytes(text)
                names = {"__file__": str(clone / R.RR / "real_run.py"), "hashlib": hashlib, "Path": Path, "C": mock.Mock()}
                exec(compile(ast.Module(parts, []), str(program), "exec"), names)
                try:
                    names["allowed"](mock.Mock(inputs=clone / R.RR / "real-inputs.json"), Path(t) / "GO.md")
                except SystemExit as e:
                    return str(e)
                return "allowed"
            self.assertEqual(real_run(go), "allowed")                       # main's files: what the control has
            R.repin(clone)
            patched = R.sha(clone / R.RR / "real-inputs.json")
            self.assertNotEqual(patched, main)
            self.assertEqual(real_run(go), "allowed")
            self.assertIn("0 lines of", real_run(go.replace(patched.encode(), b"")))      # a line with main's file alone would stop the run at its last stage

    def test_an_earlier_result_is_out_of_the_clone(self):
        """A file that main has and the clone doesn't show, given again with the same bytes: git has nothing to commit, unless the earlier one is taken out first."""
        with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
            git = lambda *a: subprocess.run(["git", "-C", t, "-c", "user.name=t", "-c", "user.email=t", *a], capture_output=True, text=True)
            git("init", "-q"); git("config", "user.name", "t"); git("config", "user.email", "t")
            for n in ("record/a", "record/b", "given", "kept"):
                (Path(t) / n).parent.mkdir(exist_ok=True); (Path(t) / n).write_text(n)
            git("add", "-A"); git("commit", "-q", "-m", "all"); git("sparse-checkout", "set", "--no-cone", "/kept")
            self.assertFalse((Path(t) / "given").exists())
            (Path(t) / "given").write_text("given"); git("add", "--sparse", "given")
            self.assertEqual(git("commit", "-q", "-m", "again").returncode, 1)
            (Path(t) / "given").unlink()
            R.clear(Path(t), "given", "record/", "not-there")
            self.assertEqual(git("ls-tree", "-r", "--name-only", "HEAD").stdout.split(), ["kept"])
            (Path(t) / "given").write_text("given"); git("add", "--sparse", "given")
            self.assertEqual(git("commit", "-q", "-m", "again").returncode, 0)

    def test_with_everything_right_it_makes_the_folder(self):
        self.go = self.lines()
        for argv in (("--folder", FREE, "--members", "new", "--own", str(self.own), "--go", "docs/GO.md"), ("--folder", FREE, "--members", "old")):
            self.ran = []
            self.stop("v2_closed make", *argv)
            self.assertEqual([a[5:8] for a in self.ran if "make" in a], [[FREE, "a" * 40, "--source"]])


class CheckOld(unittest.TestCase):
    def run_it(self, change=None):
        with tempfile.TemporaryDirectory() as t:
            for d in ("a", "b"):
                p = Path(t, d)
                p.mkdir()
                np.savez(p / "m.npz", v=np.array([1.0, np.nan, 3.0]), n=np.array("x"))
                (p / "r.json").write_text(json.dumps({"x": [1.5, {"y": 2}], "sha": d, "seconds": len(d) + (d == "b")}))
                (p / "t.csv").write_text("cell,value\n1,0.25\n")
            if change:
                change(Path(t, "b"))
            r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "check_old.py"), str(Path(t, "a")), str(Path(t, "b"))], capture_output=True, text=True)
            return r.returncode, r.stdout

    def test_equal_numbers_pass_and_any_other_fails(self):
        rc, said = self.run_it()
        self.assertEqual((rc, said.splitlines()[0]), (0, "3 files in both; 7 numbers and 0 yes/no or empty values compared; 0 differ"))
        self.assertIn("\n  sha: 1 texts in 1 files, first r.json /sha\n", said)
        for change in (lambda p: np.savez(p / "m.npz", v=np.array([1.0, np.nan, np.nextafter(3, 4)]), n=np.array("x")), lambda p: np.savez(p / "m.npz", v=np.array([1.0, 2.0, 3.0]), n=np.array("x")),
                       lambda p: (p / "r.json").write_text(json.dumps({"x": [1.5, {}], "sha": "b"})), lambda p: (p / "t.csv").write_text("cell,value\n1,0.26\n"),
                       lambda p: (p / "r.json").write_text(json.dumps({"x": [1.5, {"y": "2"}], "sha": "b"}))):
            rc, said = self.run_it(change)
            self.assertEqual((rc, said.splitlines()[-1]), (1, "FAIL"), said)

    def test_yes_no_and_empty_values_fail_and_texts_are_named_by_kind(self):
        """``pass`` that turns, an empty value that gets one, and the kinds of texts that may differ."""
        was = {"pass": True, "none": None, "sum": "a" * 64, "at": "b" * 40, "when": "2026-12-22T12:19:40Z", "p": "/home/agent/one/repo/f", "verdict": "PASS"}
        fine = {**was, "sum": "c" * 64, "at": "d" * 40, "when": "2026-12-27T04:17:00Z", "p": "/home/agent/two/repo/f"}

        def both(new):
            with tempfile.TemporaryDirectory() as t:
                for d, x in (("a", was), ("b", new)):
                    Path(t, d).mkdir()
                    Path(t, d, "r.json").write_text(json.dumps({**x, "n": 1}))
                    np.savez(Path(t, d, "m.npz"), ok=np.array([x["pass"], True]))
                r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "check_old.py"), str(Path(t, "a")), str(Path(t, "b"))], capture_output=True, text=True)
                return r.returncode, r.stdout

        rc, said = both(fine)
        self.assertEqual(rc, 0, said)
        self.assertIn("1 numbers and 4 yes/no or empty values compared; 0 differ\ntexts that differ: 4: 1 commit, 1 same path in the other folder, 1 sha256, 1 time\n", said)
        for change in ({"pass": False}, {"pass": "True"}, {"pass": 1}, {"none": False}, {"none": "x"}, {"sum": None}):
            rc, said = both({**fine, **change})
            self.assertEqual((rc, said.splitlines()[-1]), (1, "FAIL"), said)
        rc, said = both({**fine, "verdict": "FAIL"})
        self.assertIn("\n  verdict: 1 texts in 1 files, first r.json /verdict\n", said)

    def test_what_describes_the_run_is_set_aside_and_nothing_beside_it(self):
        """A record as the chain writes it: paths as keys, durations, counts of searched keys (also as a table's row) and one more program."""
        was = {"in": {"/home/agent/closed-a/repo/docs/orchestration/state/v2-5d-20261222/f.json": 7}, "wall_s": 1.0, "s": {"keys_searched": {"s1": 364}},
               "table": [["/s/keys_searched/s1", 364, 364], ["/s/other", 5]], "code_sha256": {"p.py": "a"}}
        now = {"in": {"/home/agent/control-b/repo/docs/orchestration/state/v2-5d-own-weights-20261227/f.json": 7}, "wall_s": 1.5, "s": {"keys_searched": {"s1": 365}},
               "table": [["/s/keys_searched/s1", 365, 365], ["/s/other", 5]], "code_sha256": {"p.py": "a", "v2_own_weights.py": "b"}}

        def both(new):
            with tempfile.TemporaryDirectory() as t:
                for d, x in (("a", was), ("b", new)):
                    Path(t, d).mkdir()
                    Path(t, d, "r.json").write_text(json.dumps(x))
                r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "check_old.py"), str(Path(t, "a")), str(Path(t, "b"))], capture_output=True, text=True)
                return r.returncode, r.stdout

        rc, said = both(now)
        self.assertEqual(rc, 0, said)
        self.assertIn("set aside, of the run and not of the result: 5: 3 keys searched, 1 the new program's sha256, 1 wall_s", said)
        path = next(iter(now["in"]))
        for change in ({"in": {path: 8}}, {"in": {path.replace("f.json", "g.json"): 7}}, {"table": [["/s/keys_searched/s1", 365, 365], ["/s/other", 6]]}, {"s": {"keys_searched": {}}},
                       {"code_sha256": {"p.py": "a", "q.py": "b"}}):
            rc, said = both({**now, **change})
            self.assertEqual((rc, said.splitlines()[-1]), (1, "FAIL"), said)


if __name__ == "__main__":
    unittest.main()
