#!/usr/bin/env python3
"""Tests of the copy of the missed-event test's results. Local: no NERSC, no real result, no unfold.

    python3 -B tests/test_met_copy.py [-v]        (outside the repository: MET_REPO=<a clone with main>)

The run folder is made up: the real names of the 90 products and eight receipts, a few bytes in each. One test makes met_read.py's own made-up run
(89 products of the real shapes, half a minute), copies it, and compares the final reader's answer on both.
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = os.environ.get("MET_REPO") or str(PKG.parents[6])
sys.path[:0] = [str(PKG), f"{REPO}/nd-unfolding/missed_event"]
import met_probe as M  # noqa: E402
import met_read as R  # noqa: E402
import mk_copy as MK  # noqa: E402
import unpack_met as U  # noqa: E402

PW = "met139-20261223T080000Z"
RECEIPTS = [f"log-{j}/{x}" for j in ("dry", "main", "partb") for x in ("DONE", "SHA256SUMS")] + ["log-dry/controls.json", "log-main/controls.json"]


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Copy(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name).resolve()
        self.run_ = self.d / "ps" / PW / "run"
        self.put = {}
        for job, tasks in (("dry", M.job_tasks("dry")), ("main", M.all_tasks())):
            names = sorted(str(M.product_path(Path("runs"), *t)) for t in tasks)
            for n in names:
                self.put[n] = f"made up {n}\n".encode()
            self.put[f"log-{job}/SHA256SUMS"] = "".join(f"{sha(self.put[n])}  {n}\n" for n in names).encode()
            self.put[f"log-{job}/controls.json"] = b'{"made up": 1}\n'
        self.put[R.PARTB] = b"made up\n"
        self.put["log-partb/SHA256SUMS"] = f"{sha(self.put[R.PARTB])}  {R.PARTB}\n".encode()
        for job in ("dry", "main", "partb"):
            self.put[f"log-{job}/DONE"] = b'{"made up": 2}\n'
        for n, b in self.put.items():
            self.write(n, b)
        self.write("log-main/controls.log", b"stays at NERSC\n")
        self.write("stage/of_inputs.npz", b"stays at NERSC\n")
        self.lists = [sha(self.put[f"log-{j}/SHA256SUMS"]) for j in ("main", "partb")]
        self.n = 0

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
        r = subprocess.run(["bash", "-s", *(a or ("results", PW, *self.lists))], input=t.encode(), capture_output=True, timeout=120)
        (out / "s.out").write_bytes(r.stdout)
        (out / "s.err").write_bytes(r.stderr)
        (out / "s-rc.txt").write_text(f"{r.returncode}\n")
        return out, r.returncode, r.stdout, r.stderr.decode()

    def unpack(self, out, *a):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "unpack_met.py"), str(out), *(a or (PW, *self.lists))], capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        return r.returncode, r.stdout

    def nothing(self, why, lists=None):
        out, rc, tar, log = self.copy("results", PW, *(lists or self.lists))
        self.assertEqual((rc, tar), (3, b""), log)
        self.assertIn(f"COPY-ERROR {why}", log)
        self.assertIn("STOP nothing sent\n", log)
        got = self.unpack(out)
        self.assertEqual(got, (2, "STOP the copy did not end well\n"))
        self.assertFalse((out / "files").exists())

    def test_it_round_trips(self):
        before = {f: (f.stat().st_atime_ns, f.stat().st_mtime_ns) for f in self.run_.rglob("*") if f.is_file()}
        for f in before:  # an old access time, which a plain read would move
            os.utime(f, ns=(10**18, before[f][1]))
        out, rc, tar, log = self.copy()
        self.assertEqual(rc, 0, log)
        self.assertEqual({f.stat().st_atime_ns for f in before}, {10**18})
        self.assertEqual({f for f in self.run_.rglob("*") if f.is_file()}, set(before))  # nothing new
        self.assertEqual(log.count("\nOK "), 98)
        self.assertNotIn("made up", log)
        rc, said = self.unpack(out)
        self.assertEqual(rc, 0, said)
        self.assertRegex(said, r"\APASS 98 files, \d+ bytes, the same sha256 at both ends, in \S+/files; tar sha256 [0-9a-f]{64}\n\Z")
        self.assertIn(sha(tar), said)
        new = out / "files" / PW / "run"
        self.assertEqual({str(f.relative_to(new)): f.read_bytes() for f in new.rglob("*") if f.is_file()}, self.put)
        self.assertEqual({f.stat().st_mode & 0o777 for f in new.rglob("*") if f.is_file()}, {0o400})
        self.assertEqual((out / "files").stat().st_mode & 0o777, 0o700)
        # the final reader's own checks of the folder accept it: the receipts' files, the names and every digest
        self.assertEqual(set(R.check_files(new, M)), {n for n in self.put if n.endswith(".npz")})
        self.assertEqual(self.unpack(out)[0], 2)  # only once

    def test_the_receipts_are_all_that_the_reader_opens(self):
        text = (Path(REPO) / "nd-unfolding/missed_event/met_read.py").read_text()
        self.assertEqual(set(re.findall(r'"(DONE|SHA256SUMS|controls\.json|[A-Za-z-]+\.(?:log|json|tsv|txt))"', text)) - {"readout.json", "readout.txt"},
                         {"DONE", "SHA256SUMS", "controls.json"})

    def test_a_job_that_did_not_end_well_sends_nothing(self):
        for job in ("dry", "main", "partb"):
            for x in ("STOP", "FAILED"):
                self.write(f"log-{job}/{x}", b"x\n")
                self.nothing(f"the {job} job has a {x}")
                (self.run_ / f"log-{job}/{x}").unlink()
                (self.run_ / f"log-{job}/{x}").symlink_to("nowhere")
                self.nothing(f"the {job} job has a {x}")
                (self.run_ / f"log-{job}/{x}").unlink()
            (self.run_ / f"log-{job}/DONE").unlink()
            self.nothing(f"the {job} job has no DONE")
            self.write(f"log-{job}/DONE", b"")
            self.nothing(f"the {job} job has no DONE")
            self.write(f"log-{job}/DONE", b"{}\n")

    def test_a_changed_or_missing_or_extra_file_sends_nothing(self):
        some = str(M.product_path(Path("runs"), *M.all_tasks()[40]))
        self.write(some, b"changed\n")
        self.nothing(f"{some}: sha256 {sha(b'changed' + bytes([10]))}, not the listed ")
        (self.run_ / some).unlink()
        self.nothing("runs/ and partb/ do not hold exactly the listed files")
        self.write("elsewhere", self.put[some])
        (self.run_ / some).symlink_to(self.run_ / "elsewhere")
        self.nothing(f"{some}: not a regular file")
        (self.run_ / some).unlink()
        self.write(some, self.put[some])
        self.write("partb/more.npz", b"x")
        self.nothing("runs/ and partb/ do not hold exactly the listed files")
        (self.run_ / "partb/more.npz").unlink()
        (self.run_ / "log-dry/controls.json").unlink()
        self.nothing("log-dry/controls.json: not a regular file")
        self.write("log-dry/controls.json", b"{}\n")
        self.assertEqual(self.copy()[1], 0)

    def test_the_lists_are_the_pinned_ones(self):
        for i, job in enumerate(("main", "partb")):
            other = list(self.lists)
            other[i] = "0" * 64
            self.nothing(f"log-{job}/SHA256SUMS is not the pinned list", other)
        text = self.put["log-main/SHA256SUMS"].decode()
        rows = text.splitlines(keepends=True)
        for new, why in (("".join(rows[1:]), "log-main/SHA256SUMS has 88 rows, not 89"), (text + rows[0], "log-main/SHA256SUMS: a bad row, or a name twice"),
                         (text.replace("runs/B0/", "runs/../", 1), "log-main/SHA256SUMS: a bad row"), (text.replace("  ", " ", 1), "log-main/SHA256SUMS: a bad row")):
            self.write("log-main/SHA256SUMS", new.encode())
            self.nothing(why, [sha(new.encode()), self.lists[1]])
        self.write("log-main/SHA256SUMS", text.encode())
        dry = self.put["log-dry/SHA256SUMS"].decode()
        rows = dry.splitlines(keepends=True)
        for new in ("0" * 64 + dry[64:], "".join(rows[1:]), "".join(rows[1:] + rows[1:2]), dry + "0" * 64 + "  runs/x\n", ""):
            self.write("log-dry/SHA256SUMS", new.encode())
            self.nothing("log-dry/SHA256SUMS is not eight rows of the main job's list")

    def test_a_failure_of_tar_is_reported(self):
        out, rc, tar, log = self.copy(script=lambda t: t.replace("\nset -o pipefail\n", "\nset -o pipefail\ntar() { command tar \"$@\" | head -c 5000; return 2; }\n"))
        self.assertEqual((rc, len(tar)), (3, 5000))
        self.assertIn("COPY-ERROR tar\n", log)
        self.assertRegex(log, r"end=\S+ files=98 rc=3\n\Z")
        self.assertEqual(self.unpack(out), (2, "STOP the copy did not end well\n"))

    def test_the_limit(self):
        n = sum(len(b) for b in self.put.values())
        for limit, want in ((n, 0), (n - 1, 3)):
            out, rc, tar, log = self.copy(script=lambda t: t.replace("\nLIMIT=3000000000\n", f"\nLIMIT={limit}\n"))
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
        refused("did not end well", rc="3\n")
        refused("did not end well", log=log[:log.rindex("end=")])
        refused("did not end well", log="")
        refused("s.err lists 97 files", log=re.sub(r"OK \S+ \d+ runs/\S+\n", "", log, count=1))
        refused("a bad line in s.err", log=re.sub(r"(OK \S+ \d+ )runs/B0/", r"\1runs/../", log, count=1))
        refused("the main job's list is not the pinned one", a=(PW, "0" * 64, self.lists[1]))
        refused("the partb job's list is not the pinned one", a=(PW, self.lists[0], "0" * 64))
        refused("STOP", tar=tar[:len(tar) // 2])
        refused("not the bytes that were read at NERSC", tar=tar.replace(b"made up runs/OD", b"made ux runs/OD", 1))
        refused("not a plain file, or twice", tar=remade(link))
        refused("not a plain file, or twice", tar=remade(twice))
        refused("the tar does not hold the listed files", tar=remade(renamed))
        refused("the tar does not hold the listed files", tar=remade(more))
        for x in (tar.rstrip(b"\0") + b"\0" * 512, tar + b"junk" * 1000, tar + tar):
            refused("the tar does not end as it should", tar=x)
        with tarfile.open(good / "s.out") as t:
            end = max(m.offset_data + (m.size + 511) // 512 * 512 for m in t)
        for zeros in (1024, 1024 + 10240 - 512):  # the shortest and the longest end that tar can write
            (good / "s.out").write_bytes(tar[:end] + b"\0" * zeros)
            self.assertEqual(self.unpack(good)[0], 0)
            shutil.rmtree(good / "files")
        name = str(M.product_path(Path("runs"), *M.all_tasks()[40]))
        a = self.put[name]
        b = a.replace(b"made", b"maid")
        refused("a product is not the one that its job listed", tar=tar.replace(a, b), log=log.replace(f"OK {sha(a)} ", f"OK {sha(b)} "))
        for a in ((PW,), ("met139-x", *self.lists), (PW, "x", "y")):
            self.assertEqual(self.unpack(good, *a)[0], 2)
        self.assertFalse((good / "files").exists())

    def test_usage_and_no_writing_command(self):
        for a in (("results",), ("results", PW, self.lists[0]), ("results", "met139-x", *self.lists), ("products", PW, *self.lists), ("results", PW, "x", "y")):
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
        for x in ("OUTROOT=/home/agent/ibu-chi-data/met139-closed", "STOPFILE=/home/agent/director-tools/hub/NERSC-STOP", "CLOSED=/home/agent/director-tools/hub/codex-closed.tsv"):
            self.assertEqual(real.count(f"\n{x}\n"), 1, x)  # the copy below has others
        self.assertIn("PIN=$SR_SHA; WALL=3300\n", real)
        self.assertNotIn("commit OUT", real)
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
                        "df": f'[ "$*" = "-P -k {self.d}/home" ] || exit 1; echo head; echo "x 1 1 ${{FREE:-12000000}} 1% /"'}.items():
            (b / n).write_text(f"#!/bin/bash\n{body}\n")
            (b / n).chmod(0o755)
        t = (PKG / MK.OUT).read_text()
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
        good = ("results", PW, *self.lists)
        for closed in ("", f"must\t{out}-2\n", f"must\t{self.d}/home\n", f"# must\t{out}\n", f"open\t{out}\n"):
            (self.d / "closed.tsv").write_text(closed)
            refused(f"{out} is not on the closed list")
        (self.d / "closed.tsv").unlink()
        refused(f"{out} is not on the closed list")
        (self.d / "closed.tsv").write_text(f"must\t/x\nif-there\t{out}\n")
        (self.d / "stop").write_text("")
        refused(f"{self.d}/stop exists")
        (self.d / "stop").unlink()
        (self.d / "stop").symlink_to("nowhere")
        refused(f"{self.d}/stop exists")
        (self.d / "stop").unlink()
        out.symlink_to(self.d / "psu")
        r = call(*good)
        self.assertEqual((r.returncode, f"REFUSED: {out} is a link" in r.stdout, list((self.d / "psu").iterdir())), (3, True, []))
        out.unlink()
        refused("[many] KiB free at home", FREE="many")
        refused("[11999999] KiB free at home", FREE="11999999")
        refused("no held cov2d window", token="ACK-COV2D-OTHER")
        refused("the launcher is", go="0" * 64)
        for a in (("results",), ("results", PW, self.lists[0]), (*good, "x"), ("submit",), ("fetch", PW)):
            refused("usage", *a)
        for x in ("met139-x; ls", f"{PW}; ls", f"{PW} ls", f"{PW}\nls"):
            refused("not a met139 PW name and two sha256", "results", x, *self.lists)
        refused("not a met139 PW name and two sha256", "results", PW, self.lists[0], "x")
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

    def test_the_final_reader_gives_the_same_answer_on_the_copy(self):
        import test_met_read as TR
        root = self.d / "whole"
        root.mkdir()
        c = TR.Case(root)
        ps = self.d / "ps2"
        shutil.copytree(c.run, ps / PW / "run")  # the products themselves, not the case's links
        want = c.result()
        out, rc, tar, log = self.copy("results", PW, *(sha((c.run / f"log-{j}/SHA256SUMS").read_bytes()) for j in ("main", "partb")), ps=ps)
        self.assertEqual(rc, 0, log[-800:])
        rc, said = self.unpack(out, PW, *(sha((c.run / f"log-{j}/SHA256SUMS").read_bytes()) for j in ("main", "partb")))
        self.assertEqual(rc, 0, said)
        c.run = out / "files" / PW / "run"
        self.assertEqual(c.result(), want)


if __name__ == "__main__":
    unittest.main()
