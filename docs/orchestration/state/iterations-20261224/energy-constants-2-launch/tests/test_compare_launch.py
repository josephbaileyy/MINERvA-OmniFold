#!/usr/bin/env python3
"""Tests of energy-constants-2-launch (local; no NERSC, no event file).   python3 -B tests/test_compare_launch.py

The login step runs for real on a fake scratch, with stand-ins for Slurm's commands and a real sparse clone of this repository at M. Science's real job script
then runs from that clone, in its own local-test mode, with a stand-in for Python that writes the job's files. The fetch and the unpacker read what it left."""
import hashlib
import importlib.util
import io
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
REPO = Path(__file__).resolve().parents[6]
P = "/pscratch/sd/j/josephrb"
GIT = shutil.which("git")
TOKEN = "ACK-COV2D-T1"
SECRET = "SECRET-VALUE"
REF_SHA = "804a7950d334a904bd700c0dff7b5ed1e115c32fa6354891d8a20aef4373b6cd"


def load(name):
    spec = importlib.util.spec_from_file_location(name, PKG / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK, UN = load("mk_connect"), load("unpack_compare")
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
        self.ref = self.d / "first-result.json"
        self.ref.write_text("the first result, made up\n")
        self.bin.mkdir()
        self.w, self.stage, self.code = (self.ps / f"energy-constants-r2{x}" for x in ("", "-stage", "-code"))
        sc = 'echo "JobId=777 JobName=energy_compare Account=${T_ACC:-m5425} TimeLimit=${T_TL:-00:30:00} QOS=${T_QOS:-regular_1} NumNodes=${T_NN:-1-1} JobState=PENDING Reason=${T_WHY:-JobHeldUser} x"'
        for n, b in {"squeue": 'printf "%s" "${SQ:-}"', "sacct": 'printf "%s" "${SA:-}"', "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch 19283522952  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; [ -z "${SBFAIL:-}" ] || exit 1; echo "${SBOUT:-777}"', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{REL:-0}}"; fi; {sc}',
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     # the event files: what the list says, except for the one that a test spoils
                     "stat": 'if [ "$1 $2" = "-c %u %F %s %n" ]; then shift 2; printf "%s\\n" "$@" | awk \'NR == FNR {w[$0]; next} {k = $0; sub(/^.* [/]/, "/", k)} k in w\' - "$T/files"; else exec /usr/bin/stat "$@"; fi'}.items():
            (self.bin / n).write_text("#!/bin/bash\n" + b + "\n")
            (self.bin / n).chmod(0o755)

    def files(self, edit=None):
        """what stat says of the 2,307 files"""
        m = re.search(r"^M=(\w+)$", (PKG / "submit_remote.sh").read_text(), re.M).group(1)
        lst, pkg = (re.search(rf"^{k}=(\S+)", (PKG / "submit_remote.sh").read_text(), re.M).group(1) for k in ("LIST", "PKG"))
        show = lambda f: subprocess.run([GIT, "-C", str(REPO), "show", f"{m}:{f}"], capture_output=True, text=True, check=True).stdout
        size = {q[3]: q[1] for q in (ln.split("\t") for ln in show(lst).splitlines()[1:])}
        root = f"{P}/minerva/minerva_large_files/"
        rows = [f"{os.getuid()} regular file {size[p.removeprefix(root)]} {p}" for p in show(f"{pkg}/event-paths.txt").splitlines()]
        self.assertEqual(len(rows), 2307)
        if edit:
            rows[1000] = edit(rows[1000])
        (self.d / "files").write_text("\n".join(r for r in rows if r) + "\n")

    def sh(self, name, arg, text=True, **env):
        ed = [(f"\nP={P}\n", f"\nP={self.ps}\n")]
        if name == "submit_remote.sh":                                    # the clone's list still has the cluster's paths; the first result is a made-up file
            ed += [("\nREF=$P/energy-constants-r1/out/result.json ", f"\nREF={self.ref} "), (f"\nREF_SHA={REF_SHA}\n", f"\nREF_SHA={hashlib.sha256(b'the first result, made up' + bytes([10])).hexdigest()}\n")]
            ed += [("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={REPO}\n"), ('r="$P/minerva', f'r="{P}/minerva')]
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        src = subst((PKG / name).read_text(), *ed)
        return subprocess.run(["bash", "-s", arg], input=src if text else src.encode(), capture_output=True, text=text, timeout=300,
                              env={**clean, "PATH": f"{self.bin}:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, **env):
        return self.sh("submit_remote.sh", "submit", **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def fetch(self, **env):
        r = self.sh("fetch_remote.sh", "fetch", text=False, **env)
        return r.returncode, r.stdout, r.stderr.decode()

    def unpack(self, tar, log):
        closed = self.d / "closed"
        shutil.rmtree(closed, ignore_errors=True)
        f = closed / "fetch-20261228T010203Z"
        closed.mkdir(mode=0o700)
        f.mkdir(mode=0o700)
        (f / "s.out").write_bytes(tar)
        (self.d / "s.err").write_text(log)
        with mock.patch("sys.stdout", io.StringIO()) as out:
            rc = UN.main([f.name, str(self.d / "s.err")], closed)
        return rc, out.getvalue(), f / "unpacked"


class Run(Base):
    def job(self, rc=0):
        """science's job script from the clone, with a made-up world of one file and a stand-in for its program"""
        pkg = self.code / re.search(r"^PKG=(\S+)", (PKG / "submit_remote.sh").read_text(), re.M).group(1)
        world = self.d / "world"
        rel = "Data/Playlist1A/MasterAnaDev_data_AnaTuple_run00000001_Playlist.root"
        (world / rel).parent.mkdir(parents=True, exist_ok=True)
        (world / rel).write_text("x")
        (self.d / "list.tsv").write_text(f"sha256\tsize\tx\tpath\n{'0' * 64}\t1\tx\t{rel}\n")
        (self.d / "paths.txt").write_text(f"{world}/{rel}\n")
        py = self.d / "py"
        py.write_text(f'#!/bin/bash\n[ "$3" = -c ] && {{ echo versions; exit 0; }}\nmkdir "$5"; echo "log {SECRET}"\n[ {rc} = 0 ] || exit {rc}\n'
                      f'echo "{SECRET}" > "$5/result.json"\n')
        py.chmod(0o755)
        m = re.search(r"^M=(\w+)$", (PKG / "submit_remote.sh").read_text(), re.M).group(1)
        r = subprocess.run(["bash", str(pkg / "sbatch_compare.sh"), str(self.code), m], capture_output=True, text=True, timeout=60,
                           env={"PATH": os.environ["PATH"], "EC_LOCAL_TEST": "1", "EC_T_W": str(self.w), "EC_T_PY": str(py), "EC_T_ROOT": str(world),
                                "EC_T_LIST": str(self.d / "list.tsv"), "EC_T_PATHS": str(self.d / "paths.txt"), "EC_T_NDATA": "1",
                                "EC_T_REF": str(self.ref), "EC_T_REF_SHA": sha(self.ref)})
        (self.stage / "slurm-777.out").write_text(r.stdout)
        (self.stage / "slurm-777.err").write_text(r.stderr)
        return r

    def test_submit_job_fetch_and_unpack(self):
        self.files()
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        m = re.search(r"^M=(\w+)$", (PKG / "submit_remote.sh").read_text(), re.M).group(1)
        self.assertRegex(c[0], rf"^sbatch --parsable --hold --licenses=scratch --chdir {self.stage} {self.code}/docs/\S+/energy-constants-2/sbatch_compare\.sh {self.code} {m}$")
        self.assertIn("first job's result at its sum\nevent files as listed: 2307 of 2307\n", r.stdout)
        self.assertIn("job 777 energy_compare regular 00:30:00 array=- -\n777|energy_compare|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual((list(self.w.iterdir()), [p.name for p in self.stage.iterdir()]), ([], ["job.jobid"]))
        print("\nMEASURED", re.search(r"clone files=\d+", r.stdout).group(0))
        again = self.submit()
        self.assertEqual((again.returncode, "exists" in again.stdout, len(self.calls())), (2, True, 2))

        j = self.job()
        self.assertEqual(j.returncode, 0, j.stdout + j.stderr)
        rc, tar, log = self.fetch()
        self.assertEqual(rc, 0, log)
        self.assertIn("\nSENT 9 of 9 files\n", log)
        self.assertNotIn(SECRET, log)
        rc, out, to = self.unpack(tar, log)
        self.assertEqual((rc, out.splitlines()[-1]), (0, f"9 files in {to}"), out)
        self.assertNotIn(SECRET, out)
        for f in UN.NAMES:
            self.assertEqual((to / f).read_bytes(), (self.w / f).read_bytes())
        self.assertIn(SECRET, (to / "out/result.json").read_text())
        # a changed tar, or a changed log
        with tarfile.open(fileobj=io.BytesIO(tar)) as a:
            members = [(x, a.extractfile(x).read()) for x in a]
        def made(ms):
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as b:
                for x, body in ms:
                    t = tarfile.TarInfo(x.name if hasattr(x, "name") else x)
                    t.size = len(body)
                    b.addfile(t, io.BytesIO(body))
            return buf.getvalue()
        self.assertEqual(self.unpack(made(members), log)[0], 0)
        for what, t, lg in (("a byte", made([(members[0][0], members[0][1][:-1] + b"!"), *members[1:]]), log), ("short", made(members[:-1]), log), ("twice", made([*members, members[0]]), log),
                            ("extra", made([*members, ("out/more", b"")]), log), ("no end", tar, log.replace("SENT 9 of 9 files", "FETCH-ERROR tar"))):
            with self.subTest(what):
                rc, out, to = self.unpack(t, lg)
                self.assertEqual((rc, to.exists()), (1, False), out)

        # nothing is sent while the job runs, or if a file was changed or added
        for why, do, undo, env in (("has not ended", lambda: None, lambda: None, {"SQ": "777\n"}),
                                   ("not at the sum", lambda: (self.w / "config.json").write_text("!"), None, {}),
                                   ("does not write", lambda: (self.w / "more").write_text("x"), lambda: (self.w / "more").unlink(), {}),
                                   ("does not write", lambda: (self.w / "link").symlink_to("/etc/hosts"), lambda: (self.w / "link").unlink(), {})):
            with self.subTest(why):
                old = (self.w / "config.json").read_bytes()
                do()
                rc, tar, log = self.fetch(**env)
                self.assertEqual((rc, tar), (4, b""), log)
                self.assertIn(why, log)
                (undo or (lambda: (self.w / "config.json").write_bytes(old)))()
        self.assertEqual(self.fetch()[0], 0)
        (self.w / "SHA256SUMS").write_text("".join(ln for ln in (self.w / "SHA256SUMS").read_text().splitlines(True) if "result" not in ln))
        self.assertEqual(self.fetch()[:2], (4, b""))

    def test_a_job_that_stopped_early_still_comes_home(self):
        self.files()
        self.assertEqual(self.submit().returncode, 0)
        self.assertEqual(self.fetch()[:2], (4, b""))                      # no Slurm file yet
        (self.stage / "slurm-777.out").write_text("")
        (self.stage / "slurm-777.err").write_text("STOP\n")
        rc, tar, log = self.fetch()                                       # exit 2: a guard, W still empty
        self.assertEqual((rc, "SENT 2 of 9 files" in log), (5, True), log)
        self.assertEqual(self.unpack(tar, log)[0], 0)
        self.assertEqual(self.job(rc=3).returncode, 3)
        rc, tar, log = self.fetch()                                       # exit 3: no result
        self.assertEqual((rc, "SENT 8 of 9 files" in log, SECRET in log), (5, True, False), log)
        self.assertEqual(self.unpack(tar, log)[0], 0)

    def test_what_stops_the_submit(self):
        self.files()
        for why, env in (("reads the event files", {"SQ": "5 movedpass PENDING\n"}), ("reads the event files", {"SQ": "4 other RUNNING\n5 rdx_s2_1B RUNNING\n"}),
                         ("reads the event files", {"SQ": "5 energy_compare PENDING\n"}),
                         *(("reads the event files", {"SQ": f"5 {j} RUNNING\n"}) for j in ("energy_constants", "c6a", "planes", "fv2d_covermain", "covfix_pg_t5", "coverage_MEFHC")),
                         ("already started", {"SA": "5|energy_compare|FAILED|12\n"}),
                         ("cov2d job is unended", {"SA": "5|cov2d_x|RUNNING|12\n"}), ("half the m5425", {"USED": "10099.5"}), ("scratch room", {"FILES": "9999000"}),
                         ("Slurm input variable", {"SBATCH_QOS": "debug"})):
            with self.subTest(why, env=env):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])

    def test_an_event_file_that_is_not_as_listed(self):
        for n, edit in enumerate((lambda r: "", lambda r: r.replace("regular file ", "regular file 1"), lambda r: "1" + r, lambda r: r.replace("regular file", "symbolic link"))):
            with self.subTest(n):
                self.files(edit)
                r = self.submit()
                self.assertEqual((r.returncode, "event files as listed: 2306 of 2307" in r.stdout, self.calls(), self.w.exists()), (2, True, [], False), r.stdout[-600:])
                shutil.rmtree(self.code)

    def test_the_first_result_has_to_be_there_at_its_sum(self):
        self.assertEqual(re.findall(r"^REF(?:_SHA)?=(\S+)", (PKG / "submit_remote.sh").read_text(), re.M), ["$P/energy-constants-r1/out/result.json", REF_SHA])
        job = subprocess.run([GIT, "-C", str(REPO), "show", re.search(r"^M=(\w+)$", (PKG / "submit_remote.sh").read_text(), re.M).group(1)
                              + ":docs/orchestration/state/iterations-20261224/energy-constants-2/sbatch_compare.sh"], capture_output=True, text=True, check=True).stdout
        self.assertEqual(re.findall(r"^REF(?:_SHA)?=(\S+)$", job, re.M), [f"{P}/energy-constants-r1/out/result.json", REF_SHA])
        self.files()
        kept = self.d / "kept"
        self.ref.rename(kept)
        for why, make in (("not there as a plain file", lambda: None), ("not there as a plain file", lambda: self.ref.symlink_to(kept)), ("not at its sum", lambda: self.ref.write_text("another\n"))):
            with self.subTest(why):
                self.ref.unlink(missing_ok=True)
                make()
                r = self.submit()
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), self.w.exists()), (2, True, [], False), r.stdout[-600:])
                shutil.rmtree(self.code)

    def test_a_wrong_job_is_cancelled(self):
        self.files()
        for env, call in (({"T_ACC": "m3246"}, "scancel 777"), ({"T_TL": "01:00:00"}, "scancel 777"), ({"T_QOS": "debug"}, "scancel 777"), ({"T_NN": "2-2"}, "scancel 777"),
                          ({"T_WHY": "Priority"}, "scancel 777"), ({"REL": "1"}, "scancel 777"), ({"SBFAIL": "1"}, "scancel -u josephrb -n energy_compare"),
                          ({"SBOUT": "what"}, "scancel -u josephrb -n energy_compare")):
            with self.subTest(env):
                r = self.submit(**env)
                self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, call, False), r.stdout[-600:])
                (self.d / "calls").unlink()
                for x in list(self.ps.iterdir()):
                    shutil.rmtree(x)


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Launcher(unittest.TestCase):
    NAME = "connect_compare.sh"

    def test_it_is_what_the_generator_makes(self):
        self.assertEqual((PKG / self.NAME).read_text(), MK.make())

    def setUp(self):
        self.d = Path(fts.mkdtemp("compare-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        shutil.copy(PKG / "submit_remote.sh", self.pkg)
        (self.d / "closed").mkdir(mode=0o700)
        src = (PKG / self.NAME).read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap", CLOSEDROOT=f"{self.d}/closed", STOPFILE=f"{self.d}/NERSC-STOP").items():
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
        (self.d / "closed").chmod(0o750)
        r = self.go(self.sha, TOKEN, "fetch")
        self.assertEqual((r.returncode, "the closed folder" in r.stdout), (3, True))
        (self.d / "closed").rmdir()
        self.assertEqual(self.go(self.sha, TOKEN, "fetch").returncode, 3)
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once_and_only_a_fetch_writes_into_the_closed_folder(self):
        for mode, f in (("submit", PKG / "submit_remote.sh"), ("fetch", PKG / "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), f.read_bytes())
            out, = (self.d / "out").glob(mode.split()[0] + "-*")
            closed = list((self.d / "closed").rglob("s.out"))
            self.assertEqual((out / "s.err").read_text(), "log\n")
            self.assertEqual(((out / "s.out").exists(), len(closed)), (mode == "submit", int(mode != "submit")))
        self.assertEqual(closed[0].read_text(), "remote\n")
        self.assertEqual(closed[0].parent.stat().st_mode & 0o777, 0o700)


if __name__ == "__main__":
    unittest.main()
