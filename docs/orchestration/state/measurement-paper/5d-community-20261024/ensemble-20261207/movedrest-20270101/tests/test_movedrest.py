"""Tests of movedrest-20270101 (local; no NERSC, no real event).
    python3 -B tests/test_movedrest.py [-v]

The first package's tests, with the edits below: its login step, job, fetch and launcher run on a made-up scratch folder with stub Slurm commands and a real sparse clone.
New here: one period that fails, the comparison of all twelve periods, and 1L's file."""
import sys
import types
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
OLD = PKG.parent / "movedpass-20261226/tests/test_movedpass.py"
# stands for run_moved.py (CONFIG WORK PERIOD) and for check_moved.py (CONFIG OUT PERIOD=FILE ...)
PROGRAM = '''PROGRAM = \'\'\'import json, os, sys
from pathlib import Path
json.loads(Path(sys.argv[1]).read_text())
every = "=" in sys.argv[3]
name = "all" if every else sys.argv[3]
with open(os.environ["T"] + "/calls", "a") as fh:
    fh.write(" ".join(["check" if every else "program", *sys.argv[1:], "|", *(os.environ.get(k, "unset") for k in ("TMPDIR", "MINERVA_PREFIX", "CODEX_HOME", "PYTHONPATH"))]) + "\\\\n")
print(f"printed by {name}")
bad = name in os.environ.get("BAD", "").split()
if every:
    Path(sys.argv[2]).write_text("made check-all.json\\\\n")
else:
    work = Path(sys.argv[2])
    (work / f"{name}.root").write_text("VALUE")
    (work / f"logs/{name}.log").write_text(f"moved_dump {name}\\\\n")
    for n in ("records.json", "headers.sha256", "moved_dump", "logs/build.log", *(() if bad else ("check.json",))):
        (work / n).write_text(f"made {name}/{n}\\\\n")
    if os.environ.get("LONG") == name:
        (work / "logs/build.log").write_text("long line of the compiler\\\\n" * 100000)
if os.environ.get("TOUCH"):
    open(os.environ["TOUCH"], "a").write("#")
sys.exit(2 if bad else 0)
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
    s = s.replace("movedpass", "movedrest").replace("MOVEDPASS", "MOVEDREST")
    one("01:30:00", "04:00:00", 2)
    one("T_CPU:-16", "T_CPU:-56")
    one("T_MEM:-29G", "T_MEM:-104G")
    one("-c 16 --mem=29G", "-c 56 --mem=104G")
    one("*/run_moved.py*)", "*/run_moved.py*|*/check_moved.py*)")
    one('(self.d / "program.py").write_text(PROGRAM)\n', '(self.d / "program.py").write_text(PROGRAM)\n        (self.d / "1L.root").write_text("VALUE")\n')
    one('''        return self.sh(src, str(pw), SLURM_JOB_ID="777"''', '''        src = subst(src, (f"\\nROOT_FILE={MK.ROOT_FILE} ", f"\\nROOT_FILE={self.d}/1L.root "), (f"\\nROOT_SHA={MK.ROOT_SHA}\\n", f"\\nROOT_SHA={env.pop('ROOT_SHA', sha(self.d / '1L.root'))}\\n"))
        return self.sh(src, str(pw), SLURM_JOB_ID="777"''')
    one('''self.assertEqual(self.calls()[2:], [f"program {pw}/config.json {pw}/work 1L | {pw}/tmp /opt/mnv unset /env"])''',
        '''e = f"| {pw}/tmp /opt/mnv unset /env"
        c = self.calls()[2:]
        self.assertEqual(sorted(c[:-1]), [f"program {pw}/config.json {pw}/work/{p} {p} {e}" for p in ELEVEN])
        self.assertEqual(c[-1], f"check {pw}/config.json {pw}/work/check-all.json 1L={self.d}/1L.root " + " ".join(f"{p}={pw}/work/{p}/{p}.root" for p in ELEVEN) + f" {e}")
        self.assertRegex(j.stdout, r"\\ncomparison of all 12 periods: rc 0, \\d+ s\\n")''')
    one(r'KiB in code\nMOVEDREST rc=0 "', r'KiB in code, \d+ files and folders\nMOVEDREST rc=0 "')
    one("(pw / \"products.sha256\").read_text().splitlines()), 5)", "(pw / \"products.sha256\").read_text().splitlines()), 56)")
    one('"\\nmade records.json\\n", "\\nmade check.json\\n", "\\nmade headers.sha256\\n", "\\nmoved_dump 1L\\n", "\\nsetup\\n", "\\nwork/1L.root 5 bytes\\n"',
        '"\\nsetup\\n", "\\nprinted by all\\n", "\\nmade check-all.json\\n", *(x for p in ELEVEN for x in (f"\\nprinted by {p}\\n", f"\\nmade {p}/records.json\\n", f"\\nmade {p}/check.json\\n", '
        'f"\\nmade {p}/headers.sha256\\n", f"\\nmade {p}/logs/build.log\\n", f"\\nmoved_dump {p}\\n", f"\\nwork/{p}/{p}.root 5 bytes\\n"))')
    one("self.assertEqual(self.job(pw).returncode, 2)     # the job itself never runs twice", 'again = self.job(pw)     # the job itself never runs twice\n        self.assertEqual((again.returncode, "STOP mkdir under " in again.stdout), (2, True))')
    one('str(pw / "config.json"), str(pw), "1L"]', 'str(pw / "config.json"), str(pw), "1M"]')
    cut("    def test_a_failed_program_is_shown", "    def test_a_long_log_is_cut", '''    def test_a_period_that_fails_stops_only_itself(self):
        """The others run to their end and are shown; the twelve aren't compared, and the job isn't good."""
        for bad in ("1A", "1F 1P"):
            pw = self.submitted()
            j = self.job(pw, BAD=bad)
            self.assertEqual((j.returncode, "MOVEDREST rc=1 " in j.stdout, "comparison of all 12 periods: not made" in j.stdout), (1, True, True), j.stdout[-900:])
            self.assertEqual([ln for ln in j.stdout.splitlines() if ln.startswith("period ")], [f"period {p}: rc {2 if p in bad.split() else 0}" for p in ELEVEN])
            c = self.calls()
            self.assertEqual((sum(x.startswith("program ") for x in c), sum(x.startswith("check ") for x in c)), (11, 0))
            r = self.ended(pw, j)
            self.assertEqual(r.returncode, 3)
            for p in ELEVEN:
                self.assertEqual((f"MISSING work/{p}/check.json" in r.stdout, f"\\nmade {p}/check.json\\n" in r.stdout, f"\\nmade {p}/records.json\\n" in r.stdout), (p in bad.split(), p not in bad.split(), True), p)
            self.assertIn("MISSING work/check-all.json", r.stdout)
            self.assertIn("  1M/1M.root\\n", r.stdout)
            self.clear()

    def test_the_twelve_together_can_fail(self):
        pw = self.submitted()
        j = self.job(pw, BAD="all")
        self.assertEqual((j.returncode, "comparison of all 12 periods: rc 2, " in j.stdout, "MOVEDREST rc=2 " in j.stdout), (2, True, True), j.stdout[-900:])
        r = self.ended(pw, j)
        self.assertEqual((r.returncode, "\\nmade check-all.json\\n" in r.stdout, "MISSING" in r.stdout), (0, True, False))     # Slurm's record, here a good one, is what makes it 3

''')
    one('LONG="1"', 'LONG="1M"')
    one("TOO LONG work/logs/build.log", "TOO LONG work/1M/logs/build.log")
    one('for x in ("work/logs", "work", "tmp"):', 'for x in ("work", "tmp"):')
    one('        refused("the environment is not",', '        refused("1L\'s file is not the first run\'s", ROOT_SHA="0" * 64)\n        refused("the environment is not",')
    one('({"USED": "10099.85"}', '({"USED": "10098.3"}')                     # half of what is left must cover 0.9 node-hours
    one('({"KIB": "21472739329"}', '({"KIB": "21469593601"}')
    one('({"FILES": "9999001"}', '({"FILES": "9997001"}')
    one('({"T_CPU": "18"}', '({"T_CPU": "58"}')
    one('({"T_MEM": "32G"}', '({"T_MEM": "106G"}')
    one('({"T_TL": "02:00:00"}', '({"T_TL": "05:00:00"}')
    one('"== FILE work/check.json" in r.stdout', '"== FILE work/check-all.json" in r.stdout')
    cut("    def test_nothing_is_generated_without_a_commit", "    @unittest.skipUnless")
    cut("    def test_the_files(self):", "    def test_the_library", '''    def test_the_files(self):
        """The first package's configuration; its 187 saved files, the event files of all periods but 1L, and 1L's file from the first run."""
        self.assertEqual(MK.made()["config.json"], (PKG.parent / "movedpass-20261226/config.json").read_bytes())
        c = json.loads(MK.made()["config.json"])
        self.assertEqual(sorted(ELEVEN + ["1L"]), c["periods"])
        rows = [ln.split("\\t") for ln in MK.files().decode().splitlines()]
        events = [e for p in ELEVEN for e in (REPO / f"2d-unfolding/playlist_manifests/{p}_MC.txt").read_text().split()]
        self.assertEqual((len(rows), len(c["sha256"]), len(events), len(set(events))), (671, 187, 483, 483))
        self.assertEqual(sorted(p for p, _ in rows), sorted([*c["sha256"], *events, MK.ROOT_FILE]))
        self.assertEqual((dict(rows)[MK.ROOT_FILE], sum(n != "-" for _, n in rows)), (str(MK.ROOT_SIZE), 176))
        job = (PKG / "job.sh").read_text()
        self.assertEqual((job.count(f"\\nROOT_FILE={MK.ROOT_FILE} "), job.count(f"\\nROOT_SHA={MK.ROOT_SHA}\\n")), (1, 1))

''')
    one("        c = MK.config()\n        for mode", "        c = MK.M.config()\n        for mode")
    one("MK.tail(b", "MK.M.tail(b")
    one("MK.S.REPO", "MK.M.S.REPO")
    one("MK.PERIODS", "MK.M.PERIODS")
    one("OLD = 10 ** 18\n", "OLD = 10 ** 18\nELEVEN = (PKG / 'periods.txt').read_text().split()\n")
    m = types.ModuleType("movedrest_tests")
    m.__file__ = str(Path(__file__).resolve())
    sys.modules[m.__name__] = m
    exec(compile(s, str(OLD), "exec"), m.__dict__)
    return m


A = adapted()
Remote, Generated, Launcher = A.Remote, A.Generated, A.Launcher

if __name__ == "__main__":
    unittest.main()
