#!/usr/bin/env python3
"""Tests of the fs4 T0 fleet driver (fs4-t0-fleet-20261214): the generator, the launcher's gates (every refusal before
any connect), its step and fetch pass check, the login's four modes and the fetch script.

The launcher runs as a copy whose constants block is rewritten to fixtures (a recording ssh stub, a fake ssh-keygen and
pmset, a fixture window.lock, OUTROOT and SNAPROOT in a private temp dir) with REPOROOT the real checkout and M = step-A M
(make_t0_fleet.STEP_A_M), so the pins gate passes on M's blobs whatever HEAD holds. On Linux the copy sits in a git checkout whose HEAD commits fleet-hosts.txt (fleet_test_support),
so the real power predicate runs; on Darwin pmset is faked. The login and fetch scripts run locally under bash with
their constants blocks rewritten and fake sbatch/scontrol/squeue/scancel/sacct; the deploy is a clone of a small git
repo holding the bound files' real bytes, and the queue is the real fs4_t0_queue.py's output (the test's python must
import numpy). The login and fetch classes need GNU sha256sum and O_NOATIME: Linux only (they run on NERSC).
"""
import hashlib
import importlib.util
import io
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
# Real inputs for A2 (DIR-RULING-T0-A2-20261217): the A1 smoke's committed readback, and a committed showquota from
# eav139 (binding3 p3 submit, 291e666c), never hand-made forms.
REAL_READBACK = HERE / "receipts/smoke-20261217T133037Z/s.out.txt"
REAL_SHOWQUOTA = REPO / "docs/orchestration/state/v2-20261130/eavail139/binding3/receipts/submit-20261212-p3/showquota.txt"
_fts_path = next(str(p / "docs/orchestration/fleet-power/fleet_test_support.py") for p in Path(os.path.abspath(__file__)).parents
                 if (p / "docs/orchestration/fleet-power/fleet_test_support.py").is_file())
_fts_spec = importlib.util.spec_from_file_location("fleet_test_support", _fts_path)
fts = importlib.util.module_from_spec(_fts_spec)
_fts_spec.loader.exec_module(fts)
_mk = importlib.util.spec_from_file_location("make_t0_fleet", HERE / "make_t0_fleet.py")
mk = importlib.util.module_from_spec(_mk)
_mk.loader.exec_module(mk)
CONNECT, LOGIN, FETCH = HERE / "connect_fs4_t0.sh", HERE / "login_t0.sh", HERE / "fetch_t0.sh"
LINUX = sys.platform.startswith("linux")
#: full-go.txt's fixed sixth line (connect_fs4_t0.sh GRE; DIR-RULING-T0-FULL-SHAPE-1218)
GATE_LINE = "gate=pre_t0_300s_plus_1.15x_worst_plus_readout_600s_within_tl_4200s_and_cap_node_0.9h"
#: the A1 form's sixth line, superseded (DIR-RULING-T0-FULL-PRICING-20261216 R2)
OLD_GATE_LINE = "gate=lanes_only_excludes_pre_t0_300s_and_readout_600s"
FAMS = {"deploy": "DEPLOY", "queue": "QUEUE", "smoke": "SMOKE", "full": "FULL", "fetch smoke": "FETCHSMOKE",
        "fetch full": "FETCHFULL"}
JOBN = {"smoke": "fs4_t0_smoke", "full": "fs4_t0_full"}
TS = "20261214T120000Z"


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


def utc(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def block(token, lb=None, families="-", lines=7):
    lb = lb or utc(datetime.now(timezone.utc) + timedelta(minutes=50)) + "Z"
    rows = [f"token={token}", "lane=power-predicate", "issued_utc=2026-12-14T12:00:00Z", f"launch_by_utc={lb}",
            "reserve=cpu=0.5 gpu=0 pscratch=0 cfs=0", "fence=" + "a" * 64, f"families={families}"]
    return "\n".join(rows[:lines]) + "\n"


def token(mode):
    return f"ACK-COV2D-FS4T0{FAMS[mode]}-{TS}"


class Generator(unittest.TestCase):
    def test_check_is_ok_at_head(self):
        r = subprocess.run([sys.executable, "-B", str(HERE / "make_t0_fleet.py"), "--check"], capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("OK (34 bound files)", r.stdout)

    def test_the_login_binds_every_bound_file_at_step_a_m(self):
        self.assertEqual(git(REPO, "cat-file", "-t", mk.STEP_A_M).stdout.strip(), "commit")
        self.assertEqual(git(REPO, "merge-base", "--is-ancestor", mk.STEP_A_M, "HEAD", check=False).returncode, 0)
        rows = re.search(r"<<'SUMS'\n(.*?)^SUMS$", LOGIN.read_text(), re.S | re.M).group(1).splitlines()
        self.assertEqual([r.split("  ", 1)[1] for r in rows], mk.BOUND)
        for r in rows:
            want, rel = r.split("  ", 1)
            blob = subprocess.run(["git", "-C", str(REPO), "show", f"{mk.STEP_A_M}:{rel}"], check=True,
                                  capture_output=True).stdout
            self.assertEqual(want, sha(blob), rel)

    def test_the_generator_reads_m_not_head(self):
        """at 12e811f26 (#2011, STEP-A-PLAN.md section 1) fs4_readout.py differs from M and HEAD: a generator pointed
        there must pin that commit's bytes, so a generator reading HEAD (or the working tree) fails here"""
        rel, old = "nd-unfolding/fs4_readout.py", git(REPO, "rev-parse", "12e811f26^{commit}").stdout.strip()
        then = subprocess.run(["git", "-C", str(REPO), "show", f"{old}:{rel}"], check=True, capture_output=True).stdout
        now = subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{rel}"], check=True, capture_output=True).stdout
        self.assertNotEqual(then, now)
        s = importlib.util.spec_from_file_location("mk_old", HERE / "make_t0_fleet.py")
        m = importlib.util.module_from_spec(s)
        s.loader.exec_module(m)
        m.STEP_A_M = old
        self.assertEqual(m.bound_bytes()[rel], then)

    def test_the_connect_pins_the_login_and_fetch(self):
        c = CONNECT.read_text()
        self.assertIn(f"SL_SHA={sha(LOGIN.read_bytes())}\n", c)
        self.assertIn(f"SF_SHA={sha(FETCH.read_bytes())}\n", c)

    def test_the_launcher_is_rendered(self):
        c = CONNECT.read_text()
        self.assertEqual(mk.render_power.apply(c), c)
        self.assertIn(mk.render_power.BEGIN_PREFIX, c)
        self.assertIn("\numask 077\n", c)

    def test_drift_is_refused(self):
        for f, edit in ((LOGIN, lambda t: t.replace("QN=15 ", "QN=14 ")),
                        (LOGIN, lambda t: re.sub(r"^[0-9a-f]{64}(  nd-unfolding/fs4_readout.py)$", "0" * 64 + r"\1", t, flags=re.M)),
                        (CONNECT, lambda t: re.sub(r"^SL_SHA=.*$", "SL_SHA=" + "0" * 64, t, flags=re.M)),
                        (CONNECT, lambda t: mk.render_power.unrender(t))):
            with self.subTest(f=f.name):
                orig = f.read_bytes()
                tmp = Path(fts.mkdtemp("t0g-"))
                try:
                    shutil.copytree(HERE, tmp / "pkg", ignore=shutil.ignore_patterns("__pycache__"))
                    p = tmp / "pkg" / f.name
                    p.write_text(edit(orig.decode()))
                    self.assertNotEqual(p.read_bytes(), orig)
                    s = importlib.util.spec_from_file_location("mk_copy", HERE / "make_t0_fleet.py")
                    m = importlib.util.module_from_spec(s)
                    s.loader.exec_module(m)
                    m.LOGIN, m.FETCH, m.CONNECT = (tmp / "pkg" / n for n in ("login_t0.sh", "fetch_t0.sh", "connect_fs4_t0.sh"))
                    out = io.StringIO()
                    import contextlib
                    with contextlib.redirect_stdout(out):
                        rc = m.main(["--check"])
                    self.assertEqual(rc, 1, out.getvalue())
                    self.assertIn("DRIFT", out.getvalue())
                finally:
                    shutil.rmtree(tmp)


class Bound(unittest.TestCase):
    def test_the_bound_list_covers_the_t0_import_closure(self):
        """the closure at step-A M (the blobs the package runs; never HEAD, which a later main commit may move)"""
        import ast
        ls = git(REPO, "ls-tree", "--name-only", f"{mk.STEP_A_M}:nd-unfolding").stdout.split()
        local = {n[:-3] for n in ls if n.endswith(".py")}
        seen, todo = set(), ["fs4_t0_entry", "estimator_stability_probe", "fs4_t0_queue", "fs4_manifest", "fs4_readout"]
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

    def test_tier3s_table_comes_first_and_whole(self):
        self.assertEqual(mk.BOUND[:15], mk.TIER3)
        self.assertEqual(len(mk.TIER3), 15)


class Launcher(unittest.TestCase):
    """the launcher copy, every refusal before contact (the ssh stub must never run), check-only, a step, a fetch"""

    def setUp(self):
        d = self.d = Path(fts.mkdtemp("t0c-")).resolve()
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
        shutil.copy(LOGIN, self.pkg / "login_t0.sh")
        shutil.copy(FETCH, self.pkg / "fetch_t0.sh")
        self.c = self.pkg / "c.sh"
        self.c.write_text(rewrite_block(CONNECT.read_text(), dict(
            SSH=f"{d}/bin/ssh", PMSET=f"{d}/bin/pmset", LOCK=f"{d}/window.lock", CERT=str(self.cert), KEY=f"{d}/cert/k",
            OUTROOT=f"{d}/out", CAFF="/usr/bin/env", SNAPROOT=f"{d}/priv/snap", REPOROOT=str(REPO))))
        self.stub("ssh", 'printf "%s\\n" "$@" > "$D/ssh-argv"; cat > "$D/ssh-stdin"\n'
                         '[ -f "$D/ssh-out" ] && cat "$D/ssh-out"; [ -f "$D/ssh-err" ] && cat "$D/ssh-err" >&2\n'
                         'exit $(cat "$D/ssh-rc" 2>/dev/null || echo 0)')
        self.stub("pmset", "echo \"Now drawing from 'AC Power'\"")
        self.keygen(hours=6)
        self.lock(token("deploy"))
        # M is step-A M, as at a real launch: the pins gate resolves every bound file from M's blobs in REPOROOT, so the
        # test keeps testing what the package runs even after main moves a bound file (login-pins.txt lists the package
        # FROZEN at M; the director's ruling on #2371, 2026-12-19: resolve at M, no skip).
        self.m = mk.STEP_A_M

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
                fam = families if families is not None else JOBN.get(mode, "-")
                texts.append(block(b, families=fam, **kw))
        (self.d / "window.lock").write_text("\n".join(texts))

    def run_c(self, *args, sha_of=None):
        g = sha(self.c.read_bytes()) if sha_of is None else sha_of
        env = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin")
        env.pop("FLEET_HOSTS_REPO", None)
        r = subprocess.run(["bash", str(self.c), g, *args], capture_output=True, text=True, env=env, timeout=300)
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
        a = ["fetch", mode.split()[1], "4242"] if mode.startswith("fetch") else [mode, self.m]
        return [token(mode), *a] + (["--check-only"] if check else [])

    # --- usage, token family, self sha
    def test_usage_refusals(self):
        t = token("deploy")
        for args in ([t], [t, "deploy"], [t, "deploy", self.m, "--check"], [t, "deploy", self.m, "--check-only", "x"],
                     [t, "submit", self.m], [t, "deploy", self.m[:39]], [t, "deploy", self.m.upper()],
                     [token("fetch smoke"), "fetch", "smoke"], [token("fetch smoke"), "fetch", "other", "1"],
                     [token("fetch smoke"), "fetch", "smoke", "0123"], [token("fetch smoke"), "fetch", "smoke", "12x"]):
            with self.subTest(args=args):
                rc, out = self.run_c(*args)
                self.assertEqual(rc, 2, out)
                self.assertIn("REFUSED", out)
                self.assertFalse(self.contacted())

    def test_each_mode_accepts_only_its_own_token_family(self):
        for mode in FAMS:
            for other in FAMS:
                if other == mode:
                    continue
                with self.subTest(mode=mode, token_of=other):
                    a = self.mode_args(mode)
                    a[0] = token(other)
                    self.refuses(2, a, f"not a cov2d ACK-COV2D-FS4T0{FAMS[mode]}- token")
        for bad in (f"ACK-COV2D-FS4T0DEPLOY-{TS}x", "ACK-COV2D-FS4T0DEPLOY-20261214T1200Z", f"ACK-COV2D-T1-{TS}",
                    f"PENDING-ACK-COV2D-FS4T0DEPLOY-{TS}"):
            with self.subTest(token=bad):
                self.refuses(2, [bad, "deploy", self.m, "--check-only"], "not a cov2d")

    def test_the_go_sha_must_be_this_file(self):
        rc, out = self.run_c(*self.mode_args("deploy"), sha_of="0" * 64)
        self.assertEqual(rc, 3, out)
        self.assertIn("not the GO's", out)
        self.assertFalse(self.contacted())

    # --- check-only passes in every mode, and contacts nothing
    def test_check_only_passes_in_every_mode(self):
        self.write_full_go()
        for mode in FAMS:
            with self.subTest(mode=mode):
                self.lock(token(mode))
                rc, out = self.run_c(*self.mode_args(mode))
                self.assertEqual(rc, 0, out)
                self.assertIn(f"gates passed: launcher {sha(self.c.read_bytes())}, mode {mode.split()[0]}", out)
                self.assertIn("check-only: no connect made", out)
                self.assertFalse(self.contacted())
                if not mode.startswith("fetch"):
                    self.assertIn("pins: the 34 bound files are their blobs at M", out)

    # --- the snapshot
    def test_a_changed_login_is_refused_at_the_snapshot(self):
        p = self.pkg / "login_t0.sh"
        p.write_text(p.read_text() + "# changed\n")
        self.refuses(3, self.mode_args("deploy"), "not the pinned")

    def test_a_changed_fetch_is_refused_at_the_snapshot(self):
        self.lock(token("fetch full"))
        p = self.pkg / "fetch_t0.sh"
        p.write_text(p.read_text() + "# changed\n")
        self.refuses(3, self.mode_args("fetch full"), "not the pinned")

    # --- power
    def test_power_refused(self):
        fts.refuse_power(self.d, lambda: self.stub("pmset", "echo \"Now drawing from 'Battery Power'\"; echo ' -InternalBattery-0 (id=1)	12%; discharging;'"))
        rc, out = self.run_c(*self.mode_args("deploy"))
        self.assertEqual(rc, 3, out)
        self.assertIn("REFUSED", out)
        self.assertFalse(self.contacted())

    # --- the cov2d window
    def test_window_refusals(self):
        t = token("smoke")
        cases = [
            ("no lock", None, "no window.lock"),
            ("another token", block(token("deploy")), "not exactly one block"),
            ("pending", block("PENDING-" + t + "-123", families="fs4_t0_smoke"), "not exactly one block"),
            ("token not first", "lane=x\n" + block(t, families="fs4_t0_smoke"), "not exactly one block"),
            ("twice", block(t, families="fs4_t0_smoke") + "\n" + block(t, families="fs4_t0_smoke"), "not exactly one block"),
            ("6 lines (rev 11/12)", block(t, lines=6), "not the 7-line rev-13 form"),
            ("8 lines", block(t, families="fs4_t0_smoke") + "extra=1\n", "not the 7-line rev-13 form"),
            ("families with a space", block(t, families="fs4_t0_smoke, x"), "not the 7-line rev-13 form"),
            ("launch_by passed", block(t, lb=utc(datetime.now(timezone.utc) - timedelta(seconds=5)) + "Z",
                                       families="fs4_t0_smoke"), "is not ahead of"),
            ("launch_by no Z", block(t, lb=utc(datetime.now(timezone.utc) + timedelta(minutes=5)),
                                     families="fs4_t0_smoke"), "not the 7-line rev-13 form"),
            ("families lacks the job", block(t, families="fs4_t0_full"), "do not name fs4_t0_smoke"),
            ("families a prefix", block(t, families="fs4_t0_smokex"), "do not name fs4_t0_smoke"),
            ("families '-'", block(t, families="-"), "do not name fs4_t0_smoke"),
        ]
        for name, text, want in cases:
            with self.subTest(case=name):
                lp = self.d / "window.lock"
                if text is None:
                    lp.unlink(missing_ok=True)
                else:
                    lp.write_text(text)
                self.refuses(3, self.mode_args("smoke"), want)

    def test_a_mode_that_submits_nothing_needs_families_dash(self):
        for mode in ("deploy", "queue", "fetch smoke", "fetch full"):
            with self.subTest(mode=mode):
                self.lock(token(mode), families="fs4_t0_smoke")
                self.refuses(3, self.mode_args(mode), "families must be '-'")

    def test_the_held_block_is_found_among_others(self):
        t = token("full")
        (self.d / "window.lock").write_text(block(token("deploy")) + "\n" + block("PENDING-" + t + "-1", families="x")
                                            + "\n" + block(t, families="enspilot,fs4_t0_full"))
        self.write_full_go()
        rc, out = self.run_c(*self.mode_args("full"))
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
        self.set_login((self.pkg / "login_t0.sh").read_text() + "# /pscratch/x/.tape/y\n")
        self.refuses(6, self.mode_args("deploy"), "blinding")

    def test_pins_refusals(self):
        self.refuses(7, [token("deploy"), "deploy", "0" * 40, "--check-only"], "is not an object")
        tree = git(REPO, "rev-parse", "HEAD^{tree}").stdout.strip()
        self.refuses(7, [token("deploy"), "deploy", tree, "--check-only"], "is a tree, not a commit")
        t = (self.pkg / "login_t0.sh").read_text()
        row = next(r for r in t.splitlines() if r.endswith("  nd-unfolding/fs4_readout.py"))
        self.set_login(t.replace(row, "0" * 64 + "  nd-unfolding/fs4_readout.py"))
        self.refuses(7, self.mode_args("deploy"), "nd-unfolding/fs4_readout.py at M is")
        self.set_login(t.replace(row, row + "x"))
        self.refuses(7, self.mode_args("deploy"), "is not a file at M")
        self.set_login(t.replace(row, row.split("  ")[0]))
        self.refuses(7, self.mode_args("deploy"), "malformed bound row")

    def set_login(self, text):
        (self.pkg / "login_t0.sh").write_text(text)
        c = self.c.read_text()
        self.c.write_text(re.sub(r"^SL_SHA=.*$", f"SL_SHA={sha(text.encode())}", c, flags=re.M))

    # --- full-go
    def write_full_go(self, m=None, job="4242", total="2.5", mx="0.40", readout="0", done=None, extra=(), commit=True,
                      text=None, pass_check=None, record="ok", stamps=8):
        rr = "docs/orchestration/rcpt/fetch-smoke"
        r = self.d / rr
        (r / "root/log-smoke").mkdir(parents=True, exist_ok=True)
        (r / "pass-check.txt").write_text(pass_check or "pass-check: ssh_rc=0 tar_rc_lines=1 tar_rc0=1 fetch_said=40 tar_members=40\n")
        (r / "root/log-smoke/READOUT").write_text(readout + "\n")
        (r / "root/log-smoke/DONE").write_text((done or f'{{"mode": "smoke", "tasks": 16, "ended": 16, "rc": 0, "job": "{job}"}}') + "\n")
        (r / f"root/fs4_t0_smoke_{job}.out.txt").write_text("x\n")
        for k in range(2):                       # the smoke's 16 rows: a .start and an .end each, 8 per node
            for i in range(stamps):
                (r / f"root/log-smoke/node-{k}").mkdir(parents=True, exist_ok=True)
                (r / f"root/log-smoke/node-{k}/row{i}.start").write_text("1765900000.0\n")
                (r / f"root/log-smoke/node-{k}/row{i}.end").write_text("1765900450.0\n")
        for e in extra:
            (r / "root/log-smoke" / e).parent.mkdir(parents=True, exist_ok=True)
            (r / "root/log-smoke" / e).write_text("x\n")
        g = self.pkg / "full-go.txt"
        g.write_text(text if text is not None else
                     f"M={m or self.m}\nsmoke_job={job}\nreceipt={rr}\ntotal_nodeh={total}\nworst_node_nodeh={mx}\n{GATE_LINE}\n")
        # reprice_t0_full.py's record (json.dumps indent=1, sort_keys): the launcher needs its blob, pass and schema lines
        data = g.read_bytes()
        blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
        if record is not None:
            blob = "0" * 40 if record == "wrong blob" else blob
            ok = "false" if record == "failed" else "true"
            (self.pkg / f"reprice-{job}.txt").write_text(
                f'{{\n "full_go_blob": "{blob}",\n "gate": {{\n  "a": {ok},\n  "pass": {ok},\n'
                f'  "rule": "DIR-RULING-T0-FULL-SHAPE-1218",\n  "tl_s": 4200\n }},\n'
                f' "receipt": "{rr}",\n "schema": "fs4-t0-reprice/2",\n "smoke_job": "{job}",\n'
                f' "total_nodeh": {total}\n}}\n')
        if commit:
            if record is not None:
                git(self.d, "add", "-f", f"pkg/reprice-{job}.txt")
            git(self.d, "add", "-f", "pkg/full-go.txt", rr)
            git(self.d, "commit", "-q", "-m", "full-go")

    def test_full_go_refusals(self):
        self.lock(token("full"))
        cases = [
            ("absent", None, "no committed full-go.txt"),
            ("another M", dict(m="1" * 40), "it names M="),
            ("one step over the cap (1.15 x 0.7827 > 0.9)", dict(mx="0.7827"), "fails the gate"),
            ("a worst lane past the TimeLimit (1.15 x 0.8 x 3600 + 900 > 4200)", dict(mx="0.8"), "fails the gate"),
            ("the A1 smoke's worst lane at TL 00:45 (0.9)", dict(mx="0.9"), "fails the gate"),
            ("readout 1", dict(readout="1"), "READOUT is [1]"),
            ("DONE of 15", dict(done='{"mode": "smoke", "tasks": 16, "ended": 15, "rc": 0, "job": "4242"}'), "DONE is not"),
            ("DONE of another job", dict(done='{"mode": "smoke", "tasks": 16, "ended": 16, "rc": 0, "job": "1"}'), "DONE is not"),
            ("a STOP", dict(extra=("STOP",)), "left log-smoke/STOP"),
            ("a FAILED", dict(extra=("FAILED",)), "left log-smoke/FAILED"),
            ("a node's STOP", dict(extra=("node-1/STOP",)), "the smoke left a STOP"),
            ("a node's FAILED", dict(extra=("node-0/FAILED",)), "the smoke left a STOP"),
            ("no reprice record", dict(record=None), "no committed reprice-4242.txt"),
            ("no timing stamps (read3 BLOCKER)", dict(stamps=0), "not 16 16"),
            ("7 stamps per node", dict(stamps=7), "not 16 16"),
            ("a node-00 directory", dict(extra=("node-00/a.end",)), "node directory other than node-0/node-1"),
            ("a STOP deeper under a node", dict(extra=("node-0/archive/STOP",)), "the smoke left a STOP"),
            ("a record of another full-go.txt", dict(record="wrong blob"), "is not the passing record"),
            ("a failing record", dict(record="failed"), "is not the passing record"),
            ("pass-check failed", dict(pass_check="pass-check: ssh_rc=0 tar_rc_lines=1 tar_rc0=1 fetch_said=40 tar_members=39\n"), "pass-check did not pass"),
            ("five lines (no gate line)", dict(text=f"M={self.m}\nsmoke_job=4242\nreceipt=docs/orchestration/rcpt/fetch-smoke\ntotal_nodeh=2\nworst_node_nodeh=0.4\n"), "not the six-line form"),
            ("seven lines", dict(text=f"M={self.m}\nsmoke_job=4242\nreceipt=docs/orchestration/rcpt/fetch-smoke\ntotal_nodeh=2\nworst_node_nodeh=0.4\n{GATE_LINE}\nx=1\n"), "not the six-line form"),
            ("another gate line", dict(text=f"M={self.m}\nsmoke_job=4242\nreceipt=docs/orchestration/rcpt/fetch-smoke\ntotal_nodeh=2\nworst_node_nodeh=0.4\ngate=lanes_and_pre_t0\n"), "not the six-line form"),
            ("the superseded A1 form (max_node_nodeh, the lanes-only line)", dict(text=f"M={self.m}\nsmoke_job=4242\nreceipt=docs/orchestration/rcpt/fetch-smoke\ntotal_nodeh=2\nmax_node_nodeh=0.4\n{OLD_GATE_LINE}\n"), "not the six-line form"),
            ("the new gate line with a dot that is not a dot", dict(text=f"M={self.m}\nsmoke_job=4242\nreceipt=docs/orchestration/rcpt/fetch-smoke\ntotal_nodeh=2\nworst_node_nodeh=0.4\n{GATE_LINE.replace('1.15x', '1x15x')}\n"), "not the six-line form"),
            ("receipt with ..", dict(text=f"M={self.m}\nsmoke_job=4242\nreceipt=docs/orchestration/../rcpt/fetch-smoke\ntotal_nodeh=2\nworst_node_nodeh=0.4\n{GATE_LINE}\n"), "not a plain repo path"),
            ("receipt elsewhere", dict(text=f"M={self.m}\nsmoke_job=4242\nreceipt=docs/orchestration/none\ntotal_nodeh=2\nworst_node_nodeh=0.4\n{GATE_LINE}\n"), "no committed pass-check.txt"),
        ]
        for name, kw, want in cases:
            with self.subTest(case=name):
                git(self.d, "rm", "-rq", "--cached", "--ignore-unmatch", "pkg/full-go.txt", "pkg/reprice-4242.txt",
                    "docs/orchestration/rcpt")
                git(self.d, "commit", "-q", "--allow-empty", "-m", "reset")
                shutil.rmtree(self.d / "docs/orchestration/rcpt", ignore_errors=True)
                (self.pkg / "full-go.txt").unlink(missing_ok=True)
                (self.pkg / "reprice-4242.txt").unlink(missing_ok=True)
                if kw is not None:
                    self.write_full_go(**kw)
                self.refuses(8, self.mode_args("full"), want)

    def test_full_go_must_be_committed_and_clean(self):
        self.lock(token("full"))
        self.write_full_go()
        g = self.pkg / "full-go.txt"
        g.write_text(g.read_text().replace("total_nodeh=2.5", "total_nodeh=2.4"))
        self.refuses(8, self.mode_args("full"), "uncommitted change")
        git(self.d, "checkout", "--", "pkg/full-go.txt")
        rc, out = self.run_c(*self.mode_args("full"))
        self.assertEqual(rc, 0, out)
        self.assertIn("full-go: M, smoke job 4242", out)

    def test_the_gate_edges(self):
        """DIR-RULING-T0-FULL-SHAPE-1218: 1.15 x the worst lane within the job's cap 0.9 node-h (the binding bound at
        CAP_LEFT 7.2) and 300 + 1.15 x worst + 600 within TL 4200 s. 0.7826 is the last passing 4-decimal value."""
        self.lock(token("full"))
        self.write_full_go(total="5.7556", mx="0.7826")   # 1.15 x 0.7826 = 0.89999
        rc, out = self.run_c(*self.mode_args("full"))
        self.assertEqual(rc, 0, out)
        self.assertIn("worst lane 0.7826 node-h: 300 + 1.15 x worst + 600 <= 4200 s and 1.15 x worst <= 0.9", out)

    def test_the_worst_lane_gate_stops_one_step_over_and_the_total_is_not_gated(self):
        """The STOP test: 0.7827 (1.15 x = 0.900105) refuses, 0.7826 passes; the A2 smoke's own worst lane 0.7398
        passes; the expected lanes total is a record, not a gate (99.9 passes with a passing worst lane)."""
        for total, mx, want_rc in (("5.7556", "0.7827", 8), ("5.7556", "0.7826", 0), ("5.7556", "0.7398", 0),
                                   ("99.9", "0.4", 0)):
            with self.subTest(total=total, mx=mx):
                self.lock(token("full"))
                git(self.d, "rm", "-rq", "--cached", "--ignore-unmatch", "pkg/full-go.txt", "pkg/reprice-4242.txt",
                    "docs/orchestration/rcpt")
                git(self.d, "commit", "-q", "--allow-empty", "-m", "reset")
                shutil.rmtree(self.d / "docs/orchestration/rcpt", ignore_errors=True)
                self.write_full_go(total=total, mx=mx)
                if want_rc:
                    self.refuses(want_rc, self.mode_args("full"), f"fails the gate (300 + 1.15 x {mx} node-h + 600 <= 4200 s")
                else:
                    rc, out = self.run_c(*self.mode_args("full"))
                    self.assertEqual(rc, 0, out)

    # --- a real step: OUT, its files, what is sent
    def test_a_step_sends_the_hashed_login_and_records_the_out(self):
        self.lock(token("smoke"))
        (self.d / "ssh-out").write_text("SMOKE-OK\n")
        os.umask(0o002)
        rc, out = self.run_c(*self.mode_args("smoke", check=False))
        self.assertEqual(rc, 0, out)
        o = next((self.d / "out").iterdir())
        self.assertRegex(o.name, r"^smoke-\d{8}T\d{6}Z$")
        self.assertEqual((self.d / "ssh-stdin").read_bytes(), (self.pkg / "login_t0.sh").read_bytes())
        argv = (self.d / "ssh-argv").read_text().splitlines()
        self.assertEqual(argv[-1], f"exec timeout -k 10 1500 nice -n 19 bash -s smoke {self.m}")
        self.assertEqual(argv[-2], "saul.nersc.gov")
        self.assertIn("-F", argv)
        self.assertEqual(sorted(p.name for p in o.iterdir()), sorted(
            ["preflight.txt", "remote-commands.txt", "script-sha256.txt", "launcher-sha256.txt", "window.txt", "utc.txt",
             "s.out.txt", "s.err.txt", "s-rc.txt"]))
        self.assertEqual((o / "s.out.txt").read_text(), "SMOKE-OK\n")
        gates = [x for x in out.splitlines() if x.startswith("gates passed: ")]
        self.assertEqual(len(gates), 1, out)
        self.assertEqual((o / "preflight.txt").read_text(), gates[0] + "\n")
        self.assertEqual(self.ignored(o, "smoke"), [])
        self.assertEqual(stat.S_IMODE(o.stat().st_mode), 0o700)
        for p in o.iterdir():
            self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600, p.name)
        self.assertIn("token " + token("smoke"), (o / "window.txt").read_text())

    def ignored(self, o, kind):
        """the OUT's files that git would drop if the OUT were committed as a receipt in this package"""
        rels = sorted(str(p.relative_to(o)) for p in o.rglob("*") if p.is_file())
        base = HERE.relative_to(REPO) / "receipts" / f"{kind}-20261214T000000Z"
        r = subprocess.run(["git", "-C", str(REPO), "check-ignore", "--no-index", "--stdin"],
                           input="".join(f"{base / x}\n" for x in rels), capture_output=True, text=True)
        self.assertIn(r.returncode, (0, 1), r.stderr)
        return sorted(str(Path(x).relative_to(base)) for x in r.stdout.splitlines())

    def test_a_member_named_like_a_log_gets_txt_and_a_clash_fails(self):
        members = self.GOOD + ["log-smoke/env.log", "log-smoke/node-0/x.err"]
        self.fetch_reply(members)
        rc, out = self.run_fetch()
        self.assertEqual(rc, 0, out)
        o = next((self.d / "out").iterdir())
        self.assertEqual(sorted((o / "root-renames.txt").read_text().splitlines()), sorted(
            f"{m} -> {m}.txt" for m in members if m.endswith((".out", ".err", ".log"))))
        self.assertEqual(self.ignored(o, "fetch-smoke"), ["fetch.out"])
        shutil.rmtree(self.d / "out")
        self.fetch_reply(self.GOOD + ["log-smoke/env.log", "log-smoke/env.log.txt"])
        rc, out = self.run_fetch()
        self.assertEqual(rc, 9, out)
        self.assertIn("FETCH-FAIL: root/log-smoke/env.log.txt exists", out)

    def test_the_step_rc_is_the_exit(self):
        (self.d / "ssh-rc").write_text("5\n")
        rc, out = self.run_c(*self.mode_args("deploy", check=False))
        self.assertEqual(rc, 5, out)
        self.assertIn("step s ssh_rc=5", out)

    # --- fetch: the pass check and the unpack
    def fetch_reply(self, members, tar_rc_lines=("tar_rc=0",), said=None, link=None):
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
        (self.d / "ssh-err").write_text(f"== sacct\n== fetch {n} files\n" + "\n".join(members) + "\n"
                                        + "".join(t + "\n" for t in tar_rc_lines))

    GOOD = ["log-smoke/DONE", "log-smoke/READOUT", "log-smoke/node-0/a.start", "log-smoke/node-1/a.end",
            "read/fs4-readout-smoke.json", "fs4_t0_smoke_4242.out"]

    def run_fetch(self):
        self.lock(token("fetch smoke"))
        return self.run_c(*self.mode_args("fetch smoke", check=False))

    def test_a_fetch_that_passes_is_unpacked(self):
        self.fetch_reply(self.GOOD)
        rc, out = self.run_fetch()
        self.assertEqual(rc, 0, out)
        self.assertIn("FETCH-PASS: 6 files", out)
        o = next((self.d / "out").iterdir())
        self.assertRegex(o.name, r"^fetch-smoke-\d{8}T\d{6}Z$")
        self.assertEqual((o / "pass-check.txt").read_text(),
                         "pass-check: ssh_rc=0 tar_rc_lines=1 tar_rc0=1 fetch_said=6 tar_members=6\n")
        self.assertEqual(sorted(str(p.relative_to(o / "root")) for p in (o / "root").rglob("*") if p.is_file()),
                         sorted(g + ".txt" if g.endswith(".out") else g for g in self.GOOD))
        self.assertEqual((o / "root-renames.txt").read_text(), "fs4_t0_smoke_4242.out -> fs4_t0_smoke_4242.out.txt\n")
        self.assertEqual(self.ignored(o, "fetch-smoke"), ["fetch.out"])
        self.assertEqual((o / "FETCH-SHA256.txt").read_text().split()[0], sha((o / "fetch.out").read_bytes()))
        self.assertEqual((self.d / "ssh-argv").read_text().splitlines()[-1],
                         "exec timeout -k 10 900 nice -n 19 bash -s smoke 4242")
        self.assertEqual((self.d / "ssh-stdin").read_bytes(), (self.pkg / "fetch_t0.sh").read_bytes())

    def test_fetch_pass_check_failures(self):
        cases = [
            ("no tar_rc", dict(tar_rc_lines=()), "tar_rc_lines=0"),
            ("tar_rc 2", dict(tar_rc_lines=("tar_rc=2",)), "tar_rc0=0"),
            ("two tar_rc", dict(tar_rc_lines=("tar_rc=0", "tar_rc=0")), "tar_rc_lines=2"),
            ("count differs", dict(said=7), "fetch_said=7 tar_members=6"),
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
                                    ("another kind", self.GOOD + ["log-full/DONE"], None),
                                    ("another job's out", self.GOOD + ["fs4_t0_smoke_1.out"], None),
                                    ("dot-dot", self.GOOD + ["log-smoke/../../x"], None),
                                    ("one dot-dot", self.GOOD + ["log-smoke/../x"], None),
                                    ("a dot", self.GOOD + ["log-smoke/./x"], None),
                                    ("absolute", self.GOOD + ["/log-smoke/x"], None),
                                    ("a link", self.GOOD, "log-smoke/SHA256SUMS")):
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
    """a git repo on branch main holding every bound file's bytes at step-A M, at its repo path"""
    r = d / "src"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    for rel in mk.BOUND:
        p = r / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(mk.m_blob(rel))
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "bound files")
    return r, git(r, "rev-parse", "HEAD").stdout.strip()


@unittest.skipUnless(LINUX, "the login runs on NERSC Linux: GNU sha256sum --strict and O_NOATIME")
class Login(unittest.TestCase):
    """login_t0.sh run locally: its constants rewritten to fixtures, fake Slurm commands, a real queue"""

    @classmethod
    def setUpClass(cls):
        cls.base = Path(fts.mkdtemp("t0l-cls-")).resolve()
        cls.src, cls.m = bound_repo(cls.base)
        q = cls.base / "queue"
        r = subprocess.run([sys.executable, "-B", str(REPO / "nd-unfolding/fs4_t0_queue.py"), "--root",
                            "/pscratch/sd/j/josephrb/fs4-20261210b", "--out", str(q)], capture_output=True, text=True,
                           cwd=REPO / "nd-unfolding")
        assert r.returncode == 0, r.stderr[-500:]
        cls.queue = q

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base)

    def setUp(self):
        d = self.d = Path(fts.mkdtemp("t0l-")).resolve()
        for x in ("bin", "jbin", "in"):
            (d / x).mkdir()
        self.inputs = {}
        for k in ("NPZ", "BKG", "F0B"):
            p = d / "in" / f"{k.lower()}.npz"
            p.write_bytes(k.encode() * 100)
            self.inputs[k] = (p, sha(p.read_bytes()))
        self.out = d / "root"
        self.deploy = Path(str(self.out) + "-deploy")
        self.login = d / "login.sh"
        self.login.write_text(rewrite_block(LOGIN.read_text(), dict(
            OUT=str(self.out), URL=str(self.src), NHOME=str(d), JPATH=f"{d}/jbin", QBASH=f"{d}/bin/qbash",
            NPY=sys.executable, NPZ=self.inputs["NPZ"][0], BKG=self.inputs["BKG"][0], F0B=self.inputs["F0B"][0],
            NPZ_SHA=self.inputs["NPZ"][1], BKG_SHA=self.inputs["BKG"][1], F0B_SHA=self.inputs["F0B"][1])))
        self.stub("bin/qbash", f'cp {self.queue}/* "$7"/ 2>/dev/null || {{ mkdir -p "$7" && cp {self.queue}/* "$7"/; }}')
        self.stub("jbin/sbatch", 'printf "%s\\n" "$@" > "$D/sbatch-argv"; /usr/bin/env > "$D/sbatch-env"; echo "Submitted batch job 4242"')
        self.readback("fs4_t0_smoke", "gpu_debug", "2", "00:30:00")
        self.stub("bin/squeue", '[ -f "$D/squeue-out" ] && cat "$D/squeue-out"; exit 0')
        self.stub("bin/scancel", 'echo "$@" > "$D/scancel-argv"')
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

    def readback(self, jn, qos, nn, tl, jid="4242", acct="m3246_g", feat="Features=gpu "):
        self.stub("bin/scontrol", f'echo "JobId={jid} JobName={jn} UserId=x Account={acct} QOS={qos} NumNodes={nn} '
                                  f'TimeLimit={tl} {feat}Other=1"')

    def run_l(self, mode, m=None, errexit=False, extra_env=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM")}
        env.update(PATH=f"{self.d}/bin:/usr/bin:/bin", TMPDIR=str(self.d), **(extra_env or {}))
        r = subprocess.run(["bash"] + (["-e"] if errexit else []) + ["-s", mode, m or self.m], stdin=open(self.login), capture_output=True, text=True,
                           env=env, timeout=300)
        return r.returncode, r.stdout + r.stderr

    def deployed(self):
        rc, out = self.run_l("deploy")
        self.assertEqual(rc, 0, out)

    def queued(self):
        self.deployed()
        rc, out = self.run_l("queue")
        self.assertEqual(rc, 0, out)

    # cov2d parity (login_arrays_a.sh, login_f0.sh)
    def test_an_unended_cov2d_job_stops_every_mode_before_anything_is_written(self):
        (self.d / "sacct-out").write_text("777|cov2d_r7_fetch|RUNNING\n")
        for mode in ("deploy", "queue", "smoke", "full"):
            with self.subTest(mode=mode):
                rc, out = self.run_l(mode)
                self.assertEqual(rc, 3, out)
                self.assertIn("STOP: a cov2d job is unended: 777|cov2d_r7_fetch|RUNNING", out)
                self.assertFalse(self.out.exists() or self.deploy.exists(), out)
                self.assertEqual(sorted(x.name for x in self.d.iterdir() if x.name.startswith("fs4t0.")), [])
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
        rows += [("3|fs4_t0_smoke|RUNNING", False), ("4|xcov2d|RUNNING", False), ("cov2d_5|other|RUNNING", False),
                 ("6|cov2d|PENDING", True)]
        self.out.mkdir()                      # every pass then stops at the deploy's first refusal, nothing cloned
        for row, stops in rows:
            with self.subTest(row=row):
                (self.d / "sacct-out").write_text("9|other_lane|COMPLETED\n" + row + "\n")
                rc, out = self.run_l("deploy")
                self.assertEqual(rc, 3, out)
                self.assertEqual("a cov2d job is unended" in out, stops, out)
                self.assertEqual(f"STOP: {self.out} exists" in out, not stops, out)
        self.stub("bin/sacct", "echo boom >&2; exit 1")
        rc, out = self.run_l("deploy")
        self.assertEqual((rc, "STOP: sacct failed" in out, "exists" in out), (3, True, False), out)

    # deploy
    def test_deploy(self):
        rc, out = self.run_l("deploy")
        self.assertEqual(rc, 0, out)
        self.assertIn("cov2d: no unended cov2d job in sacct's last 14 days", out)
        self.assertIn(f"bound: the 34 bound files in the deploy are their bytes at M", out)
        self.assertIn(f"DEPLOY-OK M={self.m}", out)
        self.assertEqual(git(self.deploy, "rev-parse", "HEAD").stdout.strip(), self.m)

    def test_deploy_refuses_an_existing_root_or_deploy(self):
        for p in (self.out, self.deploy):
            with self.subTest(p=p.name):
                p.mkdir()
                rc, out = self.run_l("deploy")
                self.assertEqual(rc, 3, out)
                self.assertIn(f"STOP: {p} exists", out)
                p.rmdir()

    def test_deploy_refuses_m_off_main_and_changed_bytes(self):
        git(self.src, "checkout", "-q", "-b", "side")
        (self.src / "nd-unfolding/fs4_readout.py").write_text("changed\n")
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

    def test_usage_and_inside_a_job(self):
        for mode, m, want in (("submit", self.m, "unknown mode"), ("deploy", "x" * 40, "M is not 40 hex")):
            rc, out = self.run_l(mode, m)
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
        self.assertIn("queue: the 15 queue files", out)
        self.assertIn("pins: 3 input files ok", out)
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
        self.assertEqual((rc, "fs4_t0_queue.py rc 7" in out), (4, True), out)
        shutil.rmtree(self.out, ignore_errors=True)
        self.stub("bin/qbash", f'mkdir -p "$7" && cp {self.queue}/* "$7"/ && echo x >> "$7/smoke.tsv"')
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
        for mode in ("smoke", "full"):
            rc, out = self.run_l(mode)
            self.assertEqual((rc, "the deploy is not clean" in out), (9, True), out)

    def test_a_deploy_moved_off_m_is_refused(self):
        """a child commit of M with the same bytes and a clean tree: only the HEAD == M check sees it"""
        self.queued()
        git(self.deploy, "commit", "-q", "--allow-empty", "-m", "moved")
        rc, out = self.run_l("smoke")
        self.assertEqual((rc, "not M" in out), (9, True), out)

    def test_a_queue_sums_file_of_another_length_is_refused(self):
        """an M whose fs4_t0_queue.sha256 lists 14 files, bound consistently: the length check refuses it first"""
        (self.d / "m2").mkdir()
        src, _ = bound_repo(self.d / "m2")
        q = src / "nd-unfolding/fs4_t0_queue.sha256"
        rows = q.read_bytes().splitlines(keepends=True)
        self.assertEqual(len(rows), 15)
        q.write_bytes(b"".join(rows[:-1]))
        git(src, "commit", "-q", "-am", "14 rows")
        m2 = git(src, "rev-parse", "HEAD").stdout.strip()
        text = re.sub(r"^[0-9a-f]{64}(  nd-unfolding/fs4_t0_queue\.sha256)$", lambda x: sha(q.read_bytes()) + x.group(1),
                      self.login.read_text(), flags=re.M)
        self.login.write_text(rewrite_block(text, dict(URL=str(src))))
        rc, out = self.run_l("deploy", m2)
        self.assertEqual(rc, 0, out)
        rc, out = self.run_l("queue", m2)
        self.assertEqual(rc, 4, out)
        self.assertIn("fs4_t0_queue.sha256 lists 14 files, not 15", out)

    # smoke
    def test_smoke_submits_the_header_job_and_reads_it_back(self):
        self.queued()
        rc, out = self.run_l("smoke")
        self.assertEqual(rc, 0, out)
        self.assertIn("SUBMITTED JobId=4242 JobName=fs4_t0_smoke Account=m3246_g QOS=gpu_debug NumNodes=2 TimeLimit=00:30:00 "
                      "Features=gpu", out)
        self.assertEqual((self.d / "sbatch-argv").read_text().splitlines(), [
            "-A", "m3246_g", "-C", "gpu", "--gpus-per-node=4", "--exclusive", "--no-requeue", "-N", "2", "-q", "debug", "--time=00:30:00", "--job-name=fs4_t0_smoke", f"--output={self.out}/%x_%j.out", f"{self.deploy}/nd-unfolding/sbatch_fs4_t0.sh",
            "smoke", str(self.deploy), self.m, str(self.out), "0.60", str(self.inputs["F0B"][0])])
        env = dict(l.split("=", 1) for l in (self.d / "sbatch-env").read_text().splitlines() if "=" in l)
        self.assertEqual(env.get("HOME"), str(self.d))
        self.assertEqual(env.get("T0_LANES"), "8", "the job's lanes are the login's LANES, through env -i")
        # env -i: nothing else reaches sbatch (the outside read: SBATCH_* would steer it); bash adds only PWD/SHLVL/_
        self.assertEqual(set(env) - {"PWD", "SHLVL", "_", "OLDPWD"}, {"HOME", "PATH", "T0_LANES"}, sorted(env))
        self.assertFalse(any(k.startswith("SLURM") for k in env))
        self.assertFalse((self.d / "scancel-argv").exists())

    def test_smoke_readback_mismatches_cancel(self):
        self.queued()
        G = "Features=gpu "
        for jn, qos, nn, tl, acct, feat in (("fs4_t0_smokex", "gpu_debug", "2", "00:30:00", "m3246_g", G),
                                            ("fs4_t0_smoke", "gpu_regular", "2", "00:30:00", "m3246_g", G),
                                            ("fs4_t0_smoke", "debug", "2", "00:30:00", "m3246_g", G),
                                            ("fs4_t0_smoke", "gpu_debug_preempt", "2", "00:30:00", "m3246_g", G),
                                            ("fs4_t0_smoke", "gpu_debug", "2", "00:30:00", "m3246", G),
                                            ("fs4_t0_smoke", "gpu_debug", "2", "00:30:00", "m3246_g", "Features=cpu "),
                                            ("fs4_t0_smoke", "gpu_debug", "2", "00:30:00", "m3246_g", "Features=cpu&a100 "),
                                            ("fs4_t0_smoke", "gpu_debug", "2", "00:30:00", "m3246_g", "Features=gpu&a100x "),
                                            ("fs4_t0_smoke", "gpu_debug", "2", "00:30:00", "m3246_g", "Features=gpu&cpu "),
                                            ("fs4_t0_smoke", "gpu_debug", "2", "00:30:00", "m3246_g", ""),
                                            ("fs4_t0_smoke", "gpu_debug", "1", "00:30:00", "m3246_g", G),
                                            ("fs4_t0_smoke", "gpu_debug", "2", "00:45:00", "m3246_g", G)):
            with self.subTest(readback=(jn, qos, nn, tl, acct, feat)):
                (self.d / "scancel-argv").unlink(missing_ok=True)
                self.readback(jn, qos, nn, tl, acct=acct, feat=feat)
                rc, out = self.run_l("smoke")
                self.assertEqual(rc, 5, out)
                self.assertIn("cancelled", out)
                self.assertEqual((self.d / "scancel-argv").read_text().split(), ["4242"])

    def test_a_failed_scancel_is_not_reported_as_cancelled(self):
        """The outside read (2026-12-16): scancel exiting nonzero after a mismatch must not print "cancelled"."""
        self.queued()
        self.readback("fs4_t0_smoke", "debug", "2", "00:30:00")
        self.stub("bin/scancel", 'echo "$@" > "$D/scancel-argv"; exit 1')
        rc, out = self.run_l("smoke")
        self.assertEqual(rc, 5, out)
        self.assertIn("scancel exited 1: the job may still be queued", out)
        self.assertNotIn("cancelled", out)
        self.assertEqual((self.d / "scancel-argv").read_text().split(), ["4242"])

    def test_smoke_accepts_perlmutters_real_readback(self):
        """A2: the A1 smoke's real readback (job 63360014), read from its committed receipt, is accepted"""
        real = REAL_READBACK.read_text()
        feat = re.search(r"^Features=(\S+)$", real, re.M).group(1)
        nodes = re.search(r"^NumNodes=(\S+)$", real, re.M).group(1)
        self.assertEqual((feat, nodes), ("gpu&a100", "2-2"))
        self.queued()
        self.readback("fs4_t0_smoke", "gpu_debug", nodes, "00:30:00", feat=f"Features={feat} ")
        rc, out = self.run_l("smoke")
        self.assertEqual(rc, 0, out)
        self.assertIn("SUBMITTED JobId=4242 JobName=fs4_t0_smoke Account=m3246_g QOS=gpu_debug NumNodes=2-2 "
                      "TimeLimit=00:30:00 Features=gpu&a100", out)
        self.assertFalse((self.d / "scancel-argv").exists())

    def test_the_quota_gate_passes_on_the_real_showquota_with_each_modes_need(self):
        self.queued()
        rc, out = self.run_l("smoke")
        self.assertEqual(rc, 0, out)
        self.assertIn("|    pscratch |   17.73TiB |    20.00TiB |", out)
        self.assertIn("pscratch after +107374183 bytes and +400 inodes (one display unit each side): space 88.74%, "
                      "inodes 87.59% of quota (limit 90%): ok", out)
        self.assertLess(out.index("ok\n"), out.index("Submitted batch job"))

    def test_the_quota_gate_refuses_before_any_sbatch(self):
        real = REAL_SHOWQUOTA.read_text()
        row = next(l for l in real.splitlines() if "pscratch" in l)
        cases = [("space over (17.99TiB: 90.05%)", self.quota_row(su="17.99TiB"), 0, "space 90.05%"),
                 ("inodes over (8.99M: 90.09%)", self.quota_row(iu="8.99M"), 0, "inodes 90.09%"),
                 ("no pscratch row", real.replace(row + "\n", ""), 0, "0 pscratch rows, not 1"),
                 ("two pscratch rows", real.replace(row, row + "\n" + row), 0, "2 pscratch rows, not 1"),
                 ("showquota fails", real, 1, "showquota exited 1"),
                 ("an unknown unit", real.replace("17.73TiB", "17.73TB"), 0, "row not read"),
                 ("unknown units on both, percent agreeing (read5)",
                  real.replace("17.73TiB", " 17.73TB").replace("20.00TiB", " 20.00TB"), 0, "row not read"),
                 ("an unknown used unit at 0.0%, a known quota (read6: the qunit fallback passes it)",
                  real.replace("17.73TiB", " 17.73TB").replace("88.7%", " 0.0%"), 0, "row not read"),
                 ("an unread figure", real.replace("17.73TiB", "n/a"), 0, "row not read"),
                 ("a zero quota", real.replace("20.00TiB", "0.00TiB"), 0, "not above one display unit"),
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
                (self.d / "sbatch-argv").unlink(missing_ok=True)
                rc, out = self.run_l("smoke")
                self.assertEqual(rc, 6, out)
                self.assertIn(words, out)
                self.assertIn("STOP: ", out)
                self.assertFalse((self.d / "sbatch-argv").exists(), "no sbatch after a quota STOP")

    def test_the_quota_gate_edge_is_one_display_unit_under_90_percent(self):
        real = REAL_SHOWQUOTA.read_text()
        self.queued()
        for used, rc_want in (("17.98TiB", 0), ("17.99TiB", 6)):
            with self.subTest(used=used):
                self.showquota(self.quota_row(su=used))
                rc, out = self.run_l("smoke")
                self.assertEqual(rc, rc_want, out)

    def test_the_quota_gate_passes_at_exactly_90_percent_and_stops_one_unit_over(self):
        """read4 (A2): exact integers, inclusive. Inodes: 1.12K used, 1.71K quota, smoke +400 gives 1130 + 400 = 1530 =
        90% of 1700; 1.13K gives 1540. Space (full, +512 MiB): 0MiB used, 571MiB quota gives 1 + 512 = 513 = 90% of 570"""
        self.queued()
        for iu, rc_want, words in (("1.12K", 0, "inodes 90.00% of quota (limit 90%): ok"), ("1.13K", 6, "over")):
            with self.subTest(inodes=iu):
                (self.d / "sbatch-argv").unlink(missing_ok=True)
                self.showquota(self.quota_row(iu=iu, iq="1.71K"))
                rc, out = self.run_l("smoke")
                self.assertEqual(rc, rc_want, out)
                self.assertIn(words, out)
                self.assertEqual((self.d / "sbatch-argv").exists(), rc_want == 0)
        self.smoke_receipt()
        self.readback("fs4_t0_full", "gpu_regular", "8", "01:10:00")
        for sq, rc_want, words in (("571MiB", 0, "space 90.00%"), ("570MiB", 6, "over")):
            with self.subTest(space_quota=sq):
                (self.d / "sbatch-argv").unlink(missing_ok=True)
                self.showquota(self.quota_row(su="0MiB", sq=sq))
                rc, out = self.run_l("full")
                self.assertEqual(rc, rc_want, out)
                self.assertIn(words, out)
                self.assertEqual((self.d / "sbatch-argv").exists(), rc_want == 0)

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
                (self.d / "sbatch-argv").unlink(missing_ok=True)
                self.stub("bin/showquota", body)
                rc, out = self.run_l("smoke")
                self.assertEqual(rc, 0, out)
                self.assertIn("space 88.74%, inodes 87.59% of quota (limit 90%): ok", out)
                self.assertTrue((self.d / "sbatch-argv").exists())
        # read6's splice: stdout's row is 19.00TiB of 20.00TiB at 95% (over); a "0" and a "." written to stderr at the
        # right moments would make a merged capture read 200.00TiB at 9.5% (ok). Apart, stdout's own figures decide.
        text = self.quota_row(su="19.00TiB", sp="95%")
        r0 = text.index("|    pscratch |")
        k1 = text.index("20.00TiB", r0) + 2
        k2 = text.index("95%", r0) + 1
        for i, piece in enumerate((text[:k1], text[k1:k2], text[k2:])):
            (self.d / f"sq-{i}").write_text(piece)
        self.stub("bin/showquota", 'cat "$D/sq-0"; printf 0 >&2; cat "$D/sq-1"; printf . >&2; cat "$D/sq-2"; exit 0')
        (self.d / "sbatch-argv").unlink(missing_ok=True)
        rc, out = self.run_l("smoke")
        self.assertEqual(rc, 6, out)
        self.assertIn("space 95.10%", out)
        self.assertFalse((self.d / "sbatch-argv").exists())
        self.stub("bin/showquota", 'cat "$D/showquota-out"; cat "$D/showquota-out" >&2; exit 0')
        rc, out = self.run_l("smoke")
        self.assertEqual(rc, 6, out)
        self.assertIn("table lines on stdout and stderr, not exactly one stream", out)
        self.assertFalse((self.d / "sbatch-argv").exists())

    def test_the_space_percent_band_is_88_5_to_88_8_on_the_real_row(self):
        """read5 (A2): the agreement check's tightest values on the real row (17.73TiB of 20.00TiB, each +-0.01, the
        percent +-0.1): 88.5% and 88.8% pass; 88.4% and 88.9% stop (in test_the_quota_gate_refuses_before_any_sbatch)"""
        real = REAL_SHOWQUOTA.read_text()
        self.queued()
        for p in ("88.5%", "88.8%"):
            with self.subTest(percent=p):
                self.showquota(real.replace("88.7%", p))
                rc, out = self.run_l("smoke")
                self.assertEqual(rc, 0, out)

    def test_a_parser_that_prints_ok_and_fails_stops(self):
        """read4 (A2): the gate is the parser's exit, not its words (the read's awk that prints ok and exits 2)"""
        self.queued()
        w = self.d / "bin" / "npy"
        w.write_text(f'#!/bin/bash\ncase "$4" in */showquota.out) echo "space 1.00%, inodes 1.00% of quota (limit 90%): ok";'
                     f' exit 2;; esac\nexec {sys.executable} "$@"\n')
        w.chmod(0o755)
        self.login.write_text(self.login.read_text().replace(f"NPY={sys.executable}\n", f"NPY={w}\n", 1))
        rc, out = self.run_l("smoke")
        self.assertEqual(rc, 6, out)
        self.assertIn("STOP: pscratch quota: space 1.00%", out)
        self.assertFalse((self.d / "sbatch-argv").exists())

    def test_the_readback_needs_scontrols_rc_0_and_one_of_each_field(self):
        """read4 (A2): a right readback with scontrol exit 42, a doubled field (Features=gpu&a100 Features=), or a missing
        field cancels; the A1 smoke's seven real lines, verbatim, pass"""
        self.queued()
        good = "JobId=4242 JobName=fs4_t0_smoke Account=m3246_g QOS=gpu_debug NumNodes=2-2 TimeLimit=00:30:00"
        for name, body in (("scontrol exits 42", f'echo "{good} Features=gpu&a100"; exit 42'),
                           ("a doubled Features", f'echo "{good} Features=gpu&a100 Features="'),
                           ("a doubled JobName", f'echo "{good} Features=gpu JobName=fs4_t0_smoke"'),
                           ("no Features", f'echo "{good}"'),
                           ("a tab-joined doubled Features (read5)",
                            f'printf "%s\\n" "{good} Features=gpu ClusterFeatures=x\tFeatures=wrong"'),
                           ("Features only on stderr (read5)", f'echo "{good}"; echo "Features=gpu&a100" >&2'),
                           ("a NUL inside Features (read5)", f'printf "{good} Features=gpu&\\0a100\\n"'),
                           ("scontrol prints No job and exits 42", 'echo "slurm_load_jobs error: Invalid job id"; exit 42')):
            with self.subTest(case=name):
                (self.d / "scancel-argv").unlink(missing_ok=True)
                self.stub("bin/scontrol", body)
                rc, out = self.run_l("smoke")
                self.assertEqual((rc, "cancelled" in out), (5, True), out)
                self.assertEqual((self.d / "scancel-argv").read_text().split(), ["4242"])
        lines = REAL_READBACK.read_text().splitlines()
        real = [l for l in lines if re.match(r"^(JobId|JobName|Account|QOS|NumNodes|TimeLimit|Features)=", l)]
        self.assertEqual(len(real), 7, real)
        (self.d / "scontrol-out").write_text("   " + " ".join(real).replace("63360014", "4242") + " ClusterFeatures=x\n")
        self.stub("bin/scontrol", 'cat "$D/scontrol-out"')
        (self.d / "scancel-argv").unlink(missing_ok=True)
        rc, out = self.run_l("smoke")
        self.assertEqual(rc, 0, out)
        self.assertIn("scontrol_rc=0", out)
        self.assertFalse((self.d / "scancel-argv").exists())

    def test_an_inherited_nocasematch_cannot_make_the_readback_case_blind(self):
        """read6 (A2): BASHOPTS=nocasematch in the environment; QOS=GPU_DEBUG and Features=GPU&A100 still cancel"""
        self.queued()
        self.readback("fs4_t0_smoke", "GPU_DEBUG", "2", "00:30:00", feat="Features=GPU&A100 ")
        rc, out = self.run_l("smoke", extra_env={"BASHOPTS": "nocasematch"})
        self.assertEqual((rc, "cancelled" in out), (5, True), out)
        self.assertEqual((self.d / "scancel-argv").read_text().split(), ["4242"])

    def test_under_bash_e_a_bad_readback_still_reaches_scancel_and_stop_5(self):
        """read5 (A2): every status in submit and quota_ok is taken in an if, so bash -e changes nothing: a passing
        smoke passes (with squeue failing), a failed readback cancels, a failed scancel says so, a failed showquota
        STOPs 6"""
        self.queued()
        self.stub("bin/squeue", '[ -f "$D/squeue-out" ] && cat "$D/squeue-out"; [ -f "$D/squeue-fail" ] && exit 3; exit 0')
        (self.d / "squeue-fail").write_text("")
        rc, out = self.run_l("smoke", errexit=True)
        self.assertEqual(rc, 0, out)
        self.assertIn("squeue_rc=3", out)
        (self.d / "squeue-fail").unlink()
        self.stub("bin/scontrol", 'echo "slurm_load_jobs error: Invalid job id"; exit 42')
        rc, out = self.run_l("smoke", errexit=True)
        self.assertEqual((rc, "cancelled" in out), (5, True), out)
        self.assertEqual((self.d / "scancel-argv").read_text().split(), ["4242"])
        self.stub("bin/scancel", 'echo "$@" > "$D/scancel-argv"; exit 1')
        rc, out = self.run_l("smoke", errexit=True)
        self.assertEqual((rc, "the job may still be queued" in out), (5, True), out)
        self.showquota(REAL_SHOWQUOTA.read_text(), 1)
        (self.d / "sbatch-argv").unlink()
        rc, out = self.run_l("smoke", errexit=True)
        self.assertEqual((rc, "showquota exited 1" in out), (6, True), out)
        self.assertFalse((self.d / "sbatch-argv").exists())

    def test_smoke_accepts_a_node_range(self):
        self.queued()
        self.readback("fs4_t0_smoke", "gpu_debug", "2-2", "00:30:00")
        rc, out = self.run_l("smoke")
        self.assertEqual(rc, 0, out)

    def test_smoke_refusals(self):
        self.queued()
        (self.d / "squeue-out").write_text("99 fs4_t0_full\n")
        rc, out = self.run_l("smoke")
        self.assertEqual((rc, "already queued" in out), (3, True), out)
        (self.d / "squeue-out").unlink()
        (self.out / "log-smoke").mkdir()
        rc, out = self.run_l("smoke")
        self.assertEqual((rc, "log-smoke exists" in out), (3, True), out)
        (self.out / "log-smoke").rmdir()
        self.stub("jbin/sbatch", 'echo "sbatch: error: denied"; exit 1')
        rc, out = self.run_l("smoke")
        self.assertEqual((rc, "no job id from sbatch" in out), (5, True), out)
        self.assertFalse((self.d / "scancel-argv").exists())
        self.stub("jbin/sbatch", 'echo "Submitted batch job 4242"; exit 1')
        rc, out = self.run_l("smoke")
        self.assertEqual((rc, "cancelled" in out), (5, True), out)
        self.assertFalse((self.d / "sbatch-argv").exists())

    # full
    def smoke_receipt(self, tasks=16, ended=16, readout="0", extra=()):
        ls = self.out / "log-smoke"
        ls.mkdir(exist_ok=True)
        (ls / "DONE").write_text(f'{{"mode": "smoke", "tasks": {tasks}, "ended": {ended}, "rc": 0, "job": "4242"}}\n')
        (ls / "READOUT").write_text(readout + "\n")
        for e in extra:
            (ls / e).write_text("x\n")

    def test_full_stops_on_inodes_the_smoke_passes(self):
        """read4 (A2): inodes 8.98M of 10.00M: smoke (+400) 8990400 <= 8991000 submits; full (+1500) 8991500 STOPs 6"""
        self.queued()
        self.showquota(self.quota_row(iu="8.98M"))
        rc, out = self.run_l("smoke")
        self.assertEqual(rc, 0, out)
        self.assertIn("inodes 89.99% of quota (limit 90%): ok", out)
        (self.d / "sbatch-argv").unlink()
        self.smoke_receipt()
        self.readback("fs4_t0_full", "gpu_regular", "8", "01:10:00")
        rc, out = self.run_l("full")
        self.assertEqual(rc, 6, out)
        self.assertIn("inodes 90.01% of quota (limit 90%): over", out)
        self.assertFalse((self.d / "sbatch-argv").exists(), "no sbatch after the full mode's quota STOP")

    def test_full_gates_the_full_runs_need(self):
        """the full mode's quota_ok call carries FULL_NEED (0.5 GiB, 1500 inodes); the readback accepts gpu&a100"""
        src = LOGIN.read_text()
        self.assertIn('quota_ok "$FULL_NEED_B" "$FULL_NEED_I"\n  none_queued\n  submit fs4_t0_full', src)
        self.assertIn('quota_ok "$SMOKE_NEED_B" "$SMOKE_NEED_I"\n  none_queued\n  submit fs4_t0_smoke', src)
        self.assertIn("SMOKE_NEED_B=107374183; SMOKE_NEED_I=400; FULL_NEED_B=536870912; FULL_NEED_I=1500\n", src)
        self.assertEqual(107374183, -(-(2**30) // 10)); self.assertEqual(536870912, 2**29)

    def test_full_submits_gpu_regular_8_nodes(self):
        self.queued()
        self.smoke_receipt()
        self.readback("fs4_t0_full", "gpu_regular", "8", "01:10:00")
        rc, out = self.run_l("full")
        self.assertEqual(rc, 0, out)
        self.assertIn("SUBMITTED JobId=4242 JobName=fs4_t0_full Account=m3246_g QOS=gpu_regular NumNodes=8 TimeLimit=01:10:00 "
                      "Features=gpu", out)
        self.assertEqual((self.d / "sbatch-argv").read_text().splitlines(), [
            "-A", "m3246_g", "-C", "gpu", "--gpus-per-node=4", "--exclusive", "--no-requeue", "-N", "8", "-q", "regular", "--time=01:10:00", "--job-name=fs4_t0_full",
            f"--output={self.out}/%x_%j.out",
            f"{self.deploy}/nd-unfolding/sbatch_fs4_t0.sh", "full", str(self.deploy), self.m, str(self.out), "7.2",
            "gpu_regular", "01:10:00"])
        for q in ("regular", "regular_1", "gpu_regular_1"):  # the GO names gpu_regular: no other form is read back
            with self.subTest(qos=q):
                (self.d / "sbatch-argv").unlink()
                (self.d / "scancel-argv").unlink(missing_ok=True)
                self.readback("fs4_t0_full", q, "8", "01:10:00")
                rc, out = self.run_l("full")
                self.assertEqual((rc, "cancelled" in out), (5, True), out)
                self.assertEqual((self.d / "scancel-argv").read_text().split(), ["4242"])
        self.assertIn("pins: 2 input files ok", out)

    def test_full_refusals(self):
        self.queued()
        self.readback("fs4_t0_full", "gpu_regular", "8", "01:10:00")
        rc, out = self.run_l("full")
        self.assertEqual((rc, "READOUT is not 0" in out), (4, True), out)
        for kw, want in ((dict(readout="1"), "READOUT is not 0"), (dict(ended=15), "DONE is not 16"),
                         (dict(tasks=8, ended=8), "DONE is not 16"), (dict(extra=("STOP",)), "left log-smoke/STOP"),
                         (dict(extra=("FAILED",)), "left log-smoke/FAILED")):
            with self.subTest(kw=kw):
                shutil.rmtree(self.out / "log-smoke", ignore_errors=True)
                self.smoke_receipt(**kw)
                rc, out = self.run_l("full")
                self.assertEqual((rc, want in out), (4, True), out)
                self.assertFalse((self.d / "sbatch-argv").exists())
        shutil.rmtree(self.out / "log-smoke")
        self.smoke_receipt()
        (self.out / "log-full").mkdir()
        rc, out = self.run_l("full")
        self.assertEqual((rc, "log-full exists" in out), (3, True), out)
        (self.out / "log-full").rmdir()
        self.readback("fs4_t0_full", "gpu_regular", "4", "01:10:00")
        rc, out = self.run_l("full")
        self.assertEqual((rc, "cancelled" in out), (5, True), out)
        (self.d / "scancel-argv").unlink(missing_ok=True)
        self.readback("fs4_t0_full", "gpu_regular", "8", "00:45:00")   # the superseded TimeLimit (DIR-RULING-T0-FULL-SHAPE-1218)
        rc, out = self.run_l("full")
        self.assertEqual((rc, "cancelled" in out), (5, True), out)
        self.assertEqual((self.d / "scancel-argv").read_text().split(), ["4242"])


@unittest.skipUnless(LINUX, "the fetch runs on NERSC Linux (GNU tar, bash)")
class Fetch(unittest.TestCase):
    def setUp(self):
        d = self.d = Path(fts.mkdtemp("t0f-")).resolve()
        (d / "bin").mkdir()
        self.out = d / "root"
        for rel in ("log-smoke/DONE", "log-smoke/READOUT", "log-smoke/SHA256SUMS", "log-smoke/env.log",
                    "log-smoke/readout.log", "log-smoke/truth-control.json", "log-smoke/node-0/a.start",
                    "log-smoke/node-0/a.end", "log-smoke/node-1/b.start", "log-smoke/node-1/b.end",
                    "read/fs4-readout-smoke.json", "read/fs4-manifest-smoke.json", "fs4_t0_smoke_4242.out",
                    "log-smoke/node-0/other.txt", "fs4_t0_smoke_1.out"):
            p = self.out / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(rel + "\n")
        self.f = d / "fetch.sh"
        self.f.write_text(rewrite_block(FETCH.read_text(), dict(OUT=str(self.out))))
        self.sacct("4242|fs4_t0_smoke|COMPLETED|0:0|s|e|600|2")

    def tearDown(self):
        shutil.rmtree(self.d)

    def sacct(self, line):
        p = self.d / "bin/sacct"
        p.write_text(f"#!/bin/bash\nprintf '%s\\n' '{line}'\n")
        p.chmod(0o755)

    def run_f(self, kind="smoke", job="4242"):
        env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM")}
        env["PATH"] = f"{self.d}/bin:/usr/bin:/bin"
        r = subprocess.run(["bash", "-s", kind, job], stdin=open(self.f), capture_output=True, env=env, timeout=120)
        return r.returncode, r.stdout, r.stderr.decode()

    def test_the_fixed_list_is_tarred_and_counted(self):
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        names = sorted(tarfile.open(fileobj=io.BytesIO(tar)).getnames())
        self.assertEqual(names, sorted([
            "log-smoke/DONE", "log-smoke/READOUT", "log-smoke/SHA256SUMS", "log-smoke/env.log", "log-smoke/readout.log",
            "log-smoke/truth-control.json", "log-smoke/node-0/a.start", "log-smoke/node-0/a.end",
            "log-smoke/node-1/b.start", "log-smoke/node-1/b.end", "read/fs4-readout-smoke.json",
            "read/fs4-manifest-smoke.json", "fs4_t0_smoke_4242.out"]))
        self.assertIn(f"== fetch {len(names)} files\n", err)
        self.assertTrue(err.endswith("tar_rc=0\n"), err[-200:])
        self.assertEqual(err.count("tar_rc="), 1)

    def test_refusals_before_the_tar(self):
        for line, want in (("4242|fs4_t0_full|COMPLETED|0:0|s|e|1|8", "not fs4_t0_smoke"),
                           ("4242|fs4_t0_smoke|RUNNING|0:0|s|e|1|2", "has not ended (RUNNING)"),
                           ("4242|fs4_t0_smoke|PENDING|0:0|s|e|1|2", "has not ended (PENDING)"),
                           ("4243|fs4_t0_smoke|COMPLETED|0:0|s|e|1|2", "not fs4_t0_smoke"),
                           ("4242|fs4_t0_smoke|COMPLETED|0:0|s|e|1|2'\nprintf '%s\\n' '4242|x|y", "not exactly one record")):
            with self.subTest(line=line):
                self.sacct(line)
                rc, tar, err = self.run_f()
                self.assertEqual(rc, 3, err)
                self.assertIn(want, err)
                self.assertEqual(tar, b"")
                self.assertNotIn("tar_rc=", err)

    def test_usage(self):
        for kind, job in (("other", "4242"), ("smoke", "0"), ("smoke", "x")):
            rc, tar, err = self.run_f(kind, job)
            self.assertEqual(rc, 2, err)
            self.assertEqual(tar, b"")

    def test_inside_a_job(self):
        env = dict(os.environ, SLURM_JOB_ID="1", PATH=f"{self.d}/bin:/usr/bin:/bin")
        r = subprocess.run(["bash", "-s", "smoke", "4242"], stdin=open(self.f), capture_output=True, env=env, timeout=120)
        self.assertEqual(r.returncode, 3)
        self.assertIn("inside a job", r.stderr.decode())
        self.assertEqual(r.stdout, b"")

    def test_tar_rc_is_tars_own(self):
        """an unreadable file on the list: tar fails, and the last stderr line says so (the launcher then FETCH-FAILs)"""
        p = self.out / "log-smoke/env.log"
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
        """KI-117 detection (DIR-RULING-T0-FULL-CODE-1219): one leftover <product>.partial-<pid>.npz STOPs, exit 4,
        with its path; nothing is tarred. Each place: a product dir, the other mode's log, the root, and a name without
        the .npz suffix."""
        for rel in ("runs/x/fs4_a.npz.partial-1.npz", "log-full/node-0/b.partial-77.npz", "c.partial-1.npz",
                    "runs/y/fs4_b.npz.partial-5"):   # the last: KI-117's own <product>.partial-<pid> form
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
        (self.out / "log-smoke/READOUT").unlink()
        (self.out / "log-smoke/READOUT").symlink_to(self.out / "log-smoke/DONE")
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        self.assertNotIn("log-smoke/READOUT", tarfile.open(fileobj=io.BytesIO(tar)).getnames())


if __name__ == "__main__":
    unittest.main()
