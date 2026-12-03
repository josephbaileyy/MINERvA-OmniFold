"""Offline tests of b3-run11-reads.sh's filter (RULINGS-A2.md, round 16, B3 run 11: the reads fetch).

The remote program is taken from the script's heredoc and run locally on fixtures. Its digest set is filled with
FLUXU's directory only, a path committed code names, never cov2d's list (its block's contents, cov2d's 39 digests
or the placeholder, are replaced whole). The record path is pointed at a fixture,
and O_NOATIME (absent on macOS) is looked up with getattr; nothing else in the program changes. The mutant class
deletes the residual pass (cov2d's fix for a path glued to another character) and checks that the glued tests fail.

Run: python3 -B -m unittest -v test_b3_run11_reads   (from this directory)
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "b3-run11-reads.sh"
FLUXU_DIR = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux"
FLUXU = FLUXU_DIR + "/flux_integral_universes_MEFHC.root"
RESIDUAL = "        v = RUN.sub(residual, v)\n"
REPO = HERE.parents[7]
RUNNER = HERE.parent / "pg-replay-g2111a.py"
DRIVER = REPO / "3d-unfolding/genie/pg_replay.sh"


def producer_path():
    """The record's path as the producers write it: the runner's REPLAY_PARENT and replay-<stamp> dir, its --workdir
    subdirectory for pg_replay.sh, and pg_replay.sh's R=$2 and reads-check --out name. Each piece must occur once."""
    run = RUNNER.read_text()
    drv = DRIVER.read_text()
    parent = re.findall(r'^REPLAY_PARENT = "([^"]+)"$', run, re.M)
    stamp = re.findall(r'w = os\.path\.join\(parent, f"replay-\{stamp\}"\)', run)
    sub = re.findall(r'"--workdir", os\.path\.join\(w, "([^"]+)"\)', run)
    rset = re.findall(r'^R=\$2$', drv, re.M)
    usage = re.findall(r'^\[ "\$1" = "--workdir" \]', drv, re.M)
    out = re.findall(r'--out "\$R/(reads_check_makeflux\.json)"', drv)
    for name, hits in (("REPLAY_PARENT", parent), ("replay-<stamp>", stamp), ("--workdir", sub), ("R=$2", rset),
                       ("usage", usage), ("--out", out)):
        assert len(hits) == 1, (name, hits)
    return f'P = "{parent[0]}/" + REPLAY + "/{sub[0]}/{out[0]}"'


def fetch_path_matches(text):
    return text.count(producer_path() + "\n") == 1


def remote(text=None):
    """The heredoc's program, with the test digest, the fixture path and the O_NOATIME lookup."""
    text = SCRIPT.read_text() if text is None else text
    body = text.split("<<'REMOTE'\n", 1)[1].rsplit("\nREMOTE\n", 1)[0] + "\n"
    digest = hashlib.sha256(FLUXU_DIR.encode()).hexdigest()
    block = re.compile(r'(PROTECTED_SHA256 = frozenset\("""\n)(.*?)(\n""".split\(\)\))', re.S)
    assert len(block.findall(body)) == 1
    body = block.sub(lambda m: m.group(1) + digest + m.group(3), body)    # cov2d's digests, or the placeholder
    for a, b in (('P = "/pscratch/sd/j/josephrb/covfix-pg/" + REPLAY + '
                 '"/run/reads_check_makeflux.json"', 'P = os.environ["TESTP"]'),
                 ("os.O_NOATIME", 'getattr(os, "O_NOATIME", 0)')):
        assert body.count(a) == 1, a
        body = body.replace(a, b)
    return body


class Filter(unittest.TestCase):
    program = None

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="b3r11-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / "remote.py").write_text(self.program or remote())

    def run_on(self, rec, raw=None):
        f = self.tmp / "rc.json"
        f.write_text(raw if raw is not None else json.dumps(rec))
        env = {"TESTP": str(f), "REPLAY": "replay-20261203T152028Z", "PATH": "/usr/bin:/bin"}
        p = subprocess.run([sys.executable, "-I", "-S", "-B", str(self.tmp / "remote.py")], capture_output=True,
                           text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def scrubbed(self, problems, sample=()):
        rc, out = self.run_on({"pass": False, "problems": list(problems), "failed_outside_sample": list(sample)})
        self.assertEqual(rc, 0, out)
        body = out.split("-- begin\n", 1)[1].split("-- end", 1)[0]
        counts = json.loads(re.search(r"== redacted (\{.*\})", out).group(1))
        return json.loads(body), counts, out

    def assertNoFluxu(self, out):
        self.assertNotIn("baseline_flux", out)
        self.assertNotIn("MEFHC", out)


class Cases(Filter):
    def test_earlier_cases(self):
        rec, counts, out = self.scrubbed(
            [f"unlisted: read {FLUXU}", "unlisted: stat /global/homes/j/josephrb/.cache/matplotlib",
             "unlisted: read /pscratch/sd/j/josephrb/x/cov2d_thing.root", "unresolved: openat of 'a/b/c.root'",
             "unresolved: openat of 'single.txt'",
             "reads-program: the trace's first program is not python3 (/usr/bin/env)"],
            [FLUXU_DIR, "/usr/lib/x.so", "../MINERvA-OmniFold/2d-unfolding/baseline_flux/x", "lib/cov2d.so",
             "plain.txt"])
        self.assertEqual(rec["problems"], [
            "unlisted: read <protected>", "unlisted: stat /global/homes/j/josephrb/.cache/matplotlib",
            "unlisted: read <banned>", "unresolved: openat of '<relative>'", "unresolved: openat of 'single.txt'",
            "reads-program: the trace's first program is not python3 (/usr/bin/env)"])
        self.assertEqual(rec["failed_outside_sample"], ["<protected>", "/usr/lib/x.so", "<relative>", "<banned>",
                                                        "plain.txt"])
        self.assertEqual(counts, {"banned": 2, "protected": 2, "relative": 2})
        self.assertNoFluxu(out)

    def test_glued_forms_are_protected(self):
        for glue in ("x", "@", "~"):
            with self.subTest(glue):
                rec, counts, out = self.scrubbed([f"read {glue}{FLUXU} here"])
                self.assertEqual(rec["problems"], ["read <protected> here"])
                self.assertEqual(counts["protected"], 1)
                self.assertNoFluxu(out)

    def test_glued_after_the_ban_token_is_never_in_clear(self):
        rec, counts, out = self.scrubbed([f"read cov2d{FLUXU} here", f"read x/cov2d{FLUXU_DIR}/q"])
        for s in rec["problems"]:                            # redacted one way or the other, never in clear
            self.assertTrue("<banned>" in s or "<protected>" in s, s)
            self.assertNotIn("/pscratch", s)
        self.assertNoFluxu(out)

    def test_refusals(self):
        for raw, msg in (("[1]", "not an object"), ('"s"', "not an object"), ("{", "not JSON")):
            with self.subTest(raw):
                rc, out = self.run_on(None, raw=raw)
                self.assertNotEqual(rc, 0)
                self.assertIn(msg, out)
                self.assertNotIn("-- begin", out)
        prog = remote().replace(hashlib.sha256(FLUXU_DIR.encode()).hexdigest(), "")
        (self.tmp / "remote.py").write_text(prog)
        rc, out = self.run_on({"problems": []})
        self.assertNotEqual(rc, 0)
        self.assertIn("the protected digests are missing or malformed: nothing read", out)
        (self.tmp / "remote.py").write_text(remote())
        rc, out = self.run_on(None, raw="{" + " " * (1 << 20) + "}")
        self.assertNotEqual(rc, 0)
        self.assertIn("above the 1 MiB cap", out)


class ThePath(unittest.TestCase):
    """The fetch reads the file the replay writes (run 11's first fetch looked one level too high: no /run)."""

    def test_the_fetch_reads_what_the_replay_writes(self):
        self.assertEqual(producer_path(), 'P = "/pscratch/sd/j/josephrb/covfix-pg/" + REPLAY + '
                                          '"/run/reads_check_makeflux.json"')
        self.assertTrue(fetch_path_matches(SCRIPT.read_text()))

    def test_a_fetch_without_run_is_caught(self):          # the mutant: "/run" dropped
        text = SCRIPT.read_text()
        self.assertEqual(text.count('+ "/run/reads_check_makeflux.json"'), 1)
        self.assertFalse(fetch_path_matches(text.replace('+ "/run/reads_check_makeflux.json"',
                                                         '+ "/reads_check_makeflux.json"')))


class WithoutTheResidualPass(unittest.TestCase):
    """The mutant: the residual pass deleted. The glued tests must fail on it."""

    def test_the_glued_tests_kill_it(self):
        text = SCRIPT.read_text()
        self.assertEqual(text.count(RESIDUAL), 1)
        mutant = remote(text.replace(RESIDUAL, ""))

        class M(Cases):
            program = mutant
        res = unittest.TextTestRunner(stream=open(os.devnull, "w"), verbosity=0).run(
            unittest.defaultTestLoader.loadTestsFromName("test_glued_forms_are_protected", M))
        self.assertFalse(res.wasSuccessful())
        res = unittest.TextTestRunner(stream=open(os.devnull, "w"), verbosity=0).run(
            unittest.defaultTestLoader.loadTestsFromName("test_earlier_cases", M))
        self.assertTrue(res.wasSuccessful())             # the earlier cases never needed it


if __name__ == "__main__":
    unittest.main()
