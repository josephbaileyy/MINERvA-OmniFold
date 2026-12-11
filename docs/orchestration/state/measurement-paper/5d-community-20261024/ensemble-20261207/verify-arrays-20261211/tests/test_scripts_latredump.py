#!/usr/bin/env python3
"""Script-gate tests for the latredump mode's shell code (verify-arrays-20261211; ibu-chi 6e1a2bcf, the director's
ruling 2026-12-11). As test_scripts_ll5d.py, each case runs the REAL text cut from the shipped scripts under bash
with stubs:
- login_verify.sh: the argument and PW checks (through the job names they set); the jobid files (dump/main/repeat);
  the latredump sacct block on run 3's REAL bare rows (from the committed run-3 fetch) and on corrupted rows; the job
  name and the guard arguments;
- sbatch_verify.sh: the argument parse that builds --mode latredump, and the exact-PW check;
- connect_verify.sh: the latredump mode block and fetch's PW-name rule;
- fetch_verify.sh: its PW-name rule.
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scripts_verify import PKG, Shell, line  # noqa: E402
from test_scripts_second_reader import cut, q  # noqa: E402
from test_scripts_ll5d import span  # noqa: E402

LOGIN = (PKG / "login_verify.sh").read_text()
SBATCH = (PKG / "sbatch_verify.sh").read_text()
CONNECT = (PKG / "connect_verify.sh").read_text()
FETCH = (PKG / "fetch_verify.sh").read_text()
LAT = PKG.parent / "lateral-redump-20261209"
PWN = "ensemble-latredump-20261210b"
M = "f" * 40
NAMES = ("enslat_dump", "enslat_main", "enslat_repeat")


def run3_bare_rows() -> list:
    """run 3's three bare sacct rows (JobID|JobName|State), as `sacct -X -o JobID,JobName,State` prints them, from
    the committed fetch's '== sacct' block."""
    text = (LAT / "run3-fetch-20261210T204139Z" / "s.out").read_text()
    block = text.split("== sacct ", 1)[1].split("\n== ", 1)[0].splitlines()[2:]
    rows = [r.split("|") for r in block if r and "." not in r.split("|")[0]]
    return [f"{r[0]}|{r[1]}|{r[2]}" for r in rows]


class LoginArgs(Shell):
    BLOCK = (span(LOGIN, '{ [ "$MODE" = verify ] && [ "$#" -eq 4 ]; }', "  JFIRST=ensarra_first_$TAG") + "fi\n"
             ).replace("TAG=${TAG,,}", 'TAG=$(tr A-Z a-z <<< "$TAG")')

    def run_args(self, *args):
        script = ("set -- " + " ".join(q(a) for a in args) + "\nM=$1; MODE=$2; CLS=$3; PWN=${4:-}; MV=${5:-}; "
                  "MSHA=${6:-}; TN=${7:-}; TSHA=${8:-}\n" + self.BLOCK +
                  'echo "OK $MODE TAG=$TAG J=$JFIRST,$JMAIN,$JREP"\n')
        return self.bash(script)

    def test_the_good_arguments_set_latredump_logins_job_names(self):
        rc, so, se = self.run_args(M, "latredump", "laterals", PWN)
        self.assertEqual(rc, 0, so + se)
        self.assertEqual(so.strip(), "OK latredump TAG=lat J=" + ",".join(NAMES))

    def test_the_names_are_latredump_logins_own(self):
        login = (LAT / "latredump_login.sh").read_text()
        self.assertIn("\nJ=enslat\n", login)
        for n in ("dump", "main", "repeat"):
            self.assertIn(f'-J "${{J}}_{n}"', login)

    def test_each_bad_argument_stops(self):
        good = [M, "latredump", "laterals", PWN]
        for i, bad, needle in ((2, "universes", "laterals only"), (2, "Laterals", "laterals only"),
                               (3, "ensemble-latredump-20261210a", "not run 3's PW"),
                               (3, "ensemble-latredump-20261210", "not run 3's PW"),
                               (3, PWN + "x", "not run 3's PW"), (3, "ensemble-arraysa-laterals-20261211T033148Z",
                                                                  "not run 3's PW")):
            with self.subTest(i=i, bad=bad):
                a = list(good)
                a[i] = bad
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn(needle, so)

    def test_run_3s_pw_in_verify_mode_stops(self):
        rc, so, _ = self.run_args(M, "verify", "laterals", PWN)
        self.assertEqual(rc, 2, so)

    def test_wrong_counts_stop_with_usage(self):
        for a in ([M, "latredump", "laterals"], [M, "latredump", "laterals", PWN, "x"]):
            with self.subTest(n=len(a)):
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2)
                self.assertIn("STOP usage", so)


class LoginJobids(Shell):
    # the jobid loop through run 3's ordered-ids check (ibu-chi read 1, 95243b1c)
    BLOCK = span(LOGIN, "ids=(); JF=(first main repeat)", '  [ "${ids[*]}" = "62963094 62963095 62963096" ]') + "fi\n"

    def go(self, mode, files):
        pw = self.t / f"{len(list(self.t.iterdir()))}" / PWN          # a fresh PW per call
        pw.mkdir(parents=True)
        for name, text in files.items():
            (pw / name).write_text(text)
        return self.bash(f"PW={q(str(pw))}; MODE={q(mode)}\n" + self.BLOCK + 'echo "IDS=${ids[*]}"\n')

    def test_latredump_reads_dump_main_repeat(self):
        rc, so, se = self.go("latredump", {"dump.jobid": "62963094\n", "main.jobid": "62963095\n",
                                           "repeat.jobid": "62963096\n", "first.jobid": "1\n"})
        self.assertEqual(rc, 0, so + se)
        self.assertEqual(so.strip().splitlines()[-1], "IDS=62963094 62963095 62963096")

    def test_latredump_without_dump_jobid_stops_and_verify_needs_first(self):
        rc, so, _ = self.go("latredump", {"first.jobid": "1\n", "main.jobid": "2\n", "repeat.jobid": "3\n"})
        self.assertEqual(rc, 2, so)
        self.assertIn("no plain single-link dump.jobid", so)
        rc, so, _ = self.go("verify", {"dump.jobid": "1\n", "main.jobid": "2\n", "repeat.jobid": "3\n"})
        self.assertEqual(rc, 2, so)
        self.assertIn("first.jobid", so)

    def test_latredump_needs_run_3s_ids_in_order(self):
        good = {"dump.jobid": "62963094\n", "main.jobid": "62963095\n", "repeat.jobid": "62963096\n"}
        cases = {
            "main and repeat swapped": {"main.jobid": "62963096\n", "repeat.jobid": "62963095\n"},
            "dump and main swapped": {"dump.jobid": "62963095\n", "main.jobid": "62963094\n"},
            "another dump job": {"dump.jobid": "62963093\n"},
            "another repeat job": {"repeat.jobid": "62963097\n"},
            "a leading zero": {"dump.jobid": "062963094\n"},
        }
        for name, edit in cases.items():
            with self.subTest(name):
                rc, so, _ = self.go("latredump", {**good, **edit})
                self.assertEqual(rc, 2, so)
                self.assertIn("not run 3's 62963094 62963095 62963096", so)

    def test_verify_mode_takes_any_three_ids(self):
        rc, so, se = self.go("verify", {"first.jobid": "7\n", "main.jobid": "8\n", "repeat.jobid": "9\n"})
        self.assertEqual(rc, 0, so + se)
        self.assertEqual(so.strip().splitlines()[-1], "IDS=7 8 9")


class LoginSacct(Shell):
    BLOCK = span(LOGIN, '"$PYL" -I -B -c \'import sys', '  "${ids[@]}" "$JFIRST" "$JMAIN" "$JREP"')

    def go(self, rows, ids=("62963094", "62963095", "62963096"), names=NAMES):
        script = (f"PYL={q(sys.executable)}; ids=({' '.join(ids)}); JFIRST={names[0]}; JMAIN={names[1]}; "
                  f"JREP={names[2]}\nst={q(chr(10).join(rows))}\n" + self.BLOCK)
        return self.bash(script)

    def test_run_3s_real_rows_pass(self):
        rows = run3_bare_rows()
        self.assertEqual([r.split("|")[1] for r in rows], list(NAMES))
        rc, so, se = self.go(rows)
        self.assertEqual(rc, 0, so + se)
        self.assertIn("dump, main and repeat COMPLETED", so)

    def test_each_bad_accounting_stops(self):
        real = run3_bare_rows()
        cases = {
            "a TIMEOUT": [real[0], real[1], real[2].replace("COMPLETED", "TIMEOUT")],
            "a FAILED dump": [real[0].replace("COMPLETED", "FAILED"), *real[1:]],
            "CANCELLED by": [real[0], real[1].replace("COMPLETED", "CANCELLED by 1"), real[2]],
            "a missing row": real[:2],
            "an extra row": [*real, "62963097|enslat_main|COMPLETED"],
            "a repeated row": [*real, real[1]],
            "a renamed job": [real[0], real[1].replace("enslat_main", "ensarra_main_uni"), real[2]],
            "names swapped": [real[0], real[1].replace("enslat_main", "enslat_repeat"),
                              real[2].replace("enslat_repeat", "enslat_main")],
            "an array element": [real[0], real[1].replace("62963095|", "62963095_0|"), real[2]],
            "no rows": [],
        }
        for what, rows in cases.items():
            with self.subTest(what):
                rc, so, _ = self.go(rows)
                self.assertEqual(rc, 2, so)
                self.assertIn("STOP run 3's jobs are not exactly its three COMPLETED jobs", so)

    def test_two_equal_ids_stop(self):
        real = run3_bare_rows()
        rc, so, _ = self.go(real, ids=("62963094", "62963095", "62963095"))
        self.assertEqual(rc, 2, so)


class LoginJobName(Shell):
    BLOCK = cut(LOGIN, "SRARGS=(); JN=${J}_$TAG", "fi")

    def test_latredump_names_the_job_ensvrfy_lat_and_passes_only_the_mode(self):
        script = ("MODE=latredump; J=ensvrfy; TAG=lat; NAME_RE='^ensvrfy_[a-z0-9_]{1,3}$'\n" + self.BLOCK +
                  'echo "JN=$JN"; printf "ARG %s\\n" "${SRARGS[@]}"; [[ $JN =~ $NAME_RE ]] && echo NAME-OK\n')
        rc, so, se = self.bash(script)
        self.assertEqual(rc, 0, so + se)
        self.assertIn("JN=ensvrfy_lat", so)
        self.assertIn("NAME-OK", so)
        self.assertEqual([l[4:] for l in so.splitlines() if l.startswith("ARG ")], ["latredump"])

    def test_latredump_publishes_its_own_submitted_line(self):
        """each mode publishes its own SUBMITTED <mode>=<job> (ibu-chi read 1, 95243b1c): run the real publish chain"""
        chain = span(LOGIN, 'if [ "$MODE" = second-reader ]; then publish', 'else publish "SUBMITTED verify=$vj')
        for mode, want in (("latredump", "SUBMITTED latredump=77 PW=/p VDIR=/v"),
                           ("verify", "SUBMITTED verify=77 PW=/p VDIR=/v"),
                           ("second-reader", "SUBMITTED second-reader=77 PW=/p VDIR=/v"),
                           ("ll5d-rerun", "SUBMITTED ll5d-rerun=77 PW=/p VDIR=/v")):
            with self.subTest(mode):
                rc, so, se = self.bash(f'publish() {{ echo "PUB $1"; }}; MODE={q(mode)}; vj=77; PW=/p; VDIR=/v\n' + chain)
                self.assertEqual(rc, 0, so + se)
                self.assertEqual(so.strip(), "PUB " + want)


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
        return [self.PW, M, "laterals", self.PW + "/verify-20261211T170000Z", "latredump"]

    def test_the_guard_gets_exactly_the_latredump_arguments(self):
        rc, so, se = self.run_args(*self.good())
        self.assertEqual(rc, 0, so + se)
        self.assertEqual([l[2:] for l in so.splitlines() if l.startswith("G ")], ["--mode", "latredump"])

    def test_bad_latredump_arguments_stop(self):
        for i, bad, needle in ((2, "universes", "laterals only"),
                               (0, "/pscratch/sd/j/josephrb/ensemble-latredump-20261210a", "not run 3's PW"),
                               (0, f"/elsewhere/{PWN}", "not run 3's PW"), (0, self.PW + "/", "not run 3's PW"),
                               (0, "/pscratch/sd/j/josephrb/ensemble-arraysa-laterals-20261211T033148Z", "not run 3's PW"),
                               (4, "latredumps", "usage")):
            with self.subTest(i=i, bad=bad):
                a = self.good()
                a[i] = bad
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn(needle, so)

    def test_other_counts_stop(self):
        for a in (self.good() + ["x"], self.good()[:4] + ["latredump", "ab" * 32]):
            with self.subTest(n=len(a)):
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)

    def test_verify_form_on_run_3s_pw_stops(self):
        rc, so, _ = self.run_args(self.PW, M, "laterals", self.PW + "/verify-20261211T170000Z")
        self.assertEqual(rc, 2, so)
        self.assertIn("not an ensemble-arraysa-laterals PW", so)


class ConnectMode(Shell):
    BLOCK = cut(CONNECT, 'case "$MODE" in', "esac")

    def run_args(self, *args):
        script = ("set -- " + " ".join(q(a) for a in args) + "\nSL=/login SF=/fetch SL_SHA=s SF_SHA=t\n"
                  'GOSHA=${1:-}; TOKEN=${2:-}; MODE=${3:-}\n' + self.BLOCK + 'echo "RCMD=$RCMD FLAG=$FLAG SCRIPT=$SCRIPT"\n')
        return self.bash(script)

    def test_the_remote_command_is_exact(self):
        for flag in ([], ["--check-only"]):
            with self.subTest(flag=flag):
                rc, so, _ = self.run_args("e" * 64, "ACK-COV2D-X", "latredump", M, *flag)
                self.assertEqual(rc, 0, so)
                self.assertEqual(so.strip(), f"RCMD=exec timeout -k 150 1500 nice -n 19 bash -s {M} latredump laterals "
                                             f"{PWN} FLAG={''.join(flag)} SCRIPT=/login")

    def test_bad_arguments_refuse(self):
        for args in (["latredump", "F" * 40], ["latredump", M[:-1]], ["latredump"], ["latredump", M, PWN],
                     ["latredump", M, "--force"], ["latredump", M, "--check-only", "x"]):
            with self.subTest(args=args):
                rc, so, _ = self.run_args("e" * 64, "ACK-COV2D-X", *args)
                self.assertEqual(rc, 2, so)
                self.assertIn("REFUSED", so)

    def test_fetch_takes_run_3s_pw_and_no_other_latredump_name(self):
        vd = "verify-20261211T170000Z"
        rc, so, _ = self.run_args("e" * 64, "ACK-COV2D-X", "fetch", PWN, vd)
        self.assertEqual(rc, 0, so)
        self.assertIn(f"bash -s fetch {PWN} {vd}", so)
        for bad in ("ensemble-latredump-20261210a", "ensemble-latredump-20261210", PWN + "x", "x" + PWN):
            with self.subTest(bad=bad):
                rc, so, _ = self.run_args("e" * 64, "ACK-COV2D-X", "fetch", bad, vd)
                self.assertEqual(rc, 2, bad)


class FetchName(Shell):
    def go(self, pwn):
        script = ("set -- fetch " + q(pwn) + " verify-20261211T170000Z\n" +
                  span(FETCH, '[ "$1" = fetch ] && [ "$#" -eq 3 ]', "[[ $3 =~ ^verify-") + 'echo NAME-OK\n')
        return self.bash(script)

    def test_fetch_accepts_run_3s_pw_only_among_latredump_names(self):
        for pwn, ok in ((PWN, True), ("ensemble-arraysa-universes-20261211T033148Z", True),
                        ("ensemble-latredump-20261210a", False), (PWN + "x", False), ("x" + PWN, False),
                        (PWN + "/..", False), ("ensemble-latredump-20261210T120000Z", False)):
            with self.subTest(pwn=pwn):
                rc, so, _ = self.go(pwn)
                self.assertEqual(rc == 0, ok, so)


if __name__ == "__main__":
    unittest.main()
