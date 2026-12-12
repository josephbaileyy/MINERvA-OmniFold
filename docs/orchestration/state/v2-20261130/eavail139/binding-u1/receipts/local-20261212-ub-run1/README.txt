U-B suites + change-only mutants, run 1, under ops slot GO 08:22Z (2026-12-12). SUPERSEDED by run 2: read ub-r1 = REVISE.

Head: 4e93138cd5d356088b6526b38076d6feee20c5e2 (laptop and VM).
  ops's GO named 527cb4f5. 527cb4f5..4e93138c is one commit, made at 08:21Z (before the run's 08:23:04Z start):
  mutants_ub.py gains --only/--skip (+22 -5 lines in that file only), which the GO's condition required (UB_READS_P2 on
  the VM, the rest on the laptop). No suite file and no tested source changed between the two heads.

Laptop (suites-laptop.txt, mutants-laptop.txt; python 3.12.2, 08:23:04Z-08:46:16Z):
  suites: 13 of 15 RC 0. test_sbatch_b3p and test_equiv_source_path refuse on macOS by design (bash >= 4, O_NOATIME):
  they ran on the VM instead (suites-vm-eav139-ub-linux-1.txt: 9 passed).
  mutants: 15/15 killed (--skip UB_READS_P2). This runner counted a test ERROR as a kill (read ub-r1 m4); every one of
  the 15 kill lines here is a FAIL line.
VM (mutants-vm-eav139-ub-mut-1.txt): UB_READS_P2 KILLED, 1/1 (baseline test_make_config_u1 rc 0).
Total: 16/16.
