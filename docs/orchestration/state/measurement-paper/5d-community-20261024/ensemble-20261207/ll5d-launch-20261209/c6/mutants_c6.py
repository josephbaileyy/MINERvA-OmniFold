"""Change-only mutants of the ll5d_b launch package's C6 tests (test_c6_fetch.py, test_c6_srun.py). TEST-ONLY.

    python3 -I -B c6/mutants_c6.py --tree <a clean worktree made by new_wt.sh> --head <its 40-hex HEAD>

Each mutant edits a blob a C6 test exercises in the SCRATCH tree, re-pins it there (c6_kit.repin: the bad change
merged with its pins updated), and runs the named test, which must fail; GUARD mutants edit without re-pinning, and
the whole file must fail on c6_kit.assert_bound. Run with nice 19, one job; the runner restores the tree after each.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import c6_kit as kit  # noqa: E402

P = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209"
FETCH, DRIVER = f"{P}/ll5d_fetch.sh", f"{P}/run_ll5d_launch.py"
NORECORD = ('for root in sorted([*pw.glob("main/task-*"), *pw.glob("repeat/task-*"), *pw.glob("debug")]):\n'
            '    if not (root / ("debug-run.json" if root.name == "debug" else "launch-run.json")).exists():\n'
            '        print(f"{root}\\t*")')
MUTATIONS = [
    # test_c6_fetch.py (M4)
    ("GUARD: the fetch changes without a re-pin", [(FETCH, "PS=/pscratch/sd/j/josephrb\n",
                                                    "PS=/pscratch/sd/j/josephrb\n# c6 guard mutant\n")], False,
     "test_c6_fetch.py", None),
    ("a task without its record is not tailed", [(FETCH, NORECORD, "pass")], True,
     "test_c6_fetch.py", "Fetch.test_production_plants"),
    ("a hard-linked err counts as plain", [(FETCH, '  [ -f "$cur" ] && [ "$(stat -c %h "$cur")" = 1 ]',
                                            '  [ -e "$cur" ]')], True,
     "test_c6_fetch.py", "Fetch.test_production_plants"),
    ("a symlinked component counts as plain", [(FETCH, 'for part in "${parts[@]}"; do cur=$cur/$part; [ ! -L "$cur" ] || return 1; done',
                                                'for part in "${parts[@]}"; do cur=$cur/$part; done')], True,
     "test_c6_fetch.py", "Fetch.test_production_plants"),
    ("production tails PASS members too", [(FETCH, '        if debug or row.get("verdict") != "PASS":',
                                            "        if True:")], True,
     "test_c6_fetch.py", "Fetch.test_production_plants"),
    ("the fetch writes under PW", [(FETCH, 'echo "end=$(date -u +%FT%TZ) rc=$RC"',
                                    'touch "$PW/c6-mutant"; echo "end=$(date -u +%FT%TZ) rc=$RC"')], True,
     "test_c6_fetch.py", "Fetch.test_production_plants"),
    # test_c6_srun.py (M6)
    ("GUARD: the driver changes without a re-pin", [(DRIVER, 'GRES_NONE = "--gres=none"\n',
                                                     'GRES_NONE = "--gres=none"\n# c6 guard mutant\n')], False,
     "test_c6_srun.py", None),
    ("the steps carry no --gres=none", [(DRIVER, 'SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G", GRES_NONE]',
                                         'SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G"]'),
                                        (DRIVER, "    if GRES_NONE not in srun:", "    if False:")], True,
     "test_c6_srun.py", "Members.test_rerun_set_steps_carry_srun_and_pack"),
    ("a wave's members run one at a time", [(DRIVER, "    for w0 in range(0, len(members), rp.LANES):",
                                             "    for w0 in range(0, len(members), 1):"),
                                            (DRIVER, "        for m in members[w0:w0 + rp.LANES]:",
                                             "        for m in members[w0:w0 + 1]:")], True,
     "test_c6_srun.py", "Members.test_new_set_steps_carry_srun_and_pack"),
    ("two waves launch at once", [(DRIVER, "    for w0 in range(0, len(members), rp.LANES):",
                                   "    for w0 in range(0, len(members), 2 * rp.LANES):"),
                                  (DRIVER, "        for m in members[w0:w0 + rp.LANES]:",
                                   "        for m in members[w0:w0 + 2 * rp.LANES]:")], True,
     "test_c6_srun.py", "Members.test_rerun_set_steps_carry_srun_and_pack"),
    ("the job's default launcher is not SRUN", [(DRIVER, 'ap.add_argument("--srun-json", default=json.dumps(SRUN))',
                                                 'ap.add_argument("--srun-json", default=json.dumps(SRUN + ["-v"]))')],
     True, "test_c6_srun.py", "Members.test_the_job_passes_no_other_launcher"),
]

if __name__ == "__main__":
    sys.exit(kit.run_mutants(sys.argv[1:], MUTATIONS, ("test_c6_fetch.py", "test_c6_srun.py")))
