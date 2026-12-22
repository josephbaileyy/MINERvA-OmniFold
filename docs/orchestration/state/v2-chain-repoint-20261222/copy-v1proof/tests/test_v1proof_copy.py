#!/usr/bin/env python3
"""Tests of copy-v1proof (local; no NERSC).   python3 -B tests/test_v1proof_copy.py [-v]

The remote script runs on made-up files with a made-up hsi; only its two folders and the pins are rewritten."""
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
REPO = PKG.parents[4]
sys.path[:0] = [str(PKG), str(REPO / "docs/orchestration/fleet-power")]
import fleet_test_support as fts  # noqa: E402
import mk_connect as K  # noqa: E402
import unpack_v1proof as U  # noqa: E402

TOKEN = "ACK-COV2D-T1"
E_RUN = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/gencmp-e/rerun1"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    p = d / "bin" / name
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


class Pins(unittest.TestCase):
    def test_every_pin_is_in_a_committed_record(self):
        rows = {}
        for ln in (REPO / "docs/orchestration/state/2d-closeout/stageF/methods/m2-archive/inputs_sha256.tsv").read_text().splitlines()[1:]:
            path, digest, size, same = ln.split("\t")
            rows[path] = (digest, size, same)
        src = (PKG / "fetch_v1proof.sh").read_text()
        cfs = re.search(r"^C=(\S+)$", src, re.M)[1]
        for name, (digest, size) in U.DISK.items():
            self.assertEqual(rows[f"{cfs}/{name}"], (digest, str(size), "match"))
            self.assertEqual(src.count(f"\n{digest} {size} {name}\n"), 1)
        sums = dict(ln.split("  ")[::-1] for ln in (E_RUN / "pred/SHA256SUMS").read_text().splitlines())
        inside = (E_RUN / "hpss/htar_files.txt").read_text().splitlines()
        for path, (digest, _) in U.TAPE.items():
            self.assertEqual(sums["gencmp_e/" + Path(path).name], digest)
            self.assertEqual(inside.count(path), 1)
        size, md5 = U.ARCHIVE
        tape = "{}/{}".format(*(re.search(rf"^{k}=(\S+)$", src, re.M)[1] for k in "HT"))
        self.assertEqual((E_RUN / "hpss/hashcreate.log").read_text(), f"{md5} (md5) {tape}\n")
        self.assertIn(f"HTAR Create complete for {tape}. {size} bytes written for 351 member files", (E_RUN / "hpss/htar.log").read_text())
        self.assertIn(f"\nTN={size}\n", src)

    def test_the_eight_are_files_that_version_1s_chain_reads(self):
        """Run E's four are in its committed Stage G readout; the other four are in its profile."""
        readout = (E_RUN.parents[1] / "with-vf/readout/vf-with-E/fd_g_readout.json").read_text()
        profile = (REPO / "nd-unfolding/profiles/v1.json").read_text()
        self.assertEqual(len({Path(p).name for p in U.TAPE} | set(U.DISK)), 8)
        for path, (digest, _) in U.TAPE.items():
            self.assertIn(f'"file": "gencmp_e/{Path(path).name}",\n   "sha256": "{digest}"', readout)
        for name, (digest, _) in U.DISK.items():
            self.assertIn(f'"gen5d_fluxfix/{name}",\n      "sha256": "{digest}"', profile)

    def test_the_size_that_must_come_home(self):
        self.assertEqual((U.tar_size(), U.ARCHIVE[0] + U.tar_size()), (6625280, 143945728))


class Copy(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.cfs = self.d / "cfs"
        self.cfs.mkdir()
        self.src = (PKG / "fetch_v1proof.sh").read_text()
        self.kept, disk, tape = {}, {}, {}
        for i, (name, (digest, size)) in enumerate(U.DISK.items()):
            body = name.encode() * (20 + i)
            (self.cfs / name).write_bytes(body)
            os.utime(self.cfs / name, (1_000_000_000, 1_000_000_000))
            self.src = self.src.replace(f"{digest} {size} ", f"{sha(body)} {len(body)} ")
            self.kept[name] = body
            disk[name] = (sha(body), len(body))
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as t:
            for name in [*U.TAPE, "gencmp-e-20261101/pred/gencmp_e/genie_cv_ch_ana.npz", "gencmp-e-20261101/c-r/x.json"]:
                body = name.encode() * 40
                m = tarfile.TarInfo(name)
                m.size = len(body)
                t.addfile(m, io.BytesIO(body))
                if name in U.TAPE:
                    tape[name] = (sha(body), None)
                    self.kept[Path(name).name] = body
        self.tar = buf.getvalue()
        (self.d / "archive").write_bytes(self.tar)
        for k, v in dict(TAPE=tape, DISK=disk, ARCHIVE=(len(self.tar), hashlib.md5(self.tar).hexdigest())).items():
            p = mock.patch.object(U, k, v)
            p.start()
            self.addCleanup(p.stop)
        self.src = re.sub(r"(?m)^C=.*$", f"C={self.cfs}", re.sub(r"(?m)^TN=.*$", f"TN={len(self.tar)}", self.src))
        row = "-rw-r-----    1 josephrb  josephrb  {} Nov 02 05:51 {}\n"
        self.listing = "/home/j/josephrb/mnv-gencmp-e-20261101:\n" + row.format(len(self.tar), "gencmp-e-20261101.tar") + row.format(180512, "gencmp-e-20261101.tar.idx")
        fake_bin(self.d, "hsi", f"""printf '%s\\n' "$*" >> {self.d}/hsi.log; [ -z "$(cat)" ] || echo "read the script" >&2
[ "$1" = -q ] || exit 9
case "$2" in "ls -l "*) cat {self.d}/listing; exit ${{T_LS:-0}} ;; "get - : "*/gencmp-e-20261101.tar) cat {self.d}/archive; exit ${{T_GET:-0}} ;; *) exit 9 ;; esac""")

    def fetch(self, *args, listing=None, **env):
        (self.d / "listing").write_text(self.listing if listing is None else listing)
        r = subprocess.run(["bash", "-s", *(args or ("v1proof",))], input=self.src.encode(), capture_output=True, timeout=60,
                           env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})
        (self.d / "s.out").write_bytes(r.stdout)
        return r

    def unpack(self, name="new"):
        log = io.StringIO()
        with redirect_stdout(log):
            rc = U.main([str(self.d / "s.out"), str(self.d / name)])
        return rc, log.getvalue()

    def test_it_round_trips_and_leaves_the_access_times(self):
        look = lambda: {q.name: (q.lstat().st_mtime_ns, q.lstat().st_ctime_ns, q.lstat().st_size) for q in [self.cfs, *self.cfs.iterdir()]}
        before = look()
        r = self.fetch()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(look(), before, "it changed something")
        self.assertNotIn(b"read the script", r.stderr)
        self.assertEqual(len((self.d / "hsi.log").read_text().splitlines()), 2)
        rc, log = self.unpack()
        self.assertEqual(rc, 0, log)
        self.assertEqual({q.name: q.read_bytes() for q in (self.d / "new").iterdir()}, self.kept)
        self.assertEqual({(self.cfs / n).stat().st_atime for n in U.DISK}, {1_000_000_000})
        self.assertEqual(self.unpack()[0], 2)                  # the directory exists
        (self.d / "empty").mkdir()
        self.assertEqual(self.unpack("empty")[0], 2)
        self.assertEqual(list((self.d / "empty").iterdir()), [])

    def test_a_failed_write_leaves_nothing(self):
        self.fetch()
        real, n = open, []

        def full(path, mode="r", *a, **k):
            if mode == "xb":
                n.append(path)
                if len(n) == 3:
                    raise OSError(28, "No space left on device")
            return real(path, mode, *a, **k)
        with mock.patch.object(U, "open", full, create=True):
            self.assertEqual(self.unpack()[0], 2)
        self.assertEqual([q.name for q in self.d.iterdir() if q.name.startswith("new")], [])
        self.assertEqual(self.unpack()[0], 0)

    def test_nothing_is_sent_if_a_cfs_file_is_wrong(self):
        for i, name in enumerate(U.DISK):
            p, body = self.cfs / name, self.kept[name]
            for what in ("gone", "a byte", "longer", "a link"):
                with self.subTest(name=name, what=what):
                    if what == "gone":
                        p.unlink()
                    elif what == "a link":
                        (self.d / "same").write_bytes(body)
                        p.unlink()
                        p.symlink_to(self.d / "same")
                    else:
                        p.write_bytes(b"X" + body[1:] if what == "a byte" else body + b"x")
                    r = self.fetch()
                    self.assertEqual((r.returncode, r.stdout), (3, b""))
                    self.assertFalse((self.d / "hsi.log").exists(), "it went on to the tape")
                    p.unlink(missing_ok=True)
                    p.write_bytes(body)

    def test_nothing_is_sent_unless_the_archive_is_listed_once_at_its_size(self):
        lines = self.listing.splitlines()
        for new in (None, lines[1].replace(f" {len(self.tar)} ", " 7 "), lines[1] + "\n" + lines[1]):
            r = self.fetch(listing="\n".join([lines[0], *([new] if new else []), lines[2]]) + "\n")
            self.assertEqual((r.returncode, r.stdout), (3, b""), new)
        r = self.fetch(T_LS="1")
        self.assertEqual((r.returncode, r.stdout), (3, b""))
        full = lines[1].replace("gencmp-e-20261101.tar", "/home/j/josephrb/mnv-gencmp-e-20261101/gencmp-e-20261101.tar")
        self.assertEqual(self.fetch(listing=full + "\n").returncode, 0)      # hsi may list full paths
        for a in (("x",), ("v1proof", "x")):
            r = self.fetch(*a)
            self.assertEqual((r.returncode, r.stdout), (2, b""))

    def test_a_failed_transfer_stops_and_is_refused_at_home(self):
        self.assertEqual(self.fetch(T_GET="1").returncode, 3)
        self.assertEqual(self.unpack()[0], 2)
        fake_bin(self.d, "tar", '/usr/bin/tar "$@" | head -c 3000; exit 2')
        self.assertEqual(self.fetch().returncode, 3)
        self.assertEqual(self.unpack()[0], 2)

    def test_unpack_refuses_anything_else(self):
        self.fetch()
        good, n = (self.d / "s.out").read_bytes(), len(self.tar)
        self.assertEqual(len(good), n + U.tar_size())

        def tar(*names, link=None):
            """Another second tar of the right size."""
            b = io.BytesIO()
            with tarfile.open(fileobj=b, mode="w", format=tarfile.USTAR_FORMAT) as t:
                for name in names:
                    m = tarfile.TarInfo(name)
                    if name == link:
                        m.type, m.linkname = tarfile.SYMTYPE, names[0]
                        t.addfile(m)
                        continue
                    body = self.kept.get(name, b"x")
                    m.size = len(body)
                    t.addfile(m, io.BytesIO(body))
            self.assertEqual(len(b.getvalue()), U.tar_size())
            return good[:n] + b.getvalue()
        last = "nuwro_cv_xsec5d_full.npz"
        pad = good.index(self.kept[last], n) + len(self.kept[last])
        self.assertNotEqual((pad - n) % 512, 0)
        at = good.index(self.kept[last][:40], n + 1)
        for name, raw, word in (("the archive only", good[:n], "bytes, not"), ("longer by zeros", good + b"\0" * 20, "bytes, not"),
                                ("the last zeros gone", good[:-4096], "bytes, not"), ("text between the two", good[:n] + b"x" * 512 + good[n:-512], ""),
                                ("a byte of the padding", good[:pad] + b"X" + good[pad + 1:], "padding"), ("a last byte", good[:-1] + b"X", "after the last file"),
                                ("a file twice", tar(*U.DISK, last), "or twice"), ("a link", tar(*U.DISK, link=last), "not a plain file"),
                                ("a byte of the archive", good[:600] + b"X" + good[601:], "md5"), ("noise in front", b"x" + good[:-1], "md5"),
                                ("a byte of a CFS file", good[:at] + b"X" + good[at + 1:], ""), ("a ninth file", tar(*U.DISK, "more"), "not one of the four"),
                                ("the tar cut off", good[:n + 1024], "")):
            with self.subTest(name):
                (self.d / "s.out").write_bytes(raw)
                rc, log = self.unpack()
                self.assertEqual(rc, 2)
                self.assertIn(word, log)
                self.assertFalse((self.d / "new").exists())
        (self.d / "s.out").write_bytes(good)
        for table in ("TAPE", "DISK"):
            for k, (digest, size) in getattr(U, table).items():
                with self.subTest(k), mock.patch.dict(getattr(U, table), {k: ("0" * 64, size)}):
                    self.assertIn("differs from its pin", self.unpack()[1])
            with mock.patch.dict(getattr(U, table), {"absent.npz": ("0" * 64, 0)}), mock.patch.object(U, "tar_size", lambda: len(good) - n):
                self.assertIn("missing", self.unpack()[1])

    def test_no_writing_command(self):
        code = "\n".join(ln for ln in (PKG / "fetch_v1proof.sh").read_text().splitlines() if not ln.startswith("#"))
        self.assertIsNone(re.search(r"\b(sbatch|srun|salloc|scancel|scontrol|chmod|mv|cp|ln|touch|rm|rmdir|mkdir|git|tee|put|htar|truncate|install|rsync|delete)\b", code))
        self.assertNotIn("of=", code)
        self.assertEqual(re.findall(r">(?!&2)[^\n]*", code.replace("2>&1", "")), [])


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("v1proof-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "fetch_v1proof.sh", self.pkg)
        src = (PKG / "connect_v1proof.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.text = src[:b0] + blk + src[b1:]
        self.install(self.text)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def install(self, text):
        (self.pkg / "connect_v1proof.sh").write_text(text)
        self.sha = sha(text.encode())

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / "connect_v1proof.sh"), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def refused(self, rc, *args, **env):
        r = self.go(*args, **env)
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_it_is_what_the_generator_makes_and_differs_from_the_tape_launcher_in_named_lines_only(self):
        body = K.launcher()
        self.assertEqual((PKG / "connect_v1proof.sh").read_bytes(), body)
        tape = (K.COPYHOME / "connect_covcmptape.sh").read_text().splitlines()
        a, b = [ln for ln in tape if not ln.startswith("#")], [ln for ln in body.decode().splitlines() if not ln.startswith("#")]
        self.assertEqual(len(a), len(b))
        self.assertEqual([y for x, y in zip(a, b) if x.replace("covcmptape", "v1proof").split("   #")[0] != y.split("   #")[0]],
                         [f"SR_SHA={sha((PKG / 'fetch_v1proof.sh').read_bytes())}"])

    def test_the_gates(self):
        self.refused(3, "0" * 64, TOKEN, "v1proof")
        self.refused(2, self.sha, "nope", "v1proof")
        self.refused(3, self.sha, "ACK-COV2D-T2", "v1proof")
        self.refused(4, self.sha, TOKEN, "v1proof", T_CERT="4000")
        for bad in ((), ("covcmptape",), ("v1proof", "x"), ("v1proof", "--check-only", "x")):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        self.refused(0, self.sha, TOKEN, "v1proof", "--check-only")

    def test_a_changed_remote_script_refuses(self):
        with open(self.pkg / "fetch_v1proof.sh", "a") as fh:
            fh.write("# changed\n")
        self.refused(3, self.sha, TOKEN, "v1proof")

    def test_one_connect_sends_the_pinned_script_and_keeps_the_out(self):
        r = self.go(self.sha, TOKEN, "v1proof", T_RC="3")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        log = (self.d / "ssh.log").read_text().splitlines()
        self.assertEqual(len(log), 1)
        self.assertTrue(log[0].endswith("saul.nersc.gov exec timeout -k 10 3300 nice -n 19 bash -s v1proof"), log[0])
        self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "fetch_v1proof.sh").read_bytes())
        out = next((self.d / "out").iterdir())
        self.assertRegex(out.name, r"^v1proof-\d{8}T\d{6}Z$")
        self.assertEqual((out / "s.out").read_text(), "remote\n")


if __name__ == "__main__":
    unittest.main()
