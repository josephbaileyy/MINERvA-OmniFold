#!/usr/bin/env python3
"""Tests of the fs4 T1 fleet driver (fs4-t1-fleet-20261220; DIR-RULING-T1-FLEET-PKG-1220), derived from
fs4-t0-fleet-20261214/test_t0_fleet.py: the generator, the launcher's gates (every refusal before any connect), its
t1-go gate, a step and the fetch pass check, the login's four modes (deploy, queue, the six-job submit chain and the
fallback pair, each read back with its Dependency and cancelled newest first on any mismatch) and the fetch script with
its charge ledger.

The launcher runs as a copy whose constants block is rewritten to fixtures (a recording ssh stub, a fake ssh-keygen and
pmset, a fixture window.lock, OUTROOT and SNAPROOT in a private temp dir) with REPOROOT the real checkout and M the
deploy commit (make_t1_fleet.DEPLOY_M), so the pins gate passes on M's blobs whatever HEAD holds. On Linux the copy sits
in a git checkout whose HEAD commits fleet-hosts.txt (fleet_test_support), so the real power predicate runs; on Darwin
pmset is faked. The login and fetch scripts run locally under bash with their constants blocks rewritten and fake
sbatch/scontrol/squeue/scancel/sacct (the scontrol fake reads each job's recorded sbatch line back, as Slurm would,
unless a test overrides a field); the deploy is a clone of a small git repo holding the bound files' real bytes at M,
the queue is the real fs4_t1_queue.py's output at M (the test's python must import numpy), and T0's two read/ files are
their committed bytes in T0 FULL's fetch receipt. The login and fetch classes need GNU sha256sum and O_NOATIME: Linux
only (they run on NERSC).
"""
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
# Real inputs (never hand-made forms): T0 FULL's committed submit readback (job 63514793: gpu_regular, NumNodes=8-8,
# Features=gpu&a100), a committed Perlmutter readback that carries both Dependency forms (arrays-a's run fetch), and a
# committed showquota from eav139 (binding3 p3 submit, 291e666c).
REAL_READBACK = HERE.parent / "fs4-t0-fleet-20261214/receipts/full-20261220T040152Z/s.out.txt"
REAL_DEPS = HERE.parent / "arrays-a-run-20261211/fetch-20261211T051000Z/s.out"
REAL_SHOWQUOTA = REPO / "docs/orchestration/state/v2-20261130/eavail139/binding3/receipts/submit-20261212-p3/showquota.txt"
_fts_path = next(str(p / "docs/orchestration/fleet-power/fleet_test_support.py") for p in Path(os.path.abspath(__file__)).parents
                 if (p / "docs/orchestration/fleet-power/fleet_test_support.py").is_file())
_fts_spec = importlib.util.spec_from_file_location("fleet_test_support", _fts_path)
fts = importlib.util.module_from_spec(_fts_spec)
_fts_spec.loader.exec_module(fts)
_mk = importlib.util.spec_from_file_location("make_t1_fleet", HERE / "make_t1_fleet.py")
mk = importlib.util.module_from_spec(_mk)
_mk.loader.exec_module(mk)
CONNECT, LOGIN, FETCH = HERE / "connect_fs4_t1.sh", HERE / "login_t1.sh", HERE / "fetch_t1.sh"
PUTBACK, PACK = HERE / "putback_t1.sh", HERE / "putback_pack.py"
#: a fetch GO's ids: the set's SUBMITTED JobId= values in chain order (main 6, fallback 2; infra-247 2026-12-20)
FETCH_IDS = {"main": "4241,4242,4243,4244,4245,4246", "fallback": "4250,4251", "pilot": "4260", "rowlogs": "4243", "rest": "4263,4264,4265,4266",
             "readout": "4270"}
#: and its <since>: the submit receipt's utc.txt start; every given id's sacct Submit must lie in [since, since + 1800 s]
FETCH_SINCE = "2026-12-20T10:00:00Z"
SUBMIT_AT = "2026-12-20T10:00:05"
LINUX = sys.platform.startswith("linux")
NBOUND = len(mk.BOUND)
#: t1-go.txt's fixed lines (connect_fs4_t1.sh GRE; LR's ruling 1, 2026-12-20)
TL_LINE = "run_tl=00:45:00"
CEIL_LINE = "ceiling=40 (T1 erratum 8, section 5)"
GATE_LINE = "gate=T1-ERRATUM-8"
FAMS = {"deploy": "DEPLOY", "queue": "QUEUE", "submit": "SUBMIT", "submit-fallback": "SUBMITFB",
        "fetch main": "FETCHMAIN", "fetch fallback": "FETCHFB", "pilot": "PILOT", "pilot-clean": "PILOTCLEAN", "putback": "PUTBACK",
        "fetch pilot": "FETCHPILOT", "fetch rowlogs": "FETCHROWLOGS",
        "aside": "ASIDE", "submit-rest": "SUBMITREST", "fetch rest": "FETCHREST",
        "aside-readout": "ASIDEREAD", "submit-readout": "SUBMITREAD", "fetch readout": "FETCHREAD"}
MAIN_JOBS = ["fs4t1_prep", "fs4t1_run_0", "fs4t1_run_1", "fs4t1_run_2", "fs4t1_run_3", "fs4t1_readout_main"]
FB_JOBS = ["fs4t1_run_fallback", "fs4t1_readout_fallback"]
REST_JOBS = MAIN_JOBS[2:]
#: the first chain at NERSC (2026-12-24): prep and run_0 done, run_1 failed
CHAIN1 = ("63796798", "63796799", "63796800")
#: and the second submit: run_1 to run_3 done, the readout failed
CHAIN2 = CHAIN1 + ("63818823", "63818824", "63818825", "63818826")
OLDREAD = CHAIN2[-1]
ONE_THREAD = {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
TIES = "sigma: equal (153 values)\nT0 closures: equal (36 values)\n"
JOBN = {"submit": MAIN_JOBS, "submit-rest": REST_JOBS, "submit-readout": ["fs4t1_readout_main"], "submit-fallback": FB_JOBS, "pilot": ["fs4t1_pilot"]}
TS = "20261220T120000Z"
STEP = "21.5"
#: a small stand-in for the at-risk copy: the receipt's columns and count, one line of bytes per file. The real files are
#: on the fleet's disk and at NERSC only
AT_RISK = {f"{'s5e-20260925/runs' if i < 100 else 'fd-stab-a1r-20261104/runs'}/r{i % 7}/f{i:03d}.npz": b"file %d\n" % i for i in range(121)}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(d, *a, check=True):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@invalid", "-C", str(d), *a], check=check,
                          capture_output=True, text=True, env=fts.GIT_ENV)


def rewrite_block(src, values):
    b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
    blk = src[b0:b1]
    for k, v in values.items():
        blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
        assert n == 1, k
    return src[:b0] + blk + src[b1:]


def login_value(key, text=None):
    return re.search(rf"^{key}=(\S+)", text or LOGIN.read_text(), re.M).group(1)


def utc(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def block(token, lb=None, families="-", lines=7):
    lb = lb or utc(datetime.now(timezone.utc) + timedelta(minutes=50)) + "Z"
    rows = [f"token={token}", "lane=power-predicate", "issued_utc=2026-12-20T12:00:00Z", f"launch_by_utc={lb}",
            "reserve=cpu=0.5 gpu=0 pscratch=0 cfs=0", "fence=" + "a" * 64, f"families={families}"]
    return "\n".join(rows[:lines]) + "\n"


def token(mode):
    return f"ACK-COV2D-FS4T1{FAMS[mode]}-{TS}"


def copy_tsv():
    rows = ["\t".join(["set", "sha256", "bytes", "mtime", "atime", "path"])]
    rows += ["\t".join(["sigma" if i < 100 else "stability", sha(b), str(len(b)), "1", "2", rel]) for i, (rel, b) in enumerate(AT_RISK.items())]
    return ("\n".join(rows) + "\n").encode()


def write_at_risk(base):
    for rel, b in AT_RISK.items():
        (base / rel).parent.mkdir(parents=True, exist_ok=True)
        (base / rel).write_bytes(b)


class Generator(unittest.TestCase):
    def test_check_is_ok_at_head(self):
        r = subprocess.run([sys.executable, "-B", str(HERE / "make_t1_fleet.py"), "--check"], capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"OK ({NBOUND} bound files)", r.stdout)
        self.assertEqual(NBOUND, 65)

    def test_the_login_binds_every_bound_file_at_deploy_m(self):
        self.assertEqual(git(REPO, "cat-file", "-t", mk.DEPLOY_M).stdout.strip(), "commit")
        self.assertEqual(git(REPO, "merge-base", "--is-ancestor", mk.DEPLOY_M, "HEAD", check=False).returncode, 0)
        rows = re.search(r"<<'SUMS'\n(.*?)^SUMS$", LOGIN.read_text(), re.S | re.M).group(1).splitlines()
        self.assertEqual([r.split("  ", 1)[1] for r in rows], mk.BOUND)
        for r in rows:
            want, rel = r.split("  ", 1)
            blob = subprocess.run(["git", "-C", str(REPO), "show", f"{mk.DEPLOY_M}:{rel}"], check=True,
                                  capture_output=True).stdout
            self.assertEqual(want, sha(blob), rel)

    def test_the_generator_reads_m_not_head(self):
        """at bd0864d35 (T1 erratum 4) sbatch_fs4_t1.sh differs from M and HEAD: a generator pointed there must pin
        that commit's bytes, so a generator reading HEAD (or the working tree) fails here"""
        rel, old = "nd-unfolding/sbatch_fs4_t1.sh", git(REPO, "rev-parse", "bd0864d35^{commit}").stdout.strip()
        then = subprocess.run(["git", "-C", str(REPO), "show", f"{old}:{rel}"], check=True, capture_output=True).stdout
        now = subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{rel}"], check=True, capture_output=True).stdout
        self.assertNotEqual(then, now)
        s = importlib.util.spec_from_file_location("mk_old", HERE / "make_t1_fleet.py")
        m = importlib.util.module_from_spec(s)
        s.loader.exec_module(m)
        m.DEPLOY_M = old
        self.assertEqual(m.m_blob(rel), then)

    def test_the_t0_pins_are_the_committed_receipts_read_files(self):
        """LR's ruling 1 names T0's two read/ sha256; they are the bytes in T0 FULL's committed fetch receipt"""
        t0m, t0r = mk.t0_pins()
        self.assertEqual(login_value("T0M_SHA"), t0m)
        self.assertEqual(login_value("T0R_SHA"), t0r)
        self.assertEqual((t0m, t0r), ("7ae20ea015d23ca11eb08ba1b8f642c6caa17549059f5204d032b361513bdb26",
                                      "51fddc1adf1410a441b5e2bd447c1bcd3abe640bbe297ec3a75b95b7a142ef9a"))
        self.assertEqual(login_value("T0OUT"), "/pscratch/sd/j/josephrb/fs4-20261210b")

    def test_the_connect_pins_the_login_and_fetch(self):
        c = CONNECT.read_text()
        self.assertIn(f"SL_SHA={sha(LOGIN.read_bytes())}\n", c)
        self.assertIn(f"SF_SHA={sha(FETCH.read_bytes())}\n", c)

    def test_the_launcher_is_rendered(self):
        c = CONNECT.read_text()
        self.assertEqual(mk.render_power.apply(c), c)
        self.assertIn(mk.render_power.BEGIN_PREFIX, c)
        self.assertIn("\numask 077\n", c)

    def test_no_cluster_path_literal_in_the_connect(self):
        """cov2d (fence r0.1): one ssh call, one step call, no /global or /pscratch literal in the connect"""
        c = CONNECT.read_text()
        self.assertNotIn("/pscratch", c)
        self.assertNotIn("/global", c)
        self.assertEqual(len(re.findall(r'^step "\$X"', c, re.M)), 1)
        self.assertEqual(len(re.findall(r'"\$SSH" -F /dev/null', c)), 1)

    def test_drift_is_refused(self):
        for f, edit in ((LOGIN, lambda t: t.replace("QN=60 ", "QN=59 ")),
                        (LOGIN, lambda t: re.sub(r"^[0-9a-f]{64}(  nd-unfolding/sbatch_fs4_t1.sh)$", "0" * 64 + r"\1", t, flags=re.M)),
                        (LOGIN, lambda t: re.sub(r"^T0M_SHA=.*$", "T0M_SHA=" + "0" * 64, t, flags=re.M)),
                        (CONNECT, lambda t: re.sub(r"^SL_SHA=.*$", "SL_SHA=" + "0" * 64, t, flags=re.M)),
                        (CONNECT, lambda t: re.sub(r"^SB_SHA=.*$", "SB_SHA=" + "0" * 64, t, flags=re.M)),
                        (PUTBACK, lambda t: re.sub(r"^LIST_SHA=.*$", "LIST_SHA=" + "0" * 64, t, flags=re.M)),
                        (CONNECT, lambda t: mk.render_power.unrender(t))):
            with self.subTest(f=f.name):
                orig = f.read_bytes()
                tmp = Path(fts.mkdtemp("t1g-"))
                try:
                    shutil.copytree(HERE, tmp / "pkg", ignore=shutil.ignore_patterns("__pycache__", "receipts"))
                    p = tmp / "pkg" / f.name
                    p.write_text(edit(orig.decode()))
                    self.assertNotEqual(p.read_bytes(), orig)
                    s = importlib.util.spec_from_file_location("mk_copy", HERE / "make_t1_fleet.py")
                    m = importlib.util.module_from_spec(s)
                    s.loader.exec_module(m)
                    m.LOGIN, m.FETCH, m.CONNECT, m.PUTBACK = (tmp / "pkg" / n for n in ("login_t1.sh", "fetch_t1.sh", "connect_fs4_t1.sh",
                                                                                        "putback_t1.sh"))
                    out = io.StringIO()
                    import contextlib
                    with contextlib.redirect_stdout(out):
                        rc = m.main(["--check"])
                    self.assertEqual(rc, 1, out.getvalue())
                    self.assertIn("DRIFT", out.getvalue())
                finally:
                    shutil.rmtree(tmp)


class Bound(unittest.TestCase):
    def test_the_bound_list_covers_the_t1_import_closure(self):
        """the closure at DEPLOY_M (the blobs the package runs; never HEAD, which a later main commit may move)"""
        import ast
        ls = git(REPO, "ls-tree", "--name-only", f"{mk.DEPLOY_M}:nd-unfolding").stdout.split()
        local = {n[:-3] for n in ls if n.endswith(".py")}
        seen, todo = set(), ["fs4_t1_entry", "fs4_t1_members", "fs4_t1_queue", "fs4t1_manifest", "fs4t1_readout",
                             "estimator_stability_probe", "fs4_t1_pilot", "fs4t1_tie_check"]
        while todo:
            m = todo.pop()
            if m in seen or m not in local:
                continue
            seen.add(m)
            for n in ast.walk(ast.parse(mk.m_blob(f"nd-unfolding/{m}.py").decode())):
                if isinstance(n, ast.Import):
                    todo += [a.name.split(".")[0] for a in n.names]
                elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                    todo.append(n.module.split(".")[0])
        missing = sorted(f"nd-unfolding/{m}.py" for m in seen if f"nd-unfolding/{m}.py" not in mk.BOUND)
        self.assertEqual(missing, [])

    def test_the_core_comes_first_and_the_t0_parent_is_b5db39b9(self):
        """DIR-RULING-T1-PATH-1220: the T1 path binds main's bytes on sbatch_fs4_t0.sh (sha256 b5db39b9); the queue's
        committed sums are erratum 8's, 950c6aab with 60 rows"""
        self.assertEqual(mk.BOUND[:13], mk.CORE)
        self.assertTrue(sha(mk.m_blob("nd-unfolding/sbatch_fs4_t0.sh")).startswith("b5db39b9"))
        q = mk.m_blob("nd-unfolding/fs4_t1_queue.sha256")
        self.assertTrue(sha(q).startswith("950c6aab"))
        self.assertEqual(len(q.splitlines()), int(login_value("QN")))

    def test_the_job_at_m_is_erratum_7s_and_takes_the_logins_shapes(self):
        """infra-247's read F2: the bound job's own readback (each mode's QOS_WANT, TL_WANT, QOS_GPU) must be what the
        login submits and reads back (RUN_* for run, DBG_* for prep and the readouts), and the job must be the bytes the
        GO expects (make_t1_fleet.JOB_SHA256). A run job takes its TimeLimit as its eighth argument. The job at 84e664d7 refused every run job
        (debug, 00:30:00 for all modes)"""
        job = mk.m_blob("nd-unfolding/sbatch_fs4_t1.sh").decode()
        self.assertEqual(sha(job.encode()), mk.JOB_SHA256)
        m = re.search(r'^P=\$\{T0_LANES-8\}; if \[ "\$MODE" = run \]; then QOS_WANT=(\w+); TL_WANT="\$\{8:-([0-9:]+)\}"; QOS_GPU=(\w+); '
                      r'else QOS_WANT=(\w+); TL_WANT=([0-9:]+); QOS_GPU=(\w+); fi$', job, re.M)
        self.assertIsNotNone(m, "the job has no per-mode QOS/TimeLimit line")
        # the login's two shape lines are `RUN_Q=…; RUN_QRE=…` and the DBG_ twin: each key once, at a line's start
        # or after "; "
        text = LOGIN.read_text()
        lv = {}
        for k in ("RUN_Q", "RUN_QRE", "DBG_Q", "DBG_TL", "DBG_QRE"):
            found = re.findall(rf"(?:^|; ){k}=([^;\s]+)", text, re.M)
            self.assertEqual(len(found), 1, f"{k} is set {len(found)} times in login_t1.sh")
            lv[k] = found[0]
        self.assertEqual(m.groups(), (lv["RUN_Q"], "00:45:00", lv["RUN_QRE"], lv["DBG_Q"], lv["DBG_TL"], lv["DBG_QRE"]))
        self.assertIn('[ "$TL_WANT" = 00:45:00 ] || [ "$TL_WANT" = 01:00:00 ] ||', job)
        self.assertIn('[ "$RUN_TL" = 00:45:00 ] || stop 2', text)
        pilot = mk.m_blob("nd-unfolding/sbatch_fs4_t1_pilot.sh").decode()
        self.assertIn('[ "$TL" = 01:15:00 ] || fail', pilot)
        self.assertIn("\nPILOT_TL=01:15:00\n", text)
        self.assertRegex(login_value("PILOT"), r"^/[A-Za-z0-9._/-]+/fs4-t1-pilot-[0-9]{8}$")
        self.assertIn(f"\nCLEAN={login_value('PILOT')}/products   #", text)
        self.assertIn(f"--root {login_value('OUT')} ", pilot, "the pilot makes the queue at the rerun's root")

    def test_the_code_whose_digest_is_in_every_product_is_unchanged_since_the_run_jobs(self):
        """the readout compares these four digests in every product with its own deploy's files (review, 2026-12-24). The rows
        were computed at 391e1176 (prep, run_0) and 94ef0dae (run_1 to run_3)"""
        for name in ("fb_pilot_probe", "fb_pilot_edges", "fb_pilot_gates", "fb_pilot_s"):
            rel = f"nd-unfolding/{name}.py"
            blobs = [git(REPO, "rev-parse", f"{c}:{rel}").stdout.strip() for c in ("391e1176", "94ef0dae4b5285a338bd5d1ac5f5b198d41e639d", mk.DEPLOY_M)]
            with self.subTest(name=name):
                self.assertEqual((len(set(blobs)), len(blobs[0]), rel in mk.BOUND), (1, 40, True), blobs)

    def test_every_record_is_a_file_at_m(self):
        for rel in mk.RECORDS:
            with self.subTest(rel=rel):
                self.assertEqual(git(REPO, "cat-file", "-t", f"{mk.DEPLOY_M}:{rel}").stdout.strip(), "blob")


class Launcher(unittest.TestCase):
    """the launcher copy, every refusal before contact (the ssh stub must never run), check-only, a step, a fetch"""

    def setUp(self):
        d = self.d = Path(fts.mkdtemp("t1c-")).resolve()
        fts.fleet_checkout(d)
        if not (d / ".git").exists():
            git(d, "init", "-q")
            git(d, "commit", "-q", "--allow-empty", "-m", "base")
        (d / "bin").mkdir()
        (d / "priv").mkdir(mode=0o700)
        (d / "cert").mkdir(mode=0o700)
        self.cert = d / "cert/k-cert.pub"
        self.cert.write_text("not a cert: the fake ssh-keygen never reads it\n")
        os.chmod(self.cert, 0)
        self.pkg = d / "pkg"
        self.pkg.mkdir()
        shutil.copy(LOGIN, self.pkg / "login_t1.sh")
        shutil.copy(FETCH, self.pkg / "fetch_t1.sh")
        shutil.copy(PUTBACK, self.pkg / "putback_t1.sh")
        shutil.copy(PACK, self.pkg / "putback_pack.py")
        self.home, self.repo = d / "home", d / "repo"   # the at-risk copy at home and its receipt: stand-ins
        write_at_risk(self.home)
        (self.repo / mk.ATRISK).parent.mkdir(parents=True)
        (self.repo / mk.ATRISK).write_bytes(copy_tsv())
        self.c = self.pkg / "c.sh"
        self.c.write_text(rewrite_block(CONNECT.read_text(), dict(
            SSH=f"{d}/bin/ssh", PMSET=f"{d}/bin/pmset", LOCK=f"{d}/window.lock", CERT=str(self.cert), KEY=f"{d}/cert/k",
            OUTROOT=f"{d}/out", CAFF="/usr/bin/env", SNAPROOT=f"{d}/priv/snap", REPOROOT=str(REPO), ATHOME=str(self.home))))
        self.pb = self.pkg / "pb.sh"   # the same launcher; only putback reads the receipt from REPOROOT
        self.pb.write_text(rewrite_block(self.c.read_text(), dict(REPOROOT=str(self.repo))))
        self.stub("ssh", 'printf "%s\\n" "$@" > "$D/ssh-argv"; cat > "$D/ssh-stdin"\n'
                         '[ -f "$D/ssh-out" ] && cat "$D/ssh-out"; [ -f "$D/ssh-err" ] && cat "$D/ssh-err" >&2\n'
                         'exit $(cat "$D/ssh-rc" 2>/dev/null || echo 0)')
        self.stub("pmset", "echo \"Now drawing from 'AC Power'\"")
        self.keygen(hours=6)
        self.lock(token("deploy"))
        # M is the deploy commit, as at a real launch: the pins gate resolves every bound file from M's blobs in
        # REPOROOT, so the test keeps testing what the package runs even after main moves a bound file.
        self.m = mk.DEPLOY_M

    def tearDown(self):
        for r, ds, _ in os.walk(self.d):
            for x in ds:
                os.chmod(os.path.join(r, x), 0o755)
        shutil.rmtree(self.d)

    def stub(self, name, body):
        p = self.d / "bin" / name
        p.write_text(f"#!/bin/bash\nD={self.d}\n{body}\n")
        p.chmod(0o755)

    def keygen(self, hours=None, body=None):
        if body is None:
            end = utc(datetime.now(timezone.utc) + timedelta(hours=hours))
            body = (f'printf "%s\\n" "$@" > "$D/keygen-argv"\n'
                    f'printf "Type: ssh-ed25519-cert-v01@openssh.com user certificate\\n        Valid: from 2026-12-14T00:00:00 to {end}\\n"')
        self.stub("ssh-keygen", body)

    def lock(self, *blocks_or_token, families=None, **kw):
        texts = []
        for b in blocks_or_token:
            if b.startswith("token="):
                texts.append(b)
            else:
                mode = next(m for m in FAMS if token(m) == b)
                fam = families if families is not None else ",".join(JOBN.get(mode, ["-"]))
                texts.append(block(b, families=fam, **kw))
        (self.d / "window.lock").write_text("\n".join(texts))

    def run_c(self, *args, sha_of=None):
        c = self.pb if "putback" in args else self.c
        g = sha(c.read_bytes()) if sha_of is None else sha_of
        env = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin")
        env.pop("FLEET_HOSTS_REPO", None)
        r = subprocess.run(["bash", str(c), g, *args], capture_output=True, text=True, env=env, timeout=300)
        return r.returncode, r.stdout + r.stderr

    def contacted(self):
        return (self.d / "ssh-argv").exists()

    def refuses(self, rc_want, args, text):
        rc, out = self.run_c(*args)
        self.assertEqual(rc, rc_want, out)
        self.assertIn(text, out)
        self.assertFalse(self.contacted(), "the ssh stub ran on a refusal")
        return out

    def mode_args(self, mode, check=True):
        a = ["fetch", mode.split()[1], FETCH_IDS[mode.split()[1]], FETCH_SINCE] if mode.startswith("fetch") else [mode, self.m]
        return [token(mode), *a] + (["--check-only"] if check else [])

    # --- usage, token family, self sha
    def test_usage_refusals(self):
        t = token("deploy")
        for args in ([t], [t, "deploy"], [t, "deploy", self.m, "--check"], [t, "deploy", self.m, "--check-only", "x"],
                     [t, "smoke", self.m], [t, "full", self.m], [t, "deploy", self.m[:39]], [t, "deploy", self.m.upper()],
                     [token("submit"), "submit", self.m, STEP], [token("fetch main"), "fetch", "main"],
                     [token("fetch main"), "fetch", "smoke", "1"], [token("fetch main"), "fetch", "full", "1"],
                     [token("fetch main"), "fetch", "main", "0123"], [token("fetch main"), "fetch", "main", "12x"],
                     [token("fetch main"), "fetch", "main", FETCH_IDS["main"]],
                     [token("fetch main"), "fetch", "main", FETCH_IDS["main"], "2026-12-20 10:00:00"],
                     [token("fetch main"), "fetch", "main", FETCH_IDS["main"], "2026-12-20T10:00:00"],
                     [token("fetch main"), "fetch", "main", FETCH_IDS["main"], "x"],
                     [token("fetch main"), "fetch", "main", FETCH_IDS["main"], FETCH_SINCE, "--check"],
                     [token("fetch main"), "fetch", "main", "4246", FETCH_SINCE],
                     [token("fetch main"), "fetch", "main", "4241,4242", FETCH_SINCE],
                     [token("fetch main"), "fetch", "main", "4241,4243,4242,4244,4245,4246", FETCH_SINCE],
                     [token("fetch main"), "fetch", "main", "4241,4241,4243,4244,4245,4246", FETCH_SINCE],
                     [token("fetch main"), "fetch", "main", "4241,,4243,4244,4245,4246", FETCH_SINCE],
                     [token("fetch main"), "fetch", "main", "4241 4242 4243 4244 4245 4246", FETCH_SINCE],
                     [token("fetch fallback"), "fetch", "fallback", FETCH_IDS["main"], FETCH_SINCE],
                     [token("fetch fallback"), "fetch", "fallback", "4251,4250", FETCH_SINCE]):
            with self.subTest(args=args):
                rc, out = self.run_c(*args)
                self.assertEqual(rc, 2, out)
                self.assertIn("REFUSED", out)
                self.assertFalse(self.contacted())

    def test_the_fetch_ids_must_be_job_ids(self):
        # Each list has the main set's six ids in increasing order and bash's -gt accepts every one of them,
        # so only the job-id pattern can refuse it (a blank would also split the unquoted remote bash -s words).
        for ids in ("04241,4242,4243,4244,4245,4246", "+4241,4242,4243,4244,4245,4246",
                    "4241,4242,4243,4244,4245,1000000000000", "4241,4242,4243,4244,4245, 4246"):
            with self.subTest(ids=ids):
                self.refuses(2, [token("fetch main"), "fetch", "main", ids, FETCH_SINCE], "not a comma list of job ids")

    def test_each_mode_accepts_only_its_own_token_family(self):
        for mode in FAMS:
            for other in FAMS:
                if other == mode:
                    continue
                with self.subTest(mode=mode, token_of=other):
                    a = self.mode_args(mode)
                    a[0] = token(other)
                    self.refuses(2, a, f"not a cov2d ACK-COV2D-FS4T1{FAMS[mode]}- token")
        for bad in (f"ACK-COV2D-FS4T1DEPLOY-{TS}x", "ACK-COV2D-FS4T1DEPLOY-20261220T1200Z", f"ACK-COV2D-FS4T0DEPLOY-{TS}",
                    f"PENDING-ACK-COV2D-FS4T1DEPLOY-{TS}", f"ACK-COV2D-FS4T1SUBMITFBX-{TS}"):
            with self.subTest(token=bad):
                self.refuses(2, [bad, "deploy", self.m, "--check-only"], "not a cov2d")

    def test_the_go_sha_must_be_this_file(self):
        rc, out = self.run_c(*self.mode_args("deploy"), sha_of="0" * 64)
        self.assertEqual(rc, 3, out)
        self.assertIn("not the GO's", out)
        self.assertFalse(self.contacted())

    # --- check-only passes in every mode, and contacts nothing
    def test_check_only_passes_in_every_mode(self):
        for mode in FAMS:
            with self.subTest(mode=mode):
                self.reset_go()
                if mode in ("submit", "submit-rest", "submit-readout", "submit-fallback"):
                    self.write_t1_go(fallback=mode == "submit-fallback")
                self.lock(token(mode))
                rc, out = self.run_c(*self.mode_args(mode))
                self.assertEqual(rc, 0, out)
                self.assertIn(f"gates passed: launcher {sha((self.pb if mode == 'putback' else self.c).read_bytes())}, mode {mode}", out)
                self.assertIn("check-only: no connect made", out)
                self.assertFalse(self.contacted())
                if not mode.startswith("fetch") and mode != "putback":
                    self.assertIn(f"pins: the {NBOUND} bound files are their blobs at M", out)
                if mode.startswith("submit"):
                    self.assertIn(f", step_left {STEP}, run_tl 00:45:00\n", out)

    # --- the snapshot
    def test_a_changed_login_is_refused_at_the_snapshot(self):
        p = self.pkg / "login_t1.sh"
        p.write_text(p.read_text() + "# changed\n")
        self.refuses(3, self.mode_args("deploy"), "not the pinned")

    def test_a_changed_fetch_is_refused_at_the_snapshot(self):
        self.lock(token("fetch main"))
        p = self.pkg / "fetch_t1.sh"
        p.write_text(p.read_text() + "# changed\n")
        self.refuses(3, self.mode_args("fetch main"), "not the pinned")

    # --- power
    def test_power_refused(self):
        fts.refuse_power(self.d, lambda: self.stub("pmset", "echo \"Now drawing from 'Battery Power'\"; echo ' -InternalBattery-0 (id=1)	12%; discharging;'"))
        rc, out = self.run_c(*self.mode_args("deploy"))
        self.assertEqual(rc, 3, out)
        self.assertIn("REFUSED", out)
        self.assertFalse(self.contacted())

    # --- the cov2d window
    def test_window_refusals(self):
        t = token("submit")
        allj = ",".join(MAIN_JOBS)
        cases = [
            ("no lock", None, "no window.lock"),
            ("another token", block(token("deploy")), "not exactly one block"),
            ("pending", block("PENDING-" + t + "-123", families=allj), "not exactly one block"),
            ("token not first", "lane=x\n" + block(t, families=allj), "not exactly one block"),
            ("twice", block(t, families=allj) + "\n" + block(t, families=allj), "not exactly one block"),
            ("6 lines (rev 11/12)", block(t, lines=6), "not the 7-line rev-13 form"),
            ("8 lines", block(t, families=allj) + "extra=1\n", "not the 7-line rev-13 form"),
            ("families with a space", block(t, families="fs4t1_prep, fs4t1_run_0"), "not the 7-line rev-13 form"),
            ("launch_by passed", block(t, lb=utc(datetime.now(timezone.utc) - timedelta(seconds=5)) + "Z",
                                       families=allj), "is not ahead of"),
            ("launch_by no Z", block(t, lb=utc(datetime.now(timezone.utc) + timedelta(minutes=5)),
                                     families=allj), "not the 7-line rev-13 form"),
            ("families lack run_3", block(t, families=allj.replace("fs4t1_run_3,", "")), "do not name fs4t1_run_3"),
            ("families lack the readout", block(t, families=allj.replace(",fs4t1_readout_main", "")),
             "do not name fs4t1_readout_main"),
            ("families the fallback pair only", block(t, families=",".join(FB_JOBS)), "do not name fs4t1_prep"),
            ("families a prefix", block(t, families=allj.replace("fs4t1_prep", "fs4t1_prepx")), "do not name fs4t1_prep"),
            ("families '-'", block(t, families="-"), "do not name fs4t1_prep"),
        ]
        self.write_t1_go()
        for name, text, want in cases:
            with self.subTest(case=name):
                lp = self.d / "window.lock"
                if text is None:
                    lp.unlink(missing_ok=True)
                else:
                    lp.write_text(text)
                self.refuses(3, self.mode_args("submit"), want)

    def test_the_fallback_window_names_both_fallback_jobs(self):
        self.write_t1_go(fallback=True)
        for fam, want in (("fs4t1_run_fallback", "do not name fs4t1_readout_fallback"),
                          ("fs4t1_readout_fallback", "do not name fs4t1_run_fallback"),
                          (",".join(MAIN_JOBS), "do not name fs4t1_run_fallback")):
            with self.subTest(families=fam):
                self.lock(token("submit-fallback"), families=fam)
                self.refuses(3, self.mode_args("submit-fallback"), want)
        self.lock(token("submit-fallback"), families="enspilot," + ",".join(FB_JOBS))
        rc, out = self.run_c(*self.mode_args("submit-fallback"))
        self.assertEqual(rc, 0, out)

    def test_a_mode_that_submits_nothing_needs_families_dash(self):
        for mode in ("deploy", "queue", "fetch main", "fetch fallback"):
            with self.subTest(mode=mode):
                self.lock(token(mode), families="fs4t1_prep")
                self.refuses(3, self.mode_args(mode), "families must be '-'")

    def test_the_held_block_is_found_among_others(self):
        t = token("submit")
        (self.d / "window.lock").write_text(block(token("deploy")) + "\n" + block("PENDING-" + t + "-1", families="x")
                                            + "\n" + block(t, families="enspilot," + ",".join(MAIN_JOBS)))
        self.write_t1_go()
        rc, out = self.run_c(*self.mode_args("submit"))
        self.assertEqual(rc, 0, out)

    def test_a_linked_lock_is_refused(self):
        real = self.d / "real.lock"
        (self.d / "window.lock").rename(real)
        (self.d / "window.lock").symlink_to(real)
        self.refuses(3, self.mode_args("deploy"), "no window.lock")

    # --- the cert (the ENS launchers' one form)
    def test_cert_refusals(self):
        for name, body in (("short", None), ("keygen fails", "exit 1"), ("two Valid lines",
                           'printf "        Valid: from 2026-12-14T00:00:00 to 2030-01-01T00:00:00\\n        Valid: from 2026-12-14T00:00:00 to 2030-01-01T00:00:00\\n"'),
                           ("no Valid", 'echo "Type: x"'), ("forever", 'printf "        Valid: forever\\n"'),
                           ("a good line, then keygen fails",
                            'printf "        Valid: from 2026-12-14T00:00:00 to 2030-01-01T00:00:00\\n"; exit 1'),
                           ("a from of another shape", 'printf "        Valid: from yesterday to 2030-01-01T00:00:00\\n"')):
            with self.subTest(case=name):
                if body is None:
                    self.keygen(hours=0.5)
                else:
                    self.keygen(body=body)
                self.refuses(4, self.mode_args("deploy"), "the NERSC cert has")

    def test_the_step_rechecks_the_cert(self):
        """the gate's read passes (6 h); the step's own read (WALL + 300 = 2100 s needed) sees 1000 s: no contact, rc 4"""
        now = datetime.now(timezone.utc)
        first, later = utc(now + timedelta(hours=6)), utc(now + timedelta(seconds=1000))
        self.keygen(body=f'n=$(cat "$D/kg-n" 2>/dev/null || echo 0); echo $((n + 1)) > "$D/kg-n"\n'
                         f'[ "$n" = 0 ] && end={first} || end={later}\n'
                         'printf "        Valid: from 2026-12-14T00:00:00 to %s\\n" "$end"')
        rc, out = self.run_c(*self.mode_args("deploy", check=False))
        self.assertEqual(rc, 4, out)
        self.assertIn("STOP before step s: cert", out)
        self.assertFalse(self.contacted())
        self.assertEqual((self.d / "kg-n").read_text().strip(), "2")
        o = next((self.d / "out").iterdir())
        self.assertEqual((o / "s-rc.txt").read_text().strip(), "4")

    def test_the_cert_is_read_only_by_ssh_keygen_and_its_path_is_never_printed(self):
        """the driver itself never opens the cert (mode 000 here, and the run passes); only ssh-keygen -L -f gets it"""
        self.assertEqual(stat.S_IMODE(self.cert.stat().st_mode), 0)
        rc, out = self.run_c(*self.mode_args("deploy", check=False))
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.d / "keygen-argv").read_text().split(), ["-L", "-f", str(self.cert)])
        self.assertNotIn(str(self.cert), out)
        outdir = next((self.d / "out").iterdir())
        for p in outdir.rglob("*"):
            if p.is_file():
                self.assertNotIn(str(self.cert).encode(), p.read_bytes(), p.name)
        argv = (self.d / "ssh-argv").read_text().splitlines()
        self.assertIn(f"CertificateFile={self.cert}", argv)

    # --- blinding, pins
    def test_a_tape_path_in_the_snapshot_is_refused(self):
        self.set_login((self.pkg / "login_t1.sh").read_text() + "# /pscratch/x/.tape/y\n")
        self.refuses(6, self.mode_args("deploy"), "blinding")

    def test_pins_refusals(self):
        self.refuses(7, [token("deploy"), "deploy", "0" * 40, "--check-only"], "is not an object")
        tree = git(REPO, "rev-parse", "HEAD^{tree}").stdout.strip()
        self.refuses(7, [token("deploy"), "deploy", tree, "--check-only"], "is a tree, not a commit")
        t = (self.pkg / "login_t1.sh").read_text()
        row = next(r for r in t.splitlines() if r.endswith("  nd-unfolding/sbatch_fs4_t1.sh"))
        self.set_login(t.replace(row, "0" * 64 + "  nd-unfolding/sbatch_fs4_t1.sh"))
        self.refuses(7, self.mode_args("deploy"), "nd-unfolding/sbatch_fs4_t1.sh at M is")
        self.set_login(t.replace(row, row + "x"))
        self.refuses(7, self.mode_args("deploy"), "is not a file at M")
        self.set_login(t.replace(row, row.split("  ")[0]))
        self.refuses(7, self.mode_args("deploy"), "malformed bound row")

    def set_login(self, text):
        (self.pkg / "login_t1.sh").write_text(text)
        c = self.c.read_text()
        self.c.write_text(re.sub(r"^SL_SHA=.*$", f"SL_SHA={sha(text.encode())}", c, flags=re.M))

    # --- t1-go
    RR, RP = "docs/orchestration/rcpt/fetch-main", "docs/orchestration/rcpt/fetch-pilot"

    def go_text(self, m=None, step=STEP, t0out=None, t0m=None, t0r=None, fallback=False, rr=None, gid="DIR-GO-T1-FB-1",
                tl=TL_LINE, ceil=CEIL_LINE, rp=None):
        lines = [f"M={m or self.m}", f"step_left={step}", tl, ceil, f"t0out={t0out or login_value('T0OUT')}",
                 f"t0_manifest_sha256={t0m or login_value('T0M_SHA')}", f"t0_readout_sha256={t0r or login_value('T0R_SHA')}",
                 GATE_LINE, f"pilot_receipt={rp or self.RP}"]
        if fallback:
            lines += [f"main_receipt={rr or self.RR}", f"fallback_go={gid}"]
        return "\n".join(lines) + "\n"

    def main_receipt(self, readout="0", done=("log-prep", "log-run-0", "log-run-1", "log-run-2", "log-run-3"), extra=(),
                     pass_check=None):
        r = self.d / self.RR
        (r / "root/log-readout-main").mkdir(parents=True, exist_ok=True)
        (r / "pass-check.txt").write_text(pass_check or "pass-check: ssh_rc=0 tar_rc_lines=1 tar_rc0=1 fetch_said=40 tar_members=40\n")
        if readout is not None:
            (r / "root/log-readout-main/READOUT").write_text(readout + "\n")
        for lg in done:
            (r / "root" / lg).mkdir(parents=True, exist_ok=True)
            (r / "root" / lg / "DONE").write_text('{"rc": 0}\n')
        for e in extra:
            (r / "root" / e).parent.mkdir(parents=True, exist_ok=True)
            (r / "root" / e).write_text("x\n")

    def pilot_receipt(self, pass_check=None, deleted=True, report=True, **doc):
        """the committed fetch of the pilot as this package leaves it: pass-check.txt, root/records/{DELETED,REPORT}"""
        r = self.d / self.RP
        (r / "root/records").mkdir(parents=True, exist_ok=True)
        (r / "pass-check.txt").write_text(pass_check or "pass-check: ssh_rc=0 tar_rc_lines=1 tar_rc0=1 fetch_said=33 tar_members=33\n")
        if deleted:
            (r / "root/records/DELETED").write_text("x\n")
        d = {"schema": "fs4-t1-pilot/2", "tasks": 5, "not_finished": [], "tasks_over_declared_peak": [], "line": "run jobs of 0:45", **doc}
        if report:
            (r / "root/records/REPORT").write_text((json.dumps(d) if report is True else report) + "\n")

    def write_t1_go(self, text=None, fallback=False, commit=True, receipt=None, pilot=None, **kw):
        if pilot is not False:
            self.pilot_receipt(**(pilot or {}))
        if fallback and receipt is not False:
            self.main_receipt(**(receipt or {}))
        (self.pkg / "t1-go.txt").write_text(text if text is not None else self.go_text(fallback=fallback, **kw))
        if commit:
            git(self.d, "add", "-f", "pkg/t1-go.txt")
            if (self.d / "docs/orchestration/rcpt").exists():
                git(self.d, "add", "-f", "docs/orchestration/rcpt")
            git(self.d, "commit", "-q", "-m", "t1-go")

    def reset_go(self):
        git(self.d, "rm", "-rq", "--cached", "--ignore-unmatch", "pkg/t1-go.txt", "docs/orchestration/rcpt")
        git(self.d, "commit", "-q", "--allow-empty", "-m", "reset")
        shutil.rmtree(self.d / "docs/orchestration/rcpt", ignore_errors=True)
        (self.pkg / "t1-go.txt").unlink(missing_ok=True)

    def test_t1_go_refusals(self):
        self.lock(token("submit"))
        g = self.go_text()
        cases = [
            ("absent", None, "no committed t1-go.txt"),
            ("another M", dict(m="1" * 40), "it names M="),
            ("step_left 0", dict(step="0"), "step_left 0 is not in (0, 40]"),
            ("step_left 0.0000", dict(step="0.0000"), "is not in (0, 40]"),
            ("step_left 40.0001", dict(step="40.0001"), "is not in (0, 40]"),
            ("step_left 41", dict(step="41"), "is not in (0, 40]"),
            ("step_left 100", dict(step="100"), "not the 9-line form"),
            ("step_left -1", dict(step="-1"), "not the 9-line form"),
            ("step_left 1e1", dict(step="1e1"), "not the 9-line form"),
            ("step_left five decimals", dict(step="21.12345"), "not the 9-line form"),
            ("step_left empty", dict(step=""), "not the 9-line form"),
            ("another T0 root", dict(t0out="/pscratch/sd/j/josephrb/fs4-20261210"), "are not the login snapshot's"),
            ("another manifest sha", dict(t0m="0" * 64), "are not the login snapshot's"),
            ("another readout sha", dict(t0r="f" * 64), "are not the login snapshot's"),
            ("the two shas swapped", dict(t0m=login_value("T0R_SHA"), t0r=login_value("T0M_SHA")), "are not the login snapshot's"),
            ("eight lines (no gate)", dict(text=g.replace(GATE_LINE + "\n", "")), "not the 9-line form"),
            ("ten lines", dict(text=g + "x=1\n"), "not the 9-line form"),
            ("another gate", dict(text=g.replace(GATE_LINE, "gate=DIR-RULING-T0-FULL-SHAPE-1218")), "not the 9-line form"),
            ("another ceiling", dict(text=g.replace(CEIL_LINE, "ceiling=45 (T1 erratum 8, section 5)")),
             "not the 9-line form"),
            ("erratum 7's ceiling", dict(ceil="ceiling=32 (T1 erratum 7, section 5)", step="20"), "not the 9-line form"),
            ("32 under erratum 8", dict(ceil=CEIL_LINE.replace("40", "32"), step="20"), "not the 9-line form"),
            ("38 under erratum 8", dict(ceil=CEIL_LINE.replace("40", "38"), step="20"), "not the 9-line form"),
            ("1:00", dict(tl="run_tl=01:00:00"), "not the 9-line form"),
            ("erratum 7's 1:00 with 38", dict(tl="run_tl=01:00:00", ceil=CEIL_LINE.replace("40", "38")), "not the 9-line form"),
            ("erratum 7's gate", dict(text=g.replace(GATE_LINE, "gate=T1-ERRATUM-7")), "not the 9-line form"),
            ("another TimeLimit", dict(tl="run_tl=00:50:00"), "not the 9-line form"),
            ("lines reordered", dict(text="\n".join([g.splitlines()[1], g.splitlines()[0]] + g.splitlines()[2:]) + "\n"),
             "not the 9-line form"),
            ("a CR", dict(text=g.replace("\n", "\r\n")), "not the 9-line form"),
            ("a relative T0 root", dict(text=g.replace("t0out=/", "t0out=")), "not the 9-line form"),
            ("the main submit with the fallback lines", dict(fallback=True), "the main submit's t1-go.txt carries the fallback lines"),
        ]
        for name, kw, want in cases:
            with self.subTest(case=name):
                self.reset_go()
                if kw is not None:
                    self.write_t1_go(**kw)
                self.refuses(8, self.mode_args("submit"), want)

    def test_the_pilots_receipt_must_support_the_time_limit(self):
        """T1 erratum 8, section 4: no full submit on a pilot that failed, went over a declared peak or was too slow for 0:45"""
        self.lock(token("submit"))
        first = json.loads((HERE / "receipts/fetch-pilot-20261223T052137Z/root/records/REPORT").read_text())
        cases = [
            ("no receipt", dict(pilot=False), "no committed pass-check.txt"),
            ("a failed fetch", dict(pilot=dict(pass_check="pass-check: ssh_rc=0 tar_rc_lines=1 tar_rc0=0 fetch_said=33 tar_members=33\n")), "did not pass"),
            ("a short tar", dict(pilot=dict(pass_check="pass-check: ssh_rc=0 tar_rc_lines=1 tar_rc0=1 fetch_said=33 tar_members=32\n")), "did not pass"),
            ("no clean-up", dict(pilot=dict(deleted=False)), "no records/DELETED"),
            ("no REPORT", dict(pilot=dict(report=False)), "no records/REPORT"),
            ("REPORT not JSON", dict(pilot=dict(report="{")), "REPORT cannot be read"),
            ("a row not finished", dict(pilot=dict(not_finished=["fs4_T1R_stability_j46"])), "gives run_tl [none]"),
            ("a task over its peak", dict(pilot=dict(tasks_over_declared_peak=["fs4_T1B0_B_P3g"])), "gives run_tl [none]"),
            ("four rows", dict(pilot=dict(tasks=4)), "gives run_tl [none]"),
            ("another schema", dict(pilot=dict(schema="fs4-t1-pilot/1")), "gives run_tl [none]"),
            ("the first pilot's own REPORT", dict(pilot=dict(report=json.dumps(first))), "gives run_tl [none]"),
            ("the first pilot's, had it finished", dict(pilot=dict(report=json.dumps(
                {**first, "not_finished": [], "line": "run jobs stay at 0:45"}))), "gives run_tl [none]"),
            ("too slow for 0:45", dict(pilot=dict(line="STOP to the director: too slow for 0:45")), "gives run_tl [none]"),
            ("erratum 7's line for 1:00", dict(pilot=dict(line="run jobs of 1:00")), "gives run_tl [none]"),
            ("a path with ..", dict(rp="docs/orchestration/rcpt/../rcpt/fetch-pilot"), "not a plain repo path"),
        ]
        for name, kw, want in cases:
            with self.subTest(case=name):
                self.reset_go()
                self.write_t1_go(**kw)
                self.refuses(8, self.mode_args("submit"), want)
        self.reset_go()
        self.write_t1_go(step="33.36")
        rc, out = self.run_c(*self.mode_args("submit"))
        self.assertEqual(rc, 0, out)
        self.assertIn("step_left 33.36 node-h (ceiling 40), run_tl 00:45:00 as the pilot gives", out)

    # --- putback
    def test_the_putback_step_sends_the_script_then_the_files(self):
        self.lock(token("putback"))
        rc, out = self.run_c(*self.mode_args("putback", check=False))
        self.assertEqual(rc, 0, out)
        argv = (self.d / "ssh-argv").read_text().splitlines()
        self.assertEqual(argv[-1], "exec timeout -k 10 900 nice -n 19 bash -s")
        sent, script = (self.d / "ssh-stdin").read_bytes(), PUTBACK.read_bytes()
        self.assertTrue(sent.startswith(script))
        tf = tarfile.open(fileobj=io.BytesIO(sent[len(script):]))
        self.assertEqual(tf.getnames(), ["COPY.tsv", *AT_RISK])
        self.assertEqual([tf.extractfile(n).read() for n in AT_RISK], list(AT_RISK.values()))

    def test_putback_refuses_files_at_home_that_are_not_the_receipts(self):
        self.lock(token("putback"))
        names = list(AT_RISK)
        (self.home / names[3]).write_bytes(b"changed")
        (self.home / names[5]).unlink()
        (self.home / names[7]).unlink()
        (self.home / names[7]).symlink_to(self.home / names[8])
        out = self.refuses(7, self.mode_args("putback"), "are not the copy receipt's")
        self.assertIn("putback_pack: 3 file(s)", out)
        for k in (3, 5, 7):
            self.assertIn(names[k], out)

    def test_a_changed_putback_is_refused_at_the_snapshot(self):
        self.lock(token("putback"))
        p = self.pkg / "putback_t1.sh"
        p.write_text(p.read_text() + "# changed\n")
        self.refuses(3, self.mode_args("putback"), "not the pinned")

    def test_the_pilot_sends_the_login_without_step(self):
        self.lock(token("pilot"))
        rc, out = self.run_c(*self.mode_args("pilot", check=False))
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.d / "ssh-argv").read_text().splitlines()[-1], f"exec timeout -k 10 1500 nice -n 19 bash -s pilot {self.m}")
        self.assertEqual((self.d / "ssh-stdin").read_bytes(), LOGIN.read_bytes())

    def test_t1_go_must_be_committed_and_clean(self):
        self.lock(token("submit"))
        self.write_t1_go()
        g = self.pkg / "t1-go.txt"
        g.write_text(g.read_text().replace(f"step_left={STEP}", "step_left=29"))
        self.refuses(8, self.mode_args("submit"), "uncommitted change")
        git(self.d, "checkout", "--", "pkg/t1-go.txt")
        rc, out = self.run_c(*self.mode_args("submit"))
        self.assertEqual(rc, 0, out)
        self.assertIn(f"t1-go: M, step_left {STEP} node-h (ceiling 40), run_tl 00:45:00 as the pilot gives", out)
        self.write_t1_go(commit=False, text=self.go_text(step="20"))
        self.refuses(8, self.mode_args("submit"), "uncommitted change")

    def test_the_step_left_edges(self):
        """(0, 40]: 40 and 0.0001 pass (erratum 8, section 5)"""
        self.lock(token("submit"))
        for step in ("40", "40.0", "0.0001", "7"):
            with self.subTest(step=step):
                self.reset_go()
                self.write_t1_go(step=step)
                rc, out = self.run_c(*self.mode_args("submit"))
                self.assertEqual(rc, 0, out)
                self.assertIn(f", step_left {step}, run_tl 00:45:00\n", out)

    def test_the_fallback_go_refusals(self):
        """LR's ruling 3: submit-fallback also needs the main set's committed fetch receipt (pass check, READOUT 0, the
        five DONEs, no STOP or FAILED) and the director's fallback GO line"""
        self.lock(token("submit-fallback"))
        cases = [
            ("no fallback lines", dict(), "no main_receipt= and fallback_go= lines"),
            ("a dot-dot receipt", dict(fallback=True, rr="docs/orchestration/../orchestration/rcpt/fetch-main"),
             "not a plain repo path"),
            ("a dot receipt", dict(fallback=True, rr="docs/orchestration/./rcpt/fetch-main"), "not a plain repo path"),
            ("a receipt outside docs/orchestration", dict(fallback=True, rr="nd-unfolding/x"), "not the 9-line form"),
            ("a receipt elsewhere", dict(fallback=True, rr="docs/orchestration/none"), "no committed pass-check.txt"),
            ("a fallback GO of another form", dict(fallback=True, gid="GO-T1-FB"), "not the 9-line form"),
            ("a failed pass check", dict(fallback=True, receipt=dict(
                pass_check="pass-check: ssh_rc=0 tar_rc_lines=1 tar_rc0=1 fetch_said=40 tar_members=39\n")),
             "the main fetch's pass-check did not pass"),
            ("ssh rc 255", dict(fallback=True, receipt=dict(
                pass_check="pass-check: ssh_rc=255 tar_rc_lines=1 tar_rc0=1 fetch_said=40 tar_members=40\n")),
             "the main fetch's pass-check did not pass"),
            ("no READOUT", dict(fallback=True, receipt=dict(readout=None)), "has no log-readout-main/READOUT"),
            ("READOUT 1", dict(fallback=True, receipt=dict(readout="1")), "READOUT is [1], not 0"),
            ("no prep DONE", dict(fallback=True, receipt=dict(done=("log-run-0", "log-run-1", "log-run-2", "log-run-3"))),
             "has no log-prep/DONE"),
            ("no run 3 DONE", dict(fallback=True, receipt=dict(done=("log-prep", "log-run-0", "log-run-1", "log-run-2"))),
             "has no log-run-3/DONE"),
            ("a STOP in run 1", dict(fallback=True, receipt=dict(extra=("log-run-1/STOP",))), "left a STOP or FAILED"),
            ("a node FAILED", dict(fallback=True, receipt=dict(extra=("log-run-0/node-3/FAILED",))), "left a STOP or FAILED"),
            ("a STOP in the readout", dict(fallback=True, receipt=dict(extra=("log-readout-main/STOP",))),
             "left a STOP or FAILED"),
        ]
        for name, kw, want in cases:
            with self.subTest(case=name):
                self.reset_go()
                self.write_t1_go(**kw)
                self.refuses(8, self.mode_args("submit-fallback"), want)

    def test_the_fallback_go_passes_with_its_receipt(self):
        self.lock(token("submit-fallback"))
        self.write_t1_go(fallback=True, receipt=dict(extra=("log-run-0/node-0/a.end", "log-run-0/STOPPED.txt")))
        rc, out = self.run_c(*self.mode_args("submit-fallback"))
        self.assertEqual(rc, 0, out)
        self.assertIn(f"t1-go: fallback GO DIR-GO-T1-FB-1, main receipt {self.RR} (pass check, READOUT 0, five DONE", out)

    def test_a_fallback_receipt_must_be_committed(self):
        self.lock(token("submit-fallback"))
        self.main_receipt()
        self.write_t1_go(fallback=True, receipt=False, commit=False)
        git(self.d, "add", "-f", "pkg/t1-go.txt")
        git(self.d, "commit", "-q", "-m", "go only")
        self.refuses(8, self.mode_args("submit-fallback"), "no committed pass-check.txt")

    # --- a real step: OUT, its files, what is sent
    def test_a_step_sends_the_hashed_login_and_records_the_out(self):
        self.lock(token("submit"))
        self.write_t1_go()
        (self.d / "ssh-out").write_text("SUBMIT-OK\n")
        os.umask(0o002)
        rc, out = self.run_c(*self.mode_args("submit", check=False))
        self.assertEqual(rc, 0, out)
        o = next((self.d / "out").iterdir())
        self.assertRegex(o.name, r"^submit-\d{8}T\d{6}Z$")
        self.assertEqual((self.d / "ssh-stdin").read_bytes(), (self.pkg / "login_t1.sh").read_bytes())
        argv = (self.d / "ssh-argv").read_text().splitlines()
        self.assertEqual(argv[-1], f"exec timeout -k 10 1500 nice -n 19 bash -s submit {self.m} {STEP} 00:45:00")
        self.assertEqual(argv[-2], "saul.nersc.gov")
        self.assertIn("-F", argv)
        self.assertEqual(sorted(p.name for p in o.iterdir()), sorted(
            ["preflight.txt", "remote-commands.txt", "script-sha256.txt", "launcher-sha256.txt", "window.txt", "utc.txt",
             "s.out.txt", "s.err.txt", "s-rc.txt"]))
        self.assertEqual((o / "s.out.txt").read_text(), "SUBMIT-OK\n")
        gates = [x for x in out.splitlines() if x.startswith("gates passed: ")]
        self.assertEqual(len(gates), 1, out)
        self.assertEqual((o / "preflight.txt").read_text(), gates[0] + "\n")
        self.assertTrue(gates[0].endswith(f", step_left {STEP}, run_tl 00:45:00"), gates[0])
        self.assertEqual(self.ignored(o, "submit"), [])
        self.assertEqual(stat.S_IMODE(o.stat().st_mode), 0o700)
        for p in o.iterdir():
            self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600, p.name)
        self.assertIn("token " + token("submit"), (o / "window.txt").read_text())

    def test_deploy_and_queue_send_no_step(self):
        for mode in ("deploy", "queue"):
            with self.subTest(mode=mode):
                shutil.rmtree(self.d / "out", ignore_errors=True)
                self.lock(token(mode))
                rc, out = self.run_c(*self.mode_args(mode, check=False))
                self.assertEqual(rc, 0, out)
                argv = (self.d / "ssh-argv").read_text().splitlines()
                self.assertEqual(argv[-1], f"exec timeout -k 10 1500 nice -n 19 bash -s {mode} {self.m}")
                self.assertNotIn("step_left", out)

    def test_aside_sends_no_step_and_submit_rest_sends_one(self):
        """submit-rest takes the main form of t1-go.txt, refuses the fallback's, and needs its four jobs in the window"""
        self.lock(token("aside"))
        rc, out = self.run_c(*self.mode_args("aside", check=False))
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.d / "ssh-argv").read_text().splitlines()[-1], f"exec timeout -k 10 1500 nice -n 19 bash -s aside {self.m}")
        (self.d / "ssh-argv").unlink()
        self.lock(token("submit-rest"))
        self.refuses(8, self.mode_args("submit-rest"), "no committed t1-go.txt")
        self.write_t1_go(fallback=True)
        self.refuses(8, self.mode_args("submit-rest"), "carries the fallback lines")
        self.write_t1_go()
        rc, out = self.run_c(*self.mode_args("submit-rest", check=False))
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.d / "ssh-argv").read_text().splitlines()[-1],
                         f"exec timeout -k 10 1500 nice -n 19 bash -s submit-rest {self.m} {STEP} 00:45:00")
        (self.d / "ssh-argv").unlink()
        self.lock(token("submit-rest"), families=",".join(REST_JOBS[:-1]))
        self.refuses(3, self.mode_args("submit-rest"), "do not name fs4t1_readout_main")

    def test_the_second_readouts_two_steps_and_its_fetch(self):
        """aside-readout sends no step; submit-readout takes the main form of t1-go.txt and one job in the window; the fetch one id"""
        self.lock(token("aside-readout"))
        rc, out = self.run_c(*self.mode_args("aside-readout", check=False))
        self.assertEqual((rc, (self.d / "ssh-argv").read_text().splitlines()[-1]),
                         (0, f"exec timeout -k 10 1500 nice -n 19 bash -s aside-readout {self.m}"), out)
        (self.d / "ssh-argv").unlink()
        self.lock(token("submit-readout"))
        self.refuses(8, self.mode_args("submit-readout"), "no committed t1-go.txt")
        self.write_t1_go(fallback=True)
        self.refuses(8, self.mode_args("submit-readout"), "carries the fallback lines")
        self.write_t1_go()
        self.lock(token("submit-readout"), families="fs4t1_readout_fallback")
        self.refuses(3, self.mode_args("submit-readout"), "do not name fs4t1_readout_main")
        self.lock(token("submit-readout"))
        rc, out = self.run_c(*self.mode_args("submit-readout", check=False))
        self.assertEqual((rc, (self.d / "ssh-argv").read_text().splitlines()[-1]),
                         (0, f"exec timeout -k 10 1500 nice -n 19 bash -s submit-readout {self.m} {STEP} 00:45:00"), out)
        (self.d / "ssh-argv").unlink()
        self.lock(token("fetch readout"))
        self.refuses(2, [token("fetch readout"), "fetch", "readout", "4270,4271", FETCH_SINCE], "has 1 jobs, not 2 ids")
        self.fetch_reply(["log-readout-main/READOUT", "read/fs4t1-readout-main.json", "charge/4270", "fs4t1_readout_main_4270.out"],
                         verdicts=("chain-verdict: completed (1 jobs)",))
        rc, out = self.run_fetch("readout")
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.d / "ssh-argv").read_text().splitlines()[-1],
                         f"exec timeout -k 10 900 nice -n 19 bash -s readout 4270 {FETCH_SINCE}")
        self.assertNotIn("content of", out)

    def test_the_fallback_step_sends_its_mode_and_step(self):
        self.lock(token("submit-fallback"))
        self.write_t1_go(fallback=True, step="3.25")
        rc, out = self.run_c(*self.mode_args("submit-fallback", check=False))
        self.assertEqual(rc, 0, out)
        argv = (self.d / "ssh-argv").read_text().splitlines()
        self.assertEqual(argv[-1], f"exec timeout -k 10 1500 nice -n 19 bash -s submit-fallback {self.m} 3.25 00:45:00")
        self.assertRegex(next((self.d / "out").iterdir()).name, r"^submit-fallback-\d{8}T\d{6}Z$")

    def ignored(self, o, kind):
        """the OUT's files that git would drop if the OUT were committed as a receipt in this package"""
        rels = sorted(str(p.relative_to(o)) for p in o.rglob("*") if p.is_file())
        base = HERE.relative_to(REPO) / "receipts" / f"{kind}-20261220T000000Z"
        r = subprocess.run(["git", "-C", str(REPO), "check-ignore", "--no-index", "--stdin"],
                           input="".join(f"{base / x}\n" for x in rels), capture_output=True, text=True)
        self.assertIn(r.returncode, (0, 1), r.stderr)
        return sorted(str(Path(x).relative_to(base)) for x in r.stdout.splitlines())

    def test_a_member_named_like_a_log_gets_txt_and_a_clash_fails(self):
        members = self.GOOD + ["log-prep/env.log", "log-run-0/node-0/x.err"]
        self.fetch_reply(members)
        rc, out = self.run_fetch()
        self.assertEqual(rc, 0, out)
        o = next((self.d / "out").iterdir())
        self.assertEqual(sorted((o / "root-renames.txt").read_text().splitlines()), sorted(
            f"{m} -> {m}.txt" for m in members if m.endswith((".out", ".err", ".log"))))
        self.assertEqual(self.ignored(o, "fetch-main"), ["fetch.out"])
        shutil.rmtree(self.d / "out")
        self.fetch_reply(self.GOOD + ["log-prep/env.log", "log-prep/env.log.txt"])
        rc, out = self.run_fetch()
        self.assertEqual(rc, 9, out)
        self.assertIn("FETCH-FAIL: root/log-prep/env.log.txt exists", out)

    def test_the_step_rc_is_the_exit(self):
        (self.d / "ssh-rc").write_text("5\n")
        rc, out = self.run_c(*self.mode_args("deploy", check=False))
        self.assertEqual(rc, 5, out)
        self.assertIn("step s ssh_rc=5", out)

    # --- fetch: the pass check and the unpack
    def fetch_reply(self, members, tar_rc_lines=("tar_rc=0",), said=None, link=None,
                    verdicts=("chain-verdict: completed (6 jobs)",)):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w", format=tarfile.GNU_FORMAT) as tf:
            for name in members:
                data = f"content of {name}\n".encode()
                ti = tarfile.TarInfo(name)
                ti.size = len(data)
                tf.addfile(ti, io.BytesIO(data))
            if link:
                ti = tarfile.TarInfo(link)
                ti.type = tarfile.SYMTYPE
                ti.linkname = "/etc/passwd"
                tf.addfile(ti)
        (self.d / "ssh-out").write_bytes(buf.getvalue())
        n = len(members) + (1 if link else 0) if said is None else said
        (self.d / "ssh-err").write_text("== sacct\n" + "".join(v + "\n" for v in verdicts) + f"== fetch {n} files\n"
                                        + "\n".join(members) + "\n" + "".join(t + "\n" for t in tar_rc_lines))

    GOOD = ["log-prep/DONE", "log-run-0/DONE", "log-run-3/node-1/a.start", "log-readout-main/READOUT", "charge/4241",
            "charge/4242", "members.json", "rows.json", "read/products-main.tsv", "read/fs4t1-manifest-main.json",
            "read/fs4t1-readout-main.json", "fs4t1_readout_main_4242.out", "log-run-0/node-7/tasks/fs4_T1R_B_W1.time",
            "t0/log-full/node-2/tasks/fs4_T0B0_stability_j07.time"]

    def run_fetch(self, kind="main"):
        self.lock(token(f"fetch {kind}"))
        return self.run_c(*self.mode_args(f"fetch {kind}", check=False))

    def test_a_fetch_that_passes_is_unpacked(self):
        self.fetch_reply(self.GOOD)
        rc, out = self.run_fetch()
        self.assertEqual(rc, 0, out)
        self.assertIn(f"FETCH-PASS: {len(self.GOOD)} files", out)
        o = next((self.d / "out").iterdir())
        self.assertRegex(o.name, r"^fetch-main-\d{8}T\d{6}Z$")
        self.assertEqual((o / "pass-check.txt").read_text(),
                         f"pass-check: ssh_rc=0 tar_rc_lines=1 tar_rc0=1 fetch_said={len(self.GOOD)} tar_members={len(self.GOOD)}\n")
        self.assertEqual(sorted(str(p.relative_to(o / "root")) for p in (o / "root").rglob("*") if p.is_file()),
                         sorted(g + ".txt" if g.endswith(".out") else g for g in self.GOOD))
        self.assertEqual((o / "root-renames.txt").read_text(), "fs4t1_readout_main_4242.out -> fs4t1_readout_main_4242.out.txt\n")
        self.assertEqual(self.ignored(o, "fetch-main"), ["fetch.out"])
        self.assertEqual((o / "FETCH-SHA256.txt").read_text().split()[0], sha((o / "fetch.out").read_bytes()))
        self.assertEqual((self.d / "ssh-argv").read_text().splitlines()[-1],
                         f"exec timeout -k 10 900 nice -n 19 bash -s main {FETCH_IDS['main']} {FETCH_SINCE}")
        self.assertEqual((self.d / "ssh-stdin").read_bytes(), (self.pkg / "fetch_t1.sh").read_bytes())

    def test_a_fallback_fetch_takes_its_own_read_files(self):
        good = ["log-run-fallback/DONE", "log-readout-fallback/READOUT", "charge/4250", "members.json",
                "read/products-fallback.tsv", "read/fs4t1-readout-fallback.json", "fs4t1_run_fallback_4250.out"]
        self.fetch_reply(good)
        rc, out = self.run_fetch("fallback")
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.d / "ssh-argv").read_text().splitlines()[-1],
                         f"exec timeout -k 10 900 nice -n 19 bash -s fallback {FETCH_IDS['fallback']} {FETCH_SINCE}")
        shutil.rmtree(self.d / "out")
        (self.d / "ssh-argv").unlink()
        self.fetch_reply(good + ["read/fs4t1-readout-main.json"])
        rc, out = self.run_fetch("fallback")
        self.assertEqual(rc, 9, out)
        self.assertIn("tar member [read/fs4t1-readout-main.json] is not on the fixed list", out)

    def test_a_rest_fetch_unpacks_the_main_sets_names(self):
        self.fetch_reply(self.GOOD)
        rc, out = self.run_fetch("rest")
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.d / "ssh-argv").read_text().splitlines()[-1],
                         f"exec timeout -k 10 900 nice -n 19 bash -s rest {FETCH_IDS['rest']} {FETCH_SINCE}")
        shutil.rmtree(self.d / "out")
        self.fetch_reply(self.GOOD + ["read/products-rest.tsv"])
        rc, out = self.run_fetch("rest")
        self.assertEqual((rc, "read/products-rest.tsv] is not on the fixed list" in out), (9, True), out)

    def test_a_pilot_fetch_takes_only_the_pilots_records_and_console(self):
        """the pilot has its own fixed list: a file that a main fetch may hold is refused, and so is one a level deeper"""
        good = ["records/REPORT", "records/DELETED", "records/node-0.free", "fs4-t1-pilot-20261223_4300.out"]
        for name, extra in (("the pilot's own files", None), ("a main fetch's file", "log-run-0/DONE"),
                            ("a file below records", "records/sub/x"), ("another job's console", "fs4t1_run_0_4300.out")):
            with self.subTest(name=name):
                self.fetch_reply(good + ([extra] if extra else []))
                rc, out = self.run_fetch("pilot")
                self.assertEqual(rc, 9 if extra else 0, out)
                self.assertIn(f"tar member [{extra}] is not on the fixed list" if extra else f"FETCH-PASS: {len(good)} files", out)
                shutil.rmtree(self.d / "out")
                (self.d / "ssh-argv").unlink()

    def test_a_rowlogs_fetch_takes_only_task_logs(self):
        good = ["log-run-1/node-3/tasks/fs4_T1R_B_W1.log", "log-run-1/node-10/tasks/a-1.log"]
        for name, extra in (("the rows' logs", None), ("a time record", "log-run-1/node-3/tasks/a.time"),
                            ("a node's file", "log-run-1/node-3/a.start"), ("prep's log", "log-prep/node-3/tasks/a.log"),
                            ("a console", "fs4t1_run_1_4243.out"), ("a level deeper", "log-run-1/node-3/tasks/x/a.log")):
            with self.subTest(name=name):
                self.fetch_reply(good + ([extra] if extra else []))
                rc, out = self.run_fetch("rowlogs")
                self.assertEqual(rc, 9 if extra else 0, out)
                self.assertIn(f"tar member [{extra}] is not on the fixed list" if extra else f"FETCH-PASS: {len(good)} files", out)
                if not extra:
                    o = next((self.d / "out").iterdir())
                    self.assertEqual(sorted(str(p.relative_to(o / "root")) for p in (o / "root").rglob("*") if p.is_file()),
                                     sorted(g + ".txt" for g in good))
                    self.assertEqual((self.d / "ssh-argv").read_text().splitlines()[-1],
                                     f"exec timeout -k 10 900 nice -n 19 bash -s rowlogs {FETCH_IDS['rowlogs']} {FETCH_SINCE}")
                shutil.rmtree(self.d / "out")
                (self.d / "ssh-argv").unlink()

    def test_the_chain_verdict_is_recorded_and_must_be_one_line(self):
        """LR's ruling 1b: fetch_t1.sh's one chain-verdict: line goes to chain-verdict.txt and the output; none or two
        is a FETCH-FAIL before anything is unpacked. A verdict other than completed still fetches (transport)"""
        v = "chain-verdict: stopped behind 4243 fs4t1_run_1 FAILED 1:0: 3 successor(s) cancelled"
        self.fetch_reply(self.GOOD, verdicts=(v,))
        rc, out = self.run_fetch()
        self.assertEqual(rc, 0, out)
        o = next((self.d / "out").iterdir())
        self.assertEqual((o / "chain-verdict.txt").read_text(), v + "\n")
        self.assertTrue(out.rstrip("\n").endswith(v), out[-300:])
        for verdicts, n in (((), 0), ((v, v), 2)):
            with self.subTest(lines=n):
                shutil.rmtree(self.d / "out")
                self.fetch_reply(self.GOOD, verdicts=verdicts)
                rc, out = self.run_fetch()
                self.assertEqual(rc, 9, out)
                self.assertIn(f"FETCH-FAIL: {n} chain-verdict: lines", out)
                self.assertFalse((next((self.d / "out").iterdir()) / "root").exists())

    def test_fetch_pass_check_failures(self):
        cases = [
            ("no tar_rc", dict(tar_rc_lines=()), "tar_rc_lines=0"),
            ("tar_rc 2", dict(tar_rc_lines=("tar_rc=2",)), "tar_rc0=0"),
            ("two tar_rc", dict(tar_rc_lines=("tar_rc=0", "tar_rc=0")), "tar_rc_lines=2"),
            ("count differs", dict(said=len(self.GOOD) + 1), f"fetch_said={len(self.GOOD) + 1} tar_members={len(self.GOOD)}"),
        ]
        for name, kw, want in cases:
            with self.subTest(case=name):
                shutil.rmtree(self.d / "out", ignore_errors=True)
                self.fetch_reply(self.GOOD, **kw)
                rc, out = self.run_fetch()
                self.assertEqual(rc, 9, out)
                self.assertIn("FETCH-FAIL", out)
                self.assertIn(want, out)
                self.assertFalse((next((self.d / "out").iterdir()) / "root").exists())

    def test_fetch_member_refusals(self):
        for name, members, link in (("outside the list", self.GOOD + ["etc/x"], None),
                                    ("the other set's read file", self.GOOD + ["read/products-fallback.tsv"], None),
                                    ("a T0 log", self.GOOD + ["log-full/DONE"], None),
                                    ("a run job of two digits", self.GOOD + ["log-run-10/DONE"], None),
                                    ("a charge entry of another form", self.GOOD + ["charge/0123"], None),
                                    ("a charge subdirectory", self.GOOD + ["charge/x/1"], None),
                                    ("a T0 job's out", self.GOOD + ["fs4_t0_full_1.out"], None),
                                    ("a three-deep log member", self.GOOD + ["log-prep/node-0/a/b"], None),
                                    ("a task log", self.GOOD + ["log-run-0/node-0/tasks/x.log"], None),
                                    ("a task time outside tasks/", self.GOOD + ["log-run-0/node-0/other/x.time"], None),
                                    ("a T0 task time without t0/", self.GOOD + ["log-full/node-0/tasks/x.time"], None),
                                    ("a t0 member that is not a task time", self.GOOD + ["t0/log-full/DONE"], None),
                                    ("a t0 member of a T1 log", self.GOOD + ["t0/log-prep/node-0/tasks/x.time"], None),
                                    ("a task time four deep", self.GOOD + ["log-run-0/node-0/tasks/a/x.time"], None),
                                    ("a task time of a two-digit run", self.GOOD + ["log-run-10/node-0/tasks/x.time"], None),
                                    ("dot-dot", self.GOOD + ["log-prep/../../x"], None),
                                    ("one dot-dot", self.GOOD + ["log-prep/../x"], None),
                                    ("a dot", self.GOOD + ["log-prep/./x"], None),
                                    ("absolute", self.GOOD + ["/log-prep/x"], None),
                                    ("a link", self.GOOD, "log-prep/SHA256SUMS")):
            with self.subTest(case=name):
                shutil.rmtree(self.d / "out", ignore_errors=True)
                self.fetch_reply(members, link=link)
                rc, out = self.run_fetch()
                self.assertEqual(rc, 9, out)
                self.assertIn("FETCH-FAIL", out)
                self.assertFalse((next((self.d / "out").iterdir()) / "root").exists())

    def test_a_failed_fetch_ssh_is_a_fail(self):
        self.fetch_reply(self.GOOD)
        (self.d / "ssh-rc").write_text("3\n")
        rc, out = self.run_fetch()
        self.assertEqual(rc, 9, out)
        self.assertIn("ssh_rc=3", out)


def bound_repo(d):
    """a git repo on branch main holding every bound file's bytes at DEPLOY_M, at its repo path"""
    r = d / "src"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    for rel in mk.BOUND:
        p = r / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(copy_tsv() if rel == mk.ATRISK else mk.m_blob(rel))   # the at-risk list: the stand-in's
    (r / "outside/deep").mkdir(parents=True)
    (r / "outside/deep/not-in-the-cone.txt").write_text("x\n")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "bound files")
    return r, git(r, "rev-parse", "HEAD").stdout.strip()


def queue_at_m(base):
    """the real fs4_t1_queue.py at M, run in a tree of the bound files' bytes at M: (its output dir, the repo records it
    read beyond the bound list). The queue also reads repo records that are not bound (fs4_t0_entry._pinned checks each
    against a sha256 in the code); each is added from M only when the queue's own FileNotFoundError names it, so the
    test never spells a path (some are under s5p state: the director's 12-17 rule prints no S5P path) and needs no
    checkout of them (the mutant runner's clone is sparse). A failure here reports counts, never a path."""
    t = base / "qtree"
    for rel in mk.BOUND:
        p = t / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(mk.m_blob(rel))
    extra = []
    for _ in range(12):
        r = subprocess.run([sys.executable, "-B", str(t / "nd-unfolding/fs4_t1_queue.py"), "--root",
                            login_value("OUT"), "--out", str(base / "queue")], capture_output=True,
                           text=True, cwd=t / "nd-unfolding")
        if r.returncode == 0:
            return base / "queue", extra
        mm = re.search(r"No such file or directory: '" + re.escape(str(t)) + r"/([^']+)'", r.stderr)
        assert mm and mm.group(1) not in extra and not mm.group(1).startswith("nd-unfolding/"), \
            f"fs4_t1_queue.py rc {r.returncode} after {len(extra)} added records, not on a missing repo record"
        extra.append(mm.group(1))
        p = t / extra[-1]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(mk.m_blob(extra[-1]))
    raise AssertionError(f"fs4_t1_queue.py still missing records after {len(extra)}")


#: the scontrol fake: Slurm's readback of the job's own recorded sbatch line (gpu_<q>, NumNodes=<n>-<n>, Features=gpu&a100,
#: Dependency=afterok:<id>(unfulfilled) or (null): the forms of the committed Perlmutter readbacks), unless <D>/rb-<job
#: name> overrides a field (KEY=VALUE; KEY=__drop removes it; __rc=<n> sets the exit; __raw=<line> replaces the output,
#: {id} standing for the job id; __stderr=<line> prints that line on stderr)
SCONTROL = r'''
import os, sys
D = sys.argv[1]
jid = sys.argv[-1]
a = open(f"{D}/sbatch-argv-{jid}").read().splitlines()
g = lambda p: next((x[len(p):] for x in a if x.startswith(p)), None)
jn, nn, q = g("--job-name="), a[a.index("-N") + 1], a[a.index("-q") + 1]
dep = g("--dependency=")
vals = {"JobId": jid, "JobName": jn, "UserId": "x", "Account": "m3246_g", "QOS": "gpu_" + q, "NumNodes": f"{nn}-{nn}",
        "TimeLimit": g("--time="), "Features": "gpu&a100", "Dependency": f"{dep}(unfulfilled)" if dep else "(null)"}
rc, raw = 0, None
ov = f"{D}/rb-{jn}"
if os.path.exists(ov):
    for line in open(ov).read().splitlines():
        k, _, v = line.partition("=")
        if k == "__rc":
            rc = int(v)
        elif k == "__raw":
            raw = v.replace("{id}", jid)
        elif k == "__stderr":
            print(v, file=sys.stderr)
        elif v == "__drop":
            vals.pop(k)
        else:
            vals[k] = v
print(raw if raw is not None else "   " + " ".join(f"{k}={v}" for k, v in vals.items()))
sys.exit(rc)
'''


class Cone(unittest.TestCase):
    """the sparse deploy holds what the jobs use (cone_check.py), and the generator refuses a CONE list git would reorder"""

    def test_every_file_the_jobs_import_name_or_read_is_in_the_deploy(self):
        import cone_check
        lines = []
        self.assertEqual(cone_check.static(out=lines.append), [], "\n".join(lines))
        self.assertTrue(any(l.startswith("read: 14 reads") for l in lines), lines)

    def test_a_folder_left_out_is_seen(self):
        import cone_check
        for gone in ("2d-unfolding", f"{mk.P5D}/fd/rounding-stability-20261106/pilot-fb/code7"):   # neither holds a bound file
            with self.subTest(gone=gone):
                self.assertFalse(any(b.startswith(gone + "/") for b in mk.BOUND))
                self.assertTrue(cone_check.static([c for c in mk.CONE if c != gone], out=lambda *_: None))

    def test_the_generator_refuses_an_unsorted_a_repeated_or_a_nested_folder(self):
        text, bound = LOGIN.read_text(), {}
        self.assertEqual(mk.CONE, sorted(set(mk.CONE)))
        for cone in (mk.CONE[::-1], mk.CONE + mk.CONE[-1:], sorted(mk.CONE + [mk.CONE[0] + "/x"])):
            with self.subTest(n=len(cone)), mock.patch.object(mk, "CONE", cone):
                with self.assertRaisesRegex(SystemExit, "CONE is not a sorted list of separate folders"):
                    mk.filled_login(text, bound, "0" * 64, "0" * 64)

    def test_the_logins_block_is_the_list(self):
        text = LOGIN.read_text()
        i, j = text.index(mk.CBEGIN) + len(mk.CBEGIN), text.index(mk.CEND)
        self.assertEqual(text[i:j].splitlines(), mk.CONE)


@unittest.skipUnless(LINUX, "the login runs on NERSC Linux: GNU sha256sum --strict and O_NOATIME")
class Login(unittest.TestCase):
    """login_t1.sh run locally: its constants rewritten to fixtures, fake Slurm commands, a real queue"""

    @classmethod
    def setUpClass(cls):
        cls.base = Path(fts.mkdtemp("t1l-cls-")).resolve()
        cls.src, cls.m = bound_repo(cls.base)
        cls.queue, cls.queue_inputs = queue_at_m(cls.base)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base)

    def setUp(self):
        d = self.d = Path(fts.mkdtemp("t1l-")).resolve()
        for x in ("bin", "jbin", "in", "t0/read"):
            (d / x).mkdir(parents=True)
        self.inputs = {}
        for k in ("NPZ", "BKG"):
            p = d / "in" / f"{k.lower()}.npz"
            p.write_bytes(k.encode() * 100)
            self.inputs[k] = (p, sha(p.read_bytes()))
        self.t0 = d / "t0"
        for rel in mk.T0_READ:   # T0 FULL's two read/ files, their committed bytes (the login's generated pins)
            (self.t0 / rel).write_bytes(mk.head_blob(f"{mk.T0_RECEIPT}/root/{rel}"))
        self.out = d / "root"
        self.deploy = Path(str(self.out) + "-deploy")
        self.login = d / "login.sh"
        self.ps, self.pilot = d / "ps", d / "fs4-t1-pilot-20261223"
        write_at_risk(self.ps)
        text = LOGIN.read_text()
        self.assertEqual(text.count(f"  {mk.ATRISK}\n"), 1)
        text = re.sub(rf"^[0-9a-f]{{64}}(  {re.escape(mk.ATRISK)})$", lambda x: sha(copy_tsv()) + x.group(1), text, flags=re.M)
        self.login.write_text(rewrite_block(text, dict(
            D=str(self.deploy), ASIDE=f"{self.out}-aside", ASIDE_R=f"{self.out}-aside-readout", PS=str(self.ps), PILOT=str(self.pilot), CLEAN=f"{self.pilot}/products",
            OUT=str(self.out), URL=str(self.src), NHOME=str(d), JPATH=f"{d}/jbin", QBASH=f"{d}/bin/qbash",
            NPY=sys.executable, NPZ=self.inputs["NPZ"][0], BKG=self.inputs["BKG"][0],
            NPZ_SHA=self.inputs["NPZ"][1], BKG_SHA=self.inputs["BKG"][1], T0OUT=str(self.t0))))
        (d / "tie-out").write_text(TIES)
        self.stub("bin/qbash", 'case "$4" in *fs4t1_tie_check.py*) /usr/bin/env > "$D/tie-env"; printf "%s\\n" "$@" > "$D/tie-argv"\n'
                               'cat "$D/tie-out"; echo "a warning 0.4242" >&2; exit $(cat "$D/tie-rc" 2> /dev/null || echo 0) ;; esac\n'
                               f'cp {self.queue}/* "$7"/ 2>/dev/null || {{ mkdir -p "$7" && cp {self.queue}/* "$7"/; }}')
        # sbatch runs under env -i PATH=<jbin>: builtins only, and /usr/bin/env by its path
        self.stub("jbin/sbatch", 'n=0; [ -f "$D/sbatch-n" ] && n=$(< "$D/sbatch-n"); n=$((n + 1)); echo "$n" > "$D/sbatch-n"\n'
                                 'id=$((5000 + n)); printf "%s\\n" "$@" > "$D/sbatch-argv-$id"; /usr/bin/env > "$D/sbatch-env-$id"\n'
                                 'if [ -f "$D/sbatch-fail-$n" ]; then echo "sbatch: error: denied"; exit 1; fi\n'
                                 'echo "Submitted batch job $id"')
        (d / "scontrol.py").write_text(SCONTROL)
        self.stub("bin/scontrol", f'exec {sys.executable} -I "$D/scontrol.py" "$D" "$@"')
        self.stub("bin/squeue", '[ -f "$D/squeue-out" ] && cat "$D/squeue-out"; exit 0')
        self.stub("bin/scancel", 'echo "$@" >> "$D/scancel-argv"; [ -f "$D/scancel-fail-$1" ] && exit 1; exit 0')
        self.stub("bin/sacct", 'printf "%s\\n" "$@" > "$D/sacct-argv"; [ -f "$D/sacct-out" ] && cat "$D/sacct-out"; exit 0')
        self.showquota(REAL_SHOWQUOTA.read_text())

    def tearDown(self):
        shutil.rmtree(self.d)

    def stub(self, rel, body):
        p = self.d / rel
        p.write_text(f"#!/bin/bash\nD={self.d}\n{body}\n")
        p.chmod(0o755)

    def showquota(self, text, rc=0):
        (self.d / "showquota-out").write_text(text)
        self.stub("bin/showquota", f'cat "$D/showquota-out"; exit {rc}')

    def quota_row(self, su="17.73TiB", sq="20.00TiB", iu="8.74M", iq="10.00M", sp=None, ip=None):
        """the real receipt with its pscratch row's figures replaced; each percent is recomputed from its figures"""
        def val(x):
            m = re.match(r"^([0-9.]+)([A-Za-z]*)$", x)
            return float(m.group(1)) * {"B": 1, "KiB": 2**10, "MiB": 2**20, "GiB": 2**30, "TiB": 2**40, "": 1, "K": 1e3,
                                        "M": 1e6}[m.group(2)]
        sp = sp or "%.1f%%" % (100 * val(su) / val(sq)); ip = ip or "%.1f%%" % (100 * val(iu) / val(iq))
        real = REAL_SHOWQUOTA.read_text()
        old = next(l for l in real.splitlines() if "pscratch" in l)
        new = "|    pscratch | %10s | %11s | %14s | %10s | %11s | %14s |" % (su, sq, sp, iu, iq, ip)
        return real.replace(old, new)

    def override(self, jn, **fields):
        (self.d / f"rb-{jn}").write_text("".join(f"{k}={v}\n" for k, v in fields.items()))

    def clear(self):
        for p in self.d.iterdir():
            if p.name.startswith(("sbatch-argv-", "sbatch-env-", "sbatch-fail-", "rb-", "scancel-")) or p.name in (
                    "sbatch-n",):
                p.unlink()

    def ids(self):
        return sorted(int(p.name.rsplit("-", 1)[1]) for p in self.d.glob("sbatch-argv-*"))

    def argv(self, jid):
        return (self.d / f"sbatch-argv-{jid}").read_text().splitlines()

    def cancelled(self):
        p = self.d / "scancel-argv"
        return p.read_text().split() if p.exists() else []

    def run_l(self, mode, m=None, step=None, errexit=False, extra_env=None, tl="00:45:00"):
        env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM")}
        env.update(PATH=f"{self.d}/bin:/usr/bin:/bin", TMPDIR=str(self.d), **(extra_env or {}))
        if step is None:
            step = STEP if mode.startswith("submit") else ""
        args = [mode, m or self.m] + ([step] + ([tl] if tl else []) if step != "" else [])
        r = subprocess.run(["bash"] + (["-e"] if errexit else []) + ["-s", *args], stdin=open(self.login),
                           capture_output=True, text=True, env=env, timeout=300)
        return r.returncode, r.stdout + r.stderr

    def deployed(self):
        rc, out = self.run_l("deploy")
        self.assertEqual(rc, 0, out)

    def queued(self):
        self.deployed()
        rc, out = self.run_l("queue")
        self.assertEqual(rc, 0, out)

    def main_done(self, readout="0", runs=("prep", 0, 1, 2, 3), extra=()):
        """what the main chain leaves under the root: its charge ledger, prep's and the run jobs' DONEs, the READOUT"""
        (self.out / "charge").mkdir(exist_ok=True)
        (self.out / "charge/5001").write_text("")
        for k in runs:
            lg = "log-prep" if k == "prep" else f"log-run-{k}"
            (self.out / lg).mkdir(exist_ok=True)
            (self.out / lg / "DONE").write_text('{"rc": 0}\n')
        if readout is not None:
            (self.out / "log-readout-main").mkdir(exist_ok=True)
            (self.out / "log-readout-main/READOUT").write_text(readout + "\n")
        for e in extra:
            (self.out / e).parent.mkdir(parents=True, exist_ok=True)
            (self.out / e).write_text("x\n")

    def test_the_queue_reads_six_records_beyond_the_bound_list_each_pinned_in_code(self):
        """the six unbound records the queue reads at M: each one's sha256 is a literal in a bound module at M, so the
        queue refuses any other bytes itself (and queue_ok checks its output against fs4_t1_queue.sha256)"""
        self.assertEqual(len(self.queue_inputs), 6)
        code = "".join(mk.m_blob(r).decode() for r in mk.BOUND if r.startswith("nd-unfolding/") and r.endswith(".py"))
        unpinned = sum(1 for rel in self.queue_inputs if sha(mk.m_blob(rel)) not in code)
        self.assertEqual(unpinned, 0, f"{unpinned} of the queue's unbound records not pinned in code")
        self.assertEqual(sum(1 for rel in self.queue_inputs if rel in mk.BOUND), 0)

    # cov2d parity (login_arrays_a.sh, login_f0.sh)
    def test_an_unended_cov2d_job_stops_every_mode_before_anything_is_written(self):
        (self.d / "sacct-out").write_text("777|cov2d_r7_fetch|RUNNING\n")
        for mode in ("deploy", "queue", "submit", "submit-fallback"):
            with self.subTest(mode=mode):
                rc, out = self.run_l(mode)
                self.assertEqual(rc, 3, out)
                self.assertIn("STOP: a cov2d job is unended: 777|cov2d_r7_fetch|RUNNING", out)
                self.assertFalse(self.out.exists() or self.deploy.exists(), out)
                self.assertEqual(sorted(x.name for x in self.d.iterdir() if x.name.startswith("fs4t1.")), [])
                self.assertNotIn("bound:", out)

    def test_sacct_is_asked_for_14_days_of_our_jobs(self):
        self.out.mkdir()
        rc, out = self.run_l("deploy")
        self.assertEqual((self.d / "sacct-argv").read_text().split("\n")[:-1],
                         ["-X", "-n", "-P", "-S", "now-14days", "-u", "josephrb", "-o", "JobID,JobName,State"])
        self.assertIn("cov2d: no unended cov2d job in sacct's last 14 days", out)

    def test_cov2d_states_names_and_a_failed_sacct(self):
        ended = ["COMPLETED", "FAILED", "CANCELLED", "CANCELLED by 12345", "TIMEOUT", "OUT_OF_MEMORY", "NODE_FAIL",
                 "PREEMPTED", "BOOT_FAIL", "DEADLINE"]
        live = ["PENDING", "RUNNING", "REQUEUED", "SUSPENDED", "COMPLETING", "RESIZING", "REQUEUE_HOLD"]
        rows = [(f"1|cov2d_a|{st}", False) for st in ended] + [(f"2|cov2d_a|{st}", True) for st in live]
        rows += [("3|fs4t1_prep|RUNNING", False), ("4|xcov2d|RUNNING", False), ("cov2d_5|other|RUNNING", False),
                 ("6|cov2d|PENDING", True)]
        self.deploy.mkdir()                   # every pass then stops at the deploy's first refusal, nothing cloned
        for row, stops in rows:
            with self.subTest(row=row):
                (self.d / "sacct-out").write_text("9|other_lane|COMPLETED\n" + row + "\n")
                rc, out = self.run_l("deploy")
                self.assertEqual(rc, 3, out)
                self.assertEqual("a cov2d job is unended" in out, stops, out)
                self.assertEqual(f"STOP: {self.deploy} exists" in out, not stops, out)
        self.stub("bin/sacct", "echo boom >&2; exit 1")
        rc, out = self.run_l("deploy")
        self.assertEqual((rc, "STOP: sacct failed" in out, "exists" in out), (3, True, False), out)

    # deploy
    def test_deploy(self):
        rc, out = self.run_l("deploy")
        self.assertEqual(rc, 0, out)
        self.assertIn("cov2d: no unended cov2d job in sacct's last 14 days", out)
        self.assertIn(f"bound: the {NBOUND} bound files in the deploy are their bytes at M", out)
        self.assertIn(f"DEPLOY-OK M={self.m}", out)
        self.assertEqual(git(self.deploy, "rev-parse", "HEAD").stdout.strip(), self.m)
        self.assertIn("porcelain_ignored=0\n", out)
        # the partial clone: the CONE list's folders, whole, and nothing of a folder outside them
        self.assertIn(f"cone: the deploy holds the {len(mk.CONE)} folders of the CONE list", out)
        self.assertEqual(git(self.deploy, "sparse-checkout", "list").stdout.splitlines(), mk.CONE)
        self.assertEqual(git(self.src, "cat-file", "-t", "HEAD:outside/deep/not-in-the-cone.txt").stdout.strip(), "blob")
        self.assertFalse((self.deploy / "outside").exists())
        n = int(re.search(r"^deploy_inodes=(\d+) cap=3750$", out, re.M)[1])
        self.assertEqual(n, 1 + sum(1 for _ in self.deploy.rglob("*")))
        self.assertIn("pscratch after +1610612736 bytes and +3750 inodes, 30000 spare (one display unit added): "
                      "space 17.741 of 18.400 TiB, inodes 8783750 of 9200000: ok", out)
        self.assertEqual(git(self.deploy, "rev-parse", "origin/main").stdout.strip(), self.m)   # every object is there

    def test_deploy_stops_over_its_file_cap(self):
        text = self.login.read_text()
        self.assertEqual(text.count("DEPLOY_CAP=3750\n"), 1)
        rc, out = self.run_l("deploy")
        self.assertEqual(rc, 0, out)
        n = int(re.search(r"^deploy_inodes=(\d+) ", out, re.M)[1])
        for cap, want in ((n, 0), (n - 1, 9)):
            with self.subTest(cap=cap - n):
                shutil.rmtree(self.deploy)
                self.login.write_text(text.replace("DEPLOY_CAP=3750\n", f"DEPLOY_CAP={cap}\n"))
                rc, out = self.run_l("deploy")
                self.assertEqual(rc, want, out)
                self.assertEqual(f"STOP: the deploy holds {n} files, over {cap}" in out, want == 9, out)
                self.assertEqual("DEPLOY-OK" in out, want == 0, out)

    def test_deploy_stops_on_an_old_git_and_on_the_quota_before_it_clones(self):
        real = shutil.which("git", path="/usr/bin:/bin")
        for v, want in (("2.35.9", 3), ("1.99.0", 3), ("2.36.0", 0), ("3.0.0", 0), ("nonsense", 3)):
            with self.subTest(git=v):
                shutil.rmtree(self.deploy, ignore_errors=True)
                self.stub("bin/git", f'[ "$1" = --version ] && {{ echo "git version {v}"; exit 0; }}\nexec {real} "$@"')
                rc, out = self.run_l("deploy")
                self.assertEqual(rc, want, out)
                self.assertEqual("is not 2.36 or later" in out, want == 3, out)
                self.assertEqual(self.deploy.exists(), want == 0)
        (self.d / "bin/git").unlink()
        shutil.rmtree(self.deploy, ignore_errors=True)
        self.showquota(self.quota_row(iu="9.16M"))
        rc, out = self.run_l("deploy")
        self.assertEqual(rc, 6, out)
        self.assertIn("inodes 9203750 of 9200000: over", out)
        self.assertFalse(self.deploy.exists())

    def test_every_mode_stops_on_other_folders_or_a_sparse_index(self):
        """git status is clean in both cases, so only cone_ok can see them"""
        self.deployed()
        git(self.deploy, "sparse-checkout", "add", "outside/deep")
        self.assertEqual(git(self.deploy, "status", "--porcelain").stdout, "")
        for mode in ("queue", "pilot", "submit", "submit-fallback"):
            with self.subTest(mode=mode):
                rc, out = self.run_l(mode)
                self.assertEqual(rc, 9, out)
                self.assertIn("STOP: the deploy's folders are not the CONE list", out)
        git(self.deploy, "sparse-checkout", "set", "--cone", "--sparse-index", *mk.CONE)
        self.assertEqual(git(self.deploy, "status", "--porcelain").stdout, "")
        rc, out = self.run_l("queue")
        self.assertEqual(rc, 9, out)
        self.assertIn("STOP: the deploy has a sparse index [true]", out)
        self.assertEqual(self.ids(), [])

    def test_the_cone_holds_every_bound_file_and_every_record_the_queue_reads(self):
        parents = {"/".join(c.split("/")[:i]) for c in mk.CONE for i in range(len(c.split("/")) + 1)}
        for rel in list(mk.BOUND) + list(self.queue_inputs):
            d = rel.rpartition("/")[0]
            self.assertTrue(d in parents or any(d.startswith(c + "/") for c in mk.CONE), "a file outside the cone")

    def test_deploy_stops_on_a_failed_ignored_status(self):
        """the porcelain_ignored count takes git's status first: a failed `status --ignored` STOPs, never prints 0"""
        real = shutil.which("git", path="/usr/bin:/bin")
        self.stub("bin/git", f'for a in "$@"; do [ "$a" = --ignored ] && {{ echo boom >&2; exit 128; }}; done\n'
                             f'exec {real} "$@"')
        rc, out = self.run_l("deploy")
        self.assertEqual(rc, 9, out)
        self.assertIn("STOP: git status --ignored in the deploy", out)
        self.assertNotIn("porcelain_ignored=", out)
        self.assertNotIn("DEPLOY-OK", out)

    def test_deploy_refuses_an_existing_deploy_and_leaves_an_existing_root_alone(self):
        """T1-EXIT-1224: the rest of the chain needs a new deploy beside the root that is there"""
        self.deploy.mkdir()
        rc, out = self.run_l("deploy")
        self.assertEqual(rc, 3, out)
        self.assertIn(f"STOP: {self.deploy} exists", out)
        self.deploy.rmdir()
        (self.out / "log-prep").mkdir(parents=True)
        (self.out / "log-prep/DONE").write_text("x")
        was = self.state(self.out)
        self.deployed()
        self.assertEqual(self.state(self.out), was)

    def test_deploy_refuses_m_off_main_and_changed_bytes(self):
        git(self.src, "checkout", "-q", "-b", "side")
        (self.src / "nd-unfolding/sbatch_fs4_t1.sh").write_text("changed\n")
        git(self.src, "commit", "-qam", "side")
        side = git(self.src, "rev-parse", "HEAD").stdout.strip()
        git(self.src, "checkout", "-q", "main")
        try:
            rc, out = self.run_l("deploy", side)
            self.assertEqual(rc, 9, out)
            self.assertIn("M is not on origin/main", out)
            shutil.rmtree(self.deploy)
            git(self.src, "merge", "-q", "--ff-only", "side")
            rc, out = self.run_l("deploy", side)
            self.assertEqual(rc, 9, out)
            self.assertIn("the bound files differ", out)
        finally:
            git(self.src, "reset", "-q", "--hard", self.m)

    def test_usage_step_and_inside_a_job(self):
        for mode, m, step, want in (("smoke", self.m, "", "unknown mode"), ("full", self.m, "", "unknown mode"),
                                    ("deploy", "x" * 40, "", "M is not 40 hex"),
                                    ("deploy", self.m, "21", "mode deploy takes no STEP_LEFT and no RUN_TL"),
                                    ("queue", self.m, "21", "mode queue takes no STEP_LEFT and no RUN_TL"),
                                    ("submit", self.m, "", "STEP_LEFT [] is not a decimal in (0, 40]"),
                                    ("submit", self.m, "0", "is not a decimal in (0, 40]"),
                                    ("submit", self.m, "0.0", "is not a decimal in (0, 40]"),
                                    ("submit", self.m, "40.01", "is not a decimal in (0, 40]"),
                                    ("submit", self.m, "41", "is not a decimal in (0, 40]"),
                                    ("submit", self.m, "100", "is not a decimal in (0, 40]"),
                                    ("submit", self.m, "1e1", "is not a decimal in (0, 40]"),
                                    ("submit", self.m, "-1", "is not a decimal in (0, 40]"),
                                    ("submit", self.m, "21.12345", "is not a decimal in (0, 40]"),
                                    ("submit-fallback", self.m, "x", "is not a decimal in (0, 40]")):
            with self.subTest(mode=mode, step=step):
                rc, out = self.run_l(mode, m, step=step)
                self.assertEqual(rc, 2, out)
                self.assertIn(want, out)
                self.assertFalse((self.d / "sacct-argv").exists(), "usage refuses before sacct")
        for step in ("40", "0.0001"):
            with self.subTest(step=step):
                rc, out = self.run_l("submit", step=step)
                self.assertNotEqual(rc, 2, out)
        for mode, step, tl, want in (("pilot", "21", "", "mode pilot takes no STEP_LEFT and no RUN_TL"),
                                     ("pilot-clean", "21", "", "mode pilot-clean takes no STEP_LEFT and no RUN_TL"),
                                     ("submit", "21", "", "RUN_TL [] is not 00:45:00"),
                                     ("submit", "21", "01:00:00", "RUN_TL [01:00:00] is not 00:45:00"),
                                     ("submit", "21", "00:50:00", "RUN_TL [00:50:00] is not"),
                                     ("submit-fallback", "21", "1:00:00", "RUN_TL [1:00:00] is not")):
            with self.subTest(mode=mode, tl=tl):
                rc, out = self.run_l(mode, step=step, tl=tl)
                self.assertEqual(rc, 2, out)
                self.assertIn(want, out)
        env = dict(os.environ, SLURM_JOB_ID="1", PATH=f"{self.d}/bin:/usr/bin:/bin")
        r = subprocess.run(["bash", "-s", "deploy", self.m], stdin=open(self.login), capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 3)
        self.assertIn("inside a job", r.stdout)

    # queue
    def test_queue(self):
        self.deployed()
        rc, out = self.run_l("queue")
        self.assertEqual(rc, 0, out)
        self.assertIn(f"queue: the 60 queue files at {self.out} are OK against the deploy's sums", out)
        self.assertIn("pins: 2 input files ok", out)
        self.assertIn(f"QUEUE-OK M={self.m}", out)

    def test_a_child_that_reads_stdin_cannot_eat_the_script(self):
        """bash -s reads the script from stdin: a child reading stdin would end the run early with rc 0 unless the body
        is parsed whole first (the { ...; exit; } group) and children get /dev/null"""
        self.deployed()
        self.stub("bin/qbash", f'cat > "$D/qbash-stdin"; mkdir -p "$7" && cp {self.queue}/* "$7"/')
        rc, out = self.run_l("queue")
        self.assertEqual(rc, 0, out)
        self.assertIn("QUEUE-OK", out)
        self.assertEqual((self.d / "qbash-stdin").read_bytes(), b"")

    def test_queue_refusals(self):
        rc, out = self.run_l("queue")
        self.assertEqual(rc, 9, out)
        self.assertIn("no deploy", out)
        self.deployed()
        self.out.mkdir()
        rc, out = self.run_l("queue")
        self.assertEqual((rc, "exists" in out), (3, True), out)
        self.out.rmdir()
        self.stub("bin/qbash", "exit 7")
        rc, out = self.run_l("queue")
        self.assertEqual((rc, "fs4_t1_queue.py rc 7" in out), (4, True), out)
        shutil.rmtree(self.out, ignore_errors=True)
        self.stub("bin/qbash", f'mkdir -p "$7" && cp {self.queue}/* "$7"/ && echo x >> "$7/prep.tsv"')
        rc, out = self.run_l("queue")
        self.assertEqual((rc, "queue sums" in out), (4, True), out)
        shutil.rmtree(self.out)
        self.stub("bin/qbash", f'mkdir -p "$7" && cp {self.queue}/* "$7"/')
        self.inputs["BKG"][0].write_bytes(b"other")
        rc, out = self.run_l("queue")
        self.assertEqual((rc, "MISMATCH" in out), (4, True), out)

    def test_a_dirty_deploy_is_refused_in_every_later_mode(self):
        self.queued()
        (self.deploy / "untracked").write_text("x")
        for mode in ("pilot", "submit", "submit-fallback"):
            rc, out = self.run_l(mode)
            self.assertEqual((rc, "the deploy is not clean" in out), (9, True), out)
        self.assertEqual(self.ids(), [])

    def test_a_deploy_moved_off_m_is_refused(self):
        """a child commit of M with the same bytes and a clean tree: only the HEAD == M check sees it"""
        self.queued()
        git(self.deploy, "commit", "-q", "--allow-empty", "-m", "moved")
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "not M" in out), (9, True), out)

    def test_a_queue_sums_file_of_another_length_is_refused(self):
        """an M whose fs4_t1_queue.sha256 lists 59 files, bound consistently: the length check refuses it first"""
        (self.d / "m2").mkdir()
        src, _ = bound_repo(self.d / "m2")
        q = src / "nd-unfolding/fs4_t1_queue.sha256"
        rows = q.read_bytes().splitlines(keepends=True)
        self.assertEqual(len(rows), 60)
        q.write_bytes(b"".join(rows[:-1]))
        git(src, "commit", "-q", "-am", "59 rows")
        m2 = git(src, "rev-parse", "HEAD").stdout.strip()
        text = re.sub(r"^[0-9a-f]{64}(  nd-unfolding/fs4_t1_queue\.sha256)$", lambda x: sha(q.read_bytes()) + x.group(1),
                      self.login.read_text(), flags=re.M)
        self.login.write_text(rewrite_block(text, dict(URL=str(src))))
        rc, out = self.run_l("deploy", m2)
        self.assertEqual(rc, 0, out)
        rc, out = self.run_l("queue", m2)
        self.assertEqual(rc, 4, out)
        self.assertIn("fs4_t1_queue.sha256 lists 59 files, not 60", out)

    # submit: the main chain
    @staticmethod
    def run_nodes():
        """{run job: its nodes}, from the queue's committed file list at M: one job-<k>-node-<i>.tsv per node"""
        names = [ln.split()[1] for ln in mk.m_blob("nd-unfolding/fs4_t1_queue.sha256").decode().splitlines()]
        nodes = [m[1] for m in (re.fullmatch(r"job-(\w+)-node-[0-9]+\.tsv", n) for n in names) if m]
        return {k: nodes.count(k) for k in dict.fromkeys(nodes)}

    def expected_argv(self, jid, dep):
        """each line of the chain (t1-code README "The sbatch lines the chain plan must carry", errata 6 and 8). A run
        job's nodes are the queue's; its cap is 0.6 node-h a node"""
        tl, nodes = "00:45:00", self.run_nodes()
        self.assertEqual(nodes, {"0": 10, "1": 10, "2": 10, "3": 8, "fallback": 5})
        caps = {k: f"{0.6 * n:.1f}" for k, n in nodes.items()}
        D, M, O, J = str(self.deploy), self.m, str(self.out), f"{self.deploy}/nd-unfolding/sbatch_fs4_t1.sh"
        sb = ["-A", "m3246_g", "-C", "gpu", "--gpus-per-node=4", "--exclusive", "--no-requeue"]
        rows = {"fs4t1_prep": (["-N", "8", "-q", "debug", "--time=00:30:00"], ["prep", D, M, O, "2.4", STEP])}
        for k in range(4):
            rows[f"fs4t1_run_{k}"] = (["-N", str(nodes[str(k)]), "-q", "regular", f"--time={tl}"],
                                      ["run", D, M, O, caps[str(k)], STEP, str(k), tl])
        rows["fs4t1_readout_main"] = (["-N", "1", "-q", "debug", "--time=00:30:00"],
                                      ["readout", D, M, O, "0.1", STEP, "main", str(self.t0), login_value("T0M_SHA"),
                                       login_value("T0R_SHA")])
        rows["fs4t1_run_fallback"] = (["-N", str(nodes["fallback"]), "-q", "regular", f"--time={tl}"],
                                      ["run", D, M, O, caps["fallback"], STEP, "fallback", tl])
        rows["fs4t1_readout_fallback"] = (["-N", "1", "-q", "debug", "--time=00:30:00"],
                                          ["readout", D, M, O, "0.1", STEP, "fallback", str(self.t0),
                                           login_value("T0M_SHA"), login_value("T0R_SHA")])
        shape, args = rows[jid]
        deps = [] if dep is None else [f"--dependency=afterok:{dep}", "--kill-on-invalid-dep=yes"]
        return sb + shape + [f"--job-name={jid}"] + deps + [f"--output={O}/%x_%j.out", J] + args

    def test_submit_sends_the_six_line_chain_each_afterok_on_the_one_before(self):
        self.queued()
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ids(), [5001, 5002, 5003, 5004, 5005, 5006])
        for i, (jid, jn) in enumerate(zip(self.ids(), MAIN_JOBS)):
            with self.subTest(job=jn):
                self.assertEqual(self.argv(jid), self.expected_argv(jn, None if i == 0 else jid - 1))
                dep = "(null)" if i == 0 else f"afterok:{jid - 1}(unfulfilled)"
                self.assertIn(f"SUBMITTED JobId={jid} JobName={jn} Account=m3246_g ", out)
                self.assertIn(f" Features=gpu&a100 Dependency={dep}\n", out)
        self.assertIn("SUBMITTED JobId=5001 JobName=fs4t1_prep Account=m3246_g QOS=gpu_debug NumNodes=8-8 "
                      "TimeLimit=00:30:00 Features=gpu&a100 Dependency=(null)", out)
        self.assertIn("SUBMITTED JobId=5004 JobName=fs4t1_run_2 Account=m3246_g QOS=gpu_regular NumNodes=10-10 "
                      "TimeLimit=00:45:00 Features=gpu&a100 Dependency=afterok:5003(unfulfilled)", out)
        self.assertIn("SUBMITTED JobId=5005 JobName=fs4t1_run_3 Account=m3246_g QOS=gpu_regular NumNodes=8-8 ", out)
        self.assertIn("SUBMITTED JobId=5006 JobName=fs4t1_readout_main Account=m3246_g QOS=gpu_debug NumNodes=1-1 ", out)
        self.assertIn(f"SUBMIT-OK M={self.m} jobs=5001 5002 5003 5004 5005 5006", out)
        self.assertEqual(self.cancelled(), [])
        for jid in self.ids():
            env = dict(l.split("=", 1) for l in (self.d / f"sbatch-env-{jid}").read_text().splitlines() if "=" in l)
            self.assertEqual(env.get("HOME"), str(self.d))
            self.assertEqual(env.get("T0_LANES"), "8", "8 lanes per node through env -i (erratum 6)")
            want = {"HOME", "PATH", "T0_LANES"} | (set(ONE_THREAD) if jid == 5006 else set())
            self.assertEqual(set(env) - {"PWD", "SHLVL", "_", "OLDPWD"}, want, "the readout alone gets the thread settings")
        self.assertIn("pins: 4 input files ok", out)
        self.assertLess(out.index("pins: 4 input files ok"), out.index("Submitted batch job"))

    # the pilot
    def test_the_pilot_is_one_job_and_needs_no_queue(self):
        self.deployed()
        rc, out = self.run_l("pilot")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ids(), [5001])
        self.assertEqual(self.argv(5001), ["-A", "m3246_g", "-C", "gpu", "--gpus-per-node=4", "--exclusive", "--no-requeue", "-N", "1",
                                           "-q", "regular", "--time=01:15:00", "--job-name=fs4t1_pilot", f"--output={self.pilot}_%j.out",
                                           f"{self.deploy}/nd-unfolding/sbatch_fs4_t1_pilot.sh", str(self.deploy), self.m, str(self.pilot)])
        env = dict(l.split("=", 1) for l in (self.d / "sbatch-env-5001").read_text().splitlines() if "=" in l)
        self.assertEqual(set(env) - {"PWD", "SHLVL", "_", "OLDPWD"}, {"HOME", "PATH", "T0_LANES"},
                         "env -i: no FS4_PILOT_* or STAB_TIME_BIN reaches the job")
        self.assertIn("SUBMITTED JobId=5001 JobName=fs4t1_pilot Account=m3246_g QOS=gpu_regular NumNodes=1-1 TimeLimit=01:15:00 ", out)
        self.assertIn(f"PILOT-OK M={self.m} jobs=5001", out)
        self.assertFalse(self.out.exists(), "nothing at the rerun's root")

    def test_pilot_refusals_before_any_sbatch(self):
        rc, out = self.run_l("pilot")
        self.assertEqual((rc, "no deploy" in out), (9, True), out)
        self.deployed()
        for p in (self.pilot, Path(f"{self.pilot}_4260.out")):
            p.mkdir()
            rc, out = self.run_l("pilot")
            self.assertEqual((rc, "the pilot runs once" in out), (3, True), out)
            p.rmdir()
        (self.d / "squeue-out").write_text("99 fs4t1_pilot\n")
        rc, out = self.run_l("pilot")
        self.assertEqual((rc, "already queued" in out), (3, True), out)
        (self.d / "squeue-out").unlink()
        self.showquota(self.quota_row(iu="9.17M"))
        rc, out = self.run_l("pilot")
        self.assertEqual(rc, 6, out)
        self.showquota(REAL_SHOWQUOTA.read_text())
        self.inputs["NPZ"][0].write_bytes(b"other")
        rc, out = self.run_l("pilot")
        self.assertEqual((rc, "MISMATCH" in out), (4, True), out)
        self.assertEqual(self.ids(), [])

    def test_a_killed_pilots_products_are_deleted_and_nothing_else(self):
        files = ("records/rows.tsv", "products/runs/a.npz", "products/runs/b.npz", "logs/a.log")
        for f in files:
            (self.pilot / f).parent.mkdir(parents=True, exist_ok=True)
            (self.pilot / f).write_text(f)
        (self.d / "aside").write_text("x")
        (self.pilot / "products/link").symlink_to(self.d / "aside")
        (self.d / "squeue-out").write_text("99 fs4t1_pilot\n")
        rc, out = self.run_l("pilot-clean")
        self.assertEqual((rc, "already queued" in out), (3, True), out)
        self.assertTrue((self.pilot / files[1]).is_file(), "nothing is deleted while the job is there")
        (self.d / "squeue-out").unlink()
        first = "63735228|fs4t1_pilot|FAILED\n"  # the first pilot's row is there too, and never counts
        for rows, want in (("", "0 0"), (first, "0 0"), (first + "7|fs4t1_pilot|RUNNING\n", "1 1"), ("7|fs4t1_pilot|COMPLETING\n", "1 1"),
                           ("7|fs4t1_pilot|FAILED\n8|fs4t1_pilot|NODE_FAIL\n", "2 0"), ("7|fs4t1_run_0|FAILED\n", "0 0")):
            with self.subTest(rows=rows):
                (self.d / "sacct-out").write_text(rows)
                rc, out = self.run_l("pilot-clean")
                self.assertEqual(rc, 3, out)
                self.assertIn(f"exactly one fs4t1_pilot job after 63735228, ended (jobs, not ended: {want})", out)
                self.assertTrue((self.pilot / files[1]).is_file())
        (self.d / "sacct-out").write_text(first + "6|fs4t1_prep|COMPLETED\n7|fs4t1_pilot|NODE_FAIL\n")
        rc, out = self.run_l("pilot-clean")
        self.assertEqual(rc, 0, out)
        self.assertIn(f"PILOT-CLEAN-OK deleted {self.pilot}/products unread (2 files); logs/ not touched", out)
        self.assertEqual(sorted(str(p.relative_to(self.pilot)) for p in self.pilot.rglob("*") if p.is_file()), ["logs/a.log", "records/rows.tsv"])
        self.assertTrue((self.d / "aside").is_file())
        rc, out = self.run_l("pilot-clean")
        self.assertEqual((rc, "nothing to delete" in out), (3, True), out)
        (self.d / "other").mkdir()
        (self.d / "other/keep").write_text("x")
        (self.pilot / "products").symlink_to(self.d / "other")
        self.assertEqual(self.run_l("pilot-clean")[0], 3)
        (self.pilot / "products").unlink()
        self.pilot.rename(self.d / "elsewhere")
        (self.d / "elsewhere/products").mkdir()
        self.pilot.symlink_to(self.d / "elsewhere")
        rc, out = self.run_l("pilot-clean")
        self.assertEqual((rc, "is not a pilot's directory" in out), (3, True), out)
        self.assertTrue((self.d / "elsewhere/products").is_dir() and (self.d / "other/keep").is_file())

    def test_a_pilot_mismatch_cancels_it(self):
        self.deployed()
        self.override("fs4t1_pilot", TimeLimit="00:45:00")
        rc, out = self.run_l("pilot")
        self.assertEqual((rc, self.cancelled()), (5, ["5001"]), out)

    # the 121 at-risk scratch files
    def test_every_missing_or_changed_at_risk_file_is_named_before_any_sbatch(self):
        self.queued()
        names = list(AT_RISK)
        before = {n: (self.ps / n).stat().st_atime_ns for n in names}
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 0, out)
        self.assertIn("at-risk files: 121 of 121 at the receipt sha256", out)
        self.assertLess(out.index("at-risk files:"), out.index("Submitted batch job"))
        self.assertEqual({n: (self.ps / n).stat().st_atime_ns for n in names}, before, "the check renews no access time")
        self.clear()
        (self.ps / names[0]).unlink()
        (self.ps / names[60]).write_bytes(b"changed")
        (self.ps / names[120]).unlink()
        (self.ps / names[120]).symlink_to(self.ps / names[119])
        for mode in ("submit", "submit-fallback"):
            with self.subTest(mode=mode):
                if mode == "submit-fallback":
                    self.main_done()
                rc, out = self.run_l(mode)
                self.assertEqual(rc, 4, out)
                self.assertIn(f"MISSING\t{names[0]}\n", out)
                self.assertIn(f"DIFFERENT\t{names[60]}\n", out)
                self.assertIn(f"UNREADABLE (ELOOP)\t{names[120]}\n", out)
                self.assertIn("at-risk files: 118 of 121 at the receipt sha256", out)
                self.assertIn("the put-back step has its own GO", out)
                self.assertEqual(self.ids(), [])

    def test_kill_on_invalid_dep_is_on_exactly_the_six_afterok_lines(self):
        """LR's ruling 1a (2026-12-20): --kill-on-invalid-dep=yes on runs 0-3, readout_main and readout_fallback, each
        right after its --dependency, and on no other line (prep and run_fallback have no dependency)"""
        self.queued()
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 0, out)
        self.main_done()
        rc, out = self.run_l("submit-fallback")
        self.assertEqual(rc, 0, out)
        argvs = {a[next(i for i, x in enumerate(a) if x.startswith("--job-name="))][11:]: a
                 for a in (self.argv(j) for j in self.ids())}
        self.assertEqual(sorted(argvs), sorted(MAIN_JOBS + FB_JOBS))
        flagged = sorted(jn for jn, a in argvs.items() if "--kill-on-invalid-dep=yes" in a)
        self.assertEqual(flagged, sorted(["fs4t1_run_0", "fs4t1_run_1", "fs4t1_run_2", "fs4t1_run_3", "fs4t1_readout_main",
                                          "fs4t1_readout_fallback"]))
        for jn, a in argvs.items():
            with self.subTest(job=jn):
                self.assertLessEqual(a.count("--kill-on-invalid-dep=yes"), 1)
                deps = [i for i, x in enumerate(a) if x.startswith("--dependency=")]
                if jn in flagged:
                    self.assertEqual(a[deps[0] + 1], "--kill-on-invalid-dep=yes")
                else:
                    self.assertEqual(deps, [])

    def test_the_chains_node_hours_are_the_rulings(self):
        """erratum 8, section 5: the TimeLimit bound is 33.0 node-h for prep, the 38 run nodes and the readout; with 5.10 and
        0.29 already charged and the second pilot's 1.25 that is 39.64, within 40. The caps leave 240 s before T0"""
        src = LOGIN.read_text()
        self.assertIn("CAP_PREP=2.4; CAP_READ=0.1; CAP_RUN=6.0; CAP_RUN3=4.8; CAP_FB=3.0\n", src)
        self.assertIn("RUN_Q=regular; RUN_QRE=gpu_regular\n", src)
        self.assertIn("DBG_Q=debug; DBG_QRE=gpu_debug; DBG_TL=00:30:00\n", src)
        nodes = self.run_nodes()
        main = 8 * 0.5 + sum(nodes[str(k)] for k in range(4)) * 0.75 + 1 * 0.5
        self.assertEqual(main, 33.0)
        self.assertAlmostEqual(5.10 + 0.29 + 1.25 + main, 39.64)
        self.assertIn("s <= 40) }", src)
        self.assertAlmostEqual(0.75 * 3600 - 300 - 0.6 * 3600, 240)

    def test_a_mismatch_at_any_job_cancels_every_job_of_this_connect_newest_first(self):
        """LR's ruling 2: a readback mismatch on job k scancels jobs k, k-1, ..., 1 (newest first), then STOPs; nothing
        after job k is submitted"""
        self.queued()
        for k, jn in enumerate(MAIN_JOBS, start=1):
            with self.subTest(job=jn):
                self.clear()
                self.override(jn, QOS="gpu_debug_preempt")
                rc, out = self.run_l("submit")
                self.assertEqual(rc, 5, out)
                self.assertEqual(self.ids(), list(range(5001, 5001 + k)))
                self.assertEqual(self.cancelled(), [str(5000 + i) for i in range(k, 0, -1)])
                self.assertIn(f"Slurm's readback of {5000 + k} is not {jn} ", out)
                self.assertIn("cancelled " + " ".join(str(5000 + i) for i in range(1, k + 1)), out)
                self.assertNotIn("SUBMIT-OK", out)

    def test_each_readback_field_is_checked(self):
        self.queued()
        cases = [("JobName", "fs4t1_run_1x"), ("Account", "m3246"), ("QOS", "gpu_debug"), ("QOS", "regular"),
                 ("QOS", "gpu_regular_1"), ("NumNodes", "8-8"), ("NumNodes", "10-11"), ("NumNodes", "100"),
                 ("TimeLimit", "00:30:00"), ("TimeLimit", "01:10:00"), ("Features", "cpu"), ("Features", "gpu&cpu"),
                 ("Features", "gpu&a100x"), ("Dependency", "(null)"), ("Dependency", "afterok:5001(unfulfilled)"),
                 ("Dependency", "afterany:5002(unfulfilled)"), ("Dependency", "afterok:5002(failed)"),
                 ("Dependency", "afterok:5002(unfulfilled),afterok:9(unfulfilled)"), ("Dependency", "afterok:50021"),
                 ("JobId", "5099"), ("Dependency", "__drop"), ("Features", "__drop"), ("__rc", "42")]
        for k, v in cases:
            with self.subTest(field=k, value=v):
                self.clear()
                self.override("fs4t1_run_1", **{k: v})
                rc, out = self.run_l("submit")
                self.assertEqual(rc, 5, out)
                self.assertEqual(self.cancelled(), ["5003", "5002", "5001"])

    def test_the_dependency_forms_slurm_prints_pass(self):
        """afterok:<id>(unfulfilled) (the committed Perlmutter form), afterok:<id>(fulfilled) and afterok:<id> alone"""
        real = REAL_DEPS.read_text()
        self.assertRegex(real, r"(?m)\bDependency=afterok:[0-9]+\(unfulfilled\)(\s|$)")
        self.assertRegex(real, r"(?m)\bDependency=\(null\)(\s|$)")
        self.queued()
        for v in ("afterok:5002(unfulfilled)", "afterok:5002(fulfilled)", "afterok:5002"):
            with self.subTest(dep=v):
                self.clear()
                self.override("fs4t1_run_1", Dependency=v)
                rc, out = self.run_l("submit")
                self.assertEqual(rc, 0, out)

    def test_perlmutters_real_readback_passes(self):
        """T0 FULL's committed readback (job 63514793), its seven lines verbatim but for the job id, name and
        TimeLimit, with a Dependency line of the committed Perlmutter form, is accepted for run 3, which has its 8 nodes"""
        lines = REAL_READBACK.read_text().splitlines()
        real = [l for l in lines if re.match(r"^(JobId|JobName|Account|QOS|NumNodes|TimeLimit|Features)=", l)]
        self.assertEqual(len(real), 7, real)
        self.assertIn("NumNodes=8-8", real)
        self.assertIn("Features=gpu&a100", real)
        self.assertIn("QOS=gpu_regular", real)
        dep = re.search(r"\bDependency=afterok:([0-9]+)\(unfulfilled\)", REAL_DEPS.read_text()).group(0)
        raw = (" ".join(real).replace("JobId=63514793", "JobId={id}").replace("fs4_t0_full", "fs4t1_run_3")
               .replace("TimeLimit=01:10:00", "TimeLimit=00:45:00") + " " + re.sub(r"[0-9]+", "5004", dep, count=1)
               + " ClusterFeatures=x")
        self.queued()
        self.override("fs4t1_run_3", __raw=raw)
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 0, out)
        self.assertIn("SUBMITTED JobId=5005 JobName=fs4t1_run_3 Account=m3246_g QOS=gpu_regular NumNodes=8-8 "
                      "TimeLimit=00:45:00 Features=gpu&a100 Dependency=afterok:5004(unfulfilled)", out)

    def test_a_doubled_or_hidden_field_cancels(self):
        self.queued()
        good = "JobId={id} JobName=fs4t1_run_0 Account=m3246_g QOS=gpu_regular NumNodes=10 TimeLimit=00:45:00 Features=gpu"
        for name, raw in (("a doubled Dependency", good + " Dependency=afterok:5001 Dependency=(null)"),
                          ("a doubled JobName", good + " Dependency=afterok:5001 JobName=fs4t1_run_0"),
                          ("no Dependency", good),
                          ("Dependency inside another token", good + " XDependency=afterok:5001"),
                          ("a NUL inside Features", good.replace("Features=gpu", "Features=gpu&\0a100") + " Dependency=afterok:5001")):
            with self.subTest(case=name):
                self.clear()
                self.override("fs4t1_run_0", __raw=raw)
                rc, out = self.run_l("submit")
                self.assertEqual((rc, "cancelled 5001 5002" in out), (5, True), out)
                self.assertEqual(self.cancelled(), ["5002", "5001"])

    def test_a_field_only_on_scontrols_stderr_cancels(self):
        """scontrol's stdout alone is parsed: Features printed only on stderr is a missing field"""
        self.queued()
        self.override("fs4t1_run_0", Features="__drop", __stderr="Features=gpu&a100")
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "cancelled 5001 5002" in out), (5, True), out)
        self.assertIn("scontrol stderr:", out)

    def test_no_job_id_midway_cancels_the_earlier_jobs(self):
        self.queued()
        (self.d / "sbatch-fail-3").write_text("")
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 5, out)
        self.assertIn("no job id from sbatch for fs4t1_run_1", out)
        self.assertEqual(self.cancelled(), ["5002", "5001"])
        self.assertEqual(self.ids(), [5001, 5002, 5003])

    def test_a_job_made_without_an_id_is_found_by_name_and_cancelled(self):
        """infra-247's read F1: sbatch made run 1 but printed no id (rc 1): squeue by name finds it, and it is cancelled
        first, then the two earlier jobs"""
        self.queued()
        (self.d / "sbatch-fail-3").write_text("")
        self.stub("bin/squeue", 'case " $* " in *" -n fs4t1_run_1 "*) echo 7777;; esac; exit 0')
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 5, out)
        self.assertEqual(self.cancelled(), ["7777", "5002", "5001"])
        self.assertIn("no job id from sbatch for fs4t1_run_1 (rc 1); squeue by name: 7777", out)
        self.stub("bin/squeue", 'case " $* " in *" -n "*) exit 2;; esac; exit 0')
        self.clear()
        (self.d / "sbatch-fail-1").write_text("")
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 5, out)
        self.assertIn("squeue failed: a fs4t1_prep job may exist", out)

    def test_a_client_gone_mid_chain_does_not_stop_the_readback_or_the_cancel(self):
        """infra-247's read F1: stdout is a pipe under ssh -T. The reader goes away after job 1's readback (sbatch 2
        waits for that); the login must still read back every job and, on run 2's mismatch, cancel all four, newest
        first. Without PIPE in submit's trap, bash dies at its next echo with jobs queued and nothing cancelled"""
        self.queued()
        self.stub("jbin/sbatch", 'n=0; [ -f "$D/sbatch-n" ] && n=$(< "$D/sbatch-n"); n=$((n + 1)); echo "$n" > "$D/sbatch-n"\n'
                                 'if [ "$n" = 2 ]; then for i in $(/usr/bin/seq 200); do [ -f "$D/closed" ] && break; /bin/sleep 0.1; done; fi\n'
                                 'id=$((5000 + n)); printf "%s\\n" "$@" > "$D/sbatch-argv-$id"\n'
                                 'echo "Submitted batch job $id"')
        self.override("fs4t1_run_2", TimeLimit="00:30:00")
        env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM")}
        env.update(PATH=f"{self.d}/bin:/usr/bin:/bin", TMPDIR=str(self.d))
        with open(self.login) as script, open(self.d / "stderr.txt", "w") as err:
            pr = subprocess.Popen(["bash", "-s", "submit", self.m, STEP, "00:45:00"], stdin=script, stdout=subprocess.PIPE, stderr=err,
                                  env=env)
            seen = b""
            while b"SUBMITTED JobId=5001 " not in seen:
                line = pr.stdout.readline()
                self.assertTrue(line, seen.decode()[-1500:] + (self.d / "stderr.txt").read_text()[-500:])
                seen += line
            pr.stdout.close()
            (self.d / "closed").write_text("")
            rc = pr.wait(timeout=120)
        self.assertEqual(rc, 5)
        self.assertEqual(self.ids(), [5001, 5002, 5003, 5004])
        self.assertEqual(self.cancelled(), ["5004", "5003", "5002", "5001"])

    def test_no_job_id_on_the_first_line_stops_with_nothing_to_cancel(self):
        self.queued()
        (self.d / "sbatch-fail-1").write_text("")
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 5, out)
        self.assertIn("no job id from sbatch for fs4t1_prep", out)
        self.assertEqual(self.cancelled(), [])

    def test_an_sbatch_that_fails_with_an_id_is_cancelled(self):
        self.queued()
        self.stub("jbin/sbatch", 'n=0; [ -f "$D/sbatch-n" ] && n=$(< "$D/sbatch-n"); n=$((n + 1)); echo "$n" > "$D/sbatch-n"\n'
                                 'id=$((5000 + n)); printf "%s\\n" "$@" > "$D/sbatch-argv-$id"\n'
                                 'echo "Submitted batch job $id"; [ "$n" = 2 ] && exit 1; exit 0')
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 5, out)
        self.assertEqual(self.cancelled(), ["5002", "5001"])

    def test_a_failed_scancel_is_reported_and_the_rest_are_still_cancelled(self):
        self.queued()
        self.override("fs4t1_run_2", TimeLimit="00:30:00")
        (self.d / "scancel-fail-5003").write_text("")
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 5, out)
        self.assertEqual(self.cancelled(), ["5004", "5003", "5002", "5001"])
        self.assertIn("scancel 5003 rc=1", out)
        self.assertIn("a scancel failed: a job may still be queued (submitted: 5001 5002 5003 5004)", out)
        self.assertNotIn("cancelled 5001", out)

    def test_an_inherited_nocasematch_cannot_make_the_readback_case_blind(self):
        self.queued()
        self.override("fs4t1_prep", QOS="GPU_DEBUG", Features="GPU&A100")
        rc, out = self.run_l("submit", extra_env={"BASHOPTS": "nocasematch"})
        self.assertEqual((rc, "cancelled 5001" in out), (5, True), out)
        self.assertEqual(self.cancelled(), ["5001"])

    def test_under_bash_e_the_chain_and_its_cancel_still_run(self):
        """every status in submit, cancel_all and quota_ok is taken in an if: bash -e changes nothing"""
        self.queued()
        self.stub("bin/squeue", '[ -f "$D/squeue-fail" ] && exit 3; exit 0')
        (self.d / "squeue-fail").write_text("")
        rc, out = self.run_l("submit", errexit=True)
        self.assertEqual(rc, 3, out)                       # none_queued's squeue failing is a STOP, before any sbatch
        self.assertIn("STOP: squeue", out)
        self.assertEqual(self.ids(), [])
        (self.d / "squeue-fail").unlink()
        rc, out = self.run_l("submit", errexit=True)
        self.assertEqual(rc, 0, out)
        self.clear()
        self.override("fs4t1_run_0", __rc="42")
        (self.d / "scancel-fail-5001").write_text("")
        rc, out = self.run_l("submit", errexit=True)
        self.assertEqual((rc, "a scancel failed" in out), (5, True), out)
        self.assertEqual(self.cancelled(), ["5002", "5001"])
        self.clear()
        self.showquota(REAL_SHOWQUOTA.read_text(), 1)
        rc, out = self.run_l("submit", errexit=True)
        self.assertEqual((rc, "showquota exited 1" in out), (6, True), out)
        self.assertEqual(self.ids(), [])

    def test_submit_needs_a_fresh_root(self):
        self.queued()
        for p in ("charge", "log-prep", "log-run-0", "log-run-1", "log-run-2", "log-run-3", "log-run-fallback", "log-readout-main",
                  "log-readout-fallback", "members.json", "read"):
            with self.subTest(p=p):
                (self.out / p).mkdir()
                rc, out = self.run_l("submit")
                self.assertEqual(rc, 3, out)
                self.assertIn(f"{self.out}/{p} exists: the main chain runs once, on a fresh root", out)
                self.assertEqual(self.ids(), [])
                (self.out / p).rmdir()

    def test_submit_refusals_before_any_sbatch(self):
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "no deploy" in out), (9, True), out)
        self.deployed()
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "no root" in out), (3, True), out)
        rc, out = self.run_l("queue")
        self.assertEqual(rc, 0, out)
        (self.d / "squeue-out").write_text("99 fs4t1_run_0\n")
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "an fs4t1_ job is already queued: 99 fs4t1_run_0" in out), (3, True), out)
        (self.d / "squeue-out").write_text("99 fs4_t0_full\n")
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 0, out)
        self.clear()
        (self.d / "squeue-out").unlink()
        (self.out / "prep.tsv").write_text("changed\n")
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "queue sums" in out), (4, True), out)
        self.assertEqual(self.ids(), [])

    def test_submit_checks_t0s_read_files(self):
        """the readout job's T0 pins: the login checks T0's two read/ files at the generated sha256 before any sbatch"""
        self.queued()
        p = self.t0 / mk.T0_READ[1]
        keep = p.read_bytes()
        p.write_bytes(keep + b" ")
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "MISMATCH" in out), (4, True), out)
        self.assertEqual(self.ids(), [])
        p.unlink()
        (self.d / "elsewhere.json").write_bytes(keep)
        p.symlink_to(self.d / "elsewhere.json")
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "STOP: input pins" in out), (4, True), out)
        self.assertEqual(self.ids(), [])

    # the quota gate: login_t0.sh's reading of the table, against absolute limits (the director, 2026-12-23)
    def test_the_quota_gate_passes_on_the_real_showquota_with_each_sets_need(self):
        self.queued()
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 0, out)
        self.assertIn("|    pscratch |   17.73TiB |    20.00TiB |", out)
        self.assertIn("pscratch after +3221225472 bytes and +12000 inodes, 30000 spare (one display unit added): "
                      "space 17.743 of 18.400 TiB, inodes 8792000 of 9200000: ok", out)
        self.assertLess(out.index("ok\n"), out.index("Submitted batch job"))
        self.clear()
        self.main_done()
        rc, out = self.run_l("submit-fallback")
        self.assertEqual(rc, 0, out)
        self.assertIn("pscratch after +536870912 bytes and +1500 inodes, 0 spare (one display unit added): "
                      "space 17.740 of 17.991 TiB, inodes 8751500 of 8991000: ok", out)

    def test_each_set_carries_its_own_need_and_limit(self):
        src = LOGIN.read_text()
        self.assertIn("MAIN_NEED_B=3221225472; MAIN_NEED_I=12000; FB_NEED_B=536870912; FB_NEED_I=1500\n", src)
        self.assertIn("DEPLOY_NEED_B=1610612736; DEPLOY_CAP=3750\n", src)
        self.assertEqual((3221225472, 536870912, 1610612736), (3 * 2**30, 2**29, 3 * 2**29))
        self.assertIn("T1_LIM=(20231013951078 9200000 30000); FB_LIM=(19781313695318 8991000 0) ", src)
        self.assertEqual((20231013951078, 19781313695318), (184 * 2**40 // 10, 17991 * 2**40 // 1000))
        self.assertEqual((19781313695318, 8991000), (90 * 1999 * 2**40 // 10**4, 90 * 999 * 10**4 // 100))   # the 90% rule's edge
        self.assertIn('quota_ok "$DEPLOY_NEED_B" "$DEPLOY_CAP" "${T1_LIM[@]}"\n  git -c core.hooksPath=/dev/null clone', src)
        self.assertIn('quota_ok "$FB_NEED_B" "$FB_NEED_I" "${T1_LIM[@]}"\n  none_queued\n  submit fs4t1_pilot', src)
        self.assertIn('quota_ok "$MAIN_NEED_B" "$MAIN_NEED_I" "${T1_LIM[@]}"\n  none_queued\n  submit fs4t1_prep', src)
        self.assertIn('quota_ok "$FB_NEED_B" "$FB_NEED_I" "${FB_LIM[@]}"\n  none_queued\n  submit fs4t1_run_fallback', src)
        self.assertIn('quota_ok "$MAIN_NEED_B" "$MAIN_NEED_I" "${T1_LIM[@]}"\n  none_queued\n  run_tail 1 2 3', src)
        self.assertIn("\nRD_NEED_B=104857600; RD_NEED_I=100\n", src)
        self.assertEqual(104857600, 100 * 2**20)
        self.assertIn('quota_ok "$RD_NEED_B" "$RD_NEED_I" "${T1_LIM[@]}"\n  none_queued\n  tie_ok\n  submit fs4t1_readout_main', src)
        self.assertEqual(len(re.findall(r"^ +quota_ok ", src, re.M)), 6)

    def edges(self, mode, cases):
        """each (figure, rc): the last printed figure that passes, and the next one"""
        for kw, want in cases:
            with self.subTest(mode=mode, **kw):
                self.clear()
                if mode == "deploy":
                    shutil.rmtree(self.deploy, ignore_errors=True)
                self.showquota(self.quota_row(**kw))
                rc, out = self.run_l(mode)
                self.assertEqual(rc, want, out)
                self.assertEqual("TiB, inodes" in out and ": over" in out, want == 6, out)
                if mode == "deploy":
                    self.assertEqual(self.deploy.exists(), want == 0)
                else:
                    self.assertEqual(bool(self.ids()), want == 0)

    def test_the_quota_gate_edges_are_exact(self):
        """used + one display unit + NEED + 30,000 spare <= 9,200,000 files, and used + one display unit + NEED <= 18.4 TiB
        (18841.6 GiB), inclusive; the fallback <= 8,991,000 files and 17.991 TiB (18422.784 GiB)"""
        self.edges("deploy", ((dict(iu="9166.24K"), 0), (dict(iu="9166.25K"), 6),
                              (dict(su="18840.08GiB"), 0), (dict(su="18840.09GiB"), 6)))
        self.showquota(REAL_SHOWQUOTA.read_text())
        shutil.rmtree(self.deploy, ignore_errors=True)
        self.queued()
        self.edges("pilot", ((dict(iu="9168.4K"), 0), (dict(iu="9168.5K"), 6),
                             (dict(su="18841.08GiB"), 0), (dict(su="18841.09GiB"), 6)))
        self.edges("submit", ((dict(iu="9157K"), 0), (dict(iu="9158K"), 6),
                              (dict(su="18838.58GiB"), 0), (dict(su="18838.59GiB"), 6)))
        self.main_done()
        self.edges("submit-fallback", ((dict(iu="8989.4K"), 0), (dict(iu="8989.5K"), 6),
                                       (dict(su="18422.27GiB"), 0), (dict(su="18422.28GiB"), 6)))

    def test_todays_figures_pass_for_the_three_steps_and_not_for_the_fallback(self):
        """9.10M files and 18.23 TiB, read by cov2d on 2026-12-23T02:13Z"""
        today = self.quota_row(su="18.23TiB", iu="9.10M")
        self.showquota(today)
        for mode in ("deploy", "queue", "pilot", "submit"):
            rc, out = self.run_l(mode)
            self.assertEqual(rc, 0, out)
            self.clear()
        self.main_done()
        rc, out = self.run_l("submit-fallback")
        self.assertEqual(rc, 6, out)
        self.assertEqual(self.ids(), [])

    def test_a_quota_under_the_one_the_limits_were_set_on_stops(self):
        self.queued()
        for kw in (dict(sq="19.99TiB"), dict(iq="9.99M"), dict(sq="19.00TiB", su="1.00TiB")):
            with self.subTest(**kw):
                self.showquota(self.quota_row(**kw))
                rc, out = self.run_l("submit")
                self.assertEqual(rc, 6, out)
                self.assertIn("quota is under 20 TiB or 10,000,000 files", out)
                self.assertEqual(self.ids(), [])

    def test_the_quota_gate_refuses_before_any_sbatch(self):
        real = REAL_SHOWQUOTA.read_text()
        row = next(l for l in real.splitlines() if "pscratch" in l)
        cases = [("space over (18.39TiB)", self.quota_row(su="18.39TiB"), 0, "over"),
                 ("inodes over (9.15M)", self.quota_row(iu="9.15M"), 0, "over"),
                 ("no pscratch row", real.replace(row + "\n", ""), 0, "0 pscratch rows, not 1"),
                 ("two pscratch rows", real.replace(row, row + "\n" + row), 0, "2 pscratch rows, not 1"),
                 ("showquota fails", real, 1, "showquota exited 1"),
                 ("an unknown unit", real.replace("17.73TiB", "17.73TB"), 0, "row not read"),
                 ("unknown units on both, percent agreeing (read5)",
                  real.replace("17.73TiB", " 17.73TB").replace("20.00TiB", " 20.00TB"), 0, "row not read"),
                 ("an unknown used unit at 0.0%, a known quota (read6: the qunit fallback passes it)",
                  real.replace("17.73TiB", " 17.73TB").replace("88.7%", " 0.0%"), 0, "row not read"),
                 ("an unread figure", real.replace("17.73TiB", "n/a"), 0, "row not read"),
                 ("a zero quota", real.replace("20.00TiB", "0.00TiB"), 0, "quota is under 20 TiB"),
                 # read4 (A2): structure, bytes, range and agreement
                 ("a malformed row (read4)", real.replace(row, "garbage|pscratch|1GiB|20GiB|nonsense|1K|100K"), 0,
                  "row not read"),
                 ("a row with a cell too many", real.replace(row, row + "   x |"), 0, "row not read"),
                 ("a malformed home row", real.replace("38.75GiB", "38.75 GiB"), 0, "table row not read: |        home"),
                 # read5 (A2): one contiguous table
                 ("the pscratch row moved above the table (read5)", row + "\n" + real.replace(row + "\n", ""), 0,
                  "table line outside its one table"),
                 ("a pscratch row copied after the table", real + row + "\n", 0, "table line outside its one table"),
                 ("no closing border and no final newline (read6)", real.rstrip("\n").rsplit("\n", 1)[0], 0,
                  "no closing border"),
                 ("a banner in place of the top border (read6)", "Quota report\n" + real.split("\n", 1)[1], 0,
                  "not between two border lines"),
                 ("an indented copy of the table with other pscratch figures (read6)",
                  real + "".join(" " + l + "\n" for l in real.replace("17.73TiB", "19.00TiB").replace("88.7%", "95.0%")
                                 .splitlines()), 0, "table line outside its one table"),
                 ("an indented stray pscratch row (read6)", real + "  " + row + "\n", 0, "table line outside its one table"),
                 ("a NUL on an unrelated line (read5)", real + "note\0\n", 0, "outside printable ASCII"),
                 ("a tab in a row", real.replace("|    pscratch |", "|\tpscratch |"), 0, "outside printable ASCII"),
                 ("no header", real.replace("| File system |", "| Filesystem  |"), 0, "no single header line"),
                 ("two headers", real.replace(row, real.splitlines()[1] + "\n" + row), 0, "no single header line"),
                 ("a NUL in a figure (read4)", real.replace("17.73TiB", "17.73T\0iB"), 0, "outside printable ASCII"),
                 ("a non-ASCII byte", real.replace("17.73TiB", "17.73Ti\u00df"), 0, "outside printable ASCII"),
                 ("a 16-digit figure (read4: float approves it)", real.replace("17.73TiB", "8999999892625816B"), 0,
                  "row not read"),
                 ("a 310-digit figure (read4: float overflows)", real.replace("17.73TiB", "9" * 310 + "B"), 0,
                  "row not read"),
                 ("five decimals", real.replace("17.73TiB", "17.73001TiB"), 0, "row not read"),
                 ("space percent 88.4% (first below the band)", real.replace("88.7%", "88.4%"), 0, "percents disagree"),
                 ("space percent 88.9% (first above the band)", real.replace("88.7%", "88.9%"), 0, "percents disagree"),
                 ("a percent that disagrees with its figures", real.replace("88.7%", "50.0%"), 0,
                  "percents disagree"),
                 ("an inode percent that disagrees", real.replace("87.4%", "8.7%"), 0, "percents disagree"),
                 ("more than 64 KiB", real + ("#" * 80 + "\n") * 820, 0, "more than 64 KiB")]
        self.queued()
        for name, text, rc_sq, words in cases:
            with self.subTest(case=name):
                self.showquota(text, rc_sq)
                rc, out = self.run_l("submit")
                self.assertEqual(rc, 6, out)
                self.assertIn(words, out)
                self.assertIn("STOP: ", out)
                self.assertEqual(self.ids(), [], "no sbatch after a quota STOP")

    def test_the_quota_gate_reads_the_table_from_either_stream_never_merged(self):
        """the director (2026-12-17): the receipts were captured 2>&1, so the table is accepted on stdout or on stderr
        alone; a banner naming pscratch and a warning line on the other stream pass. read6: the streams are captured
        apart, so a write on stderr cannot splice into a stdout cell; the table on both streams STOPs"""
        self.queued()
        real = REAL_SHOWQUOTA.read_text()
        (self.d / "showquota-out").write_text(real)
        for name, body in (("the table on stderr alone", 'cat "$D/showquota-out" >&2; exit 0'),
                           ("a warning on stderr after the table", 'cat "$D/showquota-out"; echo "a warning" >&2; exit 0'),
                           ("a banner naming pscratch (read5)",
                            'echo "Quota report for home and pscratch"; cat "$D/showquota-out"; exit 0')):
            with self.subTest(case=name):
                self.stub("bin/showquota", body)
                rc, out = self.run_l("submit")
                self.assertEqual(rc, 0, out)
                self.assertIn("space 17.743 of 18.400 TiB, inodes 8792000 of 9200000: ok", out)
                self.assertTrue(self.ids())
                self.clear()
        # read6's splice: stdout's row is 19.00TiB of 20.00TiB at 95% (over); a "0" and a "." written to stderr at the
        # right moments would make a merged capture read 200.00TiB at 9.5% (ok). Apart, stdout's own figures decide.
        text = self.quota_row(su="19.00TiB", sp="95%")
        r0 = text.index("|    pscratch |")
        k1 = text.index("20.00TiB", r0) + 2
        k2 = text.index("95%", r0) + 1
        for i, piece in enumerate((text[:k1], text[k1:k2], text[k2:])):
            (self.d / f"sq-{i}").write_text(piece)
        self.stub("bin/showquota", 'cat "$D/sq-0"; printf 0 >&2; cat "$D/sq-1"; printf . >&2; cat "$D/sq-2"; exit 0')
        self.clear()
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 6, out)
        self.assertIn("space 19.013 of 18.400 TiB", out)
        self.assertEqual(self.ids(), [])
        self.stub("bin/showquota", 'cat "$D/showquota-out"; cat "$D/showquota-out" >&2; exit 0')
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 6, out)
        self.assertIn("table lines on stdout and stderr, not exactly one stream", out)
        self.assertEqual(self.ids(), [])

    def test_the_space_percent_band_is_88_5_to_88_8_on_the_real_row(self):
        """read5 (A2): the agreement check's tightest values on the real row (17.73TiB of 20.00TiB, each +-0.01, the
        percent +-0.1): 88.5% and 88.8% pass; 88.4% and 88.9% stop (in test_the_quota_gate_refuses_before_any_sbatch)"""
        real = REAL_SHOWQUOTA.read_text()
        self.queued()
        for p in ("88.5%", "88.8%"):
            with self.subTest(percent=p):
                self.clear()
                self.showquota(real.replace("88.7%", p))
                rc, out = self.run_l("submit")
                self.assertEqual(rc, 0, out)

    def test_a_parser_that_prints_ok_and_fails_stops(self):
        """the gate is the parser's exit, not its words"""
        self.queued()
        w = self.d / "bin" / "npy"
        w.write_text(f'#!/bin/bash\ncase "$4" in */showquota.out) echo "space 1.000 of 18.400 TiB, inodes 1 of 9200000: ok";'
                     f' exit 2;; esac\nexec {sys.executable} "$@"\n')
        w.chmod(0o755)
        self.login.write_text(self.login.read_text().replace(f"NPY={sys.executable}\n", f"NPY={w}\n", 1))
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 6, out)
        self.assertIn("STOP: pscratch quota: space 1.000", out)
        self.assertEqual(self.ids(), [])

    # submit-fallback
    def test_submit_fallback_sends_its_pair(self):
        self.queued()
        self.main_done()
        rc, out = self.run_l("submit-fallback")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ids(), [5001, 5002])
        self.assertEqual(self.argv(5001), self.expected_argv("fs4t1_run_fallback", None))
        self.assertEqual(self.argv(5002), self.expected_argv("fs4t1_readout_fallback", 5001))
        self.assertIn("SUBMITTED JobId=5001 JobName=fs4t1_run_fallback Account=m3246_g QOS=gpu_regular NumNodes=5-5 "
                      "TimeLimit=00:45:00 Features=gpu&a100 Dependency=(null)", out)
        self.assertIn("SUBMITTED JobId=5002 JobName=fs4t1_readout_fallback Account=m3246_g QOS=gpu_debug NumNodes=1-1 "
                      "TimeLimit=00:30:00 Features=gpu&a100 Dependency=afterok:5001(unfulfilled)", out)
        self.assertIn(f"SUBMIT-FALLBACK-OK M={self.m} jobs=5001 5002", out)
        self.assertIn("pins: 4 input files ok", out)

    # T1-EXIT-1224: run job 1 of the first chain set aside, then the rest of the chain
    @staticmethod
    def state(top):
        """every file and folder below top: what a move, a write or a touch would change"""
        got = {}
        for p in sorted(top.rglob("*")):
            s = p.lstat()
            got[str(p.relative_to(top))] = (s.st_ino, s.st_mode) if p.is_dir() else (s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns)
        return got

    def rows_of(self, k):
        """[(task id, its product's path)] of run job k, from the real queue"""
        ids = [l.split("\t")[0] for l in (self.out / f"job-{k}.tsv").read_text().splitlines() if l and l[0] != "#"]
        of = {c[4]: c[5] for c in (l.split("\t") for l in (self.out / "products.tsv").read_text().splitlines() if l and l[0] != "#")}
        return [(i, of[i]) for i in ids]

    def product(self, rel, body, says=None):
        p = self.out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body)
        os.utime(p, (1, 2))
        p.with_name(p.name[:-4] + ".pfb.json").write_text(json.dumps({"product_sha256": says or sha(body)}))

    def stopped_chain(self):
        """the root as the first chain left it: prep and run_0 done, run_1 stopped, its last row cut off without a product"""
        self.queued()
        self.main_done(readout=None, runs=("prep", 0))
        (self.out / "charge/5001").unlink()
        for i in CHAIN1:
            (self.out / f"charge/{i}").write_text("")
        for i, rel in self.rows_of(0):
            self.product(rel, i.encode())
        self.r1 = self.rows_of(1)
        for i, rel in self.r1[:-1]:
            self.product(rel, i.encode())
        for f in ("node-0/STOP", "node-0/tasks/a.log", "FAILED"):
            (self.out / "log-run-1" / f).parent.mkdir(parents=True, exist_ok=True)
            (self.out / "log-run-1" / f).write_text(f)
        (self.d / "sacct-out").write_text("63796799|fs4t1_run_0|COMPLETED\n63796800|fs4t1_run_1|FAILED\n")
        self.aside = Path(f"{self.out}-aside")

    def test_aside_compares_and_moves_run_1_and_nothing_else(self):
        self.stopped_chain()
        (self.out / self.r1[0][1]).write_bytes(b"other bytes")                                           # DIFFERENT
        (self.out / (self.r1[1][1][:-4] + ".pfb.json")).unlink()                                         # NO-SIDECAR
        (self.out / self.r1[2][1]).unlink()                                                              # NO-PRODUCT
        (self.out / (self.r1[3][1][:-4] + ".pfb.json")).write_text("{")                                  # a sidecar that isn't JSON
        was = self.state(self.out)
        moved = {k for k in was if k == "log-run-1" or k.startswith("log-run-1/")}
        moved |= {q for _, rel in self.r1 for q in (rel, rel[:-4] + ".pfb.json") if q in was}
        atime = (self.out / self.r1[5][1]).stat().st_atime_ns
        rc, out = self.run_l("aside")
        self.assertEqual(rc, 0, out)
        n = len(self.r1)
        self.assertEqual(n, 50)
        self.assertIn(f"compared: DIFFERENT 2, NEITHER 1, NO-PRODUCT 1, NO-SIDECAR 1, SAME {n - 5}\n", out)
        self.assertIn(f"DIFFERENT\t{self.r1[0][0]}\t{sha(b'other bytes')}\t{sha(self.r1[0][0].encode())}\t{self.r1[0][1]}\n", out)
        self.assertIn(f"NEITHER\t{self.r1[-1][0]}\t-\t-\t", out)
        self.assertEqual(self.state(self.out), {k: v for k, v in was.items() if k not in moved}, "the rest of the root is as before")
        now = self.state(self.aside)
        self.assertEqual({k: now[k] for k in moved}, {k: was[k] for k in moved}, "the same files, renamed")
        self.assertEqual({k for k in now if k not in moved and not (self.aside / k).is_dir()}, {"LIST.tsv", "DONE"})
        self.assertEqual((self.aside / self.r1[5][1]).stat().st_atime_ns, atime, "comparing leaves the access time")
        self.assertIn("ASIDE-OK", out)
        self.assertIn("nothing deleted", out)
        lst = (self.aside / "LIST.tsv").read_text().splitlines()
        self.assertEqual({l.split("\t")[1] for l in lst if l.startswith("move\t")}, {k for k in moved if "/tasks" not in k and "/node" not in k and not k.endswith("FAILED")})
        rc, out = self.run_l("aside")
        self.assertEqual((rc, self.state(self.aside) == now), (3, True), "it runs once: " + out)

    def test_aside_refusals_move_nothing(self):
        self.stopped_chain()
        rel = self.r1[7][1]
        q, sacct = self.d / "squeue-out", self.d / "sacct-out"
        ok = sacct.read_text()
        put = lambda name, text="x": lambda: ((self.out / name).parent.mkdir(parents=True, exist_ok=True), (self.out / name).write_text(text))
        rm = lambda name: lambda: (self.out / name).unlink()
        cases = [("a job is queued", lambda: q.write_text("9 fs4t1_run_1\n"), q.unlink, "already queued"),
                 ("run_1 completed", lambda: sacct.write_text(ok.replace("FAILED", "COMPLETED")), lambda: sacct.write_text(ok), "not fs4t1_run_1|FAILED"),
                 ("no such job", lambda: sacct.write_text(""), lambda: sacct.write_text(ok), "not fs4t1_run_1|FAILED"),
                 ("run_1 is done", put("log-run-1/DONE"), rm("log-run-1/DONE"), "run job 1 is done"),
                 ("run_0 is not done", rm("log-run-0/DONE"), put("log-run-0/DONE"), "log-run-0 left no DONE"),
                 ("run_2 has started", put("log-run-2/x"), lambda: shutil.rmtree(self.out / "log-run-2"), "log-run-2 exists"),
                 ("a partial file", put(rel + ".partial-7"), rm(rel + ".partial-7"), "1 partial files under the root"),
                 ("the folder is there", self.aside.mkdir, self.aside.rmdir, "this step runs once"),
                 ("a changed list", lambda: (self.out / "products.tsv").write_text((self.out / "products.tsv").read_text() + "x\n"),
                  lambda: (self.out / "products.tsv").write_text((self.out / "products.tsv").read_text()[:-2]), "queue sums"),
                 ("a linked product", lambda: ((self.out / rel).rename(self.d / "p"), (self.out / rel).symlink_to(self.d / "p")),
                  lambda: ((self.out / rel).unlink(), (self.d / "p").rename(self.out / rel)), "is not a plain file")]
        for name, plant, undo, text in cases:
            with self.subTest(case=name):
                plant()
                was = self.state(self.out)
                rc, out = self.run_l("aside")
                self.assertNotEqual(rc, 0, out)
                self.assertIn(text, out)
                self.assertNotIn("ASIDE-OK", out)
                self.assertEqual(self.state(self.out), was)
                undo()
        rc, out = self.run_l("aside")
        self.assertEqual(rc, 0, out)

    def test_submit_rest_sends_run_1_to_3_and_the_readout(self):
        """the same lines as in the main chain, but the first job waits for none; prep and run_0 are not sent again"""
        self.stopped_chain()
        self.assertEqual(self.run_l("aside")[0], 0)
        rc, out = self.run_l("submit-rest")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ids(), [5001, 5002, 5003, 5004])
        for i, (jid, jn) in enumerate(zip(self.ids(), REST_JOBS)):
            with self.subTest(job=jn):
                self.assertEqual(self.argv(jid), self.expected_argv(jn, None if i == 0 else jid - 1))
        self.assertIn("SUBMITTED JobId=5001 JobName=fs4t1_run_1 Account=m3246_g QOS=gpu_regular NumNodes=10-10 TimeLimit=00:45:00 "
                      "Features=gpu&a100 Dependency=(null)", out)
        self.assertIn(f"SUBMIT-REST-OK M={self.m} jobs=5001 5002 5003 5004", out)
        self.assertIn("products: none of the 152 rows of run jobs 1 2 3 has one", out)
        self.clear()
        self.override("fs4t1_run_3", NumNodes="10-10")
        rc, out = self.run_l("submit-rest")
        self.assertEqual((rc, self.cancelled()), (5, ["5003", "5002", "5001"]), out)

    def test_submit_rest_refusals_before_any_sbatch(self):
        self.stopped_chain()
        rc, out = self.run_l("submit-rest")
        self.assertEqual((rc, "run job 1 is not set aside" in out), (4, True), out)
        self.assertEqual(self.run_l("aside")[0], 0)
        put = lambda name: lambda: ((self.out / name).parent.mkdir(parents=True, exist_ok=True), (self.out / name).write_text("x"))
        rm = lambda name: lambda: (self.out / name).unlink()
        rel1, rel3 = self.r1[4][1], self.rows_of(3)[2][1]
        side = rel1[:-4] + ".pfb.json"
        at = next(iter(AT_RISK))
        cases = [("a log of run_1", put("log-run-1/x"), lambda: shutil.rmtree(self.out / "log-run-1"), "log-run-1 exists"),
                 ("a readout", put("read/x"), lambda: shutil.rmtree(self.out / "read"), "read exists"),
                 ("a product of run_1", put(rel1), rm(rel1), f"{rel1} exists"), ("only its sidecar", put(side), rm(side), f"{side} exists"),
                 ("a product of run_3", put(rel3), rm(rel3), f"{rel3} exists"),
                 ("another job in the ledger", put("charge/77"), rm("charge/77"), "the charge ledger holds"),
                 ("a job missing in the ledger", rm("charge/63796799"), put("charge/63796799"), "the charge ledger holds"),
                 ("prep is not done", rm("log-prep/DONE"), put("log-prep/DONE"), "log-prep left no DONE"),
                 ("run_0 left a STOP", put("log-run-0/node-1/STOP"), rm("log-run-0/node-1/STOP"), "log-run-0 left"),
                 ("a job is queued", lambda: (self.d / "squeue-out").write_text("9 fs4t1_run_1\n"), (self.d / "squeue-out").unlink, "already queued"),
                 ("an at-risk file is gone", (self.ps / at).unlink, lambda: write_at_risk(self.ps), "at-risk files are missing"),
                 ("no room", lambda: self.showquota(self.quota_row(iu="9.17M")), lambda: self.showquota(REAL_SHOWQUOTA.read_text()), "pscratch quota")]
        for name, plant, undo, text in cases:
            with self.subTest(case=name):
                plant()
                rc, out = self.run_l("submit-rest")
                self.assertNotEqual(rc, 0, out)
                self.assertIn(text, out)
                self.assertEqual(self.ids(), [])
                undo()
        self.assertEqual(self.run_l("submit-rest")[0], 0)

    # T1-READOUT-1227: the failed readout set aside, then one readout alone
    _left = None

    @classmethod
    def left(cls):
        """log-readout-main and read as sbatch_fs4_t1.sh itself leaves them when the readout's manifest step ends with 4. The job runs here
        once, after its own prep and run jobs, with the stand-ins of its own test (test_fs4_t1_runner.py). On 2026-12-26 the step stopped at
        NERSC because this test wrote the two folders from a list of files, and the list lacked the empty folder tasks."""
        if cls._left is None:
            tests = REPO / "nd-unfolding/tests"
            with mock.patch.object(sys, "path", [str(tests), str(tests.parent), *sys.path]):
                J = importlib.import_module("test_fs4_t1_runner").T3Job
            with mock.patch.dict(os.environ, PATH=f"{Path(sys.executable).parent}:{os.environ['PATH']}"):   # the job's python3 is this one
                J.setUpClass()
            try:
                p = J.job_(J, "readout", 1, "main", env={**J.env0, "FS4_FS4T1_MANIFEST_RC": "4"})
                assert p.returncode == 1 and (J.OUT / "log-readout-main/READOUT").read_text() == "4\n", p.stderr
                cls._tmp_left = tempfile.TemporaryDirectory()
                cls.addClassCleanup(cls._tmp_left.cleanup)
                cls._left = Path(cls._tmp_left.name)
                for n in ("log-readout-main", "read"):
                    shutil.copytree(J.OUT / n, cls._left / n, symlinks=True)
            finally:
                J.tearDownClass()
        return cls._left

    def failed_readout(self):
        """the root as the second submit left it: every run job done, the readout failed at its manifest"""
        self.queued()
        self.main_done(readout=None)
        (self.out / "charge/5001").unlink()
        for i in CHAIN2:
            (self.out / f"charge/{i}").write_text("")
        for n in ("log-readout-main", "read"):
            shutil.copytree(self.left() / n, self.out / n, symlinks=True, dirs_exist_ok=True)
        (self.out / f"fs4t1_readout_main_{OLDREAD}.out").write_text("console\n")
        (self.d / "sacct-out").write_text(f"63818825|fs4t1_run_3|COMPLETED\n{OLDREAD}|fs4t1_readout_main|FAILED\n")
        self.aside_r = Path(f"{self.out}-aside-readout")

    def test_aside_readout_renames_the_two_folders_and_nothing_else(self):
        self.failed_readout()
        was = self.state(self.out)
        moved = {k for k in was if k.split("/")[0] in ("log-readout-main", "read")}
        self.assertEqual(moved, {"log-readout-main", "log-readout-main/READOUT", "log-readout-main/env.log", "log-readout-main/readout.log",
                                 "log-readout-main/tasks", "read", "read/fs4t1-manifest-main.json", "read/products-main.tsv"})
        rc, out = self.run_l("aside-readout")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.state(self.out), {k: v for k, v in was.items() if k not in moved})
        now = self.state(self.aside_r)
        self.assertEqual({k: now[k] for k in now if k != "DONE"}, {k: was[k] for k in moved}, "the same files, renamed")
        self.assertIn("ASIDE-READOUT-OK", out)
        self.assertEqual(self.ids(), [])
        rc, out = self.run_l("aside-readout")
        self.assertEqual((rc, self.state(self.aside_r) == now), (3, True), "it runs once: " + out)

    def test_aside_readout_refusals_move_nothing(self):
        self.failed_readout()
        q, sacct = self.d / "squeue-out", self.d / "sacct-out"
        ok = sacct.read_text()
        put = lambda name, text="x": lambda: (self.out / name).write_text(text)
        rm = lambda name: lambda: (self.out / name).unlink()
        away = lambda name: (lambda: (self.out / name).rename(self.d / "away"), lambda: (self.d / "away").rename(self.out / name))
        link = lambda name: (lambda: ((self.out / name).rename(self.d / "away"), (self.out / name).symlink_to(self.d / "away")),
                             lambda: ((self.out / name).unlink(), (self.d / "away").rename(self.out / name)))
        cases = [("a job is queued", lambda: q.write_text("9 fs4t1_readout_main\n"), q.unlink, "already queued"),
                 ("the readout completed", lambda: sacct.write_text(ok.replace("FAILED", "COMPLETED")), lambda: sacct.write_text(ok), "not fs4t1_readout_main|FAILED"),
                 ("no such job", lambda: sacct.write_text(""), lambda: sacct.write_text(ok), "not fs4t1_readout_main|FAILED"),
                 ("run_3 is not done", rm("log-run-3/DONE"), put("log-run-3/DONE"), "log-run-3 left no DONE"),
                 ("the target is there", self.aside_r.mkdir, self.aside_r.rmdir, "this step runs once"),
                 ("the target is a dead link", lambda: self.aside_r.symlink_to(self.d / "none"), self.aside_r.unlink, "this step runs once"),
                 ("no log folder", *away("log-readout-main"), "log-readout-main is not a folder of ours"),
                 ("no read/", *away("read"), "read is not a folder of ours"), ("read/ is a link", *link("read"), "read is not a folder of ours"),
                 ("a report", put("read/fs4t1-readout-main.json"), rm("read/fs4t1-readout-main.json"), "f read/fs4t1-readout-main.json"),
                 ("a hidden file", put("read/.x"), rm("read/.x"), "f read/.x, "),
                 ("a file less", rm("read/products-main.tsv"), put("read/products-main.tsv"), "f read/fs4t1-manifest-main.json\n"),
                 ("no folder tasks", *away("log-readout-main/tasks"), "They hold (d folder, f file, l link): f log-readout-main/READOUT, "),
                 ("a file in tasks", put("log-readout-main/tasks/a.log"), rm("log-readout-main/tasks/a.log"), "f log-readout-main/tasks/a.log, "),
                 ("tasks is a file", lambda: (away("log-readout-main/tasks")[0](), put("log-readout-main/tasks")()),
                  lambda: (rm("log-readout-main/tasks")(), away("log-readout-main/tasks")[1]()), "f log-readout-main/tasks, "),
                 ("a file is a link", *link("log-readout-main/env.log"), ", l log-readout-main/env.log\n"),
                 ("it ended with 0", put("log-readout-main/READOUT", "0\n"), put("log-readout-main/READOUT", "4\n"), "the readout ended with 0")]
        for name, plant, undo, text in cases:
            with self.subTest(case=name):
                plant()
                was = self.state(self.out)
                rc, out = self.run_l("aside-readout")
                self.assertNotEqual(rc, 0, out)
                self.assertIn(text, out)
                self.assertNotIn("ASIDE-READOUT-OK", out)
                self.assertEqual(self.state(self.out), was)
                undo()
        self.assertEqual(self.run_l("aside-readout")[0], 0)

    def test_aside_readout_stopped_between_its_renames_says_so_and_never_starts_again(self):
        self.failed_readout()
        real = self.login.read_text()
        npy = self.d / "bin/npy"   # the second rename fails
        self.stub("bin/npy", f'case "${{*: -1}}" in */read) [ -f "$D/npy-ok" ] || exit 1 ;; esac; exec {sys.executable} "$@"')
        self.login.write_text(rewrite_block(real, dict(NPY=str(npy))))
        rc, out = self.run_l("aside-readout")
        self.assertEqual(rc, 5, out)
        self.assertIn("read was not renamed; renamed before it: log-readout-main. Do not start this step again: it goes to the director", out)
        self.assertEqual([(self.aside_r / "log-readout-main/READOUT").exists(), (self.out / "read/products-main.tsv").exists(),
                          (self.aside_r / "DONE").exists()], [True, True, False])
        self.login.write_text(real)
        for mode, text in (("aside-readout", "this step runs once"), ("submit-readout", "the failed readout is not set aside")):
            rc, out = self.run_l(mode)
            self.assertIn(text, out)
        self.assertEqual(self.ids(), [])

    def test_submit_readout_checks_the_ties_then_sends_one_job_with_one_thread(self):
        self.failed_readout()
        self.assertEqual(self.run_l("aside-readout")[0], 0)
        rc, out = self.run_l("submit-readout")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ids(), [5001])
        self.assertEqual(self.argv(5001), self.expected_argv("fs4t1_readout_main", None))
        self.assertIn("SUBMITTED JobId=5001 JobName=fs4t1_readout_main Account=m3246_g QOS=gpu_debug NumNodes=1-1 "
                      "TimeLimit=00:30:00 Features=gpu&a100 Dependency=(null)", out)
        self.assertIn(f"SUBMIT-READOUT-OK M={self.m} jobs=5001", out)
        envs = [dict(l.split("=", 1) for l in (self.d / n).read_text().splitlines() if "=" in l) for n in ("sbatch-env-5001", "tie-env")]
        for env, own in zip(envs, ({"T0_LANES": "8"}, {})):
            self.assertEqual({k: v for k, v in env.items() if k not in ("HOME", "PATH", "PWD", "SHLVL", "_", "OLDPWD")}, {**ONE_THREAD, **own})
        argv = (self.d / "tie-argv").read_text().splitlines()
        self.assertEqual(argv[-6:], ["_", str(self.deploy), "660", str(self.t0), login_value("T0M_SHA"), login_value("T0R_SHA")])
        self.assertNotIn(str(self.out) + "/", " ".join(argv), "the check gets no path of T1's root")
        for text in ("pins: 2 input files ok", "at-risk files: 121 of 121", *TIES.splitlines(), "lines not shown: stdout 0, stderr 1", "ties: both equal on"):
            self.assertIn(text, out)
            self.assertLess(out.index(text), out.index("Submitted batch job"))
        self.assertNotIn("0.4242", out)
        self.clear()
        self.override("fs4t1_readout_main", NumNodes="2-2")
        rc, out = self.run_l("submit-readout")
        self.assertEqual((rc, self.cancelled()), (5, ["5001"]), out)

    def test_nothing_is_submitted_unless_both_ties_are_equal(self):
        self.failed_readout()
        self.assertEqual(self.run_l("aside-readout")[0], 0)
        a, b = TIES.splitlines(keepends=True)
        off = "sigma: not equal, 6 of 153 values differ, largest relative difference 2.2e-16\n"
        cases = [("sigma differs", off + b, 1, [off]), ("a wrong exit code", TIES, 1, [a, b]), ("not equal with exit 0", off + b, 0, [off]),
                 ("ended by its own limit", "", 142, []), ("ended by the outer limit", a, 124, [a]), ("not made", "check not made: Stop\n", 2, ["check not made: Stop\n"]),
                 ("no output", "", 0, []), ("fewer values", a.replace("153", "152") + b, 0, [b]), ("a line more", TIES + "value 0.1234\n", 0, [a, b])]
        for name, text, code, shown in cases:
            with self.subTest(case=name):
                (self.d / "tie-out").write_text(text)
                (self.d / "tie-rc").write_text(f"{code}\n")
                rc, out = self.run_l("submit-readout")
                self.assertEqual(rc, 7, out)
                self.assertIn(f"tie_rc={code}; ", out)
                self.assertIn("nothing is submitted, and this goes to the director", out)
                for line in shown:
                    self.assertIn(line, out)
                self.assertNotIn("0.1234", out)
                self.assertEqual(self.ids(), [])
        self.assertIn("lines not shown: stdout 1, stderr 1", out)

    def test_submit_readout_refusals_before_the_check(self):
        self.failed_readout()
        rc, out = self.run_l("submit-readout")
        self.assertEqual((rc, "the failed readout is not set aside" in out), (4, True), out)
        self.assertEqual(self.run_l("aside-readout")[0], 0)
        put = lambda name: lambda: ((self.out / name).parent.mkdir(parents=True, exist_ok=True), (self.out / name).write_text("x"))
        rm = lambda name: lambda: (self.out / name).unlink()
        gone = lambda name: lambda: shutil.rmtree(self.out / name)
        at, t0r = next(iter(AT_RISK)), self.t0 / "read/fs4-readout-full.json"
        real = t0r.read_bytes()
        cases = [("a readout log", put("log-readout-main/x"), gone("log-readout-main"), "log-readout-main exists"),
                 ("a report", put("read/x"), gone("read"), "read exists"),
                 ("a fallback log", put("log-run-fallback/x"), gone("log-run-fallback"), "log-run-fallback exists"),
                 ("a fallback readout", put("log-readout-fallback/x"), gone("log-readout-fallback"), "log-readout-fallback exists"),
                 ("another job in the ledger", put("charge/77"), rm("charge/77"), "the charge ledger holds"),
                 ("a job missing in the ledger", rm(f"charge/{OLDREAD}"), put(f"charge/{OLDREAD}"), "the charge ledger holds"),
                 ("prep is not done", rm("log-prep/DONE"), put("log-prep/DONE"), "log-prep left no DONE"),
                 ("run_3 left a STOP", put("log-run-3/node-1/STOP"), rm("log-run-3/node-1/STOP"), "log-run-3 left"),
                 ("another T0 readout", lambda: t0r.write_bytes(b"x"), lambda: t0r.write_bytes(real), "input pins"),
                 ("a job is queued", lambda: (self.d / "squeue-out").write_text("9 fs4t1_run_1\n"), (self.d / "squeue-out").unlink, "already queued"),
                 ("an at-risk file is gone", (self.ps / at).unlink, lambda: write_at_risk(self.ps), "at-risk files are missing"),
                 ("no room", lambda: self.showquota(self.quota_row(iu="9.17M")), lambda: self.showquota(REAL_SHOWQUOTA.read_text()), "pscratch quota")]
        for name, plant, undo, text in cases:
            with self.subTest(case=name):
                plant()
                rc, out = self.run_l("submit-readout")
                self.assertNotEqual(rc, 0, out)
                self.assertIn(text, out)
                self.assertEqual((self.ids(), (self.d / "tie-argv").exists()), ([], False))
                undo()
        self.assertEqual(self.run_l("submit-readout")[0], 0)

    def test_submit_fallback_refusals(self):
        self.queued()
        cases = [("no charge ledger", dict(runs=(), readout=None), None, "no charge ledger"),
                 ("no run 2 DONE", dict(runs=("prep", 0, 1, 3)), None, "log-run-2 left no DONE"),
                 ("no prep DONE (infra-247 F4)", dict(runs=(0, 1, 2, 3)), None, "log-prep left no DONE"),
                 ("a STOP in prep", dict(extra=("log-prep/STOP",)), None, "log-prep left"),
                 ("a STOP in run 1", dict(extra=("log-run-1/STOP",)), None, "log-run-1 left"),
                 ("a FAILED in run 0", dict(extra=("log-run-0/FAILED",)), None, "log-run-0 left"),
                 ("a node STOP in run 3", dict(extra=("log-run-3/node-1/STOP",)), None, "log-run-3 left"),
                 ("a node FAILED in run 2", dict(extra=("log-run-2/node-0/FAILED",)), None, "log-run-2 left"),
                 ("no READOUT", dict(readout=None), None, "the main readout's READOUT is not 0"),
                 ("READOUT 1", dict(readout="1"), None, "the main readout's READOUT is not 0"),
                 ("a fallback log exists", dict(extra=("log-run-fallback/x",)), None, "log-run-fallback exists"),
                 ("a fallback readout log exists", dict(extra=("log-readout-fallback/x",)), None,
                  "log-readout-fallback exists")]
        for name, kw, _, want in cases:
            with self.subTest(case=name):
                for p in self.out.iterdir():
                    if p.name.startswith(("log-", "charge")):
                        shutil.rmtree(p)
                if name != "no charge ledger":
                    self.main_done(**kw)
                rc, out = self.run_l("submit-fallback")
                self.assertIn(rc, (3, 4), out)
                self.assertIn(want, out)
                self.assertEqual(self.ids(), [])

    def test_a_fallback_mismatch_cancels_both_newest_first(self):
        self.queued()
        self.main_done()
        self.override("fs4t1_readout_fallback", Dependency="afterok:4999(unfulfilled)")
        rc, out = self.run_l("submit-fallback")
        self.assertEqual(rc, 5, out)
        self.assertEqual(self.cancelled(), ["5002", "5001"])
        self.clear()
        self.override("fs4t1_run_fallback", Dependency="afterok:5000(unfulfilled)")
        rc, out = self.run_l("submit-fallback")
        self.assertEqual(rc, 5, out)
        self.assertEqual(self.cancelled(), ["5001"])
        self.assertEqual(self.ids(), [5001])


@unittest.skipUnless(LINUX, "the fetch runs on NERSC Linux (GNU tar, bash)")
class Fetch(unittest.TestCase):
    MAIN_LEDGER = {"4241": "fs4t1_prep", "4242": "fs4t1_run_0", "4243": "fs4t1_run_1", "4244": "fs4t1_run_2",
                   "4245": "fs4t1_run_3", "4246": "fs4t1_readout_main"}

    def setUp(self):
        d = self.d = Path(fts.mkdtemp("t1f-")).resolve()
        (d / "bin").mkdir()
        (d / "sacct").mkdir()
        self.out = d / "root"
        self.listed = ["log-prep/DONE", "log-prep/SHA256SUMS", "log-prep/env.log", "log-prep/members.log",
                       "log-prep/node-0/a.start", "log-prep/node-0/a.end", "log-run-0/DONE", "log-run-0/SHA256SUMS",
                       "log-run-0/node-7/b.start", "log-run-0/node-7/b.end", "log-run-3/node-1/STEP",
                       "log-run-3/node-1/STOP", "log-run-3/FAILED", "log-readout-main/DONE", "log-readout-main/READOUT",
                       "log-readout-main/readout.log", "members.json", "rows.json", "read/products-main.tsv",
                       "read/fs4t1-manifest-main.json", "read/fs4t1-readout-main.json", "fs4t1_prep_4241.out",
                       "fs4t1_readout_main_4246.out", "log-prep/node-0/tasks/a.time",
                       "log-run-0/node-7/tasks/b.time"] + [f"charge/{i}" for i in self.MAIN_LEDGER]
        self.unlisted = ["log-prep/node-0/other.txt", "read/fs4t1-readout-fallback.json", "log-run-fallback/DONE",
                         "log-readout-fallback/READOUT", "prep.tsv", "fs4_t0_full_1.out", "log-full/DONE",
                         "log-run-0/node-7/tasks/b.log", "log-run-fallback/node-0/tasks/c.time"]
        for rel in self.listed + self.unlisted:
            p = self.out / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(rel + "\n")
        # T0 FULL's root: its task time records are fetched under t0/, nothing else of it
        self.t0 = d / "t0root"
        self.t0_listed = ["log-full/node-0/tasks/s.time", "log-full/node-2/tasks/fs4_T0B0_stability_j07.time"]
        self.t0_unlisted = ["log-full/DONE", "log-full/node-0/tasks/s.log", "log-full/node-0/s.start", "read/x.json"]
        for rel in self.t0_listed + self.t0_unlisted:
            p = self.t0 / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("t0 " + rel + "\n")
        (d / "t0-target.time").write_text("not T0's\n")
        (self.t0 / "log-full/node-0/tasks/linked.time").symlink_to(d / "t0-target.time")   # a link is never tarred
        self.f = d / "fetch.sh"
        self.f.write_text(rewrite_block(FETCH.read_text(), dict(OUT=str(self.out), T0OUT=str(self.t0), PILOT=str(d / "fs4-t1-pilot-20261223"))))
        self.stub("sacct", 'printf "%s\\n" "$*" >> "$D/sacct-argv"; printf "%s %s\\n" "${TZ-unset}" "${SLURM_TIME_FORMAT-unset}" >> "$D/sacct-env"\n'
                           '[ -f "$D/sacct-fail" ] && exit 1\n'
                           '[ -f "$D/sacct/$2" ] && cat "$D/sacct/$2"; exit 0')
        for i, n in self.MAIN_LEDGER.items():
            self.sacct(i, f"{i}|{n}|COMPLETED|0:0|s|e|600|8")

    def tearDown(self):
        shutil.rmtree(self.d)

    def stub(self, name, body):
        p = self.d / "bin" / name
        p.write_text(f"#!/bin/bash\nD={self.d}\n{body}\n")
        p.chmod(0o755)

    def sacct(self, jid, text):
        """sacct's answer for jid; an 8-field row gets the 9th, Submit, at SUBMIT_AT (inside the fetch's window)"""
        if text.count("|") == 7:
            text += "|" + SUBMIT_AT
        (self.d / "sacct" / jid).write_text(text + "\n")

    def run_f(self, kind="main", ids=None, since=FETCH_SINCE):
        env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM")}
        env["PATH"] = f"{self.d}/bin:/usr/bin:/bin"
        ids = FETCH_IDS.get(kind, FETCH_IDS["main"]) if ids is None else ids
        r = subprocess.run(["bash", "-s", kind, ids, since], stdin=open(self.f), capture_output=True, env=env, timeout=120)
        return r.returncode, r.stdout, r.stderr.decode()

    def test_the_fixed_list_is_tarred_and_counted(self):
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        tf = tarfile.open(fileobj=io.BytesIO(tar))
        names = sorted(tf.getnames())
        self.assertEqual(names, sorted(self.listed + ["t0/" + r for r in self.t0_listed]))
        self.assertIn(f"== fetch {len(names)} files\n", err)
        self.assertIn(f"t0 times: 2 under {self.t0}/log-full (members t0/log-full/...)\n", err)
        # T0's records keep their bytes under the t0/ prefix; the set's own time records are the set's
        self.assertEqual(tf.extractfile("t0/log-full/node-0/tasks/s.time").read(), b"t0 log-full/node-0/tasks/s.time\n")
        self.assertEqual(tf.extractfile("log-run-0/node-7/tasks/b.time").read(), b"log-run-0/node-7/tasks/b.time\n")

    def pilot(self, deleted=True):
        r = self.d / "fs4-t1-pilot-20261223"
        for rel in ("records/rows.tsv", "records/REPORT", "records/env.log", "records/a.time", "records/queue/prep.tsv", "products/x/a.npz",
                    "products/x/b.partial-1", "logs/a.log"):
            (r / rel).parent.mkdir(parents=True, exist_ok=True)
            (r / rel).write_text(rel + "\n")
        (r / "records/linked").symlink_to(r / "logs/a.log")
        if deleted:
            shutil.rmtree(r / "products")
            shutil.rmtree(r / "logs")
            (r / "records/DELETED").write_text("x\n")
        (self.d / "fs4-t1-pilot-20261223_4260.out").write_text("console\n")
        self.sacct("4260", "4260|fs4t1_pilot|COMPLETED|0:0|s|e|600|1")
        return r

    def test_the_pilots_records_and_console_are_fetched(self):
        self.pilot()
        rc, tar, err = self.run_f("pilot")
        self.assertEqual(rc, 0, err)
        self.assertEqual(sorted(tarfile.open(fileobj=io.BytesIO(tar)).getnames()),
                         ["fs4-t1-pilot-20261223_4260.out"] + [f"records/{n}" for n in ("DELETED", "REPORT", "a.time", "env.log", "rows.tsv")])
        self.assertIn("== fetch 6 files\n", err)
        self.assertIn("chain-verdict: completed (1 jobs)\n", err)
        self.assertIn("pilot clean-up: done\n", err)
        self.assertNotIn("charge ledger", err)
        self.assertTrue(err.endswith("tar_rc=0\n"), err[-200:])

    def test_a_killed_pilots_products_and_logs_are_left_alone(self):
        r = self.pilot(deleted=False)
        self.sacct("4260", "4260|fs4t1_pilot|NODE_FAIL|1:0|s|e|600|1")
        rc, tar, err = self.run_f("pilot")
        self.assertEqual(rc, 0, err)
        names = tarfile.open(fileobj=io.BytesIO(tar)).getnames()
        self.assertFalse([n for n in names if "products" in n or "logs" in n or "linked" in n])
        self.assertIn("records/DELETED is missing; products/ and logs/ left alone", err)
        self.assertIn("chain-verdict: stopped behind 4260 fs4t1_pilot NODE_FAIL 1:0: 0 successor(s) cancelled\n", err)
        self.assertEqual((r / "products/x/a.npz").read_text(), "products/x/a.npz\n")
        self.assertEqual((r / "logs/a.log").read_text(), "logs/a.log\n")

    def test_pilot_fetch_refusals(self):
        r = self.pilot()
        self.sacct("4260", "4260|fs4t1_run_0|COMPLETED|0:0|s|e|600|1")
        self.assertEqual(self.run_f("pilot")[0], 3)
        self.sacct("4260", "4260|fs4t1_pilot|RUNNING|0:0|s|e|600|1")
        self.assertEqual(self.run_f("pilot")[0], 3)
        self.sacct("4260", "4260|fs4t1_pilot|COMPLETED|0:0|s|e|600|1")
        (self.d / "fs4-t1-pilot-20261223_4260.out").unlink()
        rc, tar, err = self.run_f("pilot")
        self.assertEqual((rc, tar, "no console" in err), (3, b"", True), err)
        shutil.rmtree(r)
        self.assertEqual(self.run_f("pilot")[0], 3)

    def rowlogs(self, logs, state="FAILED|1:0"):
        self.f.write_text(rewrite_block(FETCH.read_text(), dict(OUT=str(self.out), T0OUT=str(self.t0),
                                                                PILOT=str(self.d / "none"), ROWLOGS=f'"{logs}"')))
        self.sacct("4243", f"4243|fs4t1_run_1|{state}|s|e|919|10")
        return self.run_f("rowlogs")

    def test_rowlogs_takes_the_named_logs_only(self):
        a, b = "log-run-1/node-3/tasks/x_1.log", "log-run-1/node-9/tasks/y.log"
        for rel in (a, b, "log-run-1/node-3/tasks/z.log", "log-run-1/node-3/tasks/x_1.time", "prod/q.npz.partial-7"):
            (self.out / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.out / rel).write_text(rel + "\n")
        before = sorted((str(p), p.stat().st_mtime_ns) for p in self.out.rglob("*"))
        rc, tar, err = self.rowlogs(f"{a} {b}")
        self.assertEqual(rc, 0, err)
        tf = tarfile.open(fileobj=io.BytesIO(tar))
        self.assertEqual(tf.getnames(), [a, b])
        self.assertEqual(tf.extractfile(a).read(), (a + "\n").encode())
        self.assertIn("== fetch 2 files\n", err)
        self.assertIn("chain-verdict: stopped behind 4243 fs4t1_run_1 FAILED 1:0: 0 successor(s) cancelled\n", err)
        self.assertNotIn("charge ledger", err)
        self.assertTrue(err.endswith("tar_rc=0\n"), err[-200:])
        self.assertEqual(before, sorted((str(p), p.stat().st_mtime_ns) for p in self.out.rglob("*")))
        (self.out / "log-run-1/node-3/tasks/link.log").symlink_to(self.out / a)
        with open(self.out / "log-run-1/node-3/tasks/big.log", "wb") as fh:
            fh.truncate(20000001)
        for name, logs, want, why in (
                ("a missing log", f"{a} log-run-1/node-3/tasks/gone.log", 3, "no plain file log-run-1/node-3/tasks/gone.log"),
                ("a link", "log-run-1/node-3/tasks/link.log", 3, "no plain file"),
                ("too large", "log-run-1/node-3/tasks/big.log", 3, "over 20000000"),
                ("a time record", "log-run-1/node-3/tasks/x_1.time", 2, "is not a run job's task log"),
                ("a product", "prod/q.npz.partial-7", 2, "is not a run job's task log"),
                ("a path with ..", "log-run-1/node-3/tasks/../a.log", 2, "is not a run job's task log"),
                ("not filled in", "NOT-SET", 2, "is not a run job's task log")):
            with self.subTest(name=name):
                rc, tar, err = self.rowlogs(logs)
                self.assertEqual((rc, tar), (want, b""), err)
                self.assertIn(why, err)
        rc, tar, err = self.rowlogs(a, state="RUNNING|0:0")
        self.assertEqual((rc, tar), (3, b""), err)
        self.sacct("4243", "4243|fs4t1_run_2|FAILED|1:0|s|e|919|10")
        self.assertEqual(self.run_f("rowlogs")[0], 3)

    def test_no_t0_log_full_fetches_no_t0_times(self):
        """T1-SHAPE-1221 (i): a missing or linked T0OUT/log-full gives no t0/ members and says so; the set's list stands"""
        shutil.rmtree(self.t0 / "log-full")
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        names = sorted(tarfile.open(fileobj=io.BytesIO(tar)).getnames())
        self.assertEqual(names, sorted(self.listed))
        self.assertIn(f"t0 times: 0 under {self.t0}/log-full", err)
        (self.d / "elsewhere/node-0/tasks").mkdir(parents=True)
        (self.d / "elsewhere/node-0/tasks/z.time").write_text("z\n")
        (self.t0 / "log-full").symlink_to(self.d / "elsewhere")
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        self.assertEqual(sorted(tarfile.open(fileobj=io.BytesIO(tar)).getnames()), sorted(self.listed))
        self.assertTrue(err.endswith("tar_rc=0\n"), err[-200:])
        self.assertEqual(err.count("tar_rc="), 1)

    def test_every_given_id_then_every_ledger_job_is_asked_of_sacct(self):
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        asked = [l.split()[1] for l in (self.d / "sacct-argv").read_text().splitlines()]
        self.assertEqual(asked, FETCH_IDS["main"].split(",") + sorted(self.MAIN_LEDGER))
        self.assertEqual((self.d / "sacct-argv").read_text().splitlines()[0],
                         "-j 4241 -X -n -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NNodes,Submit")
        # the given ids' Submit is read in UTC, in Slurm's standard form (LR's older-chain check rests on it)
        self.assertEqual((self.d / "sacct-env").read_text().splitlines()[:6], ["UTC standard"] * 6)
        self.assertEqual((self.d / "sacct-argv").read_text().splitlines()[6],
                         "-j 4241 -X -n -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NNodes")

    def test_a_stopped_chain_whose_cancelled_jobs_never_started_is_fetched(self):
        """infra-247's delta read (2026-12-20): a job Slurm cancels for DependencyNeverSatisfied never starts, so it
        never writes charge/<id>. The real ledger of a stopped chain holds only prep and the jobs up to the failed one,
        the readout not among them: the fetch takes the ids from the receipt, still gives the verdict, and still tars"""
        self.sacct("4243", "4243|fs4t1_run_1|FAILED|1:0|s|e|600|8")
        for i in ("4244", "4245", "4246"):
            self.sacct(i, f"{i}|{self.MAIN_LEDGER[i]}|CANCELLED|0:0|Unknown|Unknown|0|8")
            (self.out / f"charge/{i}").unlink()
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.verdict(err), "stopped behind 4243 fs4t1_run_1 FAILED 1:0: 3 successor(s) cancelled")
        names = set(tarfile.open(fileobj=io.BytesIO(tar)).getnames())
        self.assertEqual({n for n in names if n.startswith("charge/")}, {"charge/4241", "charge/4242", "charge/4243"})
        self.assertTrue(err.endswith("tar_rc=0\n"), err[-200:])

    def test_a_fallback_fetch_takes_the_fallback_logs_and_the_whole_ledger(self):
        for i, n in (("4250", "fs4t1_run_fallback"), ("4251", "fs4t1_readout_fallback")):
            (self.out / f"charge/{i}").write_text("")
            self.sacct(i, f"{i}|{n}|COMPLETED|0:0|s|e|600|3")
        for rel in ("read/products-fallback.tsv", "fs4t1_run_fallback_4250.out"):
            (self.out / rel).write_text("x\n")
        rc, tar, err = self.run_f("fallback")
        self.assertEqual(rc, 0, err)
        names = set(tarfile.open(fileobj=io.BytesIO(tar)).getnames())
        self.assertTrue({"log-run-fallback/DONE", "log-readout-fallback/READOUT", "read/fs4t1-readout-fallback.json",
                         "read/products-fallback.tsv", "charge/4250", "charge/4251", "charge/4241",
                         "fs4t1_run_fallback_4250.out", "fs4t1_prep_4241.out"} <= names, sorted(names))
        self.assertFalse({"log-prep/DONE", "log-readout-main/READOUT", "read/fs4t1-readout-main.json"} & names)

    def rest(self):
        """the root after the second submit: the first chain's three ledger entries and the rest's four"""
        for i in self.MAIN_LEDGER:
            (self.out / f"charge/{i}").unlink()
        for i, n, st in zip(CHAIN1, MAIN_JOBS, ("COMPLETED|0:0", "COMPLETED|0:0", "FAILED|1:0")):
            (self.out / f"charge/{i}").write_text("")
            self.sacct(i, f"{i}|{n}|{st}|s|e|600|8")
        for i, n in zip(FETCH_IDS["rest"].split(","), REST_JOBS):
            (self.out / f"charge/{i}").write_text("")
            self.sacct(i, f"{i}|{n}|COMPLETED|0:0|s|e|600|8")

    def test_a_rest_fetch_takes_the_main_sets_files(self):
        """T1-EXIT-1224: the second submit's four ids; the files are main's; the ledger holds both chains"""
        self.rest()
        rc, tar, err = self.run_f("rest")
        self.assertEqual(rc, 0, err)
        names = {n for n in tarfile.open(fileobj=io.BytesIO(tar)).getnames() if not n.startswith("charge/")}
        self.assertEqual(names, {n for n in self.listed if not n.startswith("charge/")} | {"t0/" + r for r in self.t0_listed})
        self.assertEqual(self.verdict(err), "completed (4 jobs)")
        for i, n, st, text in ((CHAIN1[2], "fs4t1_run_1", "COMPLETED|0:0", "not the first chain's failed fs4t1_run_1"),
                               (CHAIN1[2], "fs4t1_run_2", "FAILED|1:0", "not the first chain's failed fs4t1_run_1"),
                               (CHAIN1[1], "fs4t1_run_2", "FAILED|1:0", "is not one of the rest set's ids"),
                               ("4264", "fs4t1_run_2", "RUNNING|0:0", "has not ended")):
            with self.subTest(id=i, name=n, state=st):
                self.rest_reset()
                self.sacct(i, f"{i}|{n}|{st}|s|e|600|8")
                rc, tar, err = self.run_f("rest")
                self.assertEqual((rc, tar), (3, b""), err)
                self.assertIn(text, err)
        self.rest_reset()
        rc, tar, err = self.run_f("main")
        self.assertEqual((rc, tar), (3, b""), "the main kind doesn't take a root with two chains")

    def test_a_readout_fetch_takes_the_new_readouts_files_only(self):
        """T1-READOUT-1227: one id, the new job's; the ledger also holds both chains and the failed readout"""
        def root():
            for p in (self.out / "charge").iterdir():
                p.unlink()
            states = ("COMPLETED|0:0",) * 2 + ("FAILED|1:0",) + ("COMPLETED|0:0",) * 3 + ("FAILED|1:0",)
            for i, n, st in zip(CHAIN2 + ("4270",), MAIN_JOBS[:3] + REST_JOBS + ["fs4t1_readout_main"], states + ("COMPLETED|0:0",)):
                (self.out / f"charge/{i}").write_text("")
                self.sacct(i, f"{i}|{n}|{st}|s|e|600|8")
            for i in (OLDREAD, "4270"):
                (self.out / f"fs4t1_readout_main_{i}.out").write_text("x\n")
        root()
        rc, tar, err = self.run_f("readout")
        self.assertEqual(rc, 0, err)
        self.assertEqual(sorted(tarfile.open(fileobj=io.BytesIO(tar)).getnames()), sorted(
            ["log-readout-main/DONE", "log-readout-main/READOUT", "log-readout-main/readout.log", "read/products-main.tsv",
             "read/fs4t1-manifest-main.json", "read/fs4t1-readout-main.json", "fs4t1_readout_main_4270.out"] + [f"charge/{i}" for i in CHAIN2 + ("4270",)]))
        self.assertEqual(self.verdict(err), "completed (1 jobs)")
        for i, n, st, text in ((OLDREAD, "fs4t1_readout_main", "COMPLETED|0:0", "not the failed fs4t1_readout_main"),
                               (CHAIN2[4], "fs4t1_readout_main", "FAILED|1:0", "is not one of the readout set's ids"),
                               ("4270", "fs4t1_readout_main", "RUNNING|0:0", "has not ended"), ("4270", "fs4t1_run_3", "COMPLETED|0:0", "not fs4t1_readout_main")):
            with self.subTest(id=i, name=n, state=st):
                root()
                self.sacct(i, f"{i}|{n}|{st}|s|e|600|8")
                rc, tar, err = self.run_f("readout")
                self.assertEqual((rc, tar), (3, b""), err)
                self.assertIn(text, err)
        root()
        rc, tar, err = self.run_f("readout", ids=OLDREAD)
        self.assertEqual((rc, tar), (3, b""), "the failed job's own number: the ledger's new readout is not in the ids")

    def rest_reset(self):
        for i in self.MAIN_LEDGER:
            (self.out / f"charge/{i}").write_text("")
        self.rest()

    def verdict(self, err):
        lines = [l for l in err.splitlines() if l.startswith("chain-verdict: ")]
        self.assertEqual(len(lines), 1, err)
        return lines[0][len("chain-verdict: "):]

    def test_a_completed_chain_says_so(self):
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.verdict(err), "completed (6 jobs)")
        self.assertLess(err.index("chain-verdict: "), err.index("== fetch "))

    def test_a_failed_run_job_and_its_cancelled_successors_are_stopped_behind_it(self):
        """LR's ruling 1b: run 1 FAILED, runs 2-3 and the readout CANCELLED by Slurm (DependencyNeverSatisfied): the set's
        verdict is the failed job's, never a pass and never unexplained; the fetch still tars (transport)"""
        self.sacct("4243", "4243|fs4t1_run_1|FAILED|1:0|s|e|600|8")
        for i, n in (("4244", "fs4t1_run_2"), ("4245", "fs4t1_run_3"), ("4246", "fs4t1_readout_main")):
            self.sacct(i, f"{i}|{n}|CANCELLED|0:0|Unknown|e|0|8")
            (self.out / f"charge/{i}").unlink()   # never started: no ledger entry (infra-247)
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.verdict(err), "stopped behind 4243 fs4t1_run_1 FAILED 1:0: 3 successor(s) cancelled")
        self.assertTrue(err.endswith("tar_rc=0\n"), err[-200:])

    def test_other_chain_states(self):
        cases = [
            ({"4241": "fs4t1_prep|TIMEOUT|0:0"}, "stopped behind 4241 fs4t1_prep TIMEOUT 0:0: 5 successor(s) cancelled",
             {"4242", "4243", "4244", "4245", "4246"}),
            ({"4245": "fs4t1_run_3|COMPLETED|1:0"}, "stopped behind 4245 fs4t1_run_3 COMPLETED 1:0: 1 successor(s) cancelled",
             {"4246"}),
            ({"4246": "fs4t1_readout_main|FAILED|4:0"}, "stopped behind 4246 fs4t1_readout_main FAILED 4:0: 0 successor(s) cancelled",
             set()),
            ({"4244": "fs4t1_run_2|CANCELLED by 1000|0:0"}, "cancelled at 4244 fs4t1_run_2 CANCELLED by 1000 0:0: 2 successor(s) cancelled",
             {"4245", "4246"}),
            ({"4243": "fs4t1_run_1|FAILED|1:0"}, "unexplained: 4244 fs4t1_run_2 COMPLETED 0:0 after 4243 fs4t1_run_1 FAILED 1:0",
             set()),
            ({"4243": "fs4t1_run_1|NODE_FAIL|0:0", "4245": "fs4t1_run_3|TIMEOUT|0:0"},
             "unexplained: 4245 fs4t1_run_3 TIMEOUT 0:0 after 4243 fs4t1_run_1 NODE_FAIL 0:0", {"4244", "4246"}),
        ]
        for changed, want, cancelled in cases:
            with self.subTest(want=want):
                for i, n in self.MAIN_LEDGER.items():
                    self.sacct(i, f"{i}|{n}|COMPLETED|0:0|s|e|600|8")
                    (self.out / f"charge/{i}").write_text("")
                for i, row in changed.items():
                    self.sacct(i, f"{i}|{row}|s|e|600|8")
                for i in cancelled:   # cancelled by Slurm before it started: no ledger entry (infra-247)
                    self.sacct(i, f"{i}|{self.MAIN_LEDGER[i]}|CANCELLED|0:0|Unknown|e|0|8")
                    (self.out / f"charge/{i}").unlink()
                rc, tar, err = self.run_f()
                self.assertEqual(rc, 0, err)
                self.assertEqual(self.verdict(err), want)

    def test_the_fallback_verdict_is_its_own_pair(self):
        """the fallback set's verdict reads only its own two jobs: a failed main run job in the ledger does not decide it"""
        self.sacct("4243", "4243|fs4t1_run_1|FAILED|1:0|s|e|600|8")
        for i, n in (("4250", "fs4t1_run_fallback"), ("4251", "fs4t1_readout_fallback")):
            (self.out / f"charge/{i}").write_text("")
            self.sacct(i, f"{i}|{n}|COMPLETED|0:0|s|e|600|3")
        rc, tar, err = self.run_f("fallback")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.verdict(err), "completed (2 jobs)")
        self.sacct("4250", "4250|fs4t1_run_fallback|OUT_OF_MEMORY|0:125|s|e|600|3")
        self.sacct("4251", "4251|fs4t1_readout_fallback|CANCELLED|0:0|Unknown|e|0|1")
        (self.out / "charge/4251").unlink()
        rc, tar, err = self.run_f("fallback")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.verdict(err), "stopped behind 4250 fs4t1_run_fallback OUT_OF_MEMORY 0:125: 1 successor(s) cancelled")

    def test_refusals_before_the_tar(self):
        cases = [("4246", "4246|fs4t1_readout_fallback|COMPLETED|0:0|s|e|1|1", "not fs4t1_readout_main"),
                 ("4246", "4246|fs4t1_readout_main|RUNNING|0:0|s|e|1|1", "job 4246 (fs4t1_readout_main) has not ended (RUNNING)"),
                 ("4246", "4246|fs4t1_readout_main|PENDING|0:0|s|e|1|1", "job 4246 (fs4t1_readout_main) has not ended (PENDING)"),
                 ("4246", "4247|fs4t1_readout_main|COMPLETED|0:0|s|e|1|1", "not fs4t1_readout_main"),
                 ("4246", "4246|fs4t1_readout_main|COMPLETED|0:0|s|e|1|1\n4246|x|y", "not exactly one record for 4246"),
                 ("4246", "", "job 4246 is [ ], not fs4t1_readout_main"),   # an empty answer is one empty record
                 ("4243", "4243|fs4t1_run_1|RUNNING|0:0|s|e|1|8", "job 4243 (fs4t1_run_1) has not ended (RUNNING)"),
                 ("4243", "4243|fs4_t0_full|COMPLETED|0:0|s|e|1|8", "job 4243 is [4243 fs4_t0_full], not fs4t1_run_1"),
                 ("4243", "4243|fs4t1_run_2|COMPLETED|0:0|s|e|1|8", "job 4243 is [4243 fs4t1_run_2], not fs4t1_run_1"),
                 ("4243", "4249|fs4t1_run_1|COMPLETED|0:0|s|e|1|8", "job 4243 is [4249 fs4t1_run_1], not fs4t1_run_1"),
                 ("4243", "4243|fs4t1_run_1|COMPLETED|0:0|s|e|1|8\n4243.0|x|y", "not exactly one record for 4243")]
        for jid, line, want in cases:
            with self.subTest(job=jid, line=line):
                keep = (self.d / "sacct" / jid).read_text()
                (self.d / "sacct" / jid).write_text(line + "\n" if line else "")
                try:
                    rc, tar, err = self.run_f()
                finally:
                    (self.d / "sacct" / jid).write_text(keep)
                self.assertEqual(rc, 3, err)
                self.assertIn(want, err)
                self.assertEqual(tar, b"")
                self.assertNotIn("tar_rc=", err)

    def test_ledger_refusals(self):
        for name, act, want in (
                ("an entry that is not a job id", lambda: (self.out / "charge/x1").write_text(""), "charge/x1 is not a job id"),
                ("an entry with a leading zero", lambda: (self.out / "charge/04242").write_text(""), "is not a job id"),
                ("a linked entry", lambda: (self.out / "charge/4299").symlink_to(self.out / "charge/4241"),
                 "has no plain entry (charge/4299)"),
                ("a directory entry", lambda: (self.out / "charge/4298").mkdir(), "has no plain entry (charge/4298)"),
                ("no ledger", lambda: shutil.rmtree(self.out / "charge"), "has no plain entry (charge/*)")):
            with self.subTest(case=name):
                shutil.rmtree(self.out / "charge", ignore_errors=True)
                (self.out / "charge").mkdir()
                for i in self.MAIN_LEDGER:
                    (self.out / f"charge/{i}").write_text("")
                act()
                rc, tar, err = self.run_f()
                self.assertEqual(rc, 3, err)
                self.assertIn(want, err)
                self.assertEqual(tar, b"")

    def test_a_ledger_job_outside_the_given_ids_is_checked(self):
        """a ledger entry that is not one of the given ids: one ended record, in the set's families, and not a job of
        this set's own chain (a second chain under the root, or a wrong id in the GO line, STOPs)"""
        cases = [("4299|fs4t1_run_1|RUNNING|0:0|s|e|1|8", "ledger job 4299 (fs4t1_run_1) has not ended"),
                 ("4299|fs4_t0_full|COMPLETED|0:0|s|e|1|8", "ledger job 4299 is fs4_t0_full, not in the main set"),
                 ("4299|fs4t1_run_fallback|COMPLETED|0:0|s|e|1|3", "ledger job 4299 is fs4t1_run_fallback, not in the main set"),
                 ("4298|fs4t1_run_1|COMPLETED|0:0|s|e|1|8", "sacct answered 4298 for 4299"),
                 ("4299|fs4t1_run_1|COMPLETED|0:0|s|e|1|8\n4299.0|x|y", "not exactly one record for 4299"),
                 ("4299|fs4t1_run_1|COMPLETED|0:0|s|e|1|8", "ledger job 4299 (fs4t1_run_1) is not one of the main set's ids")]
        (self.out / "charge/4299").write_text("")
        for line, want in cases:
            with self.subTest(line=line):
                self.sacct("4299", line)
                rc, tar, err = self.run_f()
                self.assertEqual(rc, 3, err)
                self.assertIn(want, err)
                self.assertEqual(tar, b"")
        # a main job in a fallback fetch's ledger is in the set's families and not of its chain: accepted
        self.sacct("4299", "4299|fs4t1_run_1|COMPLETED|0:0|s|e|1|8")
        for i, n in (("4250", "fs4t1_run_fallback"), ("4251", "fs4t1_readout_fallback")):
            (self.out / f"charge/{i}").write_text("")
            self.sacct(i, f"{i}|{n}|COMPLETED|0:0|s|e|600|3")
        rc, tar, err = self.run_f("fallback")
        self.assertEqual(rc, 0, err)
        (self.out / "charge/4252").write_text("")
        self.sacct("4252", "4252|fs4t1_run_fallback|COMPLETED|0:0|s|e|600|3")
        rc, tar, err = self.run_f("fallback")
        self.assertEqual(rc, 3, err)
        self.assertIn("ledger job 4252 (fs4t1_run_fallback) is not one of the fallback set's ids", err)

    def test_a_failed_sacct_stops(self):
        (self.d / "sacct-fail").write_text("")
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 3, err)
        self.assertIn("STOP: sacct", err)
        self.assertEqual(tar, b"")

    def test_usage(self):
        for kind, job in (("other", FETCH_IDS["main"]), ("smoke", FETCH_IDS["main"]), ("full", FETCH_IDS["main"]),
                          ("main", "0"), ("main", "x"), ("main", ""), ("main", "4246"), ("main", "4241,4242"),
                          ("main", "4241,4243,4242,4244,4245,4246"), ("main", "4241,4241,4243,4244,4245,4246"),
                          ("main", "4241,,4243,4244,4245,4246"), ("main", "4241,4242,4243,4244,4245,04246"),
                          ("main", "4241 4242 4243 4244 4245 4246"), ("fallback", FETCH_IDS["main"]),
                          ("fallback", "4251,4250")):
            with self.subTest(kind=kind, job=job):
                rc, tar, err = self.run_f(kind, job)
                self.assertEqual(rc, 2, err)
                self.assertEqual(tar, b"")

    def test_usage_of_since(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM")}
        env["PATH"] = f"{self.d}/bin:/usr/bin:/bin"
        for args in (["main", FETCH_IDS["main"]], ["main", FETCH_IDS["main"], FETCH_SINCE, "x"],
                     ["main", FETCH_IDS["main"], "2026-12-20 10:00:00"], ["main", FETCH_IDS["main"], "2026-12-20T10:00:00"],
                     ["main", FETCH_IDS["main"], "2026-13-45T10:00:00Z"], ["main", FETCH_IDS["main"], ""]):
            with self.subTest(args=args):
                r = subprocess.run(["bash", "-s", *args], stdin=open(self.f), capture_output=True, env=env, timeout=120)
                self.assertEqual(r.returncode, 2, r.stderr.decode())
                self.assertEqual(r.stdout, b"")
                self.assertFalse((self.d / "sacct-argv").exists(), "sacct asked on a usage refusal")

    def test_the_ids_map_one_to_one_onto_the_set(self):
        """LR (2026-12-20): a hand-copied id list must name the set, not just some ids: a duplicate, a swapped pair in the
        GO line, and a swapped pair by sacct's names are each refused before the tar"""
        for ids, rc_want, want in (
                ("4241,4241,4243,4244,4245,4246", 2, "the ids are not in submission order"),
                ("4241,4242,4244,4243,4245,4246", 2, "the ids are not in submission order"),
                ("4241,4242,4243,4244,4245", 2, "the main set has 6 jobs, not 5"),
                ("4241,4242,4243,4244,4245,4246,4247", 2, "the main set has 6 jobs, not 7")):
            with self.subTest(ids=ids):
                rc, tar, err = self.run_f(ids=ids)
                self.assertEqual(rc, rc_want, err)
                self.assertIn(want, err)
                self.assertEqual(tar, b"")
        self.sacct("4243", "4243|fs4t1_run_2|COMPLETED|0:0|s|e|600|8")
        self.sacct("4244", "4244|fs4t1_run_1|COMPLETED|0:0|s|e|600|8")
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 3, err)
        self.assertIn("job 4243 is [4243 fs4t1_run_2], not fs4t1_run_1", err)
        self.assertEqual(tar, b"")

    def test_an_id_from_an_older_chain_is_refused(self):
        """LR (2026-12-20): each given id's sacct Submit (UTC) must lie in [since, since + 1800 s], the submit connect's
        wall. Earlier (T0 or an earlier attempt, or an sacct that printed Pacific time), later, or not a time: refused"""
        for sub, ok in (("2026-12-20T10:00:00", True), ("2026-12-20T10:30:00", True), ("2026-12-20T09:59:59", False),
                        ("2026-12-20T10:30:01", False), ("2026-12-20T02:00:05", False), ("2026-12-19T10:00:05", False),
                        ("Unknown", False), ("2026-12-20 10:00:05", False), ("", False)):
            with self.subTest(sub=sub):
                self.sacct("4244", f"4244|fs4t1_run_2|COMPLETED|0:0|s|e|600|8|{sub}")
                rc, tar, err = self.run_f()
                if ok:
                    self.assertEqual(rc, 0, err)
                else:
                    self.assertEqual(rc, 3, err)
                    self.assertIn("job 4244 (fs4t1_run_2)", err)
                    self.assertTrue("outside the submit receipt's window" in err or "is not a time" in err, err)
                    self.assertEqual(tar, b"")
        self.sacct("4244", "4244|fs4t1_run_2|COMPLETED|0:0|s|e|600|8")
        self.sacct("4246", "4246|fs4t1_readout_main|COMPLETED|0:0|s|e|600|1|2026-12-20T09:00:00")
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 3, err)
        self.assertIn("job 4246 (fs4t1_readout_main) was submitted at 2026-12-20T09:00:00Z, outside", err)

    def test_inside_a_job(self):
        env = dict(os.environ, SLURM_JOB_ID="1", PATH=f"{self.d}/bin:/usr/bin:/bin")
        r = subprocess.run(["bash", "-s", "main", FETCH_IDS["main"], FETCH_SINCE], stdin=open(self.f), capture_output=True,
                           env=env, timeout=120)
        self.assertEqual(r.returncode, 3)
        self.assertIn("inside a job", r.stderr.decode())
        self.assertEqual(r.stdout, b"")

    def test_tar_rc_is_tars_own(self):
        """an unreadable file on the list: tar fails, and the last stderr line says so (the launcher then FETCH-FAILs)"""
        p = self.out / "log-prep/env.log"
        p.chmod(0)
        try:
            rc, tar, err = self.run_f()
        finally:
            p.chmod(0o644)
        self.assertEqual(rc, 0, err)
        last = err.rstrip("\n").splitlines()[-1]
        self.assertRegex(last, r"^tar_rc=[1-9][0-9]*$")
        self.assertEqual(err.count("tar_rc="), 1)

    def test_no_partial_file_is_reported_as_zero(self):
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        self.assertIn(f"partial files under {self.out}: 0\n", err)

    def test_a_partial_file_anywhere_under_out_stops_before_the_tar(self):
        """KI-117 detection (as T0's fetch): one leftover *.partial-* STOPs, exit 4, with its path; nothing is tarred"""
        for rel in ("runs/x/fs4_a.npz.partial-1.npz", "log-run-2/node-0/b.partial-77.npz", "c.partial-1.npz",
                    "runs/y/fs4_b.npz.partial-5"):
            with self.subTest(rel=rel):
                p = self.out / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"PK")
                try:
                    rc, tar, err = self.run_f()
                finally:
                    p.unlink()
                self.assertEqual(rc, 4, err)
                self.assertIn(f"partial files under {self.out}: 1\n", err)
                self.assertIn(str(p) + "\n", err)
                self.assertIn("STOP: 1 *.partial-* file(s)", err)
                self.assertEqual(tar, b"")
                self.assertNotIn("tar_rc=", err)

    def test_every_partial_file_is_counted(self):
        for i in range(3):
            (self.out / f"runs/p{i}.partial-{i + 1}.npz").parent.mkdir(parents=True, exist_ok=True)
            (self.out / f"runs/p{i}.partial-{i + 1}.npz").write_bytes(b"PK")
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 4, err)
        self.assertIn(f"partial files under {self.out}: 3\n", err)
        self.assertEqual(tar, b"")

    def test_a_failed_find_stops(self):
        b = self.d / "bin/find"
        b.write_text("#!/bin/bash\nexit 1\n")
        b.chmod(0o755)
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 3, err)
        self.assertIn("find over", err)
        self.assertEqual(tar, b"")

    def test_a_linked_file_is_left_out(self):
        (self.out / "log-readout-main/READOUT").unlink()
        (self.out / "log-readout-main/READOUT").symlink_to(self.out / "log-readout-main/DONE")
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        self.assertNotIn("log-readout-main/READOUT", tarfile.open(fileobj=io.BytesIO(tar)).getnames())


@unittest.skipUnless(LINUX, "the put-back runs on NERSC Linux (O_NOATIME)")
class Putback(unittest.TestCase):
    """putback_t1.sh fed as the launcher feeds it: the script, then putback_pack.py's tar, on one stdin"""

    def setUp(self):
        t = Path(fts.mkdtemp("t1p-")).resolve()
        self.addCleanup(shutil.rmtree, t)
        self.home, self.ps, repo = t / "home", t / "ps", t / "repo"
        write_at_risk(self.home)
        write_at_risk(self.ps)
        (repo / mk.ATRISK).parent.mkdir(parents=True)
        (repo / mk.ATRISK).write_bytes(copy_tsv())
        self.names = list(AT_RISK)
        p = subprocess.run(["/usr/bin/python3", "-I", "-B", str(PACK), str(self.home), str(repo)], capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.tar, self.repo = p.stdout, repo
        self.script = re.sub(r"^LIST_SHA=\S+$", f"LIST_SHA={sha(copy_tsv())}", rewrite_block(PUTBACK.read_text(), dict(PS=str(self.ps))), flags=re.M)

    def run_p(self, tar=None, env=None):
        e = {k: v for k, v in os.environ.items() if not k.startswith("SLURM")}
        p = subprocess.run(["bash", "-s"], input=self.script.encode() + (self.tar if tar is None else tar), capture_output=True,
                           env={**e, **(env or {})}, timeout=60)
        self.assertTrue(p.stderr.decode().endswith(f"putback_rc={p.returncode}\n") or p.returncode == 3, p.stderr)
        return p.returncode, p.stdout.decode(), p.stderr.decode()

    def tree(self):
        return {str(p.relative_to(self.ps)): (p.read_bytes(), p.stat().st_mtime_ns) for p in self.ps.rglob("*") if p.is_file()}

    def test_only_the_missing_files_are_written(self):
        gone = [self.names[0], self.names[50], self.names[120]]
        before = self.tree()
        atimes = {n: (self.ps / n).stat().st_atime_ns for n in self.names if n not in gone}
        for n in gone:
            (self.ps / n).unlink()
        shutil.rmtree((self.ps / gone[2]).parent.parent)   # a whole folder gone
        rest = {n: v for n, v in before.items() if (self.ps / n).exists()}
        rc, out, err = self.run_p()
        self.assertEqual(rc, 0, err)
        back = [n for n in self.names if n not in rest]
        self.assertEqual([l.split("\t")[1] for l in out.splitlines() if l.startswith("PUT BACK")], back)
        self.assertIn(f"put-back: {len(back)} of 121 files were gone and are back; {len(rest)} were there and unchanged", out)
        after = self.tree()
        self.assertEqual({n: v[0] for n, v in after.items()}, AT_RISK, "every file, and nothing else, at its bytes")
        self.assertEqual({n: after[n] for n in rest}, rest, "the files that were there are not rewritten")
        self.assertEqual({n: (self.ps / n).stat().st_nlink for n in back}, {n: 1 for n in back})
        rc, out, err = self.run_p()
        self.assertEqual((rc, "put-back: 0 of 121" in out), (0, True), err)
        self.assertTrue(atimes)

    def test_a_different_file_on_scratch_stops_it_before_any_write(self):
        (self.ps / self.names[0]).unlink()
        (self.ps / self.names[9]).write_bytes(b"someone's change")
        (self.ps / self.names[11]).unlink()
        (self.ps / self.names[11]).symlink_to(self.home / self.names[11])   # the right bytes, so only the link itself is wrong
        before = self.tree()
        rc, out, err = self.run_p()
        self.assertEqual(rc, 4, out + err)
        for k in (9, 11):
            self.assertIn(f"DIFFERENT\t{self.names[k]}", err)
        self.assertEqual(self.tree(), before)
        self.assertFalse((self.ps / self.names[0]).exists())

    def test_the_files_there_keep_their_access_time(self):
        before = {n: (self.ps / n).stat().st_atime_ns for n in self.names}
        self.assertEqual(self.run_p()[0], 0)
        self.assertEqual({n: (self.ps / n).stat().st_atime_ns for n in self.names}, before)

    def test_a_tar_that_is_not_the_receipts_is_refused(self):
        def tar(members):
            b = io.BytesIO()
            with tarfile.open(fileobj=b, mode="w") as t:
                for n, x in members:
                    i = tarfile.TarInfo(n)
                    i.size = len(x)
                    t.addfile(i, io.BytesIO(x))
            return b.getvalue()
        (self.ps / self.names[0]).unlink()
        good = [("COPY.tsv", copy_tsv())] + list(AT_RISK.items())
        for name, bad, want in (("another receipt", [("COPY.tsv", copy_tsv() + b"x")] + good[1:], "does not start with the copy receipt"),
                                ("one file short", good[:-1], "receipt files in order"),
                                ("two swapped", [good[0], good[2], good[1]] + good[3:], "receipt files in order"),
                                ("changed bytes", [good[0], (good[1][0], b"x")] + good[2:], "not the receipt bytes in the tar")):
            with self.subTest(case=name):
                rc, out, err = self.run_p(tar(bad))
                self.assertEqual(rc, 2, err)
                self.assertIn(want, err)
                self.assertFalse((self.ps / self.names[0]).exists())

    def test_inside_a_job(self):
        self.assertEqual(self.run_p(env={"SLURM_JOB_ID": "1"})[0], 3)

    def test_a_link_at_home_is_not_packed(self):
        """also when it leads to the right bytes: only regular files are sent"""
        f = self.home / self.names[3]
        f.rename(self.home / "moved")
        f.symlink_to(self.home / "moved")
        p = subprocess.run(["/usr/bin/python3", "-I", "-B", str(PACK), str(self.home), str(self.repo)], capture_output=True)
        self.assertEqual((p.returncode, p.stdout), (1, b""))
        self.assertIn(f"1 file(s) at home are missing or not the receipt's: {self.names[3]}", p.stderr.decode())

    def test_the_receipt_pinned_is_the_one_at_deploy_m(self):
        self.assertIn(f"\nLIST_SHA={sha(mk.m_blob(mk.ATRISK))}\n", PUTBACK.read_text())


if __name__ == "__main__":
    unittest.main()
