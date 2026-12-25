#!/usr/bin/env python3
"""Harness for the two generated order 3 connects (eav139_order3_stage_connect.sh, eav139_order3_connect.sh). No NERSC:
every case runs the REAL connect from a sparse clone whose origin is a local bare repository, with a throwaway SSH CA
cert as the NERSC cert, recorded pmset/ioreg texts behind stub `pmset`/`ioreg`, and a stub `ssh` first on PATH that
answers each remote call from a scenario file. The stub computes the remote sha256s from the clone and from the bytes
the connect actually wrote (`cat > ...`), so the digest checks run for real. Each case first asserts that ssh, pmset
and ioreg resolve to the stubs.

Two hosts (order3 portability, the director's ruling 2026-12-14): macOS (the laptop: /usr/bin/caffeinate, and pmset/ioreg
behind the recorded-text stubs) and a Linux fleet host listed in the committed docs/orchestration/fleet-hosts.txt with
no battery (the rendered fleet power predicate's own terms). On Linux the pmset/ioreg stubs only record that they were
run and fail (caffeinate gets one too); every case asserts that nothing ran them. TestPortability adds an strace
execve trace of full runs (failed attempts included, with a control), a refusal run on a host the allowlist
excludes, and the AWAKE block itself.

    python3 -I -B test_connect_order3.py        (needs git, ssh-keygen, shasum; on macOS also /usr/bin/caffeinate)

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
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = "docs/orchestration/state/v2-20261130/eavail139/binding-order3"
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
ROOT = "/pscratch/sd/j/josephrb/eav139-order3-20261215"
JOB, STAGE = "eav139_order3_connect.sh", "eav139_order3_stage_connect.sh"
NAME = "eav139_order3"
B3 = HERE.parent / "binding3"
DOC = json.loads((HERE / "inputs.json").read_text())
HTAR = DOC["tar"]["hpss_path"]
TAR_SHA = DOC["tar"]["sha256"]

STUB = textwrap.dedent(r'''
    #!/usr/bin/env python3
    import hashlib, json, os, re, sys
    sc = json.load(open(os.environ["STUB_SCENARIO"]))
    cmd = " ".join(sys.argv[1:])
    with open(os.environ["STUB_LOG"], "a") as f:
        f.write(cmd.replace("\n", "\\n") + "\n")
    def out(s, rc=0):
        sys.stdout.write(s); sys.stdout.flush(); sys.exit(rc)
    clone, root, put = os.environ["STUB_CLONE"], os.environ["STUB_ROOT"], os.environ["STUB_PUT"]
    if "bash -s -- preflight " in cmd:                        # the preflight script, by stdin
        open(os.path.join(put, "PREFLIGHT-STDIN"), "wb").write(sys.stdin.buffer.read())
        open(os.path.join(put, "PREFLIGHT-ARGV"), "w").write(cmd.split("bash -s -- ", 1)[1])
        sys.stderr.write(sc.get("preflight_err", ""))
        out(sc["preflight"], sc.get("preflight_rc", 0))
    if "bash -s -- " in cmd:                                  # the stage script, by stdin
        data = sys.stdin.buffer.read()
        open(os.path.join(put, "STAGE-STDIN"), "wb").write(data)
        open(os.path.join(put, "STAGE-ARGV"), "w").write(cmd.split("bash -s -- ", 1)[1])
        sys.stderr.write(sc.get("stage_err", ""))
        out(sc.get("stage_out", ""), sc.get("stage_rc", 0))
    if "squeue -h -j " in cmd:
        out(sc.get("squeue_j", ""))
    if "squeue --all -h -u josephrb" in cmd or "squeue -h -u josephrb" in cmd:
        n = sum(1 for l in open(os.environ["STUB_LOG"]) if " -h -u josephrb" in l and "squeue" in l)   # this call included
        hidden = sc.get("squeue_hidden", "") if "--all" in cmd else ""    # a hidden-partition job: listed only under --all
        out(hidden + (sc.get("squeue2", sc.get("squeue", "")) if n >= 2 else sc.get("squeue", "")))
    if "sacct -X -n -P -u josephrb" in cmd:
        out(sc.get("sacct_user", ""))
    if cmd.endswith("showquota"):
        out(sc["showquota"])
    if cmd.endswith("timeout 120 iris"):
        out(sc["iris"])
    if "cd " + root + " && stat -c '%F|%h|%s|%n' -- " in cmd:   # the fetch's remote stat of the products
        paths = cmd.split("-- ", 1)[1].rstrip('"').split()
        rs = sc.get("remote_stat", {})
        out("".join(rs.get(p, f"regular file|1|{sc.get('remote_sizes', {}).get(p, 1000)}|{p}") + "\n" for p in paths))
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
    if "cd " + root + " && sha256sum -- " in cmd:             # the fetch's remote re-hash of the products
        paths = cmd.split("sha256sum -- ", 1)[1].rstrip('"').split()
        rs = sc.get("remote_sums", {})
        out("".join(f"{rs.get(p, '0' * 64)}  {p}\n" for p in paths), sc.get("remote_sums_rc", 0))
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
    if re.search(r"sacct -X -n -P -j \d+ -o JobID,JobName,State(?!,)", cmd):          # the template's reg_row (P rev 3, guard rev 13)
        out(sc.get("reg_rows", "12345|" + sc["name"] + "|PENDING\n"), sc.get("reg_rc", 0))
    if "sacct -X -n -P -j" in cmd:
        out(sc.get("job_row", ""))
    if "sacct -n -P -j" in cmd:
        out(sc.get("steps_rows", ""))
    if "/job-" in cmd and ".out" in cmd and "cat " in cmd:
        out(sc.get("job_out", ""))
    if "/job-" in cmd and ".err" in cmd and "cat " in cmd:
        out(sc.get("job_err", ""))
    if "tar --null" in cmd:
        sys.stdout.buffer.write(open(sc["tar"], "rb").read()); sys.exit(0)
    if "/stage/refs.json" in cmd:
        out(sc.get("refs", ""), sc.get("refs_rc", 0))
    if "/stage/stage.log" in cmd:
        out(sc.get("stage_log", "log\n"), sc.get("stage_log_rc", 0))
    if "test -f " + root + "/STAGE-PASS.txt" in cmd:
        out(sc.get("pass_file", "STAGE PASS\n"), sc.get("pass_rc", 0))
    if "cmp -s - " + root + "/STAGE-PASS.txt" in cmd:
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


TOOLS = {"hsi": "/usr/bin/hsi", "tar": "/usr/bin/tar", "sha256sum": "/usr/bin/sha256sum", "stat": "/usr/bin/stat",
         "find": "/usr/bin/find", "readlink": "/usr/bin/readlink", "/usr/bin/python3": "/usr/bin/python3"}


def preflight(host="login07", hsi=None, extra="", tools=None, host_rc=0, tarv="tar (GNU tar) 1.34", tarv_rc=0,
              hsi_rc=0, ancestor="OK", root="ABSENT", end=True):
    """The preflight script's tagged lines, in its order (the HSI lines are the 12-06 receipt's hsi-ls-after.txt)."""
    tl = "".join(f"TOOL {n} {q}\n" for n, q in (TOOLS if tools is None else tools).items())
    hl = "".join(f"HSI {l}\n" for l in (HSI_LS if hsi is None else hsi).splitlines())
    return (f"HOST-RC {host_rc}\nHOST {host}\n{tl}TARV-RC {tarv_rc}\nTARV {tarv}\nHSI-RC {hsi_rc}\n{hl}"
            f"ANCESTOR {ancestor}\nROOT {root}\n{extra}" + ("PREFLIGHT-END\n" if end else ""))


def refs_json(n_copied=8):
    rows = []
    for i, line in enumerate((HERE / "stage-scratch.tsv").read_text().splitlines()):
        want, at, *srcs = line.split("\t")
        t = {"src": srcs[0], "size": 1, "atime_age_days": 3.0}
        row = {"at": at, "want": want, "tried": [t]}
        if i < n_copied:
            t["result"], t["sha256"], row["copied_from"] = "copied", want, srcs[0]
        else:
            t["result"] = "missing"
        rows.append(row)
    return json.dumps({"schema": "eav139-order3-refs/1", "refs": rows})


GOOD_STAGE_OUT = f"[stage] ...\nSTAGE PASS 2026-12-13T01:00:00Z members=111 refs=8 tar={TAR_SHA}\n"

DARWIN, LINUX = sys.platform == "darwin", sys.platform.startswith("linux")
# Linux: a stub that only records that it ran (any run is a defect: no Linux path may exec pmset or ioreg) and fails
MSTUB = '#!/bin/bash\necho "$(basename "$0") $*" >> "$STUB_MARK"\nexit 97\n'
PSTUB = '#!/bin/bash\n[ "$*" = "-g batt" ] || { echo "PSTUB: $*" >&2; exit 97; }\ncat "$STUB_PMSET"\n'
ISTUB = '#!/bin/bash\n[ "$*" = "-r -k AppleClamshellState -d 1" ] || { echo "ISTUB: $*" >&2; exit 97; }\ncat "$STUB_IOREG"\n'

STRACE = shutil.which("strace", path="/usr/bin:/bin")
PREDICATE = "docs/orchestration/fleet-power/power_linux.sh"


def predicate(repo_dir):
    """Source the fleet power predicate helper AS COMMITTED at repo_dir's HEAD (read 8 #6: never the working file), with
    PP_REPO=repo_dir; its status propagates. Returns (rc, the one 'PP-POWER <power>' value or None, all output)."""
    blob = subprocess.run(["/usr/bin/env", "-i", "PATH=/usr/bin:/bin", "git", "--no-replace-objects", "-C", str(repo_dir),
                           "show", "HEAD:" + PREDICATE], capture_output=True, text=True)
    if blob.returncode != 0 or not blob.stdout:
        return blob.returncode or 1, None, blob.stderr
    with tempfile.TemporaryDirectory(prefix="o3-pred-") as td:
        h = Path(td) / "power_linux.sh"
        h.write_text(blob.stdout)
        p = subprocess.run(["/bin/bash", "--noprofile", "--norc", "-c",
                            'set -u; PP_REPO=$1; . "$2" || exit $?; echo "PP-POWER $power"', "x", str(repo_dir), str(h)],
                           capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"}, stdin=subprocess.DEVNULL)
    vals = re.findall(r"^PP-POWER (fleet \S+)$", p.stdout, re.M)
    return p.returncode, (vals[0] if p.returncode == 0 and len(vals) == 1 else None), p.stdout + p.stderr


def strace_argv(trace):
    """strace for a traced run: one file per process (no split records), strings hex-escaped (exact paths), execve
    AND execveat, and egress denied for the whole tree: connect/sendto/sendmsg fail ENETUNREACH (the director accepted
    this as the stand-in for a network namespace, which this host cannot create: unshare -rn is not permitted)."""
    return [STRACE, "-f", "-ff", "-qq", "-xx", "-e", "trace=execve,execveat,connect,sendto,sendmsg",
            "-e", "inject=connect,sendto,sendmsg:error=ENETUNREACH", "-o", str(trace)]


MIN_FREE = 10 * 10**9
SHARED = {}


def pinned_paths(connect):
    text = (HERE / connect).read_text()
    block = text.split('FILES_SHA="', 1)[1].split('"', 1)[0]
    return [l.split()[1] for l in block.splitlines() if l.strip()]


def setUpModule():
    raise unittest.SkipTest("the connects are retired (the director, STOP-FILE-1223, 2026-12-23) and refuse on line 2; "
                            "test_retired.py in binding-order3 checks that. These cases ran on the live bytes: "
                            "git show 3ead892a8f92452cc28d42a94d9d0706770ac597")
    if DARWIN:
        if not os.access("/usr/bin/caffeinate", os.X_OK):
            raise SystemExit("REFUSED: macOS without /usr/bin/caffeinate")
    elif LINUX:                 # read 7 (#6): the committed predicate helper itself decides, on this checkout's HEAD
        rc, power, text = predicate(HERE)
        if power is None:
            raise SystemExit(f"REFUSED: not a fleet host by the committed predicate (rc {rc}): " + text[-300:])
        if STRACE is None:
            raise SystemExit("REFUSED: Linux runs need strace (TestPortability's exec trace)")
    else:
        raise SystemExit(f"REFUSED: unsupported platform {sys.platform}")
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
        stubs = [("ssh", STUB), ("pmset", PSTUB if DARWIN else MSTUB), ("ioreg", ISTUB if DARWIN else MSTUB)]
        if not DARWIN:
            stubs.append(("caffeinate", MSTUB))
        for name, body in stubs:
            (t / "bin" / name).write_text(body)
            (t / "bin" / name).chmod(0o755)
        self.mark = t / "exec-marks"
        (t / "pmset.txt").write_text(PMSET_AC)
        (t / "ioreg.txt").write_text(IOREG_OPEN)
        self.put = t / "put"
        self.put.mkdir()
        self.log = t / "ssh.log"
        self.log.write_text("")
        self.scen = t / "scenario.json"
        base = {"showquota": quota("17.77"), "iris": IRIS_1205, "preflight": preflight(), "stage_out": GOOD_STAGE_OUT,
                "refs": refs_json(), "name": NAME}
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
                    "STUB_PMSET": str(self.t / "pmset.txt"), "STUB_IOREG": str(self.t / "ioreg.txt"),
                    "STUB_MARK": str(self.mark)})
        env.pop("EAV139_EXEMPT_JOBS", None)
        env.pop("POWER", None)
        env.update(getattr(self, "extra_env", {}))         # read 8 #8: a case may plant an inherited POWER
        if getattr(self, "exempt", None) is not None:     # KI 120 cases set the cov2d ack's exemption list
            env["EAV139_EXEMPT_JOBS"] = self.exempt
        return env

    def cleanup(self):
        self._td.cleanup()

    def run(self, connect, *args, trace=None):
        env = self.env()
        for tool in ("ssh", "pmset", "ioreg"):
            got = subprocess.run(["bash", "-c", f"command -v {tool}"], capture_output=True, text=True,
                                 env=env).stdout.strip()
            assert got == str(self.t / "bin" / tool), f"{tool} resolves to {got}, not the stub"
        if trace is not None:   # reads 7/8 (#1, #2): every exec of the run and its descendants, egress denied
            p = subprocess.run(strace_argv(trace) + ["bash", str(self.clone / B / connect), *args], capture_output=True,
                               text=True, env=env, stdin=subprocess.DEVNULL)
        else:
            p = subprocess.run(["bash", str(self.clone / B / connect), *args], capture_output=True, text=True, env=env,
                               stdin=subprocess.DEVNULL)
        st = subprocess.run(["git", "-C", str(self.clone), "status", "--porcelain"], capture_output=True, text=True,
                            check=True).stdout
        assert st == "", f"the connect left its checkout dirty: {st[:200]}"
        if not DARWIN:          # order3 portability: no Linux run, in any case, may exec pmset or ioreg
            assert not self.mark.exists(), f"a Linux run executed a macOS tool: {self.mark.read_text()[:200]}"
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

    def test_exemptions_refused(self):
        r = self.make()
        env = r.env()
        env["EAV139_EXEMPT_JOBS"] = "123:other_job"
        p = subprocess.run(["bash", str(r.clone / B / STAGE), "stage", str(r.out), r.m, "--check-only"],
                           capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 3, p.stdout)
        self.assertIn("EAV139_EXEMPT_JOBS is set", p.stdout)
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
            k = next(k for k in ("bash -s -- preflight", "showquota", "mkdir -m 700", "cat > ", "bash -s -- ", "refs.json",
                                 "stage.log", "STAGE-PASS.txt") if k in x)
            kinds.append(k)
        self.assertEqual(kinds, ["bash -s -- preflight", "showquota", "mkdir -m 700", "cat > ", "cat > ", "cat > ",
                                 "bash -s -- ", "refs.json", "stage.log", "STAGE-PASS.txt"])
        runs = [x for x in c if "bash -s -- " in x]                # read 2: no startup file runs before the script
        self.assertEqual(len(runs), 2)
        for x in runs:
            self.assertIn("saul.nersc.gov env -u BASH_ENV -u ENV bash -s -- ", x)
        # hsi reads ~/.netrc: the preflight and the stage run in the LOGIN environment; every other call under env -i
        for x, k in zip(c, kinds):
            self.assertEqual("env -i" in x, k not in ("bash -s -- preflight", "showquota", "bash -s -- "), x)
        # the preflight script writes nothing: no redirection to a file, no mkdir/rm/cp/mv/touch/get
        pre = r.putfile("PREFLIGHT-STDIN").decode()
        self.assertEqual(r.putfile("PREFLIGHT-ARGV").decode().split(), ["preflight", HTAR, ROOT])
        self.assertNotRegex(pre, r"(?<![0-9&<])>(?!&)|\b(mkdir|rm|cp|mv|touch|ln|get|put)\b")
        self.assertFalse(any("mkdir -p" in x for x in c), c)          # never -p (read 2: MKROOT_P passed by inspection)
        # the host is saul (a login node), never a DTN; nothing written outside the job root; no CFS path
        for x in c:
            self.assertIn("saul.nersc.gov", x)
            self.assertNotIn("dtn", x)
            self.assertNotIn("/global/cfs", x)
            for w in re.findall(r"cat > (\S+?)\\?\"", x) + re.findall(r"mkdir -m 700 (\S+?);?\\?\"?(?:\s|$)", x):
                self.assertTrue(w == ROOT or w.startswith(ROOT + "/"), w)

    def assert_preflight_refuses(self, scen, rc=7, why=None):
        r = self.make(scen)
        got, out = self.stage(r)
        self.assertEqual(got, rc, (scen, out))
        if why:
            self.assertIn(why, out)
        self.assertEqual(len(r.calls()), 1, r.calls())          # nothing after the preflight
        return out

    def test_preflight_not_a_login_node(self):
        for host in ("dtn01", "saul", "", "login1", "xlogin07"):
            self.assert_preflight_refuses({"preflight": preflight(host=host)}, why="not a login node")

    def test_preflight_each_status_is_checked(self):
        # read 1: a failed hostname, tar --version or hsi ls refuses even when its output looks right
        for kw, why in (({"host_rc": 1}, "hostname failed"), ({"tarv_rc": 2}, "not GNU tar"),
                        ({"hsi_rc": 64}, "hsi ls failed")):
            self.assert_preflight_refuses({"preflight": preflight(**kw)}, why=why)

    def test_preflight_tools(self):
        for t, why in (({**TOOLS, "hsi": "/usr/local/bin/hsi"}, "recorded path"),
                       ({**TOOLS, "hsi": "NONE"}, "not a file path"),
                       ({**TOOLS, "tar": "tar"}, "not a file path"),              # a function or an alias
                       ({k: v for k, v in TOOLS.items() if k != "find"}, "missing")):
            self.assert_preflight_refuses({"preflight": preflight(tools=t)}, why=why)
        self.assert_preflight_refuses({"preflight": preflight(tarv="tar (bsdtar) 3.5.2")}, why="not GNU tar")

    def test_preflight_lines_are_exact(self):
        for extra in ("login12\n", "HOST login12\n", "NO-TOOL hsi\n", "TOOL hsi /usr/bin/hsi\n", "ROOT ABSENT\n"):
            self.assert_preflight_refuses({"preflight": preflight(extra=extra)})
        self.assert_preflight_refuses({"preflight": preflight(end=False)}, why="did not reach its end")
        self.assert_preflight_refuses({"preflight": preflight(), "preflight_rc": 1}, rc=6)

    def test_preflight_root_and_ancestors(self):
        self.assert_preflight_refuses({"preflight": preflight(root="EXISTS")}, why="the job root exists")
        self.assert_preflight_refuses({"preflight": preflight(ancestor="LINK /pscratch/sd/j")}, why="symlink")

    def test_preflight_stderr_is_kept_apart(self):
        r = self.make({"preflight_err": "Warning: Permanently added 'saul.nersc.gov' to the list of known hosts.\n"})
        rc, out = self.stage(r)
        self.assertEqual(rc, 0, out)
        self.assertIn("Permanently added", (r.out / "preflight.err").read_text())

    def test_the_archive_row_must_sit_under_its_directory(self):
        d = HTAR.rsplit("/", 1)[0]
        hsi = f"/home/j/josephrb/other:\n{TAR_ROW}\n{d}:\n-rw-r-----    1 josephrb  josephrb  10 Dec  6 09:31 x.tar\n"
        self.assert_preflight_refuses({"preflight": preflight(hsi=hsi)}, why=HTAR.rsplit("/", 1)[1])
        # read 3: a bare basename right under the heading, and the valid row under another heading
        hsi = f"{d}:\n{HTAR.rsplit('/', 1)[1]}\n/home/j/josephrb/other:\n{TAR_ROW}\n"
        self.assert_preflight_refuses({"preflight": preflight(hsi=hsi)}, why=HTAR.rsplit("/", 1)[1])

    def test_archive_size_or_listing_wrong(self):
        name = HTAR.rsplit("/", 1)[1]
        size = TAR_ROW.split()[4]
        d = HTAR.rsplit("/", 1)[0]
        bad = [HSI_LS.replace(TAR_ROW, TAR_ROW.replace(" " + size + " ", " " + str(int(size) - 1) + " ")),
               HSI_LS.replace(TAR_ROW + "\n", ""), HSI_LS + TAR_ROW + "\n",
               HSI_LS.replace(TAR_ROW, "d" + TAR_ROW[1:]),                           # not a regular file
               HSI_LS.replace(d + ":", d + "-other:"),                               # another directory
               "*** hpss_Lstat: No such file or directory [-2: HPSS_ENOENT]\n"]
        for hsi in bad:
            out = self.assert_preflight_refuses({"preflight": preflight(hsi=hsi)})
            self.assertIn(name, out)

    def test_quota_over_refuses_before_mkroot(self):
        r = self.make({"showquota": quota("19.99")})
        rc, out = self.stage(r)
        self.assertEqual(rc, 7, out)
        self.assertFalse(any("mkdir -m 700" in x for x in r.calls()))

    def test_mkroot_failure(self):
        r = self.make({"mkroot_rc": 1})
        rc, out = self.stage(r)
        self.assertEqual(rc, 6, out)
        self.assertFalse(any("cat > " in x or ("bash -s" in x and "bash -s -- preflight" not in x) for x in r.calls()))

    def test_stage_stop(self):
        r = self.make({"stage_out": "[STOP] the fetched tar is not 3352...\n", "stage_rc": 9})
        rc, out = self.stage(r)
        self.assertEqual(rc, 8, out)
        self.assertIn("[STOP] the fetched tar", (r.out / "STOP-LINES.txt").read_text())
        self.assertTrue((r.out / "refs.json").exists())                   # fetched even on a STOP
        self.assertFalse(any("STAGE-PASS.txt" in x for x in r.calls()))

    def test_stage_nonzero_without_stop_line(self):
        r = self.make({"stage_out": GOOD_STAGE_OUT, "stage_rc": 1})
        rc, out = self.stage(r)
        self.assertEqual(rc, 8, out)

    def test_stage_pass_line_count(self):
        for so in ("done\n", GOOD_STAGE_OUT + GOOD_STAGE_OUT, "STAGE PASSED\n",
                   GOOD_STAGE_OUT.replace("members=111", "members=110"), GOOD_STAGE_OUT.replace("refs=8", "refs=7"),
                   GOOD_STAGE_OUT.replace(TAR_SHA, "0" * 64), GOOD_STAGE_OUT.replace("\n", " extra\n"),
                   GOOD_STAGE_OUT.replace("2026-12-13T01:00:00Z ", "")):
            r = self.make({"stage_out": so})
            rc, out = self.stage(r)
            self.assertEqual(rc, 7, (so, out))

    def test_stage_pass_file_not_pass(self):
        for kw in ({"pass_rc": 1}, {"pass_file": "STAGE PASS"}, {"pass_file": "STAGE PASS\n\n"},
                   {"pass_file": "STAGE PASS \n"}, {"pass_file": ""}):
            r = self.make(kw)
            rc, out = self.stage(r)
            self.assertEqual(rc, 7, (kw, out))
            self.assertIn("STAGE-PASS.txt", out)

    def test_pass_needs_both_records(self):
        # read 1: on a PASS, a refs.json or stage.log that cannot be read refuses (it was a WARNING)
        for kw in ({"refs_rc": 1}, {"stage_log_rc": 1}, {"stage_log": ""}):
            r = self.make(kw)
            rc, out = self.stage(r)
            self.assertEqual(rc, 7, (kw, out))

    def test_refs_not_all_copied(self):
        good = json.loads(refs_json())
        dup = json.loads(refs_json()); dup["refs"][7] = dup["refs"][0]
        wrong_sha = json.loads(refs_json()); wrong_sha["refs"][3]["tried"][0]["sha256"] = "0" * 64
        wrong_src = json.loads(refs_json()); wrong_src["refs"][2]["copied_from"] = "/pscratch/sd/j/josephrb/elsewhere.root"
        wrong_src["refs"][2]["tried"][0]["src"] = "/pscratch/sd/j/josephrb/elsewhere.root"
        no_schema = json.loads(refs_json()); no_schema.pop("schema")
        for refs in (refs_json(7), "", "{}", json.dumps({**good, "refs": good["refs"][:7]}), json.dumps(dup),
                     json.dumps(wrong_sha), json.dumps(wrong_src), json.dumps(no_schema)):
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
        self.assertIn(f"registered row: 12345|{NAME}|PENDING", out)
        sb = r.putfile(f"{ROOT}/{NAME}.sbatch").decode()
        self.assertEqual(sb, (HERE / "eav139_order3.sbatch").read_text().replace("__ROOT__", ROOT).replace("__M__", r.m)
                         .replace("__INPUTS_SHA__", fsha(HERE / "inputs.json")))
        self.assertNotRegex(sb, r"__[A-Z_]+__")
        self.assertEqual(r.putfile(f"{ROOT}/inputs.json"), (HERE / "inputs.json").read_bytes())
        self.assertIn("#SBATCH -q debug", sb)
        self.assertIn("#SBATCH -t 00:30:00", sb)
        self.assertIn(f"#SBATCH -J {NAME}", sb)

    def test_submitted_row_must_verify(self):
        # r5: the template's reg_row (cov2d's P rev 3, for guard rev 13): one sacct row naming id AND name, read twice
        # at most; a missing, foreign, doubled or bannered row refuses 6 with the job already submitted and logged
        for sq, rc_ in (("", 0), (f"12345|other_job|PENDING\n", 0), (f"12345|{NAME}|PENDING\n12345|{NAME}|PENDING\n", 0),
                        (f"12345|{NAME}|PENDING\nsacct: banner", 0), (f"12345|{NAME}|PENDING\n", 1)):
            with self.subTest(sq=sq, rc=rc_):
                r = self.make({"reg_rows": sq, "reg_rc": rc_})
                rc, out = self.submit(r)
                self.assertEqual(rc, 6, out)
                self.assertIn(f"job 12345 IS submitted and logged, but no sacct row names 12345|{NAME}", out)
                self.assertEqual(r.sublog.read_text(), f"12345 1800 {NAME}\n")
                self.assertEqual(sum("sbatch --parsable" in x for x in r.calls()), 1)
                self.assertEqual(sum(re.search(r"sacct -X -n -P -j 12345 -o JobID,JobName,State(?!,)", x) is not None for x in r.calls()), 2)

    def test_call_order_and_scope(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        c = r.calls()
        order = ["squeue --all -h -u", "sacct -X -n -P -u", "showquota", "SYMLINK-COMPONENT", "stat -c", "sbatch --test-only",
                 "git clone", "cat > ", "cat > ", "cat > ", "sha256sum", "timeout 120 iris", "squeue --all -h -u",
                 "sbatch --parsable", "-o JobID,JobName,State"]
        # rev 6: an unexpected call (e.g. a squeue without --all) is an assertion FAIL, not a StopIteration ERROR
        self.assertEqual([next((k for k in order if k in x), x) for x in c], order)
        for x in c:
            self.assertIn("saul.nersc.gov", x)
            self.assertNotIn("/global/cfs", x)
            for w in re.findall(r"cat > (\S+?)\\?\"", x):
                self.assertTrue(w.startswith(ROOT + "/"), w)
        clone = [x for x in c if "git clone" in x][0]
        # the deploy step first requires the stage's marker and staged/, and that nothing of the job exists yet
        for need in (f"| cmp -s - {ROOT}/STAGE-PASS.txt || exit 9", f"test -d {ROOT}/staged",
                     "for x in deploy inputs.json gen5d gen5d_fluxfix code env tmp cnull verify-before.json verify-after.json"
                     " order3-receipt.json eav139_order3.sbatch",
                     f"MINERvA-OmniFold.git {ROOT}/deploy"):
            self.assertIn(need, clone)
        self.assertLess(clone.index("STAGE PASS"), clone.index("git clone"))
        self.assertNotIn("grep -qx", clone)

    def test_deploy_fragment_refuses_for_real(self):
        # read 2: `test ! -e X && test ! -L X` under set -e did not stop on an existing X. The logged remote command is
        # run here by a real shell, with the job root swapped for a temp dir; it must exit 9 before any git clone
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        call = [x for x in r.calls() if "git clone" in x][0]
        remote = call.split("saul.nersc.gov ", 1)[1]
        m = re.search(r"checkout -q ([0-9a-f]{40})", remote).group(1)
        for case in ("clean", "env-dir", "cnull-link", "record-link", "marker-blank-line", "staged-link"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as d:
                root = Path(d, "root")
                (root / "staged").mkdir(parents=True)
                (root / "STAGE-PASS.txt").write_bytes(b"STAGE PASS\n")
                if case == "clean":
                    pass
                elif case == "env-dir":
                    (root / "env").mkdir()
                elif case == "cnull-link":
                    os.symlink(Path(d, "nowhere"), root / "cnull")
                elif case == "record-link":
                    os.symlink(Path(d, "home-file"), root / "verify-before.json")
                elif case == "marker-blank-line":
                    (root / "STAGE-PASS.txt").write_bytes(b"STAGE PASS\n\n")
                else:
                    (root / "staged").rmdir()
                    (Path(d, "real")).mkdir()
                    os.symlink(Path(d, "real"), root / "staged")
                fake = Path(d, "bin")
                fake.mkdir()
                (fake / "git").write_text("#!/bin/sh\ntouch " + str(Path(d, "GIT-RAN")) + "\n"
                                          'case "$*" in *rev-parse*) echo ' + m + ";; esac\nexit 0\n")
                (fake / "git").chmod(0o755)
                cmd = remote.replace(ROOT, str(root)).replace("PATH=/usr/bin:/bin", f"PATH={fake}:/usr/bin:/bin")
                p = subprocess.run(["/bin/sh", "-c", cmd], capture_output=True, text=True)
                if case == "clean":                         # read 3: the same fragment passes a clean root
                    self.assertEqual(p.returncode, 0, (case, p.stdout, p.stderr))
                    self.assertTrue(Path(d, "GIT-RAN").exists())
                    continue
                self.assertEqual(p.returncode, 9, (case, p.stdout, p.stderr))
                self.assertFalse(Path(d, "GIT-RAN").exists(), case)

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

    def test_fence_sees_hidden_partition_jobs(self):
        # rev 6 (the acting director's D01): squeue without --all hides jobs in hidden partitions (the cron xfer one)
        r = self.make({"squeue_hidden": "555|xfer_cron|RUNNING\n"})
        rc, out = self.submit(r)
        self.assertEqual(rc, 5, out)
        self.assertIn("555|xfer_cron|RUNNING", out)
        self.assertFalse(any("sbatch --parsable" in x for x in r.calls()))
        self.assertEqual(sum("squeue --all -h -u josephrb" in x for x in r.calls()), 1)

    # KI 120 (cov2d + the director, 2026-12-13): the exemption list names a job or an array by its BASE id. r7's
    # second fence saw RS5's pending arrays as one row each (`63124005_[0-4%5]`), which no id:name entry could name.
    RS5_ROWS = ("63124007_[0-4%5]|ensll5d_validation_repeat|PENDING\n63124005_[0-4%5]|ensll5d_validation_main|PENDING\n"
                "63124004|ensll5d_validation_first|PENDING\n")
    RS5_EXEMPT = "63124004:ensll5d_validation_first 63124005:ensll5d_validation_main 63124007:ensll5d_validation_repeat"

    def fenced(self, squeue2, exempt, squeue=""):
        r = self.make({"squeue": squeue, "squeue2": squeue2})
        r.exempt = exempt
        rc, out = self.submit(r)
        return r, rc, out

    def test_fence_exempts_a_pending_array_by_its_base_id(self):
        # r7's refusal, replayed with the base-id ack: both fences pass and the job is submitted
        r, rc, out = self.fenced(self.RS5_ROWS, self.RS5_EXEMPT, squeue=self.RS5_ROWS)
        self.assertEqual(rc, 0, out)
        self.assertEqual(sum("sbatch --parsable" in x for x in r.calls()), 1)
        # the second fence's record must exist: a missing one is a FAIL (the fence did not run), not an ERROR
        f2 = r.out / "squeue-fence-2.txt"
        self.assertTrue(f2.is_file(), "the second squeue fence wrote no record")
        fence = f2.read_text()
        for row in self.RS5_ROWS.split():
            self.assertIn("exempt by the cov2d ack: " + row, fence)

    def test_fence_exempts_running_tasks_by_base_id(self):
        rows = "63124005_3|ensll5d_validation_main|RUNNING\n63124005_[4]|ensll5d_validation_main|PENDING\n"
        r, rc, out = self.fenced(rows, "63124005:ensll5d_validation_main")
        self.assertEqual(rc, 0, out)
        self.assertEqual(sum("sbatch --parsable" in x for x in r.calls()), 1)

    def test_fence_base_id_refusals(self):
        """each row is listed with an ack that must NOT cover it: the second fence refuses 5 and nothing is submitted"""
        cases = {
            "an unlisted job": ("777|other_job|PENDING\n", self.RS5_EXEMPT),
            "the base id matches but the name differs": ("63124005_[0-4%5]|ensll5d_other|PENDING\n",
                                                         "63124005:ensll5d_validation_main"),
            "a longer id that starts with the base": ("631240051_[0-4%5]|ensll5d_validation_main|PENDING\n",
                                                      "63124005:ensll5d_validation_main"),
            "a shorter id the base starts with": ("6312400_1|ensll5d_validation_main|RUNNING\n",
                                                  "63124005:ensll5d_validation_main"),
            "a task suffix that is not a number": ("63124005_x|ensll5d_validation_main|PENDING\n",
                                                   "63124005:ensll5d_validation_main"),
            "a bracket holding a non-range": ("63124005_[a]|ensll5d_validation_main|PENDING\n",
                                              "63124005:ensll5d_validation_main"),
            "a heterogeneous job component": ("63124005+0|ensll5d_validation_main|PENDING\n",
                                              "63124005:ensll5d_validation_main"),
            "one listed array beside an unlisted one": (self.RS5_ROWS, "63124005:ensll5d_validation_main"),
        }
        for why, (rows, exempt) in cases.items():
            with self.subTest(why=why):
                r, rc, out = self.fenced(rows, exempt)
                self.assertEqual(rc, 5, (why, out))
                self.assertIn("REFUSED: the fence: a job of ours is pending or running", out, why)
                self.assertFalse(any("sbatch --parsable" in x for x in r.calls()), why)

    def test_exempt_grammar_is_base_id_only(self):
        """a task or array-range form in the ack itself refuses 3 before any call"""
        for bad in ("63124005_3:ensll5d_validation_main", "63124005_[0-4%5]:ensll5d_validation_main",
                    "63124005:", ":ensll5d_validation_main", "63124005:eav139_order3"):
            with self.subTest(bad=bad):
                r = self.make()
                r.exempt = bad
                rc, out = self.submit(r)
                self.assertEqual(rc, 3, (bad, out))
                self.assertIn("EAV139_EXEMPT_JOBS", out)
                self.assertEqual(r.calls(), [], bad)

    def test_canonical_refuses(self):
        r = self.make({"canonical_out": f"MISSING {ROOT}/STAGE-PASS.txt\n", "canonical_rc": 1})
        rc, out = self.submit(r)
        self.assertEqual(rc, 7, out)
        self.assertFalse(any("git clone" in x for x in r.calls()))

    # 12-15 (the director): the job runs on one m3246_g gpu debug node; the CPU-balance gate became the m3246_g gate
    def test_gpu_gate_passes_and_prints_the_balance(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        # IRIS_1205's m3246_g row: Charged 159803.2, Allocated 180000.0 -> 20196.8 left; the job holds 1800/3600 x 1
        self.assertIn("m3246_g GPU: allocated 180000.0, charged 159803.2, remaining 20196.8 node-h; this job holds 0.50", out)
        self.assertEqual((r.out / "gpu-balance.txt").read_text().splitlines()[0][:12], "m3246_g GPU:")
        self.assertFalse((r.out / "cpu-balance.txt").exists())

    def test_gpu_gate_refuses_before_sbatch(self):
        row = [l for l in IRIS_1205.splitlines() if l.split()[:1] == ["m3246_g"]]
        self.assertEqual(len(row), 1, row)
        row = row[0]
        f = row.split()
        cases = {
            "half": (IRIS_1205.replace(row, row.replace(f[3], "179999.2")), "> half the m3246_g balance"),  # 0.8 left
            "edge": (IRIS_1205.replace(row, row.replace(f[3], "179999.1")), None),                          # 0.9 left: 0.5 <= 0.45? no
            "missing": (IRIS_1205.replace(row + "\n", ""), "no single parseable m3246_g row"),
            "doubled": (IRIS_1205.replace(row, row + "\n" + row), "no single parseable m3246_g row"),
            "garbled": (IRIS_1205.replace(row, row.replace(f[4], "lots")), "no single parseable m3246_g row"),
            "cpu-only": (IRIS_1205.replace(row + "\n", "").replace("m3246_g", "m3246_x"), "no single parseable m3246_g row"),
        }
        for k, (iris, msg) in cases.items():
            with self.subTest(k=k):
                r = self.make({"iris": iris})
                rc, out = self.submit(r)
                self.assertEqual(rc, 7, (k, out))
                self.assertIn("gpu balance: ", out)
                if msg:
                    self.assertIn(msg, out)
                self.assertFalse(any("sbatch --parsable" in x for x in r.calls()), k)

    def test_gpu_gate_passes_at_exactly_half(self):
        row = [l for l in IRIS_1205.splitlines() if l.split()[:1] == ["m3246_g"]][0]
        r = self.make({"iris": IRIS_1205.replace(row, row.replace(row.split()[3], "179999.0"))})   # 1.0 left, holds 0.5
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        self.assertTrue(any("sbatch --parsable" in x for x in r.calls()))

    def test_gpu_gate_checks_the_job_scripts_binding(self):
        # the committed job script cannot be planted through the rig (it deploys the clean HEAD), so the gate's own
        # program, cut from the connect, runs here on planted scripts
        src = (HERE / JOB).read_text()
        m = re.search(r"# the m3246_g balance gate.*?python3 -I -B -c '\n(.*?)' \\\n", src, re.S)
        self.assertIsNotNone(m)
        prog = m.group(1)
        sb0 = (HERE / "eav139_order3.sbatch").read_text()
        self.assertEqual(sb0.splitlines().count("#SBATCH -A m3246_g"), 1)
        self.assertEqual(sb0.splitlines().count("#SBATCH -C gpu"), 1)
        with tempfile.TemporaryDirectory() as d:
            iris = Path(d, "iris.txt"); iris.write_text(IRIS_1205)
            def gate(sb):
                p = Path(d, "job.sbatch"); p.write_text(sb)
                return subprocess.run([sys.executable, "-I", "-B", "-c", prog, str(iris), "1800", str(p)],
                                      capture_output=True, text=True)
            ok = gate(sb0)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            bad = {"cpu account": sb0.replace("#SBATCH -A m3246_g", "#SBATCH -A m3246"),
                   "no account": sb0.replace("#SBATCH -A m3246_g\n", ""),
                   "cpu node": sb0.replace("#SBATCH -C gpu", "#SBATCH -C cpu"),
                   "no constraint": sb0.replace("#SBATCH -C gpu\n", ""),
                   "second account": sb0.replace("#SBATCH -C gpu", "#SBATCH -C gpu\n#SBATCH -A m3246"),
                   "two nodes held": sb0.replace("#SBATCH -N 1", "#SBATCH -N 1\n#SBATCH -N 2"),
                   "no node count": sb0.replace("#SBATCH -N 1\n", "")}
            for k, sb in bad.items():
                with self.subTest(k=k):
                    self.assertNotEqual(sb, sb0, k)
                    res = gate(sb)
                    self.assertNotEqual(res.returncode, 0, (k, res.stdout))

    def test_deploy_check_failure(self):
        r = self.make({"deploy_rc": 1})
        rc, out = self.submit(r)
        self.assertEqual(rc, 6, out)
        self.assertFalse(any("cat > " in x or "sbatch --parsable" in x for x in r.calls()))

    def test_remote_digest_mismatch(self):
        # f"{ROOT}/inputs.json": the uploaded copy alone (a bare "inputs.json" also corrupts the package's pinned copy)
        for bad in ("inputs.json", f"{ROOT}/inputs.json", "eav139_order3_build.py", f"{NAME}.sbatch", "gen_to_xsec5d.py"):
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
        self.assertIn(f"test ! -e {ROOT}/inputs.json; test ! -L {ROOT}/inputs.json; cat > {ROOT}/inputs.json", inp[0])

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


NIN = len(DOC["inputs"]) + len(DOC["cnull"])
PASS_LINES = [f"VERIFY before OK n={NIN}",
              f"C-NULL PASS p1 {DOC['cnull']['p1']['sha256']} supp {DOC['cnull']['supp']['sha256']} 2026-12-13T01:02:03Z",
              "FLATTEN 139 OK 2026-12-13T01:05:00Z", "BUILD OK products=__N__", f"VERIFY after OK n={NIN}",
              "ORDER3 PASS end 2026-12-13T01:20:00Z"]


def verify_record(drv, tag):
    """a clean verify record, row for row from inputs.json (the job's driver writes at, want, got per entry)"""
    rows = [{"at": drv.at(ROOT, x), "want": x["sha256"], "got": x["sha256"]}
            for x in DOC["inputs"] + list(DOC["cnull"].values())]
    return {"tag": tag, "n": len(rows), "bad": [], "rows": rows}


def fetch_scenario(rig, qos="gpu_debug", account="m3246_g", job_out=None, drop_product=False, dirty=None, phi_bad=False, extra=None,
                   drop=None, state="COMPLETED", receipt=None, remote=None):
    drv = load_driver()
    want = sorted(o for _n, _k, _p, outs in drv.plan(DOC, ROOT, ROOT + "/deploy") for o in outs if o.endswith(".npz"))
    phi = drv.entry(DOC, "phi_t (recorded; copied, never rebuilt)")["sha256"]
    prods = [{"path": p, "sha256": (phi if p.endswith("/phi_t.npz") and not phi_bad else hashlib.sha256(p.encode()).hexdigest()),
              "bytes": 1000} for p in want]
    if drop_product:
        prods = prods[1:]
    rec = {"schema": "eav139-order3-receipt/2", "tree": ROOT + "/deploy", "products": prods}
    members = {"./verify-before.json": json.dumps(verify_record(drv, "before")).encode(),
               "./verify-after.json": json.dumps(dirty if dirty is not None else verify_record(drv, "after")).encode(),
               "./order3-receipt.json": json.dumps(receipt if receipt is not None else rec).encode(),
               "./STAGE-PASS.txt": b"STAGE PASS\n", "./stage/stage.log": b"log\n", "./gen5d/build.log": b"b\n"}
    if drop:
        members.pop(drop)
    members.update(extra or {})
    tar = rig.t / "out.tar"
    make_tar(tar, members)
    rig.sublog.write_text(f"12345 1800 {NAME}\n")
    lines = [l.replace("__N__", str(len(prods))) for l in (PASS_LINES if job_out is None else job_out)]
    sums = {p["path"]: p["sha256"] for p in prods}
    sums[ROOT + "/gen5d_fluxfix/phi_t.json"] = drv.entry(DOC, "phi_t record (copied)")["sha256"]
    sums.update(remote or {})
    return {"job_row": f"12345|{NAME}|{state}|0:0|600|billing=256,cpu=256,mem=487802M,node=1|{qos}|{account}|10G\n",
            "steps_rows": "12345.batch|10G|12G|600\n", "job_out": "\n".join(lines) + "\n", "tar": str(tar),
            "remote_sums": sums}, len(want)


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
        self.assertIn(f"remote re-hash of {nwant + 1} files (products + phi_t.json) OK", out)
        rh = [x for x in r.calls() if f"cd {ROOT} && sha256sum -- " in x]
        self.assertEqual(len(rh), 1, r.calls())
        self.assertIn(ROOT + "/gen5d_fluxfix/phi_t.json", rh[0])
        st = [k for k, x in enumerate(r.calls()) if f"cd {ROOT} && stat -c '%F|%h|%s|%n' -- " in x]
        self.assertEqual(len(st), 1, r.calls())
        self.assertLess(st[0], [k for k, x in enumerate(r.calls()) if f"cd {ROOT} && sha256sum -- " in x][0])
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

    def test_stop_line_on_stderr_is_a_stop(self):
        # KI 129 (2k read 2): a [STOP] on the job's stderr is saved and gives exit 8, as one on stdout does
        r = self.make()
        sc, _ = fetch_scenario(r)
        sc["job_err"] = "Traceback (most recent call last):\n[STOP] C-FLAT: nuwro_to_flat failed\n"
        r.set(**sc)
        rc, out = r.run(JOB, "fetch", "12345", str(r.out), r.m)
        self.assertEqual(rc, 8, out)
        self.assertEqual((r.out / "STOP-LINES.txt").read_text(), "[STOP] C-FLAT: nuwro_to_flat failed\n")
        self.assertIn("[STOP] C-FLAT: nuwro_to_flat failed", out)
        self.assertEqual(sorted(x.name for x in r.out.iterdir() if ".rec-" in x.name), [])

    def test_good_fetch_leaves_its_records_and_no_temp(self):
        # KI 123 regression (read 1 #16: this passes with direct writes too; rec's own failure cases are TestRec,
        # TestRecordEnd and TestStopScan): a good fetch leaves each record once, an empty STOP record, and no rec temp
        r = self.make()
        rc, out, _ = self.fetch(r)
        self.assertEqual(rc, 0, out)
        for f in ("start_utc.txt", "end_utc.txt", "STOP-LINES.txt"):
            self.assertTrue((r.out / f).is_file(), f)
        self.assertEqual((r.out / "STOP-LINES.txt").read_text(), "")
        self.assertEqual(sorted(x.name for x in r.out.iterdir() if ".rec-" in x.name), [])

    def test_wrong_qos_or_state(self):
        # 12-15: the CPU job's row (debug on m3246) no longer passes; only gpu_debug on m3246_g does
        for kw in ({"qos": "regular_1"}, {"state": "FAILED"}, {"qos": "debug"}, {"account": "m3246"},
                   {"qos": "debug", "account": "m3246"}, {"qos": "gpu_regular"}, {"account": "m3246_x"}):
            r = self.make()
            rc, out, _ = self.fetch(r, **kw)
            self.assertEqual(rc, 7, (kw, out))
            self.assertIn("not one COMPLETED 0:0 gpu_debug m3246_g", out)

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
        drv = load_driver()
        good = verify_record(drv, "after")
        n = good["n"]
        vac = {"tag": "after", "n": n, "bad": [], "rows": [{"want": "a", "got": "a"}] * n}     # read 1: vacuous rows
        moved = json.loads(json.dumps(good)); moved["rows"][3]["got"] = "0" * 64
        swapped = json.loads(json.dumps(good)); swapped["rows"][0], swapped["rows"][1] = swapped["rows"][1], swapped["rows"][0]
        short = json.loads(json.dumps(good)); short["rows"] = short["rows"][1:]; short["n"] = n - 1
        for dirty in ({**good, "bad": ["x"]}, short, moved, swapped, vac, {**good, "tag": "before"},
                      {**good, "rows": None}, []):
            r = self.make()
            rc, out, _ = self.fetch(r, dirty=dirty)
            self.assertEqual(rc, 7, (str(dirty)[:60], out))
        r = self.make()
        rc, out, _ = self.fetch(r, drop="./verify-before.json")
        self.assertEqual(rc, 7, out)

    def test_c_null_line_names_the_references(self):
        r = self.make()
        lines = [l.replace(DOC["cnull"]["p1"]["sha256"], "0" * 64) for l in PASS_LINES]
        rc, out, _ = self.fetch(r, job_out=lines)
        self.assertEqual(rc, 7, out)
        self.assertIn("C-NULL PASS line", out)

    def test_build_ok_counts_the_receipt(self):
        r = self.make()
        rc, out, _ = self.fetch(r, job_out=[l.replace("__N__", "0") for l in PASS_LINES])
        self.assertEqual(rc, 7, out)
        self.assertIn("BUILD OK line", out)

    def test_receipt_schema_tree_and_rows(self):
        drv = load_driver()
        want = sorted(o for _n, _k, _p, outs in drv.plan(DOC, ROOT, ROOT + "/deploy") for o in outs if o.endswith(".npz"))
        row = lambda p, **kw: {"path": p, "sha256": "c" * 64, "bytes": 1, **kw}
        base = {"schema": "eav139-order3-receipt/2", "tree": ROOT + "/deploy"}
        for rec, why in (({**base, "schema": "eav139-order3-receipt/1", "products": [row(p) for p in want]}, "schema"),
                         ({**base, "tree": ROOT, "products": [row(p) for p in want]}, "schema or tree"),
                         ({**base, "products": [row(p) for p in want] + [row(want[0])]}, "repeated"),
                         ({**base, "products": [row(p, bytes=0) for p in want]}, "malformed"),
                         ({**base, "products": [row(p, sha256="x") for p in want]}, "malformed"),
                         ({**base, "products": [row(p) for p in want] + [row("/pscratch/sd/j/josephrb/x.npz")]},
                          "malformed")):
            with self.subTest(why):
                r = self.make()
                rc, out, _ = self.fetch(r, receipt=rec)
                self.assertEqual(rc, 7, out)
                self.assertIn(why, out)          # the gate itself, not a later phi_t or count mismatch (mutant run r5)

    def test_remote_rehash_must_match(self):
        r = self.make()
        rc, out, _ = self.fetch(r, remote={ROOT + "/gen5d_fluxfix/phi_t.json": "0" * 64})
        self.assertEqual(rc, 7, out)
        self.assertIn("differ from the pins", out)
        drv = load_driver()
        first = sorted(o for _n, _k, _p, outs in drv.plan(DOC, ROOT, ROOT + "/deploy") for o in outs if o.endswith(".npz"))[0]
        r = self.make()
        rc, out, _ = self.fetch(r, remote={first: "1" * 64})
        self.assertEqual(rc, 7, out)

    def test_remote_stat_refuses_links_extra_links_and_sizes(self):
        # read 2: a symlink to identical bytes passes sha256sum; stat (no -L) must refuse it, and a hard link or a size
        # other than the receipt's
        drv = load_driver()
        first = sorted(o for _n, _k, _p, outs in drv.plan(DOC, ROOT, ROOT + "/deploy") for o in outs if o.endswith(".npz"))[0]
        for line in (f"symbolic link|1|1000|{first}", f"regular file|2|1000|{first}", f"regular file|1|999|{first}"):
            with self.subTest(line=line):
                r = self.make()
                sc, _ = fetch_scenario(r)
                r.set(**sc, remote_stat={first: line})
                rc, out = r.run(JOB, "fetch", "12345", str(r.out), r.m)
                self.assertEqual(rc, 7, out)
                self.assertIn("not a regular single-link file of the receipt size", out)
                self.assertFalse(any(f"cd {ROOT} && sha256sum -- " in x for x in r.calls()))

    def test_receipt_paths_must_be_plain(self):
        drv = load_driver()
        want = sorted(o for _n, _k, _p, outs in drv.plan(DOC, ROOT, ROOT + "/deploy") for o in outs if o.endswith(".npz"))
        base = {"schema": "eav139-order3-receipt/2", "tree": ROOT + "/deploy"}
        rows = [{"path": q, "sha256": "c" * 64, "bytes": 1} for q in want]
        for bad in (f"{ROOT}/gen5d/a b.npz", f"{ROOT}/gen5d/x;touch y.npz", f"{ROOT}/gen5d/../gen5d/z.npz",
                    f"{ROOT}/gen5d//w.npz", f"{ROOT}/gen5d/$(id).npz"):
            with self.subTest(bad=bad):
                r = self.make()
                rc, out, _ = self.fetch(r, receipt={**base, "products": rows + [{"path": bad, "sha256": "d" * 64, "bytes": 1}]})
                self.assertEqual(rc, 7, out)
                self.assertIn("malformed", out)
                self.assertFalse(any(" && stat -c '%F" in x or " && sha256sum -- " in x for x in r.calls()))

    def test_flatten_and_order3_lines_are_exact(self):
        for i in (2, 5):
            for bad in (PASS_LINES[i] + " garbage", PASS_LINES[i].rsplit(" ", 1)[0] + " garbage"):
                with self.subTest(bad=bad):
                    r = self.make()
                    rc, out, _ = self.fetch(r, job_out=PASS_LINES[:i] + [bad] + PASS_LINES[i + 1:])
                    self.assertEqual(rc, 7, out)
                    self.assertIn("no exact line", out)

    def test_stage_pass_copy_is_bytes(self):
        r = self.make()
        rc, out, _ = self.fetch(r, extra={"./STAGE-PASS.txt": b"STAGE PASS\r\n"})
        self.assertEqual(rc, 7, out)
        self.assertIn("STAGE-PASS.txt", out)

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
COMMON_PINS = ["B=docs/orchestration/state/v2-20261130/eavail139/binding3", "ROOT=/pscratch/sd/j/josephrb/eav139-b3-p3",
               "NAME=__NAME__", 'CONFIGS="__CONFIGS__"', "# every binding file the job reads, with its sha256",
               'FILES_SHA="__FILES_SHA__"', "SBT=$R/$B/eavail139_b3p.sbatch.template"]
PINNED_BLOCKS = {
    JOB: ["#!/bin/bash", *COMMON_PINS,
          "# D2 (the director's read of 863fc6ab, choice (b))",                # KI 120: BASE:name grammar
          'echo "local gates passed: P job',
          'date -u +%FT%TZ > "$OUT/start_utc.txt"',                                       # KI 123: rec
          "# D1: every connect below runs while /usr/bin/caffeinate -dims holds its assertions",   # order3 portability: AWAKE
          'ssh_live() { kill -0 "$CAF" 2>/dev/null',                                     # KI 122: supervised ssh
          'W=$(shasum -a 256 "$0") || refuse 3 "the wrapper',                            # KI 123 read 1: code.txt by rec
          '    ssh_live "$HOST" "${RB[*]} \\"squeue -h -u josephrb -o',          # rev 6: the fence's squeue gets --all
          'ex = {tuple(x.split(":", 1)) for x in sys.argv[2].split()}',          # KI 120: the fence matches BASE ids
          "  # pscratch inputs only: every CFS source is excluded here and opened by literal path on compute (AMENDMENT 1)",
          "  # the purge-age listing (binding 3 condition (b)): stat-only atimes of every REUSED input",
          '  sed -e "s|__FILES_LIST_SHA__|$FL_SHA|g"', "  EPS=$(cd \"$R\" && python3 -I -B -c '",
          "  CODE=$(cd \"$R\" && python3 -I -B -c '", '  ssh_live "$HOST" "${RB[*]} \\"set -e; cd $ROOT/deploy; sha256sum',
          "  (cd \"$R\" && python3 -I -B -c '",
          "  # the CPU-balance gate (the director, 2026-12-05)",                   # 12-15: the m3246_g gate (GPU node)
          '  raw=$(ssh_live "$HOST" "${RB[*]} \\"sbatch --parsable',                   # KI 122 read 1: a printed id is logged
          '  echo "$jid" > "$OUT/jobid.txt"',                                          # KI 123: rec
          "  grep '^\\[STOP\\]' \"$OUT/job.out\" > \"$OUT/STOP-LINES.txt\"",                   # KI 123 + KI 129: rec, stderr [STOP]
          "  # small files only: each family's out/ and stage/ regular files",
          '  if [ -s "$OUT/STOP-LINES.txt" ]; then',                                      # KI 123: rec; read 1: $STOPS
          '    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] in ("regular", "regular_1")',
          "  for c in $CONFIGS; do",
          'date -u +%FT%TZ > "$OUT/end_utc.txt"'],
    STAGE: ["#!/bin/bash", 'case "$MODE" in', *COMMON_PINS,
            "LOG=${EAV139_LOG:?EAV139_LOG (the submission log) is required}",
            "# D2 (the director's read of 863fc6ab, choice (b))",
            '[ ! -L "$LOG" ] || refuse 3 "the submission log is a symlink"', 'echo "local gates passed: P job',
            'NEED=1800; [ "$MODE" = submit ] && NEED=7200',
            'date -u +%FT%TZ > "$OUT/start_utc.txt"',                                       # KI 123: rec
            "# D1: every connect below runs while /usr/bin/caffeinate -dims holds its assertions",   # order3 portability: AWAKE
            'ssh_live() { kill -0 "$CAF" 2>/dev/null',                                     # KI 122: supervised ssh
            'W=$(shasum -a 256 "$0") || refuse 3 "the wrapper',                            # KI 123 read 1: code.txt by rec
            'case "$MODE" in',
            'date -u +%FT%TZ > "$OUT/end_utc.txt"'],
}

# every replaced template span (1-based first and last line) and the sha256 of the template lines it replaces: a
# changed template, a moved anchor or a widened block fails here (read 1: codex #16, agy #12). Generated once from
# make_connect_order3.py's build_one at r2 and checked against the reviewed template by TestDerivedDiffs.
PINNED_SPANS = {
    JOB: [
        (1, 17, '5cad79efce146b52c53509216a486bde4793a3fe09ac719afff627855ece4c8e'),
        (35, 35, '20b26af4633b930f2a68b1f0876ec3c192fa00523478675e751686a3b8ad7a6d'),
        (36, 36, 'd17638e9df4d1432aa010599bf09e4b7065559aedfea98ef80b153ebd4d44578'),
        (37, 41, '968e623c94507a7e9a98ccdfecc72822156c275882f761f7f860b1b27703f495'),
        (44, 44, '479cdefb241889ab55d782bb90cde978a9f8a5194611a57b3f0905ea523367dc'),
        (45, 45, 'e0066e669fa0a8adb8eb6d50249cb2ca512111a0855e6fcd8a551522213a18c9'),
        (46, 46, 'f22e24551f828e0f56030065fc24dbfbacf734e4fffea42405c8de7fc99fd69f'),
        (51, 51, '611e943b3e7af3f04503210677c31fecb1a9c2b9839c50fa6c19302cf6b0d853'),
        (71, 79, 'be0794dd8c67796ff025d1cb39108aeb92e96780e818ca59839e8c708e62a7d3'),
        (87, 87, '379e505481ff90b91c2f7d6f0e23cbe7e09f9b3890a5caefc1a52b5f3f12cd30'),
        (128, 128, '2544a5e6f8abc90fbe2a236471b2c4d756a30ac2258cf4787e9ae052e83983a1'),   # KI 122/123 (2026-12-16)
        (129, 137, '6118459de54d82a757dc7c06dde7e8b66cfea1e4af2fd6e890d6fc24704808b7'),
        (141, 142, '16959e39f467838749fe757c289b246a2be7987a0ed8484e5bebe4ec64ec59bc'),   # KI 122/123 (2026-12-16)
        (143, 145, '727f2ad2a90934cd6e4551e94ec217ccd55b99f05e5e51b9849b97929c733724'),   # KI 122/123 read 1 (2026-12-16)
        (152, 152, '5accf95e9beb58c54cfdae3c3a7bc7adbe2ecb62f4f526331e3639d693e274d9'),
        (156, 162, 'daac179290877fd921b65a0a0cc2ec5ec8c6d5bf015bf9e23d45cb6c58b648aa'),
        (202, 212, '2bbe068ee3937fc4873cf30bf9856808f8cf83c218a575eaa584a98fee5b43eb'),
        (215, 221, '08ea6dce3843108fbcd0825f37db17318b4847603fe43169f16c01cf42ca89c3'),
        (244, 246, 'f91fd45a839acee0a3f0a53d21999e1f6d7af5fac1923332b33952a6ad95c9b4'),
        (251, 260, '0d81282af0d6bf376fc0e74a667688b9f9a53fc1bef09de7084b13a4751bf97c'),
        (265, 270, '21774197566f9c28b1e2c5ca8d3facf2dfaf04f43afe7283300c1d65d2c200b0'),
        (271, 271, '13be4359cd2dfa3a1ce8c3dd6cc477b7fe56edde1d1693c06c17db64106940c6'),
        (273, 283, '625de1317dae09409c970b307112a911d22a21d224d6e011f669389be82ff4d4'),
        (285, 309, '46074ec726190bedaa835766988642428601d7841320d627978de85c7a75cf4c'),   # the CPU gate -> the m3246_g gate (12-15)
        (311, 312, '7a69f33975048876ead80d8a02798be74a4f60695c25c58a21658a8b64587a67'),   # KI 122/123 read 1 (2026-12-16)
        (317, 317, '6d9800957fa4be534e97ebfe6da480a735d712cf60b44db52a525ffed2d9e75a'),   # KI 122/123 (2026-12-16)
        (341, 344, 'c4c87e113be64c3e0931f4ce5cf275207c154371b5235d9e8575b38b88c7c58f'),   # KI 122/123 read 1 (2026-12-16)
        (345, 383, '3a7a4dd91ddf12dee38b0370c6c4ef25b4522e2f5216c8b6c8b3613d8e6bd20e'),
        (384, 387, 'f7382a758665c23e7305764e832e05e981a93c46a9ec7b59c36db28c92ed6e85'),   # KI 122/123 read 1 (2026-12-16)
        (392, 393, '54740e10799a5ebba939a5d92ece22e8485d76a1a3cd73977360ef1ec1ee5247'),
        (394, 490, 'e5048f90696860735c96f2489b02d17cc766281dba2a602c0abcaacc1b79f77c'),
        (493, 493, '1e2ec7e076cd9d84010c5019c9cceafa761bcd17787fb248ad4f6900bf93cb34'),   # KI 122/123 (2026-12-16)
    ],
    STAGE: [
        (1, 17, '5cad79efce146b52c53509216a486bde4793a3fe09ac719afff627855ece4c8e'),
        (21, 28, '288e56f59c931af64de33f860cdb346a144fa460a4a94735e32e2e0918986991'),
        (35, 35, '20b26af4633b930f2a68b1f0876ec3c192fa00523478675e751686a3b8ad7a6d'),
        (36, 36, 'd17638e9df4d1432aa010599bf09e4b7065559aedfea98ef80b153ebd4d44578'),
        (37, 41, '968e623c94507a7e9a98ccdfecc72822156c275882f761f7f860b1b27703f495'),
        (44, 44, '479cdefb241889ab55d782bb90cde978a9f8a5194611a57b3f0905ea523367dc'),
        (45, 45, 'e0066e669fa0a8adb8eb6d50249cb2ca512111a0855e6fcd8a551522213a18c9'),
        (46, 46, 'f22e24551f828e0f56030065fc24dbfbacf734e4fffea42405c8de7fc99fd69f'),
        (51, 51, '611e943b3e7af3f04503210677c31fecb1a9c2b9839c50fa6c19302cf6b0d853'),
        (65, 65, '878a80153578f094c94a182bc47753641cad44cfe9a0457e6d89794f4c62a2b8'),
        (71, 80, '51595ad1e4e171edc984bd85ec2ffc6d9cebc1ea54336636aef75bdc8e52d88e'),
        (81, 86, 'cc9106d2ac13a3e07cda12c766a42761a0817df937744ffe2daf78ef1cc9696c'),
        (87, 87, '379e505481ff90b91c2f7d6f0e23cbe7e09f9b3890a5caefc1a52b5f3f12cd30'),
        (122, 122, 'c2c8b9f988079ad390f9ef2b9fbabd83a4e41ae200e92251244ab0579ca10f9d'),
        (128, 128, '2544a5e6f8abc90fbe2a236471b2c4d756a30ac2258cf4787e9ae052e83983a1'),   # KI 122/123 (2026-12-16)
        (129, 137, '6118459de54d82a757dc7c06dde7e8b66cfea1e4af2fd6e890d6fc24704808b7'),
        (141, 142, '16959e39f467838749fe757c289b246a2be7987a0ed8484e5bebe4ec64ec59bc'),   # KI 122/123 (2026-12-16)
        (143, 145, '727f2ad2a90934cd6e4551e94ec217ccd55b99f05e5e51b9849b97929c733724'),   # KI 122/123 read 1 (2026-12-16)
        (147, 492, 'e449bb254a40aa645ca5c47a50ad60c7231b638d1ac8c3d05bbebf5b70a96fe7'),
        (493, 493, '1e2ec7e076cd9d84010c5019c9cceafa761bcd17787fb248ad4f6900bf93cb34'),   # KI 122/123 (2026-12-16)
    ],
}

# ------------------------------------------------------------------------------------------------- order3 portability
CLEANUP = "cleanup-r7/o3r7-cleanup.sh"
MAC_TOOL = re.compile(r"\b(pmset|ioreg|caffeinate)\b")
# the COMPLETE lines that name caffeinate without running it (messages, the awake record); read 8 #9: exact lines only.
# Every other line naming pmset/ioreg/caffeinate must sit in a Darwin arm.
MAC_TOOL_TEXT = {
    'ssh_live() { kill -0 "$CAF" 2>/dev/null || { echo "REFUSED: caffeinate (pid $CAF) is no longer running" >&7; exit 3; }',
    'kill -0 "$CAF" 2>/dev/null || refuse 3 "caffeinate (pid $CAF) is no longer running"',
    '{ echo "$POWER"; echo "caffeinate pid $CAF: $c"; } > "$OUT/awake.txt" || refuse 3 "awake.txt"',
    # KI 122/123 and their read 1 (2026-12-16): ssh_live's two refusals and the awake record's function
    'alive "$CAF" || { echo "REFUSED: caffeinate (pid $CAF) is no longer running" >&7; exit 3; }',
    'alive "$CAF" || { echo "REFUSED: caffeinate (pid $CAF) stopped during an ssh call (rc $rc)" >&7; exit 3; }',
    'aw_rec() { echo "$POWER" && echo "caffeinate pid $CAF: $c"; }    # KI 123 (read 1): both lines or no record'}
CASE_LABEL = re.compile(r"^\s*[^\s#()]+\)\s*$|^\s*\*\)")
FORBIDDEN = {"pmset", "ioreg", "caffeinate"}
# read 8 #2: each mode's own ssh steps, in order (a preflight alone cannot stand in for them)
MODE_CALLS = {"stage": ["bash -s -- preflight ", "showquota", "mkdir -m 700", "bash -s -- " + ROOT, "refs.json"],
              "submit": ["squeue --all -h -u josephrb", "sacct -X -n -P -u josephrb -S now-14days", "showquota",
                         "sbatch --parsable " + ROOT + "/" + NAME + ".sbatch", "sacct -X -n -P -j "],
              "fetch": ["sacct -X -n -P -j 12345", "cd " + ROOT + " && sha256sum -- "]}


def arm_ranges(lines, os_name):
    """(first, last) line indices of the body of every `<os_name>)` arm: from the label to its own `;;` line."""
    out = []
    for i, l in enumerate(lines):
        if l == os_name + ")":
            j = next((k for k in range(i + 1, len(lines)) if lines[k].strip().startswith(";;") or ";&" in lines[k]
                      or CASE_LABEL.match(lines[k])), None)
            # read 8 #9: the arm must end at its OWN plain ';;' line (no fallthrough, no next label first)
            assert j is not None and lines[j] == ";;", f"the {os_name}) arm at line {i + 1} does not end in its own ';;'"
            out.append((i + 1, j - 1))
    return out


def awake_block(text):
    """The generated AWAKE span: from its D1 comment to the awake.txt rec line (the generator's AWAKE, rendered)."""
    lines = text.split("\n")
    i = [k for k, l in enumerate(lines) if l.startswith("# D1 (order3 portability, the director's ruling 2026-12-14)")]
    assert len(i) == 1, f"AWAKE start found {len(i)} times"
    j = next((k for k in range(i[0], len(lines)) if lines[k].startswith('rec "$OUT/awake.txt" aw_rec')), None)
    assert j is not None, "AWAKE has no awake.txt line"
    return "\n".join(lines[i[0]:j + 1])


EXEC_LINE = re.compile(r'^(execve|execveat)\((?:-?\d+|AT_FDCWD), |^(execve)\(')
EXEC_REC = re.compile(r'^execve(?:at\((?:-?\d+|AT_FDCWD), |\()"((?:\\x[0-9a-f]{2})*)", .*\) = (-?\d+)')


def execs(trace):
    """Every execve/execveat of a strace_argv() run (one file per process, hex strings), failed attempts included, as
    (path, ok). Read 8 #1: any exec line this cannot parse is an assertion failure, never skipped."""
    files = sorted(Path(trace).parent.glob(Path(trace).name + ".*"))
    assert files, f"no strace output beside {trace}"
    out = []
    for f in files:
        for l in f.read_text().splitlines():
            if not l.startswith("execve"):
                continue
            m = EXEC_REC.match(l)
            assert m, f"an exec record this parser cannot read ({f.name}): {l[:160]}"
            out.append((bytes.fromhex(m.group(1).replace("\\x", "")).decode("utf-8", "replace"), m.group(2) == "0"))
    return out


class TestPortability(RigCase):
    """order3 portability (the director's ruling, 2026-12-14): a Linux fleet run never execs pmset, ioreg or caffeinate;
    its keep-awake is a no-op reached only after the fleet power predicate PASSed; the Darwin path is the template's."""

    def test_linux_arms_name_no_macos_tool(self):
        for name, n in ((JOB, 2), (STAGE, 2), (CLEANUP, 1)):    # job/stage: power + AWAKE; cleanup: power only
            lines = (HERE / name).read_text().split("\n")
            linux = arm_ranges(lines, "Linux")
            self.assertEqual(len(linux), n, name)
            for a, b in linux:
                for k in range(a, b + 1):
                    self.assertIsNone(MAC_TOOL.search(lines[k]), (name, k + 1, lines[k]))
            # every line that runs pmset/ioreg/caffeinate sits, BY POSITION, inside a Darwin arm (read 7 #9)
            darwin = arm_ranges(lines, "Darwin")
            for k, l in enumerate(lines):
                if MAC_TOOL.search(l) and not l.lstrip().startswith("#") and l.strip() not in MAC_TOOL_TEXT:
                    self.assertTrue(any(a <= k <= b for a, b in darwin), (name, k + 1, l))

    def test_awake_darwin_arm_is_the_template_lines(self):
        tmpl = (B3 / "eavail139_b3p_connect.template.sh").read_text().split("\n")
        for name in (JOB, STAGE):
            blk = awake_block((HERE / name).read_text()).split("\n")
            arms = arm_ranges(blk, "Darwin")
            self.assertEqual(len(arms), 1, name)
            a, b = arms[0]
            self.assertEqual(blk[a:b + 1], tmpl[129:136], name)      # template lines 130-136, byte for byte

    def test_awake_span_is_one_and_the_same_in_both_connects(self):
        self.assertEqual(awake_block((HERE / JOB).read_text()), awake_block((HERE / STAGE).read_text()))
        spec = importlib.util.spec_from_file_location("mk_o3", HERE / "make_connect_order3.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        self.assertEqual(awake_block((HERE / JOB).read_text()), m.AWAKE)

    @unittest.skipUnless(LINUX, "the AWAKE block's Linux arm (uname -s is Linux)")
    def test_linux_awake_needs_the_fleet_predicate_pass(self):
        blk = awake_block((HERE / JOB).read_text())
        pre = 'refuse() { echo "REFUSED: $2"; exit "$1"; }\nOUT=$1\n' + shell_function((HERE / JOB).read_text(), "rec") + "\n"
        post = '\necho "CAF=$CAF SELF=$$"\n'
        with tempfile.TemporaryDirectory(prefix="o3-awake-") as td:
            for k, (power, ok) in enumerate((("power: fleet omni-fleet", True), ("power: AC", False),
                                             ("power: battery 80%, lid open", False), ("", False), ("power: fleet ", False),
                                             ("power: fleet a b", False), ("power: fleet omni-fleet\nx", False), (None, False))):
                env = {"PATH": "/usr/bin:/bin"}
                if power is not None:
                    env["POWER"] = power
                out = Path(td) / f"o{k}"
                out.mkdir()
                p = subprocess.run(["bash", "-c", "set -u; " + pre + blk + post, "x", str(out)], capture_output=True,
                                   text=True, env=env)
                with self.subTest(power=power):
                    if ok:
                        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
                        mm = re.fullmatch(r"CAF=(\d+) SELF=(\d+)\n", p.stdout)
                        self.assertIsNotNone(mm, p.stdout)
                        caf, me = mm.groups()
                        self.assertEqual(caf, me)
                        self.assertEqual((out / "awake.txt").read_text(),
                                         f"{power}\ncaffeinate pid {me}: none: Linux fleet host, no sleep assertion "
                                         "(fleet power predicate PASS)\n")
                    else:
                        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
                        self.assertIn("REFUSED: awake: Linux without a fleet power predicate PASS", p.stdout)
                        self.assertFalse((out / "awake.txt").exists())

    def test_awake_dispatch_by_os_fails_closed(self):
        # a fake uname drives the dispatch; /usr/bin/caffeinate is replaced by a stand-in that only records its run and
        # exits, so no host's real caffeinate is ever started here (read 7 #4)
        blk = awake_block((HERE / JOB).read_text())
        self.assertEqual(blk.count("/usr/bin/uname -s"), 1)
        self.assertEqual(blk.count("/usr/bin/caffeinate -dims -w $$"), 2)
        with tempfile.TemporaryDirectory(prefix="o3-awake-os-") as td:
            cf = Path(td) / "caffeinate-standin"
            cf.write_text('#!/bin/bash\necho "$0 $*" >> "$CAF_MARK"\nexit 0\n')
            cf.chmod(0o755)
            self.assertIsNone(re.search(r"\s", str(cf)), "the stand-in path replaces an unquoted literal")
            b = blk.replace("/usr/bin/uname -s", '"$FAKE_UNAME"').replace("/usr/bin/caffeinate", str(cf))
            pre = ('refuse() { echo "REFUSED: $2"; exit "$1"; }\nOUT=$1\nPOWER="power: fleet omni-fleet"\n'
                   + shell_function((HERE / JOB).read_text(), "rec") + "\n")
            for os_name, msg, standin_ran in (("FreeBSD", "REFUSED: awake: unsupported OS 'FreeBSD'", False),
                                              ("", "REFUSED: awake: unsupported OS ''", False),
                                              ("FAIL", "REFUSED: awake: uname -s failed", False),
                                              # the Darwin arm: the stand-in runs and exits at once, so the arm's own
                                              # process check refuses: it never passes without a live keep-awake
                                              ("Darwin", "REFUSED: caffeinate -dims did not start", True)):
                tag = os_name or "empty"
                u = Path(td) / f"uname-{tag}"
                u.write_text("#!/bin/bash\nexit 1\n" if os_name == "FAIL" else f"#!/bin/bash\necho '{os_name}'\n")
                u.chmod(0o755)
                out, mark = Path(td) / f"out-{tag}", Path(td) / f"mark-{tag}"
                out.mkdir()
                p = subprocess.run(["bash", "-c", "set -u; " + pre + b, "x", str(out)], capture_output=True, text=True,
                                   env={"PATH": "/usr/bin:/bin", "FAKE_UNAME": str(u), "CAF_MARK": str(mark)})
                with self.subTest(os=os_name):
                    self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
                    self.assertIn(msg, p.stdout)
                    self.assertFalse((out / "awake.txt").exists())
                    self.assertEqual(mark.exists(), standin_ran)

    def test_umask_077_comes_before_any_mkdir(self):
        for name in (JOB, STAGE, CLEANUP):
            lines = (HERE / name).read_text().split("\n")
            u = [i for i, l in enumerate(lines) if l == "umask 077"]
            m = [i for i, l in enumerate(lines) if "mkdir" in l and not l.lstrip().startswith("#")]
            self.assertEqual(len(u), 1, name)
            self.assertLess(u[0], min(m), name)

    def test_outputs_are_private_under_an_inherited_umask_0002(self):
        # the fleet's login umask is 0002: OUT and its files must still come out 0700/0600 (D01, the director 2026-12-14)
        for connect, args in ((STAGE, ("stage",)), (JOB, ("submit",))):
            with self.subTest(connect=connect):
                r = self.make()
                old = os.umask(0o002)
                try:
                    rc, out = r.run(connect, *args, str(r.out), r.m)
                finally:
                    os.umask(old)
                self.assertEqual(rc, 0, out)
                self.assertEqual(r.out.stat().st_mode & 0o777, 0o700)
                files = [f for f in r.out.rglob("*") if f.is_file()]
                self.assertGreater(len(files), 3)
                for f in files:
                    self.assertEqual(f.stat().st_mode & 0o077, 0, f)

    def assert_no_forbidden_exec(self, r, trace):
        ex = execs(trace)
        self.assertEqual([l for f in Path(trace).parent.glob(Path(trace).name + ".*") for l in f.read_text().splitlines()
                          if l.startswith(("connect(", "sendto(", "sendmsg(")) and "(INJECTED)" not in l
                          and "AF_UNIX" not in l], [], "a network call was not denied")
        self.assertGreater(len(ex), 10, "the trace is empty")                      # not vacuous
        bad = [e for e in ex if Path(e[0]).name in FORBIDDEN]
        self.assertEqual(bad, [], "a macOS tool was executed (or attempted)")
        ssh = [e for e in ex if Path(e[0]).name == "ssh"]
        self.assertTrue(ssh, "no ssh call at all")
        self.assertEqual({e[0] for e in ssh}, {str(r.t / "bin" / "ssh")}, "an ssh outside the stub was executed")
        return ex

    def assert_calls_in_order(self, r, markers):
        c, pos = r.calls(), 0
        for mk in markers:
            k = next((i for i in range(pos, len(c)) if mk in c[i]), None)
            self.assertIsNotNone(k, f"no ssh call with {mk!r} after call {pos}: {c}")
            pos = k + 1

    @unittest.skipUnless(LINUX, "the exec-trace control (strace, Linux)")
    def test_exec_trace_control_detects_forbidden_tools(self):
        # the detector itself: a run that does call each forbidden tool (PATH stub, absolute missing path, `command`)
        r = self.make()
        trace = r.t / "control-trace.txt"
        script = r.t / "control.sh"
        absent = r.t / "absent dir" / "caffeinate"                                  # never exists; a space in it
        nonstub = r.t / "other" / "ssh"
        nonstub.parent.mkdir()
        nonstub.write_text("#!/bin/bash\nexit 0\n")
        nonstub.chmod(0o755)
        script.write_text(f'pmset -g batt; command ioreg -r; "{absent}" -dims -w $$; ssh x true; "{nonstub}" x; '
                          'python3 -c "import socket; socket.create_connection((\'192.0.2.1\', 22), timeout=2)"; exit 0\n')
        p = subprocess.run(strace_argv(trace) + ["bash", str(script)], capture_output=True, text=True, env=r.env(),
                           stdin=subprocess.DEVNULL)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        ex = execs(trace)
        self.assertTrue({"pmset", "ioreg"} <= {Path(e[0]).name for e in ex}, ex)
        self.assertIn((str(absent), False), ex)                                      # a failed attempt is still seen
        self.assertIn("Network is unreachable", p.stdout + p.stderr)                 # egress denied
        self.assertTrue(r.mark.exists())                                             # and the marker stubs fire
        with self.assertRaises(AssertionError):                                      # the SAME rejection check fires
            self.assert_no_forbidden_exec(r, trace)
        bad = r.t / "bad-trace"                                                      # an unparseable exec record fails
        Path(str(bad) + ".1").write_text('execve(/usr/bin/x, ["x"], 0x0) = 0\n')
        with self.assertRaises(AssertionError):
            execs(bad)

    @unittest.skipUnless(LINUX, "a Linux fleet run")
    def test_linux_runs_exec_no_macos_tool(self):
        _, fleet, _ = predicate(HERE)                                              # "fleet <host>", validated
        self.assertIsNotNone(fleet)
        for mode in ("stage", "submit", "fetch"):
            with self.subTest(mode=mode):
                r = self.make()
                trace = r.t / "strace.txt"
                if mode == "fetch":
                    sc, _ = fetch_scenario(r)
                    r.set(**sc)
                    rc, out = r.run(JOB, "fetch", "12345", str(r.out), r.m, trace=trace)
                else:
                    rc, out = r.run(STAGE if mode == "stage" else JOB, mode, str(r.out), r.m, trace=trace)
                self.assertEqual(rc, 0, out)
                self.assertFalse(r.mark.exists())
                self.assert_no_forbidden_exec(r, trace)
                self.assert_calls_in_order(r, MODE_CALLS[mode])                     # read 8 #2: this mode's own steps
                self.assertTrue((r.out / "awake.txt").is_file())
                aw = (r.out / "awake.txt").read_text().splitlines()
                self.assertEqual(len(aw), 2, aw)
                self.assertEqual(aw[0], f"power: {fleet}")
                self.assertRegex(aw[1], r"^caffeinate pid \d+: none: Linux fleet host, no sleep assertion "
                                        r"\(fleet power predicate PASS\)$")

    def disposable_checkout(self, td, edit):
        """A bare + sparse clone of the harness's origin with ONE extra commit on main that rewrites this host's
        fleet-hosts.txt row by edit(row) (None drops it). Returns (clone, M)."""
        mid = Path("/etc/machine-id").read_text().strip()
        t = Path(td)
        bare, clone = t / "origin.git", t / "clone"
        g = ["git", "-c", "user.name=t", "-c", "user.email=t@invalid", "-c", "core.hooksPath=/dev/null"]
        subprocess.run(["git", "clone", "-q", "--bare", "--shared", str(SHARED["bare"]), str(bare)], check=True)
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", "-b", "main", str(bare), str(clone)], check=True)
        sparse = sorted({B + "/", "docs/orchestration/fleet-hosts.txt", *pinned_paths(JOB), *pinned_paths(STAGE)})
        subprocess.run(["git", "-C", str(clone), "sparse-checkout", "set", "--no-cone", *sparse], check=True)
        subprocess.run(["git", "-C", str(clone), "checkout", "-q", "main"], check=True)
        hosts = clone / "docs/orchestration/fleet-hosts.txt"
        rows = hosts.read_text().split("\n")
        mine = [i for i, l in enumerate(rows) if l.split("\t", 1)[0] == mid]
        self.assertEqual(len(mine), 1, "this host is not listed once in the allowlist")
        new = edit(rows[mine[0]])
        rows = rows[:mine[0]] + ([] if new is None else [new]) + rows[mine[0] + 1:]
        hosts.write_text("\n".join(rows))
        subprocess.run(g + ["-C", str(clone), "commit", "-q", "-am", "edit this host's row"], check=True)
        subprocess.run(["git", "-C", str(clone), "push", "-q", "origin", "main"], check=True)
        m = subprocess.run(["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True, text=True,
                           check=True).stdout.strip()
        return clone, m

    @unittest.skipUnless(LINUX, "a Linux host that the committed allowlist excludes")
    def test_linux_host_not_in_the_allowlist_makes_no_call(self):
        # read 7 (#2): the FULL launchers against a disposable checkout whose committed fleet-hosts.txt drops this host:
        # every mode refuses with exit 3 at the predicate, before any ssh, and no macOS tool runs; egress is denied
        mid = Path("/etc/machine-id").read_text().strip()
        with tempfile.TemporaryDirectory(prefix="o3-noallow-") as td:
            clone, m = self.disposable_checkout(td, lambda row: None)
            for connect, args in ((STAGE, ("stage",)), (JOB, ("submit",)), (JOB, ("fetch", "12345"))):
                with self.subTest(connect=connect, mode=args[0]):
                    r = self.make()
                    r.clone, r.m = clone, m
                    r.extra_env = {"POWER": "power: fleet omni-fleet"}           # an inherited label changes nothing
                    if args[0] == "fetch":
                        sc, _ = fetch_scenario(r)
                        r.set(**sc)
                    trace = r.t / "strace.txt"
                    rc, out = r.run(connect, *args, str(r.out), m, trace=trace)
                    self.assertEqual(rc, 3, out)
                    self.assertIn(f"REFUSED: power: machine-id {mid} is listed 0 times", out)
                    self.assertEqual(r.calls(), [])
                    ex = execs(trace)
                    self.assertGreater(len(ex), 3)
                    self.assertEqual([e for e in ex if Path(e[0]).name in FORBIDDEN | {"ssh"}], [])
                    self.assertFalse(r.out.exists())

    @unittest.skipUnless(LINUX, "the awake record's POWER comes from THIS run's predicate")
    def test_linux_awake_records_this_runs_predicate(self):
        # read 8 (#8): this host's committed label is changed and a conflicting POWER is inherited: the run must record
        # the NEW committed label (the predicate's own result), and only then reach its ssh steps
        with tempfile.TemporaryDirectory(prefix="o3-label-") as td:
            clone, m = self.disposable_checkout(td, lambda row: "\t".join([row.split("\t")[0], "o3-label-test",
                                                                           *row.split("\t")[2:]]))
            for connect, mode in ((STAGE, "stage"), (JOB, "submit")):
                with self.subTest(mode=mode):
                    r = self.make()
                    r.clone, r.m = clone, m
                    r.extra_env = {"POWER": "power: fleet omni-fleet"}
                    trace = r.t / "strace.txt"
                    rc, out = r.run(connect, mode, str(r.out), m, trace=trace)
                    self.assertEqual(rc, 0, out)
                    self.assertTrue((r.out / "awake.txt").is_file())
                    aw = (r.out / "awake.txt").read_text().splitlines()
                    self.assertEqual(len(aw), 2, aw)
                    self.assertEqual(aw[0], "power: fleet o3-label-test")
                    self.assert_no_forbidden_exec(r, trace)
                    self.assert_calls_in_order(r, MODE_CALLS[mode])

    @unittest.skipUnless(DARWIN, "the Darwin keep-awake (macOS only)")
    def test_darwin_run_holds_caffeinate(self):
        r = self.make()
        rc, out = r.run(STAGE, "stage", str(r.out), r.m)
        self.assertEqual(rc, 0, out)
        aw = (r.out / "awake.txt").read_text().splitlines()
        self.assertEqual(aw[0], "power: AC")
        self.assertRegex(aw[1], r"^caffeinate pid \d+: /usr/bin/caffeinate -dims -w \d+$")


def shell_function(text, name):
    """The generated function `name() {` ... its closing `}` at column 0, from a connect's text."""
    lines = text.split("\n")
    i = [k for k, l in enumerate(lines) if l == name + "() {"]
    assert len(i) == 1, f"{name}() found {len(i)} times"
    j = next((k for k in range(i[0], len(lines)) if lines[k] == "}"), None)
    assert j is not None, f"{name}() has no closing brace"
    return "\n".join(lines[i[0]:j + 1])


FAKE_SSH = """#!/bin/bash
# the stand-in for ${SSH[@]}: `start` marks that it ran; echo copies stdin; rc N exits N; slow S F sleeps S s, then writes F
d=$(dirname "$0"); echo "$$" >> "$d/started"
case "$1" in
  echo) cat ;;
  rc) exit "$2" ;;
  slow) sleep "$2"; echo done > "$3" ;;
esac
"""


class TestSshLiveSupervision(unittest.TestCase):
    """KI 122: ssh_live, taken from each generated connect and run alone (a self-contained function, for the launcher
    lib's Phase 2). The ssh child is supervised: it is TERMed when CAF or the launcher dies, and a CAF that died during
    the call refuses (3)."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.t = Path(self.td.name)
        (self.t / "ssh").write_text(FAKE_SSH)
        os.chmod(self.t / "ssh", 0o755)

    def tearDown(self):
        self.td.cleanup()

    def script(self, name, body, caf="sleep 60 & CAF=$!"):
        text = (HERE / name).read_text()
        fn = shell_function(text, "alive") + "\n" + shell_function(text, "ssh_live")
        p = self.t / "run.sh"
        p.write_text(f"#!/bin/bash\nset -C\nexec 7>&1\nSSH=({self.t}/ssh)\n{fn}\n{caf}\necho $$ > {self.t}/launcher.pid\n{body}\n")
        return p

    def run_sh(self, p, timeout=30):
        return subprocess.run(["bash", str(p)], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)

    def test_stdin_and_status_pass_through(self):
        for name in (JOB, STAGE):
            (self.t / "in.txt").write_text("a\nb\n")
            p = self.script(name, f'out=$(ssh_live echo < {self.t}/in.txt); echo "[$out]"\n'
                                  'ssh_live rc 5; echo "rc=$?"\nssh_live rc 0 && echo "rc0"\nkill $CAF')
            r = self.run_sh(p)
            self.assertEqual(r.stdout, "[a\nb]\nrc=5\nrc0\n", (name, r.stderr))

    def test_dead_caf_before_the_call_starts_no_ssh(self):
        p = self.script(JOB, "kill $CAF; wait $CAF 2>/dev/null; ssh_live rc 0; echo unreachable")
        r = self.run_sh(p)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("is no longer running", r.stdout)
        self.assertNotIn("unreachable", r.stdout)
        self.assertFalse((self.t / "started").exists(), "an ssh ran after CAF had died")

    def test_caf_dying_mid_call_kills_the_child_and_refuses(self):
        for name in (JOB, STAGE):
            for f in ("started", "marker"):
                (self.t / f).unlink(missing_ok=True)
            p = self.script(name, f"( sleep 1; kill $CAF ) & ssh_live slow 4 {self.t}/marker; echo unreachable rc=$?")
            r = self.run_sh(p)
            self.assertEqual(r.returncode, 3, (name, r.stdout, r.stderr))
            self.assertIn("stopped during an ssh call", r.stdout, name)
            self.assertTrue((self.t / "started").exists(), name)
            time.sleep(4.5)
            self.assertFalse((self.t / "marker").exists(), f"{name}: the ssh child finished after CAF died")

    def test_launcher_killed_mid_call_kills_the_child(self):
        # Linux's arm: CAF is the launcher itself; the watcher outlives a SIGKILLed launcher and TERMs the child
        for f in ("started", "marker", "launcher.pid"):
            (self.t / f).unlink(missing_ok=True)
        p = self.script(JOB, f"ssh_live slow 4 {self.t}/marker; echo unreachable", caf="CAF=$$")
        proc = subprocess.Popen(["bash", str(p)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        for _ in range(50):
            if (self.t / "started").exists():
                break
            time.sleep(0.1)
        self.assertTrue((self.t / "started").exists(), "the ssh stand-in never started")
        proc.kill(); proc.wait()
        time.sleep(5)
        self.assertFalse((self.t / "marker").exists(), "the ssh child finished after its launcher was killed")

    def test_launcher_killed_with_caf_alive_kills_the_child(self):
        # Darwin's arm: caffeinate (here a stand-in that outlives the launcher) is still running; the watcher's own
        # launcher check TERMs the child
        for f in ("started", "marker"):
            (self.t / f).unlink(missing_ok=True)
        p = self.script(JOB, f"echo $CAF > {self.t}/caf.pid; ssh_live slow 4 {self.t}/marker; echo unreachable")
        proc = subprocess.Popen(["bash", str(p)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        for _ in range(50):
            if (self.t / "started").exists():
                break
            time.sleep(0.1)
        self.assertTrue((self.t / "started").exists(), "the ssh stand-in never started")
        proc.kill(); proc.wait()
        time.sleep(5)
        caf = int((self.t / "caf.pid").read_text())
        try:
            self.assertFalse((self.t / "marker").exists(), "the ssh child finished after its launcher was killed")
        finally:
            try:
                os.kill(caf, 9)
            except ProcessLookupError:
                pass

    def test_a_live_caf_lets_a_long_call_finish(self):
        p = self.script(JOB, f"ssh_live slow 2 {self.t}/marker; echo rc=$?; kill $CAF")
        r = self.run_sh(p)
        self.assertEqual((r.returncode, r.stdout), (0, "rc=0\n"), r.stderr)
        self.assertTrue((self.t / "marker").exists())

    def test_same_function_in_both_connects(self):
        for f in ("alive", "ssh_live"):
            self.assertEqual(shell_function((HERE / JOB).read_text(), f), shell_function((HERE / STAGE).read_text(), f))

    def zombie(self):
        """A pid that has exited but is not reaped (this test process is its parent): kill -0 still succeeds on it."""
        z = subprocess.Popen(["true"], stdin=subprocess.DEVNULL)
        for _ in range(50):
            try:
                if os.waitid(os.P_PID, z.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None:
                    break
            except ChildProcessError:
                break
            time.sleep(0.05)
        os.kill(z.pid, 0)                     # the premise: a zombie passes kill -0
        return z

    def test_alive_is_false_for_a_zombie(self):
        # read 1 #1: kill -0 succeeds on a zombie; alive must not
        z = self.zombie()
        try:
            p = self.script(JOB, f'alive {z.pid}; echo "z=$?"; alive $$; echo "me=$?"; alive 999999999; echo "none=$?"; kill $CAF')
            r = self.run_sh(p)
            self.assertEqual(r.stdout, "z=1\nme=0\nnone=1\n", r.stderr)
        finally:
            z.wait()

    def test_a_zombie_caf_starts_no_ssh(self):
        z = self.zombie()
        try:
            p = self.script(JOB, "ssh_live rc 0; echo unreachable", caf=f"CAF={z.pid}")
            r = self.run_sh(p)
            self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
            self.assertIn("is no longer running", r.stdout)
            self.assertFalse((self.t / "started").exists(), "an ssh ran while CAF was a zombie")
        finally:
            z.wait()

    def test_launcher_killed_and_unreaped_kills_the_child(self):
        # read 1 #1: the launcher is SIGKILLed and stays a zombie (its parent, this test, does not reap it yet); the call
        # runs in a command substitution, whose subshell survives the launcher. CAF is a separate process that stays
        # alive (delta read #6: with CAF=$$ the CAF check alone would see the zombie), so only the launcher check acts.
        for f in ("started", "marker"):
            (self.t / f).unlink(missing_ok=True)
        p = self.script(JOB, f'echo $CAF > {self.t}/caf.pid; x=$(ssh_live slow 4 {self.t}/marker); echo "rc=$?" > {self.t}/sub-rc')
        proc = subprocess.Popen(["bash", str(p)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        try:
            for _ in range(50):
                if (self.t / "started").exists():
                    break
                time.sleep(0.1)
            self.assertTrue((self.t / "started").exists(), "the ssh stand-in never started")
            os.kill(proc.pid, 9)              # no wait: the launcher stays a zombie while the child would finish
            time.sleep(5)
            self.assertFalse((self.t / "marker").exists(), "the ssh child finished while its launcher was an unreaped zombie")
        finally:
            proc.wait()
            try:
                os.kill(int((self.t / "caf.pid").read_text()), 9)
            except (OSError, ValueError):
                pass

    def test_a_stopped_child_is_still_ended(self):
        # read 1 #2: a SIGSTOPped ssh keeps TERM pending; the watcher's CONT resumes it into that TERM, so the call returns
        # (3) instead of waiting for a resume (delta read #3: no KILL follows)
        for f in ("started", "marker"):
            (self.t / f).unlink(missing_ok=True)
        p = self.script(JOB, f'( while [ ! -s {self.t}/started ]; do sleep 0.1; done; kill -STOP $(head -1 {self.t}/started); '
                             f'sleep 0.5; kill $CAF ) & ssh_live slow 6 {self.t}/marker; echo unreachable')   # 6 s: the stand-in's orphaned sleep holds the captured pipe
        try:
            r = self.run_sh(p, timeout=15)
        except subprocess.TimeoutExpired:
            self.fail("ssh_live waited on a stopped child after CAF died")
        finally:
            for pid in (self.t / "started").read_text().split() if (self.t / "started").exists() else []:
                for sig in (18, 9):
                    try:
                        os.kill(int(pid), sig)
                    except ProcessLookupError:
                        pass
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("stopped during an ssh call", r.stdout)
        self.assertFalse((self.t / "marker").exists())


class TestRec(unittest.TestCase):
    """KI 123: rec FILE CMD..., taken from each generated connect and run alone: FILE exists only if CMD and the write
    both succeeded; never a partial FILE, never a temp left behind."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.t = Path(self.td.name)

    def tearDown(self):
        os.chmod(self.t, 0o700)
        self.td.cleanup()

    def rec(self, body, name=JOB):
        fn = shell_function((HERE / name).read_text(), "rec")
        p = self.t / "run.sh"
        p.write_text(f"#!/bin/bash\nset -C\n{fn}\n{body}\n")
        return subprocess.run(["bash", str(p)], capture_output=True, text=True, timeout=30, cwd=self.t)

    def left(self, d):
        return sorted(x.name for x in Path(d).iterdir() if ".rec-" in x.name)

    def test_a_good_record(self):
        for name in (JOB, STAGE):
            f = self.t / f"good-{name}.txt"
            r = self.rec(f'rec {f} echo hello; echo "rc=$?"', name)
            self.assertEqual(r.stdout, "rc=0\n", r.stderr)
            self.assertEqual(f.read_text(), "hello\n")
        self.assertEqual(self.left(self.t), [])

    def test_a_failing_command_leaves_no_file(self):
        f = self.t / "x.txt"
        r = self.rec(f'rec {f} sh -c "echo partial; exit 4"; echo "rc=$?"')
        self.assertEqual(r.stdout, "rc=1\n")
        self.assertFalse(f.exists())
        self.assertIn("not written (rc 4)", r.stderr)
        self.assertEqual(self.left(self.t), [])

    def test_a_failing_middle_of_a_group_leaves_no_file(self):
        f = self.t / "g.txt"
        r = self.rec(f'lines() {{ echo one && false && echo three; }}\nrec {f} lines; echo "rc=$?"')
        self.assertEqual(r.stdout, "rc=1\n")
        self.assertFalse(f.exists())

    def test_a_directory_appearing_at_file_is_not_a_record(self):
        # read 1 #6: plain ln into a directory that appeared at FILE links inside it and succeeds; rec's -ef refuses that
        f = self.t / "d.txt"
        r = self.rec(f'rec {f} sh -c "mkdir {f}; echo x"; echo "rc=$?"')
        self.assertEqual(r.stdout, "rc=1\n", r.stderr)
        self.assertTrue(f.is_dir())
        self.assertEqual(self.left(self.t), [])
        self.assertEqual(list(f.iterdir()), [], "the link ln made inside the directory was left (delta read #4)")

    def test_rec_removes_only_its_own_temp(self):
        # read 1 #7: the temp is mktemp's (unique, exclusive); a failing rec leaves any other .rec- file alone
        f, other = self.t / "o.txt", self.t / "o.txt.rec-keep"
        other.write_text("someone else's\n")
        r = self.rec(f'rec {f} false; echo "rc=$?"; rec {f} echo ok; echo "rc=$?"')
        self.assertEqual(r.stdout, "rc=1\nrc=0\n", r.stderr)
        self.assertTrue(other.exists(), "rec removed a .rec- file it did not make")   # a FAIL, not a read ERROR
        self.assertEqual(other.read_text(), "someone else's\n")
        self.assertEqual(f.read_text(), "ok\n")
        self.assertEqual(self.left(self.t), ["o.txt.rec-keep"])

    def test_an_existing_file_or_link_is_refused_and_kept(self):
        f, l = self.t / "e.txt", self.t / "l.txt"
        f.write_text("old\n")
        l.symlink_to(self.t / "nowhere")
        r = self.rec(f'rec {f} echo new; echo "rc=$?"; rec {l} echo new; echo "rc=$?"')
        self.assertEqual(r.stdout, "rc=1\nrc=1\n")
        self.assertEqual(f.read_text(), "old\n")
        self.assertFalse((self.t / "nowhere").exists())

    def test_an_unwritable_directory_leaves_no_file(self):
        d = self.t / "ro"
        d.mkdir()
        os.chmod(d, 0o500)
        try:
            r = self.rec(f'rec {d}/x.txt echo hi; echo "rc=$?"')
        finally:
            os.chmod(d, 0o700)
        self.assertEqual(r.stdout, "rc=1\n")
        self.assertEqual(list(d.iterdir()), [])

    def test_usage(self):
        r = self.rec(f'rec {self.t}/u.txt; echo "rc=$?"; rec "" echo x; echo "rc=$?"')
        self.assertEqual(r.stdout, "rc=1\nrc=1\n")
        self.assertFalse((self.t / "u.txt").exists())
        # read 1 #8: no argument at all, under set -u, is the usage refusal, not an unbound-variable abort
        r = self.rec('set -u; rec; echo "rc=$?"')
        self.assertEqual(r.stdout, "rc=1\n", r.stderr)
        self.assertIn("rec: usage", r.stderr)

    def test_same_function_in_both_connects(self):
        self.assertEqual(shell_function((HERE / JOB).read_text(), "rec"), shell_function((HERE / STAGE).read_text(), "rec"))

    def test_every_record_write_in_both_connects_is_checked(self):
        # no bare `date ... > "$OUT/...` or `echo ... > "$OUT/...` statement is left, and every rec call is followed by
        # its own `||` (on its line, or on the continuation line after a trailing backslash)
        bare = re.compile(r'^\s*(date|echo|grep|printf)\b[^|&]*>\s*"\$OUT/[^"]*"\s*$')
        for name in (JOB, STAGE):
            lines = (HERE / name).read_text().split("\n")
            self.assertEqual([l for l in lines if bare.match(l)], [], name)
            # read 1 #9: no grouped `{ ...; } > "$OUT/...` record either (its status is the last command's)
            grouped = [l for k, l in enumerate(lines) if re.search(r'\}\s*>\|?\s*"\$OUT/', l)
                       or (re.match(r'^\s*>\|?\s*"\$OUT/', l) and re.search(r'\}\s*\\$', lines[k - 1]))]
            self.assertEqual(grouped, [], name)
            calls = [k for k, l in enumerate(lines) if re.match(r'^\s*(\w+=\$\?; )?rec "\$OUT/', l)]
            self.assertEqual(len(calls), 7, name)          # exact: a record write added or turned direct changes it (read 1)
            for k in calls:
                ok = " || " in lines[k] or (lines[k].endswith("\\") and lines[k + 1].lstrip().startswith("|| "))
                self.assertTrue(ok, f"{name}:{k + 1}: a rec call without its status check: {lines[k]}")


class TestRecordEnd(unittest.TestCase):
    """KI 123: the job connect's jobid.txt line and its final end_utc.txt/RECFAIL lines, taken from the generated
    connect and run with rec: a record that failed after remote work began ends the run in exit 7, never OK."""

    def lines_from(self, first_prefix, n):
        lines = (HERE / JOB).read_text().split("\n")
        i = [k for k, l in enumerate(lines) if l.startswith(first_prefix)]
        self.assertEqual(len(i), 1, first_prefix)
        return "\n".join(lines[i[0]:i[0] + n])

    def run_block(self, block, pre, out_writable=True):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "OUT"
            out.mkdir()
            fn = shell_function((HERE / JOB).read_text(), "rec")
            sh = Path(t) / "b.sh"
            sh.write_text(f'#!/bin/bash\nset -C\nrefuse() {{ echo "REFUSED: $2"; exit "$1"; }}\n{fn}\nOUT={out}\n{pre}\n{block}\n'
                          'echo "END RECFAIL=[$RECFAIL]"\n')
            if not out_writable:
                os.chmod(out, 0o500)
            try:
                p = subprocess.run(["bash", str(sh)], capture_output=True, text=True, timeout=30)
            finally:
                os.chmod(out, 0o700)
            return p.returncode, p.stdout, sorted(x.name for x in out.iterdir())

    def end_block(self):
        # the prefix stops before the status check, so a mutant of the check is exercised, not an extraction miss
        return self.lines_from('rec "$OUT/end_utc.txt" date -u +%FT%TZ', 2)

    def test_a_clean_end(self):
        rc, out, files = self.run_block(self.end_block(), "RECFAIL=")
        self.assertEqual((rc, files), (0, ["end_utc.txt"]), out)

    def test_an_earlier_failed_record_ends_in_7(self):
        rc, out, files = self.run_block(self.end_block(), 'RECFAIL=" jobid.txt"')
        self.assertEqual(rc, 7, out)
        self.assertIn("REFUSED: record(s) not written: jobid.txt.", out)
        self.assertNotIn("END RECFAIL", out)

    def test_a_failed_end_record_ends_in_7(self):
        rc, out, files = self.run_block(self.end_block(), "RECFAIL=", out_writable=False)
        self.assertEqual((rc, files), (7, []), out)
        self.assertIn("record(s) not written: end_utc.txt.", out)

    def test_a_failed_jobid_record_is_named_and_the_run_goes_on(self):
        block = self.lines_from('  rec "$OUT/jobid.txt" echo "$jid"', 2)
        rc, out, files = self.run_block(block, "RECFAIL=; jid=12345", out_writable=False)
        self.assertEqual((rc, files), (0, []), out)
        self.assertIn("RECORD FAILED: jobid.txt (job 12345 is submitted and logged; its registration still runs)", out)
        self.assertIn("END RECFAIL=[ jobid.txt]", out)
        rc, out, files = self.run_block(block, "RECFAIL=; jid=12345")
        self.assertEqual((rc, files), (0, ["jobid.txt"]), out)
        self.assertIn("END RECFAIL=[]", out)


def block_between(text, first_prefix, last):
    """Lines from the ONE line starting with first_prefix to the first line after it equal to last, from a connect."""
    lines = text.split("\n")
    i = [k for k, l in enumerate(lines) if l.startswith(first_prefix)]
    assert len(i) == 1, f"{first_prefix!r} found {len(i)} times"
    j = next((k for k in range(i[0], len(lines)) if lines[k] == last), None)
    assert j is not None, f"no {last!r} after {first_prefix!r}"
    return "\n".join(lines[i[0]:j + 1])


class TestStopScan(unittest.TestCase):
    """KI 123/129 read 1 (#11, #12): the STOP decision is the scan of the logs, not its receipt. A [STOP] line after
    binary bytes is found; an unreadable log counts as a STOP; a STOP-LINES.txt that cannot be written is named in
    RECFAIL while the STOP still stands; after a STOP every later refusal of the job's fetch exits 8."""

    # extracted from the comment line before the scan, so a mutant of the grep line itself is exercised (delta read #7)
    BLOCKS = {JOB: ("  # KI 123/129 (read 1): the STOP decision is the scan", "  fi"),
              STAGE: ("# KI 123 (read 1): the STOP decision is the scan", "GRC=")}

    def run_scan(self, name, logs, out_writable=True, after="", errexit=False):
        text = (HERE / name).read_text()
        blk = block_between(text, *self.BLOCKS[name])
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "OUT"
            out.mkdir()
            for f, b in logs.items():
                (out / f).write_bytes(b)
            sh = Path(t) / "s.sh"
            sh.write_text(f'#!/bin/bash\nset -C{" -e" if errexit else ""}\nrefuse() {{ echo "REFUSED: $2"; exit "$1"; }}\n'
                          f'{shell_function(text, "rec")}\n'
                          f'OUT={out}\nRECFAIL=\n{blk}\nprintf "STOPS=[%s] RECFAIL=[%s]\\n" "$STOPS" "$RECFAIL"\n{after}\n')
            if not out_writable:
                os.chmod(out, 0o500)
            try:
                p = subprocess.run(["bash", str(sh)], capture_output=True, text=True, timeout=30)
            finally:
                os.chmod(out, 0o700)
            stop = (out / "STOP-LINES.txt").read_text() if (out / "STOP-LINES.txt").exists() else None
            return p.returncode, p.stdout, stop

    def logs(self, name, out=b"", err=b""):
        return {"job.out": out, "job.err": err} if name == JOB else {"stage.out": out}

    def test_no_stop_is_an_empty_record(self):
        for name in (JOB, STAGE):
            rc, out, stop = self.run_scan(name, self.logs(name, b"fine\n", b"also fine\n"), after="refuse 6 later")
            self.assertEqual((rc, stop), (6, ""), (name, out))
            self.assertIn("STOPS=[] RECFAIL=[]", out, name)

    def test_a_stop_after_binary_bytes_is_found(self):
        for name in (JOB, STAGE):
            log = b"x\x00y\n[STOP] C-ZZ: after a NUL\n"
            logs = self.logs(name, log, log) if name == JOB else self.logs(name, log)
            rc, out, stop = self.run_scan(name, logs)
            self.assertIn("[STOP] C-ZZ: after a NUL", stop or "", (name, out))
            self.assertIn("STOPS=[[STOP] C-ZZ: after a NUL", out, name)

    def test_an_unreadable_log_counts_as_a_stop(self):
        for name in (JOB, STAGE):
            logs = {"job.out": b"fine\n"} if name == JOB else {}          # job.err / stage.out missing: grep 2
            rc, out, stop = self.run_scan(name, logs)
            self.assertIn("[STOP-UNKNOWN] grep rc 2", out, name)
            self.assertIn("[STOP-UNKNOWN] grep rc 2", stop or "", name)

    def test_an_unwritable_receipt_keeps_the_stop(self):
        for name in (JOB, STAGE):
            logs = self.logs(name, b"[STOP] C-YY\n")
            rc, out, stop = self.run_scan(name, logs, out_writable=False)
            self.assertIsNone(stop, name)
            self.assertIn("RECORD FAILED: STOP-LINES.txt", out, name)
            self.assertIn("STOPS=[[STOP] C-YY] RECFAIL=[ STOP-LINES.txt]", out, name)

    def test_the_scan_is_safe_under_errexit(self):
        # delta read #1: under an inherited errexit, grep's 1 (no line) and 2 (unreadable) must not end the run early
        for name in (JOB, STAGE):
            rc, out, stop = self.run_scan(name, self.logs(name, b"fine\n", b"fine\n"), errexit=True)
            self.assertEqual((rc, stop), (0, ""), (name, out))
            self.assertIn("STOPS=[] RECFAIL=[]", out, name)
            rc, out, stop = self.run_scan(name, {"job.out": b"fine\n"} if name == JOB else {}, errexit=True)
            self.assertIn("[STOP-UNKNOWN] grep rc 2", out, name)

    def stage_through(self, last, ssh, out_writable=True):
        text = (HERE / STAGE).read_text()
        blk = block_between(text, self.BLOCKS[STAGE][0], last)
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "OUT"
            out.mkdir()
            (out / "stage.out").write_bytes(b"[STOP] C-WW: stage\n")
            sh = Path(t) / "s.sh"
            sh.write_text(f'#!/bin/bash\nset -C\nrefuse() {{ echo "REFUSED: $2"; exit "$1"; }}\n{shell_function(text, "rec")}\n'
                          f'{ssh}\nOUT={out}\nRECFAIL=\nsrc=0\nHOST=h\nRB=(x)\nROOT=/r\n{blk}\necho "PAST THE BLOCK"\n')
            if not out_writable:
                os.chmod(out, 0o500)
            try:
                p = subprocess.run(["bash", str(sh)], capture_output=True, text=True, timeout=30)
            finally:
                os.chmod(out, 0o700)
            return p.returncode, p.stdout

    def test_stage_prints_a_stop_before_its_downloads(self):
        # delta read #2: a caffeinate lost in the first download exits 3 at once; the STOP must already be printed
        rc, out = self.stage_through("done", 'ssh_live() { echo "REFUSED: caffeinate (zz) stopped during an ssh call" >&2; exit 3; }')
        self.assertEqual(rc, 3, out)
        self.assertIn("[STOP] C-WW: stage", out)

    def test_stage_stop_branch_uses_the_scan_not_the_receipt(self):
        # delta read #8: with the STOP receipt unwritable, the stage's STOP branch still refuses 8 and names it
        rc, out = self.stage_through("fi", "ssh_live() { echo content; }", out_writable=False)
        self.assertEqual(rc, 8, out)
        self.assertIn("the stage STOPped (rc 0)", out)
        self.assertRegex(out, r"Records not written:.* STOP-LINES\.txt")

    def test_after_a_stop_every_refusal_of_the_fetch_exits_8(self):
        rc, out, stop = self.run_scan(JOB, self.logs(JOB, b"[STOP] C-XX\n"), after='refuse 6 "the tar failed"')
        self.assertEqual(rc, 8, out)
        self.assertIn("REFUSED: the tar failed", out)
        self.assertIn("REFUSED: exit 8, not 6: the job STOPped", out)
        rc, out, stop = self.run_scan(JOB, self.logs(JOB, b"fine\n"), after='refuse 6 "the tar failed"')
        self.assertEqual(rc, 6, out)


class TestSubmitLog(unittest.TestCase):
    """KI 122 read 1 (#5): a submission call that failed after sbatch printed an id (a caffeinate lost mid-call) logs
    that id before refusing, so the next fence counts the job; a failed call with no id is the plain refusal."""

    def run_submit(self, printed, rc, errexit=False):
        text = (HERE / JOB).read_text()
        blk = block_between(text, '  raw=$(ssh_live "$HOST" "${RB[*]} \\"sbatch --parsable', "  fi")
        with tempfile.TemporaryDirectory() as t:
            out, log = Path(t) / "OUT", Path(t) / "log.txt"
            out.mkdir()
            log.write_text("")
            sh = Path(t) / "s.sh"
            sh.write_text(f'#!/bin/bash\nset -C{" -e" if errexit else ""}\nrefuse() {{ echo "REFUSED: $2"; exit "$1"; }}\n'
                          f"ssh_live() {{ printf '%s' '{printed}'; return {rc}; }}\n"
                          f'OUT={out}\nLOG={log}\nLIMIT_S=1800\nNAME=eav139_zz\nHOST=h\nRB=(x)\nROOT=/r\n{blk}\necho "PAST raw=[$raw]"\n')
            p = subprocess.run(["bash", str(sh)], capture_output=True, text=True, timeout=30)
            return p.returncode, p.stdout, log.read_text()

    def test_a_printed_id_from_a_failed_call_is_logged(self):
        rc, out, log = self.run_submit("4242", 3)
        self.assertEqual((rc, log), (6, "4242 1800 eav139_zz\n"), out)
        self.assertIn("sbatch printed job 4242 but the call failed (rc 3): the job IS submitted and logged", out)

    def test_a_printed_id_is_logged_under_errexit(self):
        # delta read #1: under an inherited errexit the failed call must still reach the log append
        rc, out, log = self.run_submit("4244;cluster", 3, errexit=True)
        self.assertEqual((rc, log), (6, "4244 1800 eav139_zz\n"), out)

    def test_a_failed_call_with_no_id_is_the_plain_refusal(self):
        rc, out, log = self.run_submit("", 255)
        self.assertEqual((rc, log), (6, ""), out)
        self.assertIn("REFUSED: the submission failed; see submit.err", out)

    def test_a_good_call_goes_on(self):
        rc, out, log = self.run_submit("4243", 0)
        self.assertEqual((rc, log), (0, ""), out)
        self.assertIn("PAST raw=[4243]", out)


class TestStageRc(unittest.TestCase):
    """KI 123 read 1 (#10): the stage's PASS checks use each download's own status (GRC), not its .rc receipt, so a
    .rc receipt that cannot be written is named in RECFAIL and the run still reaches its PASS checks."""

    def test_a_failed_rc_receipt_does_not_stop_the_pass_checks(self):
        text = (HERE / STAGE).read_text()
        blk = block_between(text, "GRC=", "done") + "\n" + block_between(text, "# a PASS needs both records (read 1)", "done")
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "OUT"
            out.mkdir()
            (out / "get-refs.json.rc").write_text("1\n")          # a receipt already there: rec refuses to write it
            sh = Path(t) / "s.sh"
            sh.write_text(f'#!/bin/bash\nset -C\nrefuse() {{ echo "REFUSED: $2"; exit "$1"; }}\n{shell_function(text, "rec")}\n'
                          "ssh_live() { echo content; }\n"
                          f'OUT={out}\nRECFAIL=\nHOST=h\nRB=(x)\nROOT=/r\n{blk}\necho "PASS CHECKS OK RECFAIL=[$RECFAIL]"\n')
            p = subprocess.run(["bash", str(sh)], capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("RECORD FAILED: get-refs.json.rc", p.stdout)
        self.assertIn("PASS CHECKS OK RECFAIL=[ get-refs.json.rc]", p.stdout)

    def test_a_failed_download_still_refuses(self):
        text = (HERE / STAGE).read_text()
        blk = block_between(text, "GRC=", "done") + "\n" + block_between(text, "# a PASS needs both records (read 1)", "done")
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "OUT"
            out.mkdir()
            sh = Path(t) / "s.sh"
            sh.write_text(f'#!/bin/bash\nset -C\nrefuse() {{ echo "REFUSED: $2"; exit "$1"; }}\n{shell_function(text, "rec")}\n'
                          'ssh_live() { case "$2" in *stage.log*) echo partial; return 1;; *) echo content;; esac; }\n'
                          f'OUT={out}\nRECFAIL=\nHOST=h\nRB=(x)\nROOT=/r\n{blk}\necho "PASS CHECKS OK"\n')
            p = subprocess.run(["bash", str(sh)], capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 7, p.stdout + p.stderr)
        self.assertIn("stage.log could not be read", p.stdout)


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
            # the committed connect is the built text with the fleet power predicate rendered (#2167's render_power)
            self.assertEqual(self.gen.render_power.apply(text), (HERE / name).read_text(), name)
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
            # the reviewed template lines kept, pinned exactly (r2: the stage's exemption block went, 105 -> 95; r5: the
            # job keeps the template's jobid line and its 13-line reg_row block, 266 -> 280; rev 6: the fence's squeue line
            # is replaced by its --all form, 280 -> 279; KI 120: the D2 grammar's 9 lines and the fence matcher's 7 are
            # replaced, 279 -> 263; order3 portability: the 9 caffeinate lines (template 129-137) become AWAKE, job 263 -> 254,
            # stage 95 -> 86; KI 122/123 + read 1 (12-16): start/end/ssh_live/code.txt, and the job's submit, jobid, two
            # STOP blocks: job 229 -> 211, stage 86 -> 79)
            self.assertEqual(nkept, {JOB: 211, STAGE: 79}[name], name)

    def test_blocks_are_the_pinned_list(self):
        for name, blocks in self.gen.OUTPUTS.items():
            _, spans = self.gen.build_one(blocks())
            firsts = [self.tmpl[i] for i, _ in sorted(spans)]
            pins = PINNED_BLOCKS[name]
            self.assertEqual(len(firsts), len(pins), (name, firsts))
            for got, pin in zip(firsts, pins):
                self.assertTrue(got.startswith(pin), (name, got, pin))

    def test_the_generator_holds_the_same_span_table(self):
        self.assertEqual(self.gen.SPAN_PINS, PINNED_SPANS)

    def test_the_generator_enforces_its_spans_and_writes_nothing_on_a_refusal(self):
        # read 3: a span-pin mismatch in EITHER output refuses before any file is written (here the second output's)
        import contextlib, io
        for name in self.gen.OUTPUTS:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                saved_pins, saved_here = dict(self.gen.SPAN_PINS), self.gen.HERE
                self.gen.SPAN_PINS[name] = self.gen.SPAN_PINS[name][:-1]
                self.gen.HERE = Path(d)
                try:
                    with contextlib.redirect_stdout(io.StringIO()) as o:
                        rc = self.gen.main([])
                finally:
                    self.gen.SPAN_PINS.clear(); self.gen.SPAN_PINS.update(saved_pins); self.gen.HERE = saved_here
                self.assertEqual(rc, 2, o.getvalue())
                self.assertIn(f"REFUSED {name}: the replaced spans", o.getvalue())
                self.assertEqual(os.listdir(d), [])

    def test_spans_and_template_digests_are_pinned(self):
        for name, blocks in self.gen.OUTPUTS.items():
            _, spans = self.gen.build_one(blocks())
            got = [(i + 1, j + 1, hashlib.sha256("\n".join(self.tmpl[i:j + 1]).encode()).hexdigest())
                   for i, j in sorted(spans)]
            self.assertEqual(got, PINNED_SPANS[name], name)

    def test_shared_gates_are_the_templates(self):
        """the local-gate, power, cert and caffeinate code of both connects is the template's own lines"""
        blocks = [("# --- local gates: every binding file at its filled sha",
                   'git -C "$D" merge-base --is-ancestor "$M" origin/main || refuse 3 "M is not on origin/main"'),
                  ('ACK=${EAV139_COV2D_ACK-}',
                   '[[ "$GO" =~ ^[^[:space:]]+$ ]] || refuse 3 "EAV139_DIRECTOR_GO (the director\'s GO id for this connect) is required"'),
                  ("# --- power (D1; the director's rule for new connects, 2026-12-03): AC power, OR battery >= 40% with the lid open",
                   'echo "$POWER"'),
                  ('left=$(set -o pipefail; TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -B -c \'',
                   '    || refuse 4 "the NERSC cert could not be read"'),
                  ('[ "$left" -gt "$NEED" ] 2>/dev/null || refuse 4 "the NERSC cert has under $NEED s left ($left)"',
                   'mkdir "$OUT" || refuse 3 "OUT $OUT exists or cannot be created"'),   # KI 123: start_utc is replaced by rec
                  # order3 portability: the AWAKE span replaced template lines 129-137; its Darwin arm is lines 130-136
                  ('/usr/bin/caffeinate -dims -w $$ < /dev/null > /dev/null 2>&1 &',
                   '[ -n "$c" ] || refuse 3 "caffeinate -dims did not start"'),
                  # KI 122/123 (12-16): ssh_live and the code.txt write are replaced; the comment and fd 7 stay the template's
                  ("# read b3-p-r3: every SSH call re-checks that caffeinate still holds its assertions (inside $(...) the refusal exits",
                   "exec 7>&1                     # the script's own stdout: a call site's redirection must not swallow this refusal")]
        for first, last in blocks:
            q = self.gen.template_block(first, last)
            self.assertGreater(q.count("\n"), 0, first)
            for name in (JOB, STAGE):   # the power block is rendered (fleet-power); its Darwin lines are the template's
                self.assertIn(q, self.gen.render_power.unrender((HERE / name).read_text()), (name, first))
        # the exemption list (D2): KI 120 replaced the job's exact id:name grammar by BASE:name (the generator's D2_BASE);
        # the template's block is gone from the job; the stage, which runs no fence, refuses a set one instead
        d2 = self.gen.template_block("# D2 (the director's read of 863fc6ab, choice (b)): foreign jobs the submit fence may "
                                     "ignore, as exact id:name pairs", "done")
        self.assertNotIn(d2, (HERE / JOB).read_text())
        self.assertIn(self.gen.D2_BASE + "\ndone", (HERE / JOB).read_text())
        self.assertNotIn("EXEMPT=${EAV139_EXEMPT_JOBS-}", (HERE / STAGE).read_text())

    def test_the_stage_quota_block_is_verbatim(self):
        gen = self.gen
        q = gen.template_block("""  ssh_live "$HOST" 'showquota' < /dev/null > "$OUT/showquota.txt" 2>&1 || refuse 6 "showquota failed\"""",
                               """  echo "$(cat "$OUT/quota.txt")\"""")
        self.assertIn(q, (HERE / STAGE).read_text())
        self.assertIn(q, (HERE / JOB).read_text())


if __name__ == "__main__":
    unittest.main(verbosity=1)
