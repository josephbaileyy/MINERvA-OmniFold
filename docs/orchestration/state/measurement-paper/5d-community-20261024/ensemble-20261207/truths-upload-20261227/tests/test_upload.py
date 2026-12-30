"""The upload, whole and on made-up files: the launcher, a stand-in for ssh that runs what it is sent, and a folder in place of the project folder.
Nothing connects anywhere, and the five real files are never opened.

    python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/truths-upload-20261227/tests/test_upload.py
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
sys.path[:0] = [str(REPO / "docs/orchestration/fleet-power"), str(PKG)]
import fleet_test_support as fts  # noqa: E402
import mk_upload as mk  # noqa: E402

TARGET = "/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/truths139-20261227"
TOKEN = "ACK-COV2D-T1"
NAMES = ("s.out", "truth_ALL.union.npz", "truth_PA.union.npz", "truth_PB.union.npz", "truth_PC.union.npz")
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


class Upload(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("truths-upload-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg, self.home, self.to = self.d / "pkg", self.d / "home", self.d / "project/truths"
        for x in (self.pkg, self.home, self.to.parent, self.d / "bin"):
            x.mkdir(parents=True)
        (self.d / "priv").mkdir(mode=0o700)
        self.data = {n: f"made up {n}\n".encode() + bytes(range(256)) * k for n, k in zip(NAMES, (9000, 130, 120, 121, 122))}
        for n, b in self.data.items():
            (self.home / n).write_bytes(b)
        script = (PKG / "upload.sh").read_text()
        self.assertEqual(script.count(f"D={TARGET}\n"), 1)
        script = script.replace(f"D={TARGET}\n", f"D={self.to}\n")
        self.assertEqual(script.count("mktemp -d /tmp/truths139."), 1)
        (self.d / "tmp").mkdir()
        script = script.replace("mktemp -d /tmp/", f"mktemp -d {self.d}/tmp/")
        for size, h, n in mk.table(script):
            script = script.replace(f"{size} {h} {n}", f"{len(self.data[n])} {sha(self.data[n])} {n}")
        self.script = script
        self.last = f"DONE files=5 bytes={sum(map(len, self.data.values()))}"
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        self.fake("pmset", "echo \"Now drawing from 'AC Power'\"")
        self.fake("ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        # like sshd: the remote command in a shell, with a pipe for its input. T_CUT: the connection breaks after so many bytes
        self.fake("ssh", f'echo "${{@: -1}}" >> {self.d}/ssh.log; head -c "${{T_CUT:-99999999}}" | bash -c "${{@: -1}}"')
        self.build()

    def build(self):
        """The launcher for ``self.script``, with this test's folders in place of the real ones."""
        (self.pkg / "upload.sh").write_text(self.script)
        src = mk.connect(self.script.encode(), {n: str(self.home / n) for n in NAMES}).decode()
        a, b = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[a:b]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", STOPFILE=f"{self.d}/NERSC-STOP").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / "connect.sh").write_text(src[:a] + blk + src[b:])
        self.sha = sha((self.pkg / "connect.sh").read_bytes())

    def fake(self, name, body):
        (self.d / "bin" / name).write_text(f"#!/bin/bash\n{body}\n")
        (self.d / "bin" / name).chmod(0o755)

    def go(self, *args, kill=False, **env):
        r = subprocess.run(["bash", str(self.pkg / "connect.sh"), *(args or (self.sha, TOKEN, "upload"))], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL,
                           env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})
        self.assertEqual(list((self.d / "priv/snap").iterdir()) if (self.d / "priv/snap").exists() else [], [], "the private snapshot is still there")
        self.assertEqual([] if kill else list((self.d / "tmp").iterdir()), [], "the temporary folder is still there")
        return r

    def out(self) -> Path:
        o, = (self.d / "out").iterdir()
        return o

    def log(self) -> list:
        return (self.out() / "s.out").read_text().splitlines()

    def again(self):
        shutil.rmtree(self.d / "out")

    def connects(self) -> int:
        f = self.d / "ssh.log"
        return len(f.read_text().splitlines()) if f.exists() else 0

    def test_the_whole_upload(self):
        r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual({p.name: p.read_bytes() for p in self.to.iterdir()}, self.data)
        self.assertEqual({p.stat().st_mode & 0o777 for p in self.to.iterdir()}, {0o440})
        self.assertEqual(self.to.stat().st_mode & 0o777, 0o750)
        self.assertEqual(self.log()[-1], self.last)
        self.assertEqual(self.log()[1], f"all five files arrived whole; now making {self.to}")
        self.assertEqual([x for x in self.log() if x.startswith("ok ")], [f"ok {sha(b)} {len(b)} {self.to / n}" for n, b in self.data.items()])
        self.assertEqual(self.connects(), 1)
        # what the runner commits has the checksums, and nothing of the files
        kept = b"".join(p.read_bytes() for p in self.out().iterdir()) + r.stdout.encode()
        for n, b in self.data.items():
            self.assertIn(sha(b).encode(), kept)
            self.assertNotIn(b[:16], kept, n)
            self.assertEqual((self.home / n).read_bytes(), b)

    def test_a_target_that_exists_is_a_stop_and_stays(self):
        self.go()
        was = {p: p.stat().st_mtime_ns for p in self.to.iterdir()}
        self.again()
        self.assertEqual((self.go().returncode, {p: p.stat().st_mtime_ns for p in self.to.iterdir()}), (9, was))
        self.again()
        shutil.rmtree(self.to)
        (self.d / "else").mkdir()
        for link in (self.d / "else", self.d / "nowhere"):
            self.to.symlink_to(link)
            self.assertEqual((self.go().returncode, list((self.d / "else").iterdir()), (self.d / "nowhere").exists()), (9, [], False))
            self.assertIn(f"STOP {self.to} exists", self.log())
            self.again()
            self.to.unlink()
        self.to.write_text("a file")
        self.assertEqual((self.go().returncode, self.to.read_text()), (9, "a file"))

    def test_without_the_parent_folder_nothing_is_written(self):
        self.to.parent.rmdir()
        self.assertEqual((self.go().returncode, self.to.parent.exists()), (9, False))

    def test_nothing_is_written_when_the_connection_breaks(self):
        at = len(self.script)
        cuts = [at // 2]
        for b in self.data.values():
            cuts.append(at + 1000)
            at += len(b)
        # the last two: all five files have arrived, but not the end
        for cut in (*cuts, at, at + 2):
            with self.subTest(cut=cut):
                self.assertNotEqual(self.go(T_CUT=str(cut)).returncode, 0)
                self.assertFalse(self.to.exists())
                self.again()
        self.assertEqual(self.go(T_CUT=str(at + 4)).returncode, 0)

    def test_the_step_checks_size_and_sum_itself(self):
        # the files as sent stay the good ones: only the script's own table is wrong, or the last line
        pc = len(self.data["truth_PC.union.npz"])
        for old, new, end, says in ((sha(self.data["truth_PB.union.npz"]), "0" * 64, "END\n", "truth_PB.union.npz did not arrive at its sha256"),
                                    (f"{pc} ", "17 ", "END\n", "truth_PC.union.npz did not arrive at its sha256"), (f"{pc} ", f"{pc + 9} ", "END\n", "did not arrive whole"),
                                    *(("", "", e, "the end did not arrive") for e in ("more\n", "", "END", "END\nmore\n", "\0END\n"))):
            with self.subTest(says, end=end):
                script = self.script.replace(old, new) if old else self.script
                self.assertEqual(script != self.script, bool(old))
                r = subprocess.run(["bash", "-s"], input=script.encode() + b"".join(self.data.values()) + end.encode(), capture_output=True, timeout=60)
                self.assertEqual((r.returncode, self.to.exists(), says in r.stdout.decode(), list((self.d / "tmp").iterdir())), (9, False, True, []), r.stdout)

    def test_no_room_on_the_login_node_is_a_stop_before_anything_is_written(self):
        real, size = shutil.which("head"), len(self.data["truth_PA.union.npz"])
        self.fake("head", f'[ "$2" = {size} ] && exit 1; exec {real} "$@"')
        self.assertEqual((self.go().returncode, "could not take in truth_PA" in self.log()[-2], self.to.exists()), (9, True, False))
        (self.d / "bin/head").unlink()
        self.again()
        (self.d / "tmp").rmdir()
        (self.d / "tmp").write_text("")
        self.assertEqual((self.go(kill=True).returncode, "no temporary folder" in self.log()[-2], self.to.exists()), (9, True, False))

    def test_a_stop_after_the_first_write_leaves_what_is_there(self):
        real = shutil.which("dd")
        # the third file comes out short, comes out with other bytes, or can't be written; each has its own message
        for what, says in (('head -c 100 > "${1#of=}"', "has another size"), ('tr a b > "${1#of=}"', "reads back with another sha256"),
                           ('cat > "${1#of=}"; exit 1', "could not write")):
            with self.subTest(what):
                self.fake("dd", f'case "$1" in of=*truth_PA*) {what} ;; *) exec {real} "$@" ;; esac')
                r = self.go()
                self.assertEqual((r.returncode, self.log()[-1].split()[-1]), (1, "rc=1"), r.stdout)
                self.assertIn(says, self.log()[-2])
                self.assertEqual({n: (self.to / n).read_bytes() for n in NAMES[:2]}, {n: self.data[n] for n in NAMES[:2]})
                self.assertFalse((self.to / NAMES[3]).exists())
                (self.d / "bin/dd").unlink()
                self.again()
                self.assertEqual(self.go().returncode, 9)
                self.again()
                shutil.rmtree(self.to)

    def test_a_step_cut_off_at_the_mkdir_has_said_so(self):
        self.fake("mkdir", 'case "$*" in *project/truths) kill -9 $PPID ;; *) exec /bin/mkdir "$@" ;; esac')
        r = self.go(kill=True)
        self.assertNotIn(r.returncode, (0, 1, 5, 9))
        self.assertIn("now making", self.log()[-1])

    def test_a_step_without_its_last_line_fails_at_home(self):
        self.fake("ssh", "cat > /dev/null; echo DONE files=4 bytes=1")
        r = self.go()
        self.assertEqual((r.returncode, "HOME-CHECK FAILED" in r.stdout), (5, True))

    def test_the_gates(self):
        for rc, *a in ((3, "0" * 64, TOKEN, "upload"), (2, self.sha, "nope", "upload"), (3, self.sha, "ACK-COV2D-T2", "upload"), (2, self.sha, TOKEN), (2, self.sha, TOKEN, "stage"),
                       (2, self.sha, TOKEN, "upload", "x"), (2, self.sha, TOKEN, "upload", "--check-only", "x"), (0, self.sha, TOKEN, "upload", "--check-only")):
            with self.subTest(a=a):
                self.assertEqual(self.go(*a).returncode, rc)
        self.assertEqual(self.go(T_CERT="1000").returncode, 4)
        (self.d / "NERSC-STOP").touch()
        self.assertEqual(self.go().returncode, 3)
        (self.d / "NERSC-STOP").unlink()
        for n in NAMES:
            (self.home / n).write_bytes(b"another file")
            r = self.go()
            self.assertEqual((r.returncode, "not the pinned" in r.stdout), (3, True), n)
            (self.home / n).write_bytes(self.data[n])
        (self.pkg / "upload.sh").write_text("changed\n")
        self.assertEqual(self.go().returncode, 3)
        self.assertEqual((self.connects(), (self.d / "out").exists(), self.to.exists()), (0, False, False))


class Committed(unittest.TestCase):
    def test_the_launcher_is_the_generators(self):
        self.assertEqual((PKG / "connect_upload.sh").read_bytes(), mk.connect())

    def test_the_sums_are_the_builds_own(self):
        r = PKG.parent / "period-truth-union-20261222/receipts"
        known = {n.rsplit("/", 1)[-1]: h for h, n in re.findall(r"^([0-9a-f]{64})\s+\*?(\S+)$", (r / "build-20261222/SHA256SUMS.txt").read_text(), re.M)}
        known["s.out"] = re.search(r"[0-9a-f]{64}", (r / "ptruth-20261222T092229Z/s.out.sha256").read_text()).group()
        rows = mk.table((PKG / "upload.sh").read_text())
        self.assertEqual([n for _, _, n in rows], list(NAMES))
        self.assertEqual({n: h for _, h, n in rows}, {n: known[n] for n in NAMES})
        self.assertEqual(sum(s for s, _, _ in rows), 6991412)
        self.assertEqual({k: v.rsplit("/", 1)[-1] for k, v in mk.HOME.items()}, {n: n for n in NAMES})

    def test_it_deletes_only_its_temporary_folder_submits_and_lists_nothing(self):
        code = "\n".join(x for x in (PKG / "upload.sh").read_text().splitlines() if not x.startswith("#"))
        clean = """  trap 'rm -rf -- "${T:?}"' EXIT\n"""
        self.assertEqual((code.count(clean), len(re.findall(r"\bT=", code))), (1, 1))
        self.assertLess(code.index("  T=$(mktemp -d /tmp/truths139.XXXXXXXX) || stop"), code.index(clean))
        code = code.replace(clean, "")
        self.assertIsNone(re.search(r"\b(rm|rmdir|mv|unlink|sbatch|srun|scancel|squeue|hsi|htar|ls|find|cp|ln)\b", code))
        self.assertEqual((code.count("mkdir "), "mkdir -p" in code), (1, False))


if __name__ == "__main__":
    unittest.main()
