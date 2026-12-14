"""Fail-closed tests of the fleet power predicate (the director's ruling, 2026-12-13).

    python3 -B -m unittest docs/orchestration/fleet-power/test_power_predicate.py   (or pytest)

The six cases the ruling names are test_r1..test_r6. Each runs a rendered block, with only the uname path, the
machine-id path and the power_supply path rewritten (each rewrite asserted to hit exactly once), under bash with
`set -u` inside a throwaway git checkout. Positive controls prove the refusals are not vacuous.
"""
import hashlib
import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
spec = importlib.util.spec_from_file_location("render_power", HERE / "render_power.py")
rp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rp)

#: fixture git runs without any inherited GIT_* variable, so the suite cannot write into the caller's repository
CLEAN_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
MID = "cec252af70444d91a2a52ec33b180a5b"
OFF_BY_ONE = "cec252af70444d91a2a52ec33b180a5c"
AC = "Now drawing from 'AC Power'\n -InternalBattery-0 (id=1)\t100%; charged; 0:00 remaining present: true"
BATT = "Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t80%; discharging; 5:00 remaining present: true"
D_AC_ONLY = ('batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }\n'
             'case "$batt" in "Now drawing from \'AC Power\'"*) ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac\n')
D_DC = ('batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }\n'
        'case "$batt" in "Now drawing from \'AC Power\'"*) power=AC ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac\n')
D_PCT = ('batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }\n'
         'case "$batt" in\n'
         '  "Now drawing from \'AC Power\'"*) power=AC ;;\n'
         '  *) echo "REFUSED: the power source is unreadable"; exit 3 ;;\n'
         'esac\n')
LAUNCHER = 'set -u\nset -o noclobber\nHERE=$(cd "$(dirname "$0")" && pwd -P) || exit 2\nPMSET=pmset\n'
E_PKG = "docs/orchestration/state/v2-20261130/eavail139/binding-order3/"
E_LAUNCHER = 'set -u\nset -C\nrefuse() { echo "REFUSED: $2"; exit "$1"; }\n'
IOREG_OPEN = '    "AppleClamshellState" = No'


def e_raw(rel):
    """the committed script with its power gate as the Darwin lines alone (unrendered if it is rendered)"""
    text = (REPO / E_PKG / rel).read_text()
    return rp.unrender(text) if rp.BEGIN_PREFIX in text else text


def e_darwin(rel):
    """the eavail139 gate exactly as committed in that script (rows 13-15)"""
    text = e_raw(rel)
    b0, b1 = rp._raw_span(text)
    return text[b0:b1]


def e_launcher(rel):
    return E_LAUNCHER + "echo before\n" + e_darwin(rel) + 'echo "PASSED power=${power-unset} POWER=${POWER-unset}"\n'


def row(mid, host="omni-fleet"):
    return f"{mid}\t{host}\t2026-12-13\tDIR-TEST\n"


def launcher(darwin=D_AC_ONLY):
    return LAUNCHER + "echo before\n" + darwin + 'echo "PASSED power=${power-unset}"\n'


class Predicate(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="powerpred-")).resolve()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.repo = self.d / "repo"
        (self.repo / "docs/orchestration").mkdir(parents=True)
        (self.repo / "pkg").mkdir()
        self.git("init", "-q")
        (self.repo / "README").write_text("x\n")
        self.git("add", "README")
        self.commit()
        self.bin = self.d / "bin"
        self.bin.mkdir()
        self.mid = self.d / "machine-id"
        self.mid.write_text(MID + "\n")
        self.psu = self.d / "power_supply"
        self.psu.mkdir()
        self.os_name("Linux")
        self.pmset(AC)

    def git(self, *a):
        subprocess.run(["git", "-C", str(self.repo), *a], check=True, capture_output=True,
                       env={**CLEAN_ENV, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                            "GIT_COMMITTER_EMAIL": "t@t"})

    def commit(self):
        self.git("commit", "-q", "--allow-empty", "-m", "c")

    def hosts(self, text, commit=True):
        p = self.repo / "docs/orchestration/fleet-hosts.txt"
        p.write_text(text)
        if commit:
            self.git("add", str(p))
            self.commit()

    def fake(self, name, out, rc=0):
        p = self.bin / name
        p.write_text("#!/bin/bash\ncat <<'OUT'\n%s\nOUT\nexit %d\n" % (out, rc))
        p.chmod(0o755)
        return p

    def os_name(self, name):
        self.uname = self.fake("uname", name)

    def pmset(self, out, rc=0):
        self.fake("pmset", out, rc)

    def run_launcher(self, src=None):
        text = rp.apply(src or launcher())
        for old, new in (("pp_os=$(/usr/bin/uname -s) ||", "pp_os=$(%s -s) ||" % self.uname),
                         ("\nPP_MID=/etc/machine-id\n", "\nPP_MID=%s\n" % self.mid),
                         ("\nPP_PSU=/sys/class/power_supply\n", "\nPP_PSU=%s\n" % self.psu)):
            self.assertEqual(text.count(old), 1, old)
            text = text.replace(old, new)
        text = text.replace("\nPMSET=pmset\n", "\nPMSET=%s\n" % (self.bin / "pmset"), 1)
        s = self.repo / "pkg" / "connect.sh"
        s.write_text(text)
        r = subprocess.run(["/bin/bash", str(s)], capture_output=True, text=True,
                           env={"PATH": "%s:/usr/bin:/bin" % self.bin, **getattr(self, "extra_env", {})})
        return r.returncode, r.stdout + r.stderr

    def assertRefused(self, res, why):
        rc, out = res
        self.assertEqual(rc, 3, out)
        self.assertIn("REFUSED", out)
        self.assertIn(why, out)
        self.assertNotIn("PASSED", out)

    def assertPassed(self, res, power):
        rc, out = res
        self.assertEqual(rc, 0, out)
        self.assertIn("PASSED power=%s" % power, out)

    # --- the six fail-closed cases of the ruling
    def test_r1_darwin_on_battery(self):
        self.os_name("Darwin")
        self.pmset(BATT)
        self.hosts(row(MID))
        self.assertRefused(self.run_launcher(), "not on AC power")

    def test_r2_linux_unlisted_machine_id(self):
        self.hosts(row("0123456789abcdef0123456789abcdef"))
        self.assertRefused(self.run_launcher(), "listed 0 times")

    def test_r3_empty_allowlist(self):
        self.hosts("")
        self.assertRefused(self.run_launcher(), "is empty")

    def test_r3b_comments_only_allowlist(self):
        self.hosts("# header only\n")
        self.assertRefused(self.run_launcher(), "listed 0 times")

    def test_r4_missing_allowlist(self):
        self.assertRefused(self.run_launcher(), "no committed")

    def test_r4b_uncommitted_allowlist_is_missing(self):
        self.hosts(row(MID), commit=False)
        self.assertRefused(self.run_launcher(), "no committed")

    def test_r4c_working_file_edit_is_ignored(self):
        self.hosts(row("0123456789abcdef0123456789abcdef"))
        self.hosts(row(MID), commit=False)
        self.assertRefused(self.run_launcher(), "listed 0 times")

    def test_r5_battery_present(self):
        self.hosts(row(MID))
        (self.psu / "BAT0").mkdir()
        self.assertRefused(self.run_launcher(), "battery")

    def test_r5b_battery_dangling_symlink(self):
        self.hosts(row(MID))
        (self.psu / "BAT1").symlink_to(self.d / "nowhere")
        self.assertRefused(self.run_launcher(), "battery")

    def test_r5c_battery_hidden_by_noglob(self):
        self.hosts(row(MID))
        (self.psu / "BAT0").mkdir()
        self.assertRefused(self.run_launcher(LAUNCHER + "set -f\n" + D_AC_ONLY + 'echo "PASSED power=${power-unset}"\n'),
                           "battery")

    def test_inherited_git_dir_is_ignored(self):
        other = self.d / "other"
        (other / "docs/orchestration").mkdir(parents=True)
        (other / "docs/orchestration/fleet-hosts.txt").write_text(row(MID))
        subprocess.run(["git", "init", "-q", str(other)], check=True, env=CLEAN_ENV)
        subprocess.run(["git", "-C", str(other), "add", "-A"], check=True, env=CLEAN_ENV)
        subprocess.run(["git", "-C", str(other), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "c"],
                       check=True, env=CLEAN_ENV)
        self.hosts(row("0123456789abcdef0123456789abcdef"))
        self.extra_env = {"GIT_DIR": str(other / ".git"), "GIT_WORK_TREE": str(other)}
        self.assertRefused(self.run_launcher(), "listed 0 times")

    def test_r6_machine_id_off_by_one_character(self):
        self.hosts(row(OFF_BY_ONE))
        self.assertRefused(self.run_launcher(), "listed 0 times")

    # --- more fail-closed cases
    def test_unknown_os(self):
        self.os_name("FreeBSD")
        self.hosts(row(MID))
        self.assertRefused(self.run_launcher(), "unsupported OS")

    def test_uname_fails(self):
        self.uname = self.fake("uname", "Linux", rc=1)
        self.hosts(row(MID))
        self.assertRefused(self.run_launcher(), "unsupported OS")

    def test_machine_id_missing(self):
        self.hosts(row(MID))
        self.mid.unlink()
        self.assertRefused(self.run_launcher(), "missing, unreadable or empty")

    def test_machine_id_empty(self):
        self.hosts(row(MID))
        self.mid.write_text("")
        self.assertRefused(self.run_launcher(), "missing, unreadable or empty")

    def test_machine_id_unreadable(self):
        if os.geteuid() == 0:
            self.skipTest("root reads mode-000 files")
        self.hosts(row(MID))
        self.mid.chmod(0)
        self.assertRefused(self.run_launcher(), "missing, unreadable or empty")

    def test_machine_id_two_lines(self):
        self.hosts(row(MID))
        self.mid.write_text(MID + "\n" + MID + "\n")
        self.assertRefused(self.run_launcher(), "not one 32-hex")

    def test_machine_id_prefix_only(self):
        self.hosts(row(MID))
        self.mid.write_text(MID[:31] + "\n")
        self.assertRefused(self.run_launcher(), "not one 32-hex")

    def test_listed_twice(self):
        self.hosts(row(MID) + row(MID, "other"))
        self.assertRefused(self.run_launcher(), "listed 2 times")

    def test_row_with_three_columns(self):
        self.hosts(f"{MID}\tomni-fleet\t2026-12-13\n")
        self.assertRefused(self.run_launcher(), "not 4 tab-separated")

    def test_row_with_empty_column(self):
        self.hosts(f"{MID}\t\tomni-fleet\t2026-12-13\tDIR\n")
        self.assertRefused(self.run_launcher(), "not 4 tab-separated")

    def test_row_with_spaces_not_tabs(self):
        self.hosts(f"{MID} omni-fleet 2026-12-13 DIR\n")
        self.assertRefused(self.run_launcher(), "listed 0 times")

    def test_commented_row(self):
        self.hosts("# " + row(MID))
        self.assertRefused(self.run_launcher(), "listed 0 times")

    def test_power_supply_missing(self):
        self.hosts(row(MID))
        self.psu.rmdir()
        self.assertRefused(self.run_launcher(), "missing or unreadable")

    def test_power_supply_unreadable(self):
        if os.geteuid() == 0:
            self.skipTest("root reads mode-000 dirs")
        self.hosts(row(MID))
        self.psu.chmod(0)
        self.addCleanup(self.psu.chmod, 0o755)
        self.assertRefused(self.run_launcher(), "missing or unreadable")

    def test_pmset_fails(self):
        self.os_name("Darwin")
        self.pmset(AC, rc=1)
        self.assertRefused(self.run_launcher(), "pmset failed")

    # --- positive controls
    def test_pass_linux_listed_no_battery(self):
        self.hosts("# c\n" + row("0123456789abcdef0123456789abcdef", "x") + row(MID))
        (self.psu / "AC").mkdir()
        self.assertPassed(self.run_launcher(), "fleet omni-fleet")

    def test_pass_darwin_ac(self):
        self.os_name("Darwin")
        self.assertPassed(self.run_launcher(), "unset")

    def test_pass_darwin_ac_dc_form(self):
        self.os_name("Darwin")
        self.assertPassed(self.run_launcher(launcher(D_DC)), "AC")

    # --- the eavail139 form (rows 13-15)
    def test_e_forms_linux_pass_and_refuse(self):
        for rel in ("eav139_order3_connect.sh", "eav139_order3_stage_connect.sh", "cleanup-r7/o3r7-cleanup.sh"):
            with self.subTest(rel=rel):
                self.hosts(row("0123456789abcdef0123456789abcdef"))
                self.assertRefused(self.run_launcher(e_launcher(rel)), "listed 0 times")
                self.hosts(row(MID))
                out = self.run_launcher(e_launcher(rel))
                want = "fleet omni-fleet POWER=power: fleet omni-fleet" if "IO=$(ioreg" in e_darwin(rel) else \
                    "fleet omni-fleet POWER=unset"
                self.assertPassed(out, want)
                (self.psu / "BAT0").mkdir()
                self.assertRefused(self.run_launcher(e_launcher(rel)), "battery")
                (self.psu / "BAT0").rmdir()

    def test_e_forms_darwin_unchanged(self):
        self.os_name("Darwin")
        self.fake("ioreg", IOREG_OPEN)
        for rel in ("eav139_order3_connect.sh", "eav139_order3_stage_connect.sh", "cleanup-r7/o3r7-cleanup.sh"):
            with self.subTest(rel=rel):
                self.pmset(AC)
                rc, out = self.run_launcher(e_launcher(rel))
                self.assertEqual(rc, 0, out)
                self.pmset("Now drawing from 'UPS Power'")
                rc, out = self.run_launcher(e_launcher(rel))
                self.assertEqual(rc, 3, out)

    def test_pass_darwin_multiline_form(self):
        self.os_name("Darwin")
        self.assertPassed(self.run_launcher(launcher(D_PCT)), "AC")


class Renderer(unittest.TestCase):
    def test_helper_pin(self):
        self.assertEqual(hashlib.sha256((HERE / "power_linux.sh").read_bytes()).hexdigest(), rp.HELPER_SHA)

    def test_idempotent_and_darwin_bytes_kept(self):
        for d in (D_AC_ONLY, D_DC, D_PCT):
            once = rp.apply(launcher(d))
            self.assertEqual(rp.apply(once), once)
            self.assertEqual(once.count(d), 1)
            self.assertIn("\nDarwin)\n" + d + ";;\nLinux)\n", once)
            for line in d.splitlines(keepends=True):
                if line != "esac\n":  # the outer dispatch adds its own whole-line esac
                    self.assertEqual(once.count(line), launcher(d).count(line), line)

    def test_refuses_without_gate_or_with_two(self):
        with self.assertRaises(SystemExit):
            rp.apply(LAUNCHER + "echo nothing\n")
        with self.assertRaises(SystemExit):
            rp.apply(launcher(D_AC_ONLY + D_AC_ONLY))
        with self.assertRaises(SystemExit):
            rp.apply(launcher().replace("\nHERE=", "\nTHERE="))

    def test_unrender_inverts_apply_and_refuses_an_edited_block(self):
        for d in (D_AC_ONLY, D_DC, D_PCT):
            once = rp.apply(launcher(d))
            self.assertEqual(rp.unrender(once), launcher(d))
            with self.assertRaises(SystemExit):
                rp.unrender(once.replace("PP_HOSTS=docs", "PP_HOSTS=/tmp/docs", 1))
        with self.assertRaises(SystemExit):
            rp.unrender(launcher())

    def test_refuses_here_after_the_gate_and_truncated_blocks(self):
        late = LAUNCHER.replace('HERE=$(cd "$(dirname "$0")" && pwd -P) || exit 2\n', "") + D_AC_ONLY + "HERE=/x\n"
        with self.assertRaises(SystemExit):
            rp.apply(late)
        once = rp.apply(launcher())
        cut = once.replace("\n;;\nLinux)\n", "\n;;\nLinuxx)\n", 1)
        for bad in (cut, once[:once.index(rp.END)] + rp.END.replace("<<<", ">>>")):
            with self.assertRaises(SystemExit):
                rp.apply(bad)

    def test_refuses_raw_gate_beside_rendered_block(self):
        with self.assertRaises(SystemExit):
            rp.apply(rp.apply(launcher()) + D_AC_ONLY)

    def test_refuses_drifted_helper(self):
        old = rp.HELPER_SHA
        rp.HELPER_SHA = "0" * 64
        try:
            with self.assertRaises(SystemExit):
                rp.apply(launcher())
        finally:
            rp.HELPER_SHA = old

    def test_e_forms_render_idempotent_and_reversible(self):
        for rel in ("eav139_order3_connect.sh", "eav139_order3_stage_connect.sh", "cleanup-r7/o3r7-cleanup.sh"):
            text = e_raw(rel)
            once = rp.apply(text)
            self.assertEqual(rp.apply(once), once)
            self.assertEqual(rp.unrender(once), text)
            r = subprocess.run(["/bin/bash", "-n"], input=once, text=True, capture_output=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_bash_syntax(self):
        for d in (D_AC_ONLY, D_DC, D_PCT):
            r = subprocess.run(["/bin/bash", "-n"], input=rp.apply(launcher(d)), text=True, capture_output=True)
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
