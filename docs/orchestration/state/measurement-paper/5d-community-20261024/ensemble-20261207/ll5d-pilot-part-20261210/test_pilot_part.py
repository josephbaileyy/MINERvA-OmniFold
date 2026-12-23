"""Tests of the LL5D pilot part's package (make_pilot_part.py and the files it derives; DESIGN.md is the spec).

    python3 -B test_pilot_part.py

Nothing here touches NERSC. The driver is imported from the committed file; the launch package's gates are faked only
where they would read staged inputs, and the REAL ``run_ll5d_launch.pilot_part_gate`` judges the record the driver's
own ``run_waves`` writes.
"""
import argparse
import ast
import hashlib
import importlib.util
import inspect
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True

#: the package is inactive and is never relaunched; the files it was built on have changed since
RETIRED = ("retired 2026-12-22 (the director), KNOWN_ISSUES row 141: ll5d-launch-20261209 changed on 2026-12-12, "
           "connect_part.sh knows only the macOS stat, and s5n_pseudo.py now imports writer_temp.py")


def setUpModule():
    raise unittest.SkipTest(RETIRED)


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_pilot_part as mpp  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


rpp = load("run_pilot_part", HERE / "run_pilot_part.py")
rll = rpp.rll


def sha(b):
    return hashlib.sha256(b).hexdigest()


class UsedWorkDirs(unittest.TestCase):
    """The login STOPs on an existing PW ("STOP $PW exists"), so no mode may name a work dir a login already made."""

    def test_no_mode_names_a_used_work_dir(self):
        self.assertEqual({mpp.PW_SUBMIT, mpp.PW_SMOKE} & mpp.USED_PW, set())
        self.assertIn("ensemble-ll5d-pilot-part-smoke-20261210", mpp.USED_PW)
        self.assertIn("ensemble-ll5d-pilot-part-resmoke-20261211", mpp.USED_PW)
        self.assertIn("ensemble-ll5d-pilot-part-resmoke2-20261211", mpp.USED_PW)
        self.assertIn("ensemble-ll5d-pilot-part-resmoke3-20261211", mpp.USED_PW)
        login = (HERE / "login_part.sh").read_text()
        for pw in mpp.USED_PW:
            self.assertNotIn(pw, login)

    def test_the_generator_refuses_a_used_work_dir(self):
        old = mpp.PW_SMOKE
        try:
            mpp.PW_SMOKE = "ensemble-ll5d-pilot-part-smoke-20261210"
            with self.assertRaisesRegex(SystemExit, "already exists on pscratch"):
                mpp.build()
        finally:
            mpp.PW_SMOKE = old


class LoginRootsGate(unittest.TestCase):
    """The director's ruling (2026-12-11) after the re-smoke's login refused fix (a)'s {REF} root at pilot-c's checker
    (ll5d-pilot-part-run-20261211/smoke-20261211T111700Z/s.out:90): the LOGIN's own roots line, run on the GENERATED
    tables, passes; the package's checker admits {REF} for the data central only, on its expanded path."""

    @classmethod
    def setUpClass(cls):
        cls.out = mpp.build()
        cls.login = cls.out["login_part.sh"].decode()
        cls.doc = json.loads(cls.out["tables/pilot-part-members.json"])
        cls.line = [l for l in cls.login.splitlines() if "check_input_roots" in l and "|| stop" in l]
        cls.pscratch = [l[2:] for l in cls.login.splitlines() if l.startswith("P=/")]

    def run_line(self, d, pw, doc=None):
        f = Path(d) / "pilot-part-members.json"
        f.write_text(json.dumps(doc if doc is not None else self.doc))
        return subprocess.run(["bash", "-c", 'set -u; stop() { echo "STOP $*"; exit 2; }; W=$1; HPP=$2; PW=$3; PYL=$4; '
                               'shift 4; TF=("$@"); ' + self.line[0], "t", str(mpp.REPO), mpp.REL,
                               f"{self.pscratch[0]}/{pw}", sys.executable, str(f)],
                              capture_output=True, text=True, timeout=120)

    def check(self, d, ref_root, doc):
        f = Path(d) / "t.json"
        f.write_text(json.dumps(doc))
        return subprocess.run([sys.executable, "-I", "-B", str(HERE / "check_input_roots_p.py"), "--ref-root", ref_root,
                               str(f)], capture_output=True, text=True, timeout=120)

    def central(self, doc):
        rows = [a for a in doc["attempts"] if a["attempt"] == "data-central"]
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_the_login_runs_the_packages_checker_on_the_preflights_refs(self):
        self.assertEqual(len(self.line), 1, self.line)
        self.assertEqual(len(self.pscratch), 1)
        self.assertIn('"$W/$HPP/check_input_roots_p.py" --ref-root "$PW/refs" "${TF[@]}"', self.line[0])
        self.assertNotIn("$HC/check_input_roots.py", self.login)
        self.assertEqual(self.login.count('--refs "$PW/refs" "${RT[@]}"'), 1)      # the preflight's {REF}
        self.assertEqual(self.login.count('--dest "$PW/refs"'), 1)                  # pilot_refs.py fills it
        self.assertEqual(mpp.REF_ROOT, "$PW/refs")

    def test_the_logins_own_line_passes_the_generated_tables_in_both_modes(self):
        for pw in (mpp.PW_SMOKE, mpp.PW_SUBMIT):
            with self.subTest(pw=pw), tempfile.TemporaryDirectory() as d:
                r = self.run_line(d, pw)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn(f"(data-central also {{REF}} = {self.pscratch[0]}/{pw}/refs)", r.stdout)

    def test_pilot_cs_checker_refuses_these_tables_the_incident(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "pilot-part-members.json"
            f.write_text(json.dumps(self.doc))
            r = subprocess.run([sys.executable, "-I", "-B", str(mpp.PILOT_C / "check_input_roots.py"), str(f)],
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 1)
            self.assertIn("data-central: --input-root is", r.stdout)
            self.assertIn("'{REF}']", r.stdout)

    def test_the_checker_admits_ref_only_for_the_data_central_on_its_expanded_path(self):
        ref = f"/pscratch/sd/j/josephrb/{mpp.PW_SMOKE}/refs"
        stage = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"

        def variant(edit):
            doc = json.loads(json.dumps(self.doc))
            edit(doc)
            return doc

        def drop_ref(doc):
            c = self.central(doc)["cmd"]
            i = c.index("{REF}")
            del c[i - 1:i + 1]

        def ref_first(doc):
            c = self.central(doc)["cmd"]
            i = c.index("{REF}")
            del c[i - 1:i + 1]
            j = c.index("--input-root")
            c[j:j] = ["--input-root", "{REF}"]

        def literal(path):
            def f(doc):
                c = self.central(doc)["cmd"]
                c[c.index("{REF}")] = path
            return f

        def other_row(doc):
            row = json.loads(json.dumps(self.central(doc)))
            row["attempt"] = "data-other"
            doc["attempts"].append(row)

        def second_central(doc):         # read 8 M5: two entries claiming the data central's identity
            row = json.loads(json.dumps(self.central(doc)))
            row["member"] = "data-other"
            doc["attempts"].append(row)

        with tempfile.TemporaryDirectory() as d:
            r = self.check(d, ref, self.doc)
            self.assertEqual(r.returncode, 0, r.stdout)
            r = self.check(d, ref, variant(literal(ref)))          # the expanded path itself: the same root
            self.assertEqual(r.returncode, 0, r.stdout)
            for name, edit in (("no {REF}", drop_ref), ("{REF} first", ref_first),
                               ("another dir", literal(f"/pscratch/sd/j/josephrb/{mpp.PW_SUBMIT}/refs")),
                               ("{REF} on another row", other_row), ("a second data-central", second_central)):
                with self.subTest(case=name):
                    r = self.check(d, ref, variant(edit))
                    self.assertEqual(r.returncode, 1, r.stdout)
                    self.assertIn("REFUSED: input roots:", r.stdout)
            for bad in ("refs", "/", "//", f"/{ref}", f"{stage}/inputs/refs", stage, f"{ref}/", f"{ref}/../refs",
                        "/x/{REF}"):
                with self.subTest(ref_root=bad):
                    r = self.check(d, bad, self.doc)
                    self.assertEqual(r.returncode, 1, r.stdout)
                    self.assertIn("REFUSED", r.stdout)
            f = Path(d) / "t.json"
            r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "check_input_roots_p.py"), str(f)],
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 1)
            self.assertIn("REFUSED: usage", r.stdout)


class CheckRunsTheLoginGates(unittest.TestCase):
    """Register L06: `make_pilot_part.py --check` runs every committed-file login gate (login_gates), and the connect runs
    --check before a smoke connect. Advisory (the director, read 9): the NERSC login's own gates still fail closed."""

    def test_check_prints_every_login_gate_and_passes(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "make_pilot_part.py"), "--check"],
                           capture_output=True, text=True, timeout=900)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        gates = [l for l in r.stdout.splitlines() if l.startswith("login gate ")]
        self.assertEqual([g.split()[2] for g in gates], ["L1", "L2", "L3", "L4", "L5", "L6"])
        self.assertTrue(all(g.endswith(": PASS") for g in gates))
        self.assertEqual(r.stdout.splitlines()[-1], "CHECK PASS")

    def test_a_refusing_login_gate_fails_the_check(self):
        """Each gate replays the RENDERED login (read 8 M3): a defect in the login's own lines is refused here."""
        out = mpp.build()
        self.assertEqual(len(mpp.login_gates(out)), 6)
        login = out["login_part.sh"].decode()
        sums = login.split("<<'SUMS'\n", 1)[1].split("\nSUMS\n", 1)[0]
        job_row = [r for r in sums.splitlines() if r.endswith(f"  {mpp.REL}/sbatch_part.sh")]
        self.assertEqual(len(job_row), 1)
        roots = [l for l in login.splitlines() if "check_input_roots_p.py" in l and "|| stop" in l]
        self.assertEqual(len(roots), 1)
        roster = [l for l in login.splitlines() if l.startswith("ROSTER=")]
        self.assertEqual(len(roster), 1)
        cases = (
            ("L1", "FLUX_SCHEDULED=0; SEALED=", "FLUX_SCHEDULED=0; FLUX_SCHEDULED=2; SEALED="),
            ("L2", "TABLES=$PW/tables/part/pilot-part-members.json:$msha",
             "TABLES=$PW/tables/part/endpoints.json:$msha"),
            ("L2", roots[0], '"$PYL" -I -B "$W/$HC/check_input_roots.py" "${TF[@]}" '
                             '|| stop "the committed tables\' --input-root pairs"'),       # the re-smoke's line
            ("L3", '--ref-root "$PW/refs"', '--ref-root "$PW/other"'),
            ("L5", job_row[0], "0" * 64 + job_row[0][64:]),
            ("L6", roster[0], roster[0].rsplit(",", 1)[0]),
        )
        for gate, old, new in cases:
            with self.subTest(gate=gate, new=new[:60]):
                self.assertEqual(login.count(old), 1, old)
                bad = dict(out)
                bad["login_part.sh"] = login.replace(old, new).encode()
                with self.assertRaisesRegex(SystemExit, f"REFUSED: login gate {gate} "):
                    mpp.login_gates(bad)

    def test_the_re_smokes_refusal_is_reproduced_by_the_replay(self):
        out = mpp.build()
        login = out["login_part.sh"].decode()
        line = [l for l in login.splitlines() if "check_input_roots_p.py" in l and "|| stop" in l][0]
        bad = dict(out)
        bad["login_part.sh"] = login.replace(line, '"$PYL" -I -B "$W/$HC/check_input_roots.py" "${TF[@]}" '
                                                   '|| stop "the committed tables\' --input-root pairs"').encode()
        with self.assertRaises(SystemExit) as cm:
            mpp.login_gates(bad)
        self.assertIn("STOP the committed tables' --input-root pairs", str(cm.exception))
        self.assertIn("'{REF}']", str(cm.exception))

    def test_a_gate_refusal_fails_main_check(self):
        buf = io.StringIO()
        with mock.patch.object(mpp, "login_gates", side_effect=SystemExit("REFUSED: login gate L3 planted")), \
                mock.patch("sys.stdout", buf):
            self.assertEqual(mpp.main(["--check"]), 1)
        self.assertEqual(buf.getvalue().splitlines()[-2:], ["REFUSED: login gate L3 planted", "CHECK FAIL"])

    def test_a_producer_commit_must_be_an_ancestor_of_head(self):
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@invalid", GIT_COMMITTER_NAME="t",
                       GIT_COMMITTER_EMAIL="t@invalid", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")

            def git(*a):
                return subprocess.run(["git", "-C", d, *a], check=True, env=env, capture_output=True,
                                      text=True).stdout.strip()
            git("init", "-q")
            git("commit", "-q", "--allow-empty", "-m", "a")
            a = git("rev-parse", "HEAD")
            git("checkout", "-q", "-b", "side")
            git("commit", "-q", "--allow-empty", "-m", "side")
            side = git("rev-parse", "HEAD")
            git("checkout", "-q", "-")
            git("commit", "-q", "--allow-empty", "-m", "b")
            self.assertEqual(mpp.producer_ancestor(d, a), (None, ""))
            self.assertIn("neither an ancestor of HEAD nor on a remote-tracking ref", mpp.producer_ancestor(d, side)[0])
            self.assertIn("is not a commit", mpp.producer_ancestor(d, "0" * 40)[0])
            git("update-ref", "refs/remotes/origin/side", side)  # published outside HEAD's history: in the clone (read 10)
            why, note = mpp.producer_ancestor(d, side)
            self.assertIsNone(why)
            self.assertIn("outside HEAD's history, on refs/remotes/origin/side", note)

    def test_a_stop_in_a_subshell_and_a_skipped_roots_line_refuse(self):
        """read 9 M4: a STOP that does not end the replay, and a commented-out roots line"""
        out = mpp.build()
        login = out["login_part.sh"].decode()
        roots = [l for l in login.splitlines() if l.startswith('"$PYL" -I -B "$W/$HPP/check_input_roots_p.py" ')][0]
        first = 'pick() { awk -v f="$2" \'$2 == f {print $1}\' "$1"; }'
        for gate, old, new in (("L2", first, '( stop "planted in a subshell" ); true\n' + first),
                               ("L2", first, '( echo "STOP planted on stderr" >&2; exit 2 ); true\n' + first),
                               ("L2", first, "trap 'exit 7' EXIT\n" + first),     # sentinel printed, rc 7 (read 11 #3)
                               ("L2", roots, "# " + roots)):
            with self.subTest(new=new[:50]):
                self.assertEqual(login.count(old), 1, old)
                bad = dict(out)
                bad["login_part.sh"] = login.replace(old, new).encode()
                with self.assertRaisesRegex(SystemExit, f"REFUSED: login gate {gate}|REFUSED: login gate L3 the "):
                    mpp.login_gates(bad)

    def test_the_job_block_bounds_are_exact(self):
        out = mpp.build()
        login = out["login_part.sh"].decode()
        old = "JOB=$PW/job/sbatch_part.sh\n"
        self.assertEqual(login.count(old), 1)
        bad = dict(out)
        bad["login_part.sh"] = login.replace(old, old + "echo planted\n").encode()
        with self.assertRaisesRegex(SystemExit, "REFUSED: login gate L5 the job script's lines are not the four-line"):
            mpp.login_gates(bad)

    def test_the_replay_ignores_the_callers_bash_env(self):
        """read 9 M4: env -i with a fixed PATH; a BASH_ENV in the caller's environment is never read"""
        with tempfile.TemporaryDirectory() as d:
            mark = Path(d) / "ran"
            (Path(d) / "env.sh").write_text(f'touch "{mark}"\necho "STOP planted by BASH_ENV"\n')
            with mock.patch.dict(os.environ, {"BASH_ENV": f"{d}/env.sh", "ENV": f"{d}/env.sh"}):
                self.assertEqual(len(mpp.login_gates(mpp.build())), 6)
            self.assertFalse(mark.exists())


class ConnectRunsTheCheck(unittest.TestCase):
    """The connect's exit-9 gate (read 8 B1, read 9 B1): before a SMOKE connect, HEAD is M, the checkout is clean, the
    login, fetch and launcher are their pins here and at M, the login's bound rows hash here, and the generator's --check
    passes; a submit (bound to the smoke's M by exit 8) and a fetch skip it. A fake repo of symlinks to this checkout;
    M's three scripts are separate COPIES served by a fake git; fake ssh/pmset/ssh-keygen and a fake interpreter that
    can block until released. Driven to `check-only: no connect made`. macOS only (BSD stat in safe_dir); TMPDIR must
    sit under a private parent."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="pp-conn-")).resolve()
        self.M = "a" * 40
        self.repo = self.d / "repo"
        login = (HERE / "login_part.sh").read_text()
        self.bound = [r.split("  ", 1)[1] for r in login.split("<<'SUMS'\n", 1)[1].split("\nSUMS\n", 1)[0].splitlines()]
        for rel in (*self.bound, f"{mpp.REL}/login_part.sh", f"{mpp.REL}/fetch_part.sh"):
            (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
            if not (self.repo / rel).exists():
                (self.repo / rel).symlink_to(mpp.REPO / rel)
        self.pkg = self.repo / mpp.REL
        src = (HERE / "connect_part.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        bindir = self.d / "bin"
        bindir.mkdir()
        for k, v in dict(SSH=f"{bindir}/ssh", PMSET=f"{bindir}/pmset", LOCK=f"{self.d}/window.lock",
                         CERT=f"{self.d}/cert.pub", SNAPROOT=f"{self.d}/priv/snap", PYC=f"{bindir}/pyc",
                         OUTROOT=f"{self.d}/out", GIT=f"{bindir}/git", CAFF='""', REPOROOT=str(self.repo)).items():
            blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
            self.assertEqual(n, 1, k)
        self.src = src[:b0] + blk + src[b1:]
        (self.pkg / "connect_part.sh").write_text(self.src)
        self.sha = hashlib.sha256(self.src.encode()).hexdigest()
        self.mt = self.d / "at-M"                    # M's blobs: copies, independent of the checkout's files
        for name in ("login_part.sh", "fetch_part.sh", "connect_part.sh"):
            (self.mt / mpp.REL).mkdir(parents=True, exist_ok=True)
            (self.mt / mpp.REL / name).write_bytes((self.pkg / name).read_bytes())
        for rel in self.bound:                       # exit 7 reads every bound row at M; exit 9 compares only the three
            (self.mt / rel).parent.mkdir(parents=True, exist_ok=True)
            if not (self.mt / rel).exists():
                (self.mt / rel).symlink_to(mpp.REPO / rel)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text("token=ACK-COV2D-T1\n")
        (self.d / "cert.pub").write_text("cert\n")
        d, M = self.d, self.M
        fakes = {
            "pmset": "echo \"Now drawing from 'AC Power'\"",
            "ssh": f"touch {d}/ssh-ran; exit 0",
            "ssh-keygen": 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC date -v+20000S +%Y-%m-%dT%H:%M:%S)"',
            "pyc": "\n".join([
                f'echo "$*" > {d}/pyc-args',
                f'if [ -n "${{T_BLOCK:-}}" ]; then touch {d}/pyc-ready; '
                f'n=0; while [ ! -e {d}/pyc-release ] && [ $n -lt 1200 ]; do sleep 0.05; n=$((n + 1)); done; fi',
                'printf "%b" "$T_OUT"; exit "$T_RC"']),
            "git": "\n".join(l.replace("{IGN}", mpp.REL.rsplit("/", 2)[0]) for l in [
                '[ "$1" = -C ] && { R=$2; shift 2; }',
                'case "$1 $2" in',
                f'  "rev-parse HEAD") echo "${{T_HEAD:-{M}}}" ;;',
                '  "status --porcelain") [ -n "${T_DIRTY:-}" ] && echo "?? planted"',
                '                        case " $* " in *" --ignored "*) [ -n "${T_IGNORED:-}" ] && [ "${!#}" = "{IGN}" ] && echo "!! planted.pyc";; esac',
                '                        exit 0 ;;',
                '  "ls-files --error-unmatch") [ -n "${T_SP:-}" ] ;;',
                f'  "cat-file -t") [ "$3" = {M} ] && echo commit || exit 128 ;;',
                f'  "cat-file blob") [ "${{3%%:*}}" = {M} ] || exit 128; rel=${{3#*:}}',
                f'                   [ -f "{self.mt}/$rel" ] || exit 128',
                f'                   if [ "$rel" = "${{T_CHANGED:-}}" ]; then echo changed; else cat "{self.mt}/$rel"; fi ;;',
                '  *) exit 2 ;;',
                'esac']),
        }   # the --ignored census answers only for its own pathspec, the 5d-community tree (read 11 #2)
        for name, body in fakes.items():
            (bindir / name).write_text(f"#!/bin/bash\n{body}\n")
            (bindir / name).chmod(0o755)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.d)

    PASS_OUT = "login gate L1 a: PASS\nlogin gate L2 b: PASS\nCHECK PASS\n"

    def env(self, out=PASS_OUT, rc=0, **extra):
        return dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"], T_OUT=out, T_RC=str(rc), **extra)

    def go(self, *args, out=PASS_OUT, rc=0, **extra):
        return subprocess.run(["/bin/bash", str(self.pkg / "connect_part.sh"), self.sha, "ACK-COV2D-T1", *args],
                              capture_output=True, text=True, env=self.env(out, rc, **extra), timeout=120)

    def test_a_passing_check_on_ms_tree_reaches_the_end_of_check_only(self):
        r = self.go("smoke", self.M, "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"generator check: 2 login gates PASS on M's clean checkout; {len(self.bound)} bound files",
                      r.stdout)
        self.assertEqual(r.stdout.splitlines()[-1], "check-only: no connect made")
        self.assertEqual((self.d / "pyc-args").read_text().split(),
                         ["-I", "-B", str(self.pkg / "make_pilot_part.py"), "--check"])
        self.assertFalse((self.d / "ssh-ran").exists())

    def test_the_launcher_waits_for_the_check_and_then_proceeds(self):
        """read 9 M7, read 10 #4: while the check runs, the launcher neither ends nor reaches ssh; released with CHECK
        PASS, it goes on to the (fake) ssh"""
        p = subprocess.Popen(["/bin/bash", str(self.pkg / "connect_part.sh"), self.sha, "ACK-COV2D-T1", "smoke", self.M],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=self.env(T_BLOCK="1"))
        try:
            t0 = time.monotonic()
            while not (self.d / "pyc-ready").exists():
                self.assertLess(time.monotonic() - t0, 60, "the check never started")
                self.assertIsNone(p.poll(), "the launcher ended before its check ran")
                time.sleep(0.05)
            time.sleep(1.0)
            self.assertIsNone(p.poll(), "the launcher went on while its check was still running")
            self.assertFalse((self.d / "ssh-ran").exists())
            (self.d / "pyc-release").touch()
            so, se = p.communicate(timeout=120)
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate()
        self.assertIn("generator check: 2 login gates PASS", so)
        self.assertTrue((self.d / "ssh-ran").exists(), so + se)
        self.assertEqual(p.returncode, 0, so + se)                               # read 11 #4: the fake ssh's status
        self.assertEqual(so.splitlines()[-1], "step s ssh_rc=0 (output not shown: commit OUT first)")

    def test_a_failing_or_unfinished_check_refuses_before_any_connect(self):
        for args in (("smoke", self.M), ("smoke", self.M, "--check-only")):
            for out, rc in (("DRIFT login_part.sh\nCHECK FAIL\n", 1), ("REFUSED: login gate L5 x\nCHECK FAIL\n", 1),
                            ("login gate L1 a: PASS\n", 0), ("CHECK PASS\n", 1), ("", 0)):
                with self.subTest(args=args, out=out, rc=rc):
                    r = self.go(*args, out=out, rc=rc)
                    self.assertEqual(r.returncode, 9, r.stdout + r.stderr)
                    self.assertIn(f"REFUSED: the generator check: make_pilot_part.py --check rc {rc}: "
                                  f"{out.rstrip(chr(10))}".rstrip(), r.stdout)   # short output kept whole (bash 3.2)
                    self.assertFalse((self.d / "ssh-ran").exists())

    def test_a_checkout_that_is_not_ms_tree_refuses_before_the_check(self):
        other = [r for r in self.bound if r.startswith("nd-unfolding/") and r.endswith(".py")][0]
        cases = (("not M", {"T_HEAD": "b" * 40}, None),
                 ("not clean", {"T_DIRTY": "1"}, None),
                 ("ignored or untracked files under", {"T_IGNORED": "1"}, None),
                 ("fetch_part.sh at M is", {"T_CHANGED": f"{mpp.REL}/fetch_part.sh"}, None),
                 ("connect_part.sh at M is", {"T_CHANGED": f"{mpp.REL}/connect_part.sh"}, None),
                 ("login_part.sh at M is", {"T_CHANGED": f"{mpp.REL}/login_part.sh"}, None),
                 (f"{other} here is", {}, other),
                 ("fetch_part.sh here is", {}, f"{mpp.REL}/fetch_part.sh"))
        for why, env, changed_here in cases:
            with self.subTest(why=why):
                if changed_here:
                    (self.repo / changed_here).unlink()
                    (self.repo / changed_here).write_text("changed here\n")
                try:
                    r = self.go("smoke", self.M, "--check-only", **env)
                finally:
                    if changed_here:
                        (self.repo / changed_here).unlink()
                        (self.repo / changed_here).symlink_to(mpp.REPO / changed_here)
                self.assertEqual(r.returncode, 9, r.stdout + r.stderr)
                self.assertIn(why, r.stdout)
                self.assertFalse((self.d / "pyc-args").exists())

    def test_a_submit_and_a_fetch_skip_the_check(self):
        """a submit is bound to the smoke's M by exit 8 (the director's ruling on read 9); a fetch sends no login"""
        r = self.go("submit", self.M, "--check-only", out="CHECK FAIL\n", rc=1, T_DIRTY="1", T_HEAD="b" * 40)
        self.assertEqual(r.returncode, 8, r.stdout + r.stderr)
        self.assertIn("REFUSED: no committed smoke-pass.txt", r.stdout)
        (self.pkg / "smoke-pass.txt").write_text(f"smoke PASS M={self.M}\n")      # committed, per the fake git
        r = self.go("submit", self.M, "--check-only", out="CHECK FAIL\n", rc=1, T_HEAD="b" * 40, T_SP="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("smoke: passed at this M (smoke-pass.txt)", r.stdout)
        self.assertEqual(r.stdout.splitlines()[-1], "check-only: no connect made")
        r = self.go("fetch", "smoke", "--check-only", out="CHECK FAIL\n", rc=1, T_DIRTY="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.splitlines()[-1], "check-only: no connect made")
        self.assertFalse((self.d / "pyc-args").exists())
        self.assertFalse((self.d / "ssh-ran").exists())


class Generation(unittest.TestCase):
    """Every committed file is the generator's output, byte for byte; the regenerated tables match SHA256SUMS."""

    @classmethod
    def setUpClass(cls):
        cls.out = mpp.build()

    def test_committed_files_are_regenerated_exactly(self):
        for rel in (*mpp.COMMITTED, "tables/SHA256SUMS"):
            self.assertEqual((HERE / rel).read_bytes(), self.out[rel], rel)
        self.assertEqual(mpp.main(["--check"]), 0)

    def test_the_regenerated_tables_are_never_committed(self):
        tracked = subprocess.run(["git", "ls-files", "--", *(f"{HERE}/{r}" for r in mpp.REGENERATED)], cwd=HERE,
                                 capture_output=True, text=True, check=True).stdout
        self.assertEqual(tracked, "")
        sums = dict(reversed(l.split()) for l in (HERE / "tables/SHA256SUMS").read_text().splitlines())
        self.assertEqual(sums, {Path(r).name: sha(self.out[r]) for r in mpp.REGENERATED})

    def test_out_writes_the_tables_and_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(mpp.main(["--out", d]), 0)
            for rel in mpp.REGENERATED:
                self.assertEqual((Path(d) / Path(rel).name).read_bytes(), self.out[rel])
            self.assertEqual(mpp.main(["--out", d]), 2)

    def test_the_smoke_runs_regular_for_one_hour(self):
        """The serial waves do not fit debug's 0:30: main's worst case is 2231 s plus the unmeasured S7 (the director
        accepted regular, TL 1:00, 2.0 node-h, 2026-12-11; DESIGN.md "Re-smoke 2")."""
        modes = [l.split(";")[1:5] for l in self.out["login_part.sh"].decode().splitlines()
                 if l.startswith(("  submit) J=", "  smoke)  J="))]
        self.assertEqual([[f.strip() for f in m] for m in modes],
                         [[f"PW=$P/{mpp.PW_SUBMIT}", "QOS=regular", "THIS=3.0", "TL=01:30:00"],
                          [f"PW=$P/{mpp.PW_SMOKE}", "QOS=regular", "THIS=2.0", "TL=01:00:00"]])

    def test_the_launcher_pins_the_login_and_fetch_it_ships(self):
        src = self.out["connect_part.sh"].decode()
        self.assertIn(f"\nSL_SHA={sha(self.out['login_part.sh'])}\n", src)
        self.assertIn(f"\nSF_SHA={sha(self.out['fetch_part.sh'])}\n", src)

    def test_the_login_binds_this_checkout_and_the_roster_is_the_tables(self):
        login = self.out["login_part.sh"].decode()
        body = login.split("<<'SUMS'\n", 1)[1].split("\nSUMS\n", 1)[0]
        rows = [l.split("  ", 1) for l in body.splitlines()]
        self.assertGreater(len(rows), 20)
        for digest, rel in rows:
            self.assertEqual(sha((mpp.REPO / rel).read_bytes()), digest, rel)
        for rel in ("run_pilot_part.py", "sbatch_part.sh", "make_pilot_part.py", "tables/SHA256SUMS"):
            self.assertIn(f"{mpp.REL}/{rel}", [r for _, r in rows])
        doc = json.loads(self.out["tables/pilot-part-members.json"])
        roster = [l for l in login.splitlines() if l.startswith("ROSTER=")]
        self.assertEqual(roster, [f"ROSTER={mpp.roster()}"])
        self.assertEqual(sorted(mpp.roster().split(",")), sorted(a["attempt"] for a in doc["attempts"]))

    def test_the_login_and_job_script_guards_are_present(self):
        """String checks on the shell side (no fake-shell harness here): each guard line the design names."""
        login, sbatch = self.out["login_part.sh"].decode(), self.out["sbatch_part.sh"].decode()
        for line in ('[ -e "$SEALED" ] && { echo "STOP $SEALED exists"; exit 2; }',
                     'mkdir -m 0700 "$SEALED" || stop',
                     '(cd "$PW/tables/class" && sha256sum -c "$W/$HL/tables/SHA256SUMS") || stop',
                     '(cd "$PW/tables/part" && sha256sum -c "$W/$HPP/tables/SHA256SUMS") || stop',
                     '--class-table "$CT" --endpoints "$EP" --sealed "$SEALED/preflight" \\\n  --s1-npz "$S1NPZ") || stop "the preflight"',
                     '"$W/$HPP/s7_refs.py" --tables "$S7T" --dest "$PW/refs-s7" --work "$PW/refs-s7-tar") \\\n  || stop',
                     'for s in "$csha" "$esha" "$msha" "$ssha"; do',
                     '"$JOB" "$PW" "$M" main "$ROSTER" "$CT" "$EP" $TABLES)',
                     '"$JOB" "$PW" "$M" repeat "$ROSTER" "$CT" "$EP" $TABLES)'):
            self.assertEqual(login.count(line), 1, line)
        self.assertLess(login.index('mkdir -m 0700 "$SEALED"'), login.index("git clone"))
        self.assertLess(login.index("sha256sum -c \"$W/$HPP/tables/SHA256SUMS\""), login.index('"$W/$HPP/run_pilot_part.py" --pass preflight'))
        self.assertLess(login.index('"$W/$HPP/s7_refs.py"'), login.index('"$W/$HPP/run_pilot_part.py" --pass preflight'))
        for line in ('stop "$s is not <PW>/tables/...:<sha256>"', '[ -d "$PW.sealed" ] && [ ! -L "$PW.sealed" ] || stop',
                     'PW=$1; M=$2; PASS=$3; ROSTER=$4; CT=$5; EP=$6; shift 6'):
            self.assertEqual(sbatch.count(line), 1, line)
        self.assertEqual(sbatch.count('"${T[@]}" "${X[@]}"'), 2)
        member = json.loads(self.out["tables/s7-inputs.json"])["attempts"][0]["reference_tape"]["member"]
        self.assertEqual(sbatch.count(f'--s1-npz "$PW/refs-s7/{member}")'), 1)
        self.assertEqual(login.count(f'S1NPZ=$PW/refs-s7/{member}\n'), 1)

    def test_the_sealed_directory_is_outside_every_fetched_root(self):
        fetch, sbatch = self.out["fetch_part.sh"].decode(), self.out["sbatch_part.sh"].decode()
        self.assertNotIn(".sealed\"", fetch.split("\n# ", 1)[-1].split("[ \"$1\" = fetch ]", 1)[1])
        self.assertIn('--sealed "$PW.sealed/$PASS"', sbatch)
        self.assertIn('find "$PW" -path "$PW/deploy" -prune', fetch)     # the manifest walks PW only


class Allowlist(unittest.TestCase):
    """run_pilot_part.py is run_pilot_c.py plus exactly the step-2 change classes: undoing them, last first, gives
    pilot-c's bytes back; any other byte is refused."""

    @staticmethod
    def undo(text):
        for old, new, count in [*reversed(mpp.s7_fill_pairs()), *reversed(mpp.RUN_PAIRS)]:
            if text.count(new) != count:
                raise AssertionError(f"a change class occurs {text.count(new)} times, not {count}: {new[:60]!r}")
            text = text.replace(new, old)
        return text

    def test_undoing_the_change_classes_gives_pilot_c(self):
        self.assertEqual(self.undo((HERE / "run_pilot_part.py").read_text()), (mpp.PILOT_C / "run_pilot_c.py").read_text())

    def test_a_planted_hunk_is_refused(self):
        src = (HERE / "run_pilot_part.py").read_text()
        for planted in (src.replace("    return checked\n", "    checked += 0\n    return checked\n", 1),
                        src.replace('which="debug"', 'which="main"', 1),
                        src.replace("LANES = 4", "LANES = 5", 1)):
            self.assertNotEqual(planted, src)
            with self.assertRaises(AssertionError):
                self.assertEqual(self.undo(planted), (mpp.PILOT_C / "run_pilot_c.py").read_text())

    def test_which_debug_means_exactly_no_plan_in_gates(self):
        """run_ll5d_launch.gates: the ONLY use of a.which is the guard around the plan's load and check."""
        fn = ast.parse(inspect.getsource(rll.gates)).body[0]
        uses = [n for n in ast.walk(fn) if isinstance(n, ast.Attribute) and n.attr == "which"]
        guards = [n for n in fn.body if isinstance(n, ast.If) and "a.which" in ast.unparse(n.test)]
        self.assertEqual(len(guards), 1)
        self.assertEqual(ast.unparse(guards[0].test), "a.which != 'debug'")
        self.assertEqual(guards[0].orelse, [])
        inner = ast.unparse(guards[0])
        self.assertIn("load_named(a.plan", inner)
        self.assertIn("check_plan(", inner)
        # inside the guard: the test itself and check_plan's slurm= argument
        self.assertEqual(len(uses), 2, [ast.unparse(u) for u in uses])


class CentralArgv(unittest.TestCase):
    """tables/central/argv.json re-derived from s2-num-tasks.tsv:2 by the rule that also gives m1's argv from :6."""

    @staticmethod
    def derive(line, staged):
        tok = line.rstrip("\n").split("\t")[2:]
        out = []
        for t in tok:
            if t.startswith("--pairs="):
                t = "--pairs=" + t.split("=", 1)[1].split(",")[0]
            out.append(t)
        for opt in ("--npz", "--bkg"):
            out[out.index(opt) + 1] = staged[staged.index(opt) + 1]
        out[out.index("--out") + 1] = "$OUT/product"
        return out

    def test_both_lines(self):
        lines = mpp.S2_TASKS.read_text().splitlines(keepends=True)
        m1 = json.loads((mpp.PILOT / "tables/attempts/m1-float32/argv.json").read_text())
        self.assertTrue(lines[1].startswith("n1_data_ctrl\t") and lines[5].startswith("n1_data_rep0\t"))
        self.assertEqual(self.derive(lines[5], m1), m1)
        self.assertEqual(self.derive(lines[1], m1), json.loads((HERE / "tables/central/argv.json").read_text()))


def fake_fence(root, real=None):
    roots = [f"/fenced/root{i}" for i in range(36)]
    if real is not None:
        roots[7] = str(real)
    p = root / "fence.json"
    p.write_text(json.dumps({"cov2d_protected_paths": roots}))
    return {"path": "fence.json", "sha256": sha(p.read_bytes())}


class Gates(unittest.TestCase):
    """S4: rll.gates() whole with which=debug and set=rerun; each ll5d_b attempt's cmd is the class table's; the ten
    endpoints are re-hashed in place."""

    @classmethod
    def setUpClass(cls):
        cls.table, cls.table_sha, _ = mpp.class_table()
        cls.attempts = json.loads(mpp.build()["tables/pilot-part-members.json"])["attempts"]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.fence = fake_fence(self.d)
        for c in {a["producer_commit"] for a in self.attempts}:
            (self.d / "prods" / f"producer-{c}").mkdir(parents=True)
        rows = []
        for i in range(10):
            f = self.d / "ep" / f"e{i}.union.npz"
            f.parent.mkdir(exist_ok=True)
            f.write_bytes(b"endpoint %d" % i)
            rows.append({"endpoint": f"E{i}_0", "path": str(f), "sha256": sha(f.read_bytes()), "line": i})
        self.rows = rows
        self.calls = []

    def tearDown(self):
        self.tmp.cleanup()

    def spec(self, rows):
        p = self.d / "endpoints.json"
        p.write_text(json.dumps({"schema": rpp.ENDPOINTS_SCHEMA, "endpoints": rows}))
        return f"{p}:{sha(p.read_bytes())}"

    def fake_gates(self, ns, out_reloc):
        self.calls.append((ns.which, ns.set, ns.table))
        Path(out_reloc).write_text("{}")
        return {"table": self.table, "table_ref": {"sha256": self.table_sha},
                "members": [m for m in self.table["members"] if m["set"] == "rerun"], "n_reads": 3,
                "relocation_verdict": "PASS"}

    def run_gates(self, attempts=None, rows=None):
        a = argparse.Namespace(class_table="T:" + "0" * 64, endpoints=self.spec(rows or self.rows), refs=self.d / "refs",
                               producers=self.d / "prods", python=sys.executable)
        with mock.patch.object(rll, "gates", self.fake_gates):
            return rpp.ll5d_gates(a, self.d, attempts or self.attempts, self.fence, self.d / "reloc.json")

    def test_passes_and_calls_gates_with_debug_and_rerun(self):
        g, ns, rec, ends = self.run_gates()
        self.assertEqual(self.calls, [("debug", "rerun", "T:" + "0" * 64)])
        self.assertEqual(rec["which"], "debug")
        self.assertEqual(rec["relocation_verdict"]["sha256"], sha(b"{}"))
        self.assertEqual(len(ends["endpoints"]), 10)
        self.assertEqual(sorted(rec["attempts"]), sorted(a["attempt"] for a in self.attempts if a.get("writer") == "ll5d_b"))

    def test_a_changed_cmd_is_refused(self):
        att = json.loads(json.dumps(self.attempts))
        att[0]["cmd"] = att[0]["cmd"] + ["--extra"]
        with self.assertRaises(rpp.Refused):
            self.run_gates(attempts=att)

    def test_an_endpoint_that_changed_is_refused(self):
        Path(self.rows[3]["path"]).write_bytes(b"other")
        with self.assertRaises(rpp.Refused):
            self.run_gates()

    def test_a_symlinked_or_fenced_or_short_endpoint_list_is_refused(self):
        link = self.d / "ep" / "link.npz"
        os.symlink(self.rows[0]["path"], link)
        for rows in ([{**self.rows[0], "path": str(link)}, *self.rows[1:]],
                     [{**self.rows[0], "path": "/fenced/root7/x.npz"}, *self.rows[1:]],
                     self.rows[:9]):
            with self.assertRaises(rpp.Refused):
                self.run_gates(rows=rows)

    def test_a_real_endpoint_under_a_protected_path_is_refused_by_the_fence(self):
        """Only the fence can refuse this row: the file exists, is regular and re-hashes to the manifest."""
        prot = self.d / "prot"
        f = prot / "sub" / "e0.union.npz"
        f.parent.mkdir(parents=True)
        f.write_bytes(b"endpoint 0")
        rows = [{**self.rows[0], "path": str(f)}, *self.rows[1:]]
        self.assertEqual(rows[0]["sha256"], sha(f.read_bytes()))
        self.run_gates(rows=rows)  # the same row passes when its directory is not protected
        self.fence = fake_fence(self.d, real=prot)
        with self.assertRaisesRegex(rpp.Refused, r"^endpoint E0_0: .* lies under a cov2d protected path$"):
            self.run_gates(rows=rows)

    def test_an_endpoint_through_a_linked_parent_into_a_protected_path_is_refused(self):
        """The lexical fence passes this path and the file itself is no link: only the resolved fence refuses it."""
        prot = self.d / "prot"
        f = prot / "e0.union.npz"
        prot.mkdir()
        f.write_bytes(b"endpoint 0")
        os.symlink(prot, self.d / "alias")
        rows = [{**self.rows[0], "path": str(self.d / "alias" / "e0.union.npz"), "sha256": sha(b"endpoint 0")},
                *self.rows[1:]]
        self.run_gates(rows=rows)
        self.fence = fake_fence(self.d, real=prot)
        with self.assertRaisesRegex(rpp.Refused, r"^endpoint E0_0: .* resolves under a cov2d protected path$"):
            self.run_gates(rows=rows)


class Record(unittest.TestCase):
    """S5 and S6 through the driver's own run_waves, judged by the REAL pilot_part_gate."""

    @classmethod
    def setUpClass(cls):
        cls.table, _, _ = mpp.class_table()
        cls.attempts = json.loads(mpp.build()["tables/pilot-part-members.json"])["attempts"]

    def fake_launch(self, root, spawn=None):
        def launch(cmd, log, srun, python, name):
            att = {a["attempt"]: a for a in self.attempts}[name]
            out = root / name
            out.mkdir(exist_ok=True)
            fo, fe = open(log.with_suffix(".out"), "x"), open(log.with_suffix(".err"), "x")
            if att.get("writer") == "ll5d_b":
                truth_role = att["repeat"]["record"].split("RUN-", 1)[1].split("-*", 1)[0]
                (out / "ensemble-union").mkdir()
                (out / "ensemble-union" / f"RUN-{truth_role}-x-y.json").write_text(json.dumps(
                    {"refused": None, "writer_rc": 0, "complete": {"pass": True}, "node": "nid1"}))
                fo.write(json.dumps({"ens_ll5d_b": "PASS"}) + "\n")
            else:
                (out / "run.json").write_text(json.dumps({"verdict": "PASS", "node": "nid1"}))
            fo.flush()
            return (spawn(name) if spawn else subprocess.Popen(["true"])), [*srun, name], (fo, fe)
        return launch

    def run_driver(self, checks_pass=True, spawn=None, after_guarded=None, attempts=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        root = d / "main"
        root.mkdir()
        for c in {a["producer_commit"] for a in self.attempts}:
            (d / "prods" / f"producer-{c}").mkdir(parents=True)
        members = [m for m in self.table["members"] if m["set"] == "rerun"]
        a = argparse.Namespace(producers=d / "prods", srun=list(rpp.SRUN), python=sys.executable,
                               ll5d=({"members": members}, argparse.Namespace()))
        record = {"schema": "ensemble-pilot-run/1", "pass": "main", "attempts": {}}
        values = {"W": d, "ROOT": root, "REF": d / "refs", "TABLE": d / "table.npz"}
        with mock.patch.object(rpp, "launch", self.fake_launch(root, spawn)), \
                mock.patch.object(rll, "member_checks", lambda g, ns, m, out, r: {"pass": checks_pass}):
            ok = rpp.run_waves(attempts or self.attempts, values, a, root, record, after_guarded=after_guarded)
        record["pass_all"] = ok
        return d, record

    def test_s9_the_table_step_runs_after_the_guarded_wave_and_before_the_central(self):
        """Re-smoke 3 (63030116): the table step is a plain reader of the shared --npz; it runs once, after every
        wave-1 (ll5d_b) process has EXITED and before data-central launches."""
        waves = {a["attempt"]: a["wave"] for a in self.attempts}
        guarded = [n for n, w in waves.items() if w == 1]
        procs, started, seen = {}, {}, []

        def spawn(name):
            started[name] = time.time()
            procs[name] = subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep(0.4)"])
            return procs[name]

        def table_step():
            seen.append((time.time(), {n: procs[n].poll() for n in guarded}, sorted(n for n in started if waves[n] == 2)))
            return True
        d, record = self.run_driver(spawn=spawn, after_guarded=table_step)
        self.assertTrue(record["pass_all"])
        self.assertEqual(len(seen), 1)
        at, exited, wave2_started = seen[0]
        self.assertEqual((exited, wave2_started), ({n: 0 for n in guarded}, []))
        self.assertLess(at, min(t for n, t in started.items() if waves[n] == 2))

    def test_s9_load_tables_refuses_a_plain_reader_beside_a_guarded_wave(self):
        """The preflight the login runs before submitting reads the tables through load_tables, so a mixed wave is
        refused at the login, not first on the compute node (run_waves checks it again there)."""
        raw = mpp.build()["tables/pilot-part-members.json"]
        doc = json.loads(raw)
        roster = [x["attempt"] for x in doc["attempts"]]
        last = max(x["wave"] for x in doc["attempts"] if x.get("writer") == rll.WRITER)
        with tempfile.TemporaryDirectory() as d:
            def spec(b, name):
                (Path(d) / name).write_bytes(b)
                return f"{Path(d) / name}:{sha(b)}"
            self.assertEqual(len(rpp.load_tables([spec(raw, "ok.json")], roster)[0]), len(roster))   # the control
            for x in doc["attempts"]:
                if x.get("writer") != rll.WRITER:
                    x["wave"] = last
            mixed = json.dumps(doc).encode()
            with self.assertRaisesRegex(rpp.Refused, "^atime order: "):
                rpp.load_tables([spec(mixed, "mixed.json")], roster)

    def test_s9_a_failed_table_step_launches_no_later_wave(self):
        launched = []

        def spawn(name):
            launched.append(name)
            return subprocess.Popen(["true"])
        d, record = self.run_driver(spawn=spawn, after_guarded=lambda: False)
        self.assertFalse(record["pass_all"])
        self.assertEqual(sorted(launched), sorted(a["attempt"] for a in self.attempts if a["wave"] == 1))

    def test_s9_with_no_later_wave_the_table_step_still_runs_after_the_guarded_ones(self):
        calls = []
        only = [a for a in self.attempts if a.get("writer") == "ll5d_b"]
        d, record = self.run_driver(after_guarded=lambda: calls.append(1) or True, attempts=only)
        self.assertEqual(calls, [1])
        self.assertTrue(record["pass_all"])

    def test_s9_guarded_order_refuses_a_plain_reader_before_or_beside_a_guarded_wave(self):
        self.assertEqual(rpp.guarded_order(self.attempts), 1)
        for wave in (0, 1):
            moved = [dict(a, wave=wave) if a.get("writer") != "ll5d_b" else a for a in self.attempts]
            with self.subTest(wave=wave), self.assertRaisesRegex(rpp.Refused, "atime order: data-central"):
                rpp.guarded_order(moved)
        with self.assertRaisesRegex(rpp.Refused, "no atime-guarded attempt"):
            rpp.guarded_order([a for a in self.attempts if a.get("writer") != "ll5d_b"])
        launched = []

        def spawn(name):
            launched.append(name)
            return subprocess.Popen(["true"])
        with self.assertRaisesRegex(rpp.Refused, "atime order"):     # run_waves checks it too, before any launch
            self.run_driver(attempts=[dict(a, wave=1) for a in self.attempts], spawn=spawn)
        self.assertEqual(launched, [])

    def gate(self, d, record, names):
        (d / "rec").mkdir()
        (d / "rec" / "main.json").write_text(json.dumps(record))
        rep = {"schema": "ensemble-pilot-c-repeat/1", "pass": True, "attempts": {n: {"pass": True} for n in record["attempts"]}}
        (d / "rec" / "rep.json").write_text(json.dumps(rep))
        g = {"main_record": {"path": "rec/main.json", "sha256": sha((d / "rec/main.json").read_bytes())},
             "c_repeat": {"path": "rec/rep.json", "sha256": sha((d / "rec/rep.json").read_bytes())}, "attempts": names}
        return rll.pilot_part_gate(g, d)

    def names(self, *members):
        return [a["attempt"] for m in members for a in self.attempts if a["member"] == m]

    def test_the_real_gate_passes_the_driver_record_on_members_8_and_9(self):
        d, record = self.run_driver()
        self.assertTrue(record["pass_all"])
        self.assertEqual(sorted(record["attempts"]), sorted(a["attempt"] for a in self.attempts))
        for a in self.attempts:
            row = record["attempts"][a["attempt"]]
            self.assertEqual(row["verdict"], "PASS")
            self.assertEqual("checks" in row, a.get("writer") == "ll5d_b")
        self.assertEqual(self.gate(d, record, self.names(8, 9)), {"pass": True, "attempts": self.names(8, 9)})

    def test_run_waves_ends_every_guarded_member_before_the_central_starts(self):
        """Rule L07 inside the job: every attempt of a wave has EXITED before the next wave launches (read 12 D3: process
        exit is the guarantee; a member that reaches its atime guard runs it before exiting). Real child processes, each
        ll5d_b row sleeping longest, stamp their end; the data central (wave 2) must launch after the last stamp and
        after every wave-1 process has exited (re-smoke 2, main 63020952)."""
        waves = {a["attempt"]: a["wave"] for a in self.attempts}
        guarded = [a["attempt"] for a in self.attempts if a.get("writer") == "ll5d_b"]
        plain = [a["attempt"] for a in self.attempts if a.get("writer") != "ll5d_b"]
        self.assertEqual((len(guarded), len(plain), {waves[n] for n in guarded}, {waves[n] for n in plain}),
                         (3, 1, {1}, {2}))
        for failing_rc in (0, 3):           # a member that exits nonzero (read 12 D2) still ends before wave 2
            with self.subTest(failing_rc=failing_rc):
                stamps = tempfile.TemporaryDirectory()
                self.addCleanup(stamps.cleanup)
                procs, started, exited_at_launch = {}, {}, {}

                def spawn(name):
                    started[name] = time.time()
                    if waves[name] == 2:    # the instant wave 2 launches: has every wave-1 process EXITED?
                        exited_at_launch[name] = {n: procs[n].poll() for n in guarded}
                    nap = 0.8 if waves[name] == 1 else 0.05
                    rc = failing_rc if name == guarded[0] else 0
                    end = str(Path(stamps.name) / name)
                    procs[name] = subprocess.Popen([sys.executable, "-I", "-c", f"import time, sys; time.sleep({nap}); "
                                                    f"open({end!r}, 'w').write(repr(time.time())); sys.exit({rc})"])
                    return procs[name]

                d, record = self.run_driver(spawn=spawn)
                self.assertEqual(record["pass_all"], failing_rc == 0)
                self.assertEqual(record["attempts"][guarded[0]]["rc"], failing_rc)
                self.assertEqual(sorted(started), sorted(waves))
                self.assertEqual(exited_at_launch, {plain[0]: {n: (failing_rc if n == guarded[0] else 0)
                                                               for n in guarded}})
                last_end = max(float((Path(stamps.name) / n).read_text()) for n in guarded)
                self.assertGreater(min(started[n] for n in plain), last_end)

    def test_the_real_gate_refuses_the_extra_in_place_of_a_member(self):
        d, record = self.run_driver()
        with self.assertRaises(rll.Refused):
            self.gate(d, record, self.names(8, "clipmean-extra"))

    def test_a_failed_member_check_is_a_stop_and_fails_the_gate(self):
        d, record = self.run_driver(checks_pass=False)
        self.assertFalse(record["pass_all"])
        self.assertEqual({record["attempts"][n]["verdict"] for n in self.names(8, 9, "clipmean-extra")}, {"STOP"})
        self.assertEqual(record["attempts"][self.names("data-central")[0]]["verdict"], "PASS")
        with self.assertRaises(rll.Refused):
            self.gate(d, record, self.names(8, 9))

    def test_a_member_check_that_raises_is_a_failed_check(self):
        g = {"members": [{"name": "x"}]}
        a = argparse.Namespace(ll5d=(g, argparse.Namespace()))
        with mock.patch.object(rll, "member_checks", side_effect=OSError("gone")):
            self.assertEqual(rpp.ll5d_member_checks(a, {"attempt": "x"}, Path("/o"), Path("/r")),
                             {"pass": False, "error": "OSError: gone"})


class AtimeOrder(unittest.TestCase):
    """make_pilot_part.atime_order: a row without the atime guard that shares a staged path with an ll5d_b row runs in
    a strictly later wave (the director's ruling and rule L07, 2026-12-11; re-smoke 2, main 63020952)."""

    ROOT = "/s"
    WRAPPER = "nd-unfolding/ensemble/ens_ll5d_b.py"

    def row(self, name, wave, writer="s5p_numerics", cmd=(), **kw):
        head = [f"{{W}}/{self.WRAPPER}"] if writer == "ll5d_b" else ["{W}/x.py"]
        return {"attempt": name, "wave": wave, "writer": writer, "cmd": [*head, *cmd], **kw}

    def guard(self, wave=1, cmd=("--npz", "/s/inputs/a.npz", "--bank", "/s/bank")):
        return self.row("g", wave, "ll5d_b", cmd)

    def check(self, *rows):
        mpp.atime_order(list(rows), self.ROOT, "ll5d_b", self.WRAPPER)

    def refused(self, *rows):
        with self.assertRaisesRegex(SystemExit, "REFUSED: atime order"):
            self.check(*rows)

    def test_the_generated_tables_put_the_central_after_every_member_and_share_its_inputs(self):
        doc = json.loads(mpp.build()["tables/pilot-part-members.json"])
        root, atts = doc["staging_root"], doc["attempts"]
        guarded = [a for a in atts if a["writer"] == "ll5d_b"]
        plain = [a for a in atts if a["writer"] != "ll5d_b"]
        self.assertEqual(([a["wave"] for a in guarded], [(a["attempt"], a["wave"]) for a in plain]),
                         ([1, 1, 1], [("data-central", 2)]))
        shared = {p for p in mpp.staged_paths(plain[0], root) for g in guarded
                  for q in mpp.staged_paths(g, root) if mpp.shares(p, q)}
        for f in ("inputs/of_inputs_5d.npz", "inputs/bkg_dump.npz"):        # the two files re-smoke 2 tripped on
            self.assertIn(f"{root}/{f}", shared)
        mpp.atime_order(atts, root, "ll5d_b", rll.WRAPPER)
        self.assertEqual(rll.WRAPPER, self.WRAPPER)

    def test_the_generator_refuses_the_central_back_in_wave_1(self):
        real = mpp.central_row

        def wave1(*a, **kw):
            return {**real(*a, **kw), "wave": 1}

        with mock.patch.object(mpp, "central_row", wave1), \
                self.assertRaisesRegex(SystemExit, "REFUSED: atime order: data-central \\(wave 1\\) reads"):
            mpp.build()

    def test_a_plain_reader_in_the_same_or_an_earlier_wave_is_refused(self):
        for wave in (1, 0):
            self.refused(self.guard(), self.row("p", wave, cmd=("--npz", "/s/inputs/a.npz")))
        self.refused(self.guard(wave=2), self.row("p", 2, cmd=("--npz", "/s/inputs/a.npz")))
        self.check(self.guard(wave=2), self.row("p", 3, cmd=("--npz", "/s/inputs/a.npz")))
        self.check(self.guard(), self.row("p", 2, cmd=("--npz", "/s/inputs/a.npz")))

    def test_each_way_a_row_names_a_staged_path_counts(self):
        for plain in (self.row("p", 1, cmd=("--input-root", "/s/inputs")),          # a root over the guarded file
                      self.row("p", 1, cmd=("--input-root", "/s/inputs/")),
                      self.row("p", 1, cmd=("--npz=/s/inputs/a.npz",)),              # a --flag=PATH value
                      self.row("p", 1, reads_receipted={"/s/inputs/a.npz": {}}),    # a recorded read only
                      self.row("p", 1, reads_hashed={"/s/bank/cv.npz": "0" * 64}),  # under the guarded row's dir
                      self.row("p", 1, reads={"/s/inputs/a.npz": "0" * 64}),
                      self.row("p", 1, producer_argv=["--npz", "/s/inputs/a.npz"]),  # the writer's argv (read 12 D1)
                      self.row("p", 1, cmd=("--npz", "/s/other/../inputs/a.npz")),  # spellings normalized
                      self.row("p", 1, cmd=("--npz", "/s//inputs/./a.npz")),
                      self.row("p", 1, cmd=("--input-root", "/s")),                  # the staging root itself
                      self.row("p", 1, cmd=("--npz", "//s/inputs/a.npz")),           # two leading slashes (read 13 F1)
                      self.row("p", 1, cmd=("--npz", "///s/inputs/a.npz"))):
            self.refused(self.guard(), plain)
        self.refused(self.guard(cmd=("--npz", "//s/inputs/a.npz")), self.row("p", 1, cmd=("--npz", "/s/inputs/a.npz")))

    def test_a_row_labelled_guarded_must_run_the_guarded_wrapper_alone(self):
        """Read 13 F2: the label alone would exempt a plain reader relabelled ll5d_b."""
        plain_cmd = ["{W}/nd-unfolding/ensemble/ensemble_data.py", "--writer", "s5p_numerics", "--npz", "/s/inputs/a.npz"]
        for cmd in (plain_cmd, [f"{{W}}/{self.WRAPPER}", *plain_cmd[1:]],
                    [f"{{W}}/{self.WRAPPER}", "--writer=s5p_numerics", "--npz", "/s/inputs/a.npz"]):
            with self.assertRaisesRegex(SystemExit, "labelled ll5d_b but its cmd does not run"):
                self.check(self.guard(), {"attempt": "p", "wave": 1, "writer": "ll5d_b", "cmd": cmd})

    def test_every_guarded_row_is_checked_not_only_the_first(self):
        late = self.row("g2", 2, "ll5d_b", ("--x", "/s/b.npz"))
        self.refused(self.guard(), late, self.row("p", 2, cmd=("--x", "/s/b.npz")))
        self.check(self.guard(), late, self.row("p", 3, cmd=("--x", "/s/b.npz")))

    def test_disjoint_reads_and_a_sibling_prefix_are_not_shared(self):
        self.check(self.guard(), self.row("p", 1, cmd=("--npz", "/s/other/b.npz", "--input-root", "/s/inputs-flux",
                                                       "--x", "/elsewhere/inputs/a.npz")))
        # the boundary is a path separator: /s/inputs does not hold /s/inputs-flux/f.npz (read 12 D2)
        self.check(self.guard(cmd=("--x", "/s/inputs-flux/f.npz")), self.row("p", 1, cmd=("--input-root", "/s/inputs")))

    def test_a_guarded_row_without_a_staged_path_or_no_guarded_row_is_refused(self):
        self.refused(self.guard(cmd=("--npz", "/elsewhere/a.npz")), self.row("p", 2))
        self.refused(self.row("p", 1, cmd=("--npz", "/s/inputs/a.npz")))


class Parse(unittest.TestCase):
    BASE = ["--wrapper", "/W", "--producers", "/P", "--roster", "a", "--tables", "x:" + "0" * 64,
            "--class-table", "c:" + "0" * 64, "--endpoints", "e:" + "0" * 64, "--s1-npz", "/S1/s1_assembly.npz"]

    def test_sealed_is_absolute_and_outside_the_fetched_roots(self):
        self.assertEqual(rpp.parse(["--pass", "preflight", *self.BASE, "--sealed", "/S"]).sealed, Path("/S"))
        self.assertEqual(rpp.parse(["--pass", "main", *self.BASE, "--root", "/PW/main", "--sealed", "/PW.sealed/main"]).sealed,
                         Path("/PW.sealed/main"))
        for bad in (["--pass", "main", "--root", "/PW/main", "--sealed", "/PW/main/s"],
                    ["--pass", "main", "--root", "/PW/main", "--sealed", "/PW/diagnostics"],   # the fetch lists all of <PW>
                    ["--pass", "main", "--root", "/PW/main", "--sealed", "s"],
                    ["--pass", "repeat", "--root", "/PW/repeat", "--main-root", "/PW/main", "--sealed", "/PW/main/x"],
                    ["--pass", "main", "--root", "/PW/main"]):
            with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
                rpp.parse([*bad, *self.BASE])

    def test_a_sealed_alias_into_pw_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "PW").mkdir()
            os.symlink(Path(d) / "PW", Path(d) / "alias")
            with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
                rpp.parse(["--pass", "main", *self.BASE, "--root", f"{d}/PW/main", "--sealed", f"{d}/alias/s"])


# ------------------------------------------------------------------------------------- S7: C-LAT and C-SURR (DESIGN.md)

import numpy as np  # noqa: E402

REPO = mpp.REPO
S7M = rpp.s7_modules(REPO)                       # the bound modules, from this checkout, as the job loads them
TOY, CT, DC = "toy.npz", "central_T.npz", "data_b-_j-.npz"


class S7World:
    """Union ingredients written as the job's files: the ten endpoint side files; member 8's toy and member 9's
    central-at-T, each with its side file and an ll5d_b run record naming both digests; the data central's product,
    side file and ensemble_data.done; S1's f, U and lat: blocks made from them, so the real reference reproduces; the
    REAL definition's 16-cell map. Every band has MIXED-sign 16-cell shifts (an asymmetric band: the pivot's sign is
    not every cell's). ``flip``: that band's endpoints swapped, its pivot negative. ``miss``: the toy's side file
    scaled by (1 + miss) in Ω, so ours and the reference differ by about miss."""

    def __init__(self, root, seed=7, flip=None, miss=0.0):
        lat, g, fs, sa = (S7M[n] for n in rpp.S7_MODULES)
        ec, rng = lat.ec, np.random.default_rng(seed)
        self.FE = [np.asarray(g.FINE[k], float) for k in g.AXES]
        self.UE = ec.union_edges(self.FE)
        ushape = tuple(len(e) - 1 for e in self.UE)
        om = g.omega_mask(g.UNION).reshape(ushape)
        dens = lambda lo, hi: np.where(om, rng.uniform(lo, hi, ushape), 0.0)  # noqa: E731
        self.fm = sa.fine_map(REPO / rpp.DEFINITION)
        self.U16 = sa.functional_matrix(self.fm)
        self.scale = rng.uniform(0.9, 1.1, (2, len(self.FE[0]) - 1))
        par = ec.union_to_fine_pt(self.UE, self.FE)
        lift = (slice(None),) + (None,) * (len(ushape) - 1)
        P = lambda xu: self.U16 @ lat.union_to_fine(xu, self.UE, self.FE)  # noqa: E731
        self.ends, self.delta16 = {}, {}
        for b in sa.LATERAL_BANDS:
            x0 = dens(1.0, 2.0)
            x1 = x0 * np.where(om, rng.uniform(0.97, 1.05, ushape), 1.0)
            if b == lat.MINOS:
                x1 = x1 * (self.scale[0] / self.scale[1])[par][lift]
            for _ in range(2):               # set the pivot's sign: positive, or negative for ``flip``
                sc = self.scale[:, par][(slice(None), *lift)] if b == lat.MINOS else np.ones((2, 1, 1, 1, 1)[:1 + len(ushape)])
                d = P(x1 * sc[1]) - P(x0 * sc[0])
                if (d[int(np.argmax(np.abs(d)))] < 0) == (b == flip):
                    break
                x0, x1 = x1, x0
            self.ends[b], self.delta16[b] = (x0, x1), d
        self.xT, self.f, self.raw = dens(1.0, 2.0), dens(0.8, 1.2), dens(1.0, 2.0)
        self.draw = {"lateral_s": {b: float(rng.choice([-1.0, 1.0])) for b in sa.LATERAL_BANDS},
                     "normalization_z": float(rng.normal())}
        self.s1 = {"f": P(self.f), "U": self.U16.astype(np.float32),
                   "blocks": {f"lat:{b}": 0.25 * np.outer(d, d) for b, d in self.delta16.items()}}
        self.rows = [{"endpoint": f"{b}_{i}", "path": str(p), "sha256": sha(p.read_bytes())}
                     for b, ends in self.ends.items() for i, xu in enumerate(ends)
                     for p in [self.side(root / "ep" / f"{b}_{i}" / "ensemble-union" / f"lat_{b}_{i}.union.npz", xu)]]
        self.toy = self.product(root / "m8", TOY, self.raw * np.where(om, 1.0 + miss, 1.0), self.raw, self.draw)
        self.ct = self.product(root / "m9", CT, self.xT)
        self.dc = self.product(root / "dc" / "product", DC, self.f)
        for p in (self.toy, self.ct):                       # ens_capture's run record (s.out:575's shape)
            (p.parent / "ensemble-union" / f"RUN-{p.stem}-1-2.json").write_text(json.dumps({"side_files": [
                {"product": p.name, "product_sha256": sha(p.read_bytes()), "side": rpp.side_of(p).name,
                 "side_sha256": sha(rpp.side_of(p).read_bytes())}]}))
        (root / "dc" / "ensemble_data.done").write_text(json.dumps({"verdict": "PASS", "products": {   # s.out:335's shape
            f"product/{DC}": sha(self.dc.read_bytes()),
            f"product/ensemble-union/{rpp.side_of(self.dc).name}": sha(rpp.side_of(self.dc).read_bytes())}}))
        self.ins = {"s1": self.s1, "fm": self.fm, "U16": self.U16, "scale": self.scale, "delta16": self.delta16,
                    "files": {}}
        self.lat, self.sa = lat, sa

    def side(self, path, xu):
        ec = S7M["ens_ll5d_lat"].ec
        path.parent.mkdir(parents=True, exist_ok=True)
        meta = {"fine_edges_sha256": ec.edges_sha256(self.FE), "union_edges_sha256": ec.edges_sha256(self.UE)}
        np.savez(path, meta=json.dumps(meta), union_xsec=xu, **{f"union_edges_{k}": e for k, e in enumerate(self.UE)})
        return path

    def product(self, d, name, xu, fine=None, draw=None):
        d.mkdir(parents=True, exist_ok=True)
        p = d / name
        np.savez(p, xsec_flat=S7M["ens_ll5d_lat"].union_to_fine(xu if fine is None else fine, self.UE, self.FE),
                 meta=json.dumps({"draw": draw} if draw else {}))
        self.side(rpp.side_of(p), xu)
        return p

    def oracle_eps(self):
        """The test's own expectation of ε_b: the sign of Δ_b at its largest |cell| (= the argmax of diag ¼ΔΔᵀ)."""
        return {b: int(np.sign(d[int(np.argmax(np.abs(d)))])) for b, d in self.delta16.items()}


def sealed_dir(d):
    (d / "sealed").mkdir(mode=0o700)
    return d / "sealed" / "main"


class S7(unittest.TestCase):
    """S7 through the package's own call site, with the REAL bound modules (C-LAT, the grader) and the REAL
    fd_1b_score.surrogate."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.sealed = sealed_dir(self.d)

    def c_surr(self, w):
        return rpp.c_surr(S7M, w.ins, w.rows, w.toy, w.ct, w.dc, self.sealed)

    def run_c_surr(self, **kw):
        w = S7World(self.d / "w", **kw)
        return w, self.c_surr(w)

    def test_clean_ingredients_pass_with_the_oracle_signs(self):
        w, r = self.run_c_surr()
        self.assertTrue(r["pass"] and not r["stop"], r)
        self.assertLess(r["max_rel"], 1e-13)
        self.assertEqual(r["N"], 1)
        self.assertEqual(r["eps"], w.oracle_eps())
        self.assertTrue(all(c["pass"] and c["max_rel"] < 1e-13 for c in r["c_lat"].values()), r["c_lat"])

    def test_a_negative_pivot_band_gets_minus_one_and_passes(self):
        w, r = self.run_c_surr(flip="MuonResolution")
        self.assertEqual(r["eps"]["MuonResolution"], -1)
        self.assertEqual(r["eps"], w.oracle_eps())
        self.assertTrue(r["pass"] and not r["stop"], r)

    def test_a_wrong_sign_is_a_c_surr_stop(self):
        g = S7M["v2_f2d_grade"]
        with mock.patch.object(g, "lateral_signs", lambda v, d, rtol=1e-12: {b: 1 for b in v}):
            w, r = self.run_c_surr(flip="MuonResolution", seed=11)
        self.assertGreater(r["max_rel"], 1e-6)
        self.assertTrue(r["stop"] and not r["pass"])

    def test_a_miss_above_1e12_is_a_stop_not_a_crash(self):
        _, r = self.run_c_surr(miss=1e-9)
        self.assertGreater(r["max_rel"], 1e-12)
        self.assertTrue(r["stop"] and not r["pass"])

    def test_the_verdict_is_the_bound_call_at_1e12(self):
        """DESIGN step 5: the verdict is surrogate_c16_check at rtol=1e-12 not refusing, whatever the number says."""
        g = S7M["v2_f2d_grade"]
        real = g.surrogate_c16_check

        def check(ours, ref, rtol=1e-12):
            if rtol != math.inf:
                raise g.Refusal("planted")
            return real(ours, ref, rtol=rtol)
        with mock.patch.object(g, "surrogate_c16_check", check):
            _, r = self.run_c_surr()
        self.assertLess(r["max_rel"], 1e-13)
        self.assertTrue(r["stop"] and not r["pass"])

    def test_a_zero_or_nonfinite_reference_is_refused(self):
        fs = S7M["fd_1b_score"]
        for bad in (np.zeros_like, lambda x: np.full_like(x, np.nan)):
            w = S7World(self.d / f"w{id(bad)}")
            real = fs.surrogate
            with self.subTest(bad=bad), mock.patch.object(fs, "surrogate", lambda *a, real=real, bad=bad: bad(real(*a))):
                with self.assertRaisesRegex(rpp.Refused, "nonzero reference"):
                    self.c_surr(w)

    def test_the_arrays_go_to_sealed_only(self):
        w, _ = self.run_c_surr()
        self.assertEqual(sorted(p.name for p in self.sealed.iterdir()), ["c_surr.npz"])
        self.assertEqual(self.sealed.stat().st_mode & 0o777, 0o700)
        self.assertEqual([p for p in (self.d / "w").rglob("c_surr*")], [])
        with np.load(self.sealed / "c_surr.npz") as z:
            self.assertEqual(sorted(k for k in z.files if k.startswith("delta16_")),
                             sorted(f"delta16_{b}" for b in w.sa.LATERAL_BANDS))

    def test_an_existing_pass_directory_or_a_linked_sealed_parent_is_refused(self):
        w = S7World(self.d / "w")
        self.sealed.mkdir(mode=0o700)
        with self.assertRaises(FileExistsError):
            self.c_surr(w)
        os.symlink(self.d / "sealed", self.d / "alias")
        with self.assertRaisesRegex(rpp.Refused, "is not a directory"):
            rpp.c_surr(S7M, w.ins, w.rows, w.toy, w.ct, w.dc, self.d / "alias" / "main")

    def test_an_endpoint_changed_after_s4_is_refused(self):
        w = S7World(self.d / "w")
        Path(w.rows[2]["path"]).write_bytes(Path(w.rows[3]["path"]).read_bytes())
        with self.assertRaisesRegex(rpp.Refused, "at re-read"):
            self.c_surr(w)

    def test_an_endpoint_changed_while_s7_reads_it_is_refused(self):
        w = S7World(self.d / "w")
        lat = S7M["ens_ll5d_lat"]
        real = lat.side_union

        def swap(path, FE):
            out = real(path, FE)
            if str(path) == w.rows[0]["path"]:
                Path(path).write_bytes(Path(w.rows[1]["path"]).read_bytes())
            return out
        with mock.patch.object(lat, "side_union", swap), self.assertRaisesRegex(rpp.Refused, "changed while S7 read it"):
            self.c_surr(w)

    def test_c_lat_judges_each_band_on_its_own_endpoints(self):
        """One band's endpoint off by 1e-6: C-LAT fails that band alone (C-SURR, which sums every band, moves too)."""
        w = S7World(self.d / "w")
        i = next(k for k, r in enumerate(w.rows) if r["endpoint"] == "BeamAngleY_1")
        w.side(Path(w.rows[i]["path"]), w.ends["BeamAngleY"][1] * (1 + 1e-6))
        w.rows[i]["sha256"] = sha(Path(w.rows[i]["path"]).read_bytes())
        r = self.c_surr(w)
        self.assertEqual([b for b, c in r["c_lat"].items() if not c["pass"]], ["BeamAngleY"])
        self.assertTrue(r["stop"])

    def test_a_reference_side_delta_not_s1s_is_refused_by_the_grader(self):
        """C-LAT's 16-cell reference Δ_b is also lateral_signs' delta_ref: a miss there alone is control 5 (b)'s
        refusal (a STOP through c_surr_step), never a silent pass."""
        w = S7World(self.d / "w")
        w.ins["delta16"] = {**w.delta16, "BeamAngleY": w.delta16["BeamAngleY"] * (1 + 1e-9)}
        with self.assertRaisesRegex(S7M["v2_f2d_grade"].Refusal, "BeamAngleY"):
            self.c_surr(w)


class S7Inputs(unittest.TestCase):
    def test_a_definition_functional_not_s1s_is_refused(self):
        """U16 against S1's stored U, in S1's float32, as ll5d.same_functional; before any input is read."""
        fs = S7M["fd_1b_score"]
        U = S7M["s1_assemble"].functional_matrix(S7M["s1_assemble"].fine_map(REPO / rpp.DEFINITION))
        sys.path.insert(0, str(REPO / "nd-unfolding"))
        import ll5d
        bad = U.copy()
        bad[3, int(np.argmax(np.abs(U[3])))] *= 1.001
        self.assertTrue(ll5d.same_functional(U, U.astype(np.float32)))
        self.assertFalse(ll5d.same_functional(U, bad))
        a = argparse.Namespace(s1_npz=Path("/S1.npz"), inputs_npz=Path("/nonexistent/of_inputs_5d.npz"))
        with mock.patch.object(fs, "load_s1", lambda p: {"U": bad}):
            with self.assertRaisesRegex(rpp.Refused, "not S1's U"):
                rpp.s7_inputs(S7M, a, REPO, Path("/nonexistent"))


class S7Step(unittest.TestCase):
    """c_surr_step: after the rows are final, never raising; pass_all is the driver's, not S7's."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.w = S7World(self.d / "w")
        rec = "ensemble-union/RUN-*-*-*.json"
        self.attempts = [
            {"attempt": "m8", "member": 8, "writer": rll.WRITER, "repeat": {"record": rec, "products": [TOY]}},
            {"attempt": "m9", "member": 9, "writer": rll.WRITER, "repeat": {"record": rec, "products": [CT]}},
            {"attempt": "x", "member": "clipmean-extra", "writer": rll.WRITER, "repeat": {"record": rec, "products": []}},
            {"attempt": "dc", "member": "data-central", "writer": "s5p_numerics", "repeat": {"record": "run.json"}}]
        self.root = self.d / "w"
        self.a = argparse.Namespace(sealed=sealed_dir(self.d), s1_npz=self.d / "s1.npz",
                                    ll5d=({"table": {"world": {"files": {"--npz": "/staged/of_inputs_5d.npz"}}}}, None))
        self.record = {"attempts": {x["attempt"]: {"verdict": "PASS", "rc": 0} for x in self.attempts},
                       "endpoints": {"endpoints": self.w.rows}}
        self.pre = mock.patch.object(rpp, "s7_preflight", lambda a, w, f: {"sha256": "db00", "modules": {}})
        self.pre.start()
        self.addCleanup(self.pre.stop)

    def step(self, inputs=None, attempts=None):
        with mock.patch.object(rpp, "s7_inputs", inputs or (lambda m, a, wrapper, root: self.w.ins)):
            return rpp.c_surr_step(self.a, REPO, attempts or self.attempts, self.root, self.record, "FENCE", mods=S7M)

    def test_the_step_finds_the_three_recorded_products_and_passes(self):
        seen = []
        r = self.step(lambda m, a, wrapper, root: seen.append(a.inputs_npz) or self.w.ins)
        self.assertTrue(r["pass"] and not r["stop"], r)
        self.assertEqual(seen, [Path("/staged/of_inputs_5d.npz")])          # the class table's staged --npz
        self.assertEqual((r["inputs"]["toy"], r["inputs"]["data_central"]), (str(self.w.toy), str(self.w.dc)))
        rs = r["inputs"]["recorded_sha256"]
        self.assertEqual(rs["toy"][str(rpp.side_of(self.w.toy))], sha(rpp.side_of(self.w.toy).read_bytes()))
        self.assertEqual(rs["data_central"][str(self.w.dc)], sha(self.w.dc.read_bytes()))
        self.assertEqual(r["s7_inputs"]["sha256"], "db00")

    def test_a_side_file_that_is_not_its_writers_recorded_bytes_is_a_stop(self):
        for p in (rpp.side_of(self.w.toy), rpp.side_of(self.w.dc), self.w.ct):
            with self.subTest(p=p.name):
                keep = p.read_bytes()
                p.write_bytes(rpp.side_of(self.w.ct).read_bytes() if p != self.w.ct else self.w.toy.read_bytes())
                r = self.step()
                p.write_bytes(keep)
                self.assertEqual((r["stop"], r["pass"]), (True, False))
                self.assertIn("is not the regular file its writer recorded", r["refused"])

    def test_a_product_changed_during_s7_is_a_stop(self):
        def c_surr(*a):
            self.w.ct.write_bytes(self.w.toy.read_bytes())
            return {"pass": True, "stop": False, "inputs": {}}
        with mock.patch.object(rpp, "c_surr", c_surr):
            r = self.step()
        self.assertTrue(r["stop"])
        self.assertIn("changed while S7 read them", r["refused"])

    def test_s7s_own_input_check_is_inside_the_step(self):
        def refuse(a, w, f):
            raise rpp.Refused("S7: S1 is gone " + "x" * 2000)
        with mock.patch.object(rpp, "s7_preflight", refuse):
            r = self.step(lambda *_: self.fail("S7 read its inputs after its check refused"))
        self.assertEqual((r["stop"], r["pass"]), (True, False))
        self.assertTrue(r["refused"].startswith("Refused: S7: S1 is gone"))
        self.assertEqual(len(r["refused"]), rpp.REFUSAL_CHARS)

    def test_a_refusal_by_systemexit_is_recorded_as_a_stop(self):
        def boom(*_):
            raise SystemExit("S1 assembly hashes to 00, not db00")
        r = self.step(boom)
        self.assertEqual((r["stop"], r["pass"]), (True, False))
        self.assertIn("SystemExit: S1 assembly", r["refused"])

    def test_it_is_skipped_unless_every_roster_row_exited_0_with_pass(self):
        for change in ({"verdict": "STOP"}, {"rc": 1}, None):
            with self.subTest(change=change):
                rows = {k: dict(v) for k, v in self.record["attempts"].items()}
                if change is None:
                    del rows["x"]
                else:
                    rows["x"].update(change)
                self.record["attempts"], keep = rows, self.record["attempts"]
                r = self.step(lambda *_: self.fail("S7 ran after a failed attempt"))
                self.record["attempts"] = keep
                self.assertEqual((r["stop"], r.get("skipped")), (True, "an attempt did not exit 0 with PASS"))

    def test_a_second_member_8_is_refused(self):
        dup = [*self.attempts, {**self.attempts[0], "attempt": "m8b"}]
        self.record["attempts"]["m8b"] = {"verdict": "PASS", "rc": 0}
        r = self.step(attempts=dup)
        self.assertTrue(r["stop"])
        self.assertIn("not exactly one member 8", r["refused"])

    def test_the_driver_calls_s7_in_the_main_pass_only_and_never_moves_pass_all(self):
        src = (HERE / "run_pilot_part.py").read_text()
        block = '        ok = run_waves(attempts, values, a, root, record, after_guarded=table_step)\n'
        call = ('        if a.which == "main":\n'
                '            record["c_surr"] = c_surr_step(a, wrapper, attempts, root, record, fence)\n')
        self.assertEqual((src.count(block), src.count(call)), (1, 1))
        end = src.index('        record["pass_all"] = ok\n')
        self.assertLess(src.index(block), src.index(call))
        self.assertLess(src.index(call), end)
        self.assertNotRegex(src[src.index(block) + len(block):end].split("C-REPEAT", 1)[1], r"\bok\s*(=|&=|\|=)")
        self.assertEqual([ln.strip() for ln in src.splitlines()
                          if "s7_preflight(a, wrapper, fence)" in ln and not ln.startswith("def ")],
                         ["pre = s7_preflight(a, wrapper, fence)", "s7 = s7_preflight(a, wrapper, fence)"])  # step, preflight


class S7Bound(unittest.TestCase):
    """What S7 runs is what is bound: the mirror against the PRODUCER's blob, the import closure, the lateral manifest
    on the real committed copies, the S1 staging check."""

    OMITTED = ('    blocks[f"lat:{b}"] = np.outer(v * g, v * g)',
               '    laws.append((f"lat:{b}", fn.Discrete.two_point(2 * v * g), None))')

    def test_the_mirror_is_the_producers_remade_lines(self):
        """limitation-resolver's conditions (2026-12-10): ll5d_b.py from the PRODUCER commit the class table pins (its
        blob's sha256 = the table's producer_code_sha256); the lines compared with their RELATIVE indentation, the two
        omitted lines named, and the span contiguous: a dropped, added, reordered or re-indented line fails."""
        table, _, pins = mpp.class_table()
        blob = subprocess.run(["git", "-C", str(REPO), "show", f"{pins['PRODUCER']}:nd-unfolding/ll5d_b.py"],
                              capture_output=True, check=True).stdout
        self.assertEqual(sha(blob), table["producer_code_sha256"]["nd-unfolding/ll5d_b.py"])
        src = blob.decode()
        fn = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "remade"]
        self.assertEqual(len(fn), 1)
        prod = ast.get_source_segment(src, fn[0], padded=True).splitlines()
        mine = inspect.getsource(rpp.remade_deltas).splitlines()
        lo = [i for i, ln in enumerate(mine) if ln.strip() == "deltas = {}"]
        hi = [i for i, ln in enumerate(mine) if ln.strip() == "return deltas"]
        self.assertEqual((len(lo), len(hi)), (1, 1))
        mine = textwrap.dedent("\n".join(mine[lo[0]:hi[0]])).splitlines()
        start = [i for i, ln in enumerate(prod) if ln.strip() == "deltas = {}"]
        self.assertEqual(len(start), 1)
        span = textwrap.dedent("\n".join(prod[start[0]:start[0] + len(mine) + 3])).splitlines()
        self.assertEqual(span[:-1], [*mine, *self.OMITTED])
        self.assertTrue(span[-1].startswith('blocks["normalization"]'), span[-1])
        self.assertEqual(len(mine), 6)

    def test_s7_bound_covers_the_import_closure(self):
        code = ("import sys, importlib, json; from pathlib import Path; R = Path(sys.argv[1]).resolve(); "
                "sys.path[:0] = [str(R / 'nd-unfolding'), str(R / 'nd-unfolding/ensemble')]; b = set(sys.modules); "
                "[importlib.import_module(n) for n in sys.argv[2:]]; "
                "print(json.dumps(sorted({str(Path(m.__file__).resolve().relative_to(R)) for k, m in sys.modules.items() "
                "if k not in b and getattr(m, '__file__', None) and Path(m.__file__).resolve().is_relative_to(R)})))")
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(REPO), *rpp.S7_MODULES], capture_output=True,
                           text=True, env={**os.environ, "OMP_NUM_THREADS": "1"})
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        ens = {p.relative_to(REPO).as_posix() for p in (REPO / "nd-unfolding/ensemble").glob("*.py")}
        closure = set(json.loads(r.stdout))
        self.assertEqual(closure - set(mpp.S7_BOUND) - ens, set())
        self.assertIn(S7M["fd_1b_score"]._VL.resolve().relative_to(REPO).as_posix(), mpp.S7_BOUND)   # loaded by path
        rows = mpp.bound_rows({})
        self.assertTrue(set(mpp.S7_BOUND) <= set(rows))
        self.assertEqual(len([f for f in rows if f.startswith(mpp.S7_PATHS["LAT_DIR"] + "/lat_")]), 10)

    def test_the_lateral_manifest_lists_the_committed_copies_under_sf1s_digests(self):
        """Real inputs: s1_assemble's own manifest reader accepts every committed copy under the written manifest."""
        sa = S7M["s1_assemble"]
        with tempfile.TemporaryDirectory() as t:
            path, shas = rpp.lateral_manifest(REPO, Path(t))
            listed = sa.load_manifest(path)
            self.assertEqual(len(listed), 10)
            for b in sa.LATERAL_BANDS:
                for i in (0, 1):
                    p = REPO / rpp.LAT_DIR / f"lat_{b}_{i}_b-_j-.npz"
                    sa.require_listed(p, listed, "lateral")
                    self.assertEqual(shas[p.name], sha(p.read_bytes()))

    def test_the_tar_is_checked_against_its_record_before_extraction(self):
        refs = load("s7_refs", HERE / "s7_refs.py")
        import tarfile
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "src" / "pscratch").mkdir(parents=True)
            (t / "src" / "pscratch" / "s1.npz").write_bytes(b"S1 bytes")
            tar = t / "a.tar"
            with tarfile.open(tar, "w") as tf:
                tf.add(t / "src" / "pscratch" / "s1.npz", arcname="pscratch/s1.npz")
            good = {"hpss_tar": "/home/x/a.tar", "member": "pscratch/s1.npz", "sha256": sha(b"S1 bytes"), "bytes": 8,
                    "tar_bytes": tar.stat().st_size, "tar_md5": hashlib.md5(tar.read_bytes()).hexdigest()}
            refs.check_tar(tar, good)
            for bad in ({"tar_md5": "0" * 32}, {"tar_bytes": good["tar_bytes"] + 1}, {"tar_md5": None}):
                with self.assertRaises(refs.Refused):
                    refs.check_tar(tar, {**good, **bad})
            spec = t / "s7.json"
            hsi = t / "hsi"                         # hsi -q "get <local> : <tar>": copy the tar to <local>
            hsi.write_text(f"#!/bin/sh\nset -- $2\n[ \"$1\" = get ] && [ \"$3\" = : ] || exit 9\ncp {tar} \"$2\"\n")
            hsi.chmod(0o755)
            for md5, want_rc in ((good["tar_md5"], 0), ("f" * 32, 2)):
                spec.write_text(json.dumps({"attempts": [{"attempt": "s7", "reference_tape": {**good, "tar_md5": md5}}]}))
                dest, work = t / f"dest-{want_rc}", t / f"work-{want_rc}"
                err = io.StringIO()
                with mock.patch("sys.stderr", err), mock.patch("sys.stdout"):
                    rc = refs.main(["--tables", f"{spec}:{sha(spec.read_bytes())}", "--dest", str(dest), "--work",
                                    str(work), "--hsi", str(hsi)])
                self.assertEqual(rc, want_rc, err.getvalue())
                self.assertTrue((work / "0.tar").is_file())                  # the fake hsi did fetch the tar
                got = sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file())
                if want_rc:
                    self.assertIn("md5 " + good["tar_md5"] + "; its archive record", err.getvalue())
                    self.assertEqual(got, [])                                # refused before any member was read
                else:
                    self.assertEqual(got, ["pscratch/s1.npz"])

    def test_the_preflight_refuses_a_fenced_a_linked_or_a_wrong_s1(self):
        """The module origin check has its own test; here the wrapper is a temporary dir holding only the fence."""
        with tempfile.TemporaryDirectory() as t, mock.patch.object(rpp, "s7_modules", lambda w: S7M):
            t = Path(t)
            (t / "prot").mkdir()
            f = t / "prot" / "s1_assembly.npz"
            f.write_bytes(b"not S1")
            (t / "free.npz").write_bytes(b"not S1")
            link = t / "link.npz"
            os.symlink(t / "free.npz", link)
            os.symlink(t / "prot", t / "alias")
            (t / "prot" / "sub").mkdir()
            os.symlink(t / "prot" / "sub", t / "dotdot")
            (t / "s1_assembly.npz").write_bytes(b"not S1")   # abspath(dotdot/../s1_assembly.npz) is this free file
            fence = fake_fence(t, real=t / "prot")
            for p, why in ((f, "protected path"), (t / "alias" / "s1_assembly.npz", "protected path"),
                           (link, "regular file"), (t / "dotdot" / ".." / "s1_assembly.npz", "parent directory")):
                with self.subTest(p=p), self.assertRaisesRegex(rpp.Refused, why):
                    rpp.s7_preflight(argparse.Namespace(s1_npz=p), t, fence)
            other = t / "other.npz"
            other.write_bytes(b"not S1")
            with self.assertRaisesRegex(rpp.Refused, "not S1's"):
                rpp.s7_preflight(argparse.Namespace(s1_npz=other), t, fake_fence(t))

    def test_the_two_bound_files_are_their_pinned_sha256(self):
        """The checkout's files pass; a pin that is not the file's bytes is refused, for each of the two."""
        self.assertEqual(sha((REPO / "nd-unfolding/ensemble/ens_ll5d_lat.py").read_bytes()), rpp.LAT_SHA256)
        self.assertEqual(sha((REPO / "nd-unfolding/v2_f2d_grade.py").read_bytes()), rpp.GRADER_SHA256)
        for name in ("LAT_SHA256", "GRADER_SHA256"):
            with self.subTest(name=name), mock.patch.object(rpp, name, "0" * 64):
                with self.assertRaisesRegex(rpp.Refused, "not the bound " + "0" * 64):
                    rpp.s7_modules(REPO)

    def test_a_module_loaded_from_elsewhere_is_refused(self):
        fake = type(sys)("s1_assemble")
        fake.__file__ = "/elsewhere/nd-unfolding/s1_assemble.py"
        with mock.patch.dict(sys.modules, {"s1_assemble": fake}):
            with self.assertRaisesRegex(rpp.Refused, "not the wrapper checkout"):
                rpp.s7_modules(REPO)


class RealDataRoots(unittest.TestCase):
    """The data central's row against the REAL ensemble_data root check (parse_cli, cli_paths, allowed_roots,
    check_reads_within), on a local fixture. Smoke 62995317 stopped there (rc 8, RC_STOP before create_out) because
    the package tests had only a fake wrapper: the staged reference under {REF} was outside every allowed root."""

    STAGE = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(mpp.REPO / "nd-unfolding/ensemble"))
        import ensemble_data
        cls.ed = ensemble_data
        cls.row = [a for a in json.loads(mpp.build()["tables/pilot-part-members.json"])["attempts"]
                   if a["attempt"] == "data-central"][0]

    def argv(self, t, cmd):
        """The row's cmd with its placeholders filled under t, and the staged roots moved under t/stage (the
        producer argv JSON with them, into the out-root): the same paths, rooted where this machine has them."""
        for d in ("refs", "root/table", "prod", *(f"stage/{n}" for n in ("inputs", "bank", "bank_detector",
                                                                          "inputs-flux"))):
            (t / d).mkdir(parents=True, exist_ok=True)
        argv_src = [c for i, c in enumerate(cmd) if i and cmd[i - 1] == "--argv-json"][0]
        moved = t / "root/argv.json"
        moved.write_text((mpp.REPO / argv_src.replace("{W}/", "")).read_text().replace(self.STAGE, str(t / "stage")))
        vals = {"{W}": str(mpp.REPO), "{REF}": str(t / "refs"), "{OUT}": str(t / "root/data-central"),
                "{ROOT}": str(t / "root"), "{TABLE}": str(t / "root/table/of_inputs_5d.table.npz"),
                "{PROD}": str(t / "prod")}
        out = []
        for i, c in enumerate(cmd[1:], 1):
            if cmd[i - 1] == "--argv-json":
                c = str(moved)
            for k, v in vals.items():
                c = c.replace(k, v)
            out.append(c.replace(self.STAGE, str(t / "stage")))
        return out

    def roots_check(self, argv):
        ed = self.ed
        a = ed.parse_cli(argv)
        ed.cli_paths(a)
        roots = ed.allowed_roots(a.out_root, a.producer_repo, [*a.input_root, Path(os.path.abspath(a.table)).parent], ())
        ed.check_reads_within(a, roots, ())
        return a

    def test_the_data_central_reads_lie_inside_ensemble_datas_roots(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t).resolve()
            a = self.roots_check(self.argv(t, self.row["cmd"]))
            self.assertTrue(str(a.reference).startswith(str(t / "refs") + "/"))
            self.assertIn(t / "refs", a.input_root)

    def test_without_ref_as_a_root_the_real_check_stops_as_the_smoke_did(self):
        cmd = list(self.row["cmd"])
        k = [i for i in range(len(cmd) - 1) if cmd[i] == "--input-root" and cmd[i + 1] == "{REF}"]
        self.assertEqual(len(k), 1)
        del cmd[k[0]:k[0] + 2]
        with tempfile.TemporaryDirectory() as t, self.assertRaisesRegex(self.ed.Stop, r"outside the allowed roots.*/refs/pscratch/"):
            self.roots_check(self.argv(Path(t).resolve(), cmd))


class RealMemberChecks(unittest.TestCase):
    """S5 through the REAL code: ll5d_member_checks -> rll.member_checks -> ens_ll5d_b.py rerun-check ->
    ens_capture.rerun_member_set, on this package's layout (each attempt's OUT is <root>/<attempt>, one product), with
    the committed 1662-row class manifest. Smoke 1 (62995317) stopped every ll5d_b member here with
    member_set.missing = 1661; #2027 gives rerun-check the member's own row. The fixture reference replaces only the
    member's own sha256 (the real reference is on tape); every other manifest row is the committed one."""

    MANIFEST = HERE.parent / "ll5d-launch-20261209" / "tables" / "rerun-manifest.tsv"
    OLD, NEW = "a" * 64, "b" * 64

    def setUp(self):
        import numpy as np
        self.np = np
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)
        self.rows = self.MANIFEST.read_text().splitlines()

    def tearDown(self):
        self.tmp.cleanup()

    def npz(self, path, pins):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as fh:
            self.np.savez(fh, x=self.np.zeros(3), meta=self.np.array(json.dumps({"pins_sha256": pins})))

    def check(self, name):
        product = name + ".npz"
        saved = self.t / "refs" / "refdir" / product
        self.npz(saved, self.OLD)
        mine = [r for r in self.rows if r.split("\t")[0] == product]
        self.assertEqual(len(mine), 1, product)
        manifest = self.t / "class-manifest.tsv"
        manifest.write_text("".join((f"{product}\t{sha(saved.read_bytes())}" if r in mine else r) + "\n"
                                    for r in self.rows))
        root = self.t / "main"
        out = root / name
        self.npz(out / product, self.NEW)
        truth, role, _ = rll.mlt.parse_product(product)
        controls = {k: {"pass": True} for k in (*rll.RESULT_CONTROLS, *rll.TRUTH_CONTROLS)}
        (out / "ensemble-union").mkdir()
        (out / "ensemble-union" / f"RUN-{truth}-{role}-a-b.json").write_text(
            json.dumps({"side_files": [{"product": product, "controls": controls}]}))
        member = {"name": name, "set": "rerun", "product": product}
        g = {"table": {"ref_dir": "refdir", "rerun_manifest": str(manifest),
                       "pins_pair": {"old": self.OLD, "new": self.NEW}},
             "wrapper": HERE.parents[6],                     # the repo: the real ens_ll5d_b.py
             "relocation_verdict": "PASS", "members": [member]}
        ns = argparse.Namespace(python=sys.executable, refs=self.t / "refs")
        a = argparse.Namespace(ll5d=(g, ns))
        res = rpp.ll5d_member_checks(a, {"attempt": name}, out, root)
        doc = json.loads((root / "rerun" / f"{name}.json").read_text())
        return res, doc

    def test_the_class_manifest_is_the_committed_one(self):
        self.assertEqual(len(self.rows), 1662)

    def test_each_ll5d_member_passes_the_real_rerun_check(self):
        for name in ("ll5d_ar23_central_T", mpp.EXTRA):
            with self.subTest(member=name):
                res, doc = self.check(name)
                self.assertEqual(doc["member_set"], {"missing": [], "extra": []})
                self.assertEqual((res["rerun"]["rc"], res["rerun"]["n_checked"], res["pass"]), (0, 1, True), res)


class FetchTails(unittest.TestCase):
    """fetch_part.sh, run by bash on a local PW: an attempt that stopped before making its directory still has its
    logs/<attempt>.err tailed (smoke 62995317's data-central.err was not fetched)."""

    def test_an_err_without_an_attempt_directory_is_tailed(self):
        src = mpp.build()["fetch_part.sh"].decode()
        with tempfile.TemporaryDirectory() as t:
            pw = Path(t).resolve() / "PW"
            (pw / "main/logs").mkdir(parents=True)
            (pw / "main/logs/data-central.err").write_text("ensemble_data: STOP: a named read lies outside\n")
            (pw / "main/logs/data-central.out").write_text("")
            (pw / "main/ll5d_x").mkdir()
            (pw / "main/logs/ll5d_x.err").write_text("an attempt's own err\n")
            line = f"  smoke)  PW=/pscratch/sd/j/josephrb/{mpp.PW_SMOKE} ;;\n"
            self.assertEqual(src.count(line), 1)
            r = subprocess.run(["bash", "-s", "fetch", "smoke"], input=src.replace(line, f"  smoke)  PW={pw} ;;\n"),
                               capture_output=True, text=True, timeout=60)
            self.assertIn("== TAIL main/logs/data-central.err (no attempt directory)\n"
                          "ensemble_data: STOP: a named read lies outside\n", r.stdout)
            self.assertEqual(r.stdout.count("an attempt's own err"), 1)      # the attempt loop's tail, not twice
            self.assertNotIn("FETCH-ERROR main/logs", r.stdout)

    def fetch(self, pw, shims=None):
        """The generated fetch, by bash, on PW; SHIMS: {command: bash body} put first on PATH (a stubbed failure)."""
        if FetchTails.SRC is None:                                     # one build per run: build() is the slow part
            FetchTails.SRC = mpp.build()["fetch_part.sh"].decode()
        src = FetchTails.SRC
        line = f"  smoke)  PW=/pscratch/sd/j/josephrb/{mpp.PW_SMOKE} ;;\n"
        self.assertEqual(src.count(line), 1)
        env = dict(os.environ)
        if shims:
            bindir = Path(tempfile.mkdtemp(dir=pw.parent))
            for name, body in shims.items():
                (bindir / name).write_text("#!/bin/bash\n" + body + "\n")
                (bindir / name).chmod(0o755)
            env["PATH"] = f"{bindir}:{env['PATH']}"
        return subprocess.run(["bash", "-s", "fetch", "smoke"], input=src.replace(line, f"  smoke)  PW={pw} ;;\n"),
                              capture_output=True, text=True, timeout=60, env=env)

    def tree(self, t):
        """A clean run tree (an attempt with its record and logs, an orphan err with its out, a table log, a staged
        reference outside the gate's roots) and a sealed sibling whose bytes must never be printed."""
        pw = Path(t).resolve() / "PW"
        (pw / "main/logs").mkdir(parents=True)
        (pw / "main/logs-table").mkdir()
        (pw / "main/ll5d_x").mkdir()
        (pw / "main/ll5d_x/run.json").write_text("{}\n")
        (pw / "main/ll5d_x/atime-ar23-toy-1-2.json").write_text('{"moved": []}\n')   # re-smoke 3: the guard's numbers
        (pw / "main/logs/ll5d_x.err").write_text("x err\n")
        (pw / "main/logs/data-central.err").write_text("err line\n")
        (pw / "main/logs/data-central.out").write_text("the paired out line\n")
        (pw / "main/logs-table/make-table.err").write_text("table err\n")
        (pw / "refs").mkdir()
        (pw / "refs/ref.npz").write_text("a reference\n")
        secret = Path(t).resolve() / "PW.sealed"
        (secret / "repeat/logs").mkdir(parents=True)
        (secret / "repeat/ll5d_x").mkdir()
        (secret / "jobid").write_text("424242\n")
        for f in ("x.npz", "repeat/logs/data-central.err", "repeat/ll5d_x/run.json", "repeat/logs/ll5d_x.err"):
            (secret / f).write_text("SEALED BYTES\n")
        return pw, secret

    def clean(self, r):
        self.assertNotIn("SEALED BYTES", r.stdout)
        self.assertNotIn(sha(b"SEALED BYTES\n"), r.stdout)                  # not even its digest
        self.assertNotIn(sha(b"424242\n"), r.stdout)
        self.assertNotIn("424242", r.stdout)

    SRC = None
    GATE = "FETCH-ERROR links, other names, odd names or non-directories in the read set (below): no log or record is read\n"

    def test_a_clean_tree_reads_every_reader_and_exits_0(self):
        with tempfile.TemporaryDirectory() as t:
            pw, _ = self.tree(t)
            (pw / "main.jobid").write_text("62995317\n")
            r = self.fetch(pw, {"sacct": "echo sacct-ok"})
            self.assertIn("main job 62995317\nrepeat job: none recorded (partial submit)\n", r.stdout)
            self.assertIn(f"== FILE {pw}/main/ll5d_x/run.json sha256={sha(b'{}' + bytes([10]))} bytes=3\n{{}}\n", r.stdout)
            self.assertIn("== TAIL main/logs/ll5d_x.err\nx err\n", r.stdout)
            atime = b'{"moved": []}\n'
            self.assertIn(f"== FILE {pw}/main/ll5d_x/atime-ar23-toy-1-2.json sha256={sha(atime)} bytes={len(atime)}\n"
                          + atime.decode(), r.stdout)
            self.assertIn("== TAIL main/logs/data-central.err (no attempt directory)\nerr line\n", r.stdout)
            self.assertIn("== TAIL main/logs/data-central.out\nthe paired out line\n", r.stdout)
            self.assertIn("== TAIL main/logs-table/make-table.err\ntable err\n", r.stdout)
            self.assertIn(f"{sha(b'a reference' + bytes([10]))}\t12\trefs/ref.npz\n", r.stdout)
            self.assertEqual([l for l in r.stdout.splitlines() if l.startswith("FETCH-ERROR")], [], r.stdout[-600:])
            self.assertEqual(r.returncode, 0)

    def test_a_link_another_name_or_an_odd_entry_in_the_read_set_stops_every_reader(self):
        """Reads 3-6 (codex-school2): each placement below is listed, no byte of the seal is printed, every log and
        record reader is skipped, the manifest still runs, the exit is 3."""
        def put(link, target):
            link.symlink_to(target)
            return f"{link}\n"
        def hard(name, target):
            os.link(target, name)
            return f"{name}\n"
        cases = {
            "an orphan err": lambda pw, s: put(pw / "main/logs/x2.err", s / "x.npz"),
            "an orphan out": lambda pw, s: ((pw / "main/logs/x3.err").write_text("e\n"),
                                            put(pw / "main/logs/x3.out", s / "x.npz"))[1],
            "a dangling err": lambda pw, s: put(pw / "main/logs/x4.err", s / "gone"),
            "a record": lambda pw, s: ((pw / "main/ll5d_x/run.json").unlink(),
                                       put(pw / "main/ll5d_x/run.json", s / "x.npz"))[1],
            "a directory in an attempt": lambda pw, s: put(pw / "main/ll5d_x/ensemble-union", s / "repeat/ll5d_x"),
            "deep in an attempt": lambda pw, s: ((pw / "main/ll5d_x/ensemble-union").mkdir(),
                                                 put(pw / "main/ll5d_x/ensemble-union/RUN-a.json", s / "x.npz"))[1],
            "a logs dir, no orphan": lambda pw, s: ((pw / "repeat").mkdir(),
                                                    put(pw / "repeat/logs", s / "repeat/ll5d_x"))[1],
            "a logs dir with an orphan": lambda pw, s: ((pw / "repeat").mkdir(),
                                                        put(pw / "repeat/logs", s / "repeat/logs"))[1],
            "a pass dir with an attempt": lambda pw, s: put(pw / "repeat", s / "repeat")[:-1] + " (a link)\n",
            "the top logs dir": lambda pw, s: put(pw / "logs", s / "repeat/logs")[:-1] + " (a link)\n",
            "a hard-linked record": lambda pw, s: ((pw / "main/ll5d_x/run.json").unlink(),
                                                   hard(pw / "main/ll5d_x/run.json", s / "x.npz"))[1],
            "a hard-linked orphan err": lambda pw, s: hard(pw / "main/logs/x6.err", s / "repeat/logs/data-central.err"),
            "a file where logs must be a directory": lambda pw, s: ((pw / "repeat").mkdir(),
                                                                    (pw / "repeat/logs").write_text("x\n"),
                                                                    f"{pw}/repeat/logs (not a directory)\n")[2],
            "a control character in a name": lambda pw, s: ((pw / "main/logs/a\x01.err").write_text("e\n"),
                                                            f"$'{pw}/main/logs/a\\001.err'\n")[1],
        }
        for what, plant in cases.items():
            with self.subTest(entry=what), tempfile.TemporaryDirectory() as t:
                pw, secret = self.tree(t)
                listed = plant(pw, secret)
                r = self.fetch(pw)
                self.clean(r)
                self.assertIn(self.GATE, r.stdout)
                self.assertIn(listed, r.stdout.split(self.GATE, 1)[1].split("== MANIFEST", 1)[0])
                self.assertNotIn("== TAIL", r.stdout)
                self.assertNotIn("== FILE", r.stdout)
                self.assertIn("== MANIFEST", r.stdout)
                self.assertEqual(r.returncode, 3)

    def test_a_linked_pw_is_a_stop_and_nothing_is_read(self):
        with tempfile.TemporaryDirectory() as t:
            pw, secret = self.tree(t)
            real = pw.rename(pw.parent / "PW.real")
            pw.symlink_to(secret)
            r = self.fetch(pw)
            self.clean(r)
            self.assertEqual(r.stdout, f"STOP {pw} is a link: nothing under it is read\n")
            self.assertEqual(r.returncode, 2)
            self.assertTrue(real.is_dir())

    def test_a_job_id_is_read_only_from_one_regular_name_holding_one_id(self):
        bad = "FETCH-ERROR main.jobid is a link, has another name or is not a regular file; not read\n"
        cases = {
            "a link": (lambda pw, s: (pw / "main.jobid").symlink_to(s / "jobid"), bad),
            "a hard link": (lambda pw, s: os.link(s / "jobid", pw / "main.jobid"), bad),
            "a directory": (lambda pw, s: (pw / "main.jobid").mkdir(), bad),
            "not an id": (lambda pw, s: (pw / "main.jobid").write_text("12a\n"),
                          "FETCH-ERROR main.jobid does not hold one job id\n"),
        }
        for what, (plant, want) in cases.items():
            with self.subTest(jobid=what), tempfile.TemporaryDirectory() as t:
                pw, secret = self.tree(t)
                plant(pw, secret)
                r = self.fetch(pw, {"sacct": "echo SACCT-CALLED"})
                self.clean(r)
                self.assertIn(want, r.stdout)
                self.assertNotIn("main job", r.stdout)
                self.assertNotIn("SACCT-CALLED", r.stdout)
                self.assertEqual(r.returncode, 3)

    def test_the_manifest_lists_a_file_with_another_name_unhashed_and_refuses_odd_names(self):
        """Outside the gate's roots (refs/), only the manifest reads: a second name of a sealed file is listed, not
        hashed (tar extraction can make hard links legitimately, so it is not an error); a tab or newline name is
        a FETCH-ERROR, unhashed (read 5: the old tab-split read 'refs/x<TAB>y' as 'refs/x', a link to the seal)."""
        with tempfile.TemporaryDirectory() as t:
            pw, secret = self.tree(t)
            os.link(secret / "x.npz", pw / "refs/h")
            r = self.fetch(pw)
            self.clean(r)
            self.assertIn("not-hashed\t-\trefs/h\t(the file has another name)\n", r.stdout)
            self.assertEqual(r.returncode, 0)
        for name, shown in (("x\ty", "$'refs/x\\ty'"), ("x\ny", "$'refs/x\\ny'")):
            with self.subTest(name=repr(name)), tempfile.TemporaryDirectory() as t:
                pw, secret = self.tree(t)
                (pw / "refs/x").symlink_to(secret / "x.npz")
                (pw / "refs" / name).write_text("plain\n")
                r = self.fetch(pw)
                self.clean(r)
                self.assertIn(f"FETCH-ERROR a file name holds a control character, not hashed: {shown}\n", r.stdout)
                self.assertIn("FETCH-ERROR the manifest is incomplete", r.stdout)
                self.assertEqual(r.returncode, 3)

    def test_every_failed_read_is_a_fetch_error(self):
        tail_fails = 'case "${@: -1}" in *{0}) echo stubbed >&2; exit 1 ;; esac; exec /usr/bin/tail "$@"'
        cases = {
            "the gate's scan": ({"find": 'for a in "$@"; do [ "$a" = -name ] && exit 1; done; exec /usr/bin/find "$@"'},
                                ["FETCH-ERROR the scan of main failed", "(the scan of main failed)"]),
            "an orphan tail": ({"tail": tail_fails.replace("{0}", "data-central.err")},
                               ["FETCH-ERROR tail main/logs/data-central.err (no attempt directory)"]),
            "an attempt's tail": ({"tail": tail_fails.replace("{0}", "ll5d_x.err")}, ["FETCH-ERROR tail main/logs/ll5d_x.err"]),
            "the table tail": ({"tail": tail_fails.replace("{0}", "make-table.err")},
                               ["FETCH-ERROR tail main/logs-table/make-table.err"]),
            "a hash": ({"sha256sum": "exit 1"}, ["FETCH-ERROR hash or size of {pw}/main/ll5d_x/run.json",
                                                 "FETCH-ERROR hash or size of main/ll5d_x/run.json",
                                                 "FETCH-ERROR the manifest is incomplete"]),
            "a silent sort": ({"sort": "exit 1"}, ["FETCH-ERROR sort rc 1", "FETCH-ERROR the manifest is incomplete"]),
        }
        for what, (shims, wants) in cases.items():
            with self.subTest(failed=what), tempfile.TemporaryDirectory() as t:
                pw, _ = self.tree(t)
                r = self.fetch(pw, shims)
                for want in wants:
                    self.assertIn(want.replace("{pw}", str(pw)), r.stdout)
                self.assertEqual(r.returncode, 3)

    def test_a_record_parent_that_is_not_a_directory_is_a_fetch_error(self):
        """Read 7, BLOCKER 1: a file where an attempt's ensemble-union, product or product/ensemble-union must be
        made the union-record globs miss silently, exit 0."""
        for q in ("ensemble-union", "product", "product/ensemble-union"):
            with self.subTest(parent=q), tempfile.TemporaryDirectory() as t:
                pw, _ = self.tree(t)
                (pw / "main/ll5d_x" / q).parent.mkdir(parents=True, exist_ok=True)
                (pw / "main/ll5d_x" / q).write_text("x\n")
                r = self.fetch(pw)
                self.assertIn(f"FETCH-ERROR main/ll5d_x/{q} is not a directory; its records are not read\n", r.stdout)
                self.assertEqual(r.returncode, 3)

    @unittest.skipUnless(subprocess.run(["bash", "-O", "lastpipe", "-c", "true"], capture_output=True).returncode == 0,
                         "this bash has no lastpipe (macOS ships 3.2); NERSC's bash 5 does")
    def test_a_silent_sort_failure_is_caught_even_under_lastpipe(self):
        """Read 7, BLOCKER 2: under lastpipe the manifest's row stage must still be a subshell, so PIPESTATUS is read."""
        if FetchTails.SRC is None:
            FetchTails.SRC = mpp.build()["fetch_part.sh"].decode()
        with tempfile.TemporaryDirectory() as t:
            pw, _ = self.tree(t)
            bindir = Path(t) / "bin"
            bindir.mkdir()
            (bindir / "sort").write_text("#!/bin/bash\nexit 1\n")
            (bindir / "sort").chmod(0o755)
            line = f"  smoke)  PW=/pscratch/sd/j/josephrb/{mpp.PW_SMOKE} ;;\n"
            r = subprocess.run(["bash", "-O", "lastpipe", "-s", "fetch", "smoke"],
                               input=FetchTails.SRC.replace(line, f"  smoke)  PW={pw} ;;\n"), capture_output=True,
                               text=True, timeout=60, env={**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}"})
            self.assertIn("FETCH-ERROR sort rc 1", r.stdout)
            self.assertEqual(r.returncode, 3)

    def test_a_present_file_of_the_wrong_type_is_a_fetch_error(self):
        with tempfile.TemporaryDirectory() as t:
            pw, _ = self.tree(t)
            (pw / "main/ll5d_x/run.json").unlink()
            (pw / "main/ll5d_x/run.json").mkdir()
            (pw / "main/logs/dir.err").mkdir()
            (pw / "main/logs/x5.err").write_text("e\n")
            (pw / "main/logs/x5.out").mkdir()
            r = self.fetch(pw)
            for want in (f"FETCH-ERROR {pw}/main/ll5d_x/run.json is not a regular single-name file; not read",
                         "FETCH-ERROR main/logs/dir.err (no attempt directory) is not a regular single-name file",
                         "FETCH-ERROR main/logs/x5.out is not a regular single-name file; not read"):
                self.assertIn(want, r.stdout)
            self.assertEqual(r.returncode, 3)

if __name__ == "__main__":
    unittest.main()
