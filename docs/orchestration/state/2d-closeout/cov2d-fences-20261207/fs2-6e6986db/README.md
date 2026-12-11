# cov2d path fence and window for limitation-resolver's fs2_div (fix study step ii), 2026-12-10

<!-- absence-ok: this README records fence verdicts and window records, each with its output file -->

cov2d acked the family under its condition A: read the staged copies
`/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/{of_inputs_5d,bkg_dump}.npz`, never the protected originals.

- `fence_fs2.py` (e84eb0cb…): scans each named file at M (`git show M:path`) for `/pscratch`, `/global`, `/home`, `/dvs_ro`
  and `~` literals against the 36 (EQUAL / UNDER / ABOVE), with simple `VAR=value` expansion in `.sh` files; for each
  protected basename as a whole path token (`in`, `out` and `prep` only as `parent/base`); and requires both staged
  inputs to be named. Two reviewed lines are allowed exactly: `rounding_mechanism_probe.py:239` (an error-message string
  naming the two files) and `unfold_2d_omnifold_unbinned.py:1385` (a relative argparse default read only with
  `--universe Flux:IDX`; fs2 passes no `--universe`, and its tasks run under `cd <deploy>`).
- M `93efb0d26a27bee3ef0ba1b21d54f7f9c5444f95` (the first submit): `fence-out-fs2-93efb0d2.txt` (888eb3dc…) CLEAR,
  16 files (the 2 connect scripts, `setup_salloc_env.sh`, the 13 BLOBS of `fs2_submit.sh`). That output was made by the
  fence's previous version (8be85dc7…), which did not print M; it is the same scan. Job 62939335 was submitted with
  no cov2d window, so it was never registered, and every cov2d window refused on it while it sat PENDING (estimated start ~33 h
  out). At the director's ruling (A) LR cancelled it (01:05:53–01:06:06Z) and resubmitted inside a window.
- `plants-fs2-93efb0d2.txt` (8c4de2da…): 14 planted defects and 2 fail-closed cases (missing file, no files) all refuse;
  a staged path built through shell variables is CLEAR.
- M `6e6986db697054f408f834b3ad869fef9e2bbe71` (the debug resubmit; new root `fs2-debug-20261210`):
  `fence-out-fs2-6e6986db.txt` (6bd84b80…) CLEAR; it names M and each scanned file's blob. `sbatch_fs2.sh`, the probe, the
  analysis and the 13 BLOBS are byte-equal to 93efb0d2's.
- Window `ACK-COV2D-FS2DEBUG-20261210T021537Z` (reserve cpu=0.34 pscratch=1): HELD 02:15:37Z; LR's launch 02:16:02–
  02:18:07Z rc 0, plus one read-only read-back connect accepted by cov2d (`cat` of the new root's `logs/connect.log` and
  `logs/fs2.jobid`; `squeue --me -n fs2_div`); RELEASED 02:20:09Z with `--register 62941560:fs2_div` (OUT
  `901be827…:…/step2/receipts/submit-62941560-connect-log.txt`, line 50 the JobId line, line 12 the token).
