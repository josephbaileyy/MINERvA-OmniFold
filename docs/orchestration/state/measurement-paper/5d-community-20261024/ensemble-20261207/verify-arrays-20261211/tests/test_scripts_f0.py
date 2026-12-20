#!/usr/bin/env python3
"""Script-gate tests for the f0 mode's shell code (verify-arrays-20261211; F0 rows 1-4, DIR-RULING-F0-VERDICT-SCOPE-1219).

As test_scripts_ll5d.py (Shell harness and GNU-stat shim from test_scripts_verify.py), each case runs the REAL text cut
from the shipped scripts under bash, with stubs:
- login_verify.sh: the argument, gate and PW-name checks (through the values they set), the F0 PW's jobids.txt and
  sacct accounting block (a stub sacct), the job name and guard arguments, and the publish line;
- sbatch_verify.sh: the argument parse that builds the guard's --mode f0 arguments, and the PW-name check;
- connect_verify.sh: the mode block that builds the remote command (and fetch's PW-name rule);
- fetch_verify.sh: its PW-name rule and the out/f0 files its FILE loop prints.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scripts_verify import PKG, Shell, func, line  # noqa: E402
from test_scripts_second_reader import cut, q  # noqa: E402
from test_scripts_ll5d import span  # noqa: E402

LOGIN = (PKG / "login_verify.sh").read_text()
SBATCH = (PKG / "sbatch_verify.sh").read_text()
CONNECT = (PKG / "connect_verify.sh").read_text()
FETCH = (PKG / "fetch_verify.sh").read_text()
PWN = "eav139-f0-submit-20261218T203236Z"
GD = "preverdict-run-20261219"
GD_GOOD = ("preverdict-run-20261220-b", "preverdict-run-20261220-a", "preverdict-run-20261220-z", GD)
GD_BAD = ("preverdict-run-20261220-bb", "preverdict-run-20261220-B", "preverdict-run-20261220b",
          "preverdict-run-20261220-", "preverdict-run-20261220--b", "preverdict-run-20261220-1",
          "preverdict-run-20261220-b/", "preverdict-run-20261220-b;x", "preverdict-run-20261220-b ",
          "preverdict-run-20261220-b\n", "preverdict-run-20261220-\u00e9", "xpreverdict-run-20261220-b",
          "preverdict-run-\u0662\u0660\u0662\u0666\u0661\u0662\u0662\u0660")   # Arabic-Indic digits (D02)
# DIR-RULING-F0-GATEDIR-SUFFIX-1220: at most one -<a-z> suffix; -bb, -B, a bare suffix, trailing text refused
GSHA = "cd" * 32
M = "f" * 40
VD = "verify-20261219T170000Z"


class LoginArgs(Shell):
    # the usage check through the PW-name block (as test_scripts_ll5d.LoginArgs; bash 3.2 lacks ${TAG,,})
    BLOCK = (span(LOGIN, '{ [ "$MODE" = verify ] && [ "$#" -eq 4 ]; }', "  JFIRST=ensarra_first_$TAG") + "fi\n"
             ).replace("TAG=${TAG,,}", 'TAG=$(tr A-Z a-z <<< "$TAG")')

    def run_args(self, *args):
        script = ("set -- " + " ".join(q(a) for a in args) + "\nM=$1; MODE=$2; CLS=$3; PWN=${4:-}; MV=${5:-}; "
                  "MSHA=${6:-}; TN=${7:-}; TSHA=${8:-}\n" + self.BLOCK +
                  'echo "OK $MODE TAG=$TAG GD=$GD GSHA=$GSHA MV=$MV MSHA=$MSHA PSHA=$PSHA"\n')
        return self.bash(script)

    def test_the_good_f0_arguments_set_the_gate_and_tag(self):
        rc, so, se = self.run_args(M, "f0", "f0", PWN, GD, GSHA)
        self.assertEqual(rc, 0, so + se)
        self.assertEqual(so.strip(), f"OK f0 TAG=f0 GD={GD} GSHA={GSHA} MV= MSHA= PSHA=")

    def test_each_bad_argument_stops(self):
        good = [M, "f0", "f0", PWN, GD, GSHA]
        for i, bad, needle in ((2, "rerun", "class f0) only"), (2, "universes", "class f0) only"),
                               (3, "eav139-f0-smoke-20261218T203236Z", "not an eav139-f0-submit"),
                               (3, "ensemble-ll5d-rerun-20261211T150000Z", "not an eav139-f0-submit"),
                               (3, PWN + "x", "not an eav139-f0-submit"), (3, "x" + PWN, "not an eav139-f0-submit"),
                               (4, "preverdict-run-2026121", "preverdict-run-<YYYYMMDD>"),
                               (4, "verify-20261219T170000Z", "preverdict-run-<YYYYMMDD>"),
                               (4, GD + "/..", "preverdict-run-<YYYYMMDD>"),
                               (5, "AB" * 32, "64 hex"), (5, "ab" * 31, "64 hex"), (0, "F" * 40, "40 hex")):
            with self.subTest(i=i, bad=bad):
                a = list(good)
                a[i] = bad
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn(needle, so)

    def test_an_f0_pw_in_another_mode_and_another_pw_in_f0_mode_stop(self):
        rc, so, _ = self.run_args(M, "verify", "universes", PWN)
        self.assertEqual(rc, 2, so)
        rc, so, _ = self.run_args(M, "ll5d-rerun", "rerun", PWN, "ab" * 32)
        self.assertEqual(rc, 2, so)
        rc, so, _ = self.run_args(M, "f0", "f0", "ensemble-arraysa-universes-20261211T033148Z", GD, GSHA)
        self.assertEqual(rc, 2, so)

    def test_wrong_counts_stop_with_usage(self):
        for a in ([M, "f0", "f0", PWN, GD], [M, "f0", "f0", PWN, GD, GSHA, "x"]):
            with self.subTest(n=len(a)):
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2)
                self.assertIn("STOP usage", so)


    def test_the_gate_dir_takes_one_lowercase_suffix(self):
        a = [M, "f0", "f0", PWN, GD, GSHA]
        for gd in GD_GOOD:
            with self.subTest(good=gd):
                rc, so, se = self.run_args(*a[:4], gd, GSHA)
                self.assertEqual(rc, 0, so + se)
                self.assertIn(f" GD={gd} GSHA=", so)
        for gd in GD_BAD:
            with self.subTest(bad=gd):
                rc, so, _ = self.run_args(*a[:4], gd, GSHA)
                self.assertEqual(rc, 2, so)
                self.assertIn("is not preverdict-run-<YYYYMMDD>[-<a-z>]", so)


class LoginJobs(Shell):
    """The F0 PW's jobs: jobids.txt (plain, single link) of "<id> eav139_f0p_<name>" lines, then sacct (stubbed: it
    records its argv and prints the planted rows) must give exactly one bare, ended row per listed job, by name."""
    BLOCK = span(LOGIN, 'if [ "$MODE" = f0 ]; then                           # login_f0.sh step 4',
                 'echo "$fok"') + "fi\n"

    def go(self, jobids, rows, sacct_rc=0, link=False):
        pw = self.t / PWN
        pw.mkdir(exist_ok=True)
        if jobids is not None:
            (pw / "jobids.txt").write_text(jobids)
            if link:
                os.link(pw / "jobids.txt", self.t / "second-link")
        (self.t / "rows").write_text("".join(r + "\n" for r in rows))
        s = self.bin / "sacct"
        s.write_text(f'#!/bin/bash\nprintf "%s\\n" "$@" > {q(str(self.t / "sacct-argv"))}\n'
                     f'cat {q(str(self.t / "rows"))}\nexit {sacct_rc}\n')
        s.chmod(0o755)
        script = f"PYL={q(sys.executable)}; MODE=f0; PW={q(str(pw))}\n" + self.BLOCK + 'echo "END-OK"\n'
        return self.bash(script)

    JOBS = "101 eav139_f0p_gpu_000\n102 eav139_f0p_gpu_001\n103 eav139_f0p_cpu_000\n"
    ROWS = ["101|eav139_f0p_gpu_000|COMPLETED", "102|eav139_f0p_gpu_001|FAILED", "103|eav139_f0p_cpu_000|TIMEOUT"]

    def test_ended_jobs_are_accounted(self):
        rc, so, se = self.go(self.JOBS, self.ROWS)
        self.assertEqual(rc, 0, so + se)
        self.assertIn("PW jobs ended: 3 eav139_f0p jobs, each one bare row; not COMPLETED: "
                      "FINDING 102 eav139_f0p_gpu_001 FAILED FINDING 103 eav139_f0p_cpu_000 TIMEOUT\n", so)
        self.assertTrue(so.rstrip().endswith("END-OK"), so)
        self.assertEqual((self.t / "sacct-argv").read_text().split(), ["-n", "-P", "-X", "-j", "101,102,103", "-o",
                                                                       "JobID,JobName,State"])

    def test_each_job_not_completed_is_a_named_finding_never_silent(self):
        """Any ended state passes the login (the director, 2026-12-19, (a)), but each one that is not COMPLETED is
        printed by id, name and state; all COMPLETED prints "none". The verdict step: the gate's R-JOB fails a member
        whose bound job is not COMPLETED 0:0, and the consumer refuses a receipt that is not a PASS."""
        rows = [r.split("|")[0] + "|" + r.split("|")[1] + "|COMPLETED" for r in self.ROWS]
        rc, so, se = self.go(self.JOBS, rows)
        self.assertEqual(rc, 0, so + se)
        self.assertIn("each one bare row; not COMPLETED: none\n", so)
        for state in ("FAILED", "CANCELLED by 123", "TIMEOUT", "OUT_OF_MEMORY", "NODE_FAIL", "PREEMPTED", "BOOT_FAIL",
                      "DEADLINE"):
            with self.subTest(state=state):
                rc, so, se = self.go(self.JOBS, [*rows[:2], f"103|eav139_f0p_cpu_000|{state}"])
                self.assertEqual(rc, 0, so + se)
                self.assertIn(f"not COMPLETED: FINDING 103 eav139_f0p_cpu_000 {state}\n", so)

    def test_a_bad_jobids_file_stops(self):
        for text in ("", "101\n", "101 eav139_f0p_gpu_000 x\n", "x101 eav139_f0p_gpu_000\n",
                     "101 ensvrfy_f0\n", "101 eav139_f0p_gpu_000\n101 eav139_f0p_gpu_001\n",
                     "101 eav139_f0p_gpu-000\n", "101  eav139_f0p_gpu_000\n"):
            with self.subTest(text=text):
                rc, so, _ = self.go(text, self.ROWS[:1])
                self.assertEqual(rc, 2, so)
                self.assertIn("STOP jobids.txt is not one <id> eav139_f0p_<name> line per job", so)
                self.assertFalse((self.t / "sacct-argv").exists(), "sacct ran on a bad jobids.txt")

    def test_a_missing_or_linked_jobids_file_stops(self):
        rc, so, _ = self.go(None, self.ROWS)
        self.assertEqual(rc, 2, so)
        self.assertIn("STOP no plain single-link jobids.txt", so)
        rc, so, _ = self.go(self.JOBS, self.ROWS, link=True)
        self.assertEqual(rc, 2, so)
        self.assertIn("STOP no plain single-link jobids.txt", so)

    def test_an_unended_missing_extra_or_renamed_job_stops(self):
        for rows in (["101|eav139_f0p_gpu_000|RUNNING", *self.ROWS[1:]], self.ROWS[:2],
                     [*self.ROWS, "104|eav139_f0p_gpu_002|COMPLETED"], ["101.batch|batch|COMPLETED", *self.ROWS[1:]],
                     ["101|eav139_f0p_gpu_009|COMPLETED", *self.ROWS[1:]], [*self.ROWS, self.ROWS[0]],
                     ["101|eav139_f0p_gpu_000|PENDING", *self.ROWS[1:]]):
            with self.subTest(rows=rows):
                rc, so, _ = self.go(self.JOBS, rows)
                self.assertEqual(rc, 2, so)
                self.assertIn("STOP the PW's jobs are not all ended and accounted", so)

    def test_a_failed_sacct_stops(self):
        rc, so, _ = self.go(self.JOBS, self.ROWS, sacct_rc=1)
        self.assertEqual(rc, 2, so)
        self.assertIn("STOP sacct failed", so)

    def test_f0_mode_reads_no_jobid_files_and_no_arrays_a_preflight(self):
        self.assertIn('[ "$MODE" = f0 ] && JF=()', LOGIN)
        after = LOGIN.split('echo "$fok"\n', 1)[1]
        self.assertTrue(after.startswith('elif [ "$MODE" = latredump ]; then'), after[:80])


class LoginJobName(Shell):
    BLOCK = cut(LOGIN, "SRARGS=(); JN=${J}_$TAG", "fi")

    def test_f0_mode_names_the_job_ensvrfy_f0_with_the_gate(self):
        script = (f"MODE=f0; GD={GD}; GSHA={GSHA}; J=ensvrfy; TAG=f0; NAME_RE='^ensvrfy_[a-z0-9_]{{1,3}}$'\n"
                  + self.BLOCK + 'echo "JN=$JN"; printf "ARG %s\\n" "${SRARGS[@]}"; [[ $JN =~ $NAME_RE ]] && echo NAME-OK\n')
        rc, so, se = self.bash(script)
        self.assertEqual(rc, 0, so + se)
        self.assertIn("JN=ensvrfy_f0", so)
        self.assertIn("NAME-OK", so)
        self.assertEqual([l[4:] for l in so.splitlines() if l.startswith("ARG ")], ["f0", GD, GSHA])

    def test_the_publish_line_names_the_mode(self):
        self.assertIn('elif [ "$MODE" = f0 ]; then publish "SUBMITTED f0=$vj PW=$PW VDIR=$VDIR"', LOGIN)


class SbatchArgs(Shell):
    BLOCK = cut(SBATCH, "PW=$1; M=$2; CLS=$3; VDIR=$4; GMODE=${5:-verify}", "fi")
    PW = f"/pscratch/sd/j/josephrb/{PWN}"
    PWBLOCK = cut(SBATCH, 'if [ "$GMODE" = ll5d-rerun ]; then', "fi")

    def run_args(self, *args):
        script = ("set -- " + " ".join(q(a) for a in args) + "\n" + line(SBATCH, "stop() {") +
                  self.BLOCK.replace('echo "host=$(hostname) node=$SLURMD_NODENAME', 'echo "host=x node=x') +
                  self.PWBLOCK + 'printf "G %s\\n" "${GARGS[@]}"; echo "N=${#GARGS[@]}"\n')
        return self.bash(script)

    def good(self):
        return [self.PW, M, "f0", f"{self.PW}/{VD}", "f0", GD, GSHA]

    def test_the_guard_gets_exactly_the_f0_arguments(self):
        rc, so, se = self.run_args(*self.good())
        self.assertEqual(rc, 0, so + se)
        self.assertEqual([l[2:] for l in so.splitlines() if l.startswith("G ")],
                         ["--mode", "f0", "--gate-dir", GD, "--expect-gate-sha256", GSHA])

    def test_bad_f0_arguments_stop(self):
        for i, bad, needle in ((5, "preverdict-run-2026121", "preverdict-run-<YYYYMMDD>"),
                               (5, "", "preverdict-run-<YYYYMMDD>"), (6, "AB" * 32, "64 hex"), (6, "", "64 hex"),
                               (2, "rerun", "class f0) only"),
                               (0, "/pscratch/sd/j/josephrb/eav139-f0-smoke-20261218T203236Z", "not an eav139-f0-submit PW"),
                               (0, f"/elsewhere/{PWN}", "not an eav139-f0-submit PW"),
                               (0, self.PW + "/x", "not an eav139-f0-submit PW"),
                               (4, "f1", "usage")):
            with self.subTest(i=i, bad=bad):
                a = self.good()
                a[i] = bad
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn(needle, so)

    def test_other_counts_stop(self):
        for a in (self.good() + ["x"], self.good()[:6]):
            with self.subTest(n=len(a)):
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn("usage", so)

    def test_verify_form_on_an_f0_pw_stops(self):
        rc, so, _ = self.run_args(self.PW, M, "f0", f"{self.PW}/{VD}")
        self.assertEqual(rc, 2, so)
        self.assertIn("not an ensemble-arraysa-f0 PW", so)


    def test_the_gate_dir_takes_one_lowercase_suffix(self):
        for gd in GD_GOOD:
            with self.subTest(good=gd):
                a = self.good()
                a[5] = gd
                rc, so, se = self.run_args(*a)
                self.assertEqual(rc, 0, so + se)
                self.assertEqual([l[2:] for l in so.splitlines() if l.startswith("G ")],
                                 ["--mode", "f0", "--gate-dir", gd, "--expect-gate-sha256", GSHA])
        for gd in GD_BAD:
            with self.subTest(bad=gd):
                a = self.good()
                a[5] = gd
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn("is not preverdict-run-<YYYYMMDD>[-<a-z>]", so)


class ConnectMode(Shell):
    BLOCK = cut(CONNECT, 'case "$MODE" in', "esac")

    def run_args(self, *args):
        script = ("set -- " + " ".join(q(a) for a in args) + "\nSL=/login SF=/fetch SL_SHA=s SF_SHA=t\n"
                  'GOSHA=${1:-}; TOKEN=${2:-}; MODE=${3:-}\n' + self.BLOCK + 'echo "RCMD=$RCMD FLAG=$FLAG SCRIPT=$SCRIPT"\n')
        return self.bash(script)

    def good(self):
        return ["e" * 64, "ACK-COV2D-X", "f0", M, PWN, GD, GSHA]

    def test_the_remote_command_is_exact(self):
        rc, so, _ = self.run_args(*self.good(), "--check-only")
        self.assertEqual(rc, 0, so)
        self.assertEqual(so.strip(), f"RCMD=exec timeout -k 150 1500 nice -n 19 bash -s {M} f0 f0 {PWN} {GD} {GSHA} "
                                     "FLAG=--check-only SCRIPT=/login")
        rc, so, _ = self.run_args(*self.good())
        self.assertEqual((rc, so.strip().endswith("FLAG= SCRIPT=/login")), (0, True), so)

    def test_bad_arguments_refuse(self):
        for i, bad in ((3, "F" * 40), (4, "ensemble-arraysa-universes-20261211T033148Z"),
                       (4, "eav139-f0-smoke-20261218T203236Z"), (4, PWN + ";x"), (5, "preverdict-run-2026121"),
                       (5, GD + ";x"), (6, "a" * 65), (6, "")):
            with self.subTest(i=i, bad=bad):
                a = self.good()
                a[i] = bad
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn("REFUSED", so)
        for extra in (["--force"], ["--check-only", "x"]):
            rc, so, _ = self.run_args(*self.good(), *extra)
            self.assertEqual(rc, 2, so)
        rc, so, _ = self.run_args(*self.good()[:6])
        self.assertEqual(rc, 2, so)

    def test_fetch_takes_an_f0_submit_pw_and_no_other_f0_name(self):
        rc, so, _ = self.run_args("e" * 64, "ACK-COV2D-X", "fetch", PWN, VD)
        self.assertEqual(rc, 0, so)
        self.assertIn(f"bash -s fetch {PWN} {VD}", so)
        for bad in ("eav139-f0-smoke-20261218T203236Z", "eav139-f0-submit-2026121T203236Z", "x" + PWN, PWN + "/.."):
            rc, so, _ = self.run_args("e" * 64, "ACK-COV2D-X", "fetch", bad, VD)
            self.assertEqual(rc, 2, bad)


    def test_the_gate_dir_takes_one_lowercase_suffix(self):
        for gd in GD_GOOD:
            with self.subTest(good=gd):
                a = self.good()
                a[5] = gd
                rc, so, se = self.run_args(*a, "--check-only")
                self.assertEqual(rc, 0, so + se)
                self.assertIn(f" {PWN} {gd} {GSHA} FLAG=--check-only", so)
        for gd in GD_BAD:
            with self.subTest(bad=gd):
                a = self.good()
                a[5] = gd
                rc, so, _ = self.run_args(*a, "--check-only")
                self.assertEqual(rc, 2, so)
                self.assertIn("REFUSED: the gate dir is not a preverdict-run-<YYYYMMDD>[-<a-z>] name", so)


class FetchName(Shell):
    def go(self, pwn):
        script = ("set -- fetch " + q(pwn) + f" {VD}\n" +
                  span(FETCH, '[ "$1" = fetch ] && [ "$#" -eq 3 ]', "[[ $3 =~ ^verify-") + 'echo NAME-OK\n')
        return self.bash(script)

    def test_fetch_accepts_the_f0_submit_name_and_the_earlier_names(self):
        for pwn, ok in ((PWN, True), ("ensemble-arraysa-universes-20261211T033148Z", True),
                        ("ensemble-ll5d-rerun-20261211T150000Z", True), ("eav139-f0-smoke-20261218T203236Z", False),
                        ("x" + PWN, False), (PWN + "/..", False), ("eav139-f0-submit-20261218T2032Z", False)):
            with self.subTest(pwn=pwn):
                rc, so, _ = self.go(pwn)
                self.assertEqual(rc == 0, ok, so)

    def test_the_file_loop_prints_each_f0_file_with_its_digest_and_bytes(self):
        """The real FILE loop over a planted F0 VDIR: guard.json and the four out/f0 files are each printed once with
        the sha256 and size of their bytes; a hard-linked one is SKIPPED."""
        vdir = self.t / PWN / VD
        want = {}
        for i, rel in enumerate(["out/guard.json", *[f"out/f0/{n}" for n in
                                                     ("f0-class.json", "class-verify.json", "class-manifest.tsv",
                                                      "class-inputs.tsv")]]):
            p = vdir / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            b = f"{rel} {i}\n".encode()
            p.write_bytes(b)
            want[rel] = (hashlib.sha256(b).hexdigest(), len(b), b.decode())
        os.link(vdir / "out/f0/class-inputs.tsv", self.t / "second-link")
        real = shutil.which("sha256sum", path="/usr/bin:/bin:/sbin:/usr/sbin:/usr/local/bin:/opt/homebrew/bin")
        if real is None:
            self.skipTest("no sha256sum on this host")
        os.symlink(real, self.bin / "sha256sum")
        loop = span(FETCH, 'for f in "$VDIR"/job-*.out', "done")
        script = (f"VDIR={q(str(vdir))}\nRC=0\n" + line(FETCH, "fail() {") + func(FETCH, "plain") + func(FETCH, "show")
                  + loop + 'echo "RC=$RC"\n')
        rc, so, se = self.bash(script)
        self.assertEqual(rc, 0, se)
        self.assertTrue(so.rstrip().endswith("RC=0"), so)
        for rel, (h, n, text) in want.items():
            with self.subTest(rel=rel):
                if rel == "out/f0/class-inputs.tsv":
                    self.assertIn(f"== SKIPPED {rel} (not a plain file)", so)
                    self.assertNotIn(text, so)
                else:
                    self.assertEqual(1, so.count(f"== FILE {rel} sha256={h} bytes={n}\n{text}"), so)


# ------------------------------------------------------------------------------------------------------------- D02
# D02 (#2425 residual): each script pins LC_ALL=C before its first regex test. Under a UTF-8 locale bash's [0-9] admits
# Arabic-Indic digits and [a-z] admits e-acute (glibc en_US.UTF-8, measured on the fleet), so without the pin a gate
# would pass names the Python gates refuse. Shell.bash runs under LC_ALL=C, so each class below re-runs EVERY test of
# its base under en_US.UTF-8 with only the script's own export line in front.
UTF8 = "en_US.UTF-8"
SCRIPTS = {"login_verify.sh": LOGIN, "sbatch_verify.sh": SBATCH, "connect_verify.sh": CONNECT}


def utf8_live() -> bool:
    """True if this host's en_US.UTF-8 reproduces the defect (else the UTF-8 re-runs below prove nothing)."""
    p = subprocess.run(["bash", "-c", '[[ $1 =~ ^[0-9]$ ]]', "x", "\u0662"], env={"PATH": "/usr/bin:/bin", "LC_ALL": UTF8},
                       capture_output=True)
    return p.returncode == 0


class Utf8:
    SRC = ""

    def bash(self, script: str, env=None, timeout=60):
        return super().bash(line(self.SRC, "export LC_ALL=C") + script, {"LC_ALL": UTF8, **(env or {})}, timeout)


class LoginArgsUtf8(Utf8, LoginArgs):
    SRC = LOGIN


class SbatchArgsUtf8(Utf8, SbatchArgs):
    SRC = SBATCH


class ConnectModeUtf8(Utf8, ConnectMode):
    SRC = CONNECT


@unittest.skipUnless(utf8_live(), f"{UTF8} does not reproduce the defect here, so the UTF-8 re-runs prove nothing")
class Utf8Control(Shell):
    """Without the export, under en_US.UTF-8, the same gate lines PASS a non-ASCII name: the re-runs above are live."""
    def test_without_the_pin_the_gate_regex_admits_arabic_digits(self):
        gd = GD_BAD[-1]
        for name, text in SCRIPTS.items():
            (l,) = [x for x in text.split("\n") if "preverdict-run-[0-9]{8}(-[a-z])?$" in x and "=~" in x]
            probe = (f"stop() {{ exit 9; }}\nGD={q(gd)}\n" + l.replace("exit 2", "exit 9")   # refuse = rc 9 either way
                     + "\necho ADMITTED\n")
            for env, want in (({"LC_ALL": UTF8}, "ADMITTED"), ({"LC_ALL": "C"}, None)):
                with self.subTest(script=name, env=env):
                    rc, so, _ = self.bash(probe, env)
                    if want:
                        self.assertIn(want, so)
                    else:
                        self.assertEqual(rc, 9, so)


class LcAllStatic(unittest.TestCase):
    def test_each_script_exports_lc_all_c_at_top_level_before_its_first_regex(self):
        for name, text in SCRIPTS.items():
            with self.subTest(script=name):
                lines = text.split("\n")
                pins = [i for i, l in enumerate(lines) if l.startswith("export LC_ALL=C ") or l == "export LC_ALL=C"]
                self.assertEqual(len(pins), 1)
                first = min(i for i, l in enumerate(lines) if "=~" in l and not l.lstrip().startswith("#"))
                self.assertLess(pins[0], first)
                again = [l for l in lines if re.search(r"\b(LC_ALL|LC_CTYPE|LC_COLLATE|LANG)=", l)
                         and not l.lstrip().startswith("#")]
                self.assertEqual(again, [lines[pins[0]]])


if __name__ == "__main__":
    unittest.main()
