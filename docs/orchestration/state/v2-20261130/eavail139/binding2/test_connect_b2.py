#!/usr/bin/env python3
"""Harness for the filled binding-2 pilot connect (eavail139_b2_connect_pilot.sh). No NERSC: every case runs the real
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
B = "docs/orchestration/state/v2-20261130/eavail139/binding2"
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
ROOT = "/pscratch/sd/j/josephrb/eav139-b2-pilot2"
NAME = "eav139_b2pil"
CFG = "config-pilot-BeamAngleX_1"
E = "BeamAngleX_1"
# the diag phase (the director, 2026-12-10): two configs, its own root and job name
PHASE_RN = {"pilot": (ROOT, NAME), "diag": ("/pscratch/sd/j/josephrb/eav139-b2-diag", "eav139_b2dg")}
DIAG_PILOT_OUT = "receipts/pilot2-fetch-20261210T161657Z"

STUB = textwrap.dedent(r'''
    #!/usr/bin/env python3
    import hashlib, json, os, subprocess, sys
    sc = json.load(open(os.environ["STUB_SCENARIO"]))
    cmd = " ".join(sys.argv[1:])
    with open(os.environ["STUB_LOG"], "a") as f:
        f.write(cmd + "\n")
    def out(s, rc=0):
        sys.stdout.write(s); sys.stdout.flush(); sys.exit(rc)
    clone, root = os.environ["STUB_CLONE"], os.environ["STUB_ROOT"]
    if "squeue -h -u josephrb" in cmd:
        n = sum(1 for l in open(os.environ["STUB_LOG"]) if "squeue -h -u josephrb" in l)   # this call included
        out(sc.get("squeue2", sc.get("squeue", "")) if n >= 2 else sc.get("squeue", ""))
    if "sacct -X -n -P -u josephrb" in cmd:
        out(sc.get("sacct_user", ""))
    if cmd.endswith("showquota"):
        out(sc["showquota"])
    if cmd.endswith("timeout 120 iris"):
        out(sc["iris"], sc.get("iris_rc", 0))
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
            if p.startswith(root + "/deploy/"):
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
QUOTA_USED = "   16.77TiB"


def quota(used):
    assert QUOTA_TEXT.count(QUOTA_USED) == 1
    return QUOTA_TEXT.replace(QUOTA_USED, f"{used}TiB".rjust(len(QUOTA_USED)))


# D1: the power gate's fixtures are this lane's recorded pmset/ioreg texts (receipts/local-20261204/power-record/,
# PROVENANCE.txt there); the battery and lid cases substitute only the fields named below.
# the CPU-balance gate's fixtures: recorded iris outputs (receipts/local-20261204/iris-fixtures/PROVENANCE.txt)
IRIS_DIR = HERE / "receipts" / "local-20261204" / "iris-fixtures"
IRIS_1124, IRIS_1205 = (IRIS_DIR / "iris-20261124.out.txt").read_text(), (IRIS_DIR / "iris-20261205.out.txt").read_text()
M3246_1205 = "m3246               2631.7            10000.0     19913.6      20000.0"
assert IRIS_1205.count(M3246_1205) == 1


def iris_charged(charged):
    """today's recorded iris text with only m3246's project Charged column replaced"""
    return IRIS_1205.replace(M3246_1205, M3246_1205.replace("19913.6", f"{charged:.1f}".rjust(7)))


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
# make_config_b2.latunf_refs reads the tracked latunf task table (the fill's s8 record check)
SPARSE = [B + "/", "nd-unfolding/*.py", "2d-unfolding/unfold_2d_omnifold_unbinned.py", "s8rec/",
          "docs/orchestration/state/s5p/s3-latunfold-tasks.tsv"]


def amended_head(bare):
    """binding 2 AMENDMENT 1: the committed configs and filled pilot connect predate it (they are refilled once
    section 8's records are on main), so the harness commits, on the bare repo's main, the configs make_cfg writes
    with synthetic section 8 records (b2_fixture.py) and the pilot connect filled from the amended template."""
    sys.path.insert(0, str(HERE))
    import b2_fixture
    import fill_connect_b2 as fill
    work = Path(SHARED["td"].name) / "work"
    subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", "-b", "main", str(bare), str(work)], check=True)
    subprocess.run(["git", "-C", str(work), "sparse-checkout", "set", "--no-cone", *SPARSE], check=True)
    subprocess.run(["git", "-C", str(work), "checkout", "-q", "main"], check=True)
    b2_fixture.write_configs(str(WT), str(work), str(work / B))
    # the fill requires section 8's records to be tracked files (read b2-a1-r1), so stage them before it runs
    subprocess.run(["git", "-C", str(work), "add", "-A", "--sparse", b2_fixture.S8REL], check=True)
    (work / B / "eavail139_b2_connect_pilot.sh").write_text(fill.build("pilot", str(work / B), None))
    # the diag connect, refilled on this tree (it pins protected-list.txt, which write_configs rewrites)
    (work / B / "eavail139_b2_connect_diag.sh").write_text(fill.build("diag", str(work / B), DIAG_PILOT_OUT))
    subprocess.run(["git", "-C", str(work), "add", "-A", "--sparse", B, b2_fixture.S8REL], check=True)
    subprocess.run(["git", "-C", str(work), "-c", "user.name=b2-harness", "-c", "user.email=b2@harness.invalid",
                    "commit", "-q", "--no-verify", "-m", "harness: AMENDMENT 1 configs (synthetic section 8)"],
                   check=True)
    subprocess.run(["git", "-C", str(work), "push", "-q", "origin", "HEAD:main"], check=True)
    return subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()


def setUpModule():
    free = shutil.disk_usage(tempfile.gettempdir()).free
    if free < MIN_FREE:
        raise SystemExit(f"REFUSED: {free / 1e9:.1f} GB free under {tempfile.gettempdir()}, below 10 GB")
    SHARED["td"] = tempfile.TemporaryDirectory(prefix="b2-connect-harness-")
    bare = Path(SHARED["td"].name) / "origin.git"
    head = subprocess.run(["git", "-C", str(WT), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    subprocess.run(["git", "clone", "-q", "--bare", str(WT), str(bare)], check=True)
    subprocess.run(["git", "-C", str(bare), "branch", "-f", "main", head], check=True)
    SHARED["bare"], SHARED["head"] = bare, amended_head(bare)


def tearDownModule():
    if "td" in SHARED:
        SHARED["td"].cleanup()


class Rig:
    def __init__(self, scenario=None, cert_hours=4, pmset=PMSET_AC, ioreg=IOREG_OPEN, exempt=None, phase="pilot"):
        self.phase = phase
        self.root, self.name = PHASE_RN[phase]
        self._td = tempfile.TemporaryDirectory(prefix="b2-connect-case-")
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
                    "STUB_ROOT": self.root, "STUB_NAME": self.name,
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
        p = subprocess.run(["bash", str(self.clone / B / f"eavail139_b2_connect_{self.phase}.sh"), *args],
                           capture_output=True, text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def calls(self):
        return [l for l in self.log.read_text().splitlines() if l.strip()]


def good_fetch_scenario(rig, result_ok=True, stop=False, qos="regular_1", npz_member=False, drop=None, extra=None,
                        sums_skip=(), sums_empty=False, pf_job="12345", bad_verdict=None, extra_sums=(),
                        bogus_result=False, no_digest=False, pend=None):
    """A fetch tar in the driver's shapes: SHA256SUMS over the out/ files plus the npz products (listed, not
    fetched), each receipt naming its product at the listed sha, the verdicts, and preflight.json's job id."""
    import hashlib
    c = json.loads((rig.clone / B / f"{CFG}.json").read_text())
    fm = {f"./{E}/out/steps.json": b"", f"./{E}/out/preflight.json": json.dumps({"job": pf_job}).encode()}
    products = {}
    for st in c["steps"]:
        if st.get("receipt"):
            rec = {}
            if st.get("out_field") and st.get("outputs"):
                prod = st["outputs"][0]
                psha = hashlib.sha256(prod.encode()).hexdigest()
                rec = {"out": prod} if no_digest else {"out": prod, st["out_field"]: psha}
                if os.path.dirname(st["receipt"]) == c["out"] and not no_digest:
                    products[os.path.basename(prod)] = psha
            if st.get("require_verdict"):
                rec["verdict"] = bad_verdict or st["require_verdict"]
            fm["./" + os.path.relpath(st["receipt"], ROOT)] = json.dumps(rec).encode()
        if st["kind"] == "bkgrec":
            fm["./" + os.path.relpath(st["out_json"], ROOT)] = b"{}"
    fm.setdefault(f"./{E}/out/pins-check.json", b"{}")
    ps = [{"path": q} for q in c["protected"]]
    fm[f"./{E}/out/protected-end.json"] = json.dumps(pend(c["protected"]) if pend else
                                                     {"complete": True, "changed": [], "before": ps, "after": ps}).encode()
    pre = f"./{E}/out/"
    rows = [(hashlib.sha256(v).hexdigest(), k[len(pre):]) for k, v in sorted(fm.items())
            if k.startswith(pre) and "/" not in k[len(pre):] and k[len(pre):] not in sums_skip]
    rows += sorted((v, k) for k, v in products.items() if k not in sums_skip)
    rows += list(extra_sums)
    members = dict(fm)
    members[f"./{E}/out/SHA256SUMS"] = b"" if sums_empty else b"".join(f"{x}  {y}\n".encode() for x, y in rows)
    members[f"./driver-{CFG}.log"] = b"RESULT ok\n"
    members.update(extra or {})
    if npz_member:
        members[f"./{E}/out/lat_{E}.npz"] = b"x"
    if drop:
        members.pop(drop)
    tar = rig.t / "out.tar"
    make_tar(tar, members)
    lines = ["[b2] python 3.11.14"]
    if stop:
        lines.append(f"[STOP] cnull-{E}: C-NULL ... PILOT C-NULL FAILED  <{CFG}>")
    if result_ok:
        names = "bogus" if bogus_result else " ".join(x["name"] for x in c["steps"])
        lines.append(f"RESULT ok {names}  <{CFG}>")
    lines.append("[b2] all drivers done, exit 0")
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
        p = r.clone / B / f"{CFG}.json"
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
                p = subprocess.run(["bash", str(r.clone / B / "eavail139_b2_connect_pilot.sh"), "submit",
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

    def test_m15_a_phase_env_sha_mismatch_refuses(self):
        r = self.make()
        p = r.clone / B / "eavail139_b2_connect_pilot.sh"
        p.write_text(p.read_text().replace("\nENV_SHA=none\n", "\nENV_SHA=" + "a" * 64 + "\n", 1))
        rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
        self.assertEqual(rc, 3, out)
        self.assertIn("ENV_SHA", out)
        self.assertEqual(r.calls(), [])

    def test_n1_a_dot_component_in_an_input_path_refuses(self):
        """the template's own path-list snippet, run on a config whose pscratch input has a '..' component"""
        tmpl = (HERE / "eavail139_b2_connect.template.sh").read_text()
        a = tmpl.index("PATHS=$(cd \"$R\" && python3 -I -B -c '") + len("PATHS=$(cd \"$R\" && python3 -I -B -c '")
        code = tmpl[a:tmpl.index("' $(for c in $CONFIGS", a)]
        with tempfile.TemporaryDirectory() as td:
            for bad, want in (("/pscratch/sd/j/josephrb/x/../y.npz", 1), ("/pscratch/sd/j/josephrb//y.npz", 1),
                              ("/pscratch/sd/j/josephrb/./y.npz", 1), ("/pscratch/sd/j/josephrb/y.npz", 0)):
                c = Path(td) / "c.json"
                c.write_text(json.dumps({"ns": "/pscratch/sd/j/josephrb/eav139-b2-pilot/E",
                                         "steps": [{"inputs": [bad]}]}))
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
        self.assertEqual(r.sublog.read_text(), f"12345 3600 {NAME}\n")
        self.assertEqual((r.t / "OUT" / "jobid.txt").read_text().strip(), "12345")
        # cov2d's release (2026-12-10): one committed line naming the id AND name, copied from the log
        self.assertEqual((r.t / "OUT" / "eav139-log-line.txt").read_text().splitlines(),
                         [f"source: {r.sublog}", f"command: grep -x -F -- '12345 3600 {NAME}' {r.sublog}",
                          f"12345 3600 {NAME}"])
        calls = r.calls()
        self.assertTrue(any("sbatch --parsable" in c for c in calls))
        self.assertFalse(any("/global/cfs" in c for c in calls), "a login call touched a CFS path")
        sb = (r.t / "sbatch-copy").read_text()
        self.assertNotRegex(sb, r"__[A-Z_]+__")
        self.assertIn(f"#SBATCH -J {NAME}", sb)
        self.assertIn("export EAV139_EXPECT_ENV_SHA256=none", sb)                    # M15: the pilot records

    def test_quota_with_no_room_refuses_before_any_write(self):
        r = self.make({"showquota": quota("17.99")})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("does not fit under 90%", out)
        self.assertFalse(any("git clone" in c or "sbatch" in c for c in r.calls()))

    def test_quota_records_the_par_uncapped(self):
        r = self.make()
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        self.assertIn("PAR 1 (no stage)", (r.t / "OUT" / "quota.txt").read_text())
        self.assertEqual((r.t / "OUT" / "par.txt").read_text(), "1\n")

    def test_quota_units_are_bytes_at_the_room_boundary(self):
        """AMENDMENT 1 (no stage): ROOM = 0.90 x quota - used - pad - N x KEEP_BYTES - DEPLOY_BYTES >= 0. showquota's
        TiB is 2**40 bytes; used is padded by 0.01 TiB (B5) and the printed quota lowered by 0.01 TiB (read b3-p-r2).
        The boundary is found from the FILLED constants (read b3-p-r1) and both sides are run; a unit slip, a dropped
        pad or a dropped KEEP or DEPLOY term moves it, so a case then fails."""
        r0 = self.make()
        k = {l.split("=", 1)[0]: l.split("=", 1)[1] for l in (r0.clone / B / "eavail139_b2_connect_pilot.sh").read_text()
             .splitlines() if l.split("=", 1)[0] in ("KEEP_BYTES", "DEPLOY_BYTES", "STAGE_BYTES")}
        self.assertNotIn("STAGE_BYTES", k)
        keep, deploy = int(k["KEEP_BYTES"]), int(k["DEPLOY_BYTES"])

        def room(used):
            return 0.90 * (20.00 - 0.01) * 2**40 - (used + 0.01) * 2**40 - keep - deploy
        last = max(u / 100 for u in range(1700, 1800) if room(u / 100) >= 0)     # the largest used that fits
        for used, ok in ((last, True), (round(last + 0.01, 2), False)):
            r = self.make({"showquota": quota(f"{used:.2f}")})
            rc, out = r.run("submit", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 0 if ok else 7, (used, out))
            self.assertIn(f"keep {keep} bytes each, deploy {deploy}", (r.t / "OUT" / "quota.txt").read_text())

    @staticmethod
    def quota_code():
        """the template's own quota code (the shell's single quote ends it)"""
        lines = (HERE / "eavail139_b2_connect.template.sh").read_text().splitlines()
        i = next(k for k, l in enumerate(lines) if l.startswith("U = {")) - 1
        j = next(k for k, l in enumerate(lines) if k > i and l.startswith("open(sys.argv[3]"))
        return "\n".join(lines[i:j] + [lines[j].split("'", 1)[0]])

    def run_quota(self, used, par, keep, n, deploy):
        td = tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        sq, pf = Path(td.name) / "sq.txt", Path(td.name) / "par.txt"
        sq.write_text(quota(used))
        p = subprocess.run([sys.executable, "-I", "-B", "-c", self.quota_code(), str(sq), str(par), str(pf), str(keep),
                            str(n), str(deploy)], capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr, (pf.read_text() if pf.exists() else None)

    @staticmethod
    def room(used, keep, n, deploy):
        """ROOM from the recorded row's printed quota (20.00 TiB, lowered one printed unit) and a used value printed
        with len(decimals) digits (its pad is one unit of that precision)"""
        dec = len(used.split(".")[1])
        return 0.90 * (20.00 - 0.01) * 2**40 - (float(used) + 10**-dec) * 2**40 - n * keep - deploy

    def test_the_quota_code_takes_no_stage_operand(self):
        """the template's own quota code, run on a recorded snapshot: N = 9 and PAR 3 give par.txt 3 (no cap), at the
        largest used that fits, where the retired stage cap floor(room / 53,845,919,075) would have lowered PAR"""
        keep, n, deploy, old_stage = 3125732408, 9, 10**9, 53845919075
        used = max((f"{u / 100:.2f}" for u in range(1600, 1800) if self.room(f"{u / 100:.2f}", keep, n, deploy) >= 0),
                   key=float)
        self.assertLess(self.room(used, keep, n, deploy) // old_stage, 3)        # the old cap would differ here
        rc, out, par = self.run_quota(used, 3, keep, n, deploy)
        self.assertEqual(rc, 0, out)
        self.assertEqual(par, "3\n")

    def test_the_quota_boundary_sees_the_keep_and_deploy_terms_each_alone(self):
        """MAJOR 4 (read b2-a1-r1): at 0.01 TiB the grid is coarser than KEEP_BYTES (3.1 GB) and DEPLOY_BYTES (2.0 GB),
        so a dropped term could leave every case unchanged. With used printed to 4 decimals (the recorded row, used
        value only, D3) the grid is 0.0001 TiB; for each term a used value whose ROOM is in [-3/4, -1/4] of that term
        must refuse (it would fit without the term), and one in [1/4, 3/4] must fit"""
        sys.path.insert(0, str(HERE))
        import fill_connect_b2 as fill
        keep, deploy, n = int(fill.KEEP_BYTES), fill.deploy_bytes(), 1
        grid = [f"{u / 10000:.4f}" for u in range(170000, 180000)]
        for term in (keep, deploy):
            for lo, hi, ok in ((-0.75, -0.25, False), (0.25, 0.75, True)):
                used = next(u for u in grid if lo * term <= self.room(u, keep, n, deploy) <= hi * term)
                rc, out, par = self.run_quota(used, 1, keep, n, deploy)
                self.assertEqual(rc == 0, ok, (term, used, out))
                if not ok:
                    self.assertIn("does not fit under 90%", out)

    def test_cpu_balance_gate_with_both_recorded_iris_reads(self):
        """the director, 2026-12-05: held = LIMIT_S x 1 node (AMENDMENT 2: 3600 s = 1.00 node-h); 11-24 leaves 630.4
        and 12-05 86.4"""
        for text, left in ((IRIS_1124, "630.4"), (IRIS_1205, "86.4")):
            r = self.make({"iris": text})
            rc, out = r.run("submit", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 0, out)
            got = (r.t / "OUT" / "cpu-balance.txt").read_text()
            self.assertIn(f"remaining {left} node-h; this job holds 1.00", got)
            calls = r.calls()
            self.assertLess(max(i for i, c in enumerate(calls) if c.endswith("timeout 120 iris")),
                            min(i for i, c in enumerate(calls) if "sbatch --parsable" in c))

    def test_cpu_balance_boundary_and_refusals_make_no_sbatch(self):
        """1.00 held (AMENDMENT 2) fits exactly at 21.0 remaining (20000 - 19979.0) and not at 20.9"""
        r = self.make({"iris": iris_charged(19979.0)})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        bad = [({"iris": iris_charged(19979.1)}, "no override"),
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

    def test_the_symlink_check_names_every_consume_src(self):
        """MAJOR 4 (read b2-a1-r1): the stub answers any SYMLINK-COMPONENT command, so the command itself must be shown
        to carry each config's consume sources (section 8's dumps) and the pscratch root"""
        r = self.make()
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        cmd = [c for c in r.calls() if "SYMLINK-COMPONENT" in c]
        self.assertEqual(len(cmd), 1)
        cfgs = sorted((r.clone / B).glob("config-pilot-*.json"))
        srcs = [s["src"] for c in cfgs for s in json.loads(c.read_text())["steps"] if s["kind"] == "consume"]
        self.assertEqual(len(srcs), 2 * len(cfgs))
        for p in srcs + ["/pscratch/sd/j/josephrb"]:
            self.assertIn(f" {p} ", f" {cmd[0].split('for p in ', 1)[1].split('; do', 1)[0]} ", p)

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
        r = self.make({"corrupt_sha": "eavail139_cexact.py"})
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
        for ex in ("62600001:foreign\n777:eav139_b2pil", "62600001:foreign\t777:x", "62600001:foreign\r"):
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
        for ex in ("62600001", "abc:x", "1:eav139_b2pil", "*:x", "1:a;b"):
            r, rc, out = self.sub("", ex)
            self.assertEqual(rc, 3, (ex, out))
            self.assertEqual(r.calls(), [], ex)


class TestFetch(RigCase):
    def rig(self, **kw):
        r = self.make()
        r.sublog.write_text(f"12345 3600 {NAME}\n")
        r.scen.write_text(json.dumps(good_fetch_scenario(r, **kw)))
        return r

    def test_happy_fetch(self):
        r = self.rig()
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        self.assertTrue((r.t / "OUT" / "sacct-steps.txt").exists())

    def test_stop_lines_exit_8(self):
        r = self.rig(stop=True)
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 8, out)
        self.assertIn("PILOT C-NULL FAILED", (r.t / "OUT" / "STOP-LINES.txt").read_text())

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
        r = self.rig(drop=f"./{E}/out/cexact-{E}.json")
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("lacks", out)

    def test_p_r1_evidence_refusals(self):
        """read b3-p-r1: a fetch refuses evidence that disagrees with itself or with this job"""
        cases = [({"pf_job": "999"}, "preflight.json job"), ({"bad_verdict": "FAIL"}, "verdict"),
                 ({"bogus_result": True}, "RESULT ok line"),
                 ({"sums_skip": ("lat_BeamAngleX_1_v2.npz",)}, "not in SHA256SUMS"),
                 ({"no_digest": True}, "not in SHA256SUMS"),                       # read b2-r4: None is no match
                 ({"extra_sums": (("a" * 64, "../../../job.out"),)}, "does not verify")]
        for kw, why in cases:
            r = self.rig(**kw)
            rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 7, (kw, out))
            self.assertIn(why, out, kw)
            if "extra_sums" in kw:                         # refused as a NAME, before any read of it
                self.assertIn("SHA256SUMS row ../../../job.out", (r.t / "OUT" / "sums-check-BeamAngleX_1.txt").read_text())

    def test_a_fetch_without_a_clean_protected_end_record_refuses(self):
        """cov2d's re-check (i): the driver's end snapshot is required, listed and verified in SHA256SUMS, complete,
        unchanged and covering exactly the config's protected paths; its absence refuses"""
        rows = lambda ps: [{"path": q} for q in ps]
        cases = [({"drop": f"./{E}/out/protected-end.json"}, "lacks"),
                 ({"sums_skip": ("protected-end.json",)}, "unverified protected-end.json"),
                 ({"pend": lambda ps: {"complete": True, "changed": [[ps[0], ["atime_ns"]]], "before": rows(ps),
                                       "after": rows(ps)}}, "protected-end.json is not"),
                 ({"pend": lambda ps: {"changed": [], "before": rows(ps), "after": rows(ps)}}, "protected-end.json is not"),
                 ({"pend": lambda ps: {"complete": True, "changed": [], "before": rows(ps[1:]), "after": rows(ps[1:])}},
                  "protected-end.json is not"),
                 ({"pend": lambda ps: {"complete": True, "before": rows(ps), "after": rows(ps)}}, "protected-end.json is not"),
                 ({"pend": lambda ps: {"complete": True, "changed": [],              # read b2-a1-r2: contradictory
                                       "before": [dict(x, atime_ns=1) for x in rows(ps)],
                                       "after": [dict(x, atime_ns=2) for x in rows(ps)]}}, "protected-end.json is not")]
        for kw, why in cases:
            r = self.rig(**kw)
            rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 7, (kw, out))
            self.assertIn(why, out + "".join(x.read_text() for x in (r.t / "OUT").glob("*-BeamAngleX_1.txt")), kw)

    def test_p_r1_partials_and_strays_refuse(self):
        for name in ("./BeamAngleX_1/out/lat_BeamAngleX_1_v2.npz.eavail139-partial", "./unknown/out/extra.txt"):
            r = self.rig(extra={name: b"x"})
            rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 7, (name, out))
            self.assertIn("tar member", out)

    def test_n2_sums_must_verify_every_required_receipt(self):
        for kw in ({"sums_skip": ("cexact-BeamAngleX_1.json",)}, {"sums_empty": True}):
            r = self.rig(**kw)
            rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 7, (kw, out))
            self.assertIn("does not verify", out)

    def test_m11_an_absolute_or_unprefixed_member_refuses(self):
        for name in ("/etc/eav139-escape", "BeamAngleX_1/out/x.txt", "./BeamAngleX_1/./out/x", "./a//b"):
            r = self.rig(extra={name: b"x"})
            rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 7, (name, out))
            self.assertIn("tar member", out)
        self.assertFalse(Path("/etc/eav139-escape").exists())

    def test_m11_a_missing_driver_log_refuses(self):
        r = self.rig(drop=f"./driver-{CFG}.log")
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("lacks driver-", out)

    def test_m8_the_fetch_walks_the_roster_not_a_glob(self):
        r = self.rig()
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        tar = [c for c in r.calls() if "tar --null" in c]
        self.assertEqual(len(tar), 1)
        self.assertIn(f"for e in {E}; do", tar[0])
        self.assertNotIn("*/out", tar[0])
        self.assertIn("|| exit 9", tar[0])

    def _collect(self, build):
        """read b2-r4: run the logged remote collection command itself (ROOT moved to a temp dir) on a built tree"""
        r = self.rig()
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        cmd = [c for c in r.calls() if "tar --null" in c][0]
        cmd = cmd[cmd.index("/usr/bin/env -i"):]
        root = r.t / "remote-root"
        (root / E / "out").mkdir(parents=True)
        build(root)
        cmd = cmd.replace(ROOT, str(root)).replace("/usr/bin/env -i ", "/usr/bin/env -i COPYFILE_DISABLE=1 ", 1)
        p = subprocess.run(["bash", "-c", cmd], capture_output=True)       # (macOS tar adds ._ members without it)
        names = sorted(m.name for m in tarfile.open(fileobj=io.BytesIO(p.stdout)).getmembers()) if p.returncode == 0 else []
        return p.returncode, names

    def test_r4_a_stop_that_left_no_driver_log_still_collects_the_incident_receipts(self):
        rc, names = self._collect(lambda root: (root / E / "out" / "STOP-COV2D.txt").write_text("x"))
        self.assertEqual(rc, 0)
        self.assertEqual(names, [f"./{E}/out/STOP-COV2D.txt"])

    def test_r4_the_collection_takes_logs_and_small_files_only(self):
        def build(root):
            (root / f"driver-{CFG}.log").write_text("RESULT ok\n")
            for n in ("steps.json", "lat.npz", "x.root", "y.npz.eavail139-partial"):
                (root / E / "out" / n).write_text("x")
        rc, names = self._collect(build)
        self.assertEqual(rc, 0)
        self.assertEqual(names, sorted([f"./driver-{CFG}.log", f"./{E}/out/steps.json"]))

    def test_r4_a_symlinked_log_or_endpoint_level_exits_9(self):
        def link_log(root):
            (root / "elsewhere.log").write_text("x"); (root / f"driver-{CFG}.log").symlink_to(root / "elsewhere.log")

        def link_out(root):
            (root / E / "out").rmdir(); (root / "o").mkdir(); (root / E / "out").symlink_to(root / "o")
        def dangling_log(root):
            (root / f"driver-{CFG}.log").symlink_to(root / "nowhere.log")
        for build in (link_log, link_out, dangling_log):
            rc, _ = self._collect(build)
            self.assertEqual(rc, 9, build.__name__)

    def test_unlogged_job_refused_locally(self):
        r = self.rig()
        rc, out = r.run("fetch", "54321", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 3, out)
        self.assertEqual(r.calls(), [])


DIAG_ES = ["Muon_Energy_MINOS_0", "Muon_Energy_MINOS_1"]


def diag_fetch_scenario(rig, drop=None, stop=False, result_skip=None, sums_skip=(), pend=None, report=None):
    """A diag fetch tar in the driver's shapes, for both MINOS configs: each endpoint's steps.json, preflight.json,
    protected-end.json and its diag report (the tool step's receipt), all in its SHA256SUMS; one RESULT ok each."""
    import hashlib
    root, name = PHASE_RN["diag"]
    members, lines = {}, ["[b2] python 3.11.14"]
    for e in DIAG_ES:
        cfg = f"config-diag-{e}"
        c = json.loads((rig.clone / B / f"{cfg}.json").read_text())
        ps = [{"path": q} for q in c["protected"]]
        fm = {f"./{e}/out/steps.json": b"[]", f"./{e}/out/preflight.json": json.dumps({"job": "12345"}).encode(),
              f"./{e}/out/protected-end.json": json.dumps(
                  pend(c["protected"]) if pend else {"complete": True, "changed": [], "before": ps, "after": ps}
              ).encode()}
        for st in c["steps"]:
            if st.get("receipt"):
                fm["./" + os.path.relpath(st["receipt"], root)] = report or json.dumps(
                    {"mode": "diag", "lateral": st["argv"][5]}).encode()
        pre = f"./{e}/out/"
        rows = [(hashlib.sha256(v).hexdigest(), k[len(pre):]) for k, v in sorted(fm.items())
                if k[len(pre):] not in sums_skip]
        members.update(fm)
        members[f"./{e}/out/SHA256SUMS"] = b"".join(f"{x}  {y}\n".encode() for x, y in rows)
        members[f"./driver-{cfg}.log"] = b"RESULT ok\n"
        if stop and e == DIAG_ES[0]:
            lines.append(f"[STOP] diag-{e}: refused  <{cfg}>")
        if e != result_skip:
            lines.append(f"RESULT ok {' '.join(x['name'] for x in c['steps'])}  <{cfg}>")
    lines.append("[b2] all drivers done, exit 0")
    if drop:
        members.pop(drop)
    tar = rig.t / "out.tar"
    make_tar(tar, members)
    return {"job_row": f"12345|{name}|COMPLETED|0:0|900|billing=256,cpu=256,mem=487802M,node=1|regular_1|m3246|1G\n",
            "steps_rows": "12345.batch|1G|2G|900\n", "job_out": "\n".join(lines) + "\n", "tar": str(tar)}


class TestDiagConnect(RigCase):
    """the filled diag connect (the director, 2026-12-10): it submits eav139_b2dg at PAR 1 with the pilot's env sha
    and 00:35:00, and its fetch checks each MINOS endpoint's diag report, not prod's products"""

    def drig(self, **kw):
        r = self.make(phase="diag")
        r.sublog.write_text(f"12345 2100 {r.name}\n")
        r.scen.write_text(json.dumps({**json.loads(r.scen.read_text()), **diag_fetch_scenario(r, **kw)}))
        return r

    def test_the_diag_connect_submits_eav139_b2dg(self):
        r = self.make(phase="diag")
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        self.assertEqual(r.sublog.read_text(), "12345 2100 eav139_b2dg\n")
        self.assertEqual((r.t / "OUT" / "par.txt").read_text(), "1\n")
        sb = (r.t / "sbatch-copy").read_text()
        self.assertNotRegex(sb, r"__[A-Z_]+__")
        self.assertIn("#SBATCH -J eav139_b2dg", sb)
        self.assertIn("#SBATCH -t 00:35:00", sb)
        env = [l for l in sb.splitlines() if l.startswith("export EAV139_EXPECT_ENV_SHA256=")]
        self.assertEqual(len(env), 1)
        self.assertRegex(env[0], r"=[0-9a-f]{64}$")                                # M15: the pilot's sha, matched
        self.assertFalse(any("/global/cfs" in c for c in r.calls()), "a login call touched a CFS path")

    def test_a_good_diag_fetch(self):
        r = self.drig()
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        for e in DIAG_ES:
            self.assertIn("EVIDENCE OK", (r.t / "OUT" / f"evidence-{e}.txt").read_text())

    def test_a_missing_diag_report_refuses(self):
        r = self.drig(drop=f"./{DIAG_ES[1]}/out/diag-{DIAG_ES[1]}.json")
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn(f"lacks {DIAG_ES[1]}/out/diag-{DIAG_ES[1]}.json", out)

    def test_a_diag_report_outside_sha256sums_refuses(self):
        r = self.drig(sums_skip=(f"diag-{DIAG_ES[0]}.json",))
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn(f"unverified diag-{DIAG_ES[0]}.json", (r.t / "OUT" / f"sums-check-{DIAG_ES[0]}.txt").read_text())

    def test_one_config_without_its_result_line_refuses(self):
        r = self.drig(result_skip=DIAG_ES[1])
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn(f"no single RESULT ok line for config-diag-{DIAG_ES[1]}.json", out)

    def test_a_changed_protected_path_refuses(self):
        rows = lambda ps: [{"path": q} for q in ps]
        r = self.drig(pend=lambda ps: {"complete": True, "changed": [[ps[0], ["atime_ns"]]], "before": rows(ps),
                                       "after": rows(ps)})
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("protected-end.json is not", out)

    def test_a_stop_line_exits_8(self):
        r = self.drig(stop=True)
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 8, out)
        self.assertIn(f"[STOP] diag-{DIAG_ES[0]}", (r.t / "OUT" / "STOP-LINES.txt").read_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
