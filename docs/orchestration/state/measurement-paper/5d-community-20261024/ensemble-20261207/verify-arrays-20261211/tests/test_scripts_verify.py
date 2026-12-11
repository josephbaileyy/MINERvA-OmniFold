#!/usr/bin/env python3
"""Script-gate tests for the class verification's shell code (verify-arrays-20261211), eav139 for ibu-chi.

Each test runs the REAL function text, cut from the shipped login_verify.sh or fetch_verify.sh by brace balance,
under bash with stubs for what only Perlmutter has (scontrol, sbatch, the job python as this interpreter). GNU stat
(the fetch's plain() and the login's wbits() call `stat -c`) is a shim on PATH: lstat semantics, %F %h %s %a, and
GNU's "stat: cannot statx '<path>': <strerror>" message with exit 1, so plain()'s ENOENT rule meets the real wording.

Covered: jobcheck's parse (ibu-chi's fixture cases, 2026-12-11), the PW-root relock on every way out (TERM and a
failed chmod), the sbatch reply's name-cancel rule, and plain()'s 0/1/2/3 codes.
Not covered here: the whole fetch (find -printf is GNU-only) and the connect (ssh); see the README.
"""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
LOGIN = (PKG / "login_verify.sh").read_text()
FETCH = (PKG / "fetch_verify.sh").read_text()
BASH = shutil.which("bash", path="/bin:/usr/bin") or "/bin/bash"

STAT_SHIM = r'''import os, stat, sys
NAMES = [(stat.S_ISREG, None), (stat.S_ISDIR, "directory"), (stat.S_ISLNK, "symbolic link"), (stat.S_ISFIFO, "fifo"),
         (stat.S_ISSOCK, "socket"), (stat.S_ISCHR, "character special file"), (stat.S_ISBLK, "block special file")]
a = sys.argv[1:]
if a[:1] != ["-c"] or len(a) < 3:
    sys.exit("stat shim: only `stat -c FMT [--] PATH...`")
fmt, paths = a[1], a[2:]
if paths[:1] == ["--"]:
    paths = paths[1:]
rc = 0
for p in paths:
    try:
        st = os.lstat(p)
    except OSError as e:
        print(f"stat: cannot statx '{p}': {e.strerror}", file=sys.stderr)
        rc = 1
        continue
    kind = next(n for f, n in NAMES if f(st.st_mode))
    if kind is None:
        kind = "regular empty file" if st.st_size == 0 else "regular file"
    out = fmt.replace("%F", kind).replace("%h", str(st.st_nlink)).replace("%s", str(st.st_size))
    out = out.replace("%a", format(stat.S_IMODE(st.st_mode), "o"))
    print(out)
sys.exit(rc)
'''


def func(text: str, name: str) -> str:
    """The text of `name() {` ... its closing brace, by brace balance (the cut must end with a brace line)."""
    lines = text.split("\n")
    (start,) = [i for i, l in enumerate(lines) if l.startswith(f"{name}() {{")]
    depth = 0
    for i in range(start, len(lines)):
        depth += lines[i].count("{") - lines[i].count("}")
        if depth == 0:
            body = "\n".join(lines[start:i + 1])
            assert body.rstrip().endswith("}"), body[-80:]
            return body + "\n"
    raise AssertionError(f"{name}: no closing brace")


def line(text: str, prefix: str) -> str:
    (l,) = [l for l in text.split("\n") if l.startswith(prefix)]
    return l + "\n"


class Shell(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.t = Path(self.td.name).resolve()
        self.bin = self.t / "bin"
        self.bin.mkdir()
        shim = self.bin / "stat"
        shim.write_text(f"#!{sys.executable} -I\n" + STAT_SHIM)
        shim.chmod(0o755)
        self.addCleanup(self.cleanup)

    def cleanup(self):
        for root, dirs, _ in os.walk(self.t):          # a test may leave a 000 or a write-locked directory
            for d in dirs:
                p = os.path.join(root, d)
                if not os.path.islink(p):
                    os.chmod(p, 0o700)
        os.chmod(self.t, 0o700)
        self.td.cleanup()

    def bash(self, script: str, env=None, timeout=60):
        e = {"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": str(self.t), "LC_ALL": "C"}
        e.update(env or {})
        p = subprocess.run([BASH, "-c", script], capture_output=True, text=True, env=e, timeout=timeout)
        return p.returncode, p.stdout, p.stderr


# ------------------------------------------------------------------------------------------------------------ jobcheck
GOOD = """JobId=123 JobName=ensvrfy_x
   UserId=josephrb(1) GroupId=josephrb(1) MCS_label=N/A
   Priority=0 Nice=0 Account=m3246_g QOS=gpu_debug
   JobState=PENDING Reason=JobHeldUser Dependency=(null)
   Requeue=0 Restarts=0 BatchFlag=1 Reboot=0 ExitCode=0:0
   RunTime=00:00:00 TimeLimit=00:30:00 TimeMin=N/A
   NumNodes=1-1 NumCPUs=1 NumTasks=1 CPUs/Task=1 ReqB:S:C:T=0:0:*:*
   ReqTRES=cpu=1,mem=1G,node=1,billing=1,gres/gpu=4
   TresPerNode=gres/gpu:4
   CpusPerTres=gres/gpu:32
   NtasksPerTRES:0
   Command=/p/VDIR/job/sbatch_verify.sh
   WorkDir=/p/VDIR
   StdErr=/p/VDIR/job-123.out
   StdIn=/dev/null
   StdOut=/p/VDIR/job-123.out
"""


class JobCheck(Shell):
    """login_verify.sh's jobcheck (reads 3-7): one record, parsed; free text can never supply a checked field."""

    def check(self, record: str):
        fix = self.t / "record.txt"
        fix.write_text(record)
        script = (f'PYL={sys.executable!r}\nFIX={str(fix)!r}\n'
                  'stop() { echo "STOP $*"; exit 2; }\nscontrol() { [ "$1 $2" = "show job" ] || exit 9; cat "$FIX"; }\n'
                  + func(LOGIN, "jobcheck") + 'jobcheck 123 debug 00:30:00 ensvrfy_x && echo JOBCHECK-OK\n')
        return self.bash(script)

    def assertPasses(self, record):
        rc, so, se = self.check(record)
        self.assertEqual(rc, 0, so + se)
        self.assertIn("JOBCHECK-OK", so)
        self.assertIn("record parsed: JobId=123 TresPerNode=gres/gpu:4 JobState=PENDING", so)

    def assertStops(self, record, why=None):
        rc, so, se = self.check(record)
        self.assertEqual(rc, 2, so + se)
        self.assertNotIn("JOBCHECK-OK", so)
        self.assertIn("STOP job 123", so)
        if why:
            self.assertIn(why, so + se)

    def test_the_good_held_record_passes(self):
        self.assertPasses(GOOD)
        self.assertPasses(GOOD.replace("Reason=JobHeldUser", "Reason=JobHeld").replace("QOS=gpu_debug", "QOS=debug")
                          .replace("NumNodes=1-1", "NumNodes=1"))

    def test_a_comment_type_field_anywhere_stops(self):
        for f in ("Comment", "AdminComment", "SystemComment", "Extra", "Container", "ContainerID"):
            with self.subTest(field=f):
                self.assertStops(GOOD.replace("   Requeue=0", f"   {f}=x Requeue=0"), f"field {f}")

    def test_a_missing_or_duplicated_tres_per_node_stops(self):
        self.assertStops(GOOD.replace("   TresPerNode=gres/gpu:4\n", ""), "TresPerNode occurs 0 times")
        self.assertStops(GOOD.replace("   TresPerNode=gres/gpu:4\n", "   TresPerNode=gres/gpu:4 TresPerNode=gres/gpu:4\n"),
                         "TresPerNode occurs 2 times")

    def test_the_token_in_a_whole_line_field_never_supplies_it(self):
        """ibu-chi's cases: a gpu:2 request whose free text carries the expected token"""
        two = GOOD.replace("   TresPerNode=gres/gpu:4\n", "   TresPerNode=gres/gpu:2\n")
        no = GOOD.replace("   TresPerNode=gres/gpu:4\n", "")
        self.assertStops(two, "TresPerNode gres/gpu:2")
        self.assertStops(no.replace("WorkDir=/p/VDIR", "WorkDir=/p/VDIR TresPerNode=gres/gpu:4"), "WorkDir holds whitespace")
        self.assertStops(no.replace("WorkDir=/p/VDIR", "WorkDir=/p/x_TresPerNode=gres/gpu:4"), "TresPerNode occurs 0 times")
        self.assertStops(no.replace("StdIn=/dev/null", "StdIn=/dev/null TresPerNode=gres/gpu:4"), "StdIn holds whitespace")
        self.assertStops(two.replace("   Requeue=0", "   Comment=TresPerNode=gres/gpu:4 Requeue=0"), "field Comment")

    def test_submitline_free_text_never_supplies_a_checked_value(self):
        """SubmitLine may hold whitespace, so its text reaches the bash pre-checks' " Key=value " grep; only the parse
        decides (read 7): a two-node or a 60-minute job whose SubmitLine spells the wanted value still stops"""
        for old, new, spelled in (("NumNodes=1-1", "NumNodes=2", "NumNodes=1"),
                                  ("TimeLimit=00:30:00", "TimeLimit=01:00:00", "TimeLimit=00:30:00")):
            with self.subTest(new=new):
                rec = GOOD.replace(old, new).replace("   Command=", f"   SubmitLine=sbatch x {spelled} y\n   Command=")
                self.assertStops(rec, "QOS/TL/nodes")

    def test_a_repeated_whole_line_field_stops(self):
        self.assertStops(GOOD + "   StdIn=/dev/null\n", "more than once")

    def test_each_checked_value_is_compared_exactly(self):
        for old, new in (("JobId=123 ", "JobId=124 "), ("JobState=PENDING", "JobState=RUNNING"),
                         ("Reason=JobHeldUser", "Reason=None"), ("QOS=gpu_debug", "QOS=regular"),
                         ("TimeLimit=00:30:00", "TimeLimit=00:30:01"), ("NumNodes=1-1", "NumNodes=2"),
                         ("Account=m3246_g", "Account=m3246"), ("JobName=ensvrfy_x", "JobName=ensvrfy_y")):
            with self.subTest(new=new):
                self.assertStops(GOOD.replace(old, new))

    def test_an_array_or_two_records_stop(self):
        self.assertStops(GOOD.replace("   Requeue=0", "   ArrayJobId=123 ArrayTaskId=0 Requeue=0"), "array")
        self.assertStops(GOOD + GOOD, "records")


# -------------------------------------------------------------------------------------------------- relock and sbatch
class Relock(Shell):
    """login_verify.sh: a PW root reopened for the mkdir is relocked on every way out (reads 3, 4, 6)."""

    def run_out(self, how: str, chmod_stub: str = ""):
        pw = self.t / "pw"
        pw.mkdir(mode=0o755)
        script = (f'PW={str(pw)!r}\nRELOCK=1\nJOBS=(); NAMES=(); CANCELLED=; DONE=; CLOG=\n'
                  + line(LOGIN, "NAME_RE=") + func(LOGIN, "cancel_all") + func(LOGIN, "wbits")
                  + func(LOGIN, "relock_pending") + func(LOGIN, "stop") + chmod_stub
                  + line(LOGIN, "trap 'stop \"signal TERM\"' TERM") + how + "\necho NOT-STOPPED\n")
        rc, so, se = self.bash(script)
        return rc, so + se, stat.S_IMODE(os.stat(pw).st_mode)

    def test_term_relocks_the_root(self):
        rc, out, mode = self.run_out("kill -TERM $$; sleep 5")
        self.assertEqual(rc, 2, out)
        self.assertIn("PW root relocked", out)
        self.assertIn("STOP signal TERM", out)
        self.assertNotIn("NOT-STOPPED", out)
        self.assertEqual(mode & 0o222, 0, oct(mode))

    def test_a_stop_relocks_the_root(self):
        rc, out, mode = self.run_out('stop "planted"')
        self.assertEqual((rc, mode & 0o222), (2, 0), out)
        self.assertIn("PW root relocked", out)

    def test_a_chmod_that_leaves_a_write_bit_is_a_warning_not_a_relock(self):
        """the relock counts only when the mode itself has no write bit after the chmod (wbits, read 6)"""
        for stub in ("chmod() { return 0; }\n", "chmod() { return 1; }\n"):
            with self.subTest(stub=stub.strip()):
                rc, out, mode = self.run_out('stop "planted"', stub)
                self.assertEqual(rc, 2, out)
                self.assertIn("WARNING the PW root", out)
                self.assertNotIn("PW root relocked", out)
                self.assertTrue(mode & 0o222)
                shutil.rmtree(self.t / "pw")

    def test_wbits_reads_the_mode(self):
        p = self.t / "d"
        p.mkdir()
        for m, want in ((0o777, "146"), (0o755, "128"), (0o555, "0"), (0o222, "146"), (0o020, "16")):
            os.chmod(p, m)
            rc, so, se = self.bash(func(LOGIN, "wbits") + f'wbits {str(p)!r}')
            self.assertEqual((rc, so.strip()), (0, want), se)
        os.chmod(p, 0o700)
        rc, so, _ = self.bash(func(LOGIN, "wbits") + f'wbits {str(self.t / "absent")!r}')
        self.assertEqual(rc, 1)


class SbatchReply(Shell):
    """login_verify.sh: only a bare id continues; only ^[0-9]+;[A-Za-z0-9_-]+$ (a cluster-routed id) clears the name
    cancel; any other reply keeps it (reads 4-7)."""

    def reply(self, text: str):
        lines = LOGIN.split("\n")
        (a,) = [i for i, l in enumerate(lines) if l.startswith("vj=$(sbatch")]
        b = next(i for i in range(a, len(lines)) if lines[i] == "fi")
        fix = self.t / "reply.txt"
        fix.write_text(text)
        script = (f'FIX={str(fix)!r}\nJ=ensvrfy; TAG=x; TL=00:30:00; VDIR=/v; JOB=/v/job; SB=()\n'
                  + line(LOGIN, "NAME_RE=") + 'stop() { echo "STOP $* NAMES=[${NAMES[*]}]"; exit 2; }\n'
                  'sbatch() { cat "$FIX"; }\nNAMES=("${J}_$TAG")\n' + "\n".join(lines[a:b + 1])
                  + '\necho "CONTINUED vj=$vj NAMES=[${NAMES[*]}]"\n')
        rc, so, se = self.bash(script)
        return rc, so + se

    def test_a_bare_id_continues(self):
        rc, out = self.reply("123\n")
        self.assertEqual(rc, 0, out)
        self.assertIn("CONTINUED vj=123 NAMES=[ensvrfy_x]", out)

    def test_a_cluster_routed_id_clears_the_name_cancel(self):
        rc, out = self.reply("123;perlmutter\n")
        self.assertEqual(rc, 2, out)
        self.assertIn("cluster-routed", out)
        self.assertIn("NAMES=[]", out)

    def test_any_other_reply_keeps_the_name_cancel(self):
        for r in ("", "abc", "123;bad name", "123;", "123\n456", "123;perlmutter;x", " 123"):
            with self.subTest(reply=r):
                rc, out = self.reply(r)
                self.assertEqual(rc, 2, out)
                self.assertIn("NAMES=[ensvrfy_x]", out)
                self.assertNotIn("cluster-routed", out)


# ---------------------------------------------------------------------------------------------------- fetch's plain()
class Plain(Shell):
    """fetch_verify.sh's plain(): 0 plain, 1 not plain (a policy skip), 2 a lookup error, 3 absent (reads 3, 4)."""

    def setUp(self):
        super().setUp()
        self.v = self.t / "VDIR"
        (self.v / "out").mkdir(parents=True)
        (self.v / "deploy").mkdir()
        (self.v / "out" / "guard.json").write_text("{}")
        (self.v / "empty").write_text("")

    def code(self, path) -> int:
        rc, so, se = self.bash('VDIR=$V\n' + func(FETCH, "plain") + 'plain "$P"; echo "rc=$?"',
                               env={"V": str(self.v), "P": str(path)})          # the environment carries any byte
        self.assertEqual(rc, 0, so + se)
        return int(so.strip().rsplit("rc=", 1)[1])

    def test_plain_files(self):
        self.assertEqual(self.code(self.v / "out" / "guard.json"), 0)
        self.assertEqual(self.code(self.v / "empty"), 0)

    def test_absent_is_3(self):
        self.assertEqual(self.code(self.v / "out" / "class-verify.json"), 3)
        self.assertEqual(self.code(self.v / "nodir" / "x"), 3)

    def test_policy_skips_are_1(self):
        os.symlink(self.v / "out" / "guard.json", self.v / "ln")
        os.symlink(self.v / "out", self.v / "lndir")
        os.link(self.v / "empty", self.v / "hl")
        os.mkfifo(self.v / "fifo")
        (self.v / "deploy" / "f").write_text("x")
        cases = {"a symlink": self.v / "ln", "a symlinked directory": self.v / "lndir" / "guard.json",
                 "a hard link": self.v / "hl", "a directory": self.v / "out", "a fifo": self.v / "fifo",
                 "under deploy/": self.v / "deploy" / "f", "outside VDIR": self.t / "bin" / "stat",
                 "a .. component": f"{self.v}/out/../out/guard.json", "a newline": f"{self.v}/a\nb",
                 "a socket": self.v / "sock"}
        import socket
        s = socket.socket(socket.AF_UNIX)
        self.addCleanup(s.close)
        s.bind(str(self.v / "sock"))                  # nlink 1 and not a directory: only the type check skips it
        for what, p in cases.items():
            with self.subTest(what=what):
                self.assertEqual(self.code(p), 1)

    def test_a_lookup_error_is_2_not_absent(self):
        (self.v / "file").write_text("x")
        self.assertEqual(self.code(self.v / "file" / "x"), 2)                      # ENOTDIR
        d = self.v / "locked"
        d.mkdir()
        (d / "f").write_text("x")
        os.chmod(d, 0)
        self.assertEqual(self.code(d / "f"), 2)                                   # EACCES

    def test_a_name_holding_the_enoent_text_is_still_a_lookup_error(self):
        """read 4: only the message's END decides ENOENT; a component named like the message must not pass as 3"""
        d = self.v / "d: No such file or directory"
        d.mkdir()
        (d / "f").write_text("x")
        os.chmod(d, 0)
        self.assertEqual(self.code(d / "f"), 2)


if __name__ == "__main__":
    unittest.main()
