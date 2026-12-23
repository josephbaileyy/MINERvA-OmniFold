#!/usr/bin/env python3
"""Tests of the IBU trace's copy (local; no NERSC).   python3 -B tests/test_ibutrace.py [-v]
The remote script runs as it is sent (on bash's stdin) on small files at the real relative paths. Only its scratch root, its Python and the
digests and sizes of the pins are rewritten. `hsi` and `hpssquota` are stand-ins that keep the "tape" in a local folder."""
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
REPO = PKG.parents[4]
sys.path[:0] = [str(PKG), str(REPO / "docs/orchestration/fleet-power")]
import fleet_test_support as fts  # noqa: E402

TOKEN = "ACK-COV2D-T1"
ROWS = [ln.split("\t") for ln in (PKG / "files.tsv").read_text().splitlines()]
NAME = "oofvc-r3-dump-20261127.tar"
HSI = r'''echo "$*" >> "$T/hsi.log"
[ "$1" = -q ] && [ "$#" -eq 2 ] || exit 64
read -r c a b d <<< "$2"
f() { echo "$T/tape/${1##*/}"; }
[ "${T_FAIL:-}" != "$c" ] || { [ "$c" != put ] || cat > "$(f "$d")"; echo "$c failed"; exit 72; }
case "$c" in
  mkdir) mkdir -p "$T/tape" ;;
  ls) if [ -f "$(f "$b")" ]; then ls -l "$(f "$b")"; else ls -l "$T/tape"; fi ;;
  put) [ "$a $b" = "- :" ] || exit 65; cat > "$(f "$d")"; [ -z "${T_SPOIL:-}" ] || eval "$T_SPOIL" ;;
  get) [ "$a $b" = "- :" ] || exit 65; cat "$(f "$d")"; exit "${T_GET_RC:-0}" ;;
  hashcreate|hashverify) [ -f "$(f "$a")" ] ;;
  mv) mv "$(f "$a")" "$(f "$b")" ;;
  *) exit 66 ;;
esac'''
QUOTA = '''echo "|                                pscratch |   17.86TiB |    20.00TiB |  89.3% |"
echo "| josephrb usage on HPSS charged to m3246 |  ${T_USED:-464.00GiB} |   512.00GiB |  90.6% |  - |  - |  - |"'''


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Pins(unittest.TestCase):
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "mk_ibutrace.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_two_sets(self):
        r3, evl = "oofvc-20261126-r3/", "ibuchi-evloop-20261123/products/rebuild/rebuild.npz"
        self.assertEqual([(m, s[:8], n, p) for m, s, n, p in ROWS if m == "ibuhome"],
                         [("ibuhome", "cbf34bd8", "30474810", r3 + "join/oofvc_rows.npz"), ("ibuhome", "93990a88", "-", evl)])
        dumps = [r[3] for r in ROWS if r[0] == "ibutape"]
        self.assertEqual(dumps, [f"{r3}dump/{k}.root" for k in "1A 1B 1C 1D 1E 1F 1G 1L 1M 1N 1O 1P".split()])
        self.assertEqual((len(ROWS), len({r[1] for r in ROWS})), (14, 14))

    def test_the_program_has_no_deleting_or_changing_call(self):
        code = (PKG / "remote_head.sh").read_text().split("<<'@@PYEND'\n")[1]
        self.assertIsNone(re.search(r"\b(remove|unlink|rmdir|rmtree|rename|replace|chmod|chown|utime|truncate|mkdir|makedirs|symlink|link|system|shutil)\(", code))
        self.assertEqual(re.findall(r"\bopen\(([^)]*)\)", code),
                         ["path, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW", 'fileobj=out, mode="w|", format=tarfile.USTAR_FORMAT', 'fileobj=src, mode="r|"'])
        self.assertEqual(set(re.findall(r'hsi\(f"(\w+)', code)), {"mkdir", "ls", "hashcreate", "hashverify", "mv"})
        self.assertEqual(set(re.findall(r'Popen\(\["(\w+)"(?:, "-q", f"(\w+))?', code)), {("tar", ""), ("hsi", "get"), ("hsi", "put")})


class Remote(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.root = self.d / "ps"
        self.src = (PKG / "fetch_ibutrace.sh").read_text()
        for a, b in (('P = "/pscratch/sd/j/josephrb"\n', f'P = "{self.root}"\n'),
                     ("PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"PY={sys.executable}\n")):
            self.sub(a, b)
        self.body = {}
        for i, (mode, s, n, p) in enumerate(ROWS):
            self.body[p] = b"%d " % i * (4000 + 37 * i)
            f = self.root / p
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(self.body[p])
            os.utime(f, ns=(1795740833 * 10**9 + i, 1795740000 * 10**9 + i))
            self.sub("\t".join((mode, s, n, p)) + "\n", "\t".join((mode, sha(self.body[p]), n if n == "-" else str(len(self.body[p])), p)) + "\n")
        fake_bin(self.d, "hsi", HSI)
        fake_bin(self.d, "hpssquota", QUOTA)
        self.before = self.state()

    def sub(self, a, b):
        self.assertEqual(self.src.count(a), 1, a)
        self.src = self.src.replace(a, b)

    def state(self):
        return {str(p): (p.lstat().st_ino, p.lstat().st_mtime_ns, p.lstat().st_atime_ns, p.lstat().st_ctime_ns, p.lstat().st_size)
                for p in sorted(self.root.rglob("*")) if not p.is_dir()} | {str(p): p.lstat().st_mtime_ns for p in self.root.rglob("*") if p.is_dir()}

    def run_it(self, *args, **env):
        r = subprocess.run(["bash", "-s", *args], input=self.src.encode(), capture_output=True, timeout=60,
                           env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})
        self.err = r.stderr.decode()
        return r.returncode, r.stdout

    def tape(self):
        return sorted(p.name for p in (self.d / "tape").iterdir()) if (self.d / "tape").exists() else []

    def rows(self, mode):
        return [r[3] for r in ROWS if r[0] == mode]

    def unpack(self, tar, new="new"):
        pkg = self.d / "pkg"
        pkg.mkdir(exist_ok=True)
        shutil.copy(PKG / "unpack_ibutrace.py", pkg)
        (pkg / "files.tsv").write_text(re.search(r'line in """\\\n(.*?)\n"""', self.src, re.S)[1] + "\n")
        (self.d / "s.out").write_bytes(tar)
        return subprocess.run([sys.executable, "-I", "-B", str(pkg / "unpack_ibutrace.py"), str(self.d / "s.out"), str(self.d / new)],
                              capture_output=True, text=True)

    def test_home_round_trip(self):
        rc, tar = self.run_it("ibuhome")
        self.assertEqual(rc, 0, self.err)
        for word in ("BEFORE", "AFTER"):
            for p in self.rows("ibuhome"):
                self.assertIn(f"{word} OK {sha(self.body[p])} {len(self.body[p])} {p}\n", self.err)
        r = self.unpack(tar)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual({p.name: p.read_bytes() for p in (self.d / "new").iterdir()}, {Path(p).name: self.body[p] for p in self.rows("ibuhome")})
        self.assertEqual(self.unpack(tar).returncode, 2)                     # the folder exists now
        self.assertEqual(self.state(), self.before)                          # nothing on scratch changed, access times included
        self.assertFalse((self.d / "hsi.log").exists())

    def test_tape_round_trip(self):
        rc, out = self.run_it("ibutape")
        self.assertEqual((rc, out), (0, b""), self.err)
        self.assertEqual(self.tape(), [NAME])
        with tarfile.open(self.d / "tape" / NAME) as tf:
            self.assertEqual([(m.name, tf.extractfile(m).read()) for m in tf], [(p, self.body[p]) for p in self.rows("ibutape")])
        for word in ("BEFORE OK", "AFTER OK", "READ BACK"):
            self.assertEqual(self.err.count(word + " "), 12, word)
        self.assertIn("read back: hsi get=OK members=OK stream=OK GNU tar=OK", self.err)
        self.assertEqual(self.state(), self.before)
        verbs = [ln.split()[1] for ln in (self.d / "hsi.log").read_text().splitlines()]
        self.assertEqual(verbs, ["mkdir", "ls", "put", "hashcreate", "hashverify", "get", "mv", "ls"])

    def test_a_second_tape_run_refuses(self):
        for name in (NAME, NAME + ".part"):
            shutil.rmtree(self.d / "tape", ignore_errors=True)
            (self.d / "tape").mkdir()
            (self.d / "tape" / name).write_bytes(b"old")
            self.assertEqual(self.run_it("ibutape")[0], 9, self.err)
            self.assertEqual((self.d / "tape" / name).read_bytes(), b"old")

    def test_one_bad_file_sends_nothing(self):
        def grow(f): f.write_bytes(f.read_bytes() + b"x")
        def change(f): f.write_bytes(b"X" + f.read_bytes()[1:])
        def gone(f): f.unlink()
        def link(f): f.rename(self.d / "x"); f.symlink_to(self.d / "x")
        def hard(f): os.link(f, self.d / "y")
        def linkdir(f): f.parent.rename(self.d / "z"); f.parent.symlink_to(self.d / "z")
        for mode in ("ibuhome", "ibutape"):
            for how in (grow, change, gone, link, hard, linkdir):
                for i in (0, -1):
                    with self.subTest(mode=mode, how=how.__name__, i=i):
                        self.setUp()
                        how(self.root / self.rows(mode)[i])
                        rc, out = self.run_it(mode)
                        self.assertEqual((rc, out, self.tape()), (9, b"", []), self.err)
                        if how not in (grow, change) or (how is grow and (mode, i) == ("ibuhome", 0)):      # this one has a recorded size
                            self.assertNotIn("BEFORE", self.err)             # refused before any file was opened

    def test_the_size_limits(self):
        self.assertIn("MAX_UNSIZED = 1000000\nMAX_DUMPS = 1696342340\n", self.src)
        n = len(self.body[self.rows("ibuhome")[1]])
        total = sum(len(self.body[p]) for p in self.rows("ibutape"))
        good = self.src
        for mode, a, limit in (("ibuhome", "MAX_UNSIZED = 1000000", n), ("ibutape", "MAX_DUMPS = 1696342340", total)):
            self.src = good
            self.sub(a, f"{a.split()[0]} = {limit}")
            self.assertEqual(self.run_it(mode)[0], 0, self.err)
            self.src = good
            self.sub(a, f"{a.split()[0]} = {limit - 1}")
            self.assertEqual(self.run_it(mode)[:2], (9, b""), self.err)
            self.assertIn("above the limit of", self.err)
            self.assertNotIn("BEFORE", self.err)

    def test_hpss_quota(self):
        for used in ("511.99999GiB", "nonsense", "464.00XiB"):
            with self.subTest(used):
                self.assertEqual(self.run_it("ibutape", T_USED=used)[0], 9, self.err)
                self.assertFalse((self.d / "hsi.log").exists())

    def test_a_failing_hsi_command_never_gives_the_final_name(self):
        for verb, rc in (("mkdir", 9), ("ls", 9), ("put", 1), ("hashcreate", 1), ("hashverify", 1), ("get", 1), ("mv", 1)):
            with self.subTest(verb):
                shutil.rmtree(self.d / "tape", ignore_errors=True)
                self.assertEqual(self.run_it("ibutape", T_FAIL=verb)[0], rc, self.err)
                self.assertNotIn(NAME, self.tape())
                self.assertEqual(self.state(), self.before)

    def test_a_tape_read_that_ends_with_an_error_is_not_accepted(self):
        self.assertEqual(self.run_it("ibutape", T_GET_RC="1")[0], 1, self.err)
        self.assertIn("hsi get=FAILED members=OK stream=OK GNU tar=OK", self.err)
        self.assertEqual(self.tape(), [NAME + ".part"])

    def test_a_spoiled_archive_is_found_and_does_not_hang(self):
        part = f'"$T/tape/{NAME}.part"'
        for how, spoil in {"one byte": f"printf Z | dd of={part} bs=1 seek=3000 conv=notrunc status=none", "cut in a member": f"truncate -s 30000 {part}",
                           "cut at the end": f"truncate -s -512 {part}", "added": f"printf Z >> {part}", "empty": f": > {part}",
                           "header": f"printf Z | dd of={part} bs=1 seek=3 conv=notrunc status=none"}.items():
            with self.subTest(how):
                shutil.rmtree(self.d / "tape", ignore_errors=True)
                t = time.time()
                self.assertEqual(self.run_it("ibutape", T_SPOIL=spoil)[0], 1, self.err)
                self.assertLess(time.time() - t, 30)
                self.assertEqual(self.tape(), [NAME + ".part"])

    def test_a_file_that_changes_during_the_run_is_found(self):
        f = self.root / self.rows("ibutape")[4]
        for how, spoil in {"content": f'printf Z >> "{f}"', "read by someone": f'touch -a "{f}"'}.items():
            with self.subTest(how):
                self.setUp()
                f = self.root / self.rows("ibutape")[4]
                spoil = spoil.replace(re.search(r'"(.*)"', spoil)[1], str(f))
                self.assertEqual(self.run_it("ibutape", T_SPOIL=spoil)[0], 1, self.err)
                self.assertIn("AFTER FAILED " + self.rows("ibutape")[4], self.err)
                self.assertEqual(self.tape(), [NAME + ".part"])

    def test_usage(self):
        for bad in ((), ("home",), ("ibuhome", "x"), ("ibutape", "ibuhome"), ("",)):
            with self.subTest(bad):
                self.assertEqual(self.run_it(*bad), (2, b""))

    def test_unpack_refuses_anything_else(self):
        good = self.run_it("ibuhome")[1]
        a, b = self.rows("ibuhome")

        def tar(*members):
            f = io.BytesIO()
            with tarfile.open(fileobj=f, mode="w") as tf:
                for name, body in members:
                    ti = tarfile.TarInfo(name)
                    ti.size = len(body)
                    tf.addfile(ti, io.BytesIO(body))
            return f.getvalue()
        A, B = (a, self.body[a]), (b, self.body[b])
        self.assertEqual(self.unpack(tar(A, B), "ok").returncode, 0)
        for how, t in {"half": good[:len(good) // 2], "empty": b"", "one": tar(A), "order": tar(B, A), "extra": tar(A, B, ("../x", b"")),
                       "changed": tar(A, (b, B[1] + b"x")), "changed first": tar((a, b"X" + A[1][1:]), B)}.items():
            with self.subTest(how):
                self.assertEqual(self.unpack(t).returncode, 2)
                self.assertFalse((self.d / "new").exists())


class Launcher(unittest.TestCase):
    """The gates are the copyhome launcher's own; these tests drive them in this package's file."""
    NAME = "connect_ibutrace.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("ibutrace-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "fetch_ibutrace.sh", self.pkg)
        src = (PKG / self.NAME).read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap", STOPFILE=f"{self.d}/NERSC-STOP").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.head, self.tail = src[:b0] + blk, src[b1:]
        self.install()
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def install(self, tail=None):
        (self.pkg / self.NAME).write_text(self.head + (tail or self.tail))
        self.sha = sha((self.pkg / self.NAME).read_bytes())

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def refused(self, rc, *args, **env):
        r = self.go(*args, **env)
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_gates(self):
        self.refused(3, "0" * 64, TOKEN, "ibuhome")
        self.refused(2, self.sha, "nope", "ibuhome")
        self.refused(3, self.sha, "ACK-COV2D-T2", "ibuhome")
        self.refused(4, self.sha, TOKEN, "ibuhome", T_CERT="2000")
        self.refused(4, self.sha, TOKEN, "ibutape", T_CERT="4000")
        for bad in ((), ("ms139",), ("ibuhome", "x"), ("ibuhome", "--check-only", "x"), ("ibuhome", "ibutape")):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        for good in ("ibuhome", "ibutape"):
            self.refused(0, self.sha, TOKEN, good, "--check-only")

    def test_the_stop_file_refuses_everything(self):
        self.assertEqual(re.findall(r"^STOPFILE=.*$", (PKG / self.NAME).read_text(), re.M), ["STOPFILE=/home/agent/director-tools/hub/NERSC-STOP"])
        stop = self.d / "NERSC-STOP"
        for make in (stop.touch, lambda: stop.symlink_to(self.d / "nowhere")):
            make()
            for a in (("ibuhome",), ("ibutape",), ("ibuhome", "--check-only"), ("ibutape", "--check-only")):
                self.refused(3, self.sha, TOKEN, *a)
                self.assertIn("NERSC-STOP exists", self.go(self.sha, TOKEN, *a).stdout)
            stop.unlink()
        self.refused(0, self.sha, TOKEN, "ibuhome", "--check-only")

    def test_a_changed_remote_script_refuses(self):
        p = self.pkg / "fetch_ibutrace.sh"
        p.write_text(p.read_text() + "# changed\n")
        self.refused(3, self.sha, TOKEN, "ibuhome")

    def test_one_connect_sends_the_pinned_script_and_keeps_the_out(self):
        for mode, limit in (("ibuhome", 1500), ("ibutape", 3300)):
            r = self.go(self.sha, TOKEN, mode, T_RC="9")
            self.assertEqual(r.returncode, 9, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual(len(log), 1)
            self.assertTrue(log[0].endswith(f"saul.nersc.gov exec timeout -k 10 {limit} nice -n 19 bash -s {mode}"), log[0])
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "fetch_ibutrace.sh").read_bytes())
            out = [p for p in (self.d / "out").iterdir() if re.fullmatch(mode + r"-\d{8}T\d{6}Z", p.name)]
            self.assertEqual((len(out), (out[0] / "s.out").read_text()), (1, "remote\n"))
            (self.d / "ssh.log").unlink()


if __name__ == "__main__":
    unittest.main()
