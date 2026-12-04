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
ROOT = "/pscratch/sd/j/josephrb/eav139-b3-p"
NAME = "eav139_b3p"
CFGS = ["config-p-cv", "config-p-mp1", "config-p-b5", "config-p-re1"]
FAMS = ["cv", "mp1", "b5", "re1"]

STUB = textwrap.dedent(r'''
    #!/usr/bin/env python3
    import hashlib, json, os, subprocess, sys
    sc = json.load(open(os.environ["STUB_SCENARIO"]))
    cmd = " ".join(sys.argv[1:])
    with open(os.environ["STUB_LOG"], "a") as f:
        f.write(cmd + "\n")
    def out(s, rc=0):
        sys.stdout.write(s); sys.stdout.flush(); sys.exit(rc)
    clone, root, hist = os.environ["STUB_CLONE"], os.environ["STUB_ROOT"], os.environ["STUB_HIST"]
    if "squeue -h -u josephrb" in cmd:
        out(sc.get("squeue", ""))
    if "sacct -X -n -P -u josephrb" in cmd:
        out(sc.get("sacct_user", ""))
    if cmd.endswith("showquota"):
        out(sc.get("showquota", "| pscratch | 17.77 TiB | 20.00 TiB | 88.8% |\n"))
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
    def __init__(self, scenario=None, cert_hours=4):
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
        validity = f"-5m:+{cert_hours * 60}m" if cert_hours > 0 else "-60m:+20m"
        subprocess.run(["ssh-keygen", "-q", "-s", str(t / "ca"), "-I", "test", "-n", "josephrb", "-V", validity,
                        str(home / ".ssh" / "nersc.pub")], check=True)
        self.home = home
        (t / "bin").mkdir()
        stub = t / "bin" / "ssh"
        stub.write_text(STUB)
        stub.chmod(0o755)
        self.log = t / "ssh.log"
        self.log.write_text("")
        self.scen = t / "scenario.json"
        self.scen.write_text(json.dumps(scenario or {}))
        self.sublog = t / "EAV139_LOG"

    def env(self):
        env = dict(os.environ)
        env.update({"PATH": f"{self.t / 'bin'}:{os.environ['PATH']}", "HOME": str(self.home),
                    "STUB_SCENARIO": str(self.scen), "STUB_LOG": str(self.log), "STUB_CLONE": str(self.clone),
                    "STUB_ROOT": ROOT, "STUB_HIST": HIST, "STUB_NAME": NAME,
                    "STUB_SBATCH_COPY": str(self.t / "sbatch-copy"),
                    "EAV139_LOG": str(self.sublog), "EAV139_COV2D_ACK": "TEST-NO-ACK"})
        return env

    def cleanup(self):
        self._td.cleanup()

    def run(self, *args):
        env = self.env()
        got = subprocess.run(["bash", "-c", "command -v ssh"], capture_output=True, text=True, env=env).stdout.strip()
        assert got == str(self.t / "bin" / "ssh"), f"ssh resolves to {got}, not the stub"
        p = subprocess.run(["bash", str(self.clone / B / "eavail139_b3p_connect.sh"), *args],
                           capture_output=True, text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def calls(self):
        return [l for l in self.log.read_text().splitlines() if l.strip()]


def good_fetch_scenario(rig, result_ok=True, stop=False, qos="regular_1", npz_member=False, drop=None):
    """A fetch tar carrying, per family, SHA256SUMS, steps.json, preflight.json and every receipt its config names."""
    sums = b"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  steps.json\n"
    members, lines = {}, ["[b3] python 3.11.14"]
    for cfg, fam in zip(CFGS, FAMS):
        c = json.loads((rig.clone / B / f"{cfg}.json").read_text())
        members[f"./{fam}/out/SHA256SUMS"] = sums
        members[f"./{fam}/out/steps.json"] = b""
        members[f"./{fam}/out/preflight.json"] = b"{}"
        for st in c["steps"]:
            if st.get("receipt"):
                members["./" + os.path.relpath(st["receipt"], ROOT)] = b"{}"
        members[f"./driver-{cfg}.log"] = b"RESULT ok\n"
        if result_ok:
            lines.append(f"RESULT ok {' '.join(x['name'] for x in c['steps'])}  <{cfg}>")
    if stop:
        lines.append(f"[STOP] equiv-mp1_em_p1: verdict 'FAIL', not 'PASS'  <config-p-mp1>")
    if npz_member:
        members["./mp1/out/mp1_zero_v2.npz"] = b"x"
    if drop:
        members.pop(drop)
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
        for args in ([], ["bogus"], ["submit", "x"], ["fetch", "notanumber", "o", "a" * 40]):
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
        self.assertEqual(r.sublog.read_text(), f"12345 7200 {NAME}\n")
        self.assertEqual((r.t / "OUT" / "jobid.txt").read_text().strip(), "12345")
        calls = r.calls()
        self.assertTrue(any("sbatch --parsable" in c for c in calls))
        self.assertFalse(any("/global/cfs" in c for c in calls), "a login call touched a CFS path")
        sb = (r.t / "sbatch-copy").read_text()
        self.assertNotRegex(sb, r"__[A-Z_]+__")
        self.assertIn(f"#SBATCH -J {NAME}", sb)
        self.assertIn("for cfg in config-p-cv.json config-p-mp1.json config-p-b5.json config-p-re1.json; do", sb)

    def test_quota_boundary_is_pinned_in_bytes(self):
        """used + NEED_BYTES (26,082,689,729) + 0.01 TiB <= 0.90 x 20.00 TiB: 17.96 TiB passes, 17.97 refuses."""
        r = self.make({"showquota": "| pscratch | 17.96 TiB | 20.00 TiB | 89.8% |\n"})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        r = self.make({"showquota": "| pscratch | 17.97 TiB | 20.00 TiB | 89.9% |\n"})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("no override", out)
        self.assertFalse(any("git clone" in c or "sbatch" in c for c in r.calls()))

    def test_purge_age_within_the_margin_refuses(self):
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


class TestFetch(RigCase):
    def rig(self, **kw):
        r = self.make()
        r.sublog.write_text(f"12345 7200 {NAME}\n")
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

    def test_unlogged_job_refused_locally(self):
        r = self.rig()
        rc, out = r.run("fetch", "54321", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 3, out)
        self.assertEqual(r.calls(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
