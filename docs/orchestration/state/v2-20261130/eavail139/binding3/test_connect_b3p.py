#!/usr/bin/env python3
"""Harness for the filled binding-3 P-job connect (eavail139_b3p_connect.sh). No NERSC: every case runs the real
connect from a private clone whose origin is a local bare repository, with a throwaway SSH CA cert as the NERSC cert
and a stub `ssh` first on PATH that answers each remote call from a scenario file (and computes the remote sha256s from
the clone, so the digest check is exercised for real). Each case first asserts that `ssh` resolves to the stub.

    python3 test_connect_b2.py        (needs git, ssh-keygen, tar, shasum)

DISK (the director, 2026-12-04, after an earlier version of this file filled the laptop disk with one full clone per
case): it refuses to start below 10 GB free; it makes ONE shared bare clone per run (setUpModule) and gives each case a
`--shared` sparse clone (only the binding directory and the code files the configs pin), each in a TemporaryDirectory
removed in tearDown/tearDownModule.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = "docs/orchestration/state/v2-20261130/eavail139/binding3"
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
HIST = "c1cba7bfb214a82abde5580c72c9ef3c4704e73f"
ROOT = "/pscratch/sd/j/josephrb/eav139-b3-p3"                   # P rev 3
NAME = "eav139_b3p"
CFGS = ["config-p-cv", "config-p-mp1", "config-p-b5"]
FAMS = ["cv", "mp1", "b5"]

STUB = textwrap.dedent(r'''
    #!/usr/bin/env python3
    import hashlib, json, os, subprocess, sys
    sc = json.load(open(os.environ["STUB_SCENARIO"]))
    cmd = " ".join(sys.argv[1:])
    with open(os.environ["STUB_LOG"], "a") as f:
        f.write(cmd + "\n")
    if sc.get("kill_caf"):                     # read b3-p-r3: this connect's own caffeinate dies after the first call
        chain, p = set(), os.getppid()
        while p > 1 and p not in chain:
            chain.add(p)
            p = int(subprocess.run(["ps", "-o", "ppid=", "-p", str(p)], capture_output=True, text=True).stdout.strip() or 1)
        for row in subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True).stdout.splitlines():
            pid, _, c = row.strip().partition(" ")
            if c.startswith("/usr/bin/caffeinate -dims -w ") and int(c.rsplit(" ", 1)[1]) in chain:
                os.kill(int(pid), 15)
                import time as _t; _t.sleep(0.3)
    def out(s, rc=0):
        sys.stdout.write(s); sys.stdout.flush(); sys.exit(rc)
    clone, root, hist = os.environ["STUB_CLONE"], os.environ["STUB_ROOT"], os.environ["STUB_HIST"]
    if "squeue -h -u josephrb" in cmd:
        n = sum(1 for l in open(os.environ["STUB_LOG"]) if "squeue -h -u josephrb" in l)   # this call included
        out(sc.get("squeue2", sc.get("squeue", "")) if n >= 2 else sc.get("squeue", ""))
    if "sacct -X -n -P -u josephrb" in cmd:
        out(sc.get("sacct_user", ""))
    if cmd.endswith("showquota"):
        out(sc["showquota"])
    if cmd.endswith("timeout 120 iris"):
        out(sc["iris"], sc.get("iris_rc", 0))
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
        out("", sc.get("deploy_rc", 0))
    if "cat > " in cmd:
        data = sys.stdin.read()
        if cmd.rstrip('"').endswith(".sbatch"):
            open(os.environ["STUB_SBATCH_COPY"], "w").write(data)
        out("")
    if "sha256sum" in cmd:
        inner = cmd.split("sha256sum", 1)[1].rstrip('"').split()
        lines = []
        for p in inner:
            if p.startswith(root + "/deploy-hist/"):
                rel = p[len(root + "/deploy-hist/"):]
                data = subprocess.run(["git", "-C", clone, "show", f"{hist}:{rel}"], capture_output=True, check=True).stdout
            elif p.startswith(root + "/deploy/"):
                data = open(os.path.join(clone, p[len(root + "/deploy/"):]), "rb").read()
            elif p == f"{root}/{os.environ['STUB_NAME']}.sbatch":
                data = open(os.environ["STUB_SBATCH_COPY"], "rb").read()
            else:
                data = open(os.path.join(clone, p), "rb").read()
            h = hashlib.sha256(data).hexdigest()
            if sc.get("corrupt_sha") and p.endswith(sc["corrupt_sha"]):
                h = "0" * 64
            lines.append(f"{h}  {p}")
        out("\n".join(lines) + "\n")
    if "sbatch --parsable" in cmd:
        out(sc.get("jid", "12345") + "\n")
    if "sacct -X -n -P -j" in cmd and cmd.rstrip('"').endswith("-o JobID,JobName,State"):   # P rev 3: the submit's row
        out(sc.get("reg_row", sc.get("jid", "12345") + "|" + os.environ["STUB_NAME"] + "|PENDING\n"))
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
    sys.stderr.write("STUB: unexpected command: " + cmd + "\n"); sys.exit(97)
''').lstrip()


# D3 (the director's read of 863fc6ab): showquota fixtures are a RECORDED output, verbatim, from main; the boundary
# cases substitute only the pscratch used value inside that recorded row (right-justified to the same width).
QUOTA_REC = "docs/orchestration/state/2d-closeout/preservation-20261014/outputs/showquota_hpss.txt"
QUOTA_TEXT = (WT / QUOTA_REC).read_text()
# the CPU-balance gate's fixtures: recorded iris outputs (receipts/local-20261204/iris-fixtures/PROVENANCE.txt)
IRIS_DIR = HERE / "receipts" / "local-20261204" / "iris-fixtures"
IRIS_1124, IRIS_1205 = (IRIS_DIR / "iris-20261124.out.txt").read_text(), (IRIS_DIR / "iris-20261205.out.txt").read_text()
M3246_1205 = "m3246               2631.7            10000.0     19913.6      20000.0"
assert IRIS_1205.count(M3246_1205) == 1


def iris_charged(charged):
    """today's recorded iris text with only m3246's project Charged column replaced"""
    return IRIS_1205.replace(M3246_1205, M3246_1205.replace("19913.6", f"{charged:.1f}".rjust(7)))
QUOTA_USED = "   16.77TiB"


def quota(used):
    assert QUOTA_TEXT.count(QUOTA_USED) == 1
    return QUOTA_TEXT.replace(QUOTA_USED, f"{used}TiB".rjust(len(QUOTA_USED)))


# D1: the power gate's fixtures are this lane's recorded pmset/ioreg texts (receipts/local-20261204/power-record/,
# PROVENANCE.txt there); the battery and lid cases substitute only the fields named below.
POWER_REC = HERE / "receipts" / "local-20261204" / "power-record"
PMSET_AC = (POWER_REC / "pmset-batt.txt").read_text()
IOREG_OPEN = (POWER_REC / "ioreg-clamshell.txt").read_text()


def on_battery(pct):
    a, b = "Now drawing from 'AC Power'", "100%; charged; 0:00 remaining"
    assert PMSET_AC.count(a) == 1 and PMSET_AC.count(b) == 1
    return PMSET_AC.replace(a, "Now drawing from 'Battery Power'").replace(b, f"{pct}%; discharging; 3:10 remaining")


def lid_closed():
    a = '"AppleClamshellState" = No'
    assert IOREG_OPEN.count(a) == 1
    return IOREG_OPEN.replace(a, '"AppleClamshellState" = Yes')


PSTUB = '#!/bin/bash\n[ "$*" = "-g batt" ] || { echo "PSTUB: $*" >&2; exit 97; }\ncat "$STUB_PMSET"\n'
ISTUB = '#!/bin/bash\n[ "$*" = "-r -k AppleClamshellState -d 1" ] || { echo "ISTUB: $*" >&2; exit 97; }\ncat "$STUB_IOREG"\n'


def make_tar(path, members):
    with tarfile.open(path, "w") as t:
        for name, data in members.items():
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            t.addfile(ti, io.BytesIO(data))


MIN_FREE = 10 * 10**9
SHARED = {}
SPARSE = [B + "/", "nd-unfolding/*.py", "2d-unfolding/unfold_2d_omnifold_unbinned.py",
          "docs/orchestration/state/v2-20261130/eavail139/inventory/", "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/"]


def setUpModule():
    free = shutil.disk_usage(tempfile.gettempdir()).free
    if free < MIN_FREE:
        raise SystemExit(f"REFUSED: {free / 1e9:.1f} GB free under {tempfile.gettempdir()}, below 10 GB")
    SHARED["td"] = tempfile.TemporaryDirectory(prefix="b3p-connect-harness-")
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
    def __init__(self, scenario=None, cert_hours=4, pmset=PMSET_AC, ioreg=IOREG_OPEN, exempt=None):
        self._td = tempfile.TemporaryDirectory(prefix="b3p-connect-case-")
        self.t = Path(self._td.name)
        t = self.t
        clone = t / "clone"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", "-b", "main", str(SHARED["bare"]),
                        str(clone)], check=True)
        subprocess.run(["git", "-C", str(clone), "sparse-checkout", "set", "--no-cone", *SPARSE], check=True)
        subprocess.run(["git", "-C", str(clone), "checkout", "-q", "main"], check=True)
        self.clone = clone
        self.m = SHARED["head"]
        home = t / "home"
        (home / ".ssh").mkdir(parents=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(t / "ca")], check=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(home / ".ssh" / "nersc")], check=True)
        validity = (f"+1d:+3d" if cert_hours == "future" else f"-5m:+{cert_hours * 60}m" if cert_hours > 0
                    else "-60m:+20m")
        subprocess.run(["ssh-keygen", "-q", "-s", str(t / "ca"), "-I", "test", "-n", "josephrb", "-V", validity,
                        str(home / ".ssh" / "nersc.pub")], check=True)
        self.home = home
        (t / "bin").mkdir()
        stub = t / "bin" / "ssh"
        stub.write_text(STUB)
        stub.chmod(0o755)
        for name, body, text in (("pmset", PSTUB, pmset), ("ioreg", ISTUB, ioreg)):
            (t / "bin" / name).write_text(body)
            (t / "bin" / name).chmod(0o755)
            (t / f"{name}.txt").write_text(text)
        self.exempt = exempt
        self.log = t / "ssh.log"
        self.log.write_text("")
        self.scen = t / "scenario.json"
        self.scen.write_text(json.dumps({"showquota": quota("17.77"), "iris": IRIS_1205, **(scenario or {})}))
        self.sublog = t / "EAV139_LOG"

    def env(self):
        env = dict(os.environ)
        env.update({"PATH": f"{self.t / 'bin'}:{os.environ['PATH']}", "HOME": str(self.home),
                    "STUB_SCENARIO": str(self.scen), "STUB_LOG": str(self.log), "STUB_CLONE": str(self.clone),
                    "STUB_ROOT": ROOT, "STUB_HIST": HIST, "STUB_NAME": NAME,
                    "STUB_SBATCH_COPY": str(self.t / "sbatch-copy"),
                    "EAV139_LOG": str(self.sublog), "EAV139_COV2D_ACK": "TEST-NO-ACK",
                    "EAV139_DIRECTOR_GO": "TEST-NO-GO",
                    "STUB_PMSET": str(self.t / "pmset.txt"), "STUB_IOREG": str(self.t / "ioreg.txt")})
        env.pop("EAV139_EXEMPT_JOBS", None)
        if self.exempt is not None:
            env["EAV139_EXEMPT_JOBS"] = self.exempt
        return env

    def cleanup(self):
        self._td.cleanup()

    def run(self, *args):
        env = self.env()
        for tool in ("ssh", "pmset", "ioreg"):
            got = subprocess.run(["bash", "-c", f"command -v {tool}"], capture_output=True, text=True,
                                 env=env).stdout.strip()
            assert got == str(self.t / "bin" / tool), f"{tool} resolves to {got}, not the stub"
        p = subprocess.run(["bash", str(self.clone / B / "eavail139_b3p_connect.sh"), *args],
                           capture_output=True, text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def calls(self):
        return [l for l in self.log.read_text().splitlines() if l.strip()]


def good_fetch_scenario(rig, result_ok=True, stop=False, qos="regular_1", npz_member=False, drop=None, extra=None,
                        sums_skip=(), sums_empty=False, pf_job="12345", bad_verdict=None, extra_sums=(), bogus_result=False,
                        no_digest=False, steps_log=None, stage_rec=None):
    """A fetch tar carrying, per family, SHA256SUMS (over its out/ files, as the driver writes it), steps.json,
    preflight.json and every receipt its config names."""
    import hashlib
    members, lines = {}, ["[b3] python 3.11.14"]
    for cfg, fam in zip(CFGS, FAMS):
        c = json.loads((rig.clone / B / f"{cfg}.json").read_text())
        log = [{"step": x["name"], "kind": x["kind"], "start": "t0", "end": "t1"} for x in c["steps"]]
        if steps_log is not None and fam == "mp1":
            log = steps_log(log)
        fm = {f"./{fam}/out/steps.json": log if isinstance(log, bytes) else json.dumps(log).encode(),
              f"./{fam}/out/preflight.json": json.dumps({"job": pf_job}).encode()}
        products = {}                                            # the npz products: listed in SHA256SUMS, not fetched
        for st in c["steps"]:
            if st.get("receipt"):
                rec = {}
                if st.get("out_field") and st.get("outputs"):
                    prod = st["outputs"][0]
                    psha = hashlib.sha256(prod.encode()).hexdigest()
                    a = st.get("argv", [])
                    if os.path.dirname(st["receipt"]) != c["out"] and "--sha256" in a:
                        psha = a[a.index("--sha256") + 1]                # a stage copy is at its pinned sha
                    rec = {"out": prod} if no_digest and os.path.dirname(st["receipt"]) == c["out"] \
                        else {"out": prod, st["out_field"]: psha}
                    if os.path.dirname(st["receipt"]) == c["out"] and not no_digest:
                        products[os.path.basename(prod)] = psha
                if st.get("require_verdict"):
                    rec["verdict"] = bad_verdict or st["require_verdict"]
                if stage_rec is not None and os.path.dirname(st["receipt"]) == c["stage_dir"]:
                    rec = stage_rec
                fm["./" + os.path.relpath(st["receipt"], ROOT)] = json.dumps(rec).encode()
        pre = f"./{fam}/out/"
        rows = [(hashlib.sha256(v).hexdigest(), k[len(pre):]) for k, v in sorted(fm.items())
                if k.startswith(pre) and "/" not in k[len(pre):] and k[len(pre):] not in sums_skip]
        rows += sorted((v, k) for k, v in products.items() if k not in sums_skip)
        rows += list(extra_sums)
        sums = b"" if sums_empty else b"".join(f"{a}  {b}\n".encode() for a, b in rows)
        members.update(fm)
        members[f"./{fam}/out/SHA256SUMS"] = sums
        members[f"./driver-{cfg}.log"] = b"RESULT ok\n"
        if result_ok:
            names = "bogus" if bogus_result else " ".join(x["name"] for x in c["steps"])
            lines.append(f"RESULT ok {names}  <{cfg}>")
    if stop:
        lines.append(f"[STOP] equiv-mp1_em_p1: verdict 'FAIL', not 'PASS'  <config-p-mp1>")
    if npz_member:
        members["./mp1/out/mp1_zero_v2.npz"] = b"x"
    if drop:
        members.pop(drop)
    members.update(extra or {})
    tar = rig.t / "out.tar"
    make_tar(tar, members)
    lines.append("[b3] all drivers done, exit 0")
    return {"job_row": f"12345|{NAME}|COMPLETED|0:0|3000|billing=256,cpu=256,mem=487802M,node=1|{qos}|m3246|100G\n",
            "steps_rows": "12345.batch|100G|120G|3000\n", "job_out": "\n".join(lines) + "\n", "tar": str(tar)}


class RigCase(unittest.TestCase):
    def make(self, *a, **kw):
        r = Rig(*a, **kw)
        self.addCleanup(r.cleanup)
        return r


class TestLocalGates(RigCase):
    def test_usage_refusals_make_no_call(self):
        r = self.make()
        for args in ([], ["bogus"], ["submit", "x"], ["fetch", "notanumber", "o", "a" * 40],
                     ["submit", "relative-out", r.m], ["fetch", "12345", "relative-out", r.m]):     # read b2-r4
            rc, _ = r.run(*args)
            self.assertEqual(rc, 2, args)
        self.assertEqual(r.calls(), [])

    def test_check_only_passes_with_no_call(self):
        r = self.make()
        rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertIn("check-only", out)
        self.assertEqual(r.calls(), [])

    def test_a_changed_binding_file_refuses(self):
        r = self.make()
        p = r.clone / B / f"{CFGS[1]}.json"
        p.write_text(p.read_text() + " ")
        rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
        self.assertEqual(rc, 3, out)
        self.assertIn("is not", out)

    def test_a_missing_go_or_ack_refuses_with_no_call(self):
        for var in ("EAV139_DIRECTOR_GO", "EAV139_COV2D_ACK"):
            for val in (None, "", "two words"):
                r = self.make()
                env = r.env()
                env.pop(var) if val is None else env.__setitem__(var, val)
                p = subprocess.run(["bash", str(r.clone / B / "eavail139_b3p_connect.sh"), "submit",
                                    str(r.t / "OUT"), r.m], capture_output=True, text=True, env=env)
                self.assertEqual(p.returncode, 3, (var, val, p.stdout + p.stderr))
                self.assertEqual(r.calls(), [])

    def test_code_txt_records_the_go_and_the_ack(self):
        r = self.make()
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        code = (r.t / "OUT" / "code.txt").read_text().splitlines()
        self.assertIn("cov2d-ack TEST-NO-ACK", code)
        self.assertIn("director-go TEST-NO-GO", code)

    def test_n1_a_dot_component_in_an_input_path_refuses(self):
        """the template's own path-list snippet, run on a config whose pscratch input has a '..' component"""
        tmpl = (HERE / "eavail139_b3p_connect.template.sh").read_text()
        a = tmpl.index("PATHS=$(cd \"$R\" && python3 -I -B -c '") + len("PATHS=$(cd \"$R\" && python3 -I -B -c '")
        code = tmpl[a:tmpl.index("' $(for c in $CONFIGS", a)]
        with tempfile.TemporaryDirectory() as td:
            for bad, want in (("/pscratch/sd/j/josephrb/x/../y.npz", 1), ("/pscratch/sd/j/josephrb//y.npz", 1),
                              ("/pscratch/sd/j/josephrb/./y.npz", 1), ("/pscratch/sd/j/josephrb/y.npz", 0)):
                c = Path(td) / "c.json"
                c.write_text(json.dumps({"ns": "/pscratch/sd/j/josephrb/eav139-b3-p3/mp1", "steps": [{"inputs": [bad]}]}))
                p = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(c)], capture_output=True, text=True)
                self.assertEqual(p.returncode, want, (bad, p.stdout + p.stderr))

    def test_p_r1_a_cert_not_yet_valid_refuses(self):
        r = self.make(cert_hours="future")
        rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
        self.assertEqual(rc, 4, out)

    def test_wrong_m_refuses(self):
        r = self.make()
        rc, out = r.run("submit", str(r.t / "OUT"), "0" * 40, "--check-only")
        self.assertEqual(rc, 3, out)

    def test_dirty_checkout_refuses(self):
        r = self.make()
        (r.clone / "untracked-file").write_text("x")
        rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
        self.assertEqual(rc, 3, out)
        self.assertIn("dirty", out)

    def test_short_cert_refuses(self):
        r = self.make(cert_hours=0)
        rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
        self.assertEqual(rc, 4, out)


class TestSubmit(RigCase):
    def test_happy_path_submits_and_logs(self):
        r = self.make()
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        lim = [l.split("=", 1)[1] for l in (r.clone / B / "eavail139_b3p_connect.sh").read_text().splitlines()
               if l.startswith("LIMIT_S=")]
        self.assertEqual(r.sublog.read_text(), f"12345 {lim[0]} {NAME}\n")       # the filled LIMIT_S, not a typed one
        self.assertEqual((r.t / "OUT" / "jobid.txt").read_text().strip(), "12345")
        calls = r.calls()
        self.assertTrue(any("sbatch --parsable" in c for c in calls))
        self.assertFalse(any("/global/cfs" in c for c in calls), "a login call touched a CFS path")
        sb = (r.t / "sbatch-copy").read_text()
        self.assertNotRegex(sb, r"__[A-Z_]+__")
        self.assertIn(f"#SBATCH -J {NAME}", sb)
        self.assertIn("for cfg in config-p-cv.json config-p-mp1.json config-p-b5.json; do", sb)

    def test_r3_every_python_in_the_job_script_is_isolated(self):
        """read b3-p-r3: a sitecustomize on an inherited PYTHONPATH must not run before the driver's preflight"""
        import re
        tmpl = (HERE / "eavail139_b3p.sbatch.template").read_text()
        calls = [l for l in tmpl.splitlines() if re.search(r"(^|[\s;(|&])python3\s", l) and "command -v" not in l]
        self.assertTrue(calls)
        for l in calls:
            self.assertRegex(l, r"(^|[\s;(|&])python3 -I\b", l)

    def test_r3_caffeinate_dying_stops_the_next_ssh_call(self):
        r = self.make({"kill_caf": True})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 3, out)
        self.assertIn("caffeinate", out)
        self.assertEqual(len(r.calls()), 1, r.calls())

    def test_r3_a_quota_of_one_display_unit_refuses_without_a_crash(self):
        r = self.make({"showquota": QUOTA_TEXT.replace("   16.77TiB", "0.20TiB".rjust(len("   16.77TiB"))).replace(
            "    20.00TiB", "1TiB".rjust(len("    20.00TiB")))})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("not above one display unit", out)

    def test_cpu_balance_gate_with_both_recorded_iris_reads(self):
        """the director, 2026-12-05: held = 14400 s x 1 node = 4.00 node-h; 11-24 leaves 630.4 and 12-05 86.4"""
        for text, left in ((IRIS_1124, "630.4"), (IRIS_1205, "86.4")):
            r = self.make({"iris": text})
            rc, out = r.run("submit", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 0, out)
            self.assertIn(f"remaining {left} node-h; this job holds 4.00", (r.t / "OUT" / "cpu-balance.txt").read_text())
            calls = r.calls()
            self.assertLess(max(i for i, c in enumerate(calls) if c.endswith("timeout 120 iris")),
                            min(i for i, c in enumerate(calls) if "sbatch --parsable" in c))

    def test_cpu_balance_boundary_and_refusals_make_no_sbatch(self):
        """4.00 held fits exactly at 24.0 remaining (20000 - 19976.0) and not at 23.9"""
        r = self.make({"iris": iris_charged(19976.0)})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        bad = [({"iris": iris_charged(19976.1)}, "no override"),
               ({"iris": IRIS_1205.replace(M3246_1205, "")}, "no single parseable m3246 row"),
               ({"iris": IRIS_1205.replace(M3246_1205, M3246_1205.replace("19913.6", "  n/a  "))}, "no single parseable"),
               ({"iris": IRIS_1205 + M3246_1205 + "\n"}, "no single parseable m3246 row"),
               ({"iris": IRIS_1205.replace("Charged    Allocated", "Allocated  Charged  ")}, "no single header"),
               ({"iris": "", "iris_rc": 124}, "iris failed")]
        for sc, why in bad:
            r = self.make(sc)
            rc, out = r.run("submit", str(r.t / "OUT"), r.m)
            self.assertIn(rc, (6, 7), (sc, out))
            self.assertIn(why, out, sc)
            self.assertFalse(any("sbatch --parsable" in c for c in r.calls()), sc)

    def test_quota_boundary_is_pinned_in_bytes(self):
        """read b3-p-r2: pinned by LITERALS, not the filled constant. used + 26,027,552,745 B (P rev 2's NEED_BYTES:
        three families, re1 dropped; b5_ALL and the deploy clone included) + 0.001 TiB (one printed unit) <= 0.90 x
        (20.00 - 0.01) TiB (the quota one printed unit lower): 17.966 TiB passes, 17.967 refuses. (Rev 1, with re1:
        29,632,563,575 B, 17.963 / 17.964.) A NEED_BYTES of 21 GiB, or one without the 2,001,541,374 B clone, passes
        17.967 and fails this test."""
        r = self.make({"showquota": quota("17.966")})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        r = self.make({"showquota": quota("17.967")})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("no override", out)
        self.assertFalse(any("git clone" in c or "sbatch" in c for c in r.calls()))

    def test_p_r1_the_quota_boundary_follows_need_bytes(self):
        """read b3-p-r1: computed from the FILLED NEED_BYTES at a finer printed precision (the pad is one printed unit),
        so a wrong NEED_BYTES moves the boundary and fails this test"""
        import math
        r = self.make()
        need = int([l.split("=", 1)[1] for l in (r.clone / B / "eavail139_b3p_connect.sh").read_text().splitlines()
                    if l.startswith("NEED_BYTES=")][0])
        top = math.floor((0.90 * (20.00 - 0.01) - 0.001 - need / 2**40) * 1000) / 1000
        for used, want in ((f"{top:.3f}", 0), (f"{top + 0.001:.3f}", 7)):
            r = self.make({"showquota": quota(used)})
            rc, out = r.run("submit", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, want, (used, out))

    def test_p_r1_the_pad_is_one_printed_unit(self):
        """8TiB printed with no decimals can be 8.49 TiB: the pad is 1 TiB, so 8 of 9.00 TiB refuses"""
        r = self.make({"showquota": QUOTA_TEXT.replace("   16.77TiB", "8TiB".rjust(len("   16.77TiB"))).replace(
            "    20.00TiB", "9.00TiB".rjust(len("    20.00TiB")))})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)

    def test_p_r1_a_reused_input_is_in_the_canonical_check(self):
        r = self.make()
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        canon = [c for c in r.calls() if "SYMLINK-COMPONENT" in c]
        self.assertEqual(len(canon), 1)
        self.assertIn("/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz", canon[0])     # A1: a verify path

    def test_purge_age_within_the_margin_refuses(self):
        r = self.make({"atime_age_days": 49})                          # read b3-p-r1: AT the 7-day margin refuses
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        r = self.make({"atime_age_days": 50})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("STAGE FIRST", out)
        self.assertFalse(any("git clone" in c for c in r.calls()))
        r = self.make({"atime_age_days": 48})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        self.assertTrue((r.t / "OUT" / "atime.txt").exists())

    def test_a_symlinked_input_component_refuses(self):
        r = self.make({"canonical_out": "SYMLINK-COMPONENT /pscratch/sd/j/josephrb/MINERvA-OmniFold\n", "canonical_rc": 1})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertFalse(any("git clone" in c or "sbatch" in c for c in r.calls()))

    def test_busy_queue_is_a_fence_refusal(self):
        r = self.make({"squeue": "999|other|RUNNING\n"})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 5, out)
        self.assertEqual(len(r.calls()), 1)

    def test_unlogged_eav139_job_is_a_fence_refusal(self):
        r = self.make({"sacct_user": "777|eav139_b1|COMPLETED\n"})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 5, out)

    def test_remote_digest_mismatch_refuses_before_submit(self):
        r = self.make({"corrupt_sha": "eavail139_equiv.py"})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertFalse(any("sbatch --parsable" in c for c in r.calls()))
        self.assertEqual(r.sublog.read_text() if r.sublog.exists() else "", "")


class TestPower(RigCase):
    """D1: AC, or battery >= 40% with the lid open; a local-gate refusal (exit 3) before the cert, with no call."""

    def check(self, **kw):
        r = self.make(**kw)
        rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
        return r, rc, out

    def test_the_recorded_ac_text_passes(self):
        r, rc, out = self.check()
        self.assertEqual(rc, 0, out)
        self.assertIn("power: AC", out)

    def test_battery_at_40_with_the_lid_open_passes(self):
        r, rc, out = self.check(pmset=on_battery(40))
        self.assertEqual(rc, 0, out)
        self.assertIn("power: battery 40%, lid open", out)

    def test_battery_at_39_refuses_before_the_cert(self):
        r, rc, out = self.check(pmset=on_battery(39), cert_hours=0)     # a short cert too: power refuses first
        self.assertEqual(rc, 3, out)
        self.assertIn("needs AC", out)
        self.assertEqual(r.calls(), [])

    def test_battery_with_the_lid_closed_refuses(self):
        r, rc, out = self.check(pmset=on_battery(80), ioreg=lid_closed())
        self.assertEqual(rc, 3, out)
        self.assertIn("AppleClamshellState = Yes", out)

    def test_ac_with_the_lid_closed_passes(self):
        r, rc, out = self.check(ioreg=lid_closed())
        self.assertEqual(rc, 0, out)

    def test_p_r1_a_battery_over_100_refuses(self):
        r, rc, out = self.check(pmset=on_battery(101))
        self.assertEqual(rc, 3, out)

    def test_unreadable_texts_refuse(self):
        for kw in ({"pmset": "garbage\n"}, {"pmset": on_battery(80), "ioreg": "nothing here\n"},
                   {"pmset": PMSET_AC.replace("'AC Power'", "'UPS Power'")}):
            r, rc, out = self.check(**kw)
            self.assertEqual(rc, 3, (kw, out))

    def test_submit_runs_under_caffeinate(self):
        r = self.make()
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        aw = (r.t / "OUT" / "awake.txt").read_text().splitlines()
        self.assertEqual(aw[0], "power: AC")
        self.assertRegex(aw[1], r"^caffeinate pid \d+: /usr/bin/caffeinate -dims -w \d+$")


class TestExempt(RigCase):
    """D2 (b): EAV139_EXEMPT_JOBS, exact id:name pairs from cov2d's ack; any other job still refuses."""
    ROW = "62600001|ibucovF_gpu|RUNNING\n"

    def sub(self, squeue, exempt):
        r = self.make({"squeue": squeue}, exempt=exempt)
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        return r, rc, out

    def test_an_exempt_pair_passes_and_is_recorded(self):
        r, rc, out = self.sub(self.ROW, "62600001:ibucovF_gpu")
        self.assertEqual(rc, 0, out)
        self.assertIn("exempt by the cov2d ack: 62600001|ibucovF_gpu|RUNNING",
                      (r.t / "OUT" / "squeue-fence.txt").read_text())
        self.assertIn("exempt 62600001:ibucovF_gpu", (r.t / "OUT" / "code.txt").read_text())

    def test_an_exempt_id_missing_from_squeue_is_not_an_error(self):
        r, rc, out = self.sub("", "62600001:ibucovF_gpu 62600002:ibucovF_gpu")
        self.assertEqual(rc, 0, out)

    def test_a_decoy_with_the_name_but_another_id_refuses(self):
        r, rc, out = self.sub("62600099|ibucovF_gpu|PENDING\n", "62600001:ibucovF_gpu")
        self.assertEqual(rc, 5, out)
        self.assertFalse(any("sbatch" in c for c in r.calls()))

    def test_the_id_with_another_name_refuses(self):
        r, rc, out = self.sub("62600001|other|RUNNING\n", "62600001:ibucovF_gpu")
        self.assertEqual(rc, 5, out)

    def test_an_extra_job_beside_an_exempt_one_refuses(self):
        r, rc, out = self.sub(self.ROW + "777|other|RUNNING\n", "62600001:ibucovF_gpu")
        self.assertEqual(rc, 5, out)
        self.assertIn("777|other", out)

    def test_a_newline_in_the_exemptions_refuses_locally(self):
        """read b3-p-r1 BLOCKER 3: bash validated only the first line while the fence split all of them"""
        for ex in ("62600001:foreign\n777:eav139_b3p", "62600001:foreign\t777:x", "62600001:foreign\r"):
            r, rc, out = self.sub("", ex)
            self.assertEqual(rc, 3, (ex, out))
            self.assertEqual(r.calls(), [], ex)

    def test_a_job_queued_after_the_first_snapshot_refuses_before_submission(self):
        r = self.make({"squeue": "", "squeue2": "888|late|PENDING\n"})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 5, out)
        self.assertIn("888|late", out)
        self.assertFalse(any("sbatch --parsable" in c for c in r.calls()))
        self.assertEqual(sum("squeue -h" in c for c in r.calls()), 2)

    def test_malformed_or_own_entries_refuse_locally(self):
        for ex in ("62600001", "abc:x", "1:eav139_b3p", "*:x", "1:a;b"):
            r, rc, out = self.sub("", ex)
            self.assertEqual(rc, 3, (ex, out))
            self.assertEqual(r.calls(), [], ex)


class TestFetch(RigCase):
    def rig(self, **kw):
        r = self.make()
        r.sublog.write_text(f"12345 7200 {NAME}\n")
        r.scen.write_text(json.dumps(good_fetch_scenario(r, **kw)))
        return r

    def test_p_r1_evidence_refusals(self):
        """read b3-p-r1: a fetch refuses evidence that disagrees with itself or with this job"""
        cases = [({"pf_job": "999"}, "preflight.json job"), ({"bad_verdict": "FAIL"}, "verdict"),
                 ({"bogus_result": True}, "RESULT ok line"),
                 ({"sums_skip": ("mp1_zero_v2.npz",)}, "not in SHA256SUMS"),
                 ({"no_digest": True}, "not in SHA256SUMS"),                       # read b2-r4: None is no match
                 ({"steps_log": lambda log: b""}, "steps.json does not record"),       # read b3-p-r3
                 ({"steps_log": lambda log: log[:-1]}, "steps.json does not record"),
                 ({"steps_log": lambda log: log[:-1] + [dict(log[-1], end=None)]}, "steps.json does not record"),
                 ({"steps_log": lambda log: log[:-1] + [dict(log[-1], rc=137)]}, "exit code its step does not allow"),
                 ({"stage_rec": {}}, "stage receipt does not name"),
                 ({"stage_rec": {"dst": "/elsewhere", "sha256": "d40aea69235cdc98644e1bb3e622e579d6b81904c004c83fe50465079989f316"}},
                  "stage receipt does not name"),
                 ({"extra_sums": (("a" * 64, "../../../job.out"),)}, "does not verify")]
        for kw, why in cases:
            r = self.rig(**kw)
            rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 7, (kw, out))
            self.assertIn(why, out, kw)
            if "extra_sums" in kw:                         # refused as a NAME, before any read of it
                self.assertIn("SHA256SUMS row ../../../job.out", (r.t / "OUT" / "sums-check-cv.txt").read_text())

    def test_p_r1_partials_and_strays_refuse(self):
        for name in ("./mp1/out/mp1_zero_v2.npz.eavail139-partial", "./unknown/out/extra.txt",
                     "./mp1/deploy/extra.txt"):                       # read b3-p-r3: out/ and stage/ only
            r = self.rig(extra={name: b"x"})
            rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 7, (name, out))
            self.assertIn("tar member", out)

    def test_n2_sums_must_verify_every_required_receipt(self):
        for kw in ({"sums_skip": ("preflight.json",)}, {"sums_empty": True}):
            r = self.rig(**kw)
            rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 7, (kw, out))
            self.assertIn("does not verify", out)

    def test_m11_an_absolute_or_unprefixed_member_refuses(self):
        for name in ("/etc/eav139-escape", "mp1/out/x.txt", "./mp1/./out/x", "./a//b"):
            r = self.rig(extra={name: b"x"})
            rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 7, (name, out))
            self.assertIn("tar member", out)
        self.assertFalse(Path("/etc/eav139-escape").exists())

    def test_m11_a_missing_driver_log_refuses(self):
        r = self.rig(drop=f"./driver-{CFGS[0]}.log")
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("lacks driver-", out)

    def test_m8_the_fetch_walks_the_families_not_a_glob(self):
        r = self.rig()
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        tar = [c for c in r.calls() if "tar --null" in c]
        self.assertEqual(len(tar), 1)
        self.assertIn(f"for e in {' '.join(FAMS)}; do", tar[0])
        self.assertNotIn("*/out", tar[0])
        self.assertIn("|| exit 9", tar[0])

    def test_happy_fetch(self):
        r = self.rig()
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        self.assertTrue((r.t / "OUT" / "sacct-steps.txt").exists())

    def test_stop_lines_exit_8(self):
        r = self.rig(stop=True)
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 8, out)
        self.assertIn("verdict 'FAIL'", (r.t / "OUT" / "STOP-LINES.txt").read_text())

    def test_regular_2_refused(self):
        r = self.rig(qos="regular_2")
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)

    def test_missing_result_line_refused(self):
        r = self.rig(result_ok=False)
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)

    def test_npz_member_refused(self):
        r = self.rig(npz_member=True)
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)

    def test_a_missing_receipt_refuses(self):
        r = self.rig(drop="./mp1/out/equiv-mp1_em_p1.json")
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("lacks", out)

    def _collect(self, build):
        """read b2-r4 (ported): run the logged remote collection command itself (ROOT moved to a temp dir)"""
        r = self.rig()
        r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        cmd = [c for c in r.calls() if "tar --null" in c][0]
        cmd = cmd[cmd.index("/usr/bin/env -i"):]
        root = r.t / "remote-root"
        for fam in FAMS:
            (root / fam / "out").mkdir(parents=True); (root / fam / "stage").mkdir()
        build(root)
        cmd = cmd.replace(ROOT, str(root)).replace("/usr/bin/env -i ", "/usr/bin/env -i COPYFILE_DISABLE=1 ", 1)
        p = subprocess.run(["bash", "-c", cmd], capture_output=True)       # (macOS tar adds ._ members without it)
        names = sorted(m.name for m in tarfile.open(fileobj=io.BytesIO(p.stdout)).getmembers()) if p.returncode == 0 else []
        return p.returncode, names

    def test_r4_a_stop_that_left_later_logs_absent_still_collects_the_incident_receipts(self):
        def build(root):
            (root / f"driver-{CFGS[0]}.log").write_text("x"); (root / FAMS[0] / "out" / "STOP-COV2D.txt").write_text("x")
        rc, names = self._collect(build)
        self.assertEqual(rc, 0)
        self.assertEqual(names, sorted([f"./driver-{CFGS[0]}.log", f"./{FAMS[0]}/out/STOP-COV2D.txt"]))

    def test_r4_the_collection_takes_logs_and_small_files_only(self):
        def build(root):
            for cfg in CFGS:
                (root / f"driver-{cfg}.log").write_text("RESULT ok\n")
            for n in ("steps.json", "x.npz", "x.root", "y.npz.eavail139-partial"):
                (root / FAMS[1] / "out" / n).write_text("x")
        rc, names = self._collect(build)
        self.assertEqual(rc, 0)
        self.assertEqual(names, sorted([f"./driver-{c}.log" for c in CFGS] + [f"./{FAMS[1]}/out/steps.json"]))

    def test_r4_a_symlinked_or_dangling_log_or_a_linked_level_exits_9(self):
        def link_log(root):
            (root / "elsewhere.log").write_text("x"); (root / f"driver-{CFGS[1]}.log").symlink_to(root / "elsewhere.log")

        def dangling_log(root):
            (root / f"driver-{CFGS[2]}.log").symlink_to(root / "nowhere.log")

        def link_out(root):
            (root / FAMS[2] / "out").rmdir(); (root / "o").mkdir(); (root / FAMS[2] / "out").symlink_to(root / "o")
        for build in (link_log, dangling_log, link_out):
            rc, _ = self._collect(build)
            self.assertEqual(rc, 9, build.__name__)

    def test_unlogged_job_refused_locally(self):
        r = self.rig()
        rc, out = r.run("fetch", "54321", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 3, out)
        self.assertEqual(r.calls(), [])


class TestRegistrationRow(unittest.TestCase):
    """P rev 3: after sbatch, one sacct row naming the job's id AND name (cov2d's guard rev 13 registers a job only from
    such a row). The block is U-B's (lane/eav139-ub-20261211, 56000af3), run here in bash on its own lines with
    ssh_live replaced by a canned reply."""
    ANCHOR = '  echo "$jid" > "$OUT/jobid.txt"'

    def block(self):
        new = (HERE / "eavail139_b3p_connect.template.sh").read_text().split("\n")
        self.assertEqual(new.count(self.ANCHOR), 1)
        j = new.index(self.ANCHOR)
        return "\n".join(new[j + 1: new.index("  ;;", j)])

    def run_block(self, replies, name=NAME, jid="12345"):
        with tempfile.TemporaryDirectory() as t:
            script = f'''set -C
OUT={t}; jid={jid}; NAME={name}; HOST=h; RB=(x)
echo 0 > {t}/n
ssh_live() {{ n=$(( $(cat {t}/n) + 1 )); echo "$n" >| {t}/n; r=$(sed -n "${{n}}p" {t}/replies); [ "$r" = FAIL ] && return 255; printf '%b' "$r"; }}
sleep() {{ :; }}
refuse() {{ echo "REFUSED: $2"; exit "$1"; }}
{self.block()}
echo "calls $(cat {t}/n)"
'''
            Path(t, "replies").write_text("\n".join(replies) + "\n")
            p = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
            return p.returncode, p.stdout + p.stderr

    def test_the_block_reads_one_row_and_never_submits(self):
        b = self.block()
        self.assertIn('sacct -X -n -P -j $jid -o JobID,JobName,State', b)
        self.assertIn('grep -x "$jid|$NAME|[A-Z_][A-Z_]*"', b)
        self.assertIn("IS submitted and logged", b)
        code = "\n".join(l for l in b.split("\n") if not l.lstrip().startswith("#"))
        self.assertNotIn("sbatch", code)

    def test_a_row_naming_id_and_name_registers(self):
        rc, out = self.run_block([f"12345|{NAME}|PENDING\\n"])
        self.assertEqual(rc, 0, out)
        self.assertIn(f"registered row: 12345|{NAME}|PENDING", out)
        self.assertIn("calls 1", out)

    def test_a_late_row_is_read_once_more(self):
        rc, out = self.run_block(["", f"12345|{NAME}|PENDING\\n"])
        self.assertEqual(rc, 0, out)
        self.assertIn("calls 2", out)

    def test_read_p3_r1_an_empty_state_or_two_rows_refuse_after_two_reads(self):
        for reply in (f"12345|{NAME}|\\n", f"12345|{NAME}|PENDING\\n12345|{NAME}|RUNNING\\n",
                      f"12345|{NAME}|PENDING\\n12345|other|PENDING\\n"):
            rc, out = self.run_block([reply, reply])
            self.assertEqual(rc, 6, (reply, out))
            self.assertIn("IS submitted and logged", out)
            self.assertNotIn("registered row", out)

    def test_a_wrong_name_id_or_extra_field_refuses_after_two_reads(self):
        for row in ("12345|eav139_u1b|PENDING\\n", f"123456|{NAME}|PENDING\\n", f"1234|{NAME}|PENDING\\n",
                    f"12345|{NAME}|PENDING|x\\n", f"12345.batch|{NAME}|PENDING\\n", "FAIL"):
            rc, out = self.run_block([row, row])
            self.assertEqual(rc, 6, (row, out))
            self.assertIn("IS submitted and logged", out)
            self.assertNotIn("calls", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
