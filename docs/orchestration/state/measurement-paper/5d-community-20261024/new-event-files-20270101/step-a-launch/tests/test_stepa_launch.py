#!/usr/bin/env python3
"""Tests of step-a-launch (local; no NERSC, nothing from MINERvA).   python3 -B tests/test_stepa_launch.py

The login step runs for real on a fake scratch, with stand-ins for Slurm's commands and a real sparse clone of this repository at M.  The fetch reads made-up
files in the places where the job writes them.  The job itself is tested in ../step-a/tests."""
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[8]
P = "/pscratch/sd/j/josephrb"
GIT = shutil.which("git")
TOKEN = "ACK-COV2D-T1"
DONE = "-- 1 checks done 12:34:56Z\nSTEPA rc=0 DONE end=2027-01-20T01:02:03Z\n"
SECRET = "SECRET-VALUE"
SIZE = 7654


def load(name):
    spec = importlib.util.spec_from_file_location(name, PKG / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK = load("mk_connect")
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


class Base(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.bin = self.d / "ps", self.d / "bin"
        self.ps.mkdir()
        self.bin.mkdir()
        self.w, self.stage, self.code = (self.ps / f"stepa-t2{x}" for x in ("", "-stage", "-code"))
        sc = 'echo "JobId=777 JobName=stepa_tables2 Account=${T_ACC:-m5425} TimeLimit=${T_TL:-03:30:00} QOS=${T_QOS:-regular_1} NumNodes=${T_NN:-1-1} NumCPUs=256 JobState=PENDING Reason=${T_WHY:-JobHeldUser} x"'
        for n, b in {"squeue": 'printf "%s" "${SQ:-}"', "sacct": 'printf "%s" "${SA:-}"', "iris": 'echo "m5425 0.0 10100.0 ${USED-319.3} ${ALL-10100.0}"',
                     "lfs": 'echo "      /pscratch 19283522952  ${LIMIT:-21474836480} 32212254720       - ${FILES:-9021743}  ${FMAX:-10000000} 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; '
                               '[ -z "${SBFAIL:-}" ] || exit 1; echo "${SBOUT:-777}"', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{REL:-0}}"; fi; {sc}',
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"'}.items():
            (self.bin / n).write_text("#!/bin/bash\n" + b + "\n")
            (self.bin / n).chmod(0o755)

    def sh(self, name, arg, **env):
        ed = [(f"\nP={P}\n", f"\nP={self.ps}\n")]
        if name == "submit_remote.sh":
            ed += [("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={REPO}\n")]
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        src = subst((PKG / name).read_text(), *ed)
        return subprocess.run(["bash", "-s", arg], input=src, capture_output=True, text=True, timeout=300,
                              env={**clean, "PATH": f"{self.bin}:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, **env):
        return self.sh("submit_remote.sh", "submit", **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def fetch(self, **env):
        return self.sh("fetch_remote.sh", "fetch", **env)


class Run(Base):
    M = re.search(r"^M=(\w+)$", (PKG / "submit_remote.sh").read_text(), re.M).group(1)

    def test_submit_then_fetch(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        self.assertRegex(c[0], rf"^sbatch --parsable --hold --licenses=scratch --chdir {self.stage} {self.code}/docs/\S+/new-event-files-20270101/step-a/job\.sh {self.code} {self.M}$")
        self.assertIn("job 777 stepa_tables2 regular 03:30:00 array=- -\n777|stepa_tables2|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual((list(self.w.iterdir()), [p.name for p in self.stage.iterdir()]), ([], ["job.jobid"]))
        print("\nMEASURED", re.search(r"clone files=\d+", r.stdout).group(0))
        job = next(self.code.rglob("step-a/job.sh"))
        head = dict(re.findall(r"^#SBATCH --([\w-]+)=(\S+)$", job.read_text(), re.M))       # what the read-back asks for is what the job script says
        self.assertEqual(head, {"job-name": "stepa_tables2", "account": "m5425", "constraint": "cpu", "qos": "regular", "nodes": "1", "ntasks": "1", "cpus-per-task": "256",
                                "time": "03:30:00", "signal": "B:TERM@180"})
        self.assertIn("\nW=$P/stepa-t2\n", job.read_text())
        self.assertEqual(len((job.parent / "files.tsv").read_text().splitlines()), int(re.search(r"TABLES=(\d+)", (PKG / "fetch_remote.sh").read_text()).group(1)))
        for f in ("rootio.py", "reading.py", "private_params.py", "columns.patch"):
            self.assertTrue((job.parents[1] / "read-test" / f).is_file(), f)
        again = self.submit()
        self.assertEqual((again.returncode, "exists" in again.stdout, len(self.calls())), (2, True, 2))

        names = sorted(f"{r[7]}/{r[0]}.npz" for r in (ln.split("\t") for ln in (job.parent / "files.tsv").read_text().splitlines()))
        none = self.w / "no-exposure"                                                       # two old files of step 0 without exposure: named, no table
        none.mkdir()
        for n in ("old_data_1A_5", "old_data_1L_14"):
            names.remove(f"step0/{n}.npz")
            (none / f"{n}.json").write_text(SECRET)
        for d in ("A", "step0"):
            (self.w / "tables" / d).mkdir(parents=True)
        for n in names:                                                                     # empty space on disk, all of one size that nobody may see
            with open(self.w / "tables" / n, "wb") as fh:
                fh.write(n.encode())
                fh.truncate(SIZE)
        rows = [f"{sha(self.w / 'tables' / n)}  {SIZE}  {n}\n" for n in names]
        first = f"{rows[0][:64]}  {names[0]}"
        (self.w / "tables.sha256").write_text("".join(rows))
        for f in ("evlogs/old-1L.log", "counts/old-1L.jsonl"):
            (self.w / f).parent.mkdir(parents=True)
            (self.w / f).write_text(SECRET)
        (self.stage / "slurm-777.out").write_text(DONE)
        ok = {"SA": "777|stepa_tables2|m5425|regular_1|COMPLETED|0:0|x\n777.batch|batch|m5425||COMPLETED|0:0|x\n"}
        before = sorted((p, p.stat().st_mtime_ns) for p in self.ps.rglob("*") if p.is_file() and ".git" not in p.parts)
        r = self.fetch(**ok)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        self.assertIn(f"the whole list has sha256={sha(self.w / 'tables.sha256')}\n{first}\n", r.stdout)
        self.assertIn(DONE.split("\n", 1)[1], r.stdout)
        self.assertIn("\ncounts/old-1L.jsonl\nevlogs/old-1L.log\nno-exposure/old_data_1A_5.json\nno-exposure/old_data_1L_14.json\ntables.sha256\n", r.stdout)
        self.assertIn("all 1919 checked, 2 of 1921 named without exposure;", r.stdout)
        for no in (SECRET, f" {SIZE}", f"={SIZE}", "bytes", "\ntables/A/"):           # no count, no size of a table, and each table's name once
            self.assertNotIn(no, r.stdout)
        self.assertEqual(before, sorted((p, p.stat().st_mtime_ns) for p in self.ps.rglob("*") if p.is_file() and ".git" not in p.parts))
        r = self.fetch(SQ="777\n", **ok)
        self.assertEqual((r.returncode, "has not ended" in r.stdout, "1 checks done" in r.stdout), (2, True, False))
        r = self.fetch(SA="777|stepa_tables2|m5425|regular_1|FAILED|2:0|x\n")
        self.assertEqual((r.returncode, "JOB NOT GOOD: Slurm says [FAILED 2:0]" in r.stdout, "1 checks done" in r.stdout), (3, True, True))
        z, x64 = "12:34:56Z", "0a" * 32
        own = [f"host=nid001234 job=777 cpus=256 start=2027-01-20T01:02:03Z M={'ab' * 20}", f"-- 1 checks done {z}", f"-- 2 store reached through root://fndca1.fnal.gov:1095/ {z}", f"-- 3 program {x64} and slim copies there {z}",
               f"-- 4 period 1L done, and the same as version 2 {z}", f"-- 5 all periods done {z}", "protected flux file before: [1, 2] x", "times of 1835 of our event files unchanged", "SLIM: 86 new files there",
               "SLIM new_mc_1L_0, try 2, failed: number-of-rows", "SLIM new_data_1A_12: the store says [] bytes, the list of 1 January 99", "BUILD| make: *** [x] Error 2", "RUN old-1L-ordinary rc=124", "RUN weights rc=0", "CODE number-of-rows",
               "CODE number-of-rows in old-1L-make", "CODE its log says: Can't find, in new-1P", "SAME AS VERSION 2: new 1L", "TABLES old 1A: all written", "TABLES COMPLETE: 1919 of 1921", "NO TABLE old_data_1L_14: no exposure, no rows", "NO TABLE old_data_1A_5: no exposure, with rows", "FAILED: old-1A new-1B",
               "COLUMNS mc: 1130 used in a whole file, not in the slim copies' list: []", "STOP only [123] KiB free in /dev/shm", "STOP period 1L; the others weren't started", "slurmstepd: error: x", "STEPA rc=2 STOP end=2027-01-20T01:02:03Z"]
        hit = {"STOP ref: 4711 rows, the files have 4712": "STOP ref: # rows, the files have #", "STOP rows_4711": "STOP rows_#", "STOP x4711y": "STOP x#y", "CODE rows 4711": "CODE rows #", "CODE number-of-rows in old-1L-make 4711": "CODE number-of-rows in old-#L-make #",
               "CODE its log says: 4711, in old-1L": "CODE its log says: #, in old-#L", "SLIM new_mc_1L_0, try 2, failed: 4711": "SLIM new_mc_#L_#, try #, failed: #", "SLIM: 4711 new files there": "SLIM: # new files there", "RUN old-1L rc=0 events=4711": "RUN old-#L rc=# events=#",
               "RUN old-1L rc=4711": "RUN old-#L rc=#", "TABLES: 4711 KiB": "TABLES: # KiB", "TABLES COMPLETE: 4711": "TABLES COMPLETE: #", "NO TABLE old_data_1L_14: no exposure, 4711 rows": "NO TABLE old_data_#L_#: no exposure, # rows", "TABLES old 1A: 4711 written": "TABLES old #A: # written", "SAME AS VERSION 2: 4711": "SAME AS VERSION #: #",
               "FAILED: old-1A 4711": "FAILED: old-#A #", "STOP only [4711] KiB": "STOP only [#] KiB", "NOT REACHED: 4711": "NOT REACHED: #"}
        gone = ["ValueError: shape (4711,)", "selected 4711 events", " STOP 4711", "-- 4 period 1L done, 4711", "-- 6 x4711", "host=nid1 job=777 cpus=256 start=4711", "times of 4711 of our event files unchanged", "STEPA rc=0 DONE end=4711", "COLUMNS mc: 4711 rows"]
        (self.stage / "slurm-777.out").write_text("\n".join([*own, *hit, *gone]) + "\n")
        for env in (ok, {"SA": "777|stepa_tables2|m5425|regular_1|FAILED|2:0|x\n"}):
            r = self.fetch(**env)
            self.assertNotIn("471", re.search(r"(?s)== FILE [^\n]*\n(.*?)== END", r.stdout).group(1))      # the sums of the tables can hold these digits by chance
            self.assertNotRegex(r.stdout, r"\b471[12]\b")
            self.assertIn("\n" + "\n".join([*own, *hit.values()]) + "\n(a line", r.stdout)
            self.assertEqual(r.stdout.count("stays on scratch)"), len(gone))
        (self.stage / "slurm-777.out").write_text(DONE)
        def bad(want, **kw):
            r = self.fetch(**{**ok, **kw})
            self.assertEqual((r.returncode, want in r.stdout, "== TABLES" in r.stdout, f" {SIZE}" in r.stdout), (3, True, False, False), want + r.stdout[-1500:])
        pinned, one = self.w / "tables.sha256", self.w / "tables" / names[5]
        whole = one.read_bytes()
        for change, want in ((rows[1:], "exactly the pinned"), (rows + rows[:1], "exactly the pinned"), ([*rows[1:], rows[1]], "exactly the pinned"), ([rows[0].replace("A/", "A/x"), *rows[1:]], "exactly the pinned"),
                             ([rows[0][:60] + rows[0][64:], *rows[1:]], "another form"), (["g" + rows[0][1:], *rows[1:]], "another form"), ([rows[0].replace(f" {SIZE} ", " 0 "), *rows[1:]], "another form"),
                             ([rows[0].replace(f" {SIZE} ", f" {SIZE + 1} "), *rows[1:]], f"{names[0]} has another size"), (["0" * 64 + rows[0][64:], *rows[1:]], f"{names[0]}: FAILED")):
            pinned.write_text("".join(change))
            bad(want)
        pinned.write_text("".join(rows))
        one.write_bytes(b"x" + whole[1:])
        bad(f"{names[5]}: FAILED")
        one.write_bytes(whole[:-1])
        bad(f"{names[5]} has another size")
        one.unlink()
        bad(f"missing {names[5]}")
        one.symlink_to(self.w / "tables" / names[6])
        bad(f"{names[5]} has another size, or isn't a plain file")
        self.assertNotIn("FAILED", self.fetch(**ok).stdout)                                 # what isn't a plain file isn't read
        one.unlink()
        one.write_bytes(whole)
        (self.w / "tables/A/more.npz").write_bytes(b"1")
        bad("too many A/more.npz")
        (self.w / "tables/A/more.npz").unlink()
        for n in ("old_data_1A_0", "new_data_1A_0", "old_mc_1A_0", "x"):                   # only an old data file of step 0 may be named without a table
            (none / f"{n}.json").write_text("x")
            bad(f"not an old data file of step 0 alone: {n}.json")
            (none / f"{n}.json").unlink()
        (none / "old_data_1L_14.json").rename(self.d / "kept")
        bad("exactly the pinned")                                                          # neither a table nor a name
        (self.d / "kept").rename(none / "old_data_1L_14.json")
        none.rename(self.d / "kept")
        bad("no folder no-exposure")
        none.symlink_to(self.d / "kept")
        bad("no folder no-exposure")
        none.unlink()
        (self.d / "kept").rename(none)
        for d in ("", "/A", "/step0"):                                                     # a folder that is a link isn't followed
            t = self.w / f"tables{d}"
            t.rename(self.d / "moved")
            t.symlink_to(self.d / "moved")
            (self.d / "moved/behind-the-link.npz").write_bytes(b"1")
            bad(f"{t} isn't a plain folder")
            self.assertNotIn("behind-the-link", self.fetch(**ok).stdout)
            (self.d / "moved/behind-the-link.npz").unlink()
            t.unlink()
            (self.d / "moved").rename(t)
        listed = job.parent / "files.tsv"
        text = listed.read_text()
        listed.write_text(text.replace("new_data_1A_0\t", "new_data_1A_9\t"))
        bad("the pinned list of the tables isn't there")
        listed.write_text(text)
        pinned.unlink()
        bad("MISSING")
        pinned.symlink_to("/etc/hosts")
        bad("MISSING")
        pinned.unlink()
        pinned.write_text("".join(rows))
        self.assertEqual(self.fetch(**ok).returncode, 0)
        (self.stage / "slurm-777.out").write_text("x" * 99 + "\n" + "STOP 4711\n" * 300000)
        r = self.fetch(**ok)
        self.assertEqual((r.returncode, "TOO LONG" in r.stdout, len(r.stdout) < 400000, re.search(r"\b4711\b", r.stdout)), (3, True, True, None))
        (self.stage / "slurm-777.out").unlink()
        r = self.fetch(**ok)
        self.assertEqual((r.returncode, "MISSING" in r.stdout), (3, True))

    def test_what_stops_the_submit(self):
        for why, env in (("is queued or running", {"SQ": "5 stepa_tables2 PENDING\n"}), ("already started", {"SA": "5|stepa_tables2|FAILED|12\n"}), ("cov2d job is unended", {"SA": "5|cov2d_x|RUNNING|12\n"}),
                         ("half the m5425", {"USED": "10099.5"}), *(("half the m5425", {"USED": x}) for x in (".", "", "3.", ".5", "1.2.3", "-1")), *(("half the m5425", {"ALL": x}) for x in (".", "10100.0.1")),
                         ("a cov2d job is queued", {"SQ": "5 cov2d_x RUNNING\n"}), ("a cov2d job is queued", {"SQ": "5 other RUNNING\n6 cov2d_y PENDING\n"}), *(("scratch room", {"LIMIT": x}) for x in ("0", "-", "3e9", "9e10", "21474836480.5")),
                         ("scratch room", {"FMAX": "1.0e7"}), ("scratch room", {"FILES": "9999000"}), ("Slurm input variable", {"SBATCH_QOS": "debug"})):
            with self.subTest(why, env=env):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])

    def test_a_wrong_job_is_cancelled(self):
        for env, call in (*(({k: v}, "scancel 777") for k, v in (("T_ACC", "m3246"), ("T_TL", "04:00:00"), ("T_QOS", "shared"), ("T_NN", "2-2"), ("T_WHY", "Priority"), ("REL", "1"))),
                          ({"SBFAIL": "1"}, "scancel -u josephrb -n stepa_tables2"), ({"SBOUT": "what"}, "scancel -u josephrb -n stepa_tables2")):
            with self.subTest(env):
                r = self.submit(**env)
                self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, call, False), r.stdout[-600:])
                if "T_TL" in env:
                    self.assertIn("read back: JobName=stepa_tables2 Account=m5425 TimeLimit=04:00:00 QOS=regular_1 NumNodes=1-1 NumCPUs=256 JobState=PENDING Reason=JobHeldUser\n", r.stdout)
                (self.d / "calls").unlink()
                for x in list(self.ps.iterdir()):
                    shutil.rmtree(x)


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Launcher(unittest.TestCase):
    NAME = "connect_stepa.sh"

    def test_it_is_what_the_generator_makes(self):
        self.assertEqual((PKG / self.NAME).read_text(), MK.make())

    def setUp(self):
        self.d = Path(fts.mkdtemp("stepa-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        shutil.copy(PKG / "submit_remote.sh", self.pkg)
        src = (PKG / self.NAME).read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap", STOPFILE=f"{self.d}/NERSC-STOP").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; echo log >&2; exit ${{T_RC:-0}}')

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        cases = [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                 (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", "--check-only"),
                 *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch", "../x"), ("fetch", "--check-only", "x"), ("debug",)))]
        for rc, *args in cases:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.d / "NERSC-STOP").symlink_to("nowhere")
        for m in (("submit",), ("fetch",)):
            r = self.go(self.sha, TOKEN, *m)
            self.assertEqual((r.returncode, "NERSC-STOP exists" in r.stdout), (3, True))
        (self.d / "NERSC-STOP").unlink()
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode in ("submit", "fetch"):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, mode, T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / f"{mode}_remote.sh").read_bytes())
            out, = (self.d / "out").glob(mode + "-*")
            self.assertEqual(((out / "s.out").read_text(), (out / "s.err").read_text(), (out / "s-rc.txt").read_text()), ("remote\n", "log\n", "2\n"))


if __name__ == "__main__":
    unittest.main()
