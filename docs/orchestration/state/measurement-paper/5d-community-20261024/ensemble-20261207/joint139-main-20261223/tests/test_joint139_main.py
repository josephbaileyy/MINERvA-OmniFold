"""Tests of joint139-main-20261223 (local; no NERSC, no real input; needs numpy).
    python3 -B tests/test_joint139_main.py [-v]

The login script runs for real on a fake pscratch, with the stub Slurm commands of the setup runs' tests and a real sparse clone. What it clones is this checkout's
HEAD plus one commit with a made-up design, V and inputs.tsv. Four generators have no claim there, so the list is short; the full list has its own test."""
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG.parent / "joint139-setup-20261223/tests"))
import test_joint139_setup as T  # noqa: E402

MK, UNPACK = T.load("mk_joint139_main", PKG / "mk_joint139_main.py"), T.load("unpack_main139", PKG / "unpack_main139.py")
import rounds139 as Q  # noqa: E402

sha, REPO, PW = T.sha, T.REPO, "joint139main-20261231T010203Z"
G5 = Q.GENERATORS
PLACES = {"central/a.npz": "one/a.npz", "grids/b.npz": "two/deep/b.npz", "grids/c.npz": "two/c.npz"}


class Remote(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """HEAD plus the made-up frozen files, and the run file and plan that the package's generator makes from that commit."""
        td = tempfile.TemporaryDirectory()
        cls.addClassCleanup(td.cleanup)
        r = cls.repo = Path(td.name).resolve() / "repo"
        git = lambda *a, **k: subprocess.run([T.GIT, "-c", "user.name=t", "-c", "user.email=t@t.invalid", "-c", "core.hooksPath=/dev/null", *map(str, a)], check=True, capture_output=True, text=True, **k).stdout  # noqa: E731
        git("clone", "--quiet", "--shared", "--no-checkout", REPO, r)
        git("-C", r, "sparse-checkout", "set", "--cone", "--no-sparse-index", "--stdin", input=(PKG / "cone.txt").read_text())
        git("-C", r, "checkout", "--quiet", "--detach", T.HEAD)
        f = r / MK.FROZEN
        f.mkdir(parents=True, exist_ok=True)
        rows = {n: hashlib.sha256(n.encode()).hexdigest() for n in PLACES}
        (f / "design.json").write_text(json.dumps({"nulls": {g: {"no_claim": "x"} if i else {} for i, g in enumerate(G5)}, "inputs_sha256": {f"../inputs/{n}": h for n, h in rows.items()}}))
        (f / "inputs.tsv").write_text("".join(f"{h}\t{n}\t{PLACES[n]}\n" for n, h in rows.items()))
        (f / "shifts").mkdir(exist_ok=True)
        for n in ("V.npz", *(f"shifts/shifts-{g}.npz" for g in G5)):
            (f / n).write_text(n)
        git("-C", r, "add", "-f", "--sparse", MK.FROZEN)
        git("-C", r, "commit", "--quiet", "-m", "x")
        cls.commit = git("-C", r, "rev-parse", "HEAD").strip()
        cls.made = MK.in_a_clone(cls.commit, r)

    def setUp(self):
        with mock.patch.object(T.F, "setup", lambda *a: {"pinned": {}}), mock.patch.object(T.J, "Setup"):
            T.Remote.setUp(self)                                               # the stub commands
        T.fake_bin(self.d, "python", f'case "$3" in submit) shift; exec {sys.executable} -B {PKG}/tests/fake_rounds.py "$@" ;; esac; exec {sys.executable} "$@"')
        # a job that Slurm took although its submission was cut off, and that squeue lists only later
        T.fake_bin(self.d, "sleep", '[ -z "${LATE:-}" ] || [ "$1" != 5 ] || [ -f "$T/late" ] || { touch "$T/late"; echo "$LATE PENDING" >> "$T/queue"; }')
        run, self.plan = json.loads(self.made[0]), self.made[1]
        run["pinned"] = {f"{self.root}/a.npz": {"sha256": "0"}} | {p: h for p, h in run["pinned"].items() if p.startswith("@PW@")}
        self.run_ = run | {"uid": os.getuid()}
        for n, place in PLACES.items():
            p = self.ps / place
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(n)
            os.utime(p, (1e9, 1.1e9))

    sh, calls, git = T.Remote.sh, T.Remote.calls, T.Remote.git

    def submit(self, edit=(), **env):
        src = MK.submit((json.dumps(self.run_, indent=1) + "\n").encode(), self.plan, self.commit).decode()
        return self.sh(T.subst(src, (f"\nP={T.P}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n"),
                               ("\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"\nPY={self.d}/bin/python\n"), *edit), "submit", **env)

    def pw(self):
        got, = self.ps.glob("joint139main-*")
        self.assertRegex(got.name, r"^joint139main-\d{8}T\d{6}Z$")
        return got

    def clear(self):
        for x in self.ps.glob("joint139main-*"):
            shutil.rmtree(x)
        for f in ("calls", "sq", "queue", "late"):
            (self.d / f).unlink(missing_ok=True)

    def test_the_generated_run_file(self):
        run = json.loads(self.made[0])
        self.assertEqual((run["commit"], run["repo"], run["root"], run["design"], run["no_claim"], run["uid"]), (self.commit, "@PW@/code", "@PW@/run", f"@PW@/code/{MK.FROZEN}/design.json", list(G5[1:]), 112498))
        self.assertEqual((len(self.plan), self.plan[0]), (1 + 3 * 5 + 3 + 10 * 8, "start after nothing (on hold)"))
        self.assertLessEqual({f"@PW@/inputs/{n}" for n in PLACES}, set(run["pinned"]))
        self.assertRaises(SystemExit, MK.in_a_clone, "")

    def test_the_submission(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        pw, calls, n = self.pw(), self.calls(), len(self.plan)
        self.assertEqual((len(calls), calls[-1]), (n + 1, "scontrol release 701"))
        end = f"{pw}/run.json {sha(pw / 'run.json')}"
        self.assertTrue(all(c.endswith(f"{pw}/code/nd-unfolding/joint139/job139.sh {k.split()[0]} {end}") for c, k in zip(calls, self.plan)), calls[1])
        run = json.loads((pw / "run.json").read_text())
        self.assertNotIn("@PW@", (pw / "run.json").read_text())
        self.assertEqual([p for p in run["pinned"] if not Path(p).is_file()], [])          # the cone and inputs.tsv hold every file of ours that the run file names
        named = [re.search(" -J ([^ ]+) ", c)[1] for c in calls[:-1]]
        self.assertEqual((len(set(named)), [x for x in named if not re.fullmatch(T.GUARD, x)]), (n, []))
        self.assertEqual(re.findall(r"(?m)^(\d+)\|(.*)\|PENDING$", r.stdout), [(str(701 + i), x) for i, x in enumerate(named)])    # cov2d registers what Slurm was given
        self.assertIn(f"SUBMITTED jobs={n} PW={pw}", r.stdout)
        self.assertEqual({str(p.relative_to(pw / "inputs")): (p.read_text(), oct(p.stat().st_mode)[-3:]) for p in (pw / "inputs").rglob("*") if p.is_file()}, {x: (x, "400") for x in PLACES})
        self.assertEqual({(self.ps / p).stat().st_atime for p in PLACES.values()}, {1e9})                    # reading them left no trace
        design = (Path(run["design"]), pw / "code")
        self.assertTrue(all((design[1] / x).resolve() == pw / "inputs" / x[10:] for x in json.loads(design[0].read_text())["inputs_sha256"]))

    def test_an_input_that_is_wrong_stops_it_before_any_job(self):
        one = self.ps / PLACES["grids/b.npz"]
        cases = {"is not the committed product": lambda: one.write_text("other"), "STOP the inputs": one.unlink, "Operation not permitted": lambda: (one.unlink(missing_ok=True), one.symlink_to("/etc/passwd")),
                 "is not number 5": lambda: (one.unlink(), one.write_text("grids/b.npz"), self.run_.update(uid=5))}
        for why, spoil in cases.items():
            with self.subTest(why):
                spoil()
                r = self.submit()
                self.assertEqual((r.returncode, why in r.stdout + r.stderr, "STOP the inputs" in r.stdout, self.calls()), (2, True, True, []), r.stdout[-600:] + r.stderr)
                self.clear()

    def test_a_run_that_is_there_already_stops_it(self):
        for env, why in (({"SQ": "5 j139_round1_finish_1 PENDING\n"}, "is queued or running"), ({"SQ": "5 j139_start PENDING\n", "SQ_FROM": "2"}, "submitted meanwhile"), ({"USED": "9700"}, "half the m5425 balance")):
            r = self.submit(**env)
            self.assertEqual((r.returncode, why in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.clear()
        for name in (PW, "joint139main-20261223T161311Z"):                      # the second has the date of the setup's stopped run, which only the setup lets pass
            (self.ps / name / "run/logs").mkdir(parents=True)
            (self.ps / name / "run/logs/x.out").write_text("")
            self.assertRegex(self.submit().stdout, "run has (already )?started")
            self.clear()

    def test_a_broken_submission_is_cancelled(self):
        """By the numbers, and by name only the one job whose number may be lost. The first job, on hold, goes last. None is left."""
        names, n = ["j139_" + k.split()[0].replace("-", "_").lower() for k in self.plan], len(self.plan)
        for env, made, written in (({"SBFAIL": "1"}, 0, 0), ({"SBFAIL": "5"}, 4, 4), ({"SBLOST": "5"}, 5, 4), ({"T_DEP": "703"}, n, n)):
            with self.subTest(env):
                r = self.submit(**env)
                self.assertEqual((r.returncode, "SUBMITTED jobs" in r.stdout, "cancelled: squeue lists no j139_ job" in r.stdout), (2, False, True), r.stdout[-900:])
                known = " ".join(str(701 + i) for i in range(1, written))
                self.assertEqual([c for c in self.calls() if c.startswith("scancel")], [f"scancel -u josephrb {known}"] * bool(known) + [f"scancel -u josephrb -n {x}" for x in names[written:written + 1]]
                                 + ["scancel -u josephrb 701"] * bool(written))
                self.assertEqual((self.d / "queue").read_text() if made else "", "")
                self.assertIn("cancelled: ", (self.pw() / "stopped.txt").read_text())
            self.clear()

    def test_a_job_that_shows_up_late_is_cancelled_too(self):
        late = "705 j139_" + self.plan[4].split()[0].replace("-", "_").lower()
        r = self.submit(SBFAIL="5", LATE=late)
        self.assertEqual((r.returncode, "cancelled: squeue lists no" in r.stdout, (self.d / "queue").read_text(), (self.d / "late").exists()), (2, True, "", True), r.stdout[-900:])
        self.assertEqual([c for c in self.calls() if c.startswith("scancel")], ["scancel -u josephrb 702 703 704", f"scancel -u josephrb -n {late.split()[1]}", "scancel -u josephrb 705", "scancel -u josephrb 701"])

    def test_a_cancel_that_fails_leaves_the_first_job_on_hold(self):
        for env in ({"NOCANCEL": "1"}, {"SQFAIL": "1"}):
            with self.subTest(env):
                real = (self.d / "bin/squeue").read_text()
                (self.d / "bin/squeue").write_text(real.replace("#!/bin/bash\n", '#!/bin/bash\n[ -z "${SQFAIL:-}" ] || ! grep -q ^scancel "$T/calls" 2>/dev/null || exit 1\n', 1))
                r = self.submit(SBFAIL="5", **env)
                (self.d / "bin/squeue").write_text(real)
                self.assertEqual((r.returncode, "cancelled: squeue lists no" in r.stdout, "The first job, 701, was left on hold" in r.stdout), (2, False, True), r.stdout[-900:])
                self.assertNotIn("scancel -u josephrb 701", self.calls())
                self.assertIn("701 j139_start", (self.d / "queue").read_text())
                self.assertIn("NOT ALL CANCELLED", (self.pw() / "stopped.txt").read_text())
            self.clear()

    def test_the_cancel_ends_before_it_is_killed(self):
        """The limits of its commands and its waits, all used up, against the time between TERM and KILL."""
        c = MK.CANCEL.decode()
        body = c[c.index("cancel() {"):]
        look = int(re.search(r"KILL (\d+) squeue", c)[1])
        first, second = (sum(map(int, x.split())) for x in re.findall(r"for n in ([\d ]+); do", body))
        ids, name, more, last = map(int, re.findall(r"KILL (\d+) scancel", body))
        self.assertEqual((ids, name, more, last, look), (20, 10, 10, 10, 10))
        longest = ids + name + first + 4 * (look + more) + last + second + 2 * look
        self.assertLess(longest + 20, int(re.search(rb"timeout -k (\d+) \d+ nice -n 19 bash -s submit", MK.connect(b"x", MK.fetch()))[1]))

    def test_the_whole_list(self):
        """With a claim for every generator: 314 jobs, and the names that cov2d has."""
        names = [Q.slurm_name("j139", n) for n, _ in Q.slots([])]
        self.assertEqual((len(names), len(set(names)), [n for n in names if not re.fullmatch(T.GUARD, n)]), (314, 314, []))
        tail, = [ln for ln in MK.submit(b"{}\n", self.plan, "0" * 40).decode().splitlines() if ln.startswith("NAMES=$(")]
        plan = "".join(f"{n} after {','.join(b) or 'nothing (on hold)'}\n" for n, b in Q.slots([]))
        p = subprocess.run(["bash", "-c", f'JP=j139_; plan=$(cat); {tail}\necho "$NAMES"'], input=plan, capture_output=True, text=True, check=True)
        self.assertEqual(p.stdout.split(), names)

    def test_nothing_deletes(self):
        own = MK.submit(b"{}\n", self.plan, "0" * 40).decode() + MK.fetch().decode()
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv)\b", own))

    # -- fetch and copy
    def folder(self):
        pw = self.ps / PW
        for f, t in (("run.json", "{}"), ("run/start.json", "{}"), ("run/work/cal/g/cal_g_s1.npz", "one"), ("run/work/cal/g/cal_g_s2.npz", "left over"), ("run/work/cal/g/started/cal_g_s1.7.0", "nid x"),
                     ("run/status/g-final.json", "SECRET"), ("run/logs/x-1.out", "said\n"), ("run/tmp/t", "t"), ("code/nd-unfolding/joint139/rounds139.py", "print('the report')\n")):
            (pw / f).parent.mkdir(parents=True, exist_ok=True)
            (pw / f).write_text(t)
        (pw / "run/cal/g").mkdir(parents=True)
        os.link(pw / "run/work/cal/g/cal_g_s1.npz", pw / "run/cal/g/cal_g_s1.npz")
        return pw

    def fetch(self, *args):
        return self.sh(T.subst(MK.fetch().decode(), (f"\nP={T.P}\n", f"\nP={self.ps}\n"), ("\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"\nPY={self.d}/bin/python\n")), *args)

    def test_fetch_copy_and_unpack(self):
        pw = self.folder()
        (pw / "stopped.txt").write_text("STOP submit\nsubmitted: " + "round10-genie_cv-5=70123456 " * 314)
        r = self.fetch("fetch", PW)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        files = ("run.json", "run/cal/g/cal_g_s1.npz", "run/start.json", "run/status/g-final.json", "run/work/cal/g/cal_g_s2.npz", "run/work/cal/g/started/cal_g_s1.7.0")
        want = {f: sha(pw / f) for f in files}
        self.assertEqual(dict(reversed(ln.split("  ")) for ln in r.stdout.splitlines() if re.match(r"[0-9a-f]{64}  ", ln)), want)
        self.assertEqual(("SECRET" in r.stdout, r.stdout.count("=70123456"), "the report" in r.stdout, "== LOG x-1.out bytes=5\nsaid" in r.stdout), (False, 314, True, True))
        total = re.search(r"LIST files=6 bytes=\d+ sha256=([0-9a-f]{64})", r.stdout)[1]
        src, tar = T.subst(MK.fetch().decode(), (f"\nP={T.P}\n", f"\nP={self.ps}\n")), self.d / "s.out"
        with open(tar, "wb") as out:
            p = subprocess.run(["bash", "-s", "copy", PW, total], input=src.encode(), stdout=out, stderr=subprocess.PIPE)
        self.assertEqual(p.returncode, 0, p.stderr)

        def unpack(tar, name, total=total):
            with contextlib.redirect_stdout(io.StringIO()) as said:
                return UNPACK.main([str(tar), str(self.d / name), total]), said.getvalue()
        cut = self.d / "cut"
        cut.write_bytes(tar.read_bytes()[:1024 * 3])                           # between two files: tar lists it without an error
        for bad, sum_ in ((cut, total), (tar, "0" * 64)):
            rc, said = unpack(bad, "new", sum_)
            self.assertEqual((rc, "not the list that was fetched" in said, (self.d / "new").exists()), (2, True, False), said)
        self.assertEqual(unpack(tar, "new")[0], 0)
        new = self.d / "new"
        self.assertEqual({str(f.relative_to(new)): sha(f) for f in new.rglob("*") if f.is_file()}, want)
        self.assertEqual(unpack(tar, "new")[0], 2)                             # it is there already
        (pw / "run/start.json").write_text("{1}")
        r = self.fetch("copy", PW, total)
        self.assertEqual((r.returncode, r.stdout, "not the one that was fetched" in r.stderr), (3, "", True))


class Launcher(T.Launcher):
    NAME = "connect_joint139main.sh"

    def setUp(self):
        with mock.patch.object(T, "MK", MK):
            super().setUp()

    def test_the_gates(self):
        s = "a" * 64
        cases = [(3, "0" * 64, T.TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                 (0, self.sha, T.TOKEN, "submit", "--check-only"), (0, self.sha, T.TOKEN, "fetch", PW, "--check-only"), (0, self.sha, T.TOKEN, "copy", PW, s, "--check-only"),
                 *((2, self.sha, T.TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", T.PW), ("copy", PW), ("copy", PW, "x"), ("debug",)))]
        for rc, *args in cases:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        (self.d / "closed.tsv").write_text("if-there\t/home/agent/ibu-chi-data\n")
        r = self.go(self.sha, T.TOKEN, "copy", PW, s)
        self.assertEqual((r.returncode, "is not on the closed list" in r.stdout), (3, True), r.stdout)
        self.assertEqual(self.go(self.sha, T.TOKEN, "submit", T_CERT="2500").returncode, 4)      # the certificate must outlast the longer login step
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        with mock.patch.object(T, "PW", PW):
            super().test_each_mode_sends_its_own_script_once()
        self.assertIn(f"exec timeout -k 180 {MK.SECONDS} nice -n 19 bash -s submit", (self.pkg / self.NAME).read_text())


class Generated(unittest.TestCase):
    @unittest.skipUnless(MK.C, "C is not filled in yet")
    def test_the_committed_files_are_the_generated_ones(self):
        for name, body in MK.generate().items():
            self.assertEqual((PKG / name).read_bytes(), body, name)


if __name__ == "__main__":
    unittest.main()
