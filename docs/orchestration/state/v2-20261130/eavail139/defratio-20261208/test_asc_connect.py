#!/usr/bin/env python3
"""Harness for eav139_asc_connect.sh. No NERSC: every case runs the real connect from a private clone of HEAD whose
origin is a local bare repository, with a throwaway SSH CA cert as the NERSC cert and a stub `ssh` first on PATH that
answers each remote call from a scenario file (and computes the remote sha256s from what the connect uploaded). The
recorded showquota, iris, pmset and ioreg fixtures are binding 3's (binding3/test_connect_b3p.py and its receipts).

DISK: one shared bare clone per run; each case a --shared sparse clone of this directory, removed after the case.
"""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = "docs/orchestration/state/v2-20261130/eavail139/defratio-20261208"
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
ROOT = "/pscratch/sd/j/josephrb/eav139-asc-20261208"
NAME = "eav139_asc"
S1 = "/pscratch/sd/j/josephrb/measurement-paper/phase1/mp2/s1"
TEMPLATE = WT / "docs/orchestration/state/v2-20261130/eavail139/binding-u1/eavail139_u1_connect.template.sh"

_spec = importlib.util.spec_from_file_location("b3fx", WT / "docs/orchestration/state/v2-20261130/eavail139/binding3"
                                               / "test_connect_b3p.py")
b3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b3)        # its fixtures only; its setUpModule is not called

STUB = textwrap.dedent(r'''
    #!/usr/bin/env python3
    import hashlib, json, os, sys, time
    sc = json.load(open(os.environ["STUB_SCENARIO"]))
    cmd = " ".join(sys.argv[1:])
    with open(os.environ["STUB_LOG"], "a") as f:
        f.write(cmd + "\n")
    def out(s, rc=0):
        sys.stdout.write(s); sys.stdout.flush(); sys.exit(rc)
    root, put = os.environ["STUB_ROOT"], os.environ["STUB_PUT"]
    if "RECEIVED" in cmd:
        what = "canonical" if "SYMLINK-COMPONENT" in cmd else "atime"
        data = sys.stdin.buffer.read()
        if sc.get("list_rc") and sc["list_rc"][0] == what:
            sys.stderr.write("Connection reset by peer\n"); sys.exit(sc["list_rc"][1])
        if sc.get("list_transit") == what:
            data = data[:-1]
        head = "RECEIVED %d %s\n" % (data.count(b"\n"), hashlib.sha256(data).hexdigest())
        paths = data.decode().splitlines()
        if what == "canonical":
            if "canonical_out" in sc:
                out(head + sc["canonical_out"], sc.get("canonical_rc", 0))
            out(head + "CHECKED %d\n" % len(paths))
        now = int(time.time()); age = int(sc.get("atime_age_days", 10)) * 86400
        lines = [f"{now - age} 1 {p}\n" for p in paths]
        if sc.get("atime_dup"):
            lines.append(lines[0])
        if sc.get("atime_future"):
            lines[0] = f"{now + int(sc['atime_future'])} 1 {paths[0]}\n"
        out(head + f"{now}\n" + "".join(lines))
    if "squeue -h -u josephrb" in cmd:
        n = sum(1 for l in open(os.environ["STUB_LOG"]) if "squeue -h -u josephrb" in l)
        out(sc.get("squeue2", sc.get("squeue", "")) if n >= 2 else sc.get("squeue", ""))
    if "sacct -X -n -P -u josephrb" in cmd:
        out(sc.get("sacct_user", ""))
    if "sacct -X -n -P -j" in cmd:
        out(sc.get("job_row", ""))
    if "sacct -n -P -j" in cmd:
        out(sc.get("steps_rows", ""))
    if cmd.endswith("showquota"):
        out(sc["showquota"])
    if cmd.endswith("timeout 120 iris"):
        out(sc["iris"], sc.get("iris_rc", 0))
    if "sbatch --test-only" in cmd:
        sys.stdin.read(); out("", sc.get("test_only_rc", 0))
    if "mkdir -m 700" in cmd:
        out("", sc.get("deploy_rc", 0))
    if "cat > " in cmd:
        name = cmd.rstrip('"').rsplit("/", 1)[1]
        open(os.path.join(put, name), "wb").write(sys.stdin.buffer.read())
        out("")
    if "sha256sum" in cmd:
        lines = []
        for p in cmd.split("sha256sum", 1)[1].rstrip('"').split():
            h = hashlib.sha256(open(os.path.join(put, p.rsplit("/", 1)[1]), "rb").read()).hexdigest()
            if sc.get("corrupt_sha") and p.endswith(sc["corrupt_sha"]):
                h = "0" * 64
            lines.append(f"{h}  {p}")
        out("\n".join(lines) + "\n")
    if "sbatch --parsable" in cmd:
        out(sc.get("jid", "12345") + "\n")
    if "/job-" in cmd and cmd.rstrip('"').endswith(".out"):
        out(sc.get("job_out", ""))
    if "/job-" in cmd and cmd.rstrip('"').endswith(".err"):
        out("")
    if "find . -mindepth 1" in cmd:
        out(sc.get("listing", "f ./defratio.json\n"))
    if "cat " + root + "/out/defratio.json" in cmd:
        sys.stdout.buffer.write(open(sc["json"], "rb").read()); sys.exit(0)
    sys.stderr.write("STUB: unexpected command: " + cmd + "\n"); sys.exit(97)
''').lstrip()

SHARED = {}
MIN_FREE = 10 * 10**9


def setUpModule():
    free = shutil.disk_usage(tempfile.gettempdir()).free
    if free < MIN_FREE:
        raise SystemExit(f"REFUSED: {free / 1e9:.1f} GB free under {tempfile.gettempdir()}, below 10 GB")
    SHARED["td"] = tempfile.TemporaryDirectory(prefix="asc-connect-harness-")
    bare = Path(SHARED["td"].name) / "origin.git"
    head = subprocess.run(["git", "-C", str(WT), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    subprocess.run(["git", "clone", "-q", "--bare", str(WT), str(bare)], check=True)
    subprocess.run(["git", "-C", str(bare), "branch", "-f", "main", head], check=True)
    SHARED["bare"], SHARED["head"] = bare, head


def tearDownModule():
    if "td" in SHARED:
        SHARED["td"].cleanup()


class Rig:
    def __init__(self, scenario=None, cert_hours=4, pmset=b3.PMSET_AC, ioreg=b3.IOREG_OPEN, exempt=None, ackfile=None):
        self._td = tempfile.TemporaryDirectory(prefix="asc-connect-case-")
        self.t = t = Path(os.path.realpath(self._td.name))
        clone = t / "clone"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", "-b", "main", str(SHARED["bare"]),
                        str(clone)], check=True)
        subprocess.run(["git", "-C", str(clone), "sparse-checkout", "set", "--no-cone", B + "/"], check=True)
        subprocess.run(["git", "-C", str(clone), "checkout", "-q", "main"], check=True)
        self.clone, self.m = clone, SHARED["head"]
        home = t / "home"
        (home / ".ssh").mkdir(parents=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(t / "ca")], check=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(home / ".ssh" / "nersc")], check=True)
        validity = f"-5m:+{cert_hours * 60}m" if cert_hours > 0 else "-60m:+20m"
        subprocess.run(["ssh-keygen", "-q", "-s", str(t / "ca"), "-I", "test", "-n", "josephrb", "-V", validity,
                        str(home / ".ssh" / "nersc.pub")], check=True)
        self.home = home
        (t / "bin").mkdir()
        (t / "put").mkdir()
        (t / "bin" / "ssh").write_text(STUB)
        (t / "bin" / "ssh").chmod(0o755)
        for name, body, text in (("pmset", b3.PSTUB, pmset), ("ioreg", b3.ISTUB, ioreg)):
            (t / "bin" / name).write_text(body)
            (t / "bin" / name).chmod(0o755)
            (t / f"{name}.txt").write_text(text)
        self.exempt, self.ackfile = exempt, ackfile
        self.log = t / "ssh.log"
        self.log.write_text("")
        self.scen = t / "scenario.json"
        self.scen.write_text(json.dumps({"showquota": b3.quota("17.77"), "iris": b3.IRIS_1205, **(scenario or {})}))
        self.sublog = t / "EAV139_LOG"

    ack_id = "TEST-ACK-1"

    def scenario(self, **kw):
        d = json.loads(self.scen.read_text())
        d.update(kw)
        self.scen.write_text(json.dumps(d))

    def env(self):
        env = dict(os.environ)
        env.update({"PATH": f"{self.t / 'bin'}:{os.environ['PATH']}", "HOME": str(self.home),
                    "STUB_SCENARIO": str(self.scen), "STUB_LOG": str(self.log), "STUB_ROOT": ROOT,
                    "STUB_PUT": str(self.t / "put"), "EAV139_LOG": str(self.sublog),
                    "EAV139_COV2D_ACK": self.ack_id, "EAV139_DIRECTOR_GO": "TEST-GO-1",
                    "STUB_PMSET": str(self.t / "pmset.txt"), "STUB_IOREG": str(self.t / "ioreg.txt")})
        for k in ("EAV139_EXEMPT_JOBS", "EAV139_COV2D_ACK_FILE"):
            env.pop(k, None)
        if self.exempt is not None:
            env["EAV139_EXEMPT_JOBS"] = self.exempt
        if self.ackfile is not None:
            env["EAV139_COV2D_ACK_FILE"] = str(self.ackfile)
        return env

    def cleanup(self):
        self._td.cleanup()

    def run(self, *args):
        env = self.env()
        for tool in ("ssh", "pmset", "ioreg"):
            got = subprocess.run(["bash", "-c", f"command -v {tool}"], capture_output=True, text=True,
                                 env=env).stdout.strip()
            assert got == str(self.t / "bin" / tool), f"{tool} resolves to {got}, not the stub"
        p = subprocess.run(["bash", str(self.clone / B / "eav139_asc_connect.sh"), *args], capture_output=True,
                           text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def calls(self):
        return [l for l in self.log.read_text().splitlines() if l.strip()]

    def submit(self, *extra):
        return self.run("submit", str(self.t / "OUT"), self.m, *extra)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Case(unittest.TestCase):
    def make(self, scenario=None, **kw):
        r = Rig({"iris": b3.iris_charged(20000 - 61), **(scenario or {})}, **kw)
        self.addCleanup(r.cleanup)
        return r

    def assert_no_sbatch(self, r):
        self.assertFalse([c for c in r.calls() if "sbatch --parsable" in c])
        self.assertFalse(r.sublog.exists() and r.sublog.read_text().strip())


class TestLocalGates(Case):
    def test_usage_refusals_make_no_call(self):
        r = self.make()
        for args in (["submit"], ["submit", "rel/OUT", r.m], ["submit", str(r.t / "O"), "abc"],
                     ["fetch", "x1", str(r.t / "O"), r.m], ["submit", str(r.t / "O"), r.m, "--fast"], ["go"]):
            rc, out = r.run(*args)
            self.assertEqual(rc, 2, (args, out))
        self.assertEqual(r.calls(), [])

    def test_check_only_passes_with_no_call(self):
        r = self.make()
        rc, out = r.submit("--check-only")
        self.assertEqual(rc, 0, out)
        self.assertIn("check-only: every local gate passed", out)
        self.assertIn("2 job files at M", out)
        self.assertEqual(r.calls(), [])
        self.assertFalse((r.t / "OUT").exists())

    def test_missing_go_or_ack_refuses(self):
        r = self.make()
        for k in ("EAV139_COV2D_ACK", "EAV139_DIRECTOR_GO"):
            env = r.env()
            env[k] = ""
            p = subprocess.run(["bash", str(r.clone / B / "eav139_asc_connect.sh"), "submit", str(r.t / "O"), r.m],
                               capture_output=True, text=True, env=env)
            self.assertEqual(p.returncode, 3, k)
        self.assertEqual(r.calls(), [])

    def test_wrong_m_and_a_dirty_checkout_refuse(self):
        r = self.make()
        rc, out = r.run("submit", str(r.t / "O"), "0" * 40)
        self.assertEqual(rc, 3)
        self.assertIn("not at M", out)
        (r.clone / B / "asc_defratio.py").write_text("# changed\n")
        rc, out = r.submit()
        self.assertEqual(rc, 3)
        self.assertIn("dirty", out)
        self.assertEqual(r.calls(), [])

    def test_a_short_cert_and_battery_refuse(self):
        r = self.make(cert_hours=1)
        rc, out = r.submit()
        self.assertEqual(rc, 4, out)
        r2 = self.make(pmset=b3.on_battery(30))
        rc, out = r2.submit()
        self.assertEqual(rc, 3, out)
        self.assertIn("power", out)

    def test_exemptions(self):
        r = self.make(exempt="777:eav139_u1c")
        r.sublog.write_text("")
        rc, out = r.submit()
        self.assertEqual(rc, 3)
        self.assertIn("eav139_u1c row (none)", out)          # 777 is not the log's U-C row
        r = self.make(exempt="777:eav139_u1a")
        rc, out = r.submit()
        self.assertEqual(rc, 3)
        self.assertIn("no eav139_ job but U-C's", out)
        r = self.make(exempt="777:eav139_u1c 778:eav139_u1c")
        r.sublog.write_text("777 43200 eav139_u1c\n")
        rc, out = r.submit()
        self.assertEqual(rc, 3)
        r = self.make(exempt="777:eav139_u1c")
        r.sublog.write_text("777 43200 eav139_u1c\n")
        rc, out = r.submit()
        self.assertEqual(rc, 3)
        self.assertIn("EAV139_COV2D_ACK_FILE", out)
        ack = r.t / "ack.txt"
        ack.write_text("TEST-ACK-1 window; exempt 777:eav139_u1c\n")
        r.ackfile = ack
        r.scenario(squeue="777|eav139_u1c|PENDING\n")
        rc, out = r.submit()
        self.assertEqual(rc, 0, out)
        self.assertIn("exempt by the cov2d ack: 777|eav139_u1c|PENDING", (r.t / "OUT" / "squeue-fence.txt").read_text())
        self.assertIn("ack-file-sha256 " + sha(ack), (r.t / "OUT" / "code.txt").read_text())

    def test_the_ack_file_must_carry_whole_tokens(self):
        for text in ("TEST-ACK-1-old window; exempt 777:eav139_u1c\n", "TEST-ACK-1 window; exempt 777:eav139_u1c.x\n",
                     "TEST-ACK-1 window; exempt 1777:eav139_u1c\n"):
            r = self.make(exempt="777:eav139_u1c")
            r.sublog.write_text("777 43200 eav139_u1c\n")
            ack = r.t / "ack.txt"
            ack.write_text(text)
            r.ackfile = ack
            rc, out = r.submit()
            self.assertEqual(rc, 3, (text, out))
            self.assertIn("whole fields", out, text)
            self.assertEqual(r.calls(), [], text)
        # cov2d's real ack texts attach punctuation ("token=ID,", "exempt=PAIR."): fields still match
        r = self.make(exempt="777:eav139_u1c")
        r.sublog.write_text("777 43200 eav139_u1c\n")
        ack = r.t / "ack.txt"
        ack.write_text("cov2d -> eav139: token=TEST-ACK-1, one submit; exempt=777:eav139_u1c.\n")
        r.ackfile = ack
        r.scenario(squeue="777|eav139_u1c|PENDING\n")
        rc, out = r.submit()
        self.assertEqual(rc, 0, out)

    def ack_run(self, text, ack_id="TEST-ACK-1"):
        r = self.make(exempt="777:eav139_u1c")
        r.ack_id = ack_id
        r.sublog.write_text("777 43200 eav139_u1c\n")
        ack = r.t / "ack.txt"
        ack.write_text(text)
        r.ackfile = ack
        r.scenario(squeue="777|eav139_u1c|PENDING\n")
        rc, out = r.submit()
        return r, rc, out

    def test_the_real_ack_formats_pass(self):
        # the literal window format (a token then ", launch_by"), a token with a colon, quotes, brackets and a tab
        for text in ("window token TEST-ACK-1, launch_by 14:37:44Z; guard exempt=777:eav139_u1c\n",
                     "window token TEST-ACK-1: launch_by 14:37:44Z exempt=777:eav139_u1c:\n",
                     'token="TEST-ACK-1" exempt=<777:eav139_u1c> (one submit)\n',
                     "token=TEST-ACK-1\texempt=777:eav139_u1c"):
            r, rc, out = self.ack_run(text)
            self.assertEqual(rc, 0, (text, out))
            self.assertTrue([c for c in r.calls() if "sbatch --parsable" in c], text)

    def test_slash_and_repeated_punctuation_collisions_refuse(self):
        # U-C token read r1: "/" was a delimiter and rstrip took any number of periods, both failing open
        for text, missing in (("token=old/TEST-ACK-1/new exempt=777:eav139_u1c\n", "TEST-ACK-1"),
                              ("token=TEST-ACK-1... exempt=777:eav139_u1c\n", "TEST-ACK-1"),
                              ("token=TEST-ACK-1:: exempt=777:eav139_u1c\n", "TEST-ACK-1"),
                              ("token=TEST-ACK-1 exempt=777:eav139_u1c/old\n", "777:eav139_u1c"),
                              ("token=TEST-ACK-1 exempt=777:eav139_u1c..\n", "777:eav139_u1c"),
                              ("token=TEST-ACK-1 exempt=x/777:eav139_u1c\n", "777:eav139_u1c")):
            r, rc, out = self.ack_run(text)
            self.assertEqual(rc, 3, (text, out))
            self.assertIn("whole fields: " + missing, out, text)
            self.assertEqual(r.calls(), [], text)

    def test_an_ack_id_ending_in_a_period_matches_exactly(self):
        for text in ("token=A1. exempt=777:eav139_u1c\n", "token=A1.. exempt=777:eav139_u1c\n"):
            r, rc, out = self.ack_run(text, ack_id="A1.")
            self.assertEqual(rc, 0, (text, out))
        r, rc, out = self.ack_run("token=A1 exempt=777:eav139_u1c\n", ack_id="A1.")
        self.assertEqual(rc, 3, out)
        self.assertIn("whole fields: A1.", out)


class TestSubmit(Case):
    def test_happy_path_submits_and_logs(self):
        r = self.make()
        rc, out = r.submit()
        self.assertEqual(rc, 0, out)
        self.assertIn("submitted job 12345", out)
        self.assertEqual(r.sublog.read_text(), f"12345 1200 {NAME}\n")
        for f in ("asc_defratio.py", "eav139_asc.sbatch"):
            self.assertEqual((r.t / "put" / f).read_bytes(), (r.clone / B / f).read_bytes())
        code = (r.t / "OUT" / "code.txt").read_text()
        self.assertIn("director-go TEST-GO-1", code)
        self.assertIn("cov2d-ack TEST-ACK-1", code)
        self.assertIn(sha(r.clone / B / "asc_defratio.py") + " asc_defratio.py", code)
        want = [S1] + [f"{S1}/s1_{p}.npz" for p in "1A 1B 1C 1D 1E 1F 1G 1L 1M 1N 1O 1P".split()]
        self.assertEqual((r.t / "OUT" / "canonical-list.txt").read_text().splitlines(), want)
        kinds = ["squeue", "sacct -X -n -P -u", "showquota", "SYMLINK-COMPONENT", "stat\\ -c", "sbatch --test-only",
                 "mkdir -m 700", "cat > " + ROOT + "/asc_defratio.py", "cat > " + ROOT + "/eav139_asc.sbatch",
                 "sha256sum " + ROOT, "iris", "squeue", "sbatch --parsable"]
        calls = r.calls()
        self.assertEqual(len(calls), len(kinds))
        for c, k in zip(calls, kinds):
            self.assertIn(k, c)
        self.assertTrue(all(len(c.encode()) < 2000 for c in calls))

    def test_a_logged_name_refuses_a_second_submit(self):
        r = self.make()
        r.sublog.write_text(f"999 1200 {NAME}\n")
        rc, out = r.submit()
        self.assertEqual(rc, 3)
        self.assertIn("one submission per job name", out)

    def test_fence_refusals(self):
        r = self.make({"squeue": "5|other|RUNNING\n"})
        rc, out = r.submit()
        self.assertEqual(rc, 5, out)
        r = self.make({"sacct_user": "4242|eav139_zz|COMPLETED\n"})
        rc, out = r.submit()
        self.assertEqual(rc, 5, out)
        self.assertIn("unlogged", out)
        r = self.make({"squeue2": "6|other|PENDING\n"})
        rc, out = r.submit()
        self.assertEqual(rc, 5, out)
        self.assert_no_sbatch(r)
        # the log pairs (id, name) exactly: a logged id under another name is unlogged
        r = self.make({"sacct_user": "4242|eav139_zz|COMPLETED\n"})
        r.sublog.write_text("4242 1200 eav139_u1a\n")
        rc, out = r.submit()
        self.assertEqual(rc, 5, out)
        self.assertIn("unlogged", out)
        r = self.make({"sacct_user": "4242|eav139_zz|COMPLETED\n"})
        r.sublog.write_text("4242 1200 eav139_zz\n")
        rc, out = r.submit()
        self.assertEqual(rc, 0, out)
        # a logged name under an unlogged id is a second job of that name (U-C token read r2: name-only survived)
        r = self.make({"sacct_user": "4243|eav139_zz|COMPLETED\n"})
        r.sublog.write_text("4242 1200 eav139_zz\n")
        rc, out = r.submit()
        self.assertEqual(rc, 5, out)
        self.assertIn("unlogged", out)
        self.assertFalse([c for c in r.calls() if "sbatch --parsable" in c])
        self.assertEqual(r.sublog.read_text(), "4242 1200 eav139_zz\n")    # the log is not appended to
        for bad, word in (("4242|eav139_zz\n", "JobID|JobName|State"), ("4242|eav139_zz|COMPLETED|x\n", "JobID|JobName|State"),
                          ("4242| eav139_zz|COMPLETED\n", "JobID|JobName|State"),
                          ("4242.fake|eav139_zz|COMPLETED\n", "JobID|JobName|State")):
            r = self.make({"sacct_user": bad})
            rc, out = r.submit()
            self.assertEqual(rc, 5, (bad, out))
            self.assertIn(word, out, bad)
            self.assert_no_sbatch(r)
        # another lane's rows may carry a spaced State, an array id or empty fields (read defratio-r3 MAJOR 1)
        r = self.make({"sacct_user": "123|other|CANCELLED by 1001\n124_[1-3]|x|PENDING\n||\n"
                                     "124_[1-3]|other_eav139_notes|PENDING\n"})
        rc, out = r.submit()
        self.assertEqual(rc, 0, out)
        r = self.make({"sacct_user": "123|other\n"})          # another lane's row still needs three fields
        rc, out = r.submit()
        self.assertEqual(rc, 5, out)
        self.assertIn("JobID|JobName|State", out)
        r = self.make({"sacct_user": "4242|eav139_zz|COMPLETED\n"})
        r.sublog.write_text("4242\t1200\teav139_zz\n")      # any whitespace separates the log's fields
        rc, out = r.submit()
        self.assertEqual(rc, 0, out)
        for line in ("4242 1200", "4242 1200 eav139_zz x", "x4242 1200 eav139_zz", "4242 1200 eav139_zz!"):
            r = self.make({"sacct_user": "4242|eav139_zz|COMPLETED\n"})
            r.sublog.write_text(line + "\n")               # not "id limit name": count, id, name
            rc, out = r.submit()
            self.assertEqual(rc, 5, (line, out))
            self.assertIn("submission-log line", out, line)
        r = self.make({"sacct_user": "4242|eav139_zz|COMPLETED\n"})
        r.sublog.write_text("4242 nope eav139_zz\n")
        rc, out = r.submit()
        self.assertEqual(rc, 5, out)
        self.assertIn("submission-log line", out)
        self.assertFalse([c for c in r.calls() if "sbatch --parsable" in c])
        self.assertEqual(r.sublog.read_text(), "4242 nope eav139_zz\n")    # the log is not appended to

    def test_remote_refusals_make_no_sbatch(self):
        cases = [({"showquota": b3.quota("19.20")}, 7, "quota"),
                 ({"canonical_out": f"MISSING {S1}/s1_1C.npz\n", "canonical_rc": 1}, 7, "missing"),
                 ({"list_transit": "canonical"}, 7, "did not receive"),
                 ({"list_rc": ["canonical", 255]}, 6, "TRANSPORT"),
                 ({"list_rc": ["atime", 255]}, 6, "TRANSPORT"),
                 ({"atime_age_days": 49}, 7, "STAGE FIRST"),
                 ({"atime_dup": True}, 7, "twice"),
                 ({"atime_future": 1000}, 7, "in the future"),
                 ({"test_only_rc": 1}, 6, "test-only"),
                 ({"deploy_rc": 1}, 6, "job root"),
                 ({"corrupt_sha": "asc_defratio.py"}, 7, "remote digests differ"),
                 ({"iris": b3.iris_charged(20000 - 20.2)}, 7, "cpu balance")]
        for sc, code, word in cases:
            r = self.make(sc)
            rc, out = r.submit()
            self.assertEqual(rc, code, (sc, out))
            self.assertIn(word, out, sc)
            self.assert_no_sbatch(r)

    def test_purge_margin_boundary(self):
        r = self.make({"atime_age_days": 48})
        rc, out = r.submit()
        self.assertEqual(rc, 0, out)
        self.assertIn("purge-age: 12 inputs, 0 within 7 days", out)
        r = self.make({"atime_future": 100})          # a read concurrent with the listing: within the 600 s slack
        rc, out = r.submit()
        self.assertEqual(rc, 0, out)


def good_json(r, **over):
    import ast
    src = (r.clone / B / "asc_defratio.py").read_text()
    tree = ast.parse(src)
    c = {t.targets[0].id: ast.literal_eval(t.value) for t in tree.body if isinstance(t, ast.Assign)
         and isinstance(t.targets[0], ast.Name)
         and t.targets[0].id in ("SCHEMA", "PINS", "BASE_PAIRS", "CLASSES", "CELLS", "GATE_DEFS")}
    pairs = ["%s/%s" % ab for ab in c["BASE_PAIRS"]] + ["v1/v2+" + k for k in c["CLASSES"]]
    q = {"S_a": 9.5, "S_b": 10.0, "ratio": 0.95, "pct": -5.0, "mc_stat_pct": 0.1}
    d = {"schema": c["SCHEMA"], "code_sha256": sha(r.clone / B / "asc_defratio.py"),
         "inputs": {p: {"sha256": v[0]} for p, v in c["PINS"].items()},
         "controls": {"K3_pass": True, "K5_step0": {"pass": True}, "K6_pass": True, "K7_pass": True},
         "ratios": {g: {cell: {k: dict(q) for k in pairs} for cell in c["CELLS"]} for g in ("pz_lt_20", "pmu_lt_20")},
         "gate": {cell: {k: dict(q) for k in c["GATE_DEFS"]} for cell in c["CELLS"]}}
    for k, v in over.items():
        if k == "controls":
            d["controls"].update(v)
        else:
            d[k] = v
    return d


def fetch_scenario(r, jid="12345", d=None, rc_line="RESULT rc=0 2026-12-09T00:00:00Z", json_sha=None, code=None,
                   row=None, raw=None):
    js = r.t / "remote.json"
    js.write_text(raw if raw is not None else json.dumps(d if d is not None else good_json(r)))
    h = json_sha or sha(js)
    cs = code or sha(r.clone / B / "asc_defratio.py")
    job_out = (f"host nid1 start x\n{cs}  {ROOT}/asc_defratio.py\n{sha(r.clone / B / 'eav139_asc.sbatch')}  "
               f"{ROOT}/eav139_asc.sbatch\np done\n{rc_line}\n{h}  {ROOT}/out/defratio.json\n")
    r.scenario(json=str(js), job_out=job_out,
               job_row=row or f"{jid}|{NAME}|COMPLETED|0:0|300|billing=256,cpu=256,mem=0,node=1|debug|m3246|\n")
    r.sublog.write_text(f"{jid} 1200 {NAME}\n")


class TestFetch(Case):
    def fetch(self, r, jid="12345"):
        return r.run("fetch", jid, str(r.t / "FOUT"), r.m)

    def test_happy_fetch_verifies(self):
        r = self.make()
        fetch_scenario(r)
        rc, out = self.fetch(r)
        self.assertEqual(rc, 0, out)
        self.assertIn("controls K3 K5 K6 K7 true; every ratio present", out)
        self.assertEqual((r.t / "FOUT" / "defratio.json").read_bytes(), (r.t / "remote.json").read_bytes())
        self.assertFalse((r.t / "FOUT" / "defratio.unverified.json").exists())

    def test_an_unlogged_job_refuses_with_no_call(self):
        r = self.make()
        fetch_scenario(r)
        rc, out = self.fetch(r, "999")
        self.assertEqual(rc, 3)
        self.assertEqual(r.calls(), [])

    def test_refusals(self):
        def row(state="COMPLETED", ec="0:0", el="300", qos="debug", acct="m3246", nodes="node=1"):
            return f"12345|{NAME}|{state}|{ec}|{el}|billing=256,cpu=256,{nodes}|{qos}|{acct}|\n"
        cases = [(dict(row=row(state="FAILED", ec="3:0")), "COMPLETED"), (dict(row=row(qos="regular")), "debug"),
                 (dict(row=row(el="1201")), "within"), (dict(row=row(nodes="node=2")), "one node"),
                 (dict(rc_line="RESULT rc=3 x"), "RESULT rc=0"), (dict(json_sha="1" * 64), "own sha256 line"),
                 (dict(code="2" * 64), "not M's")]
        for kw, word in cases:
            r = self.make()
            fetch_scenario(r, **kw)
            rc, out = self.fetch(r)
            self.assertEqual(rc, 7, (kw, out))
            self.assertIn(word, out, kw)
            self.assertFalse((r.t / "FOUT" / "defratio.json").exists(), kw)   # only a verified JSON gets the name
        for over, word in ((dict(schema="x"), "not this script"), (dict(code_sha256="3" * 64), "not this script"),
                           (dict(inputs={"1A": {"sha256": "0"}}), "pins"),
                           (dict(controls={"K5_step0": {"pass": False}}), "control"),
                           (dict(controls={"K3_pass": 1}), "literally true"),
                           (dict(controls={"K7_pass": "yes"}), "literally true")):
            r = self.make()
            fetch_scenario(r, d=good_json(r, **over))
            rc, out = self.fetch(r)
            self.assertEqual(rc, 7, (over, out))
            self.assertIn(word, out, over)
            self.assertFalse((r.t / "FOUT" / "defratio.json").exists(), over)
        r = self.make()
        d = good_json(r)
        del d["ratios"]["pmu_lt_20"]["q3_0.6_1.2"]["v1/v2+kaon"]
        fetch_scenario(r, d=d)
        rc, out = self.fetch(r)
        self.assertEqual(rc, 7, out)
        self.assertIn("lacks a pair or a well-formed reading", out)
        r = self.make()
        d = good_json(r)
        d["ratios"]["pz_lt_20"]["q3_0.4_0.6"]["v1/asc"]["ratio"] = None
        fetch_scenario(r, d=d)
        rc, out = self.fetch(r)
        self.assertEqual(rc, 7, out)
        self.assertIn("lacks a pair or a well-formed reading", out)
        r = self.make()
        d = good_json(r)
        d["gate"]["q3_0.4_0.6"]["asc"]["ratio"] = None
        fetch_scenario(r, d=d)
        rc, out = self.fetch(r)
        self.assertEqual(rc, 7, out)
        self.assertIn("gate[q3_0.4_0.6]", out)
        null = {"S_a": 0.0, "S_b": 0.0, "ratio": None, "pct": None, "mc_stat_pct": None}
        r = self.make()                               # quotient()'s null on an empty auxiliary denominator is valid
        d = good_json(r)
        d["ratios"]["pmu_lt_20"]["q3_0.4_0.6"]["v1/v2+antibaryon"] = dict(null)
        d["gate"]["q3_0.6_1.2"]["v2"] = dict(null)
        d["ratios"]["pz_lt_20"]["q3_0.6_1.2"]["v2/asc"] = dict(null, S_a=3.0)   # an empty primary cell is reported
        fetch_scenario(r, d=d)
        rc, out = self.fetch(r)
        self.assertEqual(rc, 0, out)
        bads = []
        d = good_json(r)
        d["ratios"]["pz_lt_20"]["q3_0.4_0.6"]["v1/v2"]["ratio"] = 0.96               # not S_a / S_b
        bads.append((d, "well-formed reading"))
        d = good_json(r)
        d["ratios"]["pz_lt_20"]["q3_0.4_0.6"]["v1/v2"]["pct"] = 4.0                  # not 100 (ratio - 1)
        bads.append((d, "well-formed reading"))
        d = good_json(r)
        d["ratios"]["pmu_lt_20"]["q3_0.4_0.6"]["v1/asc"].update(S_a=-9.5, ratio=-0.95, pct=100.0 * (-0.95 - 1.0))
        bads.append((d, "well-formed reading"))                                     # a negative, self-consistent S_a
        d = good_json(r)
        d["ratios"]["pmu_lt_20"]["q3_0.4_0.6"]["v1/v2"].update(S_a=-9.5, S_b=-10.0)  # a negative denominator
        bads.append((d, "well-formed reading"))
        d = good_json(r)
        d["gate"]["q3_0.6_1.2"]["asc"]["mc_stat_pct"] = -0.1
        bads.append((d, "well-formed reading"))
        d = good_json(r)
        d["ratios"]["pz_lt_20"]["q3_0.4_0.6"]["v1/asc_clamp"] = {"ratio": 1.0}
        bads.append((d, "well-formed reading"))
        d = good_json(r)
        d["ratios"]["pz_lt_20"]["q3_0.4_0.6"]["v1/asc"]["ratio"] = float("nan")
        bads.append((d, "parse strictly"))
        d = good_json(r)
        d["gate"]["q3_0.4_0.6"]["v1"]["mc_stat_pct"] = float("inf")
        bads.append((d, "parse strictly"))
        for d, word in bads:
            r = self.make()
            fetch_scenario(r, d=d)
            rc, out = self.fetch(r)
            self.assertEqual(rc, 7, (word, out))
            self.assertIn(word, out)
            self.assertFalse((r.t / "FOUT" / "defratio.json").exists())
        r = self.make()                               # 1e400 parses to inf without a NaN/Infinity constant
        raw = json.dumps(good_json(r)).replace('"mc_stat_pct": 0.1', '"mc_stat_pct": 1e400', 1)
        self.assertIn("1e400", raw)
        fetch_scenario(r, raw=raw)
        rc, out = self.fetch(r)
        self.assertEqual(rc, 7, out)
        self.assertIn("well-formed reading", out)
        r = self.make()
        fetch_scenario(r)
        r.scenario(listing="f ./defratio.json\nf ./extra\n")
        rc, out = self.fetch(r)
        self.assertEqual(rc, 7, out)
        self.assertIn("exactly defratio.json", out)


class TestStatic(unittest.TestCase):
    def test_job_script_and_connect_agree(self):
        sb = (HERE / "eav139_asc.sbatch").read_text()
        cn = (HERE / "eav139_asc_connect.sh").read_text()
        val = lambda k: re.search(rf"^{k}=(\S+)$", cn, re.M).group(1)
        self.assertEqual(val("ROOT"), ROOT)
        self.assertEqual(val("NAME"), NAME)
        self.assertEqual(val("S1"), S1)
        self.assertIn(f"#SBATCH -J {NAME}\n", sb)
        self.assertIn(f"D={ROOT}\n", sb)
        self.assertIn(f"S1={S1}\n", sb)
        self.assertIn(f"#SBATCH -o {ROOT}/job-%j.out\n", sb)
        self.assertIn(f"#SBATCH -e {ROOT}/job-%j.err\n", sb)
        t = re.search(r"^#SBATCH -t (\d\d):(\d\d):(\d\d)$", sb, re.M)
        self.assertEqual(int(t[1]) * 3600 + int(t[2]) * 60 + int(t[3]), int(val("LIMIT_S")))
        self.assertIn("#SBATCH -q debug\n", sb)
        self.assertIn("#SBATCH -N 1\n", sb)
        self.assertIn("#SBATCH -A m3246\n", sb)
        self.assertLessEqual(int(val("LIMIT_S")) / 3600 * 1, 0.5)       # the director's cap, held node-h
        self.assertNotIn("--allow-atime", sb)
        self.assertIn('"$D/asc_defratio.py" "$S1" "$D/out/defratio.json"', sb)
        spec = importlib.util.spec_from_file_location("a", HERE / "asc_defratio.py")
        a = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(a)
        self.assertEqual(re.search(r'^PLAYLISTS="([^"]*)"$', cn, re.M).group(1).split(), a.PLAYLISTS)

    def test_gate_blocks_are_the_u1_templates(self):
        tm, cn = TEMPLATE.read_text(), (HERE / "eav139_asc_connect.sh").read_text()
        blocks = [
            ("PM=$(pmset -g batt)", 'print("power: battery %s%%, lid open" % pct[0])\' "$PM" "$IO" 2>&1) || refuse 3 "power: $POWER"'),
            ("left=$(set -o pipefail; TZ=UTC ssh-keygen", 'echo "cert: ${left} s left"'),
            ("LIST_HEAD='set -f;", 'return "$rc"\n}'),
            ("  squeue_fence() {", "  squeue_fence ''"),
            ("U = {\"KiB\"", "qdec = len(mq[1].split(\".\")[1]) if \".\" in mq[1] else 0"),
            ("lines = open(sys.argv[1]).read().splitlines()\nhdr =", "left = allocated - charged"),
        ]
        for start, end in blocks:
            def cut(s):
                i = s.index(start)
                return s[i:s.index(end, i) + len(end)]
            body = cut(tm)
            # comments (whole-line, or trailing "  # ...") may differ; every code line must match
            def strip(s):
                ls = [re.sub(r"\s+#\s.*$", "", l) for l in s.splitlines()]
                return [l for l in ls if l.strip() and not l.lstrip().startswith("#")]
            self.assertEqual(strip(cut(cn)), strip(body), start)


if __name__ == "__main__":
    unittest.main()
