U-B suites + change-only mutants, run 2, at the final code head, under ops slot GO ~13:22Z (2026-12-12).

Head: a23b3decdd0331506a022afc80e7bfc07150d96d (laptop and VM), the head ops's GO named.
  It holds read ub-r3's MAJOR fix (322a196c), reads/ub-r3 and a merge of main. This receipt's commit adds only receipts.

Laptop (suites-laptop.txt, mutants-laptop.txt; python 3.12.2, 13:22:57Z-13:52:47Z; nice 19, BLAS threads 1):
  suites: 13 of 15 RC 0 (13:22:57Z-13:34:34Z). test_sbatch_b3p (7) and test_equiv_source_path (2) refuse on macOS by
  design (AssertionError: bash 3.2 is older than 4; no O_NOATIME). They ran on the VM instead.
  mutants: 29/29 killed (--skip UB_READS_P2; 13:34:34Z-13:52:47Z). A kill needs a FAIL line and no ERROR line.
  The tree was unchanged at the head after the run (TREE line).
VM:
  suites-vm-eav139-ub-mc-5.txt: vm_campaign dry at a23b3dec, test_make_config_u1 + test_sbatch_b3p +
    test_equiv_source_path: 18 passed (9 + 7 + 2), ended 13:14:38Z.
  mutants-vm-eav139-ub-mut-5.txt: UB_READS_P2 KILLED, 1/1 (baseline test_make_config_u1 rc 0), ended 13:19:55Z.
Total: 30/30 mutants killed; every suite file passed on a platform it can run on.
