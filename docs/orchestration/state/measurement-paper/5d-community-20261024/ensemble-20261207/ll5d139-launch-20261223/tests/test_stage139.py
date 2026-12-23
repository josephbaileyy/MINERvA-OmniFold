"""LL5D-139's copy step, whole and on made-up files: the launcher, a stand-in for ssh that runs what it is sent, and a folder in place of scratch.
Nothing connects anywhere, and version 2's two files are never opened.

    python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223/tests/test_stage139.py
"""
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
C = REPO / "nd-unfolding/ensemble/ll5d139"
sys.path[:0] = [str(REPO / "docs/orchestration/fleet-power"), str(PKG)]
import fleet_test_support as fts  # noqa: E402
import mk_launch139 as mk  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
NAMES = ("assembly", "cresp", "ratio_g18", "ratio_ar23")
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


def real_pins() -> dict:
    return json.loads((C / "pins139.json").read_text())["pins"]


class Stage(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("ll5d139-stage-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg, self.ps, self.home = self.d / "pkg", self.d / "ps", self.d / "home"
        ratios = self.ps / "tunes139-20261223T022822Z/out/prep/bridged"
        for x in (self.pkg, ratios, self.home, self.d / "bin"):
            x.mkdir(parents=True)
        (self.d / "priv").mkdir(mode=0o700)
        self.data = {k: f"made up {k}\n".encode() + bytes(range(256)) * n for k, n in zip(NAMES, (470, 50, 2100, 2100))}
        self.at = {"assembly": self.home / "a.npz", "cresp": self.home / "c.npz", "ratio_g18": ratios / "genie_v3_g18.json", "ratio_ar23": ratios / "genie_v3_ar23.json"}
        for k, p in self.at.items():
            p.write_bytes(self.data[k])
        self.to = self.ps / "ll5d139-staged-20261224"
        pins = {k: {"path": str(self.at[k]), "sha256": sha(self.data[k])} for k in NAMES}
        script = (PKG / "stage139.sh").read_text().replace(f"P={P}\n", f"P={self.ps}\n")
        for k, v in real_pins().items():
            if k in NAMES:
                self.assertEqual(script.count(v["sha256"]), 1, k)
                script = script.replace(v["sha256"], pins[k]["sha256"])
        (self.pkg / "stage139.sh").write_text(script)
        src = mk.connect_stage(script.encode(), pins).decode()
        a, b = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[a:b]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", STOPFILE=f"{self.d}/NERSC-STOP").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / "connect.sh").write_text(src[:a] + blk + src[b:])
        self.sha = sha((self.pkg / "connect.sh").read_bytes())
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        self.fake("pmset", "echo \"Now drawing from 'AC Power'\"")
        self.fake("ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        # like sshd: the remote command in a shell, with a pipe for its input. T_CUT: the connection breaks after so many bytes
        self.fake("ssh", f'echo "${{@: -1}}" >> {self.d}/ssh.log; head -c "${{T_CUT:-99999999}}" | bash -c "${{@: -1}}"')

    def fake(self, name, body):
        (self.d / "bin" / name).write_text(f"#!/bin/bash\n{body}\n")
        (self.d / "bin" / name).chmod(0o755)

    def go(self, *args, **env):
        r = subprocess.run(["bash", str(self.pkg / "connect.sh"), *(args or (self.sha, TOKEN, "stage"))], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL,
                           env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})
        self.assertEqual(list((self.d / "priv/snap").iterdir()) if (self.d / "priv/snap").exists() else [], [], "the private snapshot is still there")
        return r

    def out(self) -> Path:
        o, = (self.d / "out").iterdir()
        return o

    def again(self):
        shutil.rmtree(self.d / "out")

    def connects(self) -> int:
        f = self.d / "ssh.log"
        return len(f.read_text().splitlines()) if f.exists() else 0

    def test_both_ways(self):
        before = {k: os.stat(p).st_atime_ns for k, p in self.at.items() if k.startswith("ratio")}
        r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sorted(str(p.relative_to(self.to)) for p in self.to.rglob("*")), ["cresp.npz", "s1", "s1/s1_assembly.npz"])
        for k, n in (("assembly", "s1/s1_assembly.npz"), ("cresp", "cresp.npz")):
            self.assertEqual(((self.to / n).read_bytes(), (self.to / n).stat().st_mode & 0o777), (self.data[k], 0o400))
        o = self.out()
        self.assertEqual({p.name: p.read_bytes() for p in (o / "ratios").iterdir()}, {self.at[k].name: self.data[k] for k in ("ratio_g18", "ratio_ar23")})
        self.assertEqual({k: os.stat(self.at[k]).st_atime_ns for k in before}, before)
        self.assertEqual(self.connects(), 1)
        # what the runner commits has the checksums, and nothing of the two files
        kept = b"".join(p.read_bytes() for p in o.iterdir() if p.is_file() and p.name != "s.out") + r.stdout.encode()
        for k in ("assembly", "cresp"):
            self.assertIn(sha(self.data[k]).encode(), kept)
            self.assertFalse(self.data[k][:12] in kept or base64.b64encode(self.data[k])[:16] in kept, k)
        self.assertEqual(self.data["assembly"], self.at["assembly"].read_bytes())

    def test_a_second_run_changes_nothing(self):
        self.go()
        was = (self.to / "cresp.npz").stat().st_mtime_ns
        self.again()
        (self.to / "s1/s1_assembly.npz").unlink()                             # as if the first one had ended between the two files
        r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout + (self.out() / "s.err").read_text())
        self.assertEqual(((self.to / "cresp.npz").stat().st_mtime_ns, (self.to / "s1/s1_assembly.npz").read_bytes()), (was, self.data["assembly"]))

    def test_another_file_in_the_place_is_a_stop_and_stays(self):
        for what in ("cresp.npz", "s1/s1_assembly.npz", "more"):
            with self.subTest(what):
                shutil.rmtree(self.to, ignore_errors=True)
                (self.to / "s1").mkdir(parents=True)
                (self.to / what).write_text("other")
                r = self.go()
                self.assertEqual((r.returncode, (self.to / what).read_text(), (self.out() / "s.out").read_bytes()), (2, "other", b""))
                self.again()
        shutil.rmtree(self.to)
        (self.d / "else").mkdir()
        self.to.symlink_to(self.d / "else")
        self.assertEqual((self.go().returncode, list((self.d / "else").iterdir())), (2, []))

    def test_nothing_is_written_when_a_file_is_wrong_or_the_connection_breaks(self):
        size = (self.pkg / "stage139.sh").stat().st_size
        for cut in (size // 2, size + 1000, size + 4 * len(self.data["assembly"]) // 3 + 3000):
            with self.subTest(cut=cut):
                self.assertNotEqual(self.go(T_CUT=str(cut)).returncode, 0)
                self.assertFalse(self.to.exists())
                self.again()
        self.at["ratio_ar23"].write_bytes(b"changed")
        self.assertEqual((self.go().returncode, self.to.exists()), (2, False))
        self.again()
        self.at["ratio_ar23"].unlink()
        self.assertEqual((self.go().returncode, self.to.exists()), (2, False))

    def test_a_broken_tar_fails_at_home(self):
        self.fake("ssh", "cat > /dev/null; echo no tar")
        self.assertEqual(self.go().returncode, 5)
        self.again()
        self.fake("ssh", f"cat > /dev/null; mkdir -p {self.d}/x; cd {self.d}/x && echo a > genie_v3_g18.json && echo b > genie_v3_ar23.json && tar -cf - *.json")
        r = self.go()
        self.assertEqual((r.returncode, "HOME-CHECK FAILED" in r.stdout), (5, True))

    def test_the_gates(self):
        for rc, *a in ((3, "0" * 64, TOKEN, "stage"), (2, self.sha, "nope", "stage"), (3, self.sha, "ACK-COV2D-T2", "stage"), (2, self.sha, TOKEN), (2, self.sha, TOKEN, "login", "x", "y"),
                       (2, self.sha, TOKEN, "stage", "x"), (2, self.sha, TOKEN, "stage", "--check-only", "x"), (0, self.sha, TOKEN, "stage", "--check-only")):
            with self.subTest(a=a):
                self.assertEqual(self.go(*a).returncode, rc)
        self.assertEqual(self.go(T_CERT="1000").returncode, 4)
        (self.d / "NERSC-STOP").touch()
        self.assertEqual(self.go().returncode, 3)
        (self.d / "NERSC-STOP").unlink()
        self.at["cresp"].write_bytes(b"another file")
        r = self.go()
        self.assertEqual((r.returncode, "not the pinned" in r.stdout), (3, True))
        self.at["cresp"].write_bytes(self.data["cresp"])
        (self.pkg / "stage139.sh").write_text("changed\n")
        self.assertEqual(self.go().returncode, 3)
        self.assertEqual((self.connects(), (self.d / "out").exists()), (0, False))


class Committed(unittest.TestCase):
    def test_the_paths_and_digests_are_the_tests_own(self):
        w, src, pins = json.loads((C / "world139.json").read_text()), (PKG / "stage139.sh").read_text(), real_pins()
        to = P + re.search(r"^D=\$P(/\S+)$", src, re.M).group(1)
        self.assertEqual((w["staged"], w["cresp"]), (to, f"{to}/cresp.npz"))
        self.assertIn('"$D/s1/s1_assembly.npz" "$ASSEMBLY"', src)
        r = P + re.search(r"^R=\$P(/\S+)$", src, re.M).group(1)
        for var, k in (("ASSEMBLY", "assembly"), ("CRESP", "cresp"), ("G18", "ratio_g18"), ("AR23", "ratio_ar23")):
            self.assertIn(f"\n{var}={pins[k]['sha256']}\n", src)
        self.assertEqual([pins[f"ratio_{t}"]["path"] for t in ("g18", "ar23")], [f"{r}/genie_v3_{t}.json" for t in ("g18", "ar23")])

    def test_it_deletes_and_submits_nothing(self):
        code = "\n".join(x for x in (PKG / "stage139.sh").read_text().splitlines() if not x.startswith("#"))
        self.assertIsNone(re.search(r"\b(rm|rmdir|mv|unlink|sbatch|srun|scancel)\b", code))


if __name__ == "__main__":
    unittest.main()
