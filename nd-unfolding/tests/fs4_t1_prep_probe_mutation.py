#!/usr/bin/env python3
"""Mutation check of the T1 prep-cost probe: each mutant plants one defect in a copy of the probe or its job, and the
named test must fail on it. The copy is a temporary nd-unfolding tree holding the files the tests import; the
baseline (no mutant) must pass first.

    fs4_t1_prep_probe_mutation.py [--only SUBSTRING]
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
PROBE, JOB, TESTS = "fs4_t1_prep_probe.py", "sbatch_fs4_t1_prep_probe.sh", "tests/test_fs4_t1_prep_probe.py"
EXPECTED_TESTS = 16

MUTANTS = [  # (name, file, old, new, the test that must fail)
    ("the build is not restricted to E1", PROBE, "return build(matrices, out_dir, {T1_SET: E.SETS[T1_SET]})",
     "return build(matrices, out_dir, sets)",
     "test_the_e1_only_build_equals_the_full_builds_e1_files_and_compare_says_so"),
    ("compare reads only the INDEX's own sha", PROBE, 'got = sha256_file(edges / v["file"])', 'got = v["sha256"]',
     "test_compare_flags_a_changed_role_file"),
    ("placements are not timed", PROBE, '{"place": timed(new["place"], rec, "place", place_key),',
     '{"place": new["place"],',
     "test_every_e1_role_and_feature_is_timed_once_and_the_build_and_matrices_are_timed"),
    ("a rebinding is not restored", PROBE, "        for m, k, v in saved:\n            setattr(m, k, v)\n\n\ndef compare",
     "        for m, k, v in saved[1:]:\n            setattr(m, k, v)\n\n\ndef compare", "test_the_rebindings_are_restored"),
    ("the copies run one after another", PROBE, "        procs.append((k, d, time.time(), subprocess.Popen(",
     "        [q[3].wait() for q in procs]\n        procs.append((k, d, time.time(), subprocess.Popen(",
     "test_n_copies_run_at_once_and_the_summary_holds_each"),
    ("a failed copy passes", PROBE, 'ok = all(c["rc"] == 0 and c["record"] is not None and c["record"]["rc"] == 0',
     'ok = any(c["rc"] == 0 and c["record"] is not None and c["record"]["rc"] == 0', "test_a_failed_copy_fails_the_run"),
    ("an existing root is reused", PROBE, "    if a.out.exists() or a.out.is_symlink():\n        print(f\"refusing: {a.out} exists\"",
     "    if False:\n        print(f\"refusing: {a.out} exists\"", "test_an_existing_root_and_zero_copies_refuse"),
    ("the job runs outside Slurm", JOB, '[ -n "${SLURM_JOB_ID-}" ] || fail "outside a Slurm job"', ":",
     "test_outside_slurm"),
    ("the job takes any QOS", JOB, "case \"$QOS\" in debug|debug_*) ;;", "case \"$QOS\" in *) ;;",
     "test_a_qos_other_than_debug"),
    ("the job takes debug only, not debug_*", JOB, "case \"$QOS\" in debug|debug_*) ;;", "case \"$QOS\" in debug) ;;",
     "test_debug_preempt_passes_the_qos_check"),
    ("the job takes any TimeLimit", JOB, '[ "$TL" = 00:30:00 ] || fail', ': || fail', "test_a_timelimit_other_than_0_30"),
    ("the job takes any pin", JOB, '[ "$head_sha" = "$PIN" ] || fail', ': || fail', "test_another_pin"),
    ("the job ignores a modified deploy", JOB, '[ -z "$st" ] || fail', ': || fail', "test_a_modified_tracked_file"),
    ("a failed git status reads clean", JOB, '|| st="(git status failed)"', '|| st=""', None),
    ("the job reuses an existing root", JOB, '[ ! -e "$OUT" ] && [ ! -L "$OUT" ] || fail', ': || fail',
     "test_an_existing_root"),
    ("the job takes any reference INDEX", JOB, '[ "$idx" = "$IDX_SHA256" ] || fail', ': || fail',
     "test_the_reference_index_not_at_its_sha"),
    ("the job reads an original input", JOB, "NPZ=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz",
     "NPZ=/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz",
     "test_the_job_names_only_the_staged_inputs_and_the_reruns_index_at_its_pin"),
]
EXEMPT = {  # mutant name: why no test kills it
    "a failed git status reads clean": "a failed `git status` needs a deploy whose git fails after rev-parse passes; "
                                       "the line is the T0 job's fail-closed form (#1975 B6), read by the binding read",
}


def copy_tree(dst: Path) -> None:
    """nd-unfolding's code and tests, copied; the repo's other top-level directories, read only, by symlink."""
    (dst / "tests").mkdir(parents=True, exist_ok=True)
    for pat in ("*.py", "*.sh", "tests/*.py"):
        for p in ND.glob(pat):
            shutil.copy2(p, dst / p.relative_to(ND))
    for top in ("docs", "2d-unfolding"):
        (dst.parent / top).symlink_to(ND.parent / top)


def run_tests(nd: Path, test: str | None = None) -> tuple[int, str]:
    cmd = [sys.executable, "-B", "-W", "ignore", "-m", "unittest", "-q"]
    cmd += ["-k", test] if test else []
    r = subprocess.run(cmd + ["test_fs4_t1_prep_probe"], cwd=nd / "tests", capture_output=True, text=True,
                       stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    a = ap.parse_args(argv)
    todo = [m for m in MUTANTS if a.only is None or a.only in m[0]]
    if not todo:
        print(f"MUTATION CHECK :: FAIL (no mutation matches {a.only!r})")
        return 1
    with tempfile.TemporaryDirectory() as t:
        nd = Path(t) / "nd-unfolding"
        nd.mkdir()
        copy_tree(nd)
        rc, out = run_tests(nd)
        ran = [l for l in out.splitlines() if l.startswith("Ran ")]
        if rc != 0 or len(ran) != 1 or not ran[0].startswith(f"Ran {EXPECTED_TESTS} tests "):
            print(out[-3000:])
            print(f"MUTATION CHECK :: FAIL (baseline rc={rc}, {ran})")
            return 1
        bad = 0
        for name, f, old, new, test in todo:
            src = (ND / f).read_text()
            if src.count(old) != 1:
                print(f"STALE     {name}: the anchor occurs {src.count(old)} times in {f}")
                bad += 1
                continue
            (nd / f).write_text(src.replace(old, new))
            try:
                if test is None:
                    if name in EXEMPT:
                        print(f"EXEMPT    {name:48s} {EXEMPT[name]}")
                    else:
                        print(f"NO TEST   {name}")
                        bad += 1
                    continue
                rc, out = run_tests(nd, test)
                if rc == 0:
                    print(f"SURVIVED  {name:48s} (expected {test})")
                    bad += 1
                elif "Ran 0 tests" in out:
                    print(f"NO SUCH   {name:48s} {test}")
                    bad += 1
                else:
                    print(f"KILLED    {name:48s} by {test}")
            finally:
                (nd / f).write_text(src)
    print(f"MUTATION CHECK :: {'PASS' if bad == 0 else 'FAIL'} ({len(todo)} mutations)")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
