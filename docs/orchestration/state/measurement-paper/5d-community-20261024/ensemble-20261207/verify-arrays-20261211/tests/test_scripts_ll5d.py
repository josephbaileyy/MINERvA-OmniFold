#!/usr/bin/env python3
"""Script-gate tests for the ll5d-rerun mode's shell code (verify-arrays-20261211; LR, 2026-12-11).

As test_scripts_second_reader.py (Shell harness and GNU-stat shim from test_scripts_verify.py), each case runs the REAL
text cut from the shipped scripts under bash, with stubs:
- login_verify.sh: the argument and PW-name checks (through the job names they set), the preflight check (its inline
  python, run with this interpreter), the sacct accounting check, and the job name and sbatch arguments;
- sbatch_verify.sh: the argument parse that builds the guard's --mode ll5d-rerun arguments, and the PW-name check;
- connect_verify.sh: the mode block that builds the remote command (and fetch's PW-name rule);
- fetch_verify.sh: its PW-name rule.
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scripts_verify import PKG, Shell, line  # noqa: E402
from test_scripts_second_reader import cut, q  # noqa: E402

LOGIN = (PKG / "login_verify.sh").read_text()
SBATCH = (PKG / "sbatch_verify.sh").read_text()
CONNECT = (PKG / "connect_verify.sh").read_text()
FETCH = (PKG / "fetch_verify.sh").read_text()
PWN = "ensemble-ll5d-rerun-20261211T150000Z"
PSHA = "ab" * 32
M = "f" * 40


def span(text: str, first: str, last: str) -> str:
    """From the one line starting with `first` through the one line starting with `last` (inclusive)."""
    lines = text.split("\n")
    (i,) = [k for k, l in enumerate(lines) if l.startswith(first)]
    (j,) = [k for k, l in enumerate(lines) if l.startswith(last)]
    assert i < j
    return "\n".join(lines[i:j + 1]) + "\n"


class LoginArgs(Shell):
    # the usage check through the PW-name block (it ends where the arrays-a job names are set, then its fi)
    # macOS /bin/bash is 3.2, which lacks ${TAG,,} (NERSC's bash has it): the test's copy lowercases with tr instead
    BLOCK = (span(LOGIN, '{ [ "$MODE" = verify ] && [ "$#" -eq 4 ]; }', "  JFIRST=ensarra_first_$TAG") + "fi\n"
             ).replace("TAG=${TAG,,}", 'TAG=$(tr A-Z a-z <<< "$TAG")')

    def run_args(self, *args):
        script = ("set -- " + " ".join(q(a) for a in args) + "\nM=$1; MODE=$2; CLS=$3; PWN=${4:-}; MV=${5:-}; "
                  "MSHA=${6:-}; TN=${7:-}; TSHA=${8:-}\n" + self.BLOCK +
                  'echo "OK $MODE TAG=$TAG PSHA=$PSHA MV=$MV J=$JFIRST,$JMAIN,$JREP"\n')
        return self.bash(script)

    def test_the_good_ll5d_arguments_set_ll5d_logins_job_names(self):
        rc, so, se = self.run_args(M, "ll5d-rerun", "rerun", PWN, PSHA)
        self.assertEqual(rc, 0, so + se)
        self.assertEqual(so.strip(), f"OK ll5d-rerun TAG=l5r PSHA={PSHA} MV= "
                                     "J=ensll5d_rerun_first,ensll5d_rerun_main,ensll5d_rerun_repeat")

    def test_the_names_are_ll5d_logins_own(self):
        """ll5d_login.sh names its jobs ${J}_${SET}_first|main|repeat with J=ensll5d."""
        ll5d = (PKG.parent / "ll5d-launch-20261209" / "ll5d_login.sh").read_text()
        self.assertIn('NAMES=("${J}_${SET}_first" "${J}_${SET}_main" "${J}_${SET}_repeat")', ll5d)
        self.assertIn("J=ensll5d\n", ll5d)

    def test_verify_mode_keeps_the_arrays_a_names(self):
        rc, so, _ = self.run_args(M, "verify", "universes", "ensemble-arraysa-universes-20261211T033148Z")
        self.assertEqual(rc, 0, so)
        self.assertEqual(so.strip(), "OK verify TAG=uni PSHA= MV= J=ensarra_first_uni,ensarra_main_uni,ensarra_rep_uni")

    def test_each_bad_argument_stops(self):
        good = [M, "ll5d-rerun", "rerun", PWN, PSHA]
        for i, bad, needle in ((2, "new", "set rerun only"), (2, "universes", "set rerun only"),
                               (3, "ensemble-ll5d-new-20261211T150000Z", "not an ensemble-ll5d-rerun"),
                               (3, "ensemble-arraysa-rerun-20261211T150000Z", "not an ensemble-ll5d-rerun"),
                               (3, "ensemble-debug-ll5d-rerun-20261211T150000Z", "not an ensemble-ll5d-rerun"),
                               (3, PWN + "x", "not an ensemble-ll5d-rerun"), (4, "AB" * 32, "64 hex"),
                               (4, "ab" * 31, "64 hex"), (0, "F" * 40, "40 hex")):
            with self.subTest(i=i, bad=bad):
                a = list(good)
                a[i] = bad
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn(needle, so)

    def test_an_arrays_a_pw_in_ll5d_mode_and_an_ll5d_pw_in_verify_mode_stop(self):
        rc, so, _ = self.run_args(M, "ll5d-rerun", "rerun", "ensemble-arraysa-universes-20261211T033148Z", PSHA)
        self.assertEqual(rc, 2, so)
        rc, so, _ = self.run_args(M, "verify", "universes", PWN)
        self.assertEqual(rc, 2, so)

    def test_wrong_counts_stop_with_usage(self):
        for a in ([M, "ll5d-rerun", "rerun", PWN], [M, "ll5d-rerun", "rerun", PWN, PSHA, "x"]):
            with self.subTest(n=len(a)):
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2)
                self.assertIn("STOP usage", so)


class LoginPreflight(Shell):
    BLOCK = span(LOGIN, 'nt=$("$PYL" -I -B -c', "print(n)' ")

    def go(self, doc, mode="ll5d-rerun", cls="rerun", psha=PSHA):
        pf = self.t / "preflight.json"
        pf.write_text(json.dumps(doc))
        script = (f"PYL={q(sys.executable)}; PF={q(str(pf))}; MODE={q(mode)}; CLS={q(cls)}; PSHA={q(psha)}\n"
                  + self.BLOCK + 'echo "NT=$nt"\n')
        return self.bash(script)

    def good(self, **over):
        d = {"schema": "ensemble-ll5d-run/1", "pass": "preflight", "pass_all": True, "set": "rerun",
             "plan": {"path": "/x", "sha256": PSHA},
             "plan_summary": {"n_tasks": 3, "n_members": 8, "members_per_task": 3}}
        d.update(over)
        return d

    def test_a_good_rerun_preflight_gives_n_tasks(self):
        rc, so, se = self.go(self.good())
        self.assertEqual((rc, so.strip()), (0, "NT=3"), se)

    def test_each_bad_record_stops(self):
        cases = [self.good(set="new"), self.good(plan={"sha256": "cd" * 32}), self.good(plan=PSHA),
                 self.good(pass_all=False), self.good(**{"pass": "first"}),
                 self.good(plan_summary={"n_tasks": 2, "n_members": 8, "members_per_task": 3}),
                 self.good(plan_summary={"n_tasks": 3, "n_members": 8, "members_per_task": None}),
                 self.good(schema="ensemble-pilot-run/1")]
        for key in ("set", "schema"):
            d = self.good()
            del d[key]
            cases.append(d)
        for doc in cases:
            with self.subTest(doc=doc):
                rc, so, _ = self.go(doc)
                self.assertEqual(rc, 2, so)
                self.assertIn("STOP the PW's preflight record", so)

    def test_ll5d_mode_has_no_1000_task_cap_and_verify_mode_keeps_it(self):
        """run_ll5d_launch derives n_tasks from the table with no cap: 1662 members one per task is 1662 tasks."""
        big = {"n_tasks": 1662, "n_members": 1662, "members_per_task": 1}
        rc, so, se = self.go(self.good(plan_summary=big))
        self.assertEqual((rc, so.strip()), (0, "NT=1662"), se)
        doc = self.good(**{"class": "universes", "plan_summary": {"n_tasks": 1001, "n_members": 1001,
                                                                  "members_per_task": 1}})
        rc, so, _ = self.go(doc, mode="verify", cls="universes", psha="")
        self.assertEqual(rc, 2, so)
        doc["plan_summary"] = {"n_tasks": 1000, "n_members": 1000, "members_per_task": 1}
        rc, so, _ = self.go(doc, mode="verify", cls="universes", psha="")
        self.assertEqual((rc, so.strip()), (0, "NT=1000"))

    def test_a_wrong_go_plan_sha_stops(self):
        rc, so, _ = self.go(self.good(), psha="cd" * 32)
        self.assertEqual(rc, 2, so)

    def test_verify_mode_still_reads_the_class_field(self):
        doc = self.good(**{"class": "universes"})
        rc, so, _ = self.go(doc, mode="verify", cls="universes", psha="")
        self.assertEqual((rc, so.strip()), (0, "NT=3"))
        rc, so, _ = self.go(doc, mode="verify", cls="laterals", psha="")
        self.assertEqual(rc, 2, so)


class LoginSacct(Shell):
    BLOCK = span(LOGIN, '"$PYL" -I -B -c \'import re, sys', '  "${ids[0]}" "${ids[1]}" "${ids[2]}"')

    def go(self, rows, names=("ensll5d_rerun_first", "ensll5d_rerun_main", "ensll5d_rerun_repeat"), nt=2):
        script = (f"PYL={q(sys.executable)}; ids=(11 12 13); nt={nt}; JFIRST={names[0]}; JMAIN={names[1]}; "
                  f"JREP={names[2]}\nst={q(chr(10).join(rows))}\n" + self.BLOCK)
        return self.bash(script)

    def rows(self):
        return ["11|ensll5d_rerun_first|COMPLETED", "12_0|ensll5d_rerun_main|COMPLETED",
                "12_1|ensll5d_rerun_main|COMPLETED", "13_0|ensll5d_rerun_repeat|COMPLETED",
                "13_1|ensll5d_rerun_repeat|FAILED"]

    def test_ll5d_rows_are_accounted(self):
        rc, so, se = self.go(self.rows())
        self.assertEqual(rc, 0, so + se)
        self.assertIn("main 2 tasks, repeat 2 tasks", so)

    def test_arrays_a_names_do_not_pass_for_an_ll5d_pw(self):
        rows = [r.replace("ensll5d_rerun_", "ensarra_").replace("repeat", "rep") for r in self.rows()]
        rc, so, se = self.go(rows)
        self.assertEqual(rc, 2, so)
        self.assertIn("the name is not ensll5d_rerun_first", se)

    def test_an_unended_or_missing_task_stops(self):
        for rows in (self.rows()[:-1], [*self.rows()[:-1], "13_1|ensll5d_rerun_repeat|RUNNING"]):
            with self.subTest(rows=rows):
                rc, so, _ = self.go(rows)
                self.assertEqual(rc, 2, so)


class LoginJobName(Shell):
    BLOCK = cut(LOGIN, "SRARGS=(); JN=${J}_$TAG", "fi")

    def test_ll5d_mode_names_the_job_ensvrfy_l5r_with_the_plan_sha(self):
        script = (f"MODE=ll5d-rerun; PSHA={PSHA}; J=ensvrfy; TAG=l5r; NAME_RE='^ensvrfy_[a-z0-9_]{{1,3}}$'\n"
                  + self.BLOCK + 'echo "JN=$JN"; printf "ARG %s\\n" "${SRARGS[@]}"; [[ $JN =~ $NAME_RE ]] && echo NAME-OK\n')
        rc, so, se = self.bash(script)
        self.assertEqual(rc, 0, so + se)
        self.assertIn("JN=ensvrfy_l5r", so)
        self.assertIn("NAME-OK", so)
        self.assertEqual([l[4:] for l in so.splitlines() if l.startswith("ARG ")], ["ll5d-rerun", PSHA])

    def test_the_publish_line_names_the_mode(self):
        self.assertIn('elif [ "$MODE" = ll5d-rerun ]; then publish "SUBMITTED ll5d-rerun=$vj PW=$PW VDIR=$VDIR"', LOGIN)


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
        return [self.PW, M, "rerun", self.PW + "/verify-20261211T170000Z", "ll5d-rerun", PSHA]

    def test_the_guard_gets_exactly_the_ll5d_arguments(self):
        rc, so, se = self.run_args(*self.good())
        self.assertEqual(rc, 0, so + se)
        self.assertEqual([l[2:] for l in so.splitlines() if l.startswith("G ")],
                         ["--mode", "ll5d-rerun", "--expect-plan-sha256", PSHA])

    def test_bad_ll5d_arguments_stop(self):
        for i, bad, needle in ((5, "AB" * 32, "64 hex"), (5, "", "64 hex"), (2, "universes", "set rerun only"),
                               (0, "/pscratch/sd/j/josephrb/ensemble-arraysa-rerun-20261211T150000Z",
                                "not an ensemble-ll5d-rerun PW"),
                               (0, f"/elsewhere/{PWN}", "not an ensemble-ll5d-rerun PW"),
                               (0, self.PW + "/x", "not an ensemble-ll5d-rerun PW"),
                               (4, "ll5d", "usage")):
            with self.subTest(i=i, bad=bad):
                a = self.good()
                a[i] = bad
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn(needle, so)

    def test_other_counts_stop(self):
        for a in (self.good() + ["x"], self.good()[:5]):
            with self.subTest(n=len(a)):
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn("usage", so)

    def test_verify_form_on_an_ll5d_pw_stops(self):
        rc, so, _ = self.run_args(self.PW, M, "rerun", self.PW + "/verify-20261211T170000Z")
        self.assertEqual(rc, 2, so)
        self.assertIn("not an ensemble-arraysa-rerun PW", so)


class ConnectMode(Shell):
    BLOCK = cut(CONNECT, 'case "$MODE" in', "esac")

    def run_args(self, *args):
        script = ("set -- " + " ".join(q(a) for a in args) + "\nSL=/login SF=/fetch SL_SHA=s SF_SHA=t\n"
                  'GOSHA=${1:-}; TOKEN=${2:-}; MODE=${3:-}\n' + self.BLOCK + 'echo "RCMD=$RCMD FLAG=$FLAG SCRIPT=$SCRIPT"\n')
        return self.bash(script)

    def good(self):
        return ["e" * 64, "ACK-COV2D-X", "ll5d-rerun", M, PWN, PSHA]

    def test_the_remote_command_is_exact(self):
        rc, so, _ = self.run_args(*self.good(), "--check-only")
        self.assertEqual(rc, 0, so)
        self.assertEqual(so.strip(), f"RCMD=exec timeout -k 150 1500 nice -n 19 bash -s {M} ll5d-rerun rerun {PWN} "
                                     f"{PSHA} FLAG=--check-only SCRIPT=/login")

    def test_bad_arguments_refuse(self):
        for i, bad in ((3, "F" * 40), (4, "ensemble-arraysa-universes-20261211T033148Z"),
                       (4, "ensemble-ll5d-new-20261211T150000Z"), (4, PWN + ";x"), (5, "a" * 65), (5, "")):
            with self.subTest(i=i, bad=bad):
                a = self.good()
                a[i] = bad
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn("REFUSED", so)
        for extra in (["--force"], ["--check-only", "x"]):
            rc, so, _ = self.run_args(*self.good(), *extra)
            self.assertEqual(rc, 2, so)

    def test_fetch_takes_an_ll5d_rerun_pw_and_no_other_ll5d_name(self):
        vd = "verify-20261211T170000Z"
        rc, so, _ = self.run_args("e" * 64, "ACK-COV2D-X", "fetch", PWN, vd)
        self.assertEqual(rc, 0, so)
        self.assertIn(f"bash -s fetch {PWN} {vd}", so)
        for bad in ("ensemble-ll5d-new-20261211T150000Z", "ensemble-debug-ll5d-rerun-20261211T150000Z",
                    "ensemble-ll5d-rerun-2026121T150000Z"):
            rc, so, _ = self.run_args("e" * 64, "ACK-COV2D-X", "fetch", bad, vd)
            self.assertEqual(rc, 2, bad)


class FetchName(Shell):
    def go(self, pwn):
        script = ("set -- fetch " + q(pwn) + " verify-20261211T170000Z\n" +
                  span(FETCH, '[ "$1" = fetch ] && [ "$#" -eq 3 ]', "[[ $3 =~ ^verify-") + 'echo NAME-OK\n')
        return self.bash(script)

    def test_fetch_accepts_ll5d_rerun_and_arrays_a_names_only(self):
        for pwn, ok in ((PWN, True), ("ensemble-arraysa-universes-20261211T033148Z", True),
                        ("ensemble-ll5d-new-20261211T150000Z", False), ("ensemble-debug-ll5d-rerun-20261211T150000Z", False),
                        (PWN + "/..", False)):
            with self.subTest(pwn=pwn):
                rc, so, _ = self.go(pwn)
                self.assertEqual(rc == 0, ok, so)

    def test_the_file_loop_prints_each_ll5d_file_with_its_digest_and_bytes(self):
        """The real FILE loop (plain, show, fail and the for loop, cut from fetch_verify.sh) over a planted LL5D VDIR:
        every class file is printed once with the sha256 and size of its bytes; a hard-linked one is SKIPPED."""
        import hashlib
        from test_scripts_verify import func
        vdir = self.t / PWN / "verify-20261211T170000Z"
        want = {}
        for i, rel in enumerate(["out/guard.json", "out/ll5d/ll5d-class.json",
                                 *[f"out/ll5d/{c}/{n}" for c in ("toys", "null-roles", "extras")
                                   for n in ("class-verify.json", "class-manifest.tsv", "class-repeats.tsv")]]):
            p = vdir / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            b = f"{rel} {i}\n".encode()
            p.write_bytes(b)
            want[rel] = (hashlib.sha256(b).hexdigest(), len(b), b.decode())
        os.link(vdir / "out/ll5d/extras/class-repeats.tsv", self.t / "second-link")
        import shutil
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
                if rel == "out/ll5d/extras/class-repeats.tsv":
                    self.assertIn(f"== SKIPPED {rel} (not a plain file)", so)
                    self.assertNotIn(text, so)
                else:
                    self.assertEqual(1, so.count(f"== FILE {rel} sha256={h} bytes={n}\n{text}"), so)

    def test_fetch_prints_the_ll5d_class_files(self):
        self.assertIn('"$VDIR"/out/ll5d/ll5d-class.json', FETCH)
        self.assertIn('"$VDIR"/out/ll5d/{toys,null-roles,extras}/{class-verify.json,class-manifest.tsv,class-repeats.tsv}',
                      FETCH)


if __name__ == "__main__":
    unittest.main()
