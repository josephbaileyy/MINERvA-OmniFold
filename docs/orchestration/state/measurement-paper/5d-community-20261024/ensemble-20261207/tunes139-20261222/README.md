# The two tunes' truth ratios at 139

**State:** written and tested, not run (limitation-resolver, 2026-12-22, the director's order). Nothing here has run on the real
events. The run waits for a new NERSC key, its place after the v2 jobs, the director's GO and a cov2d window.

**What it is for:** the coverage test at 139 draws its pseudo-experiments from two GENIE v3 tunes, G18 and AR23. Each enters
as a ratio to GENIE CV per fine cell. Those ratios exist only at E_avail definition 135; `tunes139.py` makes them at 139.

**Inputs, all in hand:**
- the events, sigma graphs, flux and 135 predictions: copied on 2026-12-17 to
  `/global/cfs/cdirs/m3246/josephrb/f1-genie-v3-copy-20261215/`, with checksums (`../../fd/f1-copy-20261215/`);
- the reference and the central value: step 2k's `config-139.json`, whose files are on scratch.

**Checks, in order:**
1. Each tune is converted at 135 first and must equal the committed 135 prediction bit for bit.
2. At 139, only the available energy may move, and only downwards.
3. The ratios come from `fd_f1_prep.py`, unchanged, on `config-139.json`.

**Not checked:** the 135 ratio files themselves are not reproduced. The code that makes them is unchanged and step 2k ran it at
139, but the tunes' 135 ratios also need 135 files that this step does not read.

**Steps**, each one connect on its own GO, `--check-only` first:
1. `bash connect_tunes139.sh <sha> <token> submit` writes the code to a new scratch folder and submits one debug job (30 minutes
   at most, 0.5 node-hours held). It checks that all 12 pinned inputs exist; the job checks their digests.
2. `bash connect_tunes139.sh <sha> <token> fetch <folder name>` prints the log, the digests and the small records. The ratio files
   stay on scratch, where the coverage jobs read them.

The job reads the central 139 unfold (`data_b-_j-.npz`), as step 2k's did, only to see which cells are positive.

**What the fetch prints of the ratios:** the job's log shows each ratio's minimum, maximum and median distance from 1. They
compare two GENIE truths, so no measured value is in them. The per-cell ratios are not printed.

**Time basis for the 30-minute slot:** F1's production job (60436278, 2026-10-28) ran the same two conversions and the same ratio
script at 135 on the same events. Merging the files, both conversions and the ratio step took 88 s together: its log says generation
was done at 11:20:48Z and the job at 11:22:16Z (`../../fd/receipts-f1/run/cluster/logs/fd_f1b3_60436278.out`). This job does four
conversions and one ratio step for both tunes. If each of the five took the full 88 s, that is 7 min 20 s. **Not covered by that:** F1
read its events from scratch and this job reads them, 1.2 GB in all, from CFS, whose read speed was not recorded. The rest of the
slot, over 22 minutes, is the margin for it.

**Generated files:** `python3 -B mk_tunes139.py [--check]` writes `INPUTS-T139.sha256`, `submit_remote.sh` and
`connect_tunes139.sh` from gencmp139's scripts. `submit_remote.sh` carries each file the driver reads, at its repository path.

**Tests:** `python3 -B tests/test_tunes139.py` (synthetic arrays and stub commands; no ROOT, no real event).
