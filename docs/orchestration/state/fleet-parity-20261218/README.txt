VM/fleet note-gate parity receipt (ops-director, 2026-12-18)

Why: the director accepted the fleet TeX + figure env on 2026-12-18 ~17:1xZ on one condition: before the hub VM
(omnifold-hub) stops at 2026-12-19T08:00Z, run the note gates at one main commit on BOTH hosts and diff the outputs,
so that a host difference can never be read as a note defect. PASS = identical, or differing only in tool-version
strings. Any measured-value difference goes to the director first.

What ran (same command on both hosts):
  parity-run.sh <sha> <repo> <detached-worktree> <S-dir>   (sha256 prefix cc15da94; this directory's copy)
  -> journal-editor-tools/vm_gates_v1.sh <S> <wt> --require-clean   (sha256 ae03996e, unchanged on both hosts)
  main commit 2b12b4e2125be13f8ab3e5deb6b7f28f6c983efd, detached worktrees, HEAD == sha checked.
  VM:    omnifold-hub, start 2026-12-18T17:07:04Z, end 17:45:27Z, rc=0, GATES :: PASS (0 failing step(s))
  fleet: omni-fleet,   start 2026-12-18T17:50:45Z, end 18:05:59Z, rc=0, GATES :: PASS (0 failing step(s))

Host differences (env-vm.txt, env-fleet.txt):
  kernel Linux 6.1 (Debian 12) vs 7.0 (Ubuntu 24.04); poppler pdfinfo 22.12.0 vs 24.02.0.
  Same: Python 3.12.16 gate venv (identical package pins), TeX Live 2024 tree (fleet copy is an rsync of the VM tree,
  194,400 files), biber 2.20, pdfTeX-1.40.26.

Gate output diff (gates-vm.txt vs gates-fleet.txt, timestamps stripped):
  - every RESULT / PASS line, every count and measured value is identical: page counts 30 / 16 / 204, undef 0,
    SEC4-RECEIPTS 383/383, self-test 1167 perturbations, VALUES-FIVED16 3994 values, CORRELATION 120 entries,
    FLOAT-ORDER overfull 0, BLANK-SCAN gaps p12 22% / p21 33% / p30 64%, RESULTS-INDEX counts, TREE CLEAN.
  - differs: pytest wall times (machine speed), and the main_records.pdf sha256 in the BUILD_ALL line.

PDF comparison (pdf-compare.txt, pdfcmp.py with pikepdf 9.4.2):
  For main_note, main_primer and main_records: same page count; every page content stream identical; the multiset of
  ALL stream objects (content, fonts, images) identical (293 / 616 / 900 streams); docinfo differs only in
  /CreationDate and /ModDate (build time), and the trailer /ID differs (pdfTeX derives it from the build time).
  So the whole-file sha256 differs by timestamp only.
  pdffonts and pdftotext -layout outputs are identical between the two PDFs under the fleet poppler 24.02, AND under
  the VM poppler 22.12 (fleet PDFs copied to the VM and compared with the VM's own); pdffonts on the same PDF gives the
  same bytes under 22.12 and 24.02.

Verdict: PASS. No measured-value difference. Differences are build timestamps, the time-derived PDF /ID, test wall
times, and tool-version strings only.
Not covered: figure regeneration (note-exec reproduced the installed Fig. 1 byte for byte, 7977a8fa, with the fleet
figvenv + pdfedit on 2026-12-18); the figvenv/pdfedit Python is 3.11.18 on the fleet vs Debian 3.11.2 on the VM.
