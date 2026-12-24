"""Tests of joint139-setup-20261223 (local; no NERSC, no real input; needs numpy).
    python3 -B tests/test_joint139_setup.py [-v]

The login script runs for real on a fake pscratch, with stub Slurm commands and a real sparse clone of this checkout's HEAD with cone.txt's directories. The
setup file is runfile139.py's, with made-up input paths and without the generators' ratio files (test_runfile139.py and test_rfiles139.py test those)."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parents[1]


def load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


UNPACK = load("unpack_setup139", PKG / "unpack_setup139.py")
MK = load("mk_joint139_setup", PKG / "mk_joint139_setup.py")
REPO = MK.S.REPO
sys.path[:0] = [str(REPO / "docs/orchestration/fleet-power"), str(REPO / "nd-unfolding/joint139")]
import fleet_test_support as fts  # noqa: E402
import runfile139 as F  # noqa: E402
import setupjobs139 as J  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
PW = "joint139setup-20261229T010203Z"
STOPPED = "joint139setup-20261223T161311Z"
GIT = shutil.which("git")
GUARD = "(?!cov2d)[a-z0-9_]+"                                               # the names that cov2d's window guard and job register take (cov2d, 2026-12-23) ...
WINDOW = 128                                                                # ... and how many of them one window takes, all different
HEAD = subprocess.run([GIT, "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


class Remote(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.root = self.d / "ps", self.d / "root"
        for x in (self.ps, self.root):
            x.mkdir()
        # sbatch numbers the jobs from 701; squeue lists them as they were given, or as SQ says before any was submitted
        listed = r'''i=701; while read -r l; do n=$(sed 's/.* -J \([^ ]*\).*/\1/' <<< "$l"); N=$(sed 's/.* -N\([0-9]\).*/\1/' <<< "$l"); t=$(sed 's/.* -t \([^ ]*\).*/\1/' <<< "$l")
r=Dependency; e="$(sed 's/.*--dependency=\([^ ]*\).*/\1/' <<< "$l")(unfulfilled)"; [[ $l == *--hold* ]] && r=JobHeldUser e='(null)'
[ "${T_DEP:-0}" != "$i" ] || e='afterok:699(unfulfilled)'; echo "$i|$n|PENDING|${T_ACC:-m5425}|regular_1|$N|$t|$r|$e"; i=$((i + 1)); done < <(grep ^sbatch "$T/calls")'''
        for n, b in {"squeue": f'case "$*" in *" -j "*) {listed}; exit 0 ;; esac; printf x >> "$T/sq"; [ "$(wc -c < "$T/sq")" -lt "${{SQ_FROM:-1}}" ] || printf "%s" "${{SQ:-}}"; [ ! -f "$T/queue" ] || cat "$T/queue"',
                     "sacct": 'case "$*" in *" -j "*) : ;; *) printf "%s" "${SA:-}" ;; esac', "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch 19283522952  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; n=$(grep -c ^sbatch "$T/calls"); [ "${SIG:-0}" != "$n" ] || kill -TERM "$(cat "$T/pid")"; [ "${SBFAIL:-0}" != "$n" ] || exit 1; '
                               'echo "$((700 + n)) $(sed "s/.* -J \\([^ ]*\\).*/\\1/" <<< "$*") PENDING" >> "$T/queue"; [ "${SBLOST:-0}" != "$n" ] || exit 1; echo $((700 + n))',
                     "sleep": ":",
                     # as Slurm does it: one name, compared as a whole; it ends with 0 also if no job has that name
                     "scancel": 'echo "scancel $*" >> "$T/calls"; [ -z "${NOCANCEL:-}" ] || exit 1; shift 2; k=1; [ "$1" != -n ] || { k=2; shift; }\n'
                                'for x in "$@"; do awk -v k="$k" -v x="$x" \'$k != x\' "$T/queue" > "$T/q2"; cp "$T/q2" "$T/queue"; done', "scontrol": 'echo "scontrol $*" >> "$T/calls"; exit "${REL:-0}"',
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     "python": f'case "$3" in submit) shift; exec {sys.executable} -B {PKG}/tests/fake_setupjobs.py "$@" ;; esac; exec {sys.executable} "$@"'}.items():
            fake_bin(self.d, n, b)
        for f in ("a.npz", "b.npy"):
            (self.root / f).write_text(f)
        with mock.patch.object(F, "pinned", lambda doc: {f"{self.root}/a.npz": "0" * 64, f"{F.PSCRATCH}/{F.BKG}": "1" * 64}), \
                mock.patch.object(F.ratios139, "receipt_products", lambda: {r: "2" * 64 for f in F.ratios139.FILES.values() for r in f[1:3]}), \
                mock.patch.object(F.rfiles139, "affected", lambda *a: {"affected": [], "no_claim": False}), mock.patch.object(F.subprocess, "run", self.git), \
                mock.patch.object(F.rfiles139, "same_lists"), mock.patch.object(F, "unread", lambda *a: []), mock.patch.object(F, "SECOND", "cells139.json"):  # a committed file in place of the second lists
            s = F.setup("@PW@/code", "@PW@/run")
        s["pinned"] = {f"{self.root}/a.npz": "0" * 64, f"{self.root}/b.npy": "1" * 64} | {p: h for p, h in s["pinned"].items() if p.startswith("@PW@")}
        self.setup = (json.dumps(s, indent=1) + "\n").encode()
        path = self.d / "s.json"
        path.write_bytes(self.setup)
        self.plan = [f"{n}\tx" for n in J.Setup(path).slots()]

    def git(self, cmd, **k):
        """The checkout under test may have changes; the setup file's maker refuses those, which is tested elsewhere."""
        out = "" if "status" in cmd else HEAD + "\n"
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")

    def sh(self, src, *argv, out=subprocess.PIPE, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-c", 'echo $$ > "$T/pid"; exec bash -s "$@"', "x", *argv], input=src, stdout=out, stderr=subprocess.PIPE, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env}, text=True)

    def submit(self, edit=(), **env):
        src = MK.submit(self.setup, self.plan, HEAD).decode()
        return self.sh(subst(src, (f"\nP={P}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={REPO}\n"),
                             ("\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"\nPY={self.d}/bin/python\n"), *edit), "submit", **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^joint139setup-\d{8}T\d{6}Z$")
        return got

    def clear(self):
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        for f in ("calls", "sq", "queue"):
            (self.d / f).unlink(missing_ok=True)

    def test_the_submission(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        pw, calls = self.pw(), self.calls()
        self.assertEqual((len(self.plan), len(calls), calls[-1]), (14, 15, "scontrol release 701"))
        self.assertIn(" -J j139s_start ", calls[0])
        end = f"{pw}/setup.json {sha(pw / 'setup.json')}"
        self.assertTrue(all(c.endswith(f"{pw}/code/nd-unfolding/joint139/job139.sh {n.split()[0]} {end}") for c, n in zip(calls, self.plan)), calls[1])
        s = json.loads((pw / "setup.json").read_text())
        self.assertEqual((s["repo"], s["root"], s["commit"]), (f"{pw}/code", f"{pw}/run", HEAD))
        self.assertNotIn("@PW@", (pw / "setup.json").read_text())
        self.assertEqual([p for p in s["pinned"] if not Path(p).is_file()], [])           # the cone holds every file of ours that the setup file names
        self.assertIn(f"SUBMITTED jobs=14 PW={pw}", r.stdout)
        named = [re.search(" -J ([^ ]+) ", c)[1] for c in calls[:-1]]
        self.assertEqual((len(set(named)), [n for n in named if not re.fullmatch(GUARD, n)]), (14, []))
        self.assertEqual(re.findall(r"(?m)^(\d+)\|(.*)\|PENDING$", r.stdout), [(str(701 + i), n) for i, n in enumerate(named)])   # cov2d registers what Slurm was given

    def test_each_refusal_comes_before_any_job(self):
        cases = [({"SQ": "5 j139s_flux PENDING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING\n"}, "cov2d job is unended"),
                 ({"USED": "10090"}, "half the m5425 balance"), ({"FILES": "9995000"}, "the scratch room"), ({"SBATCH_QOS": "x"}, "Slurm input variable")]
        for env, why in cases:
            with self.subTest(why):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])
                self.clear()
        for name in (PW, STOPPED[:-1] + "0Z", STOPPED + "x"):
            for there in ((name,), (STOPPED, name)):
                for n in there:
                    (self.ps / n / "run/logs").mkdir(parents=True)
                    (self.ps / n / "run/logs/x.out").write_text("")
                r = self.submit()
                self.assertIn(f"another joint139setup run has already started: {self.ps}/{name}/run/logs/x.out\n", r.stdout)       # and it doesn't name the stopped one
                self.assertEqual((r.returncode, self.calls()), (2, []))
                self.clear()

    def test_the_stopped_run_of_23_december_is_the_only_one_that_may_be_there(self):
        logs = self.ps / STOPPED / "run/logs"
        logs.mkdir(parents=True)
        (logs / "j139s_start-63767953.out").write_text("STOP")
        before = sorted(str(p) for p in (self.ps / STOPPED).rglob("*"))
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr, self.calls()[-1]), (0, "", "scontrol release 701"), r.stdout[-1500:])
        self.assertEqual((len(list(self.ps.iterdir())), sorted(str(p) for p in (self.ps / STOPPED).rglob("*"))), (2, before))

    def test_what_stops_it_after_the_clone(self):
        for edit, env, why in (((("INODE_CAP=3500 ", "INODE_CAP=100 "),), {}, "over 100"), ((("NJOBS=14;", "NJOBS=15;"),), {}, "another number of jobs"),
                               ((), {"SQ": "5 j139s_start PENDING\n", "SQ_FROM": "2"}, "submitted meanwhile")):
            r = self.submit(edit, **env)
            self.assertEqual((r.returncode, why in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.clear()
        (self.root / "b.npy").unlink()
        r = self.submit()
        self.assertEqual((r.returncode, "1 missing" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
        self.clear()
        self.assertNotEqual(os.stat("/etc/passwd").st_uid, os.getuid())
        (self.root / "b.npy").symlink_to("/etc/passwd")                                    # there, but somebody else's
        r = self.submit()
        self.assertEqual((r.returncode, f"0 missing 1 of another owner {self.root}/b.npy\n" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])

    def test_a_broken_submission_is_cancelled(self):
        """No job is left, whether the submission wrote down its number or not."""
        keys = [n.split()[0] for n in self.plan]
        names = ["j139s_" + k.replace("-", "_") for k in keys]
        for env, made in (({"SBFAIL": "1"}, 0), ({"SBFAIL": "5"}, 4), ({"SBLOST": "5"}, 5), ({"SIG": "3"}, 14), ({"T_ACC": "m3246"}, 14), ({"T_DEP": "703"}, 14), ({"REL": "1"}, 14)):
            with self.subTest(env):
                r = self.submit(**env)
                stop = [c for c in self.calls() if c.startswith("scancel")]
                known = [str(701 + i) for i in range(made - ("SBLOST" in env))]
                self.assertEqual((r.returncode, "SUBMITTED jobs" in r.stdout, "cancelled: squeue lists no j139s_ job" in r.stdout), (2, False, True), r.stdout[-900:])
                self.assertEqual(stop, [f"scancel -u josephrb {' '.join(known)}"] * bool(known) + [f"scancel -u josephrb -n {n}" for n in names])
                self.assertEqual((self.d / "queue").read_text() if made else "", "")
                for k, j in zip(keys, known):
                    self.assertIn(f"{k}={j} ", r.stdout)                   # the numbers, for a clean-up by hand
                self.assertIn("cancelled: ", (self.pw() / "stopped.txt").read_text())
            self.clear()

    def test_a_cancel_that_fails_says_so(self):
        r = self.submit(SBFAIL="3", NOCANCEL="1")
        self.assertEqual((r.returncode, "NOT ALL CANCELLED, tell cov2d and the director: 701 j139s_start PENDING\n702 j139s_flux PENDING\n" in r.stdout, "cancelled: " in r.stdout), (2, True, False), r.stdout[-900:])

    def test_a_connection_that_breaks_during_the_submission(self):
        """Nobody reads the output any more after the third sbatch. Nothing is released, and no job is left."""
        r, w = os.pipe()

        def close_later():
            while len(self.calls()) < 3:
                time.sleep(0.02)
            os.close(r)
        t = threading.Thread(target=close_later)
        t.start()
        p = self.submit(out=w)
        os.close(w)
        t.join()
        self.assertEqual((p.returncode, (self.d / "queue").read_text(), [c for c in self.calls() if c.startswith("scontrol")]), (2, "", []))
        self.assertIn("cancelled: ", (self.pw() / "stopped.txt").read_text())

    def test_a_clone_that_is_not_the_frozen_commit_is_refused(self):
        real = "case \"$*\" in *'rev-parse HEAD'*) echo " + "1" * 40 + "; exit 0 ;; esac\n"
        for body in (real, "case \"$*\" in *'status --porcelain'*) echo ' M x'; exit 0 ;; esac\n", "case \"$*\" in *'sparse-checkout list'*) echo docs; exit 0 ;; esac\n"):
            fake_bin(self.d, "git", body + f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"')
            r = self.submit()
            self.assertEqual((r.returncode, "is not clean at" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.clear()

    def run_folder(self):
        pw = self.ps / PW
        (pw / "run/pilot").mkdir(parents=True), (pw / "run/logs").mkdir(), (pw / "run/tmp").mkdir()
        for f in UNPACK.NAMES:
            (pw / f).parent.mkdir(parents=True, exist_ok=True)
            (pw / f).write_text(f[-9:])
        (pw / "code/nd-unfolding/joint139").mkdir(parents=True)
        (pw / "code/nd-unfolding/joint139/setupjobs139.py").write_text("print('the report')\n")
        for f, t in (("setup.json", "{}"), ("run/pilot/a.npz", "abc"), ("run/start.json", "{}"), ("run/logs/x-1.out", "said\n"), ("run/tmp/t", "t")):
            (pw / f).write_text(t)
        return pw

    def fetch(self, *args):
        src = subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n"), ("\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"\nPY={self.d}/bin/python\n"))
        return self.sh(src, *args)

    def test_fetch_and_copy(self):
        pw = self.run_folder()
        r = self.fetch("fetch", PW)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        want = {f: sha(pw / f) for f in ("run/pilot/a.npz", "run/start.json", "setup.json", *UNPACK.NAMES)}
        self.assertEqual(dict(reversed(ln.split("  ")) for ln in r.stdout.splitlines() if re.match(r"[0-9a-f]{64}  ", ln)), want)
        for text in ("the report", "== LOG x-1.out bytes=5\nsaid", "files=83 bytes=727 ", *(f"HALF {g} 16 of 16" for g in J.G5)):
            self.assertIn(text, r.stdout)
        total = re.search(r"sha256=([0-9a-f]{64})", r.stdout)[1]
        self.assertEqual(total, hashlib.sha256("".join(f"{want[f]}  {f}\n" for f in sorted(want)).encode()).hexdigest())
        src = subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n"))
        tar = self.d / "s.out"
        with open(tar, "wb") as out:
            p = subprocess.run(["bash", "-s", "copy", PW, total], input=src.encode(), stdout=out, stderr=subprocess.PIPE)
        self.assertEqual(p.returncode, 0, p.stderr)
        with tarfile.open(tar) as t:
            self.assertEqual({m.name: hashlib.sha256(t.extractfile(m).read()).hexdigest() for m in t}, want)
        closed, half = self.d / "closed.tsv", self.d / "half"

        def unpack(tar, name, total=total):
            with mock.patch.object(UNPACK, "CLOSED", str(closed)), mock.patch.object(UNPACK, "HALF", str(half)), contextlib.redirect_stdout(io.StringIO()) as said:
                return UNPACK.main([str(tar), str(self.d / name), total]), said.getvalue()
        closed.write_text(f"must\t{half}-other\n")
        self.assertEqual((unpack(tar, "new")[0], half.exists()), (2, False))
        closed.write_text(f"if-there\t{half}\n")
        cut, body = self.d / "cut", tar.read_bytes()
        cut.write_bytes(body[:512 * 40])                                       # between two files: tar lists it without an error
        for bad, sum_ in ((cut, total), (tar, "0" * 64)):
            rc, said = unpack(bad, "new", sum_)
            self.assertEqual((rc, "not the list that was fetched" in said, half.exists(), (self.d / "new").exists()), (2, True, False, False), said)
        self.assertEqual(unpack(tar, "new")[0], 0)
        there = lambda d: {str(f.relative_to(d)): sha(f) for f in d.rglob("*") if f.is_file()}  # noqa: E731
        self.assertEqual((there(half), there(self.d / "new")), ({f: want[f] for f in UNPACK.NAMES}, {f: h for f, h in want.items() if f not in UNPACK.NAMES}))
        self.assertEqual(unpack(tar, "new2")[0], 2)                            # the closed folder is there already
        fake_bin(self.d, "tar", "exit 1")
        r = self.fetch("copy", PW, total)
        self.assertEqual((r.returncode, "FETCH-ERROR tar" in r.stderr), (3, True))
        (self.d / "bin/tar").unlink()
        (pw / "run/pilot/a.npz").write_text("abd")
        r = self.fetch("copy", PW, total)
        self.assertEqual((r.returncode, r.stdout, "not the one that was fetched" in r.stderr), (3, "", True))

    def test_a_copy_needs_all_half_files_and_a_stop_is_shown(self):
        pw = self.run_folder()
        (pw / UNPACK.NAMES[17]).unlink()
        (pw / "stopped.txt").write_text("STOP submit\nsubmitted: start=701\n")
        r = self.fetch("fetch", PW)
        for text in ("HALF genie_cv 15 of 16", "HALF gibuu_cv 16 of 16", "== STOPPED at the submission\nSTOP submit\nsubmitted: start=701\n"):
            self.assertIn(text, r.stdout)
        r = self.fetch("copy", PW, re.search(r"LIST .*sha256=([0-9a-f]{64})", r.stdout)[1])
        self.assertEqual((r.returncode, r.stdout, "79 of the 80" in r.stderr), (3, "", True))
        (pw / "code/nd-unfolding/joint139/setupjobs139.py").write_text("raise SystemExit(1)\n")
        r = self.fetch("fetch", PW)
        self.assertEqual((r.returncode, "FETCH-ERROR report" in r.stdout), (3, True))

    def test_the_half_files_are_the_lists(self):
        made = [f"run/{f}" for _, nodes in J.Setup(self.d / "s.json").slots().values() for steps in nodes for s in steps for f in s["products"] if "-half/" in f]
        self.assertEqual((sorted(made), len(made)), (sorted(UNPACK.NAMES), 80))

    def test_what_the_fetch_refuses(self):
        self.run_folder()
        for bad in ((), ("fetch",), ("fetch", "../x"), ("fetch", PW, "x"), ("copy", PW), ("copy", PW, "0" * 63), ("submit", PW), ("fetch", "small139" + PW[13:]), ("fetch", PW[:-2] + "9Z")):
            r = self.fetch(*bad)
            self.assertEqual((r.returncode, "STOP" in r.stdout + r.stderr), (2, True), bad)
        (self.ps / PW / "run/pilot/l.npz").symlink_to(self.root / "a.npz")
        self.assertIn("not plain files", self.fetch("fetch", PW).stdout)


class Generated(unittest.TestCase):
    def test_nothing_is_generated_without_a_commit(self):
        self.assertRaises(SystemExit, MK.in_a_clone, "")

    def test_the_generators_clone_has_the_banks_record(self):
        self.assertEqual(MK.BANK, str(Path(F.BANK).parent))

    @unittest.skipUnless(MK.C, "the frozen commit is not filled in yet")
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_joint139_setup.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(MK.C, "the frozen commit is not filled in yet")
    def test_the_real_jobs_names_pass_cov2ds_guard(self):
        keys = list(J.Setup(PKG / "setup.in.json").slots())
        names = [J.rounds.slurm_name("j139s", k) for k in keys]
        self.assertEqual([n for n in names if not re.fullmatch(GUARD, n)], [])
        self.assertEqual((len(set(names)), len(names) <= WINDOW), (len(keys), True))
        self.assertIn(f"JP=j139s_; NJOBS={len(names)};", (PKG / "submit_remote.sh").read_text())

    def test_nothing_deletes(self):
        own = MK.head("0" * 40, 14).decode() + "".join((PKG / f).read_text() for f in ("fetch_remote.sh", "submit_tail.sh"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod)\b", own))


class Launcher(unittest.TestCase):
    NAME = "connect_joint139setup.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("joint139setup-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        self.sent = {"submit_remote.sh": b"echo submit\n", "fetch_remote.sh": (PKG / "fetch_remote.sh").read_bytes()}
        for f, b in self.sent.items():
            (self.pkg / f).write_bytes(b)
        src = MK.connect(*self.sent.values()).decode()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CLOSED=f"{self.d}/closed.tsv", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "closed.tsv").write_text(f"must\t/home/agent/ibu-chi-data\nif-there\t{UNPACK.HALF}\n")
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        s = "a" * 64
        cases = [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                 (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", PW, "--check-only"), (0, self.sha, TOKEN, "copy", PW, s, "--check-only"),
                 *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("copy", PW), ("copy", PW, "x"), ("copy", PW, s, "x"), ("fetch", "small139" + PW[13:]), ("debug",)))]
        for rc, *args in cases:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        for rows in (f"must\t{UNPACK.HALF}\n", "must\t/home/agent/ibu-chi-data\n", f"must\t/home/agent/ibu-chi-data\n# if-there\t{UNPACK.HALF}\n"):
            (self.d / "closed.tsv").write_text(rows)
            r = self.go(self.sha, TOKEN, "copy", PW, s)
            self.assertEqual((r.returncode, "is not on the closed list" in r.stdout), (3, True), r.stdout)
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), (f"fetch {PW}", "fetch_remote.sh"), (f"copy {PW} {'a' * 64}", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), self.sent[f])


if __name__ == "__main__":
    unittest.main()
