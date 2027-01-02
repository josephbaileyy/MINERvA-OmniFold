#!/usr/bin/env python3
"""Run every ACTIVE launch package's unit-test suites (the director, 2026-12-14).

WHY. #2167 merged with test_arrays_a_scripts.py red: hosted record-checks ran check_login_pins.py (the pins) but no
package's own tests, so a launcher change that broke a package test was invisible until a lane ran it by hand. This
runner makes the package tests part of record-checks (two named steps).

WHAT RUNS. For every ``ACTIVE <connect script>`` row of docs/orchestration/login-pins.txt, the package directory is the
connect script's directory, and every tracked ``test_*.py`` under it (at any depth) is a discovered suite.
EXTRA_PACKAGES adds packages that launch but are not login-pins rows. Each suite is a standalone unittest script, run
as ``python3 -B <file>`` from the repo root, alone, with a fresh private TMPDIR.

FAIL CLOSED. Exit 1 when:
- login-pins.txt has no ACTIVE row, or an ACTIVE or extra package has no test file;
- an EXCLUDED row is not a tracked test file of a covered package (stale), or lacks a reason, an owner or a date
  (YYYY-MM-DD: when the owner fixes or reviews it; rule D02);
- a discovered suite is neither run nor EXCLUDED (the reconciliation after the run);
- a suite exits non-zero, times out, prints no "Ran N tests" line, ran 0 tests, or its last status line is not OK;
- a suite's private TMPDIR grows past DISK_BUDGET_MB (the director, 2026-12-21, after #2465 filled the hosted runner's
  disk twice). The runner samples each TMPDIR every SAMPLE_S seconds and kills the suite's whole process group at
  the first sample over the budget, so one suite's disk use is reported by name before ENOSPC can spread to the
  suites running beside it.
Every run prints each EXCLUDED row with its reason, owner and date, each suite's test, skip and time counts, and one
DISK line per suite: its TMPDIR peak and what it left at exit, plus the free space on TMPDIR's filesystem before the
suite started, after it ended, and the lowest seen while it ran. What the disk lines cannot see: files a suite writes
outside its TMPDIR (only the free-space columns show those), files deleted while still open, and a spike that rises
and falls between two samples. The TMPDIRs live under the private runtime dir only when it has budget x jobs free;
otherwise under ~/.lst (the hosted runner's runtime dir is a 1.56G tmpfs). A DISK-BASE line says which, and why.

If two lanes take the same row in a test on GitHub, its mkdir is the likely cause: use GNU's there (c2-dev-20261223/tests/test_c2dev.py, STUBS).

    python3 docs/orchestration/launch_suites.py                # run all (what record-checks runs)
    python3 docs/orchestration/launch_suites.py --list         # the plan only
    python3 docs/orchestration/launch_suites.py --jobs 4       # suites in parallel (each suite stays serial)
    python3 docs/orchestration/launch_suites.py --jobs 4 --part 1/2    # one half of the suites (record-checks runs both)
    python3 docs/orchestration/launch_suites.py --self-test    # planted cases, including end-to-end planted repos
    python3 docs/orchestration/launch_suites.py --folder D --folder E   # only these folders' suites (code folders, not packages)
    python3 docs/orchestration/launch_suites.py --root D --no-extras   # judge another checkout (the planted repos)
    python3 docs/orchestration/launch_suites.py --disk-budget-mb N     # another per-suite TMPDIR budget (local use)
"""
import argparse
import hashlib
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]   # --root replaces it
PINS = "docs/orchestration/login-pins.txt"

# launch packages that are not login-pins rows (director 2026-12-14: F0 stage and order3, if they pass on Linux)
EXTRA_PACKAGES = {
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213":
        "F0 stage + gates (eav139)",
    "docs/orchestration/state/v2-20261130/eavail139/binding-order3":
        "order3 binding (eav139)",
    "docs/orchestration/state/v2-20261130/gen5d-refs-cfs-20261215":
        "gen5d validation refs CFS copy (login route)",
    # 2026-12-20, limitation-resolver: the s5e boot-files CFS copy (DIR-RULING-S5E-BOOT-TARGET-1220); the director
    # OKed this entry inside its PR
    "docs/orchestration/state/v2-20261130/s5e-boot-cfs-20261220":
        "s5e boot files CFS copy (login route)",
    # 2026-12-22, limitation-resolver: cresp135's hook line gates cresp139's submit (the director, CRESP139-GATE-1222)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/cresp-hook-20261222":
        "C_resp class hook, read-only (login route)",
    # 2026-12-22, limitation-resolver: C_model,5D at 139, a v2 input (the director ruled the build 2026-12-22)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/cmodel139-20261222":
        "C_model,5D at 139 fetch, read-only (login route)",
    # 2026-12-22, limitation-resolver: Table IV's generator rows at 139, a v2 input (the director ruled the rebuild 2026-12-22)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/gencmp139-20261222":
        "Table IV generator rebuild at 139 (login route, one debug job)",
    # 2026-12-22, limitation-resolver: the generator records' hydrogen half (the director's order 2026-12-22)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/gencmpH139-20261222":
        "NuWro, GiBUU and GENIE hydrogen at 139 (login route, one debug job)",
    # 2026-12-22, limitation-resolver: gnat's native sample, before scratch purges its events (the director's order 2026-12-22)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/gencmpN139-20261222":
        "Native NuWro on CH at 139 (login route, one debug job)",
    # 2026-12-22, limitation-resolver: the coverage test's two truths (the director's order 2026-12-22)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/tunes139-20261222":
        "The two GENIE v3 tunes' truth ratios at 139 (login route, one debug job)",
    # 2026-12-22, note-exec: two 135 MeV studies rerun at 139.57 (DIR-RULING RERUN139-A-1222)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/small139-20261222":
        "Rounding repeats and closure runs at 139.57 (login route, one CPU job)",
    # 2026-12-22, note-exec: the purity-subtracted fits of Fig. 2(a) and Sec. 3.2 at 139.57 (the director accepted the 14 fits 2026-12-22)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/purity139-20261222":
        "Purity-subtracted fits at 139.57 (login route, one CPU job)",
    # 2026-12-23, estimators: the freeze gate of C2 and C3' (the director approved its design 2026-12-23)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/freeze-gate-20261223":
        "Freeze gate of the smooth candidates (login route, one debug job)",
    # 2026-12-23, estimators: C2's development runs K1 (the director allowed the nine configurations 2026-12-23; the launch needs its own GO)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/c2-dev-20261223":
        "C2's development runs (login route, GPU nodes in CPU mode)",
    # 2026-12-23, estimators: C3's development runs K1 (the director allowed the five configurations 2026-12-23; every stage needs its own GO)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/c3p-dev-20261223":
        "C3's development runs (login route, GPU nodes in CPU mode)",
    # 2026-12-23, estimators: C4's timing fit (the director's ruling C4-INSTALL-1222: its own GO)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/c4-timing-20261223":
        "C4's timing fit (login route, one debug job)",
    # 2026-12-24, estimators: C4's development runs K1 (every stage needs its own GO)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/c4-dev-20261224":
        "C4's development runs (login route, GPU nodes in CPU mode)",
    # 2026-12-23, bias-plan: the first run of the missed-event test (declaration: missed-event-20261222/DECLARATION.md)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/missed-event-20261222/launch":
        "The missed-event test's first run at 139.57 (login route, one CPU job)",
    # 2026-12-23, bias-plan: the same test's main job and Part B, in the first run's folder
    "docs/orchestration/state/measurement-paper/5d-community-20261024/missed-event-20261222/launch-rest":
        "The missed-event test's main job and Part B at 139.57 (login route, one CPU job per call)",
    # 2026-12-22, limitation-resolver: copies pinned v2 inputs home before the key ends (the director's order 2026-12-22)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222":
        "Copy pinned files home, read-only (login route)",
    # 2026-12-23, coverage-139: the coverage test at 139.57 MeV (declaration LL5D-139)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223":
        "The coverage test at 139.57 (login route, CPU and GPU jobs)",
    # 2026-12-24, ens-build: five files that exist on one machine only, to the project folder (the director, 2026-12-24)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/truths-upload-20261227":
        "Five files to the project folder (login route, one login step)",
    # 2026-12-23, note-exec: the setup runs of the joint generator tests at 139.57 (declaration JOINT-139, bound by the director 2026-12-23)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/joint139-setup-20261223":
        "The joint tests' setup runs at 139.57 (login route, a fixed list of CPU jobs)",
    # 2026-12-23, note-exec: the same tests' power and calibration run
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/joint139-main-20261223":
        "The joint tests' power and calibration run at 139.57 (login route, a fixed list of CPU jobs)",
    # 2026-12-23, note-exec: the injected W shape at 139.57 (declaration bound by the director 2026-12-23)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/winj139-20261223":
        "The injected W shape at 139.57 (login route, one shared CPU job)",
    # 2026-12-24, limitation-resolver: added features and a changed resolution at 139.57 (rules bound by the director 2026-12-24)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/feat139-20261224":
        "Added features and a changed resolution at 139.57 (login route, one CPU job)",
    # 2026-12-30, loop-tests: two further tests for Sec. 4.4 (waits for the binding of both plans; its launcher is made after that)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/sec44-20261230":
        "Two further tests for Sec. 4.4: a wrong muon resolution, and what loses the added E_avail feature (login route, two CPU jobs)",
    # 2026-12-25, ibu-chi: a finished code copy on scratch (the director's order; plan line 54)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/deploy-cleanup-fs4-20261225":
        "The removal of T0's finished code copy (login route, list first, then delete)",
    # 2026-12-26, ibu-chi: a finished test's folder on scratch (the director's order)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/deploy-cleanup-debug-20261226":
        "The removal of a finished test's folder (login route, list first, then delete)",
    # 2026-12-26, ibu-chi: one pass over the simulation's event files (approved in kind by the director 2026-12-26, plan line 62)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/movedpass-20261226":
        "One pass over the simulation's event files, first run period (login route, one shared CPU job)",
    # 2026-12-31, limitation-resolver: the counting pass's comparison again, on the first run's file
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/movedcmp-20261231":
        "the counting pass's comparison again (login route)",
    # 2027-01-01, limitation-resolver: a small test of GiBUU on carbon and hydrogen from 0 to 100 GeV (package by analysis-package, ordered by the director)
    # 2027-01-02, limitation-resolver: 80 carbon and 80 hydrogen runs of GiBUU, 0 to 100 GeV (ordered by the director, 2 January 2027)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/gibuu-ch-production-20270102":
        "GiBUU on carbon and hydrogen, 0 to 100 GeV, the production (login route, one CPU job)",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/gibuu-ch-pilot-20270101":
        "GiBUU on carbon and hydrogen up to 100 GeV, small test (login route, one debug job)",
    # 2026-12-29, eav139: a code copy and two finished runs' folders on scratch (the director's order)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/deploy-cleanup-three-20261229":
        "The removal of three finished places (login route, list first, then delete)",
    # 2026-12-26, ibu-chi: the event files that the new 2D run needs (the director approved list, price and limit 2026-12-26)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs2d-20261226":
        "The 2D run's input files (login route, one CPU job)",
    # 2026-12-24, ibu-chi: REF-G1-139's replay on the 135 MeV inputs (declaration bound by the director; its section 2, G-IBU1)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/refg1replay-20261224":
        "The IBU comparison's replay at 135 MeV (login route, one shared CPU job)",
    # 2026-12-24, ens-build: the starting-normalization test (declaration: prior-norm-20261223/DECLARATION.md); its first test also runs nd-unfolding/prior_norm's
    "docs/orchestration/state/measurement-paper/5d-community-20261024/prior-norm-20261223/launch":
        "The starting-normalization test at 139.57 (login route, one CPU job)",
    # 2026-12-23, bias-plan: the missed-event test's results, copied home for the one final read (the director, 2026-12-23)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/missed-event-20261222/copy-home":
        "Copy of the missed-event test's results home, read-only (login route)",
    # 2026-12-23, bias-plan: folds of existing results and unfolds of fake data (CAUSE-RUN-1223, the director 2026-12-23)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/cause-run-20261223/launch":
        "CAUSE-RUN at 139.57 (login route, one CPU job)",
    # 2026-12-27, bias-plan: the larger-tree test, step 1, its dry job, and its main job A with the rule's own check
    "docs/orchestration/state/measurement-paper/5d-community-20261024/larger-trees-20261224/launch-lt-dry":
        "The larger-tree test's dry job at 139.57 (login route, one CPU job)",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/larger-trees-20261224/launch-lt-main":
        "The larger-tree test's main job A and the rule's check at 139.57 (login route, two CPU jobs)",
    # 2026-12-28, bias-plan: the missed-event test at the other eight closure truths, its dry job
    "docs/orchestration/state/measurement-paper/5d-community-20261024/missed-event-20261222/launch-2-dry":
        "The second missed-event test's dry job at 139.57 (login route, one CPU job)",
    # 2026-12-29, bias-plan: the same test's main job
    "docs/orchestration/state/measurement-paper/5d-community-20261024/missed-event-20261222/launch-2-main":
        "The second missed-event test's main job at 139.57 (login route, one CPU job)",
    # 2026-12-24, bias-plan: the larger-tree test, step 1 (declaration: larger-trees-20261224/DECLARATION.md), its sizes job
    "docs/orchestration/state/measurement-paper/5d-community-20261024/larger-trees-20261224/launch-lt-sizes":
        "The larger-tree test's sizes job at 139.57 (login route, one CPU job)",
    # 2026-12-26, bias-plan: the measuring stick's first round (declaration: larger-trees-20261224/DECLARATION-stick.md)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/larger-trees-20261224/launch-stick":
        "The measuring stick's first round, binned fits at 135 (login route, one CPU job)",
    # 2026-12-26, loop-tests: a checked copy of the old cluster file, derived from ens-build's inputs-copy-20261227 (the director, 26 December 2026)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/loop-tests-20261224/cluster-copy-20261226":
        "Copy of the old cluster file to the project space (login route, one xfer job)",
    # 2026-12-25, loop-tests: first cheap tests of changes to the unfolding loop (loop-tests-20261224/DECLARATION.md)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/loop-tests-20261224/launch":
        "The unfolding-loop tests at 139.57 (login route, three CPU jobs)",
    # 2026-12-25, loop-tests: their products, copied home for the one read
    "docs/orchestration/state/measurement-paper/5d-community-20261024/loop-tests-20261224/copy-home":
        "Copy of the unfolding-loop tests' products home, read-only (login route)",
    # 2026-12-25, loop-tests: the test without W in the first fit, submit and fetch
    "docs/orchestration/state/measurement-paper/5d-community-20261024/loop-tests-20261224/launch-w":
        "The unfolding loop without W in its first fit (login route, one CPU job)",
    # 2026-12-29, loop-tests: the second round's first tests, submit and fetch
    "docs/orchestration/state/measurement-paper/5d-community-20261024/larger-trees-20261224/second-round/launch-20261229":
        "The second round's first tests at 139.57 (login route, two CPU jobs)",
    # 2026-12-29, bias-plan: smooth fits in the unfolding loop, first test, submit and fetch
    "docs/orchestration/state/measurement-paper/5d-community-20261024/smooth-fits-20261229/launch":
        "The unfolding loop with smooth fits, first test (login route, one CPU job)",
    # 2026-12-30, bias-plan: the hidden-property test's one job, submit and fetch
    "docs/orchestration/state/measurement-paper/5d-community-20261024/hidden-property-20261230/launch":
        "The hidden-property test, counts by class in five simulations (login route, one CPU job)",
    # 2026-12-23, limitation-resolver: does version 2's background file hold the same events as the one here? (the director, BKG-SAME-1223)
    "docs/orchestration/state/v2-20261130/bkg-same-events-20261223":
        "One look at version 2's background file, read-only (login route)",
    # 2026-12-28, ens-build: the simulated true counts of the three run periods, for loop-tests' rule
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/period-truth-20261229":
        "The run periods' simulated true counts, read-only (login route)",
    # 2026-12-30, ens-build: are the January runs' input files still on scratch? (the director, 2026-12-30)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-look-20261230":
        "The January runs' input files: there and unchanged? Read-only (login route)",
    # 2026-12-31, ens-build: the same look at seven files, before the outage of January (the director, 2026-12-30)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pool-look-20270105":
        "The larger generator samples' pool and one control file: there and unchanged? Read-only (login route)",
    # 2026-12-31, ens-build: the muon-only central value's per-event weights, for the data package (the director, yes in kind, 31 December 2026)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/weights-home-20261231":
        "The muon-only central value's per-event weights, home, read-only (login route)",
    # 2026-12-23, limitation-resolver: range muons, q0 and E_avail's sums, data against simulation (the director, RECO-VARS-1223)
    "docs/orchestration/state/v2-20261130/range-q0-20261223":
        "Range muons, q0 and the sum behind E_avail in MINERvA's files, read-only (login route)",
    # 2026-12-24, fs4-readout: the comparison with and without W (declaration: W-ABLATION-DECLARATION.md; the director's order 2026-12-24)
    "docs/orchestration/state/measurement-scoping/pv-ladder/w-launch-20261224":
        "The comparison with and without W (login route, one job on one GPU node in CPU mode)",
    # 2026-12-31, fs4-readout: that comparison's 33 products, home (the director, 26 December 2026)
    "docs/orchestration/state/measurement-scoping/pv-ladder/w-products-20270102":
        "The products of the comparison with and without W, home, read-only (login route)",
    # 2026-12-31, fs4-readout: the 72 closure files of T1 and T0, home (the director, 31 December 2026)
    "docs/orchestration/state/measurement-scoping/pv-ladder/w-closures-20261231":
        "The closure files of T1 and T0, home, read-only (login route)",
    # 2026-12-24, fs4-readout: does the proton count tell the unfolding something new (rule bound by the director 2026-12-24)
    "docs/orchestration/state/measurement-paper/v21-design/proton-next-20261224":
        "The small proton run (login route, one debug job)",
    # 2026-12-24, ens-build: time and memory of larger GENIE and NuWro samples; its first test also runs 3d-unfolding/genie/larger_samples's
    "docs/orchestration/state/measurement-paper/5d-community-20261024/gensamples-20261224/measure":
        "Larger generator samples, measuring job (login route, one CPU job)",
    # 2026-12-29, ens-build: the main run after it, its scripts derived from the measuring job's; its first test also runs the job's own tests from a clone
    "docs/orchestration/state/measurement-paper/5d-community-20261024/gensamples-20261224/main-run":
        "Larger generator samples, main run (login route, one CPU job)",
    # 2026-12-28, note-exec: the interaction types of the simulated signal in the sixteen regions (asked for by the director, 28 December 2026)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/interaction-types-20261228":
        "Interaction types of the simulated signal in the sixteen regions (login route, one small job)",
    # 2026-12-24, ens-build: a second copy of version 2's input files, before its release (the director, 24 December 2026)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-copy-20261227":
        "Copy of version 2's input files to the project space (login route, one xfer job)",
    # 2026-12-27, note-exec: version 2's per-event weights packed for the release (plan approved by the director, 26 December 2026)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/weights-pack-20261227":
        "Version 2's per-event weights, packed for the release (login route, one CPU job)",
    # 2026-12-28, note-exec: the same with negative weights kept in two variations; the first job stopped at them (the director, 28 December 2026)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/weights-pack-20261228":
        "Version 2's per-event weights, packed for the release, second version (login route, one CPU job)",
    # 2026-12-28, note-exec: the weights upload's files at NERSC, and its state brought home (asked for by ops and the director for the release)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/weights-place-20261228":
        "Files of the weights upload, placed at NERSC (login route, no job)",
    # 2026-12-29, note-exec: deletes what the first try of packing the weights left (asked for by the director, 29 December 2026)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/weights-delete-20261229":
        "The first try's packed weights, deleted (login route, no job)",
    # 2026-12-28, note-exec: the users' programs on the real packed files, before the release (plan approved by the director, 26 December 2026)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/weights-check-20261228":
        "Check of the packed per-event weights as a user would use them (login route, one CPU job)",
    # 2027-01-02, limitation-resolver: the packed weights with the corrected GiBUU starting shape, for the release (yes in kind by the director, 2 January 2027)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/weights-gibuu-20270103":
        "GiBUU's column of the packed per-event weights, made again (login route, one CPU job)",
    # 2026-12-26, ens-build: permanent copies of version 2's files, derived from the package above (the director, 26 December 2026)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/permanent-copy-20261226":
        "Permanent copies of version 2's files (login route, one xfer job each)",
    # 2026-12-26, ens-build: the run in pT and p-parallel, first step (decided by Joseph, 26 December 2026)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226":
        "The run in pT and p-parallel (login route, one CPU job and five array jobs)",
    # 2026-12-30, ibu-chi: the uncertainty of the binned IBU in pT and p-parallel (plan bound by the director, 30 December 2026; trial approved in kind, plan line 115)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ibu2d-20261230":
        "Uncertainty of the binned IBU in pT and p-parallel (login route, two CPU jobs)",
    # 2026-12-28, ens-build: the data and the simulation varied separately in five variables (page bound by the director, 28 December 2026)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/split":
        "Data, simulation and shift varied separately in five variables (login route, one array job)",
    # 2026-12-30, ens-build: the coverage test in pT and p-parallel alone (declaration by tier3-design, draft 7; planned by the director for 16 January to 2 February 2027)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/cover":
        "The coverage test in pT and p-parallel (login route, three CPU jobs)",
    # 2027-01-01, ens-build: GiBUU's starting shape once with the old and once with the corrected ratio file (ordered by the director, 1 January 2027)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/gibuu":
        "GiBUU's starting shape, old and corrected ratio (login route, one CPU job)",
    # 2026-12-26, ens-build: the missed events' true weights for all weight-only variations (the director, 26 December 2026); its first test also runs miss_map.py's
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/missed-weights-20261226/match":
        "The match of the missed events with their true weights (login route, one CPU job)",
    # 2026-12-26, ens-build: version 2's weight-only variations and starting shapes again, with those weights (the director, 26 December 2026)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/missed-weights-20261226/runs":
        "180 unfoldings with the missed events' own weights (login route, two CPU jobs)",
    # 2026-12-27, coverage-139: the coverage test's weight-only variations again, with those weights (the director, 26 December 2026); it also runs nd-unfolding/tests/test_own139.py
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-own-20261227":
        "350 unfoldings of the coverage test with the missed events' own weights (login route, two CPU jobs)",
    # 2026-12-27, coverage-139: 1,950 more statistical replicas per tune for the joint test of the 205 muon bins (the director, 26 December 2026); it also runs nd-unfolding/tests/test_stat139.py
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-stat-20261227":
        "3,908 statistical replicas for the joint test of the 205 muon bins at 139.57 MeV (login route, two CPU jobs)",
    # 2026-12-28, coverage-139: small runs that explain the coverage test (the director, 28 December 2026); it also runs nd-unfolding/tests/test_why139.py
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-why-20261228":
        "up to 810 unfoldings that explain the coverage test at 139.57 MeV, each with one change (login route, one CPU job per step)",
    # 2026-12-25, eav139: four of the five physics truths at 139.57 (rules FIVE-SHAPES.md, bound by the director 2026-12-25)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/shapes139-20261225":
        "The physics truths at 139.57 (login route, one CPU job)",
    # 2026-12-26, note-exec: 100 resamplings for the second part of the nominal closure criterion at 139.57 (rules SECOND-PART.md)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/boot139-20261226":
        "The resamplings of one nominal pseudo-experiment at 139.57 (login route, one CPU job)",
    # 2026-12-29, loop-tests: parts of the resampling for two nominal pseudo-experiments, made from boot139's scripts
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/parts139-20261229":
        "Resamplings of parts of two nominal pseudo-experiments at 139.57 (login route, one CPU job)",
    # 2026-12-30, tier3-design: pions and protons, step 1 (rule bound by the director 2026-12-30)
    "docs/orchestration/state/measurement-paper/v21-design/pions-20270119":
        "Pions and protons, step 1 (login route, one debug job)",
    # 2026-12-25, launch-kit: Tier 3's test with true weights at 139.57 (rules bound by the director 2026-12-25); its first test also runs nd-unfolding/tier3/test_t3p139.py
    "docs/orchestration/state/measurement-paper/5d-community-20261024/true-weights-139-20261225/launch":
        "The test with true weights at 139.57 (login route, three CPU jobs)",
    # 2026-12-26, limitation-resolver: extra columns for neutrons and the ECAL (the director, 2026-12-26)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/c6a-20261226":
        "Extra columns for neutrons and the ECAL (login route, one CPU job)",
    # 2026-12-26, limitation-resolver: GENIE's two pion variations at 139.57 MeV (price approved by the director)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/pion-fsi139-20261226/launch":
        "The two pion variations of GENIE (login route, one CPU job)",
    # 2026-12-27, ens-build: version 2's new covariance from the missed events' own weights (RULES.md, bound by the director 2026-12-26)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/missed-weights-20261226/covariance":
        "Version 2's new covariance (on omni-fleet, no login)",
    # 2026-12-27, eav139: version 2 with the factor 1.67 on the measured available energy (plan bound by the director 2026-12-27)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/factor167-20261227":
        "The factor 1.67 on the measured available energy (login route, one CPU job)",
    "docs/orchestration/state/iterations-20261224/energy-constants-launch":
        "Science's energy-constants job (login route, one CPU job)",
    # 2026-12-31, limitation-resolver: which scintillator planes the simulation has (science's job)
    "docs/orchestration/state/iterations-20261224/simulated-planes-launch":
        "Science's planes job (login route, one CPU job)",
    "docs/orchestration/state/iterations-20261224/energy-constants-2-launch":
        "Science's second reading of the event files' energy fields (login route, one CPU job)",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/new-event-files-20270101/read-test-launch":
        "Reading test on MINERvA's new event files (login route, one shared CPU job)",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/new-event-files-20270101/step-a-launch":
        "Tables from MINERvA's old and new event files (login route, one CPU job)",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/new-event-files-20270101/step-a-heads-launch":
        "Headers of the old event files, before step A's third job (login route, read-only, no job)",
}

# test file -> (why it cannot pass on a hosted ubuntu runner, owner, YYYY-MM-DD the owner fixes or reviews it).
# Printed on every run; never silently skipped. Re-measured on omni-fleet (Linux) after #2170 merged (main 41db1e34),
# 2026-12-14T10:3xZ: stage0fetch went green and left; a suite that goes green leaves this table in the same PR.
# 2026-12-15 (main 026685c4): period-stage test_stage_periods.py left: 29 tests OK on Linux, its 9 Driver tests skip
# off macOS by design (#2180, TEST-FIX-20261214.txt: the already-run one-shot macOS connect is not ported).
# 2026-12-15 (#2201): ll5d test_ll5d_scripts.py left: 52 tests OK on Linux, 0 skips (the TERM test accepts the
# SIGPIPE stop on Linux only, KI 127 test side; the login script is unchanged).
_E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
EXCLUDED = {
    "docs/orchestration/state/v2-20261130/eavail139/binding-order3/test_connect_order3.py": (
        "its two connects are retired (the director, STOP-FILE-1223, 2026-12-23), so every case is skipped; "
        "test_retired.py beside it checks that they refuse", "limitation-resolver", "2027-01-31"),
    "docs/orchestration/state/measurement-paper/v21-design/proton-mult-g0-20261220/test_g0_produce.py": (
        "needs uproot and awkward, which this runner does not install: it writes its AnaTuple fixtures with uproot "
        "and fails at import ('No module named awkward', record-checks run 50871253252 at cb0e697a). Its receipts "
        "run on omni-fleet: 75 tests OK at cf540e39 and 96 of 96 mutants killed (tests-out.txt, "
        "mutants-produce-out.txt)", "tier3-design", "2027-01-31"),
    "docs/orchestration/state/measurement-paper/v21-design/proton-next-20261224/tests/test_pn_read.py": (
        "needs uproot and awkward, which this runner does not install: it writes small ROOT files with uproot. It runs on omni-fleet "
        "(22 tests OK, 2026-12-24), as do 38 planted faults, all caught (mutants.txt)", "fs4-readout", "2027-01-31"),
    _E + "c6a-20261226/test/test_c6a_columns.py": (
        "needs uproot, awkward and numpy 2, which this runner does not install: it writes small ROOT files. It runs on omni-fleet "
        "(17 tests OK, 2026-12-29)", "limitation-resolver", "2027-01-31"),
    _E + "c6a-20261226/test/test_job.py": (
        "needs uproot, awkward and numpy 2, which this runner does not install: it writes small ROOT files. It runs on omni-fleet "
        "(21 tests OK, 2026-12-31)", "limitation-resolver", "2027-01-31"),
    _E + "c6a-20261226/test/test_launch.py": (
        "needs uproot, awkward and numpy 2, which this runner does not install: it writes small ROOT files. It runs on omni-fleet "
        "(6 tests OK, 2026-12-31)", "limitation-resolver", "2027-01-31"),
    "docs/orchestration/state/measurement-paper/v21-design/pions-20270119/test_pp_read.py": (
        "needs uproot and awkward, which this runner does not install: it writes small ROOT files with uproot. It runs on omni-fleet "
        "(22 tests OK, 2026-12-30), as do 65 planted faults, all caught (NOTES.md beside it)", "tier3-design", "2027-01-31"),
    "docs/orchestration/state/measurement-paper/v21-design/pions-20270119/test_pp_fit.py": (
        "needs LightGBM, which this runner does not install for the packages. It runs on omni-fleet (22 tests OK, 2026-12-30), as do "
        "97 planted faults (NOTES.md beside it)", "tier3-design", "2027-01-31"),
}

# Rough seconds of the slow suites on a hosted runner (medians of 30 logs, 22 to 24 December 2026), only to make the
# parts of --part about equally long. A wrong, missing or outdated row costs time and never a test: partition() places
# every suite, listed or not.
_D = "docs/orchestration/state/measurement-paper/5d-community-20261024/"
SLOW = {
    _E + "c4-dev-20261224/tests/test_c4dev.py": 550,      # comes with #2861: 534 s in its hosted run 51487314112
    _E + "arrays-a-20261210/tests/test_seeds139.py": 490,
    _E + "f0-20261213/launch/tests/test_f0_launch.py": 420,
    _E + "c3p-dev-20261223/tests/test_c3pdev.py": 390,
    _E + "f0-20261213/gates/test_f0_preverdict.py": 240,
    _E + "arrays-a-20261210/tests/test_arrays_a_scripts.py": 170,
    _D + "missed-event-20261222/launch/tests/test_met_launch.py": 150,
    _E + "c2-dev-20261223/tests/test_c2dev.py": 130,
    _E + "ll5d-launch-20261209/test_verify_ll5d_class.py": 130,
    _E + "final-members-20261210/test_final_c.py": 120,
    _E + "ll5d139-own-20261227/tests/test_scripts_own139.py": 190,
    _E + "ll5d139-stat-20261227/tests/test_scripts_stat139.py": 200,
    _E + "ll5d139-why-20261228/tests/test_scripts_why139.py": 200,
    _E + "ll5d139-launch-20261223/tests/test_scripts139.py": 100,
    _E + "copyhome-20261222/tests/test_copyhome.py": 80,
    _E + "arrays-a-20261210/tests/test_setA139.py": 80,
    _E + "c4-dev-20261224/tests/test_programs.py": 80,    # comes with #2861: about 75 s on omni-fleet
    _D + "true-weights-139-20261225/launch/tests/test_truew139.py": 200,
    _D + "cause-run-20261223/launch/tests/test_cause_launch.py": 70,
    _D + "missed-event-20261222/copy-home/tests/test_met_copy.py": 60,
    _E + "f0-20261213/launch/tests/test_f0_connect.py": 60,
}
SLOW_DEFAULT = 15   # the median suite outside the table takes about this long

SUITE_TIMEOUT = 900
# Per-suite TMPDIR budget in MiB (the director, 2026-12-21). #2465's CI died of ENOSPC twice: two test classes kept
# real deploys until tearDownClass and peaked at 3918M and 5717M (ibu-chi's receipt, sparse-deploy-20261220/receipts/
# ci-enospc-tmp-peaks-fa58cbc6...txt). BASIS (infra-247, docs/orchestration/state/launch-suites-disk-20261221/): every
# suite at main 1854d47f peaked at 67M or less (test_ll5d_sparse.py); #2465's two suites peak at 894M and 1239M after
# its fa58cbc6 fix. 2048M is 1.65x the largest legitimate peak and below both offenders; at --jobs 4 it bounds the
# suites' TMPDIRs to 8G together. A suite that needs more raises this number in its own PR, with its measured peak.
DISK_BUDGET_MB = 2048
SAMPLE_S = 1.0
MIB = 1 << 20
RAN = re.compile(r"^Ran (\d+) tests? in [0-9.]+s$")
STATUS = re.compile(r"^(OK|FAILED)(?: \((.*)\))?$")
DATE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$")
# unittest -v: "test_x (m.C.test_x) ... skipped 'why'". The reason is printed with repr(), so a reason holding an
# apostrophe comes double-quoted ("... skipped \"the launcher's power predicate ...\""): match both quotings.
SKIP = re.compile(r"""(?: \.\.\. |^)skipped (?:'(.*)'|"(.*)")$""")


def git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True, text=True).stdout


def active_dirs(pins_text):
    out = []
    for line in pins_text.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] == "ACTIVE":
            out.append(parts[1].rsplit("/", 1)[0])
    return out


def plan(actives, extras, tracked, excluded, kind="ACTIVE"):
    """-> (packages [(dir, label, [suites to run])], discovered [all suites], excluded rows, fails)"""
    fails, packages, discovered = [], [], []
    if not actives:
        fails.append(f"{PINS}: no ACTIVE row (refusing to pass on an empty plan)")
    seen = set()
    rows = [(d, kind) for d in actives] + [(d, f"EXTRA: {why}") for d, why in extras.items()]
    for d, label in rows:
        if d in seen:
            continue
        seen.add(d)
        tests = sorted(f for f in tracked if f.startswith(d + "/") and re.fullmatch(r"test_[^/]*\.py", f.rsplit("/", 1)[1]))
        if not tests:
            fails.append(f"{d}: {label} package has no tracked test_*.py")
        # a package folder can lie inside another one (F0's launch folder does): its files belong to the first row that
        # names them and run once. Until 24 December 2026 two of F0's files ran twice in every check.
        tests = [t for t in tests if t not in discovered]
        discovered += tests
        packages.append((d, label, [t for t in tests if t not in excluded]))
    exrows = []
    for f, row in sorted(excluded.items()):
        why, owner, date = (tuple(row) + ("", "", ""))[:3] if isinstance(row, (tuple, list)) else (row, "", "")
        if f not in discovered:
            fails.append(f"EXCLUDED {f}: not a tracked test file of a covered package (stale exclusion)")
        elif not str(why).strip() or not str(owner).strip() or not DATE.match(str(date)):
            fails.append(f"EXCLUDED {f}: needs a reason, an owner and a YYYY-MM-DD date (D02); got {row!r}")
        else:
            exrows.append((f, why, owner, date))
    return packages, discovered, exrows, fails


def partition(suites, n, slow=SLOW):
    """-> n lists, longest suites first, each suite given to the part with the least time so far; the same in every job"""
    parts, load = [[] for _ in range(n)], [0] * n
    for f in sorted(suites, key=lambda f: (-slow.get(f, SLOW_DEFAULT), f)):
        i = load.index(min(load))
        parts[i].append(f)
        load[i] += slow.get(f, SLOW_DEFAULT)
    return parts


def part_faults(suites, parts):
    """every suite is in exactly one part, and no part holds anything else"""
    placed = [f for p in parts for f in p]
    return ([f"{f}: in {placed.count(f)} parts, not in exactly one" for f in sorted(set(suites)) if placed.count(f) != 1]
            + [f"{f}: in a part but not in the plan" for f in sorted(set(placed) - set(suites))])


def digests(files):
    """one short name per file, small enough for a job output: the final job of record-checks compares these lists"""
    return " ".join(hashlib.sha256(f.encode()).hexdigest()[:16] for f in sorted(files))


def reconcile(discovered, ran, excluded):
    """every discovered suite is run or EXCLUDED, never neither"""
    return [f"{f}: discovered but neither run nor EXCLUDED" for f in discovered if f not in ran and f not in excluded]


def parse(output, rc):
    """-> (tests, skipped, ok, why)"""
    lines = [l.rstrip() for l in output.splitlines()]
    ran = [int(m.group(1)) for l in lines if (m := RAN.match(l))]
    st = [m for l in lines if (m := STATUS.match(l))]
    if not ran:
        return 0, 0, False, "no 'Ran N tests' line"
    if not st:
        return ran[-1], 0, False, "no OK/FAILED status line"
    n, s = ran[-1], st[-1]
    skipped = 0
    for kv in (s.group(2) or "").split(","):
        k, _, v = kv.strip().partition("=")
        if k == "skipped" and v.isdigit():
            skipped = int(v)
    if rc != 0:
        return n, skipped, False, f"exit {rc}"
    if s.group(1) != "OK":
        return n, skipped, False, s.group(0)
    if n == 0:
        return n, skipped, False, "ran 0 tests"
    return n, skipped, True, ""


def skip_reasons(output):
    """-> [(count, reason)] from unittest -v's per-test "... skipped 'why'" lines, most frequent first."""
    seen = {}
    for line in output.splitlines():
        m = SKIP.search(line.rstrip())
        if m:
            why = m.group(1) if m.group(1) is not None else m.group(2)
            seen[why] = seen.get(why, 0) + 1
    return sorted(((c, r) for r, c in seen.items()), key=lambda x: (-x[0], x[1]))


def skip_mismatch(output, skipped):
    """'' when the per-test skip reasons add up to the summary's skipped=N, else why not (a reason line the pattern
    missed would otherwise hide a skip's cause: DIR-RULING-POWER-SKIP-20261214)."""
    got = sum(c for c, _ in skip_reasons(output))
    return "" if got == skipped else f"skip reasons parsed {got} != summary skipped={skipped}"


def disk_base(need=0, run=None, home=None):
    """-> (base dir for the suites' private TMPDIRs, why the runtime dir was passed over or '').
    The private runtime dir (XDG_RUNTIME_DIR, else /run/user/UID) when it is ours, mode 0700, and has `need` bytes free;
    else ~/.lst. On the hosted runner the runtime dir is a tmpfs with 1.56G free (record-checks run 50753608542, #2475),
    smaller than budget x jobs, so there the suites' TMPDIRs go to ~/.lst on the runner's disk."""
    run = run or os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    try:
        st = os.stat(run)
        if st.st_uid != os.getuid() or st.st_mode & 0o077:
            why = f"{run} is not private (owner or mode)"
        elif free_bytes(run) < need:
            why = f"{run} has {gib(free_bytes(run))} free, under the {gib(need)} that budget x jobs needs"
        else:
            return run, ""
    except OSError:
        why = f"{run} does not exist"
    base = Path(home or Path.home()) / ".lst"
    base.mkdir(mode=0o700, exist_ok=True)
    os.chmod(base, 0o700)
    return str(base), why


def private_base():
    return disk_base()[0]


def tree_bytes(path):
    """bytes allocated under path (st_blocks, like du), each inode once, symlinks not followed; entries that vanish or
    cannot be read while the suite runs are skipped"""
    total, seen, stack = 0, set(), [str(path)]
    while stack:
        d = stack.pop()
        try:
            it = os.scandir(d)
        except OSError:
            continue
        with it:
            for e in it:
                try:
                    st = e.stat(follow_symlinks=False)
                except OSError:
                    continue
                if (st.st_dev, st.st_ino) in seen:
                    continue
                seen.add((st.st_dev, st.st_ino))
                total += st.st_blocks * 512
                if e.is_dir(follow_symlinks=False):
                    stack.append(e.path)
    return total


def free_bytes(path):
    st = os.statvfs(path)
    return st.f_bavail * st.f_frsize


def kill_group(p):
    """SIGKILL the suite's whole process group (process_group=0 at start), so a deploy a test started dies too.
    Not start_new_session: test_ensemble_copy_launch.py's failed-archive test fails in a new session (omni-fleet,
    2026-12-21), and passes in a new process group."""
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def run_suite(f, base, budget_mb=DISK_BUDGET_MB, sample_s=SAMPLE_S, timeout=SUITE_TIMEOUT):
    """-> (f, tests, skipped, ok, why, seconds, output, disk {peak, left, free_before, free_after, free_min} in bytes)"""
    tmp = tempfile.mkdtemp(prefix="s", dir=base)
    os.chmod(tmp, 0o700)
    env = dict(os.environ, TMPDIR=tmp, PYTHONDONTWRITEBYTECODE="1")
    free0 = free_bytes(tmp)
    peak, used, free_min, stop = 0, 0, free0, None
    t0 = time.monotonic()
    # the output goes to a file beside TMPDIR (not in it, so it is not counted), which the sampling loop never blocks on
    with tempfile.TemporaryFile(mode="w+", dir=base) as log:
        p = subprocess.Popen([sys.executable, "-B", f, "-v"], cwd=REPO, env=env, stdin=subprocess.DEVNULL,
                             stdout=log, stderr=subprocess.STDOUT, text=True, process_group=0)
        while True:
            rc = p.poll()
            used = tree_bytes(tmp)
            peak = max(peak, used)
            free_min = min(free_min, free_bytes(tmp))
            if rc is not None:
                break
            if used > budget_mb * MIB:
                stop = "budget"
            elif time.monotonic() - t0 > timeout:
                stop = "timeout"
            if stop:
                kill_group(p)
                p.wait()
                break
            time.sleep(sample_s)
        rc = p.returncode
        log.seek(0)
        out = log.read()
    dt = time.monotonic() - t0
    disk = {"peak": peak, "left": used, "free_before": free0, "free_after": free_bytes(tmp), "free_min": free_min}
    subprocess.run(["rm", "-rf", "--", tmp], check=False)
    if peak > budget_mb * MIB:
        why = (f"TMPDIR peak {peak // MIB}M over the {budget_mb}M disk budget"
               + (" (suite killed at that sample)" if stop == "budget" else "") + " (DISK_BUDGET_MB)")
        return f, 0, 0, False, why, dt, out, disk
    if stop == "timeout":
        return f, 0, 0, False, f"timeout after {timeout}s", dt, out, disk
    n, sk, ok, why = parse(out, rc)
    return (f, n, sk, ok, why, dt, out, disk)


def gib(b):
    return f"{b / (1 << 30):.2f}G"


def disk_line(f, d):
    return (f"DISK peak {d['peak'] // MIB:5d}M left {d['left'] // MIB:5d}M  free {gib(d['free_before'])} before "
            f"{gib(d['free_after'])} after {gib(d['free_min'])} lowest  {f}")


def _plant(d, tests):
    """a git repo with one ACTIVE login-pins row and test files {name: body of one test method}"""
    root = Path(d)
    (root / "docs/orchestration").mkdir(parents=True)
    (root / PINS).write_text("ACTIVE pkg/connect.sh\n")
    (root / "pkg").mkdir()
    (root / "pkg/connect.sh").write_text("#!/bin/bash\n")
    (root / "code").mkdir()      # for a test file named ../code/x: a folder that is no package
    for name, body in tests.items():
        (root / "pkg" / name).write_text("import unittest\n\n\nclass T(unittest.TestCase):\n    def test_it(self):\n"
                                         f"        {body}\n\n\nunittest.main()\n")
    subprocess.run(["git", "-C", d, "init", "-q"], check=True)
    subprocess.run(["git", "-C", d, "add", "-A"], check=True)


def _run_planted(tests, *extra, then=None, env=None):
    """run this file on a planted checkout; then(root) runs before the checkout is removed and its value is returned
    beside the completed process; env entries are added to the child's environment"""
    with tempfile.TemporaryDirectory(prefix="lsp", dir=private_base()) as d:
        _plant(d, tests)
        r = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--root", d, "--no-extras", *extra],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL, env=dict(os.environ, **(env or {})))
        return (r, then(Path(d))) if then else r


# planted test bodies (one line each): write N MiB of real (not sparse) bytes into the suite's TMPDIR
def _fill(mib):
    return (f"import os, tempfile; fh = open(os.path.join(tempfile.gettempdir(), 'fill'), 'wb'); "
            f"[fh.write(b'x' * {MIB}) for _ in range({mib})]; fh.flush(); os.fsync(fh.fileno()); fh.close()")


def _gone(pid, wait_s=5.0):
    """True once pid no longer exists (a killed grandchild is reparented and reaped by init)"""
    end = time.monotonic() + wait_s
    while time.monotonic() < end:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        except PermissionError:
            return False
        time.sleep(0.1)
    return False


def self_test():
    bad = []

    count = [0]

    def expect(name, cond):
        count[0] += 1
        if not cond:
            bad.append(name)

    A, B = "p/a", "p/b"
    tr = {"p/a/test_x.py", "p/a/sub/test_y.py", "p/a/helper.py", "p/b/test_z.py", "p/a/mutants_x.py"}
    row = ("macOS only", "owner-lane", "2026-12-21")
    pk, disc, ex, f = plan([A], {B: "b"}, tr, {})
    expect("plan-clean", not f and [t for _, _, ts in pk for t in ts] == ["p/a/sub/test_y.py", "p/a/test_x.py", "p/b/test_z.py"])
    pk, disc, ex, f = plan(["p/a/sub"], {A: "a"}, tr, {})
    expect("plan-folder-inside-another-runs-once", not f and disc == ["p/a/sub/test_y.py", "p/a/test_x.py"]
           and [t for _, _, ts in pk for t in ts] == disc)
    expect("plan-empty-actives", plan([], {}, tr, {})[3])
    expect("plan-active-without-tests", plan(["p/c"], {}, tr, {})[3])
    expect("plan-extra-without-tests", plan([A], {"p/c": "c"}, tr, {})[3])
    expect("plan-stale-exclusion-untracked", plan([A], {}, tr, {"p/a/test_gone.py": row})[3])
    expect("plan-stale-exclusion-uncovered", plan([A], {}, tr, {"p/b/test_z.py": row})[3])
    expect("plan-exclusion-without-reason", plan([A], {}, tr, {"p/a/test_x.py": (" ", "o", "2026-12-21")})[3])
    expect("plan-exclusion-without-owner", plan([A], {}, tr, {"p/a/test_x.py": ("r", " ", "2026-12-21")})[3])
    expect("plan-exclusion-without-date", plan([A], {}, tr, {"p/a/test_x.py": ("r", "o", "")})[3])
    expect("plan-exclusion-bad-date", plan([A], {}, tr, {"p/a/test_x.py": ("r", "o", "next week")})[3])
    expect("plan-exclusion-bare-string", plan([A], {}, tr, {"p/a/test_x.py": "macOS only"})[3])
    pk, disc, ex, f = plan([A], {}, tr, {"p/a/test_x.py": row})
    expect("plan-exclusion-ok", not f and ex == [("p/a/test_x.py",) + row]
           and "p/a/test_x.py" not in [t for _, _, ts in pk for t in ts] and "p/a/test_x.py" in disc)
    expect("reconcile-clean", reconcile(["a", "b", "c"], {"a", "b"}, {"c": row}) == [])
    expect("reconcile-unlisted-suite-not-run", reconcile(["a", "b", "new"], {"a", "b"}, {}) != [])
    expect("pins-parse", active_dirs("# c\nACTIVE d/e/connect.sh\nFROZEN x y\nACTIVE  \n") == ["d/e"])
    # --part: every suite in exactly one part, whatever the table says; a fault in the split fails
    many = [f"p/test_{i}.py" for i in range(23)]
    for n in (1, 2, 3):
        ps = partition(many, n, {many[3]: 500, many[9]: 400, "p/test_gone.py": 900})
        expect(f"part-{n}-places-every-suite-once", not part_faults(many, ps) and sorted(sum(ps, [])) == sorted(many)
               and all(ps) and partition(many[::-1], n, {many[3]: 500, many[9]: 400}) == ps)
    ps = partition(many, 2, {many[3]: 500, many[9]: 400})
    expect("part-slowest-two-in-different-parts-and-first", {ps[0][0], ps[1][0]} == {many[3], many[9]})
    expect("part-suite-in-neither-part-found", part_faults(many, [ps[0], ps[1][1:]]) == [f"{ps[1][0]}: in 0 parts, not in exactly one"])
    expect("part-suite-in-both-parts-found", part_faults(many, [ps[0] + ps[1][:1], ps[1]]) == [f"{ps[1][0]}: in 2 parts, not in exactly one"])
    expect("part-stranger-found", part_faults(many, [ps[0] + ["p/test_new.py"], ps[1]]) == ["p/test_new.py: in a part but not in the plan"])
    expect("slow-table-has-no-odd-value", all(isinstance(v, int) and 0 < v < SUITE_TIMEOUT for v in SLOW.values()))
    ok = "....\n----------------------------------------------------------------------\nRan 4 tests in 0.1s\n\nOK\n"
    expect("parse-ok", parse(ok, 0) == (4, 0, True, ""))
    expect("parse-skips", parse(ok.replace("\nOK\n", "\nOK (skipped=2)\n"), 0) == (4, 2, True, ""))
    expect("parse-failed", not parse(ok.replace("\nOK\n", "\nFAILED (failures=1, skipped=1)\n"), 1)[2])
    expect("parse-rc-nonzero-but-ok-line", not parse(ok, 1)[2])
    expect("parse-no-ran", not parse("OK\n", 0)[2])
    expect("parse-no-status", not parse("Ran 3 tests in 0.1s\n", 0)[2])
    expect("parse-zero", not parse(ok.replace("Ran 4", "Ran 0"), 0)[2])
    expect("parse-last-wins", not parse(ok + "Ran 2 tests in 0.1s\n\nFAILED (errors=1)\n", 0)[2])
    # end to end: a planted checkout run by this file as a subprocess, the way record-checks runs it
    r = _run_planted({"test_green.py": "self.assertTrue(True)", "test_red.py": "self.assertTrue(False)"})
    expect("e2e-red-suite-turns-the-run-red", r.returncode == 1 and "FAIL pkg/test_red.py" in r.stdout
           and re.search(r"(?m)^LAUNCH-SUITES :: FAIL :: ", r.stdout)
           and re.search(r"(?m)^OK +1 tests +0 skipped .* pkg/test_green\.py$", r.stdout))
    r = _run_planted({"test_green.py": "self.assertTrue(True)"})
    expect("e2e-green-package-passes", r.returncode == 0 and re.search(r"(?m)^LAUNCH-SUITES :: OK :: ", r.stdout))
    # --folder: that folder's suites and no package's; a red one, or a folder with no tests, turns the run red
    r = _run_planted({"test_red.py": "self.assertTrue(False)", "../code/test_code.py": "self.assertTrue(True)"}, "--folder", "code/")
    expect("e2e-folder-runs-only-that-folder", r.returncode == 0 and "test_red.py" not in r.stdout
           and re.search(r"(?m)^OK +1 tests +0 skipped .* code/test_code\.py$", r.stdout))
    r = _run_planted({"test_green.py": "self.assertTrue(True)", "../code/test_code.py": "self.assertTrue(False)"}, "--folder", "code")
    expect("e2e-folder-red-suite-turns-the-run-red", r.returncode == 1 and "FAIL code/test_code.py" in r.stdout)
    r = _run_planted({"test_green.py": "self.assertTrue(True)"}, "--folder", "pkg", "--folder", "gone")
    expect("e2e-folder-without-tests-turns-the-run-red", r.returncode == 1 and "FAIL gone: " in r.stdout)
    # --part end to end: the two halves run every suite once between them, and a red suite reddens its own half
    four = {f"test_{c}.py": "self.assertTrue(True)" for c in "abc"} | {"test_red.py": "self.assertTrue(False)"}
    halves, outs = [], []
    for k in "12":
        with tempfile.TemporaryDirectory(prefix="lso", dir=private_base()) as d:
            halves.append(_run_planted(four, "--part", f"{k}/2", "--outputs", f"{d}/out"))
            outs.append(dict(x.split("=", 1) for x in Path(d, "out").read_text().splitlines()))
    names = {f"pkg/{t}" for t in four}
    expect("e2e-halves-report-one-plan", outs[0]["plan"] == outs[1]["plan"] == digests(names))
    expect("e2e-halves-ran-every-suite-once", sorted((outs[0]["ran"] + " " + outs[1]["ran"]).split()) == sorted(digests(names).split())
           and [o["tests"] for o in outs] == ["2", "2"])
    red = [("pkg/test_red.py" in r.stdout.split("OTHER-PART pkg/test_red.py")[0]) for r in halves]
    expect("e2e-a-red-suite-reddens-its-own-half-only", sorted(red) == [False, True]
           and [r.returncode for r in halves] == [1 if x else 0 for x in red])
    r = _run_planted({"test_a.py": "self.assertTrue(True)"}, "--part", "2/2")
    expect("e2e-empty-part-fails", r.returncode == 1 and "FAIL part 2/2 is empty" in r.stdout)
    for bad_part in ("0/2", "3/2", "2", "1/0"):
        expect(f"e2e-part-{bad_part}-refused", _run_planted({"test_a.py": "self.assertTrue(True)"}, "--part", bad_part).returncode == 2)
    expect("e2e-part-with-folder-refused", _run_planted({"test_a.py": "self.assertTrue(True)"}, "--part", "1/2", "--folder", "pkg").returncode == 2)
    # a red suite is named while the others still run
    r = _run_planted({"test_red.py": "self.fail('planted early')", "test_slow.py": "import time; time.sleep(3)"}, "--jobs", "2", "--sample-s", "0.1")
    expect("e2e-failure-printed-at-once", r.returncode == 1
           and re.search(r"(?m)^FAILED-NOW after [01]s pkg/test_red\.py  :: exit 1$", r.stdout)
           and "planted early" in r.stdout.split("LAUNCH-SUITES")[0])
    skv = "test_a (m.T.test_a) ... skipped 'no tool'\ntest_b (m.T.test_b) ... ok\ntest_c (m.T.test_c) ... skipped 'no tool'\n"
    expect("skip-reasons-counted", skip_reasons(skv + "test_d (m.T.test_d) ... skipped 'other'\n")
           == [(2, "no tool"), (1, "other")])
    expect("skip-reason-double-quoted", skip_reasons("test_e (m.T.test_e) ... skipped \"the launcher's power\"\n")
           == [(1, "the launcher's power")])
    expect("skip-reason-docstring-line", skip_reasons("test_f (m.T.test_f)\nwhy it skips ... skipped 'doc'\n")
           == [(1, "doc")])
    expect("skip-count-matches", skip_mismatch(skv, 2) == "")
    expect("skip-count-mismatch-reported", skip_mismatch(skv, 3) != "")
    r = _run_planted({"test_skip.py": "self.skipTest('planted reason')"})
    expect("e2e-skip-reason-printed", r.returncode == 0
           and re.search(r"(?m)^OK +1 tests +1 skipped .* pkg/test_skip\.py$", r.stdout)
           and re.search(r"(?m)^ +skip 1x: planted reason$", r.stdout))
    r = _run_planted({"test_skip.py": "self.skipTest(\"the planter's reason\")"})
    expect("e2e-apostrophe-skip-reason-printed", r.returncode == 0
           and re.search(r"(?m)^ +skip 1x: the planter's reason$", r.stdout))
    r = _run_planted({"test_skip.py": "import sys; sys.stderr.write(\"test_z (m.T.test_z) ... skipped 'echo'\\n\"); "
                                      "self.skipTest('real')"})
    expect("e2e-skip-count-mismatch-turns-the-run-red", r.returncode == 1
           and "skip reasons parsed 2 != summary skipped=1" in r.stdout)
    # --- disk: TMPDIR peak, the budget, and the kill (the director, 2026-12-21, after #2465's CI ENOSPC) ---
    with tempfile.TemporaryDirectory(prefix="lst", dir=private_base()) as d:
        dd = Path(d)
        (dd / "sub").mkdir()
        (dd / "sub2").mkdir()
        (dd / "sub/a").write_bytes(b"x" * (2 * MIB))
        os.link(dd / "sub/a", dd / "sub2/hard")   # both names below the top level: counting needs the descent
        big = Path(d + "-outside")
        big.write_bytes(b"y" * (3 * MIB))
        try:
            os.symlink(big, dd / "link")
            n = tree_bytes(dd)
            expect("tree-bytes-counts-a-file-once-not-a-symlink-target", 2 * MIB <= n < 2 * MIB + 256 * 1024)
        finally:
            big.unlink()
    # the TMPDIR base: the runtime dir only when private and big enough for budget x jobs, else <home>/.lst
    with tempfile.TemporaryDirectory(prefix="lsb", dir=private_base()) as d:
        run, home = Path(d, "run"), Path(d, "home")
        run.mkdir(mode=0o700)
        home.mkdir()
        expect("disk-base-private-runtime-dir-with-room", disk_base(0, str(run), str(home)) == (str(run), ""))
        b, why = disk_base(1 << 60, str(run), str(home))
        expect("disk-base-small-runtime-dir-goes-to-home-lst", b == str(home / ".lst") and "free, under the" in why
               and (home / ".lst").stat().st_mode & 0o777 == 0o700)
        os.chmod(run, 0o755)
        b, why = disk_base(0, str(run), str(home))
        expect("disk-base-shared-runtime-dir-refused", b == str(home / ".lst") and "not private" in why)
        b, why = disk_base(0, str(run) + "-missing", str(home))
        expect("disk-base-missing-runtime-dir", b == str(home / ".lst") and "does not exist" in why)
    with tempfile.TemporaryDirectory(prefix="lsh", dir=private_base()) as h:
        r = _run_planted({"test_green.py": "self.assertTrue(True)"}, "--disk-budget-mb", str(1 << 30),
                         env={"HOME": h})
        expect("e2e-budget-x-jobs-picks-the-base", r.returncode == 0
               and re.search(rf"(?m)^DISK-BASE :: {re.escape(h)}/\.lst :: runtime dir passed over: ", r.stdout)
               and re.search(rf"(?m)^DISK peak .* free .*pkg/test_green\.py$", r.stdout))
    expect("tree-bytes-missing-dir-is-zero", tree_bytes(Path(private_base()) / "no-such-dir-lst") == 0)
    expect("disk-line-shape", re.fullmatch(r"DISK peak +3M left +1M  free \d+\.\d\dG before \d+\.\d\dG after "
                                           r"\d+\.\d\dG lowest  p/t\.py", disk_line("p/t.py", {
                                               "peak": 3 * MIB, "left": MIB, "free_before": 5 << 30,
                                               "free_after": 5 << 30, "free_min": 4 << 30})) is not None)
    # test_fill keeps its 3 MiB to the end (left = peak); test_drop removes its file before it ends (peak kept, left 0)
    hold = _fill(3) + "; import time; time.sleep(1.5)"
    drop = _fill(3) + "; import time, os, tempfile; time.sleep(1.5); os.remove(os.path.join(tempfile.gettempdir(), " \
                      "'fill')); time.sleep(0.5)"
    r = _run_planted({"test_fill.py": hold, "test_drop.py": drop}, "--disk-budget-mb", "64", "--sample-s", "0.1")
    mf = re.search(r"(?m)^DISK peak +(\d+)M left +(\d+)M .* lowest  pkg/test_fill\.py$", r.stdout)
    md = re.search(r"(?m)^DISK peak +(\d+)M left +(\d+)M .* lowest  pkg/test_drop\.py$", r.stdout)
    expect("e2e-disk-line-reports-the-tmpdir-peak", r.returncode == 0 and mf and int(mf.group(1)) >= 3
           and int(mf.group(2)) >= 3 and re.search(r"(?m)^LAUNCH-SUITES DISK :: max-peak +[3-9]M "
                                                   r"pkg/test_(fill|drop)\.py budget 64M ", r.stdout))
    expect("e2e-disk-peak-outlives-a-removed-file", md and int(md.group(1)) >= 3 and int(md.group(2)) == 0)
    r = _run_planted({"test_green.py": "self.assertTrue(True)"})
    expect("e2e-default-budget-printed", r.returncode == 0
           and re.search(rf"(?m)^DISK-PLAN :: budget {DISK_BUDGET_MB}M per suite x jobs 1 ", r.stdout))
    t = time.monotonic()
    r = _run_planted({"test_fill.py": _fill(4) + "; import time; time.sleep(60)", "test_green.py": "self.assertTrue(True)"},
                     "--disk-budget-mb", "1", "--sample-s", "0.1", "--jobs", "2")
    expect("e2e-over-budget-suite-killed-named-with-its-peak", r.returncode == 1 and time.monotonic() - t < 40
           and re.search(r"(?m)^FAIL +0 tests .*pkg/test_fill\.py  :: TMPDIR peak [1-9]M over the 1M disk budget "
                         r"\(suite killed at that sample\)", r.stdout)
           and re.search(r"(?m)^OK +1 tests +0 skipped .* pkg/test_green\.py$", r.stdout)
           and re.search(r"(?m)^LAUNCH-SUITES :: FAIL :: ", r.stdout))
    # the kill reaches a process the test started (a deploy), not only the suite's own python
    spawn = ("import subprocess, os, pathlib, time; c = subprocess.Popen(['sleep', '300']); "
             "pathlib.Path(os.getcwd(), 'child.pid').write_text(str(c.pid)); " + _fill(4) + "; time.sleep(60)")
    r, pid = _run_planted({"test_spawn.py": spawn}, "--disk-budget-mb", "1", "--sample-s", "0.1",
                          then=lambda root: int((root / "child.pid").read_text()) if (root / "child.pid").exists() else 0)
    expect("e2e-budget-kill-reaches-the-suites-children", r.returncode == 1 and pid > 0 and _gone(pid))
    t = time.monotonic()
    r = _run_planted({"test_slow.py": "import time; time.sleep(60)"}, "--suite-timeout", "1", "--sample-s", "0.1")
    expect("e2e-timeout-still-kills-and-fails", r.returncode == 1 and time.monotonic() - t < 40
           and re.search(r"(?m)^FAIL +0 tests .*pkg/test_slow\.py  :: timeout after 1s$", r.stdout))
    n = count[0]
    if bad:
        print(f"LAUNCH-SUITES SELF-TEST :: FAIL :: {len(bad)} of {n} :: " + ", ".join(bad))
        return 1
    print(f"LAUNCH-SUITES SELF-TEST :: OK :: {n} planted cases")
    return 0


def main():
    global REPO
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--root", help="judge this checkout instead of the one holding this file (planted repos)")
    ap.add_argument("--no-extras", action="store_true", help="EXTRA_PACKAGES and EXCLUDED off (planted repos)")
    ap.add_argument("--folder", action="append", default=[], help="run only the suites of this folder, not the packages (repeatable)")
    ap.add_argument("--part", help="K/N: run only part K of N; every suite is in exactly one part")
    ap.add_argument("--outputs", help="append plan=, ran= and tests= to this file (record-checks: $GITHUB_OUTPUT)")
    ap.add_argument("--disk-budget-mb", type=int, default=DISK_BUDGET_MB, help="per-suite TMPDIR budget, MiB")
    ap.add_argument("--sample-s", type=float, default=SAMPLE_S, help="TMPDIR sampling period, seconds")
    ap.add_argument("--suite-timeout", type=int, default=SUITE_TIMEOUT, help="per-suite timeout, seconds")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.root:
        REPO = Path(a.root).resolve()
    extras, excluded = ({}, {}) if a.no_extras else (EXTRA_PACKAGES, EXCLUDED)
    tracked = set(git("ls-files", "-z").split("\0")) - {""}
    if a.folder:      # the same rules: a folder without a tracked test_*.py fails, and every test file found there runs
        excluded = {}
        pk, discovered, ex, fails = plan([f.strip("/") for f in a.folder], {}, tracked, excluded, "FOLDER")
    else:
        pk, discovered, ex, fails = plan(active_dirs((REPO / PINS).read_text()), extras, tracked, excluded)
    suites = [t for _, _, ts in pk for t in ts]
    planned, elsewhere = list(suites), set()
    if a.part:
        m = re.fullmatch(r"([1-9]\d?)/([1-9]\d?)", a.part)
        if not m or int(m[1]) > int(m[2]) or a.folder:
            ap.error(f"--part wants K/N with 1 <= K <= N, and no --folder; got {a.part!r}")
        parts = partition(suites, int(m[2]))
        fails += part_faults(planned, parts)
        suites = parts[int(m[1]) - 1]
        elsewhere = set(planned) - set(suites)
        for f in sorted(elsewhere):
            print(f"OTHER-PART {f}")
        if not suites:
            fails.append(f"part {a.part} is empty")
    for d, label, ts in pk:
        print(f"PACKAGE {d} [{label}] suites={len(ts)}")
    for f, why, owner, date in ex:
        print(f"EXCLUDED {f} :: owner {owner} :: by {date} :: {why}")
    if a.list:
        for s in suites:
            print(f"SUITE {s}")
        print(f"PLAN :: packages={len(pk)} discovered={len(discovered)} suites={len(suites)} excluded={len(ex)} "
              f"fails={len(fails)}")
        for x in fails:
            print(f"FAIL {x}")
        return 1 if fails else 0
    jobs = max(1, a.jobs)
    base, why = disk_base(a.disk_budget_mb * jobs * MIB)
    print(f"DISK-BASE :: {base} :: " + (f"runtime dir passed over: {why}" if why else "the private runtime dir"))
    free_start = free_bytes(base)
    print(f"DISK-PLAN :: budget {a.disk_budget_mb}M per suite x jobs {jobs} = {a.disk_budget_mb * jobs}M in flight at "
          f"most; free {gib(free_start)} on TMPDIR's filesystem ({base}); sampled every {a.sample_s:g}s")
    if free_start < a.disk_budget_mb * jobs * MIB:
        print(f"WARN DISK-PLAN :: free {gib(free_start)} is below budget x jobs: suites inside their budgets can still "
              f"fill this disk together")
    t0 = time.monotonic()

    def one(f):
        r = run_suite(f, base, a.disk_budget_mb, a.sample_s, a.suite_timeout)
        if not r[3]:      # say so now: the table below comes only after the last suite
            print(f"FAILED-NOW after {time.monotonic() - t0:.0f}s {f}  :: {r[4]}\n  | "
                  + "\n  | ".join(r[6].splitlines()[-40:]), flush=True)
        return r
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        results = list(pool.map(one, suites))
    wall = time.monotonic() - t0
    fails += reconcile(discovered, {r[0] for r in results} | elsewhere, excluded)
    tests = skipped = 0
    for f, n, sk, ok, why, dt, out, disk in results:
        tests += n
        skipped += sk
        print(f"{'OK  ' if ok else 'FAIL'} {n:4d} tests {sk:3d} skipped {dt:7.1f}s  {f}" + (f"  :: {why}" if why else ""))
        print(disk_line(f, disk))
        for c, reason in skip_reasons(out):
            print(f"       skip {c}x: {reason[:200]}")
        if ok and skip_mismatch(out, sk):
            ok, why = False, skip_mismatch(out, sk)
            print(f"FAIL {n:4d} tests {sk:3d} skipped {dt:7.1f}s  {f}  :: {why}")
        if not ok:
            fails.append(f"{f}: {why}")
            print("  | " + "\n  | ".join(out.splitlines()[-40:]))
    for x in fails:
        print(f"FAIL {x}")
    if a.outputs:
        with open(a.outputs, "a") as fh:
            fh.write(f"plan={digests(planned)}\nran={digests(r[0] for r in results)}\ntests={tests}\n")
    cpu = sum(r[5] for r in results)
    if results:
        top = max(results, key=lambda r: r[7]["peak"])
        print(f"LAUNCH-SUITES DISK :: max-peak {top[7]['peak'] // MIB:5d}M {top[0]} budget {a.disk_budget_mb}M "
              f"free {gib(free_start)} start {gib(min(r[7]['free_min'] for r in results))} lowest "
              f"{gib(free_bytes(base))} end")
    verdict = "FAIL" if fails else "OK"
    print(f"LAUNCH-SUITES :: {verdict} :: packages={len(pk)} discovered={len(discovered)} suites={len(suites)} "
          f"tests={tests} skipped={skipped} excluded={len(ex)} wall={wall:.0f}s suite-seconds={cpu:.0f} jobs={a.jobs}"
          + (f" part={a.part} planned={len(planned)}" if a.part else ""))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
