#!/usr/bin/env python3
"""Tests of the measuring job with stand-ins for the generators and ROOT.   python3 -I -B test_gensize.py"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import slice_flux as sf  # noqa: E402

GEN = "code/3d-unfolding/genie"
CARD = "code/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/gencmp/receipts/d_card.sh"
STAND = {
    "git": 'case "$*" in *rev-parse*) echo "${HEAD:-abc}" ;; esac',
    "squeue": 'echo "${ME:-gensize 30:00}"',
    "gevgen": 'echo "gevgen $*" >> "$T/calls"; for ((k=1;k<=$#;k++)); do [ "${!k}" = --seed ] && { j=$((k+1)); s=${!j}; }; [ "${!k}" = -f ] && { j=$((k+1)); f=${!j}; }; done; '
              '[ -f "${f%,*}" ] || exit 7; [ "$s" != "${BADSEED:-x}" ] || exit 9; echo events > "gntp.$s.ghep.root"',
    "gntpc": '[ -f "$2" ] || exit 8; echo flat > flat.root',
    "root": 'echo flat > flat.root',
}
SETUP = 'export GENIE=$T/genie GENIE_SPLINES=$(dirname "${BASH_SOURCE[0]}")/gxspl_CH.xml.gz; [ -s "$GENIE_SPLINES" ] && mkdir "$GENIE_COMPAT" || return 1\n'
NUWRO = 'export NUWRO_HOME=$T/nh; mkdir "$GENIE_COMPAT" || return 1\n'


class Flux(unittest.TestCase):
    edges = np.array([0, 0.5, 2, 10, 30, 50, 80, 100.0])
    phi = np.array([1, 5, 3, 0.5, 0.1, 0.02, 0.01])
    flux = phi * np.diff(edges)

    def test_the_slices_share_the_flux(self):
        s = sf.shares(self.edges, self.flux)
        self.assertAlmostEqual(sum(s), 1, 14)
        self.assertEqual(np.flatnonzero(sf.contents(self.edges, self.flux, 10, 50)).tolist(), [3, 4])
        self.assertEqual(np.flatnonzero(sf.contents(self.edges, self.flux, *sf.NUWRO_FIRST)).tolist(), [1, 2])
        self.assertAlmostEqual(sf.contents(self.edges, self.flux, 10, 50).sum(), 0.5 * 20 + 0.1 * 20)

    def test_a_slice_must_end_at_a_bin_edge(self):
        with self.assertRaises(SystemExit):
            sf.contents(self.edges, self.flux, 0, 9)


class Job(unittest.TestCase):
    def go(self, **env):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(subprocess.run, ["rm", "-r", str(d)])
        for x in ("bin", GEN, os.path.dirname(CARD), "g", "genie/config", "nh/bin", "shm", "out"):
            (d / x).mkdir(parents=True)
        for n, b in {**STAND, "python3": 'mkdir "${@: -1}"; for s in 0_10 10_50 50_100 0.5_10; do echo x > "${@: -1}/slice_$s.root"; done; exit "${FLUXRC:-0}"'}.items():
            (d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (d / "bin" / n).chmod(0o755)
        (d / "nh/bin/nuwro").write_text('#!/bin/bash\n[ -f "$(sed -n "s/^beam_inputroot = //p" params.txt)" ] || exit 7; echo e > nuwro.root\n')
        (d / "nh/bin/nuwro").chmod(0o755)
        spl = d / "g/gxspl_CH.xml.gz"
        if not env.pop("NOSPLINES", None):
            spl.write_text("x")
            os.utime(spl, (1e9, 1.1e9))
        for n, t in (("setup_genie.sh", SETUP), ("setup_nuwro.sh", NUWRO), ("nuwro_to_flat_5d.C", ""), ("../../setup_salloc_env.sh", "")):
            (d / GEN / n).write_text(t)
        (d / CARD).write_text('write_card() { echo "random_seed = $1" > params.txt; echo "beam_inputroot = $3" >> params.txt; }\n')
        src, n = re.subn(r"\nSPLINES=\S+ ", f"\nSPLINES={spl} ", (HERE / "sbatch_gensize.sh").read_text().replace("\nSHM=/dev/shm\n", f"\nSHM={d}/shm\n"))
        self.assertEqual(n, 1)
        r = subprocess.run(["bash", "-s", str(d / "code"), "abc", str(d / "out")], input=src, text=True, capture_output=True, timeout=100,
                           env={**os.environ, "PATH": f"{d}/bin:{os.environ['PATH']}", "T": str(d), "SLURM_JOB_ID": "7", **env})
        return d, r

    def test_every_process_gets_a_row_and_memory_is_cleared(self):
        d, r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr + (d / "out/log/table.tsv").read_text()[:1500])
        rows = [x.split("\t") for x in (d / "out/log/table.tsv").read_text().splitlines()[1:]]
        self.assertEqual(len(rows), 240)
        self.assertEqual({(x[0], x[8]) for x in rows}, {(g, str(n * k)) for g, n in (("genie_cv", 10000), ("genie_mec", 10000), ("nuwro", 5000)) for k in (1, 2)})
        self.assertEqual((d / "g/gxspl_CH.xml.gz").stat().st_atime, 1e9)
        self.assertEqual({(x[0], x[1]) for x in rows}, {(a, b) for a in ("genie_cv", "genie_mec") for b in ("0-10", "10-50")} | {("nuwro", "0.5-10"), ("nuwro", "10-50")})
        self.assertTrue(all(float(x[5]) >= 0 and int(x[6]) > 0 and int(x[7]) > 0 for x in rows))
        self.assertTrue((d / "out/log/DONE").exists())
        self.assertEqual(list((d / "shm").iterdir()), [])
        calls = (d / "calls").read_text().splitlines()
        seeds = [re.search(r"--seed (\d+) -r (\d+)", c).groups() for c in calls]
        self.assertEqual((len(calls), len({a for a, _ in seeds})), (80, 80))
        self.assertTrue(all(a == b for a, b in seeds))
        self.assertEqual(sum("--event-generator-list Default+CCMEC" in c for c in calls), 40)
        self.assertEqual(sum(bool(re.search(r"-e 10,50 .*slice_10_50\.root,flux_numu", c)) for c in calls), 40)
        self.assertLess(len(list((d / "out/log").iterdir())), 12)
        again = subprocess.run(["bash", str(HERE / "sbatch_gensize.sh"), str(d / "code"), "abc", str(d / "out")], capture_output=True, text=True)
        self.assertEqual(again.returncode, 2)

    def test_a_failure_is_not_hidden(self):
        d, r = self.go(BADSEED="7100103")
        self.assertEqual(r.returncode, 2)
        self.assertIn("failed=2", r.stdout)                  # the generator, and the conversion without its file
        self.assertFalse((d / "out/log/DONE").exists())
        self.assertEqual(list((d / "shm").iterdir()), [])
        d, r = self.go(FLUXRC="1")
        self.assertIn("STOP the flux files", r.stdout)
        for env, why in (({"HEAD": "abd"}, "the clone is at abd"), ({"ME": "gensize 1:00:00"}, "this job is [gensize 1:00:00]")):
            d, r = self.go(**env)
            self.assertIn(f"STOP {why}", r.stdout)
            self.assertFalse((d / "out/log").exists())
        d, r = self.go(NOSPLINES="1")
        self.assertIn("STOP the cross-section table", r.stdout)
        self.assertEqual(list((d / "shm").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
