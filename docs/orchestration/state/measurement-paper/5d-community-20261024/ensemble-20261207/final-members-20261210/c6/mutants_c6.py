"""Change-only mutants of the FINAL-MEMBERS package's C6 tests (test_c6_roots.py, test_c6_srun.py). TEST-ONLY.

    python3 -I -B c6/mutants_c6.py --tree <a clean worktree made by new_wt.sh> --head <its 40-hex HEAD>

Each mutant edits a blob a C6 test exercises in the SCRATCH tree, re-pins it there (c6_kit.repin: the bad change
merged with its pins updated), and runs the named test, which must fail; GUARD mutants edit without re-pinning, and
the whole file must fail on c6_kit.assert_bound. Run with nice 19, one job; the runner restores the tree after each.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import c6_kit as kit  # noqa: E402

E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
F, PC = f"{E}/final-members-20261210", f"{E}/pilot-c-20261209/run_pilot_c.py"
ED, S5N, PVL = ("nd-unfolding/ensemble/ensemble_data.py", "nd-unfolding/ensemble/ens_s5n_pseudo.py",
                "nd-unfolding/ensemble/ens_pvl_unfold.py")
PERIODS = '    "--input-root",\n    "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-periods",\n'
MUTATIONS = [
    # test_c6_roots.py (M2)
    ("GUARD: ensemble_data changes without a re-pin", [(ED, "def check_reads_within(a, roots, protected):\n",
                                                        "# c6 guard mutant\ndef check_reads_within(a, roots, protected):\n")],
     False, "test_c6_roots.py", None),
    ("the reads check returns before checking", [(ED, "    require_within(named, roots, protected)\n",
                                                  "    return\n    require_within(named, roots, protected)\n")], True,
     "test_c6_roots.py", "EnsembleDataRows.test_without_the_periods_root_the_real_check_stops"),
    ("the period row loses its periods root", [(f"{F}/tables/period-members.json", PERIODS, "")], True,
     "test_c6_roots.py", "EnsembleDataRows.test_the_period_row_reads_lie_inside_the_real_roots"),
    ("a wrapper gains a roots guard", [(S5N, "def parse_writer_argv(argv: list[str]) -> argparse.Namespace:\n",
                                        "# allowed_roots\ndef parse_writer_argv(argv: list[str]) -> argparse.Namespace:\n")],
     True, "test_c6_roots.py", "WrapperRows.test_ratchet_the_wrappers_have_no_roots_guard"),
    ("a writer's --out is optional", [(PVL, 'p.add_argument("--out", required=True)',
                                       'p.add_argument("--out", default="out.npz")')], True,
     "test_c6_roots.py", "WrapperRows.test_without_out_the_real_parse_exits"),
    # test_c6_srun.py (M3)
    ("GUARD: the driver changes without a re-pin", [(PC, "LANES = 4\n", "LANES = 4\n# c6 guard mutant\n")], False,
     "test_c6_srun.py", None),
    ("the steps carry no --gres=none", [(PC, 'SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G", "--gres=none"]',
                                         'SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G"]'),
                                        (PC, '    if "--gres=none" not in srun:', "    if False:")], True,
     "test_c6_srun.py", "Waves.test_smoke_final_steps_carry_srun_and_pack"),
    ("a wave's steps run one at a time", [(PC, "            running.append((att, out, proc, files, time.monotonic()))\n",
                                           "            proc.wait()\n            running.append((att, out, proc, files, time.monotonic()))\n")],
     True, "test_c6_srun.py", "Waves.test_smoke_final_steps_carry_srun_and_pack"),
    ("a step loses its job name", [(PC, 'argv = [*srun, *(["--job-name", name] if srun else []), python, "-B", *cmd]',
                                    'argv = [*srun, python, "-B", *cmd]')], True,
     "test_c6_srun.py", "Waves.test_period_members_steps_carry_srun"),
    ("the job passes another launcher", [(f"{E}/pilot-c-20261209/sbatch_c.sh", "RUN=docs/", "# --srun-json\nRUN=docs/")],
     True, "test_c6_srun.py", "Waves.test_the_job_passes_no_other_launcher"),
]

if __name__ == "__main__":
    sys.exit(kit.run_mutants(sys.argv[1:], MUTATIONS, ("test_c6_roots.py", "test_c6_srun.py")))
