"""The connect template's code-list gate, run from the template's own text (fast, so the mutant runner can target it).

Before the login node runs `sha256sum` over the binding files and the code list in the deploy clone, the laptop:
- refuses any code path that is not a literal file under ROOT/deploy, or that is related to a protected path
  (read b2-a1-r2, B1 PARTLY);
- refuses any path that sha256sum would read which is not a regular blob in M (cov2d's fence review of the read-2
  delta, 2026-12-09). sha256sum follows a symlink at any component, and git tracks symlinks.

Usage: test_connect_code_b2.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPEN = "  CODE=$(cd \"$R\" && python3 -I -B -c '"
END = 'print(" ".join(sorted(code)))'


def snippet():
    lines = (HERE / "eavail139_b2_connect.template.sh").read_text().splitlines()
    i = next(k for k, l in enumerate(lines) if l == OPEN) + 1
    j = next(k for k, l in enumerate(lines) if k > i and l.startswith(END + "'"))
    return "\n".join(lines[i:j] + [END])


def git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True).stdout.strip()


class CodeListGate(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.t = Path(td.name)
        self.repo = self.t / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        for rel, body in (("nd-unfolding/a.py", "a"), ("b/c.py", "c"), ("ok.py", "ok"), ("real/x.py", "x"),
                          ("bind/f.json", "{}"), ("ex.sh", "e"),
                          ("prot/p.py", "p"), ("semi;x.py", "s"), ("dol$x.py", "d"), ("back`x.py", "b"),
                          ("sp ace.py", "w"), ("quo'x.py", "q")):    # regular files in M whose names a shell would run
            (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / rel).write_text(body)
        os.chmod(self.repo / "ex.sh", 0o755)
        os.symlink("ok.py", self.repo / "l.py")                  # a leaf link
        os.symlink("real", self.repo / "d")                      # a directory link: d/x.py is real/x.py on disk
        os.symlink("/etc/hosts", self.repo / "abs.py")           # a link out of the clone
        git(self.repo, "add", "-A")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@t.invalid", "commit", "-qm", "fixture")
        self.m = git(self.repo, "rev-parse", "HEAD")
        self.pl = self.t / "pl.txt"
        self.pl.write_text("# list\n/r/deploy/prot/p.py\n/r/other/x.npz\n")
        self.code = snippet()

    def run_gate(self, keys, files="0000 bind/f.json"):
        c = self.t / "c.json"
        c.write_text(json.dumps({"code": {k: "0" * 64 for k in keys}}))
        p = subprocess.run([sys.executable, "-I", "-B", "-c", self.code, "/r", str(self.pl), str(self.repo), self.m,
                            files, str(c)], capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    def test_the_code_list_is_literal_files_under_deploy_unrelated_to_protected(self):
        """read b2-a1-r2 (B1 PARTLY): the login sha256sum reads every code path, so the laptop refuses any that is not a
        literal file under ROOT/deploy or is related to a protected path"""
        rc, out = self.run_gate(["/r/deploy/nd-unfolding/a.py", "/r/deploy/b/c.py"])
        self.assertEqual((rc, out.strip()), (0, "/r/deploy/b/c.py /r/deploy/nd-unfolding/a.py"))
        for bad in ("/elsewhere/a.py", "/r/deploy/../other/x.npz", "/r/deploy/./a.py", "/r/deploy//a.py",
                    "/r/deploy/a b.py", "/r/deploy/a;b.py", "/r/deploy/*.py", "/r/deploy/prot/p.py", "/r/deploy/prot",
                    "/r/deployx/a.py"):
            rc, out = self.run_gate(["/r/deploy/ok.py", bad])
            self.assertNotEqual(rc, 0, bad)
            self.assertIn("not literal files under ROOT/deploy", out, bad)
        self.assertNotEqual(self.run_gate([])[0], 0)

    def test_every_path_the_login_sha256sum_reads_is_a_regular_blob_in_m(self):
        """cov2d (2026-12-09): a tracked symlink at a code or binding-file path, or a symlinked directory above it, would
        make the login sha256sum read wherever it points before any sha comparison; the laptop refuses it"""
        rc, out = self.run_gate(["/r/deploy/ok.py", "/r/deploy/ex.sh"])
        self.assertEqual((rc, out.strip()), (0, "/r/deploy/ex.sh /r/deploy/ok.py"))
        for bad in ("/r/deploy/l.py", "/r/deploy/d/x.py", "/r/deploy/abs.py", "/r/deploy/real", "/r/deploy/missing.py"):
            rc, out = self.run_gate(["/r/deploy/ok.py", bad])
            self.assertNotEqual(rc, 0, bad)
            self.assertIn("not regular files in M", out, bad)
            self.assertIn(repr(bad[len("/r/deploy/"):]), out, bad)

    def test_the_binding_files_are_held_to_the_same_rule(self):
        for bad in ("l.py", "d/x.py", "abs.py"):
            rc, out = self.run_gate(["/r/deploy/ok.py"], files=f"0000 bind/f.json\n1111 {bad}")
            self.assertNotEqual(rc, 0, bad)
            self.assertIn("not regular files in M", out, bad)
            self.assertIn(repr(bad), out, bad)

    def test_binding_paths_with_shell_characters_refuse(self):
        """cov2d (2026-12-09): binding paths are spliced unquoted into the remote sha256sum command, so each is held to
        the code paths' character rule; these names are regular files in M, so only that rule refuses them"""
        for bad in ("semi;x.py", "dol$x.py", "back`x.py", "sp ace.py", "quo'x.py", "./ok.py", "b//c.py"):
            rc, out = self.run_gate(["/r/deploy/ok.py"], files=f"0000 bind/f.json\n1111 {bad}")
            self.assertNotEqual(rc, 0, bad)
            self.assertIn("hold a shell or glob character", out, bad)

    def test_the_rule_reads_m_not_the_working_tree(self):
        """a link added to the checkout after M (uncommitted) is not in M, and a file replaced by a link after M stays
        a blob in M: the remote clone is at M, so M is what the login node reads"""
        os.unlink(self.repo / "ok.py")
        os.symlink("/etc/hosts", self.repo / "ok.py")
        rc, out = self.run_gate(["/r/deploy/ok.py"])
        self.assertEqual(rc, 0, out)
        os.symlink("ok.py", self.repo / "new.py")
        rc, out = self.run_gate(["/r/deploy/new.py"])
        self.assertNotEqual(rc, 0, out)
        self.assertIn("not regular files in M", out)


LL_OPEN = "  # >>> log-line receipt"
LL_END = "  # <<< log-line receipt"


def log_line_block():
    lines = (HERE / "eavail139_b2_connect.template.sh").read_text().splitlines()
    i, = [k for k, l in enumerate(lines) if l.startswith(LL_OPEN)]    # exactly one of each marker
    j, = [k for k, l in enumerate(lines) if l == LL_END]
    return "\n".join(lines[i:j + 1])


class LogLineReceipt(unittest.TestCase):
    """cov2d's release (2026-12-10) registers a job only from ONE committed line naming its id and name. The submit
    writes OUT/eav139-log-line.txt right after the log append: the log's path, the exact command, and the one line the
    command copied from the log (byte-equal to it); anything but exactly one whole-line match refuses (rc 7)."""

    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.t = Path(td.name)
        self.out = self.t / "OUT"
        self.out.mkdir()
        self.log = self.t / "EAV139_LOG"

    def run_block(self, log_text):
        self.log.write_text(log_text)
        script = ('refuse() { echo "REFUSED: $2"; exit "$1"; }\n'
                  'jid=12345 LIMIT_S=7200 NAME=eav139_b2pil LOG="$1" OUT="$2"\n' + log_line_block() + '\necho DONE\n')
        p = subprocess.run(["bash", "-c", script, "x", str(self.log), str(self.out)], capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    def test_the_receipt_holds_the_logs_one_line_with_its_source_and_command(self):
        rc, out = self.run_block("62897721 1200 eav139_asc\n912345 7200 eav139_b2pil\n12345 7200 eav139_b2pil\n")
        self.assertEqual(rc, 0, out)
        self.assertTrue((self.out / "eav139-log-line.txt").is_file(), out)
        got = (self.out / "eav139-log-line.txt").read_text().splitlines()
        self.assertEqual(got, [f"source: {self.log}",
                               f"command: grep -x -F -- '12345 7200 eav139_b2pil' {self.log}",
                               "12345 7200 eav139_b2pil"])
        self.assertIn(got[2] + "\n", self.log.read_text().splitlines(keepends=True))

    def test_a_line_missing_from_the_log_or_there_twice_refuses(self):
        for text in ("12345 7200 eav139_b2pi\n", "12345 7200 eav139_b2pil\n12345 7200 eav139_b2pil\n", ""):
            rc, out = self.run_block(text)
            self.assertEqual(rc, 7, (text, out))
            self.assertNotIn("DONE", out, text)
            self.assertFalse((self.out / "eav139-log-line.txt").exists(), text)


class LogLineReplay(unittest.TestCase):
    """read b2-a2-r1 (MINOR): the recorded command replays as printed, also for a log path with a space."""

    def test_the_recorded_command_replays_for_a_log_path_with_a_space(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        t = Path(td.name)
        (t / "OUT").mkdir()
        log = t / "EAV 139 LOG"
        log.write_text("912345 7200 eav139_b2pil\n12345 7200 eav139_b2pil\n")
        script = ('refuse() { echo "REFUSED: $2"; exit "$1"; }\n'
                  'jid=12345 LIMIT_S=7200 NAME=eav139_b2pil LOG="$1" OUT="$2"\n' + log_line_block() + '\necho DONE\n')
        p = subprocess.run(["bash", "-c", script, "x", str(log), str(t / "OUT")], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        rec = t / "OUT" / "eav139-log-line.txt"
        self.assertTrue(rec.is_file(), p.stdout)
        src, cmd, line = rec.read_text().splitlines()
        self.assertEqual((src, line), (f"source: {log}", "12345 7200 eav139_b2pil"))
        self.assertTrue(cmd.startswith("command: "), cmd)
        q = subprocess.run(["bash", "-c", cmd[len("command: "):]], capture_output=True, text=True)
        self.assertEqual((q.returncode, q.stdout), (0, line + "\n"), q.stderr)


if __name__ == "__main__":
    unittest.main()
