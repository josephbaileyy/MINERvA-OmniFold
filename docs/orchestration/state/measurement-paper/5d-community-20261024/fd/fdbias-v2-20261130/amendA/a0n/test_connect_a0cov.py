#!/usr/bin/env python3
"""Harness for the filled coverage-check connect (connect-a0cov.sh): test_connect_a0n_job.py adapted, eavail139 binding 3's pattern. No NERSC:
every case runs the real connect from a private clone whose origin is a local bare repository, with a throwaway SSH
CA cert as the NERSC cert, and stubs for `ssh`, `pmset` and `ioreg` first on PATH. The ssh stub answers each remote
call from a scenario file and computes the remote sha256s from the clone, so the digest check is exercised for real.
Each case first asserts that every stubbed tool resolves to its stub.
Fixtures are RECORDED texts from main, read in place: the iris outputs and the power record of binding 3
(receipts/local-20261204/, PROVENANCE.txt there) and the showquota record of preservation-20261014.

DISK (the director, 2026-12-04): it refuses to start below 10 GB free; it makes ONE shared bare clone per run and
gives each case a `--shared` sparse clone, each in a TemporaryDirectory removed in tearDown/tearDownModule.

    python3 -I -B test_connect_a0cov.py        (needs git, ssh-keygen, tar, shasum)
"""
import hashlib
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
B = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n"
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
ROOT = "/pscratch/sd/j/josephrb/fdb-a0cov-run1"
NAME = "fdb_a0cov"
B3 = WT / "docs/orchestration/state/v2-20261130/eavail139/binding3/receipts/local-20261204"

STUB = textwrap.dedent(r'''
    #!/usr/bin/env python3
    import hashlib, json, os, subprocess, sys
    sc = json.load(open(os.environ["STUB_SCENARIO"]))
    cmd = " ".join(sys.argv[1:])
    with open(os.environ["STUB_LOG"], "a") as f:
        f.write(cmd + "\n")
    if sc.get("kill_caf"):                     # this connect's own caffeinate dies after the first call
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
    clone, root, name = os.environ["STUB_CLONE"], os.environ["STUB_ROOT"], os.environ["STUB_NAME"]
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
        tgt = cmd.rstrip('"').split("cat > ", 1)[1]
        if tgt == f"{root}/{name}.sbatch":
            open(os.environ["STUB_SBATCH_COPY"], "w").write(data)
        elif tgt == f"{root}/binding-files.sha256":
            open(os.environ["STUB_FILES_COPY"], "w").write(data)
        else:
            out("STUB: unexpected write target " + tgt, 98)
        out("")
    if "sha256sum" in cmd:
        inner = cmd.split("sha256sum", 1)[1].rstrip('"').split()
        lines = []
        for p in inner:
            if p == f"{root}/{name}.sbatch":
                data = open(os.environ["STUB_SBATCH_COPY"], "rb").read()
            elif p == f"{root}/binding-files.sha256":
                data = open(os.environ["STUB_FILES_COPY"], "rb").read()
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

QUOTA_TEXT = (WT / "docs/orchestration/state/2d-closeout/preservation-20261014/outputs/showquota_hpss.txt").read_text()
QUOTA_USED = "   16.77TiB"
IRIS_1205 = (B3 / "iris-fixtures" / "iris-20261205.out.txt").read_text()
IRIS_1124 = (B3 / "iris-fixtures" / "iris-20261124.out.txt").read_text()
M3246_1205 = "m3246               2631.7            10000.0     19913.6      20000.0"
assert IRIS_1205.count(M3246_1205) == 1
PMSET_AC = (B3 / "power-record" / "pmset-batt.txt").read_text()
IOREG_OPEN = (B3 / "power-record" / "ioreg-clamshell.txt").read_text()
PSTUB = '#!/bin/bash\n[ "$*" = "-g batt" ] || { echo "PSTUB: $*" >&2; exit 97; }\ncat "$STUB_PMSET"\n'
ISTUB = '#!/bin/bash\n[ "$*" = "-r -k AppleClamshellState -d 1" ] || { echo "ISTUB: $*" >&2; exit 97; }\ncat "$STUB_IOREG"\n'


def quota(used):
    assert QUOTA_TEXT.count(QUOTA_USED) == 1
    return QUOTA_TEXT.replace(QUOTA_USED, f"{used}TiB".rjust(len(QUOTA_USED)))


def iris_charged(charged):
    """today's recorded iris text with only m3246's project Charged column replaced"""
    return IRIS_1205.replace(M3246_1205, M3246_1205.replace("19913.6", f"{charged:.1f}".rjust(7)))


def on_battery(pct):
    a, b = "Now drawing from 'AC Power'", "100%; charged; 0:00 remaining"
    assert PMSET_AC.count(a) == 1 and PMSET_AC.count(b) == 1
    return PMSET_AC.replace(a, "Now drawing from 'Battery Power'").replace(b, f"{pct}%; discharging; 3:10 remaining")


def lid_closed():
    a = '"AppleClamshellState" = No'
    assert IOREG_OPEN.count(a) == 1
    return IOREG_OPEN.replace(a, '"AppleClamshellState" = Yes')


def make_tar(path, members):
    with tarfile.open(path, "w") as t:
        for name, data in members.items():
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            t.addfile(ti, io.BytesIO(data))


MIN_FREE = 10 * 10**9
SHARED = {}


def sparse_patterns():
    replay = json.loads((HERE / "replay.json").read_text())
    srcs = sorted({e["source"] for e in replay["truths"].values() if e.get("source")})
    return [B + "/", "nd-unfolding/*.py", "nd-unfolding/pv-ladder/*.py", "*atime*", "*ATIME*",
            "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-prr/dry/cluster/stage.json",
            *srcs]


def setUpModule():
    free = shutil.disk_usage(tempfile.gettempdir()).free
    if free < MIN_FREE:
        raise SystemExit(f"REFUSED: {free / 1e9:.1f} GB free under {tempfile.gettempdir()}, below 10 GB")
    SHARED["td"] = tempfile.TemporaryDirectory(prefix="a0n-connect-harness-")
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
        self._td = tempfile.TemporaryDirectory(prefix="a0n-connect-case-")
        t = self.t = Path(self._td.name)
        clone = t / "clone"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", "-b", "main", str(SHARED["bare"]),
                        str(clone)], check=True)
        subprocess.run(["git", "-C", str(clone), "sparse-checkout", "set", "--no-cone", *sparse_patterns()], check=True)
        subprocess.run(["git", "-C", str(clone), "checkout", "-q", "main"], check=True)
        self.clone, self.m = clone, SHARED["head"]
        home = t / "home"
        (home / ".ssh").mkdir(parents=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(t / "ca")], check=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(home / ".ssh" / "nersc")], check=True)
        validity = ("+1d:+3d" if cert_hours == "future" else f"-5m:+{cert_hours * 60}m" if cert_hours > 0
                    else "-60m:+20m")
        subprocess.run(["ssh-keygen", "-q", "-s", str(t / "ca"), "-I", "test", "-n", "josephrb", "-V", validity,
                        str(home / ".ssh" / "nersc.pub")], check=True)
        self.home = home
        (t / "bin").mkdir()
        (t / "bin" / "ssh").write_text(STUB)
        (t / "bin" / "ssh").chmod(0o755)
        for name, body, text in (("pmset", PSTUB, pmset), ("ioreg", ISTUB, ioreg)):
            (t / "bin" / name).write_text(body)
            (t / "bin" / name).chmod(0o755)
            (t / f"{name}.txt").write_text(text)
        self.exempt = exempt
        self.log = t / "ssh.log"
        self.log.write_text("")
        self.scen = t / "scenario.json"
        self.scen.write_text(json.dumps({"showquota": quota("17.77"), "iris": IRIS_1205, **(scenario or {})}))
        self.sublog = t / "FDB_A0N_LOG"

    def env(self):
        env = dict(os.environ)
        env.update({"PATH": f"{self.t / 'bin'}:{os.environ['PATH']}", "HOME": str(self.home),
                    "STUB_SCENARIO": str(self.scen), "STUB_LOG": str(self.log), "STUB_CLONE": str(self.clone),
                    "STUB_ROOT": ROOT, "STUB_NAME": NAME, "STUB_SBATCH_COPY": str(self.t / "sbatch-copy"),
                    "STUB_FILES_COPY": str(self.t / "files-copy"),
                    "FDB_A0N_LOG": str(self.sublog), "FDB_A0N_COV2D_ACK": "TEST-NO-ACK",
                    "FDB_A0N_DIRECTOR_GO": "TEST-NO-GO",
                    "STUB_PMSET": str(self.t / "pmset.txt"), "STUB_IOREG": str(self.t / "ioreg.txt")})
        env.pop("FDB_A0N_EXEMPT_JOBS", None)
        if self.exempt is not None:
            env["FDB_A0N_EXEMPT_JOBS"] = self.exempt
        return env

    def cleanup(self):
        self._td.cleanup()

    def run(self, *args, env=None):
        env = env or self.env()
        for tool in ("ssh", "pmset", "ioreg"):
            got = subprocess.run(["bash", "-c", f"command -v {tool}"], capture_output=True, text=True,
                                 env=env).stdout.strip()
            assert got == str(self.t / "bin" / tool), f"{tool} resolves to {got}, not the stub"
        p = subprocess.run(["bash", str(self.clone / B / "connect-a0cov.sh"), *args], capture_output=True,
                           text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def calls(self):
        return [l for l in self.log.read_text().splitlines() if l.strip()]


def fetch_scenario(rig, result="ok", stop=False, qos="debug", drop=None, job="12345", trips="", extra=None,
                   summary_result=None, bad_name=None):
    jsonl = "\n".join(json.dumps(x) for x in [
        {"row": "product", "truth": "W1", "verdict": "PASS"},
        {"row": "summary", "result": summary_result or result, "products": 1}]) + "\n"
    files = {"coverage.jsonl": jsonl.encode(), "preflight.json": json.dumps({"job": job}).encode(),
             "atime.json": b"{}", "fence-trips.log": trips.encode()}
    files.update(extra or {})
    sums = "".join(f"{hashlib.sha256(d).hexdigest()}  {n}\n" for n, d in sorted(files.items()))
    members = {"./" + n: d for n, d in files.items() if n != drop}
    members["./SHA256SUMS"] = sums.encode()
    if bad_name:
        members[bad_name] = b"x"
    tar = rig.t / "out.tar"
    make_tar(tar, members)
    out = ("[a0n] python 3.11.14\n" + ("[STOP] canary W1: FAIL \n" if stop else "") +
           f"RESULT {result} products=1 seconds=1.0\n")
    return {"job_row": f"12345|{NAME}|COMPLETED|0:0|300|billing=256,cpu=256,node=1|{qos}|m3246|1000K\n",
            "steps_rows": "12345||1000K|300\n", "job_out": out, "tar": str(tar)}


class RigCase(unittest.TestCase):
    def setUp(self):
        self.rigs = []

    def tearDown(self):
        for r in self.rigs:
            r.cleanup()

    def make(self, scenario=None, **kw):
        r = Rig(scenario, **kw)
        self.rigs.append(r)
        return r

    def submitted(self, r):
        r.sublog.write_text(f"12345 900 {NAME}\n")


class TestLocal(RigCase):
    def test_usage_refusals_make_no_call(self):
        r = self.make()
        for args in ((), ("submit",), ("submit", "relative/OUT", r.m), ("submit", str(r.t / "O"), "abc"),
                     ("fetch", "x1", str(r.t / "O"), r.m), ("submit", str(r.t / "O"), r.m, "--bogus")):
            rc, _ = r.run(*args)
            self.assertEqual(rc, 2, args)
        self.assertEqual(r.calls(), [])

    def test_check_only_passes_with_no_call(self):
        r = self.make()
        rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertIn("check-only", out)
        self.assertIn("30 binding files", out)
        self.assertEqual(r.calls(), [])

    def test_changed_binding_files_refuse(self):
        for rel in (B + "/a0n_job.py", B + "/readset-job.tsv", "nd-unfolding/s5n_pseudo.py",
                    "docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json"):
            r = self.make()
            p = r.clone / rel
            p.write_text(p.read_text() + " ")
            rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
            self.assertEqual(rc, 3, (rel, out))
            self.assertIn("is not", out)
            self.assertEqual(r.calls(), [])

    def test_missing_go_or_ack_refuses_with_no_call(self):
        for var in ("FDB_A0N_DIRECTOR_GO", "FDB_A0N_COV2D_ACK"):
            for val in (None, "", "two words"):
                r = self.make()
                env = r.env()
                env.pop(var) if val is None else env.__setitem__(var, val)
                rc, out = r.run("submit", str(r.t / "OUT"), r.m, env=env)
                self.assertEqual(rc, 3, (var, val, out))
                self.assertEqual(r.calls(), [])

    def test_exempting_our_own_job_refuses(self):
        r = self.make(exempt="777:fdb_a0n")
        rc0, out0 = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
        self.assertEqual(rc0, 3, out0)
        r = self.make(exempt="777:fdb_a0cov")
        rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
        self.assertEqual(rc, 3, out)
        self.assertIn("may not exempt our own job", out)

    def test_wrong_m_dirty_and_cert_refuse(self):
        r = self.make()
        rc, out = r.run("submit", str(r.t / "OUT"), "0" * 40, "--check-only")
        self.assertEqual(rc, 3, out)
        (r.clone / "untracked-file").write_text("x")
        rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
        self.assertEqual(rc, 3, out)
        self.assertIn("dirty", out)
        for hours in (0, "future"):
            r = self.make(cert_hours=hours)
            rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
            self.assertEqual(rc, 4, (hours, out))

    def test_fetch_of_an_unlogged_job_refuses(self):
        r = self.make()
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 3, out)
        self.assertEqual(r.calls(), [])


class TestFenceCheck(unittest.TestCase):
    def test_a_protected_path_in_the_readset_refuses(self):
        cfg = json.loads(subprocess.run(["git", "-C", str(WT), "show", "HEAD:docs/orchestration/state/measurement-paper/"
                                         "5d-community-20261024/fd/rpd-reco/flux4-20261126/production-config.ready.json"],
                                        capture_output=True, text=True, check=True).stdout)
        prot = cfg["cov2d_protected_paths"][0].rstrip("/")
        with tempfile.TemporaryDirectory() as d:
            for path, want in ((prot + "/x.npz", 3), ("/pscratch/sd/j/josephrb/zz-unrelated/x.npz", 0)):
                rs = Path(d) / "rs.tsv"
                rs.write_text("truth\trole\tread_mode\tpath\tsha256\nW1\tproduct\tplain\t%s\t%s\n" % (path, "0" * 64))
                p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "job_fence_check.py"), "--repo", str(WT),
                                    "--readset", str(rs)], capture_output=True, text=True)
                self.assertEqual(p.returncode, want, (path, p.stdout + p.stderr))

    def test_the_committed_job_readset_passes(self):
        p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "job_fence_check.py"), "--repo", str(WT)],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        res = json.loads(p.stdout)
        self.assertEqual((res["hits"], res["rows"], res["protected_paths"], res["read_mode_mismatch"]), (0, 206, 36, []))


class TestSubmit(RigCase):
    def test_happy_path_submits_and_logs(self):
        r = self.make()
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        self.assertEqual(r.sublog.read_text(), f"12345 900 {NAME}\n")
        self.assertEqual((r.t / "OUT" / "jobid.txt").read_text().strip(), "12345")
        calls = r.calls()
        self.assertFalse(any("/global/cfs" in c for c in calls), "a login call touched a CFS path")
        sb = (r.t / "sbatch-copy").read_text()
        self.assertNotRegex(sb, r"__[A-Z_]+__")
        for want in (f"#SBATCH -J {NAME}", "#SBATCH -q debug", "#SBATCH -N 1", "#SBATCH -t 00:15:00",
                     "a0n_coverage.py --deploy", "--require-noatime", f"--ns {ROOT} "):
            self.assertIn(want, sb)
        code = (r.t / "OUT" / "code.txt").read_text().splitlines()
        self.assertIn("cov2d-ack TEST-NO-ACK", code)
        self.assertIn("director-go TEST-NO-GO", code)
        self.assertEqual(json.loads((r.t / "OUT" / "fence-check.json").read_text())["hits"], 0)
        canon = [c for c in calls if "SYMLINK-COMPONENT" in c]
        self.assertEqual(len(canon), 1)
        self.assertIn("/pscratch/sd/j/josephrb/fd-prr-20261108/stage/of_inputs_5d.npz", canon[0])
        self.assertNotIn("/stage/bank/cv.npz", canon[0])
        order = [i for i, c in enumerate(calls) if c.endswith("timeout 120 iris")]
        self.assertLess(max(order), min(i for i, c in enumerate(calls) if "sbatch --parsable" in c))
        sq = [i for i, c in enumerate(calls) if "squeue -h -u josephrb" in c]
        self.assertEqual(len(sq), 2)
        self.assertGreater(sq[1], max(order))

    def test_every_python_in_the_job_script_is_isolated(self):
        tmpl = (HERE / "a0n_coverage.sbatch.template").read_text()
        calls = [l for l in tmpl.splitlines() if re.search(r"(^|[\s;(|&])python3\s", l) and "command -v" not in l]
        self.assertTrue(calls)
        for l in calls:
            self.assertRegex(l, r"(^|[\s;(|&])python3 -I\b", l)

    def test_caffeinate_dying_stops_the_next_ssh_call(self):
        r = self.make({"kill_caf": True})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 3, out)
        self.assertIn("caffeinate", out)
        self.assertEqual(len(r.calls()), 1, r.calls())

    def test_cpu_balance_with_both_recorded_iris_reads(self):
        for text, left in ((IRIS_1124, "630.4"), (IRIS_1205, "86.4")):
            r = self.make({"iris": text})
            rc, out = r.run("submit", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 0, out)
            self.assertIn(f"remaining {left} node-h; this job holds 0.25", (r.t / "OUT" / "cpu-balance.txt").read_text())

    def test_cpu_balance_boundary_and_refusals_make_no_sbatch(self):
        """the director's rule: refuse if held (0.25) > (Allocated - Charged) - 20; 20.3 left fits, 20.2 not"""
        r = self.make({"iris": iris_charged(19979.7)})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        bad = [({"iris": iris_charged(19979.8)}, "no override"),
               ({"iris": IRIS_1205.replace(M3246_1205, "")}, "no single parseable m3246 row"),
               ({"iris": IRIS_1205 + M3246_1205 + "\n"}, "no single parseable m3246 row"),
               ({"iris": IRIS_1205.replace("Charged    Allocated", "Allocated  Charged  ")}, "no single header"),
               ({"iris": "", "iris_rc": 124}, "iris failed")]
        for sc, why in bad:
            r = self.make(sc)
            rc, out = r.run("submit", str(r.t / "OUT"), r.m)
            self.assertIn(rc, (6, 7), (sc, out))
            self.assertIn(why, out, sc)
            self.assertFalse(any("sbatch --parsable" in c for c in r.calls()), sc)

    def test_quota_refusal_makes_no_clone(self):
        r = self.make({"showquota": quota("17.99")})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("no override", out)
        self.assertFalse(any("git clone" in c or "sbatch" in c for c in r.calls()))

    def test_purge_age_margin(self):
        for days, want in ((49, 7), (48, 0)):
            r = self.make({"atime_age_days": days})
            rc, out = r.run("submit", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, want, (days, out))
            if want:
                self.assertIn("STAGE FIRST", out)
                self.assertFalse(any("git clone" in c for c in r.calls()))

    def test_symlinked_or_missing_input_refuses(self):
        for o in ("SYMLINK-COMPONENT /pscratch/sd/j/josephrb/s5p-20260926\n", "MISSING /pscratch/sd/j/josephrb/x\n"):
            r = self.make({"canonical_out": o, "canonical_rc": 1})
            rc, out = r.run("submit", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 7, out)
            self.assertFalse(any("git clone" in c or "sbatch" in c for c in r.calls()))

    def test_busy_queue_and_exemptions(self):
        r = self.make({"squeue": "999|other|RUNNING\n"})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 5, out)
        self.assertEqual(len(r.calls()), 1)
        r = self.make({"squeue": "999|other|RUNNING\n"}, exempt="999:other")
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        r = self.make({"squeue": "", "squeue2": "998|late|PENDING\n"})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 5, out)
        self.assertFalse(any("sbatch --parsable" in c for c in r.calls()))

    def test_unlogged_fdb_a0n_job_is_a_fence_refusal(self):
        r = self.make({"sacct_user": f"777|{NAME}|COMPLETED\n"})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 5, out)

    def test_remote_digest_mismatch_refuses_before_submit(self):
        for f in ("a0n_job.py", "s5p_truths.py", "binding-files.sha256", f"{NAME}.sbatch"):
            r = self.make({"corrupt_sha": f})
            rc, out = r.run("submit", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 7, (f, out))
            self.assertFalse(any("sbatch --parsable" in c for c in r.calls()), f)
            self.assertEqual(r.sublog.read_text() if r.sublog.exists() else "", "")


class TestFetch(RigCase):
    def fetch(self, **kw):
        r = self.make()
        self.submitted(r)
        r.scen.write_text(json.dumps({**json.loads(r.scen.read_text()), **fetch_scenario(r, **kw)}))
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        return r, rc, out

    def test_good_fetch_ok_and_fail_results(self):
        for res in ("ok", "fail"):
            r, rc, out = self.fetch(result=res)
            self.assertEqual(rc, 0, (res, out))
            self.assertIn("RESULT EVIDENCE OK", out)
            self.assertTrue((r.t / "OUT" / "out" / "coverage.jsonl").exists())

    def test_stop_lines_extract_then_refuse_8(self):
        r, rc, out = self.fetch(result="canary-stop", stop=True)
        self.assertEqual(rc, 8, out)
        self.assertIn("[STOP] canary W1: FAIL", out)
        self.assertTrue((r.t / "OUT" / "out" / "coverage.jsonl").exists())
        self.assertIn("[STOP] canary W1", (r.t / "OUT" / "STOP-LINES.txt").read_text())

    def test_fetch_refusals(self):
        for kw, why in (({"qos": "regular"}, "COMPLETED 0:0 debug"), ({"qos": "debug_preempt"}, "COMPLETED 0:0 debug"),
                        ({"drop": "atime.json"}, "the result"), ({"job": "999"}, "the result"),
                        ({"trips": "[x] y\n"}, "the result"), ({"summary_result": "fail"}, "the result"),
                        ({"result": "canary-stop"}, "the result")):
            r, rc, out = self.fetch(**kw)
            self.assertEqual(rc, 7, (kw, out))
            self.assertIn(why, out, kw)

    def test_bad_tar_members_refuse(self):
        for bad in ("./parts/canary-W1.json", "../escape", "./x.npz", "./.hidden"):
            r, rc, out = self.fetch(bad_name=bad)
            self.assertEqual(rc, 7, (bad, out))
            self.assertIn("tar member", out)


class TestPower(RigCase):
    def check(self, **kw):
        r = self.make(**kw)
        rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
        return r, rc, out

    def test_power_rules(self):
        for kw, want in (({}, 0), ({"pmset": on_battery(40)}, 0), ({"pmset": on_battery(39)}, 3),
                         ({"pmset": on_battery(80), "ioreg": lid_closed()}, 3)):
            r, rc, out = self.check(**kw)
            self.assertEqual(rc, want, (kw, out))
            self.assertEqual(r.calls(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
