"""Tests of eav139_order3_stage.sh: the real script, run by ``bash -s`` from stdin as the connect runs it.

    python3 -I -B test_eav139_order3_stage.py

The script needs Linux tools: GNU tar, GNU coreutils stat and sha256sum, and O_NOATIME. The tests therefore run on the
hub VM (vm_campaign.sh), and they FAIL, never skip, on a host without those tools. Each case:
* builds a fake /pscratch/sd/j/josephrb under a temp dir, with fake originals, the two fallback dirs, and a tar
  "on HPSS";
* runs a copy of the script, in which three literal strings are replaced, each with a counted check: the pscratch
  prefix, the HPSS home and /usr/bin/python3;
* puts shims for ``hostname`` (login01) and ``hsi`` (get T : H copies the fake HPSS file; every call is logged) first
  on PATH.
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SRC = (HERE / "eav139_order3_stage.sh").read_text()
DATE_ROOT = "eav139-order3-20261214"
HTAR = "/home/j/josephrb/mnv-eav139-a9-hpss-20261206/eav139-a9-raw-20261206d.tar"
G = "MINERvA-OmniFold/3d-unfolding/genie"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def need_linux_tools():
    bad = []
    if shutil.which("tar") is None or b"GNU tar" not in subprocess.run(["tar", "--version"], capture_output=True).stdout:
        bad.append("GNU tar")
    if subprocess.run(["stat", "-c", "%s", "/"], capture_output=True).returncode != 0:
        bad.append("GNU stat")
    if shutil.which("sha256sum") is None:
        bad.append("sha256sum")
    if not hasattr(os, "O_NOATIME"):
        bad.append("O_NOATIME")
    return bad


class Case:
    """One fake world. members: {name: bytes}; refs: {name: bytes} (the 8 validation references)."""

    def __init__(self, tmp, n_members=4):
        self.t = Path(tmp)
        self.P = self.t / "ps"
        self.home = self.t / "hpss"
        self.bin = self.t / "bin"
        for d in (self.P, self.home, self.bin):
            d.mkdir()
        self.members = {f"{G}/f{i}.root": f"member {i}\n".encode() for i in range(n_members)}
        self.members["s5p-20260926/gen5d_fluxfix/phi_t.npz"] = b"phi\n"
        self.extra = {f"{G}/unneeded.txt": b"not extracted\n"}
        self.refs = {f"r{i}_xsec3d.root": f"ref {i}\n".encode() for i in range(8)}
        self.fallback_dirs = [self.P / "s5p-parallel-reproduction/staging-a/analysis/3d-unfolding/genie",
                              self.P / "s5p-parallel-reproduction/staging-b/analysis/3d-unfolding/genie"]
        for d in [self.P / G, *self.fallback_dirs]:
            d.mkdir(parents=True)
        for n, b in self.refs.items():
            (self.P / G / n).write_bytes(b)
        self.root = self.P / DATE_ROOT
        self.tar_entries = None
        self.make_tar()

    def make_tar(self, entries=None):
        """entries: a list of (name, bytes or None for a symlink to '/etc/passwd')."""
        entries = entries if entries is not None else list({**self.members, **self.extra}.items())
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w", format=tarfile.GNU_FORMAT) as tf:
            for name, data in entries:
                ti = tarfile.TarInfo(name)
                if data is None:
                    ti.type, ti.linkname = tarfile.SYMTYPE, "/etc/passwd"
                    tf.addfile(ti)
                else:
                    ti.size = len(data)
                    tf.addfile(ti, io.BytesIO(data))
        hp = self.home / HTAR.lstrip("/")
        hp.parent.mkdir(parents=True, exist_ok=True)
        hp.write_bytes(buf.getvalue())
        self.tar_sha = sha(buf.getvalue())

    def lists(self, members=None, sums=None):
        members = sorted(self.members) if members is None else members
        mem = "".join(m + "\n" for m in members)
        sm = "".join(sorted(f"{sha(self.members[m])}  staged/{m}\n" for m in self.members)) if sums is None else sums
        rows = []
        for n, b in sorted(self.refs.items()):
            srcs = [str(self.P / G / n)] + [str(d / n) for d in self.fallback_dirs]
            rows.append("\t".join([sha(b), f"staged/{G}/{n}", *srcs]))
        scr = "".join(r + "\n" for r in sorted(rows))
        return mem, sm, scr

    def script(self):
        s = SRC
        for old, new in (("/pscratch/sd/j/josephrb", str(self.P)), ("/usr/bin/python3", sys.executable)):
            assert s.count(old) >= 1, old
            s = s.replace(old, new)
        assert s.count("/home/j/josephrb/") == 1
        s = s.replace("^/home/j/josephrb/", "^/home/j/josephrb/")      # the HPSS regex stays; the shim maps it
        return s

    def shims(self, host="login01"):
        (self.bin / "hostname").write_text(f"#!/bin/bash\necho {host}\n")
        (self.bin / "hsi").write_text(
            "#!/bin/bash\n"
            f"echo \"$*\" >> {self.t}/hsi-calls.log\n"
            "[ \"$1\" = -q ] && shift\n"
            "set -- $1\n"
            "[ \"$1\" = get ] && [ \"$3\" = : ] || exit 64\n"
            f"cp -- \"{self.home}$4\" \"$2\"\n")
        # GNU tar behind a recorder: every call's argv and its stdin (Linux /proc), then the real tar
        real = shutil.which("tar", path="/usr/bin:/bin")
        (self.bin / "tar").write_text(
            "#!/bin/bash\n"
            f"echo \"$(readlink /proc/$$/fd/0) $*\" >> {self.t}/tar-calls.log\n"
            f"exec {real} \"$@\"\n")
        (self.bin / "hsi").write_text((self.bin / "hsi").read_text().replace(
            "#!/bin/bash\n", f"#!/bin/bash\necho \"$(readlink /proc/$$/fd/0)\" >> {self.t}/hsi-stdin.log\n", 1))
        for f in ("hostname", "hsi", "tar"):
            os.chmod(self.bin / f, 0o755)

    def run(self, members=None, sums=None, tar_sha=None, host="login01", pre=None, scr=None, env_extra=None):
        self.shims(host)
        mem, sm, sc = self.lists(members, sums)
        sc = sc if scr is None else scr
        if not self.root.exists():
            self.root.mkdir()
            (self.root / "stage-in").mkdir()
        i = self.root / "stage-in"
        for n, b in (("members.txt", mem), ("sums.sha256", sm), ("scratch.tsv", sc)):
            (i / n).write_text(b)
        if pre:
            pre(self)
        args = [str(self.root), sha(mem.encode()), sha(sm.encode()), sha(sc.encode()), tar_sha or self.tar_sha, HTAR]
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": str(self.t), "LC_ALL": "C", **(env_extra or {})}
        p = subprocess.run(["bash", "-s", "--", *args], input=self.script().encode(), capture_output=True, env=env,
                           timeout=120)
        self.out = p.stdout.decode() + p.stderr.decode()
        return p.returncode

    def hsi_called(self):
        return (self.t / "hsi-calls.log").exists()

    def staged(self):
        d = self.root / "staged"
        return sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file()) if d.exists() else []


class Stage(unittest.TestCase):
    def setUp(self):
        missing = need_linux_tools()
        self.assertEqual(missing, [], "these tests need the VM's Linux tools; run them through vm_campaign.sh")
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"))
        self.c = Case(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def stopped(self, rc, text):
        self.assertEqual(rc, 9, self.c.out)
        self.assertIn("[STOP] ", self.c.out)
        self.assertIn(text, self.c.out)
        self.assertFalse((self.c.root / "STAGE-PASS.txt").exists())
        self.assertNotIn("STAGE PASS", self.c.out.replace("[STOP]", ""))

    def test_pass(self):
        rc = self.c.run()
        self.assertEqual(rc, 0, self.c.out)
        self.assertEqual((self.c.root / "STAGE-PASS.txt").read_text(), "STAGE PASS\n")
        want = sorted([*self.c.members, *(f"{G}/{n}" for n in self.c.refs)])
        self.assertEqual(self.c.staged(), want)                     # the extra member is NOT extracted
        for m, b in self.c.members.items():
            self.assertEqual((self.c.root / "staged" / m).read_bytes(), b)
        self.assertFalse((self.c.root / "stage/a9.tar").exists())  # the fetched tar is removed
        refs = json.loads((self.c.root / "stage/refs.json").read_text())
        self.assertEqual({r["copied_from"] for r in refs["refs"]}, {str(self.c.P / G / n) for n in self.c.refs})
        self.assertIn("RETENTION GAP", self.c.out)
        for r in refs["refs"]:
            self.assertIsInstance(r["tried"][0]["atime_age_days"], float)

    def test_originals_keep_their_atime(self):
        p = self.c.P / G / "r0_xsec3d.root"
        os.utime(p, (1_700_000_000, 1_700_000_000))
        self.assertEqual(self.c.run(), 0, self.c.out)
        self.assertEqual(int(os.stat(p).st_atime), 1_700_000_000)

    def test_a_missing_original_uses_a_fallback_with_the_digest(self):
        os.unlink(self.c.P / G / "r3_xsec3d.root")
        (self.c.fallback_dirs[0] / "r3_xsec3d.root").write_bytes(b"wrong bytes\n")
        (self.c.fallback_dirs[1] / "r3_xsec3d.root").write_bytes(self.c.refs["r3_xsec3d.root"])
        self.assertEqual(self.c.run(), 0, self.c.out)
        refs = {r["at"].rsplit("/", 1)[1]: r for r in json.loads((self.c.root / "stage/refs.json").read_text())["refs"]}
        r = refs["r3_xsec3d.root"]
        self.assertEqual([t["result"] for t in r["tried"]], ["missing", "digest differs", "copied"])
        self.assertEqual(r["copied_from"], str(self.c.fallback_dirs[1] / "r3_xsec3d.root"))

    def test_a_symlinked_source_is_refused(self):
        p = self.c.P / G / "r1_xsec3d.root"
        os.unlink(p)
        os.symlink("/etc/hostname", p)
        (self.c.fallback_dirs[0] / "r1_xsec3d.root").write_bytes(self.c.refs["r1_xsec3d.root"])
        self.assertEqual(self.c.run(), 0, self.c.out)
        r = [x for x in json.loads((self.c.root / "stage/refs.json").read_text())["refs"] if x["at"].endswith("r1_xsec3d.root")][0]
        self.assertTrue(r["tried"][0]["result"].startswith("refused"))

    def test_a_source_under_a_symlinked_dir_is_refused(self):
        # O_NOFOLLOW and lstat see only the LAST component: a symlinked parent is caught by the realpath rule alone
        # (mutant r1 REFS_LINK_OFF survived the final-component test above)
        c = self.c
        os.symlink(c.P / G, c.P / "lnk")
        n = "r1_xsec3d.root"
        (c.fallback_dirs[0] / n).write_bytes(c.refs[n])
        _, _, scr = c.lists()
        scr = scr.replace(f"\t{c.P / G / n}\t", f"\t{c.P / 'lnk' / n}\t", 1)
        self.assertIn(str(c.P / "lnk" / n), scr)
        self.assertEqual(c.run(scr=scr), 0, c.out)
        r = [x for x in json.loads((c.root / "stage/refs.json").read_text())["refs"] if x["at"].endswith(n)][0]
        self.assertTrue(r["tried"][0]["result"].startswith("refused: not a canonical"), r)
        self.assertEqual(r["copied_from"], str(c.fallback_dirs[0] / n))

    def test_a_source_whose_lstat_fails_falls_back(self):
        # read 2: an lstat error other than ENOENT (here EACCES: a parent without search permission) is recorded and the
        # next source tried, never a crash
        c = self.c
        self.assertNotEqual(os.geteuid(), 0, "root ignores the mode; run as the VM's agent user")
        n = "r2_xsec3d.root"
        (c.P / "locked").mkdir()
        (c.P / "locked" / n).write_bytes(c.refs[n])
        (c.fallback_dirs[0] / n).write_bytes(c.refs[n])
        _, _, scr = c.lists()
        scr = scr.replace(f"\t{c.P / G / n}\t", f"\t{c.P / 'locked' / n}\t", 1)
        self.assertIn(str(c.P / "locked" / n), scr)
        (c.P / "locked").chmod(0o600)
        try:
            self.assertEqual(c.run(scr=scr), 0, c.out)
        finally:
            (c.P / "locked").chmod(0o700)
        r = [x for x in json.loads((c.root / "stage/refs.json").read_text())["refs"] if x["at"].endswith(n)][0]
        self.assertTrue(r["tried"][0]["result"].startswith("refused: lstat PermissionError"), r)
        self.assertEqual(r["copied_from"], str(c.fallback_dirs[0] / n))

    def test_a_reference_with_no_good_copy_stops_before_hpss(self):
        (self.c.P / G / "r5_xsec3d.root").write_bytes(b"changed\n")
        self.stopped(self.c.run(), "the validation references")
        self.assertFalse(self.c.hsi_called())

    def test_a_wrong_tar_digest_stops_before_extracting(self):
        self.stopped(self.c.run(tar_sha="0" * 64), "the fetched tar is")
        self.assertEqual([s for s in self.c.staged() if not s.endswith("_xsec3d.root")], [])
        self.assertFalse((self.c.root / "stage/a9.tar").exists())

    def test_a_link_member_anywhere_stops(self):
        self.c.make_tar(list(self.c.members.items()) + [(f"{G}/evil", None)])
        self.stopped(self.c.run(), "the member check")
        self.assertEqual([s for s in self.c.staged() if not s.endswith("_xsec3d.root")], [])

    def test_a_dotdot_member_stops(self):
        self.c.make_tar(list(self.c.members.items()) + [("MINERvA-OmniFold/../../escape.txt", b"x")])
        self.stopped(self.c.run(), "the member check")
        self.assertFalse((self.c.t / "escape.txt").exists())

    def test_an_absolute_member_stops(self):
        self.c.make_tar(list(self.c.members.items()) + [("/abs.txt", b"x")])
        self.stopped(self.c.run(), "the member check")

    def test_a_named_member_absent_from_the_archive_stops(self):
        m = dict(self.c.members)
        m.pop(sorted(m)[0])
        self.c.make_tar(list(m.items()))
        self.stopped(self.c.run(), "the member check")

    def test_a_member_off_its_digest_stops(self):
        bad = {**self.c.members, sorted(self.c.members)[1]: b"tampered\n"}
        self.c.make_tar(list(bad.items()))
        self.stopped(self.c.run(), "digest differs")

    def test_a_list_off_its_sha_stops(self):
        def tamper(c):
            with open(c.root / "stage-in/members.txt", "a") as f:
                f.write("extra\n")
        self.stopped(self.c.run(pre=tamper), "members.txt is")
        self.assertFalse(self.c.hsi_called())

    def test_a_dotdot_list_entry_stops(self):
        # read 1 (codex #19): the two lists AGREE on the ".." entry, so only the plain-path check can refuse it
        c = self.c
        mem = sorted([*c.members, f"{G}/../x.root"])
        sums = "".join(sorted([f"{sha(c.members[m])}  staged/{m}\n" for m in c.members]
                              + [f"{sha(b'x')}  staged/{G}/../x.root\n"]))
        self.stopped(c.run(members=mem, sums=sums), "not plain")
        self.assertFalse(c.hsi_called())

    def test_an_existing_staged_dir_stops(self):
        self.stopped(self.c.run(pre=lambda c: (c.root / "staged").mkdir()), "staged exists")

    def test_not_a_login_node_stops(self):
        self.stopped(self.c.run(host="dtn01"), "is not a login node")

    def test_a_root_outside_the_pattern_stops(self):
        c = self.c
        c.shims()
        p = subprocess.run(["bash", "-s", "--", str(c.P / "elsewhere"), *["0" * 64] * 4, HTAR],
                           input=c.script().encode(), capture_output=True, env={"PATH": f"{c.bin}:/usr/bin:/bin"})
        self.assertEqual(p.returncode, 9)
        self.assertIn(b"bad job root", p.stdout)

    def test_tar_options_from_the_environment_are_cleared(self):
        # read 1: TAR_OPTIONS would change what tar extracts; the script unsets it (and PYTHONPATH etc.) first
        rc = self.c.run(env_extra={"TAR_OPTIONS": "--exclude=*", "PYTHONPATH": str(self.c.t / "nowhere")})
        self.assertEqual(rc, 0, self.c.out)
        self.assertEqual(len(self.c.staged()), len(self.c.members) + 8)

    def test_a_tar_that_is_not_gnu_tar_stops(self):
        def bsd(c):
            (c.bin / "tar").write_text("#!/bin/bash\necho 'bsdtar 3.5.3 - libarchive 3.5.3'\n")
            os.chmod(c.bin / "tar", 0o755)
        self.stopped(self.c.run(pre=bsd), "tar is not GNU tar")
        self.assertFalse(self.c.hsi_called())

    def test_hsi_and_tar_never_read_the_script_from_stdin(self):
        # read 1 (codex #19): measured, not grepped: the script arrives on stdin, so every hsi and tar call must have
        # /dev/null as its stdin (else it could eat the script); the recorders log each call's fd 0
        self.assertEqual(self.c.run(), 0, self.c.out)
        hs = (self.c.t / "hsi-stdin.log").read_text().splitlines()
        ts = (self.c.t / "tar-calls.log").read_text().splitlines()
        self.assertGreaterEqual(len(hs), 1)
        self.assertEqual(len(ts), 2, ts)                          # --version and the extraction (the scan is tarfile)
        self.assertEqual(sum(" -xf " in l for l in ts), 1, ts)
        for l in hs + ts:
            self.assertEqual(l.split()[0], "/dev/null", l)

def exact_snippet():
    """the C-EXACT step's python, cut from the script by its own heredoc lines (counted)"""
    head = '"$PY" -I -B - "$ROOT" "$I/sums.sha256" "$I/scratch.tsv" "$NMEM" <<\'PY\''
    lines = SRC.split("\n")
    i = [k for k, l in enumerate(lines) if l.startswith(head)]
    assert len(i) == 1, i
    j = lines.index("PY", i[0] + 1)
    return "\n".join(lines[i[0] + 1:j]) + "\n"


class Exact(unittest.TestCase):
    """C-EXACT (read 1): staged/ is exactly the members and the 8 references, regular, single-link, at their digests."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"))
        self.t = Path(self.tmp.name)
        self.root = self.t / "root"
        self.files = {f"staged/m/f{i}": f"m{i}\n".encode() for i in range(3)}
        self.refs = {f"staged/r/r{i}": f"r{i}\n".encode() for i in range(8)}
        for n, b in {**self.files, **self.refs}.items():
            (self.root / n).parent.mkdir(parents=True, exist_ok=True)
            (self.root / n).write_bytes(b)
        (self.t / "sums").write_text("".join(f"{sha(b)}  {n}\n" for n, b in self.files.items()))
        (self.t / "scr").write_text("".join(f"{sha(b)}\t{n}\t/src/{n}\n" for n, b in self.refs.items()))

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, nmem=3):
        p = subprocess.run([sys.executable, "-I", "-B", "-", str(self.root), str(self.t / "sums"), str(self.t / "scr"),
                            str(nmem)], input=exact_snippet().encode(), capture_output=True)
        return p.returncode, (p.stdout + p.stderr).decode()

    def test_exact_tree_passes(self):
        rc, out = self.check()
        self.assertEqual(rc, 0, out)
        self.assertIn("exactly 11 files (3 members + 8 references)", out)

    def test_each_departure_refuses(self):
        def extra(r):
            (r / "staged/m/unlisted").write_bytes(b"x")

        def missing(r):
            (r / "staged/r/r3").unlink()

        def hardlink(r):
            os.link(r / "staged/m/f0", r / "staged-f0-link")

        def symlink(r):
            (r / "staged/m/f1").unlink()
            (r / "staged/m/f1").symlink_to(r / "staged/m/f2")

        def digest(r):
            (r / "staged/r/r5").write_bytes(b"other\n")

        def fifo(r):
            os.mkfifo(r / "staged/m/pipe")
        for f, why in ((extra, "extra: "), (missing, "missing: "), (hardlink, "single-link"), (symlink, "single-link"),
                       (digest, "digest differs"), (fifo, "single-link")):
            with self.subTest(f.__name__):
                self.tearDown(); self.setUp()
                f(self.root)
                rc, out = self.check()
                self.assertNotEqual(rc, 0, f.__name__)
                self.assertIn(why, out, f.__name__)

    def test_a_symlinked_staged_top_refuses(self):
        # read 2: os.walk follows a symlinked top; the top itself must be a directory, by lstat
        os.rename(self.root / "staged", self.t / "real")
        os.symlink(self.t / "real", self.root / "staged")
        rc, out = self.check()
        self.assertNotEqual(rc, 0, out)
        self.assertIn("staged/ is not a directory", out)

    def test_an_unreadable_directory_refuses_by_its_error(self):
        # read 2: os.walk drops an unreadable directory silently unless onerror raises
        self.assertNotEqual(os.geteuid(), 0, "root ignores the mode; run as the VM's agent user")
        (self.root / "staged/m").chmod(0)
        try:
            rc, out = self.check()
        finally:
            (self.root / "staged/m").chmod(0o700)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("PermissionError", out)

    def test_the_coreutils_member_check_alone(self):
        # r3: the coreutils check now runs after C-EXACT, which catches a changed member first; its own lines, cut
        # from the script verbatim, are run here on their own so the second tool stays tested
        self.assertEqual(need_linux_tools(), [], "these tests need the VM's Linux tools; run them through vm_campaign.sh")
        lines = SRC.split("\n")
        i = [k for k, l in enumerate(lines) if l.startswith('( cd "$ROOT" && sha256sum ')]
        self.assertEqual(len(i), 1)
        j = next(k for k in range(i[0], len(lines)) if lines[k].startswith('[ "$nok" -eq "$NMEM" ] || bail'))
        code = 'bail() { echo "[STOP] $*"; exit 9; }\n' + "\n".join(lines[i[0]:j + 1]) + "\necho SUMS-OK\n"
        (self.t / "sums.sha256").write_text((self.t / "sums").read_text())
        (self.root / "stage").mkdir()
        env = {"PATH": os.environ["PATH"], "ROOT": str(self.root), "I": str(self.t), "NMEM": "3"}
        p = subprocess.run(["bash", "-c", code], capture_output=True, text=True, env=env)
        self.assertEqual((p.returncode, p.stdout.strip()), (0, "SUMS-OK"), p.stdout + p.stderr)
        (self.root / "staged/m/f1").write_bytes(b"tampered\n")
        p = subprocess.run(["bash", "-c", code], capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 9, p.stdout + p.stderr)
        self.assertIn("[STOP] a staged member differs", p.stdout)

    def test_the_count_is_the_member_count_plus_8(self):
        rc, out = self.check(nmem=4)
        self.assertNotEqual(rc, 0)
        self.assertIn("not 4 members + 8 references", out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
