#!/usr/bin/env python3
"""Tests of the copy of the loop tests' products. Local: no NERSC, no real product, no unfold.

    python3 -B tests/test_loop_copy.py [-v]        (outside the repository: LOOP_REPO=<a clone with main>)

The run folder is made up: the real names of the 86 products and the small files, a few bytes in each. One test makes test_lp_read.py's own made-up
run (products of the real shapes), copies it, and compares the reader's answer on both. Derived from missed-event-20261222/copy-home/tests.
"""
import hashlib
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
REPO = os.environ.get("LOOP_REPO") or str(PKG.parents[6])
sys.path[:0] = [str(PKG), f"{REPO}/nd-unfolding/loop_tests"]
import lp_probe as L  # noqa: E402
import mk_copy as MK  # noqa: E402
import test_lp_read as TR  # noqa: E402

JOBS = ("first", "trees", "nets")
PW = "loop139-20261231T080000Z"


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Copy(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name).resolve()
        self.run_ = self.d / "ps" / PW / "run"
        self.put = {"manifest.json": b"{}\n", "rates.json": b'{"net_seeds": 3}\n'}
        for n, b in self.put.items():
            self.write(n, b)
        for job in JOBS:
            names = [str(L.product_path(Path("runs"), t)) for t in L.todo(self.run_, job)]
            for n in names:
                self.put[n] = f"made up {n}\n".encode()
            self.put[f"log-{job}/SHA256SUMS"] = "".join(f"{sha(self.put[n])}  {n}\n" for n in names).encode()
            self.put[f"log-{job}/DONE"] = b'{"made up": 2}\n'
        for n, b in self.put.items():
            self.write(n, b)
        for n in ("log-first/controls.log", "log-first/controls.json", "stage/of_inputs.npz", "queues/nets.tsv"):
            self.write(n, b"stays at NERSC\n")
        self.args = self.pins()
        self.n = 0

    def pins(self, run=None):
        """The three lists' digests and the number of products, as the fetches show them."""
        lists = [((run or self.run_) / f"log-{j}/SHA256SUMS").read_bytes() for j in JOBS]
        return [*map(sha, lists), str(sum(b.count(b"\n") for b in lists))]

    def write(self, name, b):
        f = self.run_ / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b)

    def copy(self, *a, ps=None, script=lambda t: t):
        """The remote script on the made-up scratch; returns the launcher's OUT folder with what it keeps."""
        t = script((PKG / "copy_remote.sh").read_text())
        self.assertEqual(t.count("\nP=/pscratch/sd/j/josephrb\n"), 1)
        t = t.replace("\nP=/pscratch/sd/j/josephrb\n", f"\nP={ps or self.d / 'ps'}\n")
        self.n += 1
        out = self.d / f"out{self.n}"
        out.mkdir()
        r = subprocess.run(["bash", "-s", *(a or ("results", PW, *self.args))], input=t.encode(), capture_output=True, timeout=120)
        (out / "s.out").write_bytes(r.stdout)
        (out / "s.err").write_bytes(r.stderr)
        (out / "s-rc.txt").write_text(f"{r.returncode}\n")
        return out, r.returncode, r.stdout, r.stderr.decode()

    def unpack(self, out, *a):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "unpack_loop.py"), str(out), *(a or (PW, *self.args))], capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        return r.returncode, r.stdout

    def nothing(self, why, args=None):
        out, rc, tar, log = self.copy("results", PW, *(args or self.args))
        self.assertEqual((rc, tar), (3, b""), log)
        self.assertIn(f"COPY-ERROR {why}", log)
        self.assertIn("STOP nothing sent\n", log)
        rc, said = self.unpack(out)  # it shows why, since nobody may open the log in the closed folder
        self.assertEqual((rc, said.splitlines()[0]), (2, "STOP the copy did not end well"))
        self.assertIn(f"\n  COPY-ERROR {why}", said)
        self.assertNotIn("\n  OK ", said)
        self.assertFalse((out / "files").exists())

    def comes_home(self, put):
        out, rc, tar, log = self.copy()
        self.assertEqual(rc, 0, log)
        rc, said = self.unpack(out)
        self.assertEqual(rc, 0, said)
        new = out / "files" / PW / "run"
        self.assertEqual({str(f.relative_to(new)): f.read_bytes() for f in new.rglob("*") if f.is_file()}, put)
        return out, tar, log, said

    def test_it_round_trips(self):
        before = {f: f.stat().st_mtime_ns for f in self.run_.rglob("*") if f.is_file()}
        for f, m in before.items():  # an old access time, which a plain read would move
            os.utime(f, ns=(10**18, m))
        out, tar, log, said = self.comes_home(self.put)
        self.assertEqual({f.stat().st_atime_ns for f in before}, {10**18})
        self.assertEqual({f for f in self.run_.rglob("*") if f.is_file()}, set(before))  # nothing new
        self.assertEqual((self.args[3], log.count("\nOK "), len(self.put)), ("86", 94, 94))
        self.assertNotIn("made up", log)
        self.assertRegex(said, r"\APASS 94 files, \d+ bytes, the same sha256 at both ends, in \S+/files; tar sha256 [0-9a-f]{64}\n\Z")
        self.assertIn(sha(tar), said)
        self.assertEqual({f.stat().st_mode & 0o777 for f in (out / "files").rglob("*") if f.is_file()}, {0o400})
        self.assertEqual((out / "files").stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.unpack(out)[0], 2)  # only once

    def test_two_seeds_a_stopped_test_and_lost_runs(self):
        """Fewer products: two training seeds, test D stopped at the preparation, and a job that lost a run and ended with FAILED."""
        shutil.rmtree(self.run_)
        self.put = {"manifest.json": b"{}\n", "rates.json": b'{"net_seeds": 2}\n', "prep/NO-D": b"made up\n"}
        for n, b in self.put.items():
            self.write(n, b)
        for job in JOBS:
            names = [str(L.product_path(Path("runs"), t)) for t in L.todo(self.run_, job)][1 if job == "trees" else 0:]
            for n in names:
                self.put[n] = f"made up {n}\n".encode()
            self.put[f"log-{job}/SHA256SUMS"] = "".join(f"{sha(self.put[n])}  {n}\n" for n in names).encode()
            self.put[f"log-{job}/{'FAILED' if job == 'trees' else 'DONE'}"] = b"x\n"
        for n, b in self.put.items():
            self.write(n, b)
        self.args = self.pins()
        self.assertLess(int(self.args[3]), 80)
        log = self.comes_home(self.put)[2]
        self.assertIn("\nMARK log-trees/FAILED\n", log)
        self.assertIn("\nMARK prep/NO-D\n", log)

    def test_the_files_are_all_that_the_reader_opens(self):
        """The reader runs on a folder that holds only what is copied, so a file that it also needs would stop it (the last test). Here: the marks
        that it knows. Only KILLED is not sent, which no program writes."""
        text = (Path(REPO) / "nd-unfolding/loop_tests/lp_read.py").read_text()
        self.assertEqual(set(re.findall(r'"(DONE|STOP|FAILED|KILLED|SHA256SUMS|[A-Za-z-]+\.(?:log|json|tsv|txt))"', text)) - {"result.json", "result.txt"},
                         {"DONE", "STOP", "FAILED", "KILLED", "SHA256SUMS", "manifest.json"})
        self.assertNotIn("KILLED", (Path(REPO) / "nd-unfolding/loop_tests/sbatch_lp.sh").read_text())

    def test_an_unfinished_job_sends_nothing(self):
        for job in JOBS:
            (self.run_ / f"log-{job}/DONE").unlink()
            self.nothing(f"the {job} job has no DONE, STOP or FAILED")
            (self.run_ / f"log-{job}/DONE").symlink_to("nowhere")
            self.nothing(f"log-{job}/DONE: not a regular file")
            (self.run_ / f"log-{job}/DONE").unlink()
            self.write(f"log-{job}/DONE", b"{}\n")

    def test_a_changed_or_missing_or_extra_file_sends_nothing(self):
        some = str(L.product_path(Path("runs"), L.todo(self.run_, "trees")[40]))
        self.write(some, b"changed\n")
        self.nothing(f"{some}: sha256 {sha(b'changed' + bytes([10]))}, not the listed ")
        (self.run_ / some).unlink()
        self.nothing("runs/ does not hold exactly the listed files")
        self.write("elsewhere", self.put[some])
        (self.run_ / some).symlink_to(self.run_ / "elsewhere")
        self.nothing(f"{some}: not a regular file")
        (self.run_ / some).unlink()
        self.write(some, self.put[some])
        self.write("runs/more.npz", b"x")
        self.nothing("runs/ does not hold exactly the listed files")
        (self.run_ / "runs/more.npz").unlink()
        for n in ("manifest.json", "rates.json"):
            (self.run_ / n).unlink()
            self.nothing(f"{n}: not a regular file")
            self.write(n, self.put[n])
        self.comes_home(self.put)

    def test_the_lists_are_the_pinned_ones(self):
        for i, job in enumerate(JOBS):
            other = list(self.args)
            other[i] = "0" * 64
            self.nothing(f"log-{job}/SHA256SUMS is not the pinned list", other)
        self.nothing("the lists name 86 products, not 85", [*self.args[:3], "85"])
        text = self.put["log-trees/SHA256SUMS"].decode()
        row = text.splitlines(keepends=True)[0]
        for new in (text + row, text.replace("runs/", "runs/../", 1), text.replace("  ", " ", 1), text + self.put["log-first/SHA256SUMS"].decode()):
            self.write("log-trees/SHA256SUMS", new.encode())
            self.nothing("log-trees/SHA256SUMS: a bad row, or a name twice", [self.args[0], sha(new.encode()), *self.args[2:]])

    def test_a_failure_of_tar_is_reported(self):
        out, rc, tar, log = self.copy(script=lambda t: t.replace("\nset -o pipefail\n", "\nset -o pipefail\ntar() { command tar \"$@\" | head -c 5000; return 2; }\n"))
        self.assertEqual((rc, len(tar)), (3, 5000))
        self.assertIn("COPY-ERROR tar\n", log)
        self.assertRegex(log, r"end=\S+ files=94 rc=3\n\Z")
        rc, said = self.unpack(out)
        self.assertEqual((rc, said.splitlines()[0], "\n  COPY-ERROR tar\n" in said, "  OK " in said), (2, "STOP the copy did not end well", True, False))

    def test_the_limit(self):
        n = sum(len(b) for b in self.put.values())
        for limit, want in ((n, 0), (n - 1, 3)):
            out, rc, tar, log = self.copy(script=lambda t: t.replace("\nLIMIT=1500000000\n", f"\nLIMIT={limit}\n"))
            self.assertEqual((rc, bool(tar)), (want, not want), log)

    def test_unpack_refuses_anything_else(self):
        good, rc, tar, log = self.copy()
        self.assertEqual(rc, 0)

        def refused(why, tar=tar, log=log, rc="0\n", a=()):
            self.n += 1
            out = self.d / f"out{self.n}"
            out.mkdir()
            for n, b in (("s.out", tar), ("s.err", log.encode()), ("s-rc.txt", rc.encode())):
                (out / n).write_bytes(b)
            got = self.unpack(out, *a)
            self.assertEqual(got[0], 2)
            self.assertIn(why, got[1])
            self.assertFalse((out / "files").exists())

        def remade(change):
            src, new = self.d / "x.tar", self.d / "y.tar"
            src.write_bytes(tar)
            with tarfile.open(src) as a, tarfile.open(new, "w", format=tarfile.USTAR_FORMAT) as b:
                for i, m in enumerate(a):
                    change(i, m, a.extractfile(m), b)
            return new.read_bytes()

        def link(i, m, fh, b):
            if i == 3:
                m.type, m.linkname, m.size = tarfile.SYMTYPE, "/etc/passwd", 0
            b.addfile(m, fh)

        def twice(i, m, fh, b):
            b.addfile(m, fh)
            if i == 3:
                fh.seek(0)
                b.addfile(m, fh)

        def more(i, m, fh, b):
            b.addfile(m, fh)
            if i == 3:
                b.addfile(tarfile.TarInfo(f"{PW}/run/more"))

        def renamed(i, m, fh, b):
            m.name = "../../x" if i == 3 else m.name
            b.addfile(m, fh)
        name = str(L.product_path(Path("runs"), L.todo(self.run_, "trees")[40]))
        refused("did not end well", rc="3\n")
        refused("did not end well", log=log[:log.rindex("end=")])
        refused("did not end well", log="")
        refused("did not end well", log=re.sub(r"OK \S+ \d+ runs/\S+\n", "", log, count=1))
        refused("a bad line in s.err", log=re.sub(r"(OK \S+ \d+ )runs/", r"\1runs/../", log, count=1))
        refused("a bad line in s.err", log=re.sub(r"(OK \S+ \d+ )rates\.json", r"\1stage.json", log, count=1))
        refused("s.err lists 86 products, not 85", a=(PW, *self.args[:3], "85"))
        for i, job in enumerate(JOBS):
            refused(f"the {job} job's list is not the pinned one", a=(PW, *self.args[:i], "0" * 64, *self.args[i + 1:]))
        refused("STOP", tar=tar[:len(tar) // 2])
        refused("not the bytes that were read at NERSC", tar=tar.replace(f"made up {name}".encode(), f"made ux {name}".encode(), 1))
        refused("not a plain file, or twice", tar=remade(link))
        refused("not a plain file, or twice", tar=remade(twice))
        refused("the tar does not hold the listed files", tar=remade(renamed))
        refused("the tar does not hold the listed files", tar=remade(more))
        for x in (tar.rstrip(b"\0") + b"\0" * 512, tar + b"junk" * 1000, tar + tar, tar[:-4] + b"junk"):
            refused("the tar does not end as it should", tar=x)
        a, b = self.put[name], self.put[name].replace(b"made", b"maid")
        refused("a product is not the one that its job listed", tar=tar.replace(a, b), log=log.replace(f"OK {sha(a)} ", f"OK {sha(b)} "))
        for a in ((PW,), ("loop139-x", *self.args), (PW, "x", "y", "z", "86"), (PW, *self.args[:3], "0"), (PW, *self.args[:3], "x")):
            self.assertEqual(self.unpack(good, *a)[0], 2)
        self.assertFalse((good / "files").exists())

    def test_usage_and_no_writing_command(self):
        for a in (("results",), ("results", PW, *self.args[:3]), ("results", "loop139-x", *self.args), ("products", PW, *self.args), ("results", PW, "x", "y", "z", "86"),
                  ("results", PW, *self.args[:3], "0"), ("results", PW, *self.args, "x")):
            out, rc, tar, log = self.copy(*a)
            self.assertEqual((rc, tar), (2, b""))
            self.assertIn("STOP usage", log)
        code = re.sub(r"(^|\s)#.*", "", (PKG / "copy_remote.sh").read_text(), flags=re.M)
        self.assertNotRegex(code, r"\b(rm|mv|cp|mkdir|touch|tee|sbatch|scancel|srun|chmod|ln|git|python3?)\b")
        self.assertEqual(set(re.findall(r">[^\s;]*", re.sub(r'"[^"]*"', '""', code))), {">&2"})

    def test_the_launcher(self):
        """A copy of the launcher with stand-ins for ssh, the certificate, the window, the host list and its folder check: the rest is the real one."""
        real = (PKG / MK.OUT).read_text()
        self.assertEqual(real.encode(), MK.generate(REPO))
        for x in ("OUTROOT=/home/agent/ibu-chi-data/loop139-closed", "STOPFILE=/home/agent/director-tools/hub/NERSC-STOP", "CLOSED=/home/agent/director-tools/hub/codex-closed.tsv"):
            self.assertEqual(real.count(f"\n{x}\n"), 1, x)  # the copy below has others
        self.assertIn("PIN=$SR_SHA; WALL=3300\n", real)
        self.assertGreaterEqual(29296875 * 1024, 30_000_000_000)
        self.assertNotIn("12000000", real)
        if sys.platform != "linux":
            self.skipTest("the stand-ins are for the fleet's launcher")
        q, b, out = self.d / "launch", self.d / "bin", self.d / "home/closed"
        for x in (q / "docs/orchestration", b, self.d / "psu", self.d / "home"):
            x.mkdir(parents=True)
        (self.d / "mid").write_text("0" * 32 + "\n")
        (self.d / "lock").write_text("token=ACK-COV2D-TEST\n")
        (q / "docs/orchestration/fleet-hosts.txt").write_text("0" * 32 + "\ta\tb\tc\n")
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run(["git", "-C", str(q), *a], check=True)
        for n, body in {"ssh": f'printf "%s\\n" "$@" | tail -n 2 > {self.d}/sent-args; cat > {self.d}/sent-script; echo a tar; echo a log >&2',
                        "ssh-keygen": 'echo "        Valid: from 2020-01-01T00:00:00 to 2099-01-01T00:00:00"',
                        "df": f'[ "$*" = "-P -k {self.d}/home" ] || exit 1; echo head; echo "x 1 1 ${{FREE:-29296875}} 1% /"'}.items():
            (b / n).write_text(f"#!/bin/bash\n{body}\n")
            (b / n).chmod(0o755)
        t = real
        for k, v in {"SSH": b / "ssh", "LOCK": self.d / "lock", "OUTROOT": out, "SNAPROOT": self.d / "snap", "PP_MID": self.d / "mid", "PP_PSU": self.d / "psu",
                     "STOPFILE": self.d / "stop", "CLOSED": self.d / "closed.tsv"}.items():
            t, n = re.subn(rf"\n{k}=/\S+\n", f"\n{k}={v}\n", t)
            self.assertEqual(n, 1, k)
        self.assertEqual(t.count("bad=$(safe_dir "), 2)  # it refuses /tmp, where this test lives
        con = q / MK.OUT
        con.write_text(t.replace("bad=$(safe_dir ", "bad=$(true "))
        shutil.copy(PKG / "copy_remote.sh", q)

        def call(*a, token="ACK-COV2D-TEST", go=None, **env):
            return subprocess.run(["bash", str(con), go or sha(con.read_bytes()), token, *a], capture_output=True, text=True, timeout=60,
                                  env={**os.environ, "PATH": f"{b}:{os.environ['PATH']}", **env})

        def refused(why, *a, **kw):
            r = call(*(a or good), **kw)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(f"REFUSED: {why}", r.stdout)
            self.assertFalse((self.d / "sent-args").exists())
            self.assertFalse(out.exists())
        good = ("results", PW, *self.args)
        (self.d / "closed.tsv").write_text(f"must\t{out}-2\n")
        refused(f"{out} is not on the closed list")
        (self.d / "closed.tsv").write_text(f"must\t/x\nif-there\t{out}\n")
        (self.d / "stop").write_text("")
        refused(f"{self.d}/stop exists")
        (self.d / "stop").unlink()
        refused("[29296874] KiB free at home, under 29296875 (30 GB)", FREE="29296874")
        refused("[many] KiB free at home", FREE="many")
        refused("no held cov2d window", token="ACK-COV2D-OTHER")
        refused("the launcher is", go="0" * 64)
        for a in (("results",), ("results", PW, *self.args[:3]), (*good, "x"), ("submit",), ("fetch", PW)):
            refused("usage", *a)
        for x in ("loop139-x; ls", f"{PW}; ls", f"{PW}\nls"):
            refused("not a loop139 PW name, three sha256 and a number", "results", x, *self.args)
        for i, x in enumerate(("x", "x", "x", "0")):
            refused("not a loop139 PW name, three sha256 and a number", "results", PW, *self.args[:i], x, *self.args[i + 1:])
        r = call(*good, "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f", mode {' '.join(good)}, script {sha((PKG / 'copy_remote.sh').read_bytes())}, ", r.stdout)
        self.assertFalse(out.exists() or (self.d / "sent-args").exists())
        r = call(*good)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.d / "sent-args").read_text(), f"saul.nersc.gov\nexec timeout -k 10 3000 nice -n 19 bash -s {' '.join(good)}\n")
        self.assertEqual((self.d / "sent-script").read_bytes(), (PKG / "copy_remote.sh").read_bytes())
        o, = out.iterdir()
        self.assertEqual([(o / x).read_text() for x in ("s.out", "s.err", "s-rc.txt")], ["a tar\n", "a log\n", "0\n"])
        self.assertEqual((out.stat().st_mode | o.stat().st_mode) & 0o077, 0)
        self.assertNotIn("a log", r.stdout + r.stderr)
        self.assertIn(f"{o} holds CLOSED results and NEVER goes into git", r.stdout)

    def test_the_reader_gives_the_same_answer_on_the_copy(self):
        """All tests, and then with test D stopped and a lost run. The controls are test_lp_read.py's stand-in, which opens no file."""
        for i, (how, gone) in enumerate((({}, ()), ({"no_d": True}, None))):
            root = self.d / f"whole{i}"
            root.mkdir()
            run = TR.write(root, {}, **how)
            if gone is None:
                gone = [t.tid for t in L.todo(run, "trees") if t.kind == "cont"][:1]
                run = TR.write(root, {}, leave_out=gone, **how)
            ps = self.d / f"ps{i}"
            shutil.copytree(run, ps / PW / "run")
            args = self.pins(run)
            out, rc, tar, log = self.copy("results", PW, *args, ps=ps)
            self.assertEqual(rc, 0, log[-800:])
            rc, said = self.unpack(out, PW, *args)
            self.assertEqual(rc, 0, said)
            with mock.patch.object(L, "controls", lambda r, j: TR.passing(r, j)):
                a, b = (json.dumps(TR.Q.LT.plain(TR.Q.read(r, TR.CELLS, TR.SPECTRA, gone)), sort_keys=True) for r in (run, out / "files" / PW / "run"))
            self.assertEqual(a, b)
            self.assertIn('"verdict"', a)


if __name__ == "__main__":
    unittest.main()
