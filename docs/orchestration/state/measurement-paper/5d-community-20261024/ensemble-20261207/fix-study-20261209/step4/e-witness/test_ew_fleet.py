#!/usr/bin/env python3
"""Tests of the E witness driver: the generator (make_ew_fleet.py), the launcher's gates (every refusal before any
connect), its step and fetch pass check, the login's two modes and the fetch script. Adapted from
fs4-t0-fleet-20261214/test_t0_fleet.py.

    python3 -B test_ew_fleet.py

The launcher runs as a copy whose constants block is rewritten to fixtures (a recording ssh stub, a fake ssh-keygen and
pmset, a fixture window.lock, OUTROOT and SNAPROOT in a private temp dir) with REPOROOT the real checkout, so M = HEAD
passes the pins gate when the bound files are committed. On Linux the copy sits in a git checkout whose HEAD commits
fleet-hosts.txt (fleet_test_support), so the real power predicate runs; on Darwin pmset is faked. The login and fetch
scripts run locally under bash with their constants blocks rewritten and fake sbatch/scontrol/squeue/scancel/sacct. The
deploy is a clone of a small git repo holding the bound files, where pins.json names two fake reference deploys; the
login copy's SUMS block is filled from that repo's bytes by make_ew_fleet.filled_login. The Login and Fetch classes need
GNU sha256sum: Linux only (they run on NERSC).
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
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[8]
_fts_path = next(str(p / "docs/orchestration/fleet-power/fleet_test_support.py") for p in Path(os.path.abspath(__file__)).parents
                 if (p / "docs/orchestration/fleet-power/fleet_test_support.py").is_file())
_fts_spec = importlib.util.spec_from_file_location("fleet_test_support", _fts_path)
fts = importlib.util.module_from_spec(_fts_spec)
_fts_spec.loader.exec_module(fts)
_mk = importlib.util.spec_from_file_location("make_ew_fleet", HERE / "make_ew_fleet.py")
mk = importlib.util.module_from_spec(_mk)
_mk.loader.exec_module(mk)
CONNECT, LOGIN, FETCH = HERE / "connect_e_witness.sh", HERE / "login_e_witness.sh", HERE / "fetch_e_witness.sh"
LINUX = sys.platform.startswith("linux")
FAMS = {"deploy": "DEPLOY", "submit": "SUBMIT", "fetch": "FETCH"}
JOBN = {"submit": "ew_witness"}
TS = "20261215T120000Z"
PKG = mk.PKG
WN, SN = "e-witness-20261218", "e-witness-20261218-stage"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(d, *a, check=True):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@invalid", "-c", "core.hooksPath=/dev/null",
                           "-C", str(d), *a], check=check, capture_output=True, text=True, env=fts.GIT_ENV)


def head():
    return git(REPO, "rev-parse", "HEAD").stdout.strip()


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
    rows = [f"token={token}", "lane=tier3-design", "issued_utc=2026-12-15T12:00:00Z", f"launch_by_utc={lb}",
            "reserve=cpu=0 gpu=0.5 pscratch=0 cfs=0", "fence=" + "a" * 64, f"families={families}"]
    return "\n".join(rows[:lines]) + "\n"


def token(mode):
    return f"ACK-COV2D-EW{FAMS[mode]}-{TS}"


class Generator(unittest.TestCase):
    def test_check_is_ok(self):
        self.assertEqual(mk.main(["--check"]), 0)

    def test_the_bound_list_is_what_the_job_reads_from_the_m_deploy(self):
        pins = json.loads((HERE / "pins.json").read_text())
        self.assertEqual(mk.BOUND, [f"{PKG}/e_witness.py", f"{PKG}/pins.json", f"{PKG}/sbatch_e_witness.sh",
                                    *sorted(pins["compare"]["sha256"])])
        rows = re.search(r"<<'SUMS'\n(.*?)SUMS\n", LOGIN.read_text(), re.S).group(1).splitlines()
        self.assertEqual(rows, [f"{sha((REPO / f).read_bytes())}  {f}" for f in mk.BOUND])
        for f, want in pins["compare"]["sha256"].items():
            self.assertIn(f"{want}  {f}", rows)

    def test_the_connect_pins_the_login_and_fetch(self):
        c = CONNECT.read_text()
        self.assertIn(f"\nSL_SHA={sha(LOGIN.read_bytes())}\nSF_SHA={sha(FETCH.read_bytes())}\n", c)

    def test_the_launcher_is_rendered(self):
        c = CONNECT.read_text()
        self.assertEqual(c.count("# >>> fleet power predicate: rendered from"), 1)
        self.assertEqual(c.count("# >>> fleet portability: rendered from"), 1)

    def test_the_package_is_active_in_login_pins(self):
        rows = (REPO / "docs/orchestration/login-pins.txt").read_text().splitlines()
        self.assertIn(f"ACTIVE {PKG}/connect_e_witness.sh", rows)

    def test_a_carriage_return_refuses_and_writes_nothing(self):
        d = Path(fts.mkdtemp("ewg-")).resolve()
        try:
            lp, cp, fp = d / "login.sh", d / "connect.sh", d / "fetch.sh"
            shutil.copy(LOGIN, lp)
            shutil.copy(CONNECT, cp)
            shutil.copy(FETCH, fp)
            lp.write_bytes(lp.read_bytes() + b"# a comment\r\n")
            before = {p: p.read_bytes() for p in (lp, cp, fp)}
            old = (mk.LOGIN, mk.CONNECT, mk.FETCH)
            mk.LOGIN, mk.CONNECT, mk.FETCH = lp, cp, fp
            try:
                for argv in (["--check"], []):
                    with self.subTest(argv=argv):
                        self.assertEqual(mk.main(argv), 1)
                        self.assertEqual({p: p.read_bytes() for p in (lp, cp, fp)}, before)
            finally:
                mk.LOGIN, mk.CONNECT, mk.FETCH = old
        finally:
            shutil.rmtree(d)

    def test_drift_is_refused(self):
        d = Path(fts.mkdtemp("ewg-")).resolve()
        try:
            for name in ("login", "connect", "unrendered"):
                with self.subTest(changed=name):
                    lp, cp = d / "login.sh", d / "connect.sh"
                    shutil.copy(LOGIN, lp)
                    shutil.copy(CONNECT, cp)
                    if name == "login":
                        t = lp.read_text()
                        row = next(r for r in t.splitlines() if r.endswith("  nd-unfolding/fs4t1_manifest.py"))
                        lp.write_text(t.replace(row, "0" * 64 + "  nd-unfolding/fs4t1_manifest.py"))
                    elif name == "connect":
                        cp.write_text(re.sub(r"^SF_SHA=.*$", "SF_SHA=" + "0" * 64, cp.read_text(), flags=re.M))
                    else:
                        un = mk.render_power.unrender(cp.read_text())
                        self.assertNotEqual(un, cp.read_text())
                        cp.write_text(un)
                    old = (mk.LOGIN, mk.CONNECT)
                    mk.LOGIN, mk.CONNECT = lp, cp
                    try:
                        self.assertEqual(mk.main(["--check"]), 1)
                    finally:
                        mk.LOGIN, mk.CONNECT = old
        finally:
            shutil.rmtree(d)


class Launcher(unittest.TestCase):
    """the launcher copy, every refusal before contact (the ssh stub must never run), check-only, a step, a fetch"""

    def setUp(self):
        d = self.d = Path(fts.mkdtemp("ewc-")).resolve()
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
        shutil.copy(LOGIN, self.pkg / "login_e_witness.sh")
        shutil.copy(FETCH, self.pkg / "fetch_e_witness.sh")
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
        self.m = head()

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
                    f'printf "Type: ssh-ed25519-cert-v01@openssh.com user certificate\\n        Valid: from 2026-12-15T00:00:00 to {end}\\n"')
        self.stub("ssh-keygen", body)

    def lock(self, *tokens, families=None, **kw):
        texts = []
        for t in tokens:
            if t.startswith("token="):
                texts.append(t)
            else:
                mode = next(m for m in FAMS if token(m) == t)
                fam = families if families is not None else JOBN.get(mode, "-")
                texts.append(block(t, families=fam, **kw))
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
        a = ["fetch", "4242"] if mode == "fetch" else [mode, self.m]
        return [token(mode), *a] + (["--check-only"] if check else [])

    # --- usage, token family, self sha
    def test_usage_refusals(self):
        t = token("deploy")
        for args in ([t], [t, "deploy"], [t, "deploy", self.m, "--check"], [t, "deploy", self.m, "--check-only", "x"],
                     [t, "queue", self.m], [t, "smoke", self.m], [t, "deploy", self.m[:39]], [t, "deploy", self.m.upper()],
                     [token("fetch"), "fetch"], [token("fetch"), "fetch", "smoke", "1"], [token("fetch"), "fetch", "0123"],
                     [token("fetch"), "fetch", "12x"], [token("fetch"), "fetch", "1", "--check"]):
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
                    self.refuses(2, a, f"not a cov2d ACK-COV2D-EW{FAMS[mode]}- token")
        for bad in (f"ACK-COV2D-EWDEPLOY-{TS}x", "ACK-COV2D-EWDEPLOY-20261215T1200Z", f"ACK-COV2D-FS4T0DEPLOY-{TS}",
                    f"PENDING-ACK-COV2D-EWDEPLOY-{TS}"):
            with self.subTest(token=bad):
                self.refuses(2, [bad, "deploy", self.m, "--check-only"], "not a cov2d")

    def test_the_go_sha_must_be_this_file(self):
        rc, out = self.run_c(*self.mode_args("deploy"), sha_of="0" * 64)
        self.assertEqual(rc, 3, out)
        self.assertIn("not the GO's", out)
        self.assertFalse(self.contacted())

    def test_check_only_passes_in_every_mode(self):
        for mode in FAMS:
            with self.subTest(mode=mode):
                self.lock(token(mode))
                rc, out = self.run_c(*self.mode_args(mode))
                self.assertEqual(rc, 0, out)
                self.assertIn(f"gates passed: launcher {sha(self.c.read_bytes())}, mode {mode}", out)
                self.assertIn("check-only: no connect made", out)
                self.assertFalse(self.contacted())
                if mode != "fetch":
                    self.assertIn(f"pins: the {len(mk.BOUND)} bound files are their blobs at M", out)

    # --- the snapshot
    def test_a_changed_login_is_refused_at_the_snapshot(self):
        p = self.pkg / "login_e_witness.sh"
        p.write_text(p.read_text() + "# changed\n")
        self.refuses(3, self.mode_args("deploy"), "not the pinned")

    def test_a_changed_fetch_is_refused_at_the_snapshot(self):
        self.lock(token("fetch"))
        p = self.pkg / "fetch_e_witness.sh"
        p.write_text(p.read_text() + "# changed\n")
        self.refuses(3, self.mode_args("fetch"), "not the pinned")

    def test_power_refused(self):
        fts.refuse_power(self.d, lambda: self.stub("pmset", "echo \"Now drawing from 'Battery Power'\"; echo ' -InternalBattery-0 (id=1)	12%; discharging;'"))
        rc, out = self.run_c(*self.mode_args("deploy"))
        self.assertEqual(rc, 3, out)
        self.assertIn("REFUSED", out)
        self.assertFalse(self.contacted())

    # --- the cov2d window
    def test_window_refusals(self):
        t = token("submit")
        cases = [
            ("no lock", None, "no window.lock"),
            ("another token", block(token("deploy")), "not exactly one block"),
            ("pending", block("PENDING-" + t + "-123", families="ew_witness"), "not exactly one block"),
            ("token not first", "lane=x\n" + block(t, families="ew_witness"), "not exactly one block"),
            ("twice", block(t, families="ew_witness") + "\n" + block(t, families="ew_witness"), "not exactly one block"),
            ("6 lines (rev 11/12)", block(t, lines=6), "not the 7-line rev-13 form"),
            ("8 lines", block(t, families="ew_witness") + "extra=1\n", "not the 7-line rev-13 form"),
            ("families with a space", block(t, families="ew_witness, x"), "not the 7-line rev-13 form"),
            ("launch_by passed", block(t, lb=utc(datetime.now(timezone.utc) - timedelta(seconds=5)) + "Z",
                                       families="ew_witness"), "is not ahead of"),
            ("launch_by no Z", block(t, lb=utc(datetime.now(timezone.utc) + timedelta(minutes=5)),
                                     families="ew_witness"), "not the 7-line rev-13 form"),
            ("families lacks the job", block(t, families="fs4_t0_full"), "do not name ew_witness"),
            ("families a prefix", block(t, families="ew_witnessx"), "do not name ew_witness"),
            ("families '-'", block(t, families="-"), "do not name ew_witness"),
        ]
        for name, text, want in cases:
            with self.subTest(case=name):
                lp = self.d / "window.lock"
                if text is None:
                    lp.unlink(missing_ok=True)
                else:
                    lp.write_text(text)
                self.refuses(3, self.mode_args("submit"), want)

    def test_a_mode_that_submits_nothing_needs_families_dash(self):
        for mode in ("deploy", "fetch"):
            with self.subTest(mode=mode):
                self.lock(token(mode), families="ew_witness")
                self.refuses(3, self.mode_args(mode), "families must be '-'")

    def test_the_held_block_is_found_among_others(self):
        t = token("submit")
        (self.d / "window.lock").write_text(block(token("deploy")) + "\n" + block("PENDING-" + t + "-1", families="x")
                                            + "\n" + block(t, families="ensarra_first_set,ew_witness"))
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
                           'printf "        Valid: from 2026-12-15T00:00:00 to 2030-01-01T00:00:00\\n        Valid: from 2026-12-15T00:00:00 to 2030-01-01T00:00:00\\n"'),
                           ("no Valid", 'echo "Type: x"'), ("forever", 'printf "        Valid: forever\\n"'),
                           ("a good line, then keygen fails",
                            'printf "        Valid: from 2026-12-15T00:00:00 to 2030-01-01T00:00:00\\n"; exit 1'),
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
                         'printf "        Valid: from 2026-12-15T00:00:00 to %s\\n" "$end"')
        rc, out = self.run_c(*self.mode_args("deploy", check=False))
        self.assertEqual(rc, 4, out)
        self.assertIn("STOP before step s: cert", out)
        self.assertFalse(self.contacted())
        self.assertEqual((self.d / "kg-n").read_text().strip(), "2")
        o = next((self.d / "out").iterdir())
        self.assertEqual((o / "s-rc.txt").read_text().strip(), "4")

    def test_the_cert_is_read_only_by_ssh_keygen_and_its_path_is_never_printed(self):
        self.assertEqual(stat.S_IMODE(self.cert.stat().st_mode), 0)
        rc, out = self.run_c(*self.mode_args("deploy", check=False))
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.d / "keygen-argv").read_text().split(), ["-L", "-f", str(self.cert)])
        self.assertNotIn(str(self.cert), out)
        outdir = next((self.d / "out").iterdir())
        for p in outdir.rglob("*"):
            if p.is_file():
                self.assertNotIn(str(self.cert).encode(), p.read_bytes(), p.name)
        self.assertIn(f"CertificateFile={self.cert}", (self.d / "ssh-argv").read_text().splitlines())

    # --- blinding, pins
    def set_login(self, text):
        (self.pkg / "login_e_witness.sh").write_text(text)
        c = self.c.read_text()
        self.c.write_text(re.sub(r"^SL_SHA=.*$", f"SL_SHA={sha(text.encode())}", c, flags=re.M))

    def test_a_tape_path_in_the_snapshot_is_refused(self):
        self.set_login((self.pkg / "login_e_witness.sh").read_text() + "# /pscratch/x/.tape/y\n")
        self.refuses(6, self.mode_args("deploy"), "blinding")

    def test_pins_refusals(self):
        self.refuses(7, [token("deploy"), "deploy", "0" * 40, "--check-only"], "is not an object")
        tree = git(REPO, "rev-parse", "HEAD^{tree}").stdout.strip()
        self.refuses(7, [token("deploy"), "deploy", tree, "--check-only"], "is a tree, not a commit")
        t = (self.pkg / "login_e_witness.sh").read_text()
        row = next(r for r in t.splitlines() if r.endswith("  nd-unfolding/fs4_manifest.py"))
        self.set_login(t.replace(row, "0" * 64 + "  nd-unfolding/fs4_manifest.py"))
        self.refuses(7, self.mode_args("deploy"), "nd-unfolding/fs4_manifest.py at M is")
        self.set_login(t.replace(row, row + "x"))
        self.refuses(7, self.mode_args("deploy"), "is not a file at M")
        self.set_login(t.replace(row, row.split("  ")[0]))
        self.refuses(7, self.mode_args("deploy"), "malformed bound row")
        # an M whose pins.json differs from this checkout's: the pins gate catches it before contact
        first = git(REPO, "rev-list", "--max-parents=0", "HEAD").stdout.split()[0]
        self.set_login(t)
        self.refuses(7, [token("deploy"), "deploy", first, "--check-only"], "is not a file at M")

    # --- a real step: OUT, its files, what is sent
    def ignored(self, o, kind):
        rels = sorted(str(p.relative_to(o)) for p in o.rglob("*") if p.is_file())
        base = HERE.relative_to(REPO) / "receipts" / f"{kind}-20261215T000000Z"
        r = subprocess.run(["git", "-C", str(REPO), "check-ignore", "--no-index", "--stdin"],
                           input="".join(f"{base / x}\n" for x in rels), capture_output=True, text=True)
        self.assertIn(r.returncode, (0, 1), r.stderr)
        return sorted(str(Path(x).relative_to(base)) for x in r.stdout.splitlines())

    def test_a_step_sends_the_hashed_login_and_records_the_out(self):
        self.lock(token("submit"))
        (self.d / "ssh-out").write_text("SUBMIT-OK\n")
        os.umask(0o002)
        rc, out = self.run_c(*self.mode_args("submit", check=False))
        self.assertEqual(rc, 0, out)
        o = next((self.d / "out").iterdir())
        self.assertRegex(o.name, r"^submit-\d{8}T\d{6}Z$")
        self.assertEqual((self.d / "ssh-stdin").read_bytes(), (self.pkg / "login_e_witness.sh").read_bytes())
        argv = (self.d / "ssh-argv").read_text().splitlines()
        self.assertEqual(argv[-1], f"exec timeout -k 10 1500 nice -n 19 bash -s submit {self.m}")
        self.assertEqual(argv[-2], "saul.nersc.gov")
        self.assertIn("-F", argv)
        self.assertEqual(sorted(p.name for p in o.iterdir()), sorted(
            ["preflight.txt", "remote-commands.txt", "script-sha256.txt", "launcher-sha256.txt", "window.txt", "utc.txt",
             "s.out.txt", "s.err.txt", "s-rc.txt"]))
        self.assertEqual((o / "s.out.txt").read_text(), "SUBMIT-OK\n")
        gates = [x for x in out.splitlines() if x.startswith("gates passed: ")]
        self.assertEqual(len(gates), 1, out)
        self.assertEqual((o / "preflight.txt").read_text(), gates[0] + "\n")
        self.assertEqual(self.ignored(o, "submit"), [])
        self.assertEqual(stat.S_IMODE(o.stat().st_mode), 0o700)
        for p in o.iterdir():
            self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600, p.name)
        self.assertIn("token " + token("submit"), (o / "window.txt").read_text())

    def test_the_step_rc_is_the_exit(self):
        (self.d / "ssh-rc").write_text("5\n")
        rc, out = self.run_c(*self.mode_args("deploy", check=False))
        self.assertEqual(rc, 5, out)
        self.assertIn("step s ssh_rc=5", out)

    # --- fetch: the pass check and the unpack
    GOOD = [f"{WN}/status.json", f"{WN}/pre.json", f"{WN}/compare.json", f"{WN}/node.txt", f"{WN}/SHA256SUMS",
            f"{WN}/logs/E1_-.log", f"{WN}/logs/E1_-.rc", f"{WN}/argv/E1_-.argv0", f"{SN}/slurm-4242.out",
            f"{SN}/slurm-4242.err"]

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

    def run_fetch(self):
        self.lock(token("fetch"))
        return self.run_c(*self.mode_args("fetch", check=False))

    def test_a_fetch_that_passes_is_unpacked(self):
        self.fetch_reply(self.GOOD)
        rc, out = self.run_fetch()
        self.assertEqual(rc, 0, out)
        self.assertIn(f"FETCH-PASS: {len(self.GOOD)} files", out)
        o = next((self.d / "out").iterdir())
        self.assertRegex(o.name, r"^fetch-\d{8}T\d{6}Z$")
        self.assertEqual((o / "pass-check.txt").read_text(),
                         f"pass-check: ssh_rc=0 tar_rc_lines=1 tar_rc0=1 fetch_said={len(self.GOOD)} tar_members={len(self.GOOD)}\n")
        renamed = [g for g in self.GOOD if g.endswith((".out", ".err", ".log"))]
        self.assertEqual(sorted(str(p.relative_to(o / "root")) for p in (o / "root").rglob("*") if p.is_file()),
                         sorted(g + ".txt" if g in renamed else g for g in self.GOOD))
        self.assertEqual(sorted((o / "root-renames.txt").read_text().splitlines()), sorted(f"{g} -> {g}.txt" for g in renamed))
        self.assertEqual(self.ignored(o, "fetch"), ["fetch.out"])
        self.assertEqual((o / "FETCH-SHA256.txt").read_text().split()[0], sha((o / "fetch.out").read_bytes()))
        self.assertEqual((self.d / "ssh-argv").read_text().splitlines()[-1], "exec timeout -k 10 900 nice -n 19 bash -s 4242")
        self.assertEqual((self.d / "ssh-stdin").read_bytes(), (self.pkg / "fetch_e_witness.sh").read_bytes())

    def test_a_renamed_member_clash_fails(self):
        self.fetch_reply(self.GOOD + [f"{WN}/logs/E1_-.log.txt"])
        rc, out = self.run_fetch()
        self.assertEqual(rc, 9, out)
        self.assertIn(f"FETCH-FAIL: root/{WN}/logs/E1_-.log.txt exists", out)

    def test_fetch_pass_check_failures(self):
        n = len(self.GOOD)
        cases = [
            ("no tar_rc", dict(tar_rc_lines=()), "tar_rc_lines=0"),
            ("tar_rc 2", dict(tar_rc_lines=("tar_rc=2",)), "tar_rc0=0"),
            ("two tar_rc", dict(tar_rc_lines=("tar_rc=0", "tar_rc=0")), "tar_rc_lines=2"),
            ("count differs", dict(said=n + 1), f"fetch_said={n + 1} tar_members={n}"),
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
                                    ("a product", self.GOOD + [f"{WN}/runs/E1/pfb_E1_b-_j-.npz"], None),
                                    ("a witness-root file off the list", self.GOOD + [f"{WN}/other.json"], None),
                                    ("another job's slurm out", self.GOOD + [f"{SN}/slurm-1.out"], None),
                                    ("a nested log", self.GOOD + [f"{WN}/logs/a/b"], None),
                                    ("dot-dot", self.GOOD + [f"{WN}/logs/../../x"], None),
                                    ("one dot-dot", self.GOOD + [f"{WN}/logs/.."], None),
                                    ("absolute", self.GOOD + [f"/{WN}/pre.json"], None),
                                    ("a link", self.GOOD, f"{WN}/logs/link")):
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


def ref_deploy(d, name):
    r = d / name
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    (r / "setup_salloc_env.sh").write_text("# ref\n")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", name)
    return r, git(r, "rev-parse", "HEAD").stdout.strip()


def bound_repo(d, edit=None):
    """a git repo on branch main holding the bound files at their repo paths; its pins.json names two local reference
    deploys (git repos) in place of the pscratch ones; edit(pins, refs) may change them further"""
    refs = {k: ref_deploy(d, f"ref-{k}") for k in ("t0", "e1")}
    pins = json.loads((HERE / "pins.json").read_text())
    for k, (path, pin) in refs.items():
        pins[k]["deploy"], pins[k]["pin"] = str(path), pin
    if edit:
        edit(pins, refs)
    r = d / "src"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    files = {}
    for rel in mk.BOUND:
        p = r / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        b = json.dumps(pins, indent=1, sort_keys=True).encode() + b"\n" if rel.endswith("/pins.json") else (REPO / rel).read_bytes()
        p.write_bytes(b)
        files[rel] = b
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "bound files")
    return r, git(r, "rev-parse", "HEAD").stdout.strip(), files, refs


@unittest.skipUnless(LINUX, "the login runs on NERSC Linux: GNU sha256sum --strict")
class Login(unittest.TestCase):
    """login_e_witness.sh run locally: its constants rewritten to fixtures, fake Slurm commands"""

    def setUp(self):
        self.fixture()

    def fixture(self, edit=None):
        d = self.d = Path(fts.mkdtemp("ewl-")).resolve()
        for x in ("bin", "jbin"):
            (d / x).mkdir()
        self.src, self.m, files, self.refs = bound_repo(d, edit)
        self.deploy, self.stage, self.w = d / "deploy", d / "stage", d / "W"
        self.login = d / "login.sh"
        self.login.write_text(rewrite_block(mk.filled_login(LOGIN.read_text(), files), dict(
            D=str(self.deploy), STAGE=str(self.stage), W=str(self.w), URL=str(self.src), NHOME=str(d),
            JPATH=f"{d}/jbin", NPY=sys.executable)))
        self.stub("jbin/sbatch", 'printf "%s\\n" "$@" > "$D/sbatch-argv"; /usr/bin/env > "$D/sbatch-env"; echo "Submitted batch job 4242"')
        self.readback("ew_witness", "gpu_debug", "1", "00:30:00")
        self.stub("bin/squeue", '[ -f "$D/squeue-out" ] && cat "$D/squeue-out"; exit 0')
        self.stub("bin/scancel", 'echo "$@" > "$D/scancel-argv"')

    def tearDown(self):
        shutil.rmtree(self.d)

    def stub(self, rel, body):
        p = self.d / rel
        p.write_text(f"#!/bin/bash\nD={self.d}\n{body}\n")
        p.chmod(0o755)

    def readback(self, jn, qos, nn, tl, jid="4242"):
        self.stub("bin/scontrol", f'echo "JobId={jid} JobName={jn} UserId=x QOS={qos} NumNodes={nn} TimeLimit={tl} Other=1"')

    def run_l(self, mode, m=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM")}
        env.update(PATH=f"{self.d}/bin:/usr/bin:/bin", TMPDIR=str(self.d))
        with open(self.login) as fh:
            r = subprocess.run(["bash", "-s", mode, m or self.m], stdin=fh, capture_output=True, text=True, env=env,
                               timeout=300)
        return r.returncode, r.stdout + r.stderr

    def deployed(self):
        rc, out = self.run_l("deploy")
        self.assertEqual(rc, 0, out)

    def test_deploy(self):
        rc, out = self.run_l("deploy")
        self.assertEqual(rc, 0, out)
        self.assertIn(f"bound: the {len(mk.BOUND)} bound files in the deploy are their bytes at M", out)
        self.assertIn(f"DEPLOY-OK M={self.m}", out)
        self.assertEqual(git(self.deploy, "rev-parse", "HEAD").stdout.strip(), self.m)
        self.assertTrue(self.stage.is_dir())
        self.assertEqual(stat.S_IMODE(self.stage.stat().st_mode), 0o755)
        self.assertFalse(self.w.exists())

    def test_deploy_refuses_an_existing_deploy_or_stage(self):
        for p in (self.deploy, self.stage):
            with self.subTest(p=p.name):
                p.mkdir()
                rc, out = self.run_l("deploy")
                self.assertEqual(rc, 3, out)
                self.assertIn(f"STOP: {p} exists", out)
                p.rmdir()

    def test_deploy_refuses_m_off_main_and_changed_bytes(self):
        git(self.src, "checkout", "-q", "-b", "side")
        (self.src / "nd-unfolding/fs4_manifest.py").write_text("changed\n")
        git(self.src, "commit", "-qam", "side")
        side = git(self.src, "rev-parse", "HEAD").stdout.strip()
        git(self.src, "checkout", "-q", "main")
        rc, out = self.run_l("deploy", side)
        self.assertEqual(rc, 9, out)
        self.assertIn("M is not on origin/main", out)
        self.assertFalse(self.stage.exists())
        shutil.rmtree(self.deploy)
        git(self.src, "merge", "-q", "--ff-only", "side")
        rc, out = self.run_l("deploy", side)
        self.assertEqual(rc, 9, out)
        self.assertIn("the bound files differ", out)
        self.assertFalse(self.stage.exists())

    def test_usage_and_inside_a_job(self):
        for mode, m, want in (("queue", self.m, "unknown mode"), ("fetch", self.m, "unknown mode"),
                              ("deploy", "x" * 40, "M is not 40 hex")):
            rc, out = self.run_l(mode, m)
            self.assertEqual(rc, 2, out)
            self.assertIn(want, out)
        env = dict(os.environ, SLURM_JOB_ID="1", PATH=f"{self.d}/bin:/usr/bin:/bin")
        with open(self.login) as fh:
            r = subprocess.run(["bash", "-s", "deploy", self.m], stdin=fh, capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 3)
        self.assertIn("inside a job", r.stdout)

    def test_submit_sends_the_job_and_reads_it_back(self):
        self.deployed()
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 0, out)
        self.assertIn("SUBMITTED JobId=4242 JobName=ew_witness QOS=gpu_debug NumNodes=1 TimeLimit=00:30:00", out)
        self.assertIn(f"SUBMIT-OK M={self.m}", out)
        for k, (path, pin) in self.refs.items():
            self.assertIn(f"reference deploy: {path} at {pin}, clean", out)
        # the exact argv (DIR-RULING-EW-QOS-B-1218): the QOS is REQUESTED as debug, before the script; gpu_debug is only
        # Slurm's readback name (README, "Real-Slurm premise")
        self.assertEqual((self.d / "sbatch-argv").read_text().splitlines(), [
            "-q", "debug", f"{self.deploy}/{PKG}/sbatch_e_witness.sh", str(self.deploy), self.m])
        env = dict(l.split("=", 1) for l in (self.d / "sbatch-env").read_text().splitlines() if "=" in l)
        self.assertEqual(env.get("HOME"), str(self.d))
        self.assertFalse(any(k.startswith("SLURM") for k in env))
        self.assertFalse((self.d / "scancel-argv").exists())

    def test_no_sbatch_argument_requests_gpu_debug(self):
        # a request naming gpu_debug is refused on Perlmutter (the 2026-12-18 submit, s.out.txt); only -q debug may be sent
        self.deployed()
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 0, out)
        argv = (self.d / "sbatch-argv").read_text().splitlines()
        self.assertFalse([a for a in argv if "gpu_debug" in a], argv)
        self.assertEqual(argv.index("debug"), argv.index("-q") + 1)
        self.assertLess(argv.index("-q"), argv.index(f"{self.deploy}/{PKG}/sbatch_e_witness.sh"))

    def test_a_child_that_reads_stdin_cannot_eat_the_script(self):
        self.deployed()
        # sbatch runs under env -i PATH=$JPATH: the stub names /bin/cat (a bare cat is not found there, and its
        # redirect alone would leave the empty file this test reads, whatever stdin held)
        self.stub("jbin/sbatch", '/bin/cat > "$D/sbatch-stdin"; echo "Submitted batch job 4242"')
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 0, out)
        self.assertIn("SUBMIT-OK", out)
        self.assertNotIn("command not found", out)
        self.assertEqual((self.d / "sbatch-stdin").read_bytes(), b"")
        self.assertRegex(out, r"(?m)^end=\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")   # the script ran to its own end

    def test_submit_readback_mismatches_cancel(self):
        self.deployed()
        for jn, qos, nn, tl in (("ew_witnessx", "gpu_debug", "1", "00:30:00"), ("ew_witness", "debug", "1", "00:30:00"),
                                ("ew_witness", "gpu_regular", "1", "00:30:00"), ("ew_witness", "regular", "1", "00:30:00"),
                                ("ew_witness", "premium", "1", "00:30:00"), ("ew_witness", "shared", "1", "00:30:00"),
                                ("ew_witness", "gpu_debugx", "1", "00:30:00"), ("ew_witness", "gpu_debug", "2", "00:30:00"),
                                ("ew_witness", "gpu_debug", "1", "00:45:00")):
            with self.subTest(readback=(jn, qos, nn, tl)):
                (self.d / "scancel-argv").unlink(missing_ok=True)
                self.readback(jn, qos, nn, tl)
                rc, out = self.run_l("submit")
                self.assertEqual(rc, 5, out)
                self.assertIn("cancelled", out)
                self.assertEqual((self.d / "scancel-argv").read_text().split(), ["4242"])

    def test_submit_accepts_a_gpu_debug_variant_and_a_node_range(self):
        self.deployed()
        self.readback("ew_witness", "gpu_debug_preempt", "1-1", "00:30:00")
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 0, out)

    def test_submit_refusals(self):
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "no deploy" in out), (9, True), out)
        self.deployed()
        self.stage.rmdir()
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "no stage" in out), (3, True), out)
        self.stage.mkdir()
        self.w.mkdir()
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "exists (a fresh witness root only)" in out), (3, True), out)
        self.w.rmdir()
        (self.d / "squeue-out").write_text("99 ew_witness\n")
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "already queued" in out), (3, True), out)
        (self.d / "squeue-out").write_text("98 ew_witness_other\n")
        rc, out = self.run_l("submit")
        self.assertEqual(rc, 0, out)
        (self.d / "squeue-out").unlink()
        self.stub("jbin/sbatch", 'echo "sbatch: error: denied"; exit 1')
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "no job id from sbatch" in out), (5, True), out)
        self.assertFalse((self.d / "scancel-argv").exists())
        self.stub("jbin/sbatch", 'echo "Submitted batch job 4242"; exit 1')
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "cancelled" in out), (5, True), out)

    def test_submit_refuses_a_reference_deploy_off_its_pin_or_dirty(self):
        self.deployed()
        path, pin = self.refs["e1"]
        (path / "x").write_text("x\n")
        rc, out = self.run_l("submit")
        self.assertEqual((rc, f"the reference deploy {path} is not clean" in out), (4, True), out)
        git(path, "add", "x")
        git(path, "commit", "-q", "-m", "moved")
        rc, out = self.run_l("submit")
        self.assertEqual((rc, f"not its pin {pin}" in out), (4, True), out)
        self.assertFalse((self.d / "sbatch-argv").exists())
        shutil.rmtree(self.refs["t0"][0])
        git(path, "reset", "-q", "--hard", pin)
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "no reference deploy" in out), (4, True), out)

    def test_submit_refuses_a_pins_json_that_names_other_than_two_absolute_deploys(self):
        def extra_row(pins, refs):   # a newline in a deploy path makes a third, well-formed row
            (p0, _), (p1, pin1) = refs["t0"], refs["e1"]
            pins["t0"]["deploy"] = f"{p1} {pin1}\n{p0}"

        def relative(pins, refs):    # a relative path that resolves from the login's cwd
            pins["t0"]["deploy"] = os.path.relpath(refs["t0"][0], os.getcwd())

        for name, edit, want in (("three rows", extra_row, "pins.json names 3 reference deploys, not 2"),
                                 ("relative", relative, "is malformed")):
            with self.subTest(name):
                shutil.rmtree(self.d)
                self.fixture(edit)
                self.deployed()
                rc, out = self.run_l("submit")
                self.assertEqual(rc, 4, out)
                self.assertIn(want, out)
                self.assertFalse((self.d / "sbatch-argv").exists())

    def test_a_dirty_or_moved_deploy_is_refused_at_submit(self):
        self.deployed()
        (self.deploy / "x").write_text("x\n")
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "the deploy is not clean" in out), (9, True), out)
        (self.deploy / "x").unlink()
        git(self.deploy, "commit", "-q", "--allow-empty", "-m", "moved")
        rc, out = self.run_l("submit")
        self.assertEqual((rc, "not M" in out), (9, True), out)
        self.assertFalse((self.d / "sbatch-argv").exists())


@unittest.skipUnless(LINUX, "the fetch runs on NERSC Linux")
class Fetch(unittest.TestCase):
    LISTED = [f"{WN}/status.json", f"{WN}/pre.json", f"{WN}/compare.json", f"{WN}/node.txt", f"{WN}/SHA256SUMS",
              f"{WN}/logs/pre.log", f"{WN}/logs/E1_-.log", f"{WN}/logs/E1_-.rc", f"{WN}/logs/E1_-.time",
              f"{WN}/argv/E1_-.argv0", f"{SN}/slurm-4242.out", f"{SN}/slurm-4242.err"]
    UNLISTED = [f"{WN}/runs/E1/pfb_E1_b-_j-.npz", f"{SN}/slurm-1.out", f"{WN}/other.txt"]

    def setUp(self):
        d = self.d = Path(fts.mkdtemp("ewf-")).resolve()
        (d / "bin").mkdir()
        self.base = d / "base"
        for rel in self.LISTED + self.UNLISTED:
            p = self.base / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(rel + "\n")
        self.f = d / "fetch.sh"
        self.f.write_text(rewrite_block(FETCH.read_text(), dict(BASE=str(self.base))))
        self.sacct("4242|ew_witness|COMPLETED|0:0|s|e|600|1")

    def tearDown(self):
        shutil.rmtree(self.d)

    def sacct(self, line):
        p = self.d / "bin/sacct"
        p.write_text(f"#!/bin/bash\nprintf '%s\\n' '{line}'\n")
        p.chmod(0o755)

    def run_f(self, job="4242", env_extra=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM")}
        env["PATH"] = f"{self.d}/bin:/usr/bin:/bin"
        env.update(env_extra or {})
        with open(self.f) as fh:
            r = subprocess.run(["bash", "-s", job], stdin=fh, capture_output=True, env=env, timeout=120)
        return r.returncode, r.stdout, r.stderr.decode()

    def test_the_fixed_list_is_tarred_and_counted(self):
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        names = sorted(tarfile.open(fileobj=io.BytesIO(tar)).getnames())
        self.assertEqual(names, sorted(self.LISTED))
        self.assertIn(f"== fetch {len(names)} files\n", err)
        self.assertTrue(err.endswith("tar_rc=0\n"), err[-200:])
        self.assertEqual(err.count("tar_rc="), 1)

    def test_a_failed_job_still_fetches_what_exists(self):
        shutil.rmtree(self.base / WN)
        self.sacct("4242|ew_witness|FAILED|2:0|s|e|60|1")
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        self.assertEqual(sorted(tarfile.open(fileobj=io.BytesIO(tar)).getnames()),
                         [f"{SN}/slurm-4242.err", f"{SN}/slurm-4242.out"])

    def test_refusals_before_the_tar(self):
        for line, want in (("4242|fs4_t0_full|COMPLETED|0:0|s|e|1|8", "not ew_witness"),
                           ("4242|ew_witness|RUNNING|0:0|s|e|1|1", "has not ended (RUNNING)"),
                           ("4242|ew_witness|PENDING|0:0|s|e|1|1", "has not ended (PENDING)"),
                           ("4243|ew_witness|COMPLETED|0:0|s|e|1|1", "not ew_witness"),
                           ("4242|ew_witness|COMPLETED|0:0|s|e|1|1'\nprintf '%s\\n' '4242|x|y", "not exactly one record")):
            with self.subTest(line=line):
                self.sacct(line)
                rc, tar, err = self.run_f()
                self.assertEqual(rc, 3, err)
                self.assertIn(want, err)
                self.assertEqual(tar, b"")
                self.assertNotIn("tar_rc=", err)

    def test_usage_and_inside_a_job(self):
        for job in ("0", "x", "", "01"):
            rc, tar, err = self.run_f(job)
            self.assertEqual(rc, 2, err)
            self.assertEqual(tar, b"")
        rc, tar, err = self.run_f(env_extra={"SLURM_JOB_ID": "1"})
        self.assertEqual(rc, 3, err)
        self.assertIn("inside a job", err)
        self.assertEqual(tar, b"")

    def test_tar_rc_is_tars_own(self):
        p = self.base / WN / "pre.json"
        p.chmod(0)
        try:
            rc, tar, err = self.run_f()
        finally:
            p.chmod(0o644)
        self.assertEqual(rc, 0, err)
        last = err.rstrip("\n").splitlines()[-1]
        self.assertRegex(last, r"^tar_rc=[1-9][0-9]*$")
        self.assertEqual(err.count("tar_rc="), 1)

    def test_a_linked_file_is_left_out(self):
        p = self.base / WN / "node.txt"
        p.unlink()
        p.symlink_to(self.base / WN / "pre.json")
        rc, tar, err = self.run_f()
        self.assertEqual(rc, 0, err)
        self.assertNotIn(f"{WN}/node.txt", tarfile.open(fileobj=io.BytesIO(tar)).getnames())


if __name__ == "__main__":
    unittest.main()
