#!/usr/bin/env python3
"""Script-gate tests for the second-reader mode's shell code (verify-arrays-20261211; LR, 2026-12-11).

As test_scripts_verify.py (whose Shell harness and GNU-stat shim this file imports), each case runs the REAL text cut
from the shipped scripts under bash, with stubs:
- login_verify.sh: the argument check, and the pre-mkdir input check (plain dirs and files, one link, the manifest's
  sha256);
- sbatch_verify.sh: the argument parse that builds the guard's --mode second-reader arguments;
- connect_verify.sh: the mode block that builds the remote command.
"""
from __future__ import annotations

import hashlib
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scripts_verify import PKG, Shell, line  # noqa: E402

LOGIN = (PKG / "login_verify.sh").read_text()
SBATCH = (PKG / "sbatch_verify.sh").read_text()
CONNECT = (PKG / "connect_verify.sh").read_text()
MV = "verify-20261211T071438Z"
SHA_A, SHA_B = "a" * 64, "b" * 64
TN = "of_inputs_5d.table.npz"


def cut(text: str, first: str, last: str) -> str:
    """From the one line starting with `first` through the next line equal to `last` (inclusive)."""
    lines = text.split("\n")
    (i,) = [k for k, l in enumerate(lines) if l.startswith(first)]
    j = next(k for k in range(i, len(lines)) if lines[k] == last)
    return "\n".join(lines[i:j + 1]) + "\n"


def q(s: str) -> str:
    return "'" + s.replace("'", "'\\''") + "'"


class LoginArgs(Shell):
    BLOCK = cut(LOGIN, '{ [ "$MODE" = verify ] && [ "$#" -eq 4 ]; }', "fi")

    def run_args(self, *args):
        script = ("set -- " + " ".join(q(a) for a in args) + "\nM=$1; MODE=$2; CLS=$3; PWN=${4:-}; MV=${5:-}; "
                  "MSHA=${6:-}; TN=${7:-}; TSHA=${8:-}\n" + self.BLOCK + 'echo "ARGS OK $MODE"\n')
        return self.bash(script)

    def good(self):
        return ["f" * 40, "second-reader", "universes", "ensemble-arraysa-universes-20261211T033148Z", MV, SHA_A, TN,
                SHA_B]

    def test_the_good_second_reader_arguments_pass(self):
        rc, so, _ = self.run_args(*self.good())
        self.assertEqual((rc, so.strip()), (0, "ARGS OK second-reader"))

    def test_verify_mode_is_unchanged(self):
        rc, so, _ = self.run_args("f" * 40, "verify", "universes", "ensemble-arraysa-universes-20261211T033148Z")
        self.assertEqual((rc, so.strip()), (0, "ARGS OK verify"))

    def test_each_bad_argument_stops(self):
        for i, bad, needle in ((4, "verify-2026121T071438Z", "earlier VDIR"), (4, "deploy", "earlier VDIR"),
                               (5, "A" * 64, "64 hex"), (7, "b" * 63, "64 hex"), (6, "x.npz", "table name"),
                               (6, "../of_inputs_5d.table.npz", "table name"), (6, "a b.table.npz", "table name")):
            with self.subTest(i=i, bad=bad):
                a = self.good()
                a[i] = bad
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn(needle, so)

    def test_wrong_counts_stop_with_usage(self):
        for a in (self.good()[:7], self.good() + ["x"], self.good()[:4] + ["x"]):
            with self.subTest(n=len(a)):
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2)
                self.assertIn("STOP usage", so)


class LoginInputs(Shell):
    BLOCK = cut(LOGIN, 'if [ "$MODE" = second-reader ]; then        # before the mkdir', "fi")

    def setUp(self):
        super().setUp()
        (self.bin / "sha256sum").write_text("#!/bin/bash\nexec /usr/bin/shasum -a 256 \"$@\"\n")
        (self.bin / "sha256sum").chmod(0o755)
        self.build(self.t / "c0")

    def build(self, base):
        self.pw = base / "ensemble-arraysa-universes-20261211T033148Z"
        (self.pw / MV / "out").mkdir(parents=True)
        (self.pw / "first" / "table").mkdir(parents=True)
        self.man = self.pw / MV / "out" / "class-manifest.tsv"
        self.man.write_text("# ensemble-class-manifest/2\n")
        self.tab = self.pw / "first" / "table" / TN
        self.tab.write_bytes(b"T")
        self.msha = hashlib.sha256(self.man.read_bytes()).hexdigest()

    def go(self, msha=None, mv=MV, tn=TN):
        script = (f"MODE=second-reader; PW={q(str(self.pw))}; MV={q(mv)}; MSHA={q(msha or self.msha)}; TN={q(tn)}; "
                  f"TSHA={SHA_B}; J=ensvrfy; TAG=uni\nSRARGS=(); JN=${{J}}_$TAG\n" + self.BLOCK +
                  'echo "JN=$JN"; printf "ARG %s\\n" "${SRARGS[@]}"\n')
        return self.bash(script)

    def test_good_inputs_set_the_job_name_and_the_sbatch_arguments(self):
        rc, so, se = self.go()
        self.assertEqual(rc, 0, so + se)
        self.assertIn(f"manifest {self.man} sha256 {self.msha} (the GO's)", so)
        self.assertIn("JN=ensvrfy_sr", so)
        self.assertEqual([l[4:] for l in so.splitlines() if l.startswith("ARG ")],
                         ["second-reader", MV, self.msha, TN, SHA_B])

    def test_a_wrong_manifest_sha_stops(self):
        rc, so, _ = self.go(msha="0" * 64)
        self.assertEqual(rc, 2)
        self.assertIn("not the GO's", so)

    def test_symlinks_and_links_and_absences_stop(self):
        def symlinked_manifest():
            real = self.man.with_name("real.tsv")
            os.rename(self.man, real)
            self.man.symlink_to(real)

        def symlinked_out():
            os.rename(self.pw / MV / "out", self.pw / MV / "o2")
            (self.pw / MV / "out").symlink_to(self.pw / MV / "o2")

        def linked_table():
            os.link(self.tab, self.pw / "first" / "second-name.npz")

        def no_table():
            self.tab.unlink()

        def symlinked_first():
            os.rename(self.pw / "first", self.pw / "first2")
            (self.pw / "first").symlink_to(self.pw / "first2")

        for k, (plant, needle) in enumerate(((symlinked_manifest, "plain single-link file"), (symlinked_out, "plain directory"),
                              (linked_table, "plain single-link file"), (no_table, "plain single-link file"),
                              (symlinked_first, "plain directory")), 1):
            with self.subTest(plant=plant.__name__):
                self.build(self.t / f"c{k}")
                plant()
                rc, so, _ = self.go()
                self.assertEqual(rc, 2, so)
                self.assertIn(needle, so)

    def test_the_block_makes_no_directory(self):
        before = sorted(p.name for p in self.pw.iterdir())
        self.go(msha="0" * 64)
        self.go()
        self.assertEqual(sorted(p.name for p in self.pw.iterdir()), before)


class SbatchArgs(Shell):
    BLOCK = cut(SBATCH, "PW=$1; M=$2; CLS=$3; VDIR=$4; GMODE=${5:-verify}", "fi")
    PW = "/p/ensemble-arraysa-universes-20261211T033148Z"

    def run_args(self, *args):
        script = ("set -- " + " ".join(q(a) for a in args) + "\n" + line(SBATCH, "stop() {") +
                  self.BLOCK.replace('echo "host=$(hostname) node=$SLURMD_NODENAME', 'echo "host=x node=x') +
                  'printf "G %s\\n" "${GARGS[@]}"; echo "N=${#GARGS[@]}"\n')
        return self.bash(script)

    def good(self):
        return [self.PW, "f" * 40, "universes", self.PW + "/verify-20261211T090000Z", "second-reader", MV, SHA_A, TN,
                SHA_B]

    def test_the_guard_gets_exactly_the_second_reader_arguments(self):
        rc, so, se = self.run_args(*self.good())
        self.assertEqual(rc, 0, so + se)
        self.assertEqual([l[2:] for l in so.splitlines() if l.startswith("G ")],
                         ["--mode", "second-reader", "--manifest", f"{self.PW}/{MV}/out/class-manifest.tsv",
                          "--expect-manifest-sha256", SHA_A, "--table", f"{self.PW}/first/table/{TN}",
                          "--expect-table-sha256", SHA_B])

    def test_verify_form_passes_no_extra_arguments(self):
        rc, so, _ = self.run_args(*self.good()[:4])
        self.assertEqual((rc, so.strip().splitlines()[-1]), (0, "N=0"))

    def test_bad_second_reader_arguments_stop(self):
        for i, bad, needle in ((5, "verify-20261211T090000Z", "not another verify"), (5, "x", "not another verify"),
                               (6, "z" * 64, "64 hex"), (8, "", "64 hex"), (7, "t.npz", "table name"),
                               (4, "second", "usage")):
            with self.subTest(i=i, bad=bad):
                a = self.good()
                a[i] = bad
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn(needle, so)

    def test_other_counts_stop(self):
        for n in (3, 5, 6, 7, 8, 10):
            with self.subTest(n=n):
                a = (self.good() + ["x"])[:n]
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)


class ConnectMode(Shell):
    BLOCK = cut(CONNECT, 'case "$MODE" in', "esac")

    def run_args(self, *args):
        script = ("set -- " + " ".join(q(a) for a in args) + "\nSL=/login SF=/fetch SL_SHA=s SF_SHA=t\n"
                  'GOSHA=${1:-}; TOKEN=${2:-}; MODE=${3:-}\n' + self.BLOCK + 'echo "RCMD=$RCMD FLAG=$FLAG"\n')
        return self.bash(script)

    def good(self):
        return ["e" * 64, "ACK-COV2D-X", "second-reader", "f" * 40, "universes",
                "ensemble-arraysa-universes-20261211T033148Z", MV, SHA_A, TN, SHA_B]

    def test_the_remote_command_is_exact(self):
        rc, so, _ = self.run_args(*self.good(), "--check-only")
        self.assertEqual(rc, 0, so)
        self.assertEqual(so.strip(), "RCMD=exec timeout -k 150 1500 nice -n 19 bash -s " + "f" * 40 +
                         f" second-reader universes ensemble-arraysa-universes-20261211T033148Z {MV} {SHA_A} {TN} "
                         f"{SHA_B} FLAG=--check-only")

    def test_bad_arguments_refuse_before_any_command(self):
        for i, bad in ((3, "F" * 40), (5, "ensemble-arraysa-other-20261211T033148Z"), (6, "verify-x"),
                       (7, "a" * 65), (8, "x;rm.table.npz"), (8, "x y.table.npz"), (9, "")):
            with self.subTest(i=i, bad=bad):
                a = self.good()
                a[i] = bad
                rc, so, _ = self.run_args(*a)
                self.assertEqual(rc, 2, so)
                self.assertIn("REFUSED", so)
        rc, so, _ = self.run_args(*self.good(), "--force")
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
