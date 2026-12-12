#!/usr/bin/env python3
"""Harness for the two generated order 3 connects (eav139_order3_stage_connect.sh, eav139_order3_connect.sh). No NERSC:
every case runs the REAL connect from a sparse clone whose origin is a local bare repository, with a throwaway SSH CA
cert as the NERSC cert, recorded pmset/ioreg texts behind stub `pmset`/`ioreg`, and a stub `ssh` first on PATH that
answers each remote call from a scenario file. The stub computes the remote sha256s from the clone and from the bytes
the connect actually wrote (`cat > ...`), so the digest checks run for real. Each case first asserts that ssh, pmset
and ioreg resolve to the stubs. macOS only (the connects use /usr/bin/caffeinate, pmset and ioreg).

    python3 -I -B test_connect_order3.py        (needs git, ssh-keygen, shasum, /usr/bin/caffeinate)

DISK (binding 3's rule, the director 2026-12-04): refuses below 10 GB free; ONE bare clone and ONE sparse clone per
run (setUpModule), the clone shared by every case (the connects write nothing into their checkout; each case asserts
it is still clean); every case's files in its own TemporaryDirectory.

DerivedDiffs: every template line outside the generator's named blocks is kept, byte for byte and in order, and the
named blocks are exactly the pinned list below (a new replacement needs this file edited).
"""
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = "docs/orchestration/state/v2-20261130/eavail139/binding-order3"
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
ROOT = "/pscratch/sd/j/josephrb/eav139-order3-20261213"
JOB, STAGE = "eav139_order3_connect.sh", "eav139_order3_stage_connect.sh"
NAME = "eav139_order3"
B3 = HERE.parent / "binding3"
DOC = json.loads((HERE / "inputs.json").read_text())
HTAR = DOC["tar"]["hpss_path"]
TAR_SHA = DOC["tar"]["sha256"]

STUB = textwrap.dedent(r'''
    #!/usr/bin/env python3
    import hashlib, json, os, sys
    sc = json.load(open(os.environ["STUB_SCENARIO"]))
    cmd = " ".join(sys.argv[1:])
    with open(os.environ["STUB_LOG"], "a") as f:
        f.write(cmd.replace("\n", "\\n") + "\n")
    def out(s, rc=0):
        sys.stdout.write(s); sys.stdout.flush(); sys.exit(rc)
    clone, root, put = os.environ["STUB_CLONE"], os.environ["STUB_ROOT"], os.environ["STUB_PUT"]
    if "bash -s -- " in cmd:                                  # the stage script, by stdin
        data = sys.stdin.buffer.read()
        open(os.path.join(put, "STAGE-STDIN"), "wb").write(data)
        open(os.path.join(put, "STAGE-ARGV"), "w").write(cmd.split("bash -s -- ", 1)[1])
        sys.stderr.write(sc.get("stage_err", ""))
        out(sc.get("stage_out", ""), sc.get("stage_rc", 0))
    if "hostname -s;" in cmd:
        out(sc["preflight"], sc.get("preflight_rc", 0))
    if "squeue -h -j " in cmd:
        out(sc.get("squeue_j", ""))
    if "squeue -h -u josephrb" in cmd:
        n = sum(1 for l in open(os.environ["STUB_LOG"]) if "squeue -h -u josephrb" in l)   # this call included
        out(sc.get("squeue2", sc.get("squeue", "")) if n >= 2 else sc.get("squeue", ""))
    if "sacct -X -n -P -u josephrb" in cmd:
        out(sc.get("sacct_user", ""))
    if cmd.endswith("showquota"):
        out(sc["showquota"])
    if cmd.endswith("timeout 120 iris"):
        out(sc["iris"])
    if "stat -c" in cmd:
        import time as _t
        now = int(_t.time()); age = int(sc.get("atime_age_days", 10)) * 86400
        paths = cmd.split("stat -c '%X %s %n'", 1)[1].rstrip('"').split()
        out(f"{now}\n" + "".join(f"{now - age} 1 {p}\n" for p in paths))
    if "SYMLINK-COMPONENT" in cmd:
        out(sc.get("canonical_out", ""), sc.get("canonical_rc", 0))
    if "sbatch --test-only" in cmd:
        sys.stdin.read(); out("", sc.get("test_only_rc", 0))
    if "git clone" in cmd:
        out(sc.get("deploy_out", ""), sc.get("deploy_rc", 0))
    if "mkdir -m 700" in cmd:
        out("", sc.get("mkroot_rc", 0))
    if "cat > " in cmd:
        dst = cmd.split("cat > ", 1)[1].rstrip('"').strip()
        data = sys.stdin.buffer.read()
        p = os.path.join(put, dst.replace("/", "%"))
        if os.path.exists(p):
            out("", 1)                                         # set -C on the remote
        open(p, "wb").write(data)
        out("", sc.get("put_rc", 0))
    if "sha256sum" in cmd:
        inner = cmd.split("sha256sum", 1)[1].rstrip('"').split()
        lines = []
        for p in inner:
            if p.startswith(root + "/"):
                data = open(os.path.join(put, p.replace("/", "%")), "rb").read()
            else:
                data = open(os.path.join(clone, p), "rb").read()
            h = hashlib.sha256(data).hexdigest()
            if sc.get("corrupt_sha") and p.endswith(sc["corrupt_sha"]):
                h = "0" * 64
            lines.append(f"{h}  {p}")
        out("\n".join(lines) + "\n")
    if "sbatch --parsable" in cmd:
        out(sc.get("jid", "12345") + "\n")
    if "sacct -X -n -P -j" in cmd:
        out(sc.get("job_row", ""))
    if "sacct -n -P -j" in cmd:
        out(sc.get("steps_rows", ""))
    if "/job-" in cmd and ".out" in cmd and "cat " in cmd:
        out(sc.get("job_out", ""))
    if "/job-" in cmd and ".err" in cmd and "cat " in cmd:
        out("")
    if "tar --null" in cmd:
        sys.stdout.buffer.write(open(sc["tar"], "rb").read()); sys.exit(0)
    if "/stage/refs.json" in cmd:
        out(sc.get("refs", ""), sc.get("refs_rc", 0))
    if "/stage/stage.log" in cmd:
        out(sc.get("stage_log", "log\n"))
    if "grep -qx 'STAGE PASS'" in cmd:
        out("", sc.get("pass_rc", 0))
    sys.stderr.write("STUB: unexpected command: " + cmd + "\n"); sys.exit(97)
''').lstrip()

# recorded fixtures, from binding 3's harness records (their PROVENANCE files) and this lane's HPSS receipt
QUOTA_TEXT = (WT / "docs/orchestration/state/2d-closeout/preservation-20261014/outputs/showquota_hpss.txt").read_text()
QUOTA_USED = "   16.77TiB"
IRIS_1205 = (B3 / "receipts/local-20261204/iris-fixtures/iris-20261205.out.txt").read_text()
PMSET_AC = (B3 / "receipts/local-20261204/power-record/pmset-batt.txt").read_text()
IOREG_OPEN = (B3 / "receipts/local-20261204/power-record/ioreg-clamshell.txt").read_text()
HPSS_TEXT = (HERE.parent / "scoping-order3/hpss/receipts/hpss-20261206d/hpss-stdout.txt").read_text()
HSI_LS = HPSS_TEXT.split("\n===== hsi-ls-after.txt\n", 1)[1].split("\n=====", 1)[0] + "\n"
TAR_ROW = [l for l in HSI_LS.splitlines() if l.endswith(" " + HTAR.rsplit("/", 1)[1])]
assert len(TAR_ROW) == 1, TAR_ROW
TAR_ROW = TAR_ROW[0]


def quota(used):
    assert QUOTA_TEXT.count(QUOTA_USED) == 1
    return QUOTA_TEXT.replace(QUOTA_USED, f"{used}TiB".rjust(len(QUOTA_USED)))


def preflight(host="login07", hsi=None, extra=""):
    tools = "".join(f"/usr/bin/{t}\n" for t in ("hsi", "tar", "sha256sum", "stat", "find", "readlink", "python3"))
    return f"{host}\n{tools}{HSI_LS if hsi is None else hsi}{extra}"


def refs_json(n_copied=8):
    rows = []
    for i, line in enumerate((HERE / "stage-scratch.tsv").read_text().splitlines()):
        want, at, *srcs = line.split("\t")
        t = {"src": srcs[0], "size": 1, "atime_age_days": 3.0}
        row = {"at": at, "want": want, "tried": [t]}
        if i < n_copied:
            t["result"], row["copied_from"] = "copied", srcs[0]
        else:
            t["result"] = "missing"
        rows.append(row)
    return json.dumps({"schema": "eav139-order3-refs/1", "refs": rows})


GOOD_STAGE_OUT = f"[stage] ...\nSTAGE PASS 2026-12-13T01:00:00Z members=111 refs=8 tar={TAR_SHA}\n"

PSTUB = '#!/bin/bash\n[ "$*" = "-g batt" ] || { echo "PSTUB: $*" >&2; exit 97; }\ncat "$STUB_PMSET"\n'
ISTUB = '#!/bin/bash\n[ "$*" = "-r -k AppleClamshellState -d 1" ] || { echo "ISTUB: $*" >&2; exit 97; }\ncat "$STUB_IOREG"\n'

MIN_FREE = 10 * 10**9
SHARED = {}


def pinned_paths(connect):
    text = (HERE / connect).read_text()
    block = text.split('FILES_SHA="', 1)[1].split('"', 1)[0]
    return [l.split()[1] for l in block.splitlines() if l.strip()]


def setUpModule():
    if sys.platform != "darwin" or not os.access("/usr/bin/caffeinate", os.X_OK):
        raise SystemExit("REFUSED: the connects run on macOS only (caffeinate, pmset, ioreg); run this on the laptop")
    free = shutil.disk_usage(tempfile.gettempdir()).free
    if free < MIN_FREE:
        raise SystemExit(f"REFUSED: {free / 1e9:.1f} GB free under {tempfile.gettempdir()}, below 10 GB")
    SHARED["td"] = tempfile.TemporaryDirectory(prefix="o3-connect-harness-")
    t = Path(SHARED["td"].name)
    head = subprocess.run(["git", "-C", str(WT), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    bare, clone = t / "origin.git", t / "clone"
    subprocess.run(["git", "clone", "-q", "--bare", str(WT), str(bare)], check=True)
    subprocess.run(["git", "-C", str(bare), "branch", "-f", "main", head], check=True)
    subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", "-b", "main", str(bare), str(clone)], check=True)
    sparse = sorted({B + "/", *pinned_paths(JOB), *pinned_paths(STAGE)})
    subprocess.run(["git", "-C", str(clone), "sparse-checkout", "set", "--no-cone", *sparse], check=True)
    subprocess.run(["git", "-C", str(clone), "checkout", "-q", "main"], check=True)
    SHARED.update(bare=bare, clone=clone, head=head)


def tearDownModule():
    if "td" in SHARED:
        SHARED["td"].cleanup()


class Rig:
    def __init__(self, scenario=None, cert_hours=4):
        self._td = tempfile.TemporaryDirectory(prefix="o3-connect-case-")
        t = self.t = Path(self._td.name)
        self.clone, self.m = SHARED["clone"], SHARED["head"]
        home = self.home = t / "home"
        (home / ".ssh").mkdir(parents=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(t / "ca")], check=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(home / ".ssh" / "nersc")], check=True)
        validity = f"-5m:+{cert_hours * 60}m" if cert_hours > 0 else "-60m:+20m"
        subprocess.run(["ssh-keygen", "-q", "-s", str(t / "ca"), "-I", "test", "-n", "josephrb", "-V", validity,
                        str(home / ".ssh" / "nersc.pub")], check=True)
        (t / "bin").mkdir()
        for name, body in (("ssh", STUB), ("pmset", PSTUB), ("ioreg", ISTUB)):
            (t / "bin" / name).write_text(body)
            (t / "bin" / name).chmod(0o755)
        (t / "pmset.txt").write_text(PMSET_AC)
        (t / "ioreg.txt").write_text(IOREG_OPEN)
        self.put = t / "put"
        self.put.mkdir()
        self.log = t / "ssh.log"
        self.log.write_text("")
        self.scen = t / "scenario.json"
        base = {"showquota": quota("17.77"), "iris": IRIS_1205, "preflight": preflight(), "stage_out": GOOD_STAGE_OUT,
                "refs": refs_json(), "squeue_j": f"12345|{NAME}|PENDING\n"}
        self.scen.write_text(json.dumps({**base, **(scenario or {})}))
        self.sublog = t / "EAV139_LOG"
        self.out = t / "OUT"

    def set(self, **kw):
        self.scen.write_text(json.dumps({**json.loads(self.scen.read_text()), **kw}))

    def env(self):
        env = dict(os.environ)
        env.update({"PATH": f"{self.t / 'bin'}:{os.environ['PATH']}", "HOME": str(self.home),
                    "STUB_SCENARIO": str(self.scen), "STUB_LOG": str(self.log), "STUB_CLONE": str(self.clone),
                    "STUB_ROOT": ROOT, "STUB_PUT": str(self.put),
                    "EAV139_LOG": str(self.sublog), "EAV139_COV2D_ACK": "TEST-NO-ACK", "EAV139_DIRECTOR_GO": "TEST-NO-GO",
                    "STUB_PMSET": str(self.t / "pmset.txt"), "STUB_IOREG": str(self.t / "ioreg.txt")})
        env.pop("EAV139_EXEMPT_JOBS", None)
        return env

    def cleanup(self):
        self._td.cleanup()

    def run(self, connect, *args):
        env = self.env()
        for tool in ("ssh", "pmset", "ioreg"):
            got = subprocess.run(["bash", "-c", f"command -v {tool}"], capture_output=True, text=True,
                                 env=env).stdout.strip()
            assert got == str(self.t / "bin" / tool), f"{tool} resolves to {got}, not the stub"
        p = subprocess.run(["bash", str(self.clone / B / connect), *args], capture_output=True, text=True, env=env,
                           stdin=subprocess.DEVNULL)
        st = subprocess.run(["git", "-C", str(self.clone), "status", "--porcelain"], capture_output=True, text=True,
                            check=True).stdout
        assert st == "", f"the connect left its checkout dirty: {st[:200]}"
        return p.returncode, p.stdout + p.stderr

    def calls(self):
        return [l for l in self.log.read_text().splitlines() if l.strip()]

    def putfile(self, path):
        return (self.put / path.replace("/", "%")).read_bytes()


class RigCase(unittest.TestCase):
    def make(self, *a, **kw):
        r = Rig(*a, **kw)
        self.addCleanup(r.cleanup)
        return r


def fsha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---------------------------------------------------------------------------------------------------------------- stage
class TestStage(RigCase):
    def stage(self, r, *extra):
        return r.run(STAGE, "stage", str(r.out), r.m, *extra)

    def test_usage_refusals_make_no_call(self):
        r = self.make()
        for args in ([], ["bogus"], ["submit", str(r.out), r.m], ["stage", str(r.out)], ["stage", "rel", r.m],
                     ["stage", str(r.out), "x" * 40], ["stage", str(r.out), r.m, "--force"]):
            rc, _ = r.run(STAGE, *args)
            self.assertEqual(rc, 2, args)
        self.assertEqual(r.calls(), [])

    def test_check_only_makes_no_call(self):
        r = self.make()
        rc, out = self.stage(r, "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertIn("check-only: every local gate passed; no connect made", out)
        self.assertEqual(r.calls(), [])
        self.assertFalse(r.out.exists())

    def test_ack_and_go_required(self):
        r = self.make()
        for var in ("EAV139_COV2D_ACK", "EAV139_DIRECTOR_GO"):
            env = r.env()
            env[var] = ""
            p = subprocess.run(["bash", str(r.clone / B / STAGE), "stage", str(r.out), r.m, "--check-only"],
                               capture_output=True, text=True, env=env)
            self.assertEqual(p.returncode, 3, var)
            self.assertIn(var, p.stdout)
        self.assertEqual(r.calls(), [])

    def test_short_cert_refuses_before_any_call(self):
        r = self.make(cert_hours=1)
        rc, out = self.stage(r)
        self.assertEqual(rc, 4, out)
        self.assertEqual(r.calls(), [])

    def test_good_stage(self):
        r = self.make()
        rc, out = self.stage(r)
        self.assertEqual(rc, 0, out)
        self.assertEqual(sum(1 for l in out.splitlines() if l.startswith("STAGE PASS ")), 1)
        self.assertIn("eav139_order3_stage stage OK", out)
        # the stage script went by stdin, byte for byte, with the six arguments computed here independently
        self.assertEqual(r.putfile("STAGE-STDIN"), (HERE / "eav139_order3_stage.sh").read_bytes())
        want = [ROOT, fsha(HERE / "stage-members.txt"), fsha(HERE / "stage-hpss.sha256"), fsha(HERE / "stage-scratch.tsv"),
                TAR_SHA, HTAR]
        self.assertEqual(r.putfile("STAGE-ARGV").decode().split(), want)
        # the three lists, byte for byte, into stage-in/
        for dst, src in (("members.txt", "stage-members.txt"), ("sums.sha256", "stage-hpss.sha256"),
                         ("scratch.tsv", "stage-scratch.tsv")):
            self.assertEqual(r.putfile(f"{ROOT}/stage-in/{dst}"), (HERE / src).read_bytes(), dst)
        self.assertEqual(json.loads((r.out / "refs.json").read_text())["refs"][0]["copied_from"],
                         json.loads(refs_json())["refs"][0]["copied_from"])

    def test_call_order_and_environments(self):
        r = self.make()
        rc, out = self.stage(r)
        self.assertEqual(rc, 0, out)
        c = r.calls()
        kinds = []
        for x in c:
            k = next(k for k in ("hostname -s;", "showquota", "mkdir -m 700", "cat > ", "bash -s -- ", "refs.json",
                                 "stage.log", "grep -qx") if k in x)
            kinds.append(k)
        self.assertEqual(kinds, ["hostname -s;", "showquota", "mkdir -m 700", "cat > ", "cat > ", "cat > ",
                                 "bash -s -- ", "refs.json", "stage.log", "grep -qx"])
        # hsi reads ~/.netrc: the preflight and the stage run in the LOGIN environment; every other call under env -i
        for x, k in zip(c, kinds):
            self.assertEqual("env -i" in x, k not in ("hostname -s;", "showquota", "bash -s -- "), x)
        # the host is saul (a login node), never a DTN; nothing written outside the job root; no CFS path
        for x in c:
            self.assertIn("saul.nersc.gov", x)
            self.assertNotIn("dtn", x)
            self.assertNotIn("/global/cfs", x)
            for w in re.findall(r"cat > (\S+?)\\?\"", x) + re.findall(r"mkdir -m 700 (\S+?);?\\?\"?(?:\s|$)", x):
                self.assertTrue(w == ROOT or w.startswith(ROOT + "/"), w)

    def test_preflight_not_a_login_node(self):
        for host in ("dtn01", "saul", ""):
            r = self.make({"preflight": preflight(host=host)})
            rc, out = self.stage(r)
            self.assertEqual(rc, 7, (host, out))
            self.assertFalse(any("mkdir -m 700" in x for x in r.calls()))

    def test_preflight_two_login_lines(self):
        r = self.make({"preflight": preflight(extra="login12\n")})
        rc, out = self.stage(r)
        self.assertEqual(rc, 7, out)

    def test_preflight_missing_tool(self):
        r = self.make({"preflight": preflight(extra="NO-TOOL hsi\n"), "preflight_rc": 1})
        rc, out = self.stage(r)
        self.assertEqual(rc, 6, out)
        self.assertFalse(any("mkdir -m 700" in x for x in r.calls()))
        r = self.make({"preflight": preflight(extra="NO-TOOL hsi\n")})       # even if the remote exit were 0
        rc, out = self.stage(r)
        self.assertEqual(rc, 7, out)

    def test_preflight_root_exists(self):
        r = self.make({"preflight": preflight(extra="ROOT-EXISTS\n"), "preflight_rc": 1})
        rc, out = self.stage(r)
        self.assertEqual(rc, 6, out)
        self.assertEqual(len(r.calls()), 1)

    def test_archive_size_or_listing_wrong(self):
        name = HTAR.rsplit("/", 1)[1]
        size = TAR_ROW.split()[4]
        bad = [HSI_LS.replace(TAR_ROW, TAR_ROW.replace(" " + size + " ", " " + str(int(size) - 1) + " ")),
               HSI_LS.replace(TAR_ROW + "\n", ""), HSI_LS + TAR_ROW + "\n",
               "*** hpss_Lstat: No such file or directory [-2: HPSS_ENOENT]\n"]
        for hsi in bad:
            r = self.make({"preflight": preflight(hsi=hsi)})
            rc, out = self.stage(r)
            self.assertEqual(rc, 7, (hsi[:80], out))
            self.assertIn(name, out)
            self.assertFalse(any("mkdir -m 700" in x for x in r.calls()))

    def test_quota_over_refuses_before_mkroot(self):
        r = self.make({"showquota": quota("19.99")})
        rc, out = self.stage(r)
        self.assertEqual(rc, 7, out)
        self.assertFalse(any("mkdir -m 700" in x for x in r.calls()))

    def test_mkroot_failure(self):
        r = self.make({"mkroot_rc": 1})
        rc, out = self.stage(r)
        self.assertEqual(rc, 6, out)
        self.assertFalse(any("cat > " in x or "bash -s" in x for x in r.calls()))

    def test_stage_stop(self):
        r = self.make({"stage_out": "[STOP] the fetched tar is not 3352...\n", "stage_rc": 9})
        rc, out = self.stage(r)
        self.assertEqual(rc, 8, out)
        self.assertIn("[STOP] the fetched tar", (r.out / "STOP-LINES.txt").read_text())
        self.assertTrue((r.out / "refs.json").exists())                   # fetched even on a STOP
        self.assertFalse(any("grep -qx" in x for x in r.calls()))

    def test_stage_nonzero_without_stop_line(self):
        r = self.make({"stage_out": GOOD_STAGE_OUT, "stage_rc": 1})
        rc, out = self.stage(r)
        self.assertEqual(rc, 8, out)

    def test_stage_pass_line_count(self):
        for so in ("done\n", GOOD_STAGE_OUT + GOOD_STAGE_OUT, "STAGE PASSED\n"):
            r = self.make({"stage_out": so})
            rc, out = self.stage(r)
            self.assertEqual(rc, 7, (so, out))

    def test_stage_pass_file_not_pass(self):
        r = self.make({"pass_rc": 1})
        rc, out = self.stage(r)
        self.assertEqual(rc, 7, out)

    def test_refs_not_all_copied(self):
        for refs in (refs_json(7), "", "{}", json.dumps({"refs": json.loads(refs_json())["refs"][:7]})):
            r = self.make({"refs": refs})
            rc, out = self.stage(r)
            self.assertEqual(rc, 7, (refs[:40], out))

    def test_out_exists_refuses(self):
        r = self.make()
        r.out.mkdir()
        rc, out = self.stage(r)
        self.assertEqual(rc, 3, out)
        self.assertEqual(r.calls(), [])


# ------------------------------------------------------------------------------------------------------------ job submit
def reused_independent():
    """The purge-age set, computed here from inputs.json (not from the connect's code)."""
    ps = {x["at"] for x in DOC["inputs"] if x["stage"] == "in-place" and x["at"].startswith("/pscratch/")}
    ps |= {f"{ROOT}/{x['at']}" for x in DOC["inputs"] + list(DOC["cnull"].values()) if x["stage"] in ("hpss", "scratch")}
    return ps


class TestSubmit(RigCase):
    def submit(self, r, *extra):
        return r.run(JOB, "submit", str(r.out), r.m, *extra)

    def test_usage_refusals_make_no_call(self):
        r = self.make()
        for args in ([], ["stage", str(r.out), r.m], ["submit", str(r.out)], ["submit", "rel", r.m],
                     ["fetch", "x", str(r.out), r.m], ["submit", str(r.out), r.m, "--force"]):
            rc, _ = r.run(JOB, *args)
            self.assertEqual(rc, 2, args)
        self.assertEqual(r.calls(), [])

    def test_check_only_makes_no_call(self):
        r = self.make()
        rc, out = self.submit(r, "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertEqual(r.calls(), [])

    def test_good_submit(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        self.assertIn("submitted job 12345", out)
        self.assertEqual(r.sublog.read_text(), f"12345 1800 {NAME}\n")
        self.assertIn(f"SUBMITTED-ROW 12345|{NAME}|PENDING", out)
        sb = r.putfile(f"{ROOT}/{NAME}.sbatch").decode()
        self.assertEqual(sb, (HERE / "eav139_order3.sbatch").read_text().replace("__ROOT__", ROOT))
        self.assertEqual(r.putfile(f"{ROOT}/inputs.json"), (HERE / "inputs.json").read_bytes())
        self.assertIn("#SBATCH -q debug", sb)
        self.assertIn("#SBATCH -t 00:30:00", sb)
        self.assertIn(f"#SBATCH -J {NAME}", sb)

    def test_call_order_and_scope(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        c = r.calls()
        order = ["squeue -h -u", "sacct -X -n -P -u", "showquota", "SYMLINK-COMPONENT", "stat -c", "sbatch --test-only",
                 "git clone", "cat > ", "cat > ", "cat > ", "sha256sum", "timeout 120 iris", "squeue -h -u",
                 "sbatch --parsable", "squeue -h -j"]
        self.assertEqual([next(k for k in order if k in x) for x in c], order)
        for x in c:
            self.assertIn("saul.nersc.gov", x)
            self.assertNotIn("/global/cfs", x)
            for w in re.findall(r"cat > (\S+?)\\?\"", x):
                self.assertTrue(w.startswith(ROOT + "/"), w)
        clone = [x for x in c if "git clone" in x][0]
        # the deploy step first requires the stage's marker and staged/, and that nothing of the job exists yet
        for need in (f"grep -qx 'STAGE PASS' {ROOT}/STAGE-PASS.txt", f"test -d {ROOT}/staged",
                     "for x in deploy inputs.json gen5d gen5d_fluxfix eav139_order3.sbatch",
                     f"MINERvA-OmniFold.git {ROOT}/deploy"):
            self.assertIn(need, clone)
        self.assertLess(clone.index("STAGE PASS"), clone.index("git clone"))

    def test_purge_listing_names_exactly_the_reused_inputs(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        st = [x for x in r.calls() if "stat -c" in x][0]
        got = set(st.split("stat -c '%X %s %n'", 1)[1].rstrip('"').split())
        self.assertEqual(got, reused_independent())
        self.assertEqual(len(got), sum(1 for x in DOC["inputs"] + list(DOC["cnull"].values())
                                       if x["stage"] in ("hpss", "scratch")) + 1)
        sym = [x for x in r.calls() if "SYMLINK-COMPONENT" in x][0]
        for p in (ROOT, f"{ROOT}/STAGE-PASS.txt", f"{ROOT}/staged"):
            self.assertIn(" " + p + " ", " " + sym.split("for p in ", 1)[1].split("; do", 1)[0] + " ")

    def test_purge_margin_refuses(self):
        r = self.make({"atime_age_days": 49})
        rc, out = self.submit(r)
        self.assertEqual(rc, 7, out)
        self.assertIn("STAGE FIRST", out)
        self.assertFalse(any("git clone" in x for x in r.calls()))
        r = self.make({"atime_age_days": 48})
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)

    def test_fence(self):
        r = self.make({"squeue": "999|eav139_order3_stage|RUNNING\n"})
        rc, out = self.submit(r)
        self.assertEqual(rc, 5, out)
        self.assertEqual(len(r.calls()), 1)
        r = self.make({"sacct_user": "777|eav139_order3|COMPLETED\n"})
        rc, out = self.submit(r)
        self.assertEqual(rc, 5, out)
        r = self.make({"squeue2": "888|other|PENDING\n"})                   # the re-check right before sbatch
        rc, out = self.submit(r)
        self.assertEqual(rc, 5, out)
        self.assertFalse(any("sbatch --parsable" in x for x in r.calls()))

    def test_canonical_refuses(self):
        r = self.make({"canonical_out": f"MISSING {ROOT}/STAGE-PASS.txt\n", "canonical_rc": 1})
        rc, out = self.submit(r)
        self.assertEqual(rc, 7, out)
        self.assertFalse(any("git clone" in x for x in r.calls()))

    def test_deploy_check_failure(self):
        r = self.make({"deploy_rc": 1})
        rc, out = self.submit(r)
        self.assertEqual(rc, 6, out)
        self.assertFalse(any("cat > " in x or "sbatch --parsable" in x for x in r.calls()))

    def test_remote_digest_mismatch(self):
        for bad in ("inputs.json", "eav139_order3_build.py", f"{NAME}.sbatch", "gen_to_xsec5d.py"):
            r = self.make({"corrupt_sha": bad})
            rc, out = self.submit(r)
            self.assertEqual(rc, 7, (bad, out))
            self.assertFalse(any("sbatch --parsable" in x for x in r.calls()))

    def test_remote_sha_covers_every_pinned_file(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        sha = [x for x in r.calls() if "sha256sum" in x][0].split("sha256sum", 1)[1].rstrip('"').split()
        self.assertEqual(sorted(sha), sorted(pinned_paths(JOB) + [f"{ROOT}/{NAME}.sbatch", f"{ROOT}/inputs.json"]))

    def test_puts_refuse_existing_files(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        puts = [x for x in r.calls() if "cat > " in x]
        self.assertEqual(len(puts), 3)
        for x in puts:
            self.assertIn("set -eC;", x)                      # noclobber on the remote: no put overwrites
        inp = [x for x in puts if x.rstrip('"').endswith("/inputs.json")]
        self.assertEqual(len(inp), 1)
        self.assertIn(f"test ! -e {ROOT}/inputs.json; cat > {ROOT}/inputs.json", inp[0])

    def test_quota_over(self):
        r = self.make({"showquota": quota("19.99")})
        rc, out = self.submit(r)
        self.assertEqual(rc, 7, out)


# ------------------------------------------------------------------------------------------------------------- job fetch
def load_driver():
    s = importlib.util.spec_from_file_location("o3drv", HERE / "eav139_order3_build.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def make_tar(path, members):
    with tarfile.open(path, "w") as t:
        for name, data in members.items():
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            t.addfile(ti, io.BytesIO(data))


PASS_LINES = ["VERIFY before OK n=123", "C-NULL PASS p1 a supp b t", "FLATTEN 139 OK t", "BUILD OK products=0",
              "VERIFY after OK n=123", "ORDER3 PASS end t"]


def fetch_scenario(rig, qos="debug", job_out=None, drop_product=False, dirty=None, phi_bad=False, extra=None,
                   drop=None, state="COMPLETED"):
    drv = load_driver()
    n = len(DOC["inputs"]) + len(DOC["cnull"])
    clean = {"tag": "x", "n": n, "bad": [], "rows": [{"want": "a", "got": "a"}] * n}
    want = sorted(o for _n, _k, _p, outs in drv.plan(DOC, ROOT, ROOT + "/deploy") for o in outs if o.endswith(".npz"))
    phi = drv.entry(DOC, "phi_t (recorded; copied, never rebuilt)")["sha256"]
    prods = [{"path": p, "sha256": (phi if p.endswith("/phi_t.npz") and not phi_bad else "c" * 64)} for p in want]
    if drop_product:
        prods = prods[1:]
    members = {"./verify-before.json": json.dumps(clean).encode(),
               "./verify-after.json": json.dumps(dirty if dirty is not None else clean).encode(),
               "./order3-receipt.json": json.dumps({"products": prods}).encode(),
               "./STAGE-PASS.txt": b"STAGE PASS\n", "./stage/stage.log": b"log\n", "./gen5d/build.log": b"b\n"}
    if drop:
        members.pop(drop)
    members.update(extra or {})
    tar = rig.t / "out.tar"
    make_tar(tar, members)
    rig.sublog.write_text(f"12345 1800 {NAME}\n")
    lines = PASS_LINES if job_out is None else job_out
    return {"job_row": f"12345|{NAME}|{state}|0:0|600|billing=256,cpu=256,mem=487802M,node=1|{qos}|m3246|10G\n",
            "steps_rows": "12345.batch|10G|12G|600\n", "job_out": "\n".join(lines) + "\n", "tar": str(tar)}, len(want)


class TestFetch(RigCase):
    def fetch(self, r, **kw):
        sc, nwant = fetch_scenario(r, **kw)
        r.set(**sc)
        rc, out = r.run(JOB, "fetch", "12345", str(r.out), r.m)
        return rc, out, nwant

    def test_good_fetch(self):
        r = self.make()
        rc, out, nwant = self.fetch(r)
        self.assertEqual(rc, 0, out)
        self.assertIn(f"EVIDENCE OK: {nwant} products, {nwant} planned", out)
        self.assertTrue((r.out / "out" / "order3-receipt.json").is_file())
        tarcall = [x for x in r.calls() if "tar --null" in x][0]
        self.assertNotIn("staged", tarcall.split("for d in ", 1)[1].split("; do", 1)[0])
        self.assertNotIn("deploy", tarcall)

    def test_unlogged_job_makes_no_call(self):
        r = self.make()
        rc, out = r.run(JOB, "fetch", "12345", str(r.out), r.m)
        self.assertEqual(rc, 3, out)
        self.assertEqual(r.calls(), [])

    def test_stop_line(self):
        r = self.make()
        rc, out, _ = self.fetch(r, job_out=PASS_LINES[:2] + ["[STOP] C-ORIGINALS: open /pscratch/x"])
        self.assertEqual(rc, 8, out)
        self.assertIn("C-ORIGINALS", (r.out / "STOP-LINES.txt").read_text())

    def test_wrong_qos_or_state(self):
        for kw in ({"qos": "regular_1"}, {"state": "FAILED"}):
            r = self.make()
            rc, out, _ = self.fetch(r, **kw)
            self.assertEqual(rc, 7, (kw, out))

    def test_pass_lines_exactly_once(self):
        for i in range(len(PASS_LINES)):
            for lines in (PASS_LINES[:i] + PASS_LINES[i + 1:], PASS_LINES + [PASS_LINES[i]]):
                r = self.make()
                rc, out, _ = self.fetch(r, job_out=lines)
                self.assertEqual(rc, 7, (i, out))

    def test_missing_product(self):
        r = self.make()
        rc, out, _ = self.fetch(r, drop_product=True)
        self.assertEqual(rc, 7, out)
        self.assertIn("planned product", out)

    def test_phi_t_digest(self):
        r = self.make()
        rc, out, _ = self.fetch(r, phi_bad=True)
        self.assertEqual(rc, 7, out)
        self.assertIn("phi_t", out)

    def test_verify_not_clean(self):
        n = len(DOC["inputs"]) + len(DOC["cnull"])
        for dirty in ({"n": n, "bad": ["x"], "rows": [{"want": "a", "got": "a"}] * n},
                      {"n": n - 1, "bad": [], "rows": [{"want": "a", "got": "a"}] * (n - 1)},
                      {"n": n, "bad": [], "rows": [{"want": "a", "got": "b"}] + [{"want": "a", "got": "a"}] * (n - 1)},
                      []):
            r = self.make()
            rc, out, _ = self.fetch(r, dirty=dirty)
            self.assertEqual(rc, 7, (str(dirty)[:60], out))
        r = self.make()
        rc, out, _ = self.fetch(r, drop="./verify-before.json")
        self.assertEqual(rc, 7, out)

    def test_tar_members_refused(self):
        for bad in ("./staged/x.txt", "./deploy/README.md", "./gen5d/a.npz", "./gen5d_fluxfix/b.root", "./x.txt",
                    "../x", "/etc/x", "./gen5d/../../x"):
            r = self.make()
            rc, out, _ = self.fetch(r, extra={bad: b"x"})
            self.assertEqual(rc, 7, (bad, out))
            self.assertIn("REFUSED: tar member", out)


# ------------------------------------------------------------------------------------------------------- derived diffs
def load_generator():
    s = importlib.util.spec_from_file_location("o3gen", HERE / "make_connect_order3.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


# the first template line of every replaced block, in template order (a new replacement must be added here)
COMMON_PINS = ["B=docs/orchestration/state/v2-20261130/eavail139/binding3", "ROOT=/pscratch/sd/j/josephrb/eav139-b3-p2",
               "NAME=__NAME__", 'CONFIGS="__CONFIGS__"', "# every binding file the job reads, with its sha256",
               'FILES_SHA="__FILES_SHA__"', "SBT=$R/$B/eavail139_b3p.sbatch.template"]
PINNED_BLOCKS = {
    JOB: ["#!/bin/bash", *COMMON_PINS, 'echo "local gates passed: P job',
          "  # pscratch inputs only: every CFS source is excluded here and opened by literal path on compute (AMENDMENT 1)",
          "  # the purge-age listing (binding 3 condition (b)): stat-only atimes of every REUSED input",
          '  sed -e "s|__FILES_LIST_SHA__|$FL_SHA|g"', "  EPS=$(cd \"$R\" && python3 -I -B -c '",
          "  CODE=$(cd \"$R\" && python3 -I -B -c '", '  ssh_live "$HOST" "${RB[*]} \\"set -e; cd $ROOT/deploy; sha256sum',
          "  (cd \"$R\" && python3 -I -B -c '", '  echo "$jid" > "$OUT/jobid.txt"',
          "  # small files only: each family's out/ and stage/ regular files",
          '    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] in ("regular", "regular_1")',
          "  for c in $CONFIGS; do"],
    STAGE: ["#!/bin/bash", 'case "$MODE" in', *COMMON_PINS,
            "LOG=${EAV139_LOG:?EAV139_LOG (the submission log) is required}",
            '[ ! -L "$LOG" ] || refuse 3 "the submission log is a symlink"', 'echo "local gates passed: P job',
            'NEED=1800; [ "$MODE" = submit ] && NEED=7200', 'case "$MODE" in'],
}


class TestDerivedDiffs(unittest.TestCase):
    def setUp(self):
        self.gen = load_generator()
        self.tmpl = self.gen.TEMPLATE.read_text().split("\n")

    def test_check_reports_ok(self):
        p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "make_connect_order3.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual((p.returncode, p.stdout.strip()), (0, "connects: OK"), p.stdout + p.stderr)

    def test_kept_lines_byte_for_byte_in_order(self):
        for name, blocks in self.gen.OUTPUTS.items():
            text, spans = self.gen.build_one(blocks())
            self.assertEqual(text, (HERE / name).read_text(), name)
            spans = sorted(spans)
            kept, prev = [], 0
            for i, j in spans:
                kept.append(self.tmpl[prev:i])
                prev = j + 1
            kept.append(self.tmpl[prev:])
            out = text.split("\n")
            pos = 0
            for seg in kept:                             # each kept segment appears whole, after the previous one
                if not seg:
                    continue
                k = next((k for k in range(pos, len(out) - len(seg) + 1) if out[k:k + len(seg)] == seg), None)
                self.assertIsNotNone(k, f"{name}: kept template lines from {seg[0]!r} are not in the output in order")
                pos = k + len(seg)
            nkept = sum(len(s) for s in kept)
            self.assertGreaterEqual(nkept, 100, name)     # the reviewed gates survive (stage 105, job more)

    def test_blocks_are_the_pinned_list(self):
        for name, blocks in self.gen.OUTPUTS.items():
            _, spans = self.gen.build_one(blocks())
            firsts = [self.tmpl[i] for i, _ in sorted(spans)]
            pins = PINNED_BLOCKS[name]
            self.assertEqual(len(firsts), len(pins), (name, firsts))
            for got, pin in zip(firsts, pins):
                self.assertTrue(got.startswith(pin), (name, got, pin))

    def test_shared_gates_are_the_templates(self):
        """the local-gate, power, cert and caffeinate code of both connects is the template's own lines"""
        blocks = [("# --- local gates: every binding file at its filled sha",
                   'git -C "$D" merge-base --is-ancestor "$M" origin/main || refuse 3 "M is not on origin/main"'),
                  ('ACK=${EAV139_COV2D_ACK-}', 'done'),
                  ("# --- power (D1; the director's rule for new connects, 2026-12-03): AC power, OR battery >= 40% with the lid open",
                   'echo "$POWER"'),
                  ('left=$(set -o pipefail; TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -B -c \'',
                   '    || refuse 4 "the NERSC cert could not be read"'),
                  ('[ "$left" -gt "$NEED" ] 2>/dev/null || refuse 4 "the NERSC cert has under $NEED s left ($left)"',
                   '    > "$OUT/code.txt" || refuse 3 "code.txt"')]
        for first, last in blocks:
            q = self.gen.template_block(first, last)
            self.assertGreater(q.count("\n"), 0, first)
            for name in (JOB, STAGE):
                self.assertIn(q, (HERE / name).read_text(), (name, first))

    def test_the_stage_quota_block_is_verbatim(self):
        gen = self.gen
        q = gen.template_block("""  ssh_live "$HOST" 'showquota' < /dev/null > "$OUT/showquota.txt" 2>&1 || refuse 6 "showquota failed\"""",
                               """  echo "$(cat "$OUT/quota.txt")\"""")
        self.assertIn(q, (HERE / STAGE).read_text())
        self.assertIn(q, (HERE / JOB).read_text())


if __name__ == "__main__":
    unittest.main(verbosity=1)
