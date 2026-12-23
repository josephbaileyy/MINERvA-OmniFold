"""Tests of the fleet portability family (the director's ruling, 2026-12-14): portable.sh, awake_linux.sh,
ledger_linux.sh and render_portable.py; their rendering into the 11 live ensemble launchers (rows 1-11), and the
eavail139 forms on the committed order3 scripts, which #2166 renders itself.

The helpers run here under bash with /usr/bin/uname swapped for a fake (so either arm runs on any host) and
/home/agent swapped for a temp dir, the same textual rewrite the package tests make of a launcher's constants. The
Linux arm needs GNU date and stat; those tests skip on a host without them.
"""
import calendar
import importlib.util
import os
import re
import shutil
import stat
import sys
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
_s = importlib.util.spec_from_file_location("render_power", HERE / "render_power.py")
rp = importlib.util.module_from_spec(_s)
_s.loader.exec_module(rp)
rq = rp.render_portable
_f = importlib.util.spec_from_file_location("fleet_test_support", HERE / "fleet_test_support.py")
fts = importlib.util.module_from_spec(_f)
_f.loader.exec_module(fts)
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
V = "docs/orchestration/state/v2-20261130/eavail139/binding-order3/"
P_LAUNCHERS = [E + p for p in (
    "copy-20261209/connect_ensemble_copy.sh", "ll5d-launch-20261209/connect_ll5d.sh",
    "final-members-20261210/connect_f.sh", "arrays-a-20261210/connect_arrays_a.sh",
    "refree-leg-20261210/connect_refree.sh", "verify-arrays-20261211/connect_verify.sh",
    "model-spread-b-20261211/connect_ms.sh", "tapestage-20261212/connect_tapestage.sh",
    "stage0fetch-20261212/connect_tapestage.sh", "ll5d-datacentral-mprime-20261213/connect_dc.sh",
    "f0-20261213/stage/connect_f0_stage.sh", "laterals139-rebind-20261215/connect_rebind.sh")]
E_LAUNCHERS = [V + "eav139_order3_connect.sh", V + "eav139_order3_stage_connect.sh"]
NONE_LAUNCHERS = [V + "cleanup-r7/o3r7-cleanup.sh"]


def gnu():
    try:
        return "GNU" in subprocess.run(["/usr/bin/date", "--version"], capture_output=True, text=True).stdout \
            and "GNU" in subprocess.run(["/usr/bin/stat", "--version"], capture_output=True, text=True).stdout
    except OSError:
        return False


class Helpers(unittest.TestCase):
    """portable.sh and awake_linux.sh, run under bash"""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="pf-")).resolve()
        os.chmod(self.d, 0o700)
        self.home = self.d / "agent"
        self.home.mkdir(mode=0o700)
        self.os_name = "Linux"
        self.uname = self.d / "uname"
        self.uname.write_text('#!/bin/sh\n[ -n "$UNAME_FAIL" ] && { echo Linux; exit 1; }\necho "$FAKE_OS"\n')
        self.uname.chmod(0o755)
        src = (HERE / "portable.sh").read_text()
        self.assertEqual(src.count("/usr/bin/uname"), 1)
        self.helper = self.d / "portable.sh"
        # /home/agent first: the fake uname's own path may contain /home/agent (TMPDIR under $HOME on the fleet)
        self.helper.write_text(src.replace("/home/agent", str(self.home)).replace("/usr/bin/uname", str(self.uname)))

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_sh(self, body, consts=None, env=None):
        c = dict(LOCK="/Users/josephbailey/.cov2d/window.lock", CAFF='"/usr/bin/caffeinate -is"',
                 SNAPROOT="/private/var/folders/gn/_qj5k2lj0cgfdp5p263yqcm80000gn/T/ens-snap", STAT="/usr/bin/stat")
        c.update(consts or {})
        script = "set -u\numask 0002\n" + "".join(f"{k}={v}\n" for k, v in c.items()) + f". {self.helper}\n" + body
        e = dict(os.environ, FAKE_OS=self.os_name, **(env or {}))
        return subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=e, timeout=30)

    # --- dispatch
    def test_unknown_os_refuses(self):
        self.os_name = "FreeBSD"
        r = self.run_sh("echo REACHED")
        self.assertEqual(r.returncode, 3)
        self.assertIn("REFUSED: portability: unsupported OS", r.stdout)
        self.assertNotIn("REACHED", r.stdout)

    def test_uname_failing_refuses_even_if_it_prints_linux(self):
        r = self.run_sh("echo REACHED", env=dict(UNAME_FAIL="1"))
        self.assertEqual(r.returncode, 3)
        self.assertNotIn("REACHED", r.stdout)

    def test_darwin_arm_keeps_the_constants_and_defines_the_bsd_commands(self):
        self.os_name = "Darwin"
        r = self.run_sh('echo "$LOCK|$CAFF|$SNAPROOT"; type pf_epoch pf_stat_mp pf_stat_lp')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("/Users/josephbailey/.cov2d/window.lock|/usr/bin/caffeinate -is|/private/var/folders/", r.stdout)
        self.assertIn('TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$1" +%s', r.stdout)
        self.assertIn("\"$STAT\" -f '%u %Mp%Lp' \"$1\"", r.stdout)
        self.assertIn("\"$STAT\" -f '%u %Lp' \"$1\"", r.stdout)
        self.assertFalse((self.home / ".fleet-snap").exists())

    # --- Linux: b, c, d
    @unittest.skipUnless(gnu(), "needs GNU date and stat")
    def test_linux_maps_the_laptop_literals(self):
        r = self.run_sh('echo "$LOCK|$CAFF|$SNAPROOT"')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), f"{self.home}/.cov2d/window.lock|/usr/bin/env|{self.home}/.fleet-snap/ens-snap")
        for p in (self.home / ".fleet-snap", self.home / ".fleet-snap/ens-snap"):
            self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o700)

    @unittest.skipUnless(gnu(), "needs GNU date and stat")
    def test_linux_leaves_fixture_constants_alone(self):
        r = self.run_sh('echo "$LOCK|$CAFF|$SNAPROOT"', consts=dict(LOCK="/x/lock", CAFF='""', SNAPROOT="/x/snap"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "/x/lock||/x/snap")
        self.assertFalse((self.home / ".fleet-snap").exists())

    @unittest.skipUnless(gnu(), "needs GNU date and stat")
    def test_linux_caff_runs_the_command_unchanged(self):
        r = self.run_sh('$CAFF /bin/sh -c "echo ran \\$0" arg0; echo "rc=$?"')
        self.assertEqual(r.stdout.split(), ["ran", "arg0", "rc=0"], r.stderr)
        r = self.run_sh('$CAFF /bin/sh -c "exit 7"; echo "rc=$?"')
        self.assertIn("rc=7", r.stdout)

    @unittest.skipUnless(gnu(), "needs GNU date and stat")
    def test_linux_snaproot_wrong_mode_refuses(self):
        for rel, mode in ((".fleet-snap", 0o750), (".fleet-snap/ens-snap", 0o755), (".fleet-snap/ens-snap", 0o600)):
            with self.subTest(rel=rel, mode=oct(mode)):
                shutil.rmtree(self.home / ".fleet-snap", ignore_errors=True)
                (self.home / ".fleet-snap/ens-snap").mkdir(parents=True, mode=0o700)
                os.chmod(self.home / ".fleet-snap", 0o700)
                os.chmod(self.home / rel, mode)
                r = self.run_sh("echo REACHED")
                self.assertEqual(r.returncode, 3, r.stdout)
                self.assertIn("not %s 700" % os.getuid(), r.stdout)
                self.assertNotIn("REACHED", r.stdout)
                os.chmod(self.home / rel, 0o700)

    @unittest.skipUnless(gnu(), "needs GNU date and stat")
    def test_linux_snaproot_symlink_or_file_refuses(self):
        real = self.d / "elsewhere"
        real.mkdir(mode=0o700)
        (self.home / ".fleet-snap").symlink_to(real)
        r = self.run_sh("echo REACHED")
        self.assertEqual(r.returncode, 3)
        self.assertIn("not a plain directory", r.stdout)
        (self.home / ".fleet-snap").unlink()
        (self.home / ".fleet-snap").write_text("")
        r = self.run_sh("echo REACHED")
        self.assertEqual(r.returncode, 3)
        self.assertNotIn("REACHED", r.stdout)

    @unittest.skipUnless(gnu() and os.getuid() != 0, "needs GNU tools and a non-root user")
    def test_linux_snaproot_parent_uncreatable_refuses(self):
        os.chmod(self.home, 0o500)
        try:
            r = self.run_sh("echo REACHED")
        finally:
            os.chmod(self.home, 0o700)
        self.assertEqual(r.returncode, 3)
        self.assertIn("cannot create", r.stdout)

    # --- Linux: a, e
    @unittest.skipUnless(gnu(), "needs GNU date and stat")
    def test_linux_pf_epoch_matches_utc(self):
        for t in ("2026-12-14T08:00:00", "2027-02-28T23:59:59", "2028-02-29T00:00:01"):
            with self.subTest(t=t):
                r = self.run_sh(f'pf_epoch "{t}"')
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(int(r.stdout), calendar.timegm(time.strptime(t, "%Y-%m-%dT%H:%M:%S")))

    @unittest.skipUnless(gnu(), "needs GNU date and stat")
    def test_linux_pf_epoch_refuses_anything_else(self):
        for t in ("", "x", "2026-12-14 08:00:00", "2026-12-14T08:00", "2026-13-40T00:00:00", "2026-12-14T08:00:00Z",
                  "2026-12-14T08:00:00\n1", "-1", "now"):
            with self.subTest(t=t):
                r = self.run_sh('pf_epoch "$T"; echo "rc=$?"', env=dict(T=t))
                self.assertEqual(r.stdout, "rc=1\n")

    @unittest.skipUnless(gnu(), "needs GNU date and stat")
    def test_linux_pf_epoch_refuses_a_date_that_prints_a_non_integer(self):
        fake = self.d / "bin"
        fake.mkdir()
        for out in ("1765699200x", "", "-5", "1.5"):
            with self.subTest(out=out):
                (fake / "date").write_text(f"#!/bin/sh\nprintf '%s\\n' '{out}'\n")
                (fake / "date").chmod(0o755)
                r = self.run_sh('pf_epoch 2026-12-14T08:00:00; echo "rc=$?"',
                                env=dict(PATH=f"{fake}:{os.environ['PATH']}"))
                self.assertEqual(r.stdout, "rc=1\n")

    @unittest.skipUnless(gnu(), "needs GNU date and stat")
    def test_linux_certleft_shape_still_exits_4_on_a_bad_time(self):
        # the two certleft shapes in the launchers, with pf_epoch in place of date -j
        shapes = ('left=$(echo $(( $(pf_epoch "$end") - $(date -u +%s) )))\n',
                  'left=$(e=$(pf_epoch "$end") && now=$(date -u +%s) || { echo -1; exit; }; echo $(( e - now )))\n')
        for sh in shapes:
            for end in ("2026-13-40T00:00:00", "garbage"):
                with self.subTest(shape=sh[:30], end=end):
                    r = self.run_sh(f'end="{end}"\n' + sh + '[ "$left" -ge 2700 ] || { echo "exit4 left=$left"; exit 4; }\necho PASS')
                    self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
            r = self.run_sh('end="2099-01-01T00:00:00"\n' + sh + '[ "$left" -ge 2700 ] || exit 4\necho PASS')
            self.assertEqual(r.stdout.strip(), "PASS", r.stderr)

    @unittest.skipUnless(gnu(), "needs GNU date and stat")
    def test_linux_pf_stat_forms(self):
        uid = os.getuid()
        for mode, mp, lp in ((0o700, "700", "700"), (0o1777, "1777", "777"), (0o2750, "2750", "750"),
                             (0o755, "755", "755")):
            with self.subTest(mode=oct(mode)):
                p = self.d / ("m%o" % mode)
                p.mkdir()
                os.chmod(p, mode)
                r = self.run_sh(f'pf_stat_mp "{p}"; pf_stat_lp "{p}"')
                self.assertEqual(r.stdout.split("\n")[:2], [f"{uid} {mp}", f"{uid} {lp}"], r.stderr)
        r = self.run_sh(f'pf_stat_mp "{self.d}/absent" || echo rc1; pf_stat_lp "{self.d}/absent" || echo rc1')
        self.assertEqual(r.stdout.split(), ["rc1", "rc1"])

    # --- umask 077 (the director, 2026-12-14)
    def test_umask_077_under_an_inherited_0002_on_both_arms(self):
        for os_name in ("Darwin", "Linux"):
            if os_name == "Linux" and not gnu():
                continue
            with self.subTest(os=os_name):
                self.os_name = os_name
                out = self.d / ("u-" + os_name)
                r = self.run_sh(f'mkdir "{out}" && : > "{out}/f" && echo ok',
                                consts=dict(SNAPROOT="/x/snap"))
                self.assertEqual(r.stdout.strip(), "ok", r.stderr)
                self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o700)
                self.assertEqual(stat.S_IMODE((out / "f").stat().st_mode), 0o600)

    # --- awake_linux.sh
    def test_awake_linux_is_a_no_op_holding_its_own_pid(self):
        script = 'POWER="power: fleet h"\n. %s\n[ "$CAF" = "$$" ] && kill -0 "$CAF" && echo "OK $c"' % (HERE / "awake_linux.sh")
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.stdout.strip(), "OK none: the fleet VM does not sleep (power: fleet h)", r.stderr)


class TempDirAnywhere(unittest.TestCase):
    """the Helpers rewrite must not depend on where TMPDIR is: under $HOME (the fleet's /home/agent), or any path
    that contains the literal /home/agent the helper's Linux arm uses"""

    def test_helpers_pass_with_tmpdir_under_home_or_a_home_agent_path(self):
        homes = Path(tempfile.mkdtemp(prefix=".pf-tmpdir-", dir=Path.home())).resolve()
        lit = Path(tempfile.mkdtemp(prefix="pf-lit-")).resolve()
        try:
            (lit / "home" / "agent").mkdir(parents=True)
            for t in (homes, lit / "home" / "agent"):
                with self.subTest(tmpdir=str(t)):
                    os.chmod(t, 0o700)
                    r = subprocess.run([sys.executable, "-m", "unittest", "-q", "test_portability.Helpers"], cwd=HERE,
                                       capture_output=True, text=True, timeout=600,
                                       env=dict(os.environ, TMPDIR=str(t), PYTHONDONTWRITEBYTECODE="1"))
                    self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        finally:
            shutil.rmtree(homes)
            shutil.rmtree(lit)


class Renderer(unittest.TestCase):
    def read(self, rel):
        return (REPO / rel).read_text()

    def test_live_launchers_are_rendered_idempotent_and_invert(self):
        for rel in P_LAUNCHERS:
            with self.subTest(rel=rel):
                t = self.read(rel)
                self.assertEqual(rp.apply(t), t)
                raw = rq.unrender(t)
                self.assertEqual(rq.apply(raw), t)
                self.assertEqual(rp.unrender(t), rp.unrender_power(raw))

    def test_eavail139_launchers_get_no_portability_from_render_power(self):
        # the director (2026-12-14): #2166 ports these by calling render_portable.apply itself
        for rel in E_LAUNCHERS + NONE_LAUNCHERS:
            with self.subTest(rel=rel):
                t = self.read(rel)
                self.assertEqual(rp.apply(t), t)
                self.assertNotIn("# >>> fleet keep-awake", t)
                self.assertNotIn("# >>> fleet cov2d ledger", t)

    def test_eavail139_forms_render_and_invert_on_the_committed_scripts(self):
        for rel, end in ((E_LAUNCHERS[0], rq.A_END), (E_LAUNCHERS[1], rq.A_END), (NONE_LAUNCHERS[0], rq.L_END)):
            with self.subTest(rel=rel):
                t = self.read(rel)
                r = rq.apply(t)
                self.assertEqual(r.count(end), 1)
                self.assertEqual(rq.apply(r), r)
                self.assertEqual(rq.unrender(r), t)
                self.assertEqual(subprocess.run(["bash", "-n"], input=r, text=True).returncode, 0)

    def test_ensemble_form_block_sits_after_the_constants_and_before_any_use(self):
        for rel in P_LAUNCHERS:
            with self.subTest(rel=rel):
                t = self.read(rel)
                self.assertEqual(t.count(rq.P_PREFIX), 1)
                self.assertIn("\n# --- end of the block\n" + rq.P_PREFIX + rq.P_SHA + rq.TAIL, t)
                b1 = t.index(rq.P_END) + len(rq.P_END)
                for use in ('"$SNAPROOT', '$LOCK"', "pf_epoch \"$end\"", "pf_stat_mp \"$cur\""):
                    m = re.search(r"^(?!\s*#)[^\n]*" + re.escape(use), t[b1:], re.M)
                    self.assertIsNotNone(m, use)
                    pre = re.search(r"^(?!\s*#)[^\n]*" + re.escape(use), t[:t.index(rq.P_PREFIX)], re.M)
                    self.assertIsNone(pre, use)
                self.assertNotIn("date -j", t[b1:])
                self.assertNotIn("stat -f", t[b1:])

    def test_caff_is_reached_only_after_the_power_predicate(self):
        for rel in P_LAUNCHERS:
            with self.subTest(rel=rel):
                t = self.read(rel)
                pend = t.index(rp.END)
                uses = [m.start() for m in re.finditer(r"^\s*\$CAFF ", t, re.M)]
                self.assertTrue(uses)
                self.assertTrue(all(u > pend for u in uses))
                self.assertGreater(min(uses), t.index("check-only"))

    def test_keep_awake_block_is_after_the_predicate_and_the_check_only_exit(self):
        for rel in E_LAUNCHERS:
            with self.subTest(rel=rel):
                t = rq.apply(self.read(rel))
                a0 = t.index(rq.A_PREFIX)
                self.assertGreater(a0, t.index(rp.END))
                self.assertGreater(a0, t.index('[ "$FLAG" = --check-only ]'))
                self.assertIn(rq.A_HEAD + rq.AWAKE_RAW + rq.A_MID, t)
                self.assertEqual(t.count("/usr/bin/caffeinate -dims -w $$ <"), 1)

    def test_umask_precedes_every_mkdir_and_file_write(self):
        for rel in P_LAUNCHERS:
            with self.subTest(rel=rel):
                t = self.read(rel)
                u = t.index("\numask 077\n", t.index(rq.P_PREFIX))
                head = t[:u]
                code = [ln for ln in head.splitlines() if not ln.lstrip().startswith("#")]
                for ln in code:
                    self.assertNotRegex(ln, r"\bmkdir\b|\bmktemp\b|\btouch\b|[^0-9&]>\s*[\"$/]|\bcat\s*>", ln)

    @unittest.skipUnless(sys.platform != "darwin", "the fleet end-to-end run; the laptop tests fake pmset")
    def test_copy_launcher_out_is_0700_and_files_0600_under_0002_on_the_fleet(self):
        """the copy launcher (row 1) run on a listed fleet host under the fleet's own 0002, its constants rewritten
        to fixtures as the package test does, to its first ssh (a recording stub): OUT 0700, every file 0600"""
        d = Path(fts.mkdtemp("pf-e2e-"))
        try:
            fts.fleet_checkout(d)
            src = self.read(P_LAUNCHERS[0])
            pkg = d / "pkg"
            pkg.mkdir()
            for f in ("copy_login.sh", "copy_fetch.sh"):
                shutil.copy(REPO / P_LAUNCHERS[0].rsplit("/", 1)[0] / f, pkg / f)
            b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
            blk = src[b0:b1]
            (d / "bin").mkdir()
            for k, v in dict(SSH=f"{d}/bin/ssh", LOCK=f"{d}/window.lock", CERT=f"{d}/k-cert.pub", KEY=f"{d}/k",
                             OUTROOT=f"{d}/out", SNAPROOT=f"{d}/priv/snap").items():
                blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
                self.assertEqual(n, 1, k)
            (pkg / "c.sh").write_text(src[:b0] + blk + src[b1:])
            (d / "priv").mkdir(mode=0o700)
            (d / "window.lock").write_text("token=ACK-COV2D-T1\n")
            (d / "bin/ssh").write_text("#!/bin/sh\ncat > /dev/null; exit 0\n")
            (d / "bin/ssh").chmod(0o755)
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(d / "k")], check=True)
            subprocess.run(["ssh-keygen", "-q", "-s", str(d / "k"), "-I", "t", "-V", "-5m:+6h", str(d / "k.pub")], check=True)
            import hashlib
            sha = hashlib.sha256((pkg / "c.sh").read_bytes()).hexdigest()
            for mutant in (False, True):
                if mutant:   # the mutant: the umask line removed from the rendered block -> this test must fail
                    t = (pkg / "c.sh").read_text()
                    self.assertEqual(t.count("\numask 077\n"), 1)
                    (pkg / "c.sh").write_text(t.replace("\numask 077\n", "\n", 1))
                    sha = hashlib.sha256((pkg / "c.sh").read_bytes()).hexdigest()
                    shutil.rmtree(d / "out", ignore_errors=True)
                r = subprocess.run(["bash", "-c", 'umask 0002; exec bash "$@"', "-", str(pkg / "c.sh"), sha,
                                    "ACK-COV2D-T1", "submit", "c" * 40, "laterals", "list"],
                                   capture_output=True, text=True, timeout=120)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                outs = list((d / "out").iterdir())
                self.assertEqual(len(outs), 1)
                modes = {p.name: stat.S_IMODE(p.stat().st_mode) for p in [outs[0], *outs[0].iterdir()]}
                ok = modes[outs[0].name] == 0o700 and all(m == 0o600 for n, m in modes.items() if n != outs[0].name)
                self.assertEqual(ok, not mutant, (mutant, {n: oct(m) for n, m in modes.items()}))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_lock_is_marked_provisional(self):
        self.assertIn("PROVISIONAL", (HERE / "portable.sh").read_text())
        self.assertIn("LOCK=/home/agent/.cov2d/window.lock", (HERE / "portable.sh").read_text())

    def raw_copy(self):
        return rq.unrender(self.read(P_LAUNCHERS[0]))

    def test_unrender_refuses_an_edited_block(self):
        t = self.read(P_LAUNCHERS[0])
        for old, new in (("CAFF=/usr/bin/env", "CAFF=:"), ("mode exactly 700", "mode 700"),
                         ("pf_stat_lp() {\n  local s", "pf_stat_lp() {\n  local s t")):
            with self.subTest(old=old):
                self.assertEqual(t.count(old), 1)
                with self.assertRaises(SystemExit):
                    rq.unrender(t.replace(old, new))
        e = rq.apply(self.read(E_LAUNCHERS[0]))
        with self.assertRaises(SystemExit):
            rq.unrender(e.replace("CAF=$$\n", "CAF=1\n"))
        l = rq.apply(self.read(NONE_LAUNCHERS[0]))
        with self.assertRaises(SystemExit):
            rq.unrender(l.replace("LEDGER=/home/agent/.cov2d/window-ledger.tsv\n", "LEDGER=/tmp/l\n"))

    def test_apply_refuses_a_left_over_macos_command(self):
        raw = self.raw_copy()
        for extra in ("x=$(stat -f %z \"$f\")\n", "ioreg -l\n", "t=$(date -j +%s)\n",
                      "d=/private/var/folders/gn/x/T\n", "/usr/bin/caffeinate -i true\n"):
            with self.subTest(extra=extra):
                with self.assertRaises(SystemExit):
                    rq.apply(raw.replace("set -u\n", "set -u\n" + extra, 1))
        # a comment may mention them
        rq.apply(raw.replace("set -u\n", "set -u\n# stat -f and date -j are BSD\n", 1))

    def test_apply_refuses_a_missing_constant_or_an_unknown_call_shape(self):
        raw = self.raw_copy()
        with self.assertRaises(SystemExit):
            rq.apply(re.sub(r"^STAT=.*\n", "", raw, count=1, flags=re.M))
        with self.assertRaises(SystemExit):
            rq.apply(raw.replace("LOCK=/Users", "LOCK=/Users/a\nLOCK=/Users", 1))
        with self.assertRaises(SystemExit):      # a second date -j call site
            rq.apply(raw + 'x=$(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s)\n')
        with self.assertRaises(SystemExit):      # the date call in another shape is left over
            rq.apply(raw.replace('TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s', 'TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$e" +%s'))

    def test_apply_refuses_a_drifted_helper(self):
        raw = self.raw_copy()                    # before the pin changes: unrender would refuse too, for its own reason
        old = rq.P_SHA
        try:
            rq.P_SHA = "0" * 64
            with self.assertRaisesRegex(SystemExit, "portable.sh is [0-9a-f]{64}, not the pinned 0{64}"):
                rq.apply(raw)
        finally:
            rq.P_SHA = old

    def test_a_portability_block_moved_off_the_anchor_is_refused(self):
        t = self.read(P_LAUNCHERS[0])
        b0 = t.index(rq.P_PREFIX)
        b1 = t.index(rq.P_END, b0) + len(rq.P_END)
        moved = t[:b0] + t[b1:] + t[b0:b1]       # the same block, now after the code it must precede
        for f in (rq.unrender, rq.apply):
            with self.subTest(f=f.__name__):
                with self.assertRaisesRegex(SystemExit, "not right after '# --- end of the block'"):
                    f(moved)

    def test_apply_rerenders_a_block_from_an_older_helper(self):
        t = self.read(P_LAUNCHERS[0])
        stale = t.replace("CAFF=/usr/bin/env", "CAFF=/usr/bin/env  # old")
        self.assertEqual(rq.apply(stale), t)

    def test_rendered_launchers_parse(self):
        for rel in P_LAUNCHERS:
            with self.subTest(rel=rel):
                r = subprocess.run(["bash", "-n", str(REPO / rel)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)


class FleetCheckout(unittest.TestCase):
    """fleet_test_support.fleet_checkout() in a copy mirror (DIR-RULING-POWER-SKIP-20261214): a tree that is not a git
    checkout reads the hosts blob from $FLEET_HOSTS_REPO, and without it the test ERRORs, never skips. Each case runs a
    fresh copy of the module with its machine-id and power-supply paths pointed at fixtures, and sys.platform
    pinned, so every case runs (none skips) on any host. Outcomes are caught as BaseException: a regression back to
    SkipTest would otherwise skip the case itself and count as OK."""

    def setUp(self):
        self.t = Path(fts.mkdtemp("pf-fc-"))
        self.blob = subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{fts.HOSTS}"], check=True,
                                   capture_output=True).stdout
        self.mid = self.t / "machine-id"
        self.listed_mid()
        self.psu = self.t / "power_supply"
        self.psu.mkdir()
        self.d = self.t / "d"
        self.d.mkdir()
        self._env = os.environ.pop(fts.HOSTS_REPO_ENV, None)

    def tearDown(self):
        if self._env is not None:
            os.environ[fts.HOSTS_REPO_ENV] = self._env
        else:
            os.environ.pop(fts.HOSTS_REPO_ENV, None)
        shutil.rmtree(self.t)

    def copy(self, root, platform="linux"):
        """fleet_test_support.py at root/docs/orchestration/fleet-power/, loaded fresh, on fixture paths"""
        p = root / "docs/orchestration/fleet-power/fleet_test_support.py"
        p.parent.mkdir(parents=True)
        shutil.copy(HERE / "fleet_test_support.py", p)
        s = importlib.util.spec_from_file_location("fts_copy", p)
        m = importlib.util.module_from_spec(s)
        s.loader.exec_module(m)
        self.assertEqual(m.REPO, root.resolve())
        m.MACHINE_ID, m.POWER_SUPPLY = self.mid, self.psu
        m.sys = type("S", (), {"platform": platform})
        return m

    @staticmethod
    def outcome(m, d):
        try:
            m.fleet_checkout(d)
        except BaseException as e:      # SkipTest included, on purpose
            return e
        return None

    def head_blob(self, d):
        return subprocess.run(["git", "-C", str(d), "show", f"HEAD:{fts.HOSTS}"], check=True,
                              capture_output=True).stdout

    def git(self, d, *a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@invalid", "-C", str(d), *a], check=True,
                       capture_output=True, env=fts.GIT_ENV)

    def test_the_live_repo_is_the_module_repo(self):
        self.assertEqual(fts.REPO, REPO)
        self.assertEqual(fts.hosts_blob(), self.blob)

    def test_a_non_git_copy_without_the_env_var_errors_never_skips(self):
        e = self.outcome(self.copy(self.t / "m"), self.d)
        self.assertIs(type(e), RuntimeError, repr(e))
        self.assertIn("FLEET_HOSTS_REPO is unset", str(e))
        self.assertFalse((self.d / ".git").exists())

    def test_a_non_git_copy_with_the_env_var_commits_the_real_blob(self):
        os.environ[fts.HOSTS_REPO_ENV] = str(REPO)
        e = self.outcome(self.copy(self.t / "m"), self.d)
        self.assertIsNone(e, repr(e))
        self.assertEqual(self.head_blob(self.d), self.blob)

    def test_the_env_var_must_be_an_absolute_checkout_top(self):
        plain = self.t / "plain"
        plain.mkdir()
        m = self.copy(self.t / "m")
        for v in (".", os.path.relpath(REPO), str(plain), str(REPO / "docs"), str(self.t / "missing")):
            with self.subTest(v=v):
                os.environ[fts.HOSTS_REPO_ENV] = v
                e = self.outcome(m, self.d)
                self.assertIs(type(e), RuntimeError, repr(e))
                self.assertIn("is not an absolute path to the top of a git checkout", str(e))

    def test_an_env_repo_whose_head_lacks_the_file_or_has_it_empty_errors(self):
        r = self.t / "r"
        r.mkdir()
        self.git(r, "init", "-q")
        self.git(r, "commit", "-q", "--allow-empty", "-m", "empty")
        os.environ[fts.HOSTS_REPO_ENV] = str(r)
        m = self.copy(self.t / "m")
        e = self.outcome(m, self.d)
        self.assertIs(type(e), RuntimeError, repr(e))
        self.assertIn("has no docs/orchestration/fleet-hosts.txt", str(e))
        (r / fts.HOSTS).parent.mkdir(parents=True)
        (r / fts.HOSTS).write_bytes(b"")
        self.git(r, "add", "-f", fts.HOSTS)
        self.git(r, "commit", "-q", "-m", "an empty allowlist")
        e = self.outcome(m, self.d)
        self.assertIs(type(e), RuntimeError, "an empty fleet-hosts.txt: " + repr(e))
        self.assertFalse((self.d / ".git").exists())

    def test_a_copy_that_is_a_repo_with_no_commit_errors(self):
        """tier3-design's arrays-a mirror: a git index with no commit (rev-parse finds the top, HEAD has nothing)"""
        root = self.t / "m"
        m = self.copy(root)
        self.git(root, "init", "-q")
        os.environ[fts.HOSTS_REPO_ENV] = str(REPO)
        e = self.outcome(m, self.d)
        self.assertIs(type(e), RuntimeError, repr(e))
        self.assertIn("(this repo) has no docs/orchestration/fleet-hosts.txt", str(e))

    def test_a_copy_inside_another_checkout_is_not_a_checkout(self):
        outer = self.t / "outer"
        outer.mkdir()
        self.git(outer, "init", "-q")
        (outer / fts.HOSTS).parent.mkdir(parents=True)
        (outer / fts.HOSTS).write_bytes(self.blob)
        self.git(outer, "add", "-f", fts.HOSTS)
        self.git(outer, "commit", "-q", "-m", "hosts")
        e = self.outcome(self.copy(outer / "sub"), self.d)
        self.assertIs(type(e), RuntimeError, repr(e))
        self.assertIn("FLEET_HOSTS_REPO is unset", str(e))

    def test_a_git_copy_reads_its_own_head_before_the_env_var(self):
        root = self.t / "m"
        m = self.copy(root)
        own = self.blob + b"# a row only this checkout's HEAD has\n"
        (root / fts.HOSTS).write_bytes(own)
        self.git(root, "init", "-q")
        self.git(root, "add", "-f", fts.HOSTS)
        self.git(root, "commit", "-q", "-m", "hosts")
        os.environ[fts.HOSTS_REPO_ENV] = str(REPO)
        e = self.outcome(m, self.d)
        self.assertIsNone(e, repr(e))
        self.assertEqual(self.head_blob(self.d), own)

    def test_an_unlisted_host_or_a_battery_still_skips(self):
        os.environ[fts.HOSTS_REPO_ENV] = str(REPO)
        m = self.copy(self.t / "m")
        self.mid.write_text("0" * 32 + "\n")
        self.assertIsInstance(self.outcome(m, self.d), unittest.SkipTest, "unlisted machine-id")
        self.mid.unlink()
        self.assertIsInstance(self.outcome(m, self.d), unittest.SkipTest, "no machine-id")
        self.listed_mid()
        (self.psu / "BAT0").mkdir()
        self.assertIsInstance(self.outcome(m, self.d), unittest.SkipTest, "a battery")
        shutil.rmtree(self.psu)
        self.assertIsInstance(self.outcome(m, self.d), unittest.SkipTest, "no power_supply class")
        self.assertFalse((self.d / ".git").exists())

    def listed_mid(self):
        rows = [r for r in self.blob.decode().splitlines() if r and not r.startswith("#")]
        self.assertTrue(rows, "fleet-hosts.txt lists no host")
        self.mid.write_text(rows[0].split("\t")[0] + "\n")

    def test_darwin_is_unchanged(self):
        e = self.outcome(self.copy(self.t / "m", platform="darwin"), self.d)
        self.assertIsNone(e, repr(e))
        self.assertEqual(list(self.d.iterdir()), [])

    def test_a_suite_in_a_non_git_copy_fails_without_the_env_var_and_passes_with_it(self):
        """end to end, as a mutant runner sees it: unittest's own verdict on a test that calls fleet_checkout()"""
        root = self.t / "m"
        self.copy(root)
        stub = root / "docs/orchestration/fleet-power/test_stub_fc.py"
        stub.write_text(
            "import importlib.util, os, unittest\nfrom pathlib import Path\n"
            "s = importlib.util.spec_from_file_location('fts', Path(__file__).parent / 'fleet_test_support.py')\n"
            "fts = importlib.util.module_from_spec(s); s.loader.exec_module(fts)\n"
            "fts.MACHINE_ID, fts.POWER_SUPPLY = Path(os.environ['T_MID']), Path(os.environ['T_PSU'])\n"
            "fts.sys = type('S', (), {'platform': 'linux'})\n"
            "class T(unittest.TestCase):\n"
            "    def test_checkout(self):\n"
            "        fts.fleet_checkout(os.environ['T_D'])\n")
        env = {k: v for k, v in os.environ.items() if k != fts.HOSTS_REPO_ENV}
        env.update(T_MID=str(self.mid), T_PSU=str(self.psu), T_D=str(self.d), PYTHONDONTWRITEBYTECODE="1")
        run = lambda e: subprocess.run([sys.executable, "-m", "unittest", "test_stub_fc"], cwd=stub.parent, env=e,
                                       capture_output=True, text=True, timeout=120)
        r = run(env)
        self.assertNotEqual(r.returncode, 0, r.stderr)
        self.assertIn("FAILED (errors=1)", r.stderr)
        self.assertNotIn("skipped", r.stderr)
        r = run(dict(env, **{fts.HOSTS_REPO_ENV: str(REPO)}))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stderr, r"Ran 1 test in [0-9.]+s\n\nOK\n$")
        self.assertEqual(self.head_blob(self.d), self.blob)


class RunnerCleanup(unittest.TestCase):
    """mutants_portability.py removes its mirror's temp dir (mut-pf-*) on every exit (ops, 2026-12-14: six runs that
    stopped at BASELINE left 10 GB in /tmp). The runner runs for real against a one-file git repo, so each case takes
    a second; its temp dirs go to a private directory that must be empty afterwards."""

    def setUp(self):
        self.t = Path(fts.mkdtemp("pf-rc-"))
        self.tmp = self.t / "tmp"
        self.tmp.mkdir()
        self.repo = self.t / "repo"
        (self.repo / "docs/orchestration/fleet-power").mkdir(parents=True)
        (self.repo / "docs/orchestration/fleet-power/a.txt").write_text("a\n")
        g = ["git", "-c", "user.name=t", "-c", "user.email=t@invalid", "-C", str(self.repo)]
        for a in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "one file"]):
            subprocess.run(g + a, check=True, capture_output=True, env=fts.GIT_ENV)
        s = importlib.util.spec_from_file_location("mutants_portability_copy", HERE / "mutants_portability.py")
        self.mp = importlib.util.module_from_spec(s)
        s.loader.exec_module(self.mp)
        self.mp.REPO = self.repo
        self._tempdir, self._argv = tempfile.tempdir, sys.argv
        tempfile.tempdir, sys.argv = str(self.tmp), ["mutants_portability.py", "HEAD"]

    def tearDown(self):
        tempfile.tempdir, sys.argv = self._tempdir, self._argv
        shutil.rmtree(self.t)

    def main(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()) as out:
            try:
                rc = self.mp.main()
            except BaseException as e:      # the exit path under test may be an exception
                rc = e
        return rc, out.getvalue()

    def assert_clean(self):
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), [])

    def test_a_first_baseline_failure_removes_the_mirror(self):
        made = []
        def tests(m, sel):
            made.append(m.is_dir())
            return 1, ["FAILED (planted)"]
        self.mp.tests = tests
        rc, out = self.main()
        self.assertEqual((rc, made), (2, [True]), out)
        self.assertIn("BASELINE FAIL: test_portability rc=1", out)
        self.assert_clean()

    def test_a_second_baseline_failure_removes_the_mirror(self):
        self.mp.tests = lambda m, sel: (0, ["OK"])
        rc, out = self.main()
        self.assertEqual(rc, 2, out)
        self.assertIn("BASELINE FAIL: test_portability.FleetCheckout", out)
        self.assert_clean()

    def test_an_exception_removes_the_mirror(self):
        def tests(m, sel):
            raise KeyboardInterrupt
        self.mp.tests = tests
        rc, out = self.main()
        self.assertIsInstance(rc, KeyboardInterrupt, out)
        self.assert_clean()

    def test_a_finished_run_removes_the_mirror(self):
        self.mp.run = lambda rev, base: 0
        rc, out = self.main()
        self.assertEqual(rc, 0, out)
        self.assert_clean()


if __name__ == "__main__":
    unittest.main()
