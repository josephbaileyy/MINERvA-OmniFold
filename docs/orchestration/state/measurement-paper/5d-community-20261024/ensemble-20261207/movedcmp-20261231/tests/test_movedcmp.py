"""Tests of movedcmp-20261231 (local; no NERSC, no real event).
    python3 -B tests/test_movedcmp.py [-v]

The first package's tests, with the edits below: its login step, job, fetch and launcher run on a made-up scratch folder with stub Slurm commands and a real sparse clone."""
import sys
import types
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
OLD = PKG.parent / "movedpass-20261226/tests/test_movedpass.py"
PROGRAM = '''PROGRAM = \'\'\'import json, os, sys
from pathlib import Path
json.loads(Path(sys.argv[1]).read_text())
with open(os.environ["T"] + "/calls", "a") as fh:
    print("program", *sys.argv[1:], "|", *(os.environ.get(k, "unset") for k in ("TMPDIR", "MINERVA_PREFIX", "CODEX_HOME", "PYTHONPATH")), file=fh)
if os.environ.get("LACKS") != "check.json":
    Path(sys.argv[2]).write_text("made check.json\\\\n" * (200000 if os.environ.get("LONG") else 1))
if os.environ.get("TOUCH"):
    open(os.environ["TOUCH"], "a").write("#")
sys.exit(int(os.environ.get("PRC", "0")))
\'\'\'
'''


def adapted():
    s = OLD.read_text()

    def one(a, b, n=1):
        nonlocal s
        assert s.count(a) == n, (s.count(a), a)
        s = s.replace(a, b)

    def cut(a, b, new=""):
        nonlocal s
        i = s.index(a)
        s = s[:i] + new + s[s.index(b, i):]
    cut("PROGRAM = '''", "\n\ndef subst", PROGRAM)
    # the first package has run, so this test is skipped there; here it must run
    cut('    @unittest.skip("has run', "    def test_the_frozen_commit_has_todays_program")
    s = s.replace("movedpass", "movedcmp").replace("MOVEDPASS", "MOVEDCMP")
    one("01:30:00", "00:30:00", 2)
    one("T_CPU:-16", "T_CPU:-34")
    one("T_MEM:-29G", "T_MEM:-60G")
    one("-c 16 --mem=29G", "-c 34 --mem=60G")
    one('*/run_moved.py*)', '*/check_moved.py*)')
    one("code/nd-unfolding/moved_pass/run_moved.py", "code/nd-unfolding/moved_pass/check_moved.py", 2)
    one('(self.d / "program.py").write_text(PROGRAM)\n', '(self.d / "program.py").write_text(PROGRAM)\n        (self.d / "1L.root").write_text("VALUE")\n')
    one('''        return self.sh(src, str(pw), SLURM_JOB_ID="777"''', '''        src = subst(src, (f"\\nROOT_FILE={MK.ROOT_FILE} ", f"\\nROOT_FILE={self.d}/1L.root "), (f"\\nROOT_SHA={MK.ROOT_SHA}\\n", f"\\nROOT_SHA={env.pop('ROOT_SHA', sha(self.d / '1L.root'))}\\n"))
        return self.sh(src, str(pw), SLURM_JOB_ID="777"''')
    one('f"program {pw}/config.json {pw}/work 1L | ', 'f"program {pw}/config.json {pw}/work/check.json 1L={self.d}/1L.root | ')
    one(r'''r"\nsize: \d+ KiB in work, \d+ KiB in code\nMOVEDCMP rc=0 "''', r'''r"\ncomparison: rc 0, \d+ s\nMOVEDCMP rc=0 "''')
    one("(pw / \"products.sha256\").read_text().splitlines()), 5)", "(pw / \"products.sha256\").read_text().splitlines()), 1)")
    one('"\\nmade records.json\\n", "\\nmade check.json\\n", "\\nmade headers.sha256\\n", "\\nmoved_dump 1L\\n", "\\nsetup\\n", "\\nwork/1L.root 5 bytes\\n"', '"\\nmade check.json\\n", "\\nsetup\\n"')
    cut("    def test_the_code_copy_has_the_programs", "    def test_a_started_job", '''    def test_the_code_copy_has_the_program_and_nothing_else(self):
        pw = self.submitted()
        self.assertEqual([str(p.relative_to(pw / "code")) for p in (pw / "code").rglob("*") if p.is_file() and ".git/" not in str(p)], ["nd-unfolding/moved_pass/check_moved.py"])

''')
    one(', "made records.json" in r.stdout), (3, True, True, True)', '), (3, True, True)')
    one("TOO LONG work/logs/build.log: 2600000 bytes", "TOO LONG work/check.json: 3200000 bytes")
    one('r.stdout.count("long line of the compiler")', 'r.stdout.count("made check.json")')
    one('for x in ("work/logs", "work", "tmp"):', 'for x in ("work", "tmp"):')
    one('        refused("the environment is not",', '        refused("1L\'s file is not the first run\'s", ROOT_SHA="0" * 64)\n        refused("the environment is not",')
    one('({"USED": "10099.85"}', '({"USED": "10099.87"}')                     # half of what is left must cover 0.07 node-hours
    one('({"T_CPU": "18"}', '({"T_CPU": "36"}')
    one('({"T_MEM": "32G"}', '({"T_MEM": "64G"}')
    cut("    def test_nothing_is_generated_without_a_commit", "    @unittest.skipUnless")
    one('("nd-unfolding/moved_pass/run_moved.py", "nd-unfolding/moved_pass/moved_dump.cpp", "nd-unfolding/moved_pass/check_moved.py")', '("nd-unfolding/moved_pass/check_moved.py",)')
    cut("    def test_the_files(self):", "    def test_the_charge", '''    def test_the_files(self):
        """The first package's configuration, and its 187 saved files with 1L's file in place of the event files."""
        self.assertEqual(MK.made()["config.json"], (PKG.parent / "movedpass-20261226/config.json").read_bytes())
        c = json.loads(MK.made()["config.json"])
        rows = [ln.split("\\t") for ln in MK.files().decode().splitlines()]
        self.assertEqual((len(rows), {p for p, _ in rows} - set(c["sha256"])), (188, {MK.ROOT_FILE}))
        self.assertEqual(len(c["sha256"]), 187)
        self.assertEqual(dict(rows)[MK.ROOT_FILE], str(MK.ROOT_SIZE))
        job = (PKG / "job.sh").read_text()
        self.assertEqual((job.count(f"\\nROOT_FILE={MK.ROOT_FILE} "), job.count(f"\\nROOT_SHA={MK.ROOT_SHA}\\n")), (1, 1))

''')
    one('(PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh")) + MK.tail(b"x\\n").decode()', '(PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh"))')
    one('(REPO / "nd-unfolding/moved_pass/run_moved.py").read_text()', '(REPO / "nd-unfolding/moved_pass/check_moved.py").read_text()')
    one("MK.S.REPO", "MK.M.S.REPO")
    m = types.ModuleType("movedcmp_tests")
    m.__file__ = str(Path(__file__).resolve())
    sys.modules[m.__name__] = m
    exec(compile(s, str(OLD), "exec"), m.__dict__)
    return m


A = adapted()
Remote, Generated, Launcher = A.Remote, A.Generated, A.Launcher

if __name__ == "__main__":
    unittest.main()
