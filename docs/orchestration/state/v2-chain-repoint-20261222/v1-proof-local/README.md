# The local version 1 proof: the chain driver reproduces version 1's fluctuation-block chain (2026-12-23)

**PASS. All 152 compared files equal version 1's, and no number differs.** Version 1's chain ran again on omni-fleet, started through the driver
`fd_chain_profile.py`. 78 files are the same bytes. The other 74 are the same once this run's folder names, times and file digests are put back to version 1's.
No exit code, `ndf` or count changed, no NaN appeared, and no file is missing or extra. So there is nothing to list under "something else".

**Version 1's whole chain was not reproduced.** Not proved through the driver:

| left out | why | what it rests on instead |
|---|---|---|
| F0, F0b, F1 | they need 8,591 files that are only at NERSC, at their original paths | V2-GROUPD-1222 carries their 135 MeV record into version 2 |
| the figures | at version 1's commit `fd_g_figures.py` can't draw without F0b's readout | #2654: the figures' code, compared on version 1's files (`../proof-figures.txt`) |

## What ran

- **Version 1's programs** at its commit c0fa0d01, with three driver files from 246e9006 (the merge of #2654). 32 programs ran and each ended with 0, in 21 seconds
  (`chain-out.txt`, `chain.json`). None was handed an output of version 1: that was only the dry run.
- **17 input files,** each with the sha256 that version 1's commit records (`inputs.tsv`). Eight of them came home for this (`../copy-v1proof/`).
- **The rule was fixed before the run** (`programs/RULE.md`): bit for bit first, no tolerance. Of version 1's 214 files, 62 come from the left-out steps and are named in `compare.json`.
  From six files that quote those steps, exactly those entries are removed on version 1's side.
- **The comparison can fail:** `programs/test_compare.py` plants 17 changes in copies of the dry run, and each was noticed (22 December).
- **One run,** approved by the director under Joseph's blanket approval (V1-PROOF-LOCAL-1222) at the six hashes in `programs/SHA256SUMS`, with ops' slot. The hashes were checked at the start.

## What was special on this machine

- **`OPENBLAS_CORETYPE=Zen`,** one thread. By itself the matrix library takes this processor for a Cooperlake, and then values in the deposit check's log differ from version 1's by up to
  6e-11. With `Zen` they are version 1's bit for bit (`dry-run/blas-settings.txt`). `openblas_core.py` reports `Zen` with this setting and `Cooperlake` without. A mistyped name is
  ignored without a word, so version 2's calculation steps use the same setting and check it.
- **The driver's machine check was replaced, for this proof only** (director, 2026-12-22). The driver wants version 1's readouts to be made on the machine it runs on, and they were made at NERSC.
  `run_local.py` checks this machine and prints the difference. It also refuses any path outside the proof's folder. The driver's own file is unchanged.
- **The dry run's 24 differing files** were only the empty logs of the steps that it was handed (`dry-run/dry-zen.compare.json`).

## What it means for version 2

- **14 program files are the same** as in version 2's run, among them every one that computes a matrix, a readout, the data product or a table.
- **The driver isn't:** version 2 ran a newer one. This proof kept the approved older one, and says nothing about the changes since. `code-differences.md` lists each differing file, the reason,
  and what the newer driver rests on.
- **Nothing here is about version 2's numbers,** and none of its files was read.

To run it again: `programs/run.sh`, in the folders that it names. That needs a new approval, because it runs once.
