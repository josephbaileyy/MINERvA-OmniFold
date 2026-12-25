#!/usr/bin/env python3
"""Tests of the rows 5-6 reference stage (../stage/): python3 -I test_refs_stage.py [-k NAME]

The steps' fakes (hsi, ssh, the fleet checkout, a certificate made here) are those of rows 1-4's test_f0_stage.py."""
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
ENS = PKG.parent
sys.path[:0] = [str(PKG / "stage"), str(ENS / "f0-20261213/stage")]
import make_refs_stage as G  # noqa: E402
import test_f0_stage as S  # noqa: E402

PY = sys.executable
TOKEN = "ACK-COV2D-REFS56-TEST"
PROT = "docs/orchestration/state/pscratch-listing-20261212/package/prot.txt"


def mode(p):
    return stat.S_IMODE(os.lstat(p).st_mode)


def rmtree(d):
    for root, dirs, _files in os.walk(d):
        for x in dirs:
            os.chmod(os.path.join(root, x), 0o755)
    shutil.rmtree(d)


def python_stdin(text, *args):
    return subprocess.run([PY, "-I", "-B", "-S", "-", *args], input=text.encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE)


class Table(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = json.loads(G.table())
        cls.rows = [r.split("\t") for r in (PKG / "tables/rows56-members.tsv").read_text().splitlines()[1:]]

    def test_every_member_with_its_pin(self):
        self.assertEqual((self.t["schema"], self.t["dest_top"], sorted(self.t["groups"])), ("tapestage/1", G.M.REFROOT, ["f0b"]))
        ms = self.t["groups"]["f0b"]["members"]
        got = [(m["member"].rsplit("/", 1)[1], m["sha256"], m["bytes"]) for m in ms]
        self.assertTrue(got == [(r[0] + ".npz", r[4], int(r[5])) for r in self.rows])       # no diff of 8,323 rows
        self.assertEqual(len(ms), 8323)
        for m in ms:
            self.assertEqual(m["dest"], "f0b/" + m["member"][len("pscratch/sd/j/josephrb/"):])

    def test_paths_are_those_of_the_manifest(self):
        sums = (S.show(G.M.T.SRC["f0b_sums"]).decode()).splitlines()[142:8465]
        self.assertTrue([f"{m['sha256']}  /{m['member']}" for m in self.t["groups"]["f0b"]["members"]] == sums)

    def test_the_tar_is_the_one_of_rows_1_to_4(self):
        old = json.loads((ENS / "f0-20261213/stage/tables/f0-stage-table.json").read_text())["groups"]["f0b"]
        self.assertEqual(self.t["groups"]["f0b"]["source"], old["source"])
        self.assertFalse({m["member"] for m in old["members"]} & {m["member"] for m in self.t["groups"]["f0b"]["members"]})

    def test_nothing_protected_and_a_root_of_its_own(self):
        prot = S.show(PROT).decode().split()
        self.assertEqual(len(prot), 36)
        for m in self.t["groups"]["f0b"]["members"]:
            for x in ("/" + m["member"], G.M.REFROOT + "/" + m["dest"]):
                self.assertFalse(any(x == q or x.startswith(q + "/") or q.startswith(x + "/") for q in prot), x)
        self.assertNotEqual(G.M.REFROOT, G.OLDROOT)
        self.assertFalse(G.M.REFROOT.startswith(G.OLDROOT + "/"))


class Generated(unittest.TestCase):
    def test_only_the_listed_edits(self):
        b2 = G.b2()
        for old, new in G.B2:
            self.assertEqual(b2.count(new), 1, new)
            b2 = b2.replace(new, old)
        self.assertEqual(b2, S.read("stage_tape_f0.py"))
        old, new = S.read("put_table_login.py").splitlines(), G.b1().splitlines()
        a, b = old.index("# --- end of TABLE"), new.index("# --- end of TABLE")
        i, j = (next(n for n, x in enumerate(t) if x.startswith("TABLE = ")) for t in (old, new))
        self.assertEqual([(x, y) for x, y in zip(old[:i], new[:j]) if x != y], [(x.strip(), y.strip()) for x, y in G.B1[:2]])
        self.assertEqual(i, j)
        at = next(i for i, x in enumerate(new[b:]) if x == "    if not os.path.lexists(ROOT):") + b
        self.assertEqual(new[at + 1], "        os.mkdir(ROOT, 0o750)")
        self.assertEqual(new[b:at] + new[at + 2:], old[a:])

    def test_changed_source_or_unmatched_edit_refused(self):
        with unittest.mock.patch.dict(G.SOURCES, {"stage_tape_f0.py": "0" * 64}), self.assertRaisesRegex(G.Refused, "2026-12-15"):
            G.b2()
        for text in ("no such line", "xx"):
            with self.assertRaisesRegex(G.Refused, "not once"):
                G.edit(text, [("x", "y")], "t")

    def test_short_table_refused(self):
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(PKG / "tables", d + "/t")
            p = Path(d, "t/rows56-members.tsv")
            lines = p.read_text().splitlines(True)
            for bad in (lines[:-1], lines[:-1] + [lines[1]]):
                p.write_text("".join(bad))
                with unittest.mock.patch.object(G, "TABLES", d + "/t"), self.assertRaisesRegex(G.Refused, "8,323 distinct"):
                    G.table()

    def test_pins_and_cli(self):
        src = (PKG / "stage/connect_refs56.sh").read_text()
        for key, what in G.PINS.items():
            r = subprocess.run([PY, "-I", "-B", str(PKG / "stage/make_refs_stage.py"), "--emit", what], stdout=subprocess.PIPE, check=True)
            self.assertIn(f"\n{key}={hashlib.sha256(r.stdout).hexdigest()}\n", src)
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            p = Path(d, "l.sh")
            with unittest.mock.patch.object(G, "LAUNCHER", str(p)):
                p.write_text(re.sub(r"^SB2_SHA=.*$", "SB2_SHA=" + "0" * 64, src, flags=re.M))
                self.assertEqual(G.main(["--pins", "--check"]), 1)
                self.assertEqual(G.main(["--pins"]), 0)
                self.assertEqual(p.read_text(), src)
                self.assertEqual(G.main(["--pins", "--check"]), 0)
                p.write_text(src.replace("SB2_SHA=", "SBX_SHA="))
                self.assertEqual(G.main(["--pins"]), 2)

    def test_launcher_is_the_old_one_less_two_steps(self):
        old = "../../f0-20261213/stage/connect_f0_stage.sh"
        a, b = (S.render_power.unrender(x) for x in (S.read("connect_f0_stage.sh"), (PKG / "stage/connect_refs56.sh").read_text()))
        self.assertEqual(S.udiff(a, b, old, "connect_refs56.sh"), (PKG / "stage/carryover-launcher.diff").read_text())

    def test_no_job_no_cfs(self):
        for text in (G.b1(), G.b2(), (PKG / "stage/connect_refs56.sh").read_text(), (PKG / "stage/make_refs_stage.py").read_text()):
            self.assertIsNone(re.search(r"\b(sbatch|srun|salloc)\b|-q xfer|--qos|/global/cfs", text))


class Steps(unittest.TestCase):
    """b1 and b2 as emitted, in a root of the test's own; b2 reads a small fixture tar through a fake hsi."""

    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="r56-"))
        self.top = self.d + "/refs"
        self.ref = [(f"pscratch/sd/x/runs/g{i % 2}/r{i}.npz", bytes([97 + i]) * (50 + i)) for i in range(5)]
        self.tar = S.tar_bytes(self.ref, extra=[("pscratch/sd/x/runs/other.npz", b"N" * 40)])
        Path(self.d, "f0b.tar").write_bytes(self.tar)
        Path(self.d, "hsi").write_text(f"#!/bin/sh\np=${{2##* : }}\nexec cat \"{self.d}/$(basename \"$p\")\"\n")
        os.chmod(self.d + "/hsi", 0o755)

    def tearDown(self):
        rmtree(self.d)

    def table(self):
        return {"schema": "tapestage/1", "dest_top": self.top, "groups": {"f0b": {
            "source": {"hpss": "/home/j/x/f0b.tar", "bytes": len(self.tar), "md5": hashlib.md5(self.tar).hexdigest(), "sha256": None,
                       "pscratch_copy": None},
            "members": [{"member": n, "dest": "f0b/" + n[len("pscratch/sd/x/"):], "sha256": S.sha(b), "bytes": len(b)} for n, b in self.ref]}}}

    def b1(self, table=None):
        src = S.sub_root(G.b1(), self.top)
        if table is not None:
            raw = json.dumps(table)
            i, j = src.index("TABLE = r'''"), src.index("# --- end of TABLE")
            src = src[:i] + f"TABLE = r'''{raw}'''\nTABLE_SHA = \"{S.sha(raw.encode())}\"\n" + src[j:]
        return python_stdin(src)

    def b2(self, groups="f0b"):
        p = f"{self.top}/{G.NAME}"
        return python_stdin(G.b2(), "--table", f"{p}:{S.sha(Path(p).read_bytes())}", "--groups", groups, "--dest-top", self.top,
                            "--hsi", self.d + "/hsi")

    def test_b1_makes_the_root_and_writes_the_real_table(self):
        r = self.b1()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((os.listdir(self.top), mode(self.top) & 0o027), ([G.NAME], 0))
        self.assertTrue(Path(self.top, G.NAME).read_text() == G.table())
        self.assertEqual(mode(f"{self.top}/{G.NAME}"), 0o444)
        r = self.b1()
        self.assertEqual(r.returncode, 0)
        self.assertIn(b"already in place", r.stdout)

    def test_b1_refuses_an_open_root_a_link_or_another_table(self):
        os.mkdir(self.top)
        os.chmod(self.top, 0o755)
        self.assertEqual(self.b1().returncode, 9)
        os.chmod(self.top, 0o750)
        Path(self.top, G.NAME).write_text("{}")
        self.assertEqual(self.b1().returncode, 9)
        self.assertEqual(Path(self.top, G.NAME).read_text(), "{}")
        rmtree(self.top)
        os.mkdir(self.d + "/elsewhere", 0o750)
        os.symlink(self.d + "/elsewhere", self.top)
        self.assertEqual(self.b1().returncode, 9)
        self.assertEqual(os.listdir(self.d + "/elsewhere"), [])

    def test_b1_then_b2(self):
        self.assertEqual(self.b1(self.table()).returncode, 0)
        r = self.b2()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for n, b in self.ref:
            p = f"{self.top}/f0b/{n[len('pscratch/sd/x/'):]}"
            self.assertEqual((Path(p).read_bytes(), mode(p)), (b, 0o444))
        self.assertFalse(os.path.exists(self.top + "/f0b/runs/other.npz"))
        rec = json.loads(Path(self.top, "RECEIPT.json").read_text())
        self.assertEqual((rec["verdict"], rec["files"], rec["dest_top"]), ("PASS", 5, self.top))
        self.assertEqual(self.b2().returncode, 2)                    # never twice in one root

    def test_b2_refuses_a_wrong_member_or_tar_and_promotes_nothing(self):
        def wrong_sha(t):
            t["groups"]["f0b"]["members"][4]["sha256"] = "3" * 64

        def wrong_md5(t):
            t["groups"]["f0b"]["source"]["md5"] = "0" * 32

        def missing(t):
            t["groups"]["f0b"]["members"][0]["member"] += "x"
        for plant, text in ((wrong_sha, b"hashes to"), (wrong_md5, b"the stream is"), (missing, b"not in the tar")):
            t = self.table()
            plant(t)
            self.assertEqual(self.b1(t).returncode, 0)
            r = self.b2()
            self.assertEqual(r.returncode, 2)
            self.assertIn(text, r.stderr)
            self.assertEqual([p for p in Path(self.top, "f0b").rglob("*.npz")], [])
            rmtree(self.top)

    def test_b2_takes_exactly_its_group(self):
        self.assertEqual(self.b1(self.table()).returncode, 0)
        r = self.b2("inputs,f0b,bank_detector")
        self.assertEqual(r.returncode, 2)
        self.assertIn(b"exactly f0b", r.stderr)


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="r56c-", dir=S.fts.private_tmp_base()))
        S.fts.fleet_checkout(self.d)
        os.chmod(self.d, 0o700)
        for rel in ("f0-20261213/stage/put_table_login.py", "f0-20261213/stage/stage_tape_f0.py", "f0-20261213/stage/tables/f0-stage-table.json",
                    "f0-20261213/gates/make_f0_tables.py", "f0-20261213/gates/f0_gates.py", "f0-rows56-20261222/make_rows56_tables.py", "f0-rows56-20261222/tables/rows56-groups.json",
                    "f0-rows56-20261222/tables/rows56-members.tsv", "f0-rows56-20261222/stage/make_refs_stage.py"):
            os.makedirs(os.path.dirname(f"{self.d}/{rel}"), exist_ok=True)
            shutil.copy(ENS / rel, f"{self.d}/{rel}")
        self.stage = self.d + "/f0-rows56-20261222/stage"
        self.log, self.lock, self.snap = self.d + "/ssh.log", self.d + "/window.lock", self.d + "/snap"
        Path(self.lock).write_text(f"token={TOKEN}\n")
        self.cert = self.make_cert("k", "+6h")
        self.fake("ssh", "#!/bin/bash\nhost=\"${@: -2:1}\"; cmd=\"${@: -1}\"\ns=$(shasum -a 256 | cut -d' ' -f1)\n"
                         f"echo \"$host|$cmd|$s\" >> {self.log}\n[ -n \"$DROPLOCK\" ] && rm -f \"$DROPLOCK\"\n"
                         "case \"$cmd\" in *\"$FAILON\"*) [ -n \"$FAILON\" ] && exit 7;; esac\nexit 0\n")
        self.fake("pmset", "#!/bin/sh\necho \"Now drawing from '${POWER:-AC Power}'\"\n")

    def tearDown(self):
        shutil.rmtree(self.d)

    def fake(self, name, body):
        Path(self.d, name).write_text(body)
        os.chmod(f"{self.d}/{name}", 0o755)

    def make_cert(self, name, until):
        k = f"{self.d}/{name}"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", k], check=True)
        subprocess.run(["ssh-keygen", "-q", "-s", k, "-I", "t", "-V", f"-5m:{until}", k + ".pub"], check=True)
        return k + "-cert.pub"

    def run_l(self, *extra, gosha=None, token=TOKEN, env=None, **over):
        kv = dict(SSH=self.d + "/ssh", PMSET=self.d + "/pmset", LOCK=self.lock, CERT=self.cert, KEY=self.d + "/k", OUTROOT=self.d + "/out",
                  CAFF="", SNAPROOT=self.snap)
        src = S.sub_bash((PKG / "stage/connect_refs56.sh").read_text(), **(kv | over))
        p = self.stage + "/connect_refs56.sh"
        Path(p).write_text(src)
        return subprocess.run(["/bin/bash", p, gosha or S.sha(src.encode()), token, *extra], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, env=dict(os.environ) | (env or {}))

    def calls(self):
        return [x.split("|") for x in Path(self.log).read_text().splitlines()] if os.path.exists(self.log) else []

    def test_two_steps_in_order_with_the_pinned_bytes(self):
        r = self.run_l()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        c = self.calls()
        self.assertEqual([(x[0], x[2]) for x in c], [("saul.nersc.gov", S.sha(G.b1().encode())), ("saul.nersc.gov", S.sha(G.b2().encode()))])
        self.assertTrue(c[0][1].startswith("exec timeout -k 10 300 env -i "))
        self.assertNotIn("env -i", c[1][1])
        self.assertTrue(c[1][1].endswith(f"--table {G.M.REFROOT}/{G.NAME}:{S.sha(G.table().encode())} --groups f0b --dest-top {G.M.REFROOT}"))
        self.assertEqual(os.listdir(self.snap), [])                  # the snapshots are gone
        out = next(Path(self.d, "out").iterdir())
        self.assertEqual([(out / f"{x}-rc.txt").read_text() for x in ("b1", "b2")], ["0\n", "0\n"])

    def test_check_only_connects_nothing(self):
        r = self.run_l("--check-only")
        self.assertEqual((r.returncode, self.calls()), (0, []), r.stdout + r.stderr)

    def test_gates(self):
        self.assertEqual(self.run_l(gosha="0" * 64).returncode, 3)
        self.assertEqual(self.run_l(token="NOT-A-TOKEN").returncode, 2)
        r = self.run_l(token="ACK-COV2D-OTHER")
        self.assertEqual((r.returncode, os.path.exists(self.d + "/out")), (3, False))
        self.assertIn("no held cov2d window", r.stdout)
        self.assertEqual(self.run_l(CERT=self.make_cert("k2", "+110m")).returncode, 4)
        S.fts.refuse_power(self.d, lambda: None)
        self.assertEqual(self.run_l(env={"POWER": "Battery Power"}).returncode, 3)
        self.assertEqual(self.calls(), [])

    def test_a_program_that_is_not_the_pinned_one_is_not_sent(self):
        gen = Path(self.stage, "make_refs_stage.py")
        good = gen.read_text()
        for old, new, text in (("SHA_REQUIRED = set()", "SHA_REQUIRED = {None}", "step b2's program is"),
                               ("0o750)\\n", "0o755)\\n", "step b1's program is"),
                               ("    if a.check:", "    if a.chekc:", None),
                               ("def b1():", "def b1():\n    raise Refused('x')\ndef b1x():", "cannot write step b1's program")):
            self.assertIn(old, good)
            gen.write_text(good.replace(old, new, 1))
            r = self.run_l("--check-only")
            self.assertEqual(r.returncode, 3 if text else 0, r.stdout)
            self.assertIn(text or "gates passed", r.stdout)
        self.assertEqual(self.calls(), [])

    def test_a_failed_b1_stops_b2(self):
        r = self.run_l(env={"FAILON": "env -i"})
        self.assertEqual((r.returncode, len(self.calls())), (7, 1))

    def test_window_released_between_the_steps(self):
        r = self.run_l(env={"DROPLOCK": self.lock})
        self.assertEqual((r.returncode, len(self.calls())), (3, 1))
        self.assertIn("window not held", r.stdout)


if __name__ == "__main__":
    unittest.main()
