# Read request: does the e-witness fetch receipt support "3 of 3 bit-equal"?

You are an independent reader. Read only the files in this directory (your working directory). Do not modify any file.
Answer in your final message only. Cite every claim as `path:line`.

## Where things are

- `EW/` below means `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/e-witness/`.
- The fetched job record is `EW/receipts/fetch-20261219T060631Z/`.
  - `root/e-witness-20261218/` is the job's witness root W.
  - `root/e-witness-20261218-stage/` holds the Slurm out/err.
- Code: `EW/e_witness.py` (the job's `pre`, `compare` and `argv` steps) and `EW/sbatch_e_witness.sh` (the job script).
  `nd-unfolding/fs4t1_manifest.py` and `nd-unfolding/fs4_manifest.py` are the compare modules. Their bytes equal the pinned sha256 below.
- Files with a `.txt` suffix under `root/` were renamed by the fetch. `root-renames.txt` lists the original names.

## What the package claims to measure (quoted from the package README, which is withheld; see below)

> **MEASURES:** whether one `gpu_debug` node, run at erratum 3's classes (P = 4 lanes × 32 threads, `--gres=none`,
> `--cpu-bind=none`), reproduces three CPU-node or step (iii) references bit for bit, with the code held fixed.
> **CANNOT AUTHORIZE:** a binding. The compute-director accepts or rejects the witness.

## Reference digests (from the package's pins.json, which is withheld)

| row | reference product sha256 |
|---|---|
| `fs4_T0B0_C3_s800008` | `824b1a9448432032116ef058a77294b077e042113b2b5fcbf81275174a736561` |
| `fs4_T0B0_B_closure_nuwro` | `7fa64150fe29881cda7971d570010378bb57ae18c88efd5ff90a91af72241e8d` |
| `E1_-` | `95f5a9b62a29881ab26d8f9421f8275e4cee8f90261d9f0ee76a5b936a6417d2` |

pins.json also pins the compare modules at commit `62bc0b306b8e3635f8b6d96738ae7cf0461606d2`, with sha256
`nd-unfolding/fs4_manifest.py` `6ed3cd5425553f40615705e8ebf3d98d1c728ccefdb0d5c1f73902cd84f4fda2` and
`nd-unfolding/fs4t1_manifest.py` `72237713f004d541b96aabc318ce1fe05e4363a697625940d1ffd970a1a731c6`.

## Files withheld from this packet, and why

The outside-read filter refused six files, and they were dropped whole (no other file was changed):

- `EW/README.md`, `EW/pins.json`, `EW/receipts/fetch-20261219T060631Z/window-relayed.txt`: the filter found a protected marker in their text.
- `root/e-witness-20261218/argv/E1_-.argv0`, `argv/fs4_T0B0_B_closure_nuwro.argv0`, `argv/fs4_T0B0_C3_s800008.argv0`: binary (NUL-separated argv), so the filter cannot scan them.

The withheld argv0 files, as committed, have these sha256 values (measured by the requester with `git show <commit>:<path> | sha256sum`):

```
d99479920af76a609b49ec6dd5576d59598fe047513c14ce454358bb7bf65035  argv/E1_-.argv0  (768 bytes)
4d3a3dfe3a290579bb728f144c66c25d5c2ef00ddbc5f88aebb77f6e3d9585bc  argv/fs4_T0B0_B_closure_nuwro.argv0  (1006 bytes)
444fa93a842c08a3271cf4194bc11ed20eb6c60eca1f9dbfae5b8360323cca53  argv/fs4_T0B0_C3_s800008.argv0  (554 bytes)
```

If a check needs a withheld file, answer CANNOT TELL for that check and say which file it needs. Do not guess.

## Checks (answer each one: PASS / FAIL / CANNOT TELL, with citations)

1. **Integrity.** For every file in W that this packet holds, does its sha256 match its `SHA256SUMS` line?
   For a renamed file, use its original name from `root-renames.txt`. List any line in SHA256SUMS with no file here.
2. **Withheld argv0.** Do the three argv0 sha256 values above equal their `SHA256SUMS` lines?
3. **Outcome.** Do `status.json`, `compare.json` and `logs/compare.log*` agree on the outcome? Does `compare.json` record,
   for each of the three rows, a witness product whose sha256 equals the reference digest in the table above? Does it
   say that the comparison found the two bit-equal? Quote the fields.
4. **Rows ran clean.** Does each row's `logs/<row>.rc` read 0? Does anything in the row logs (`*.log*`, `*.time`,
   `*.env.log*`, `*.site*`) show an error, a warning that could change bytes, a retry, or a fallback?
5. **Node class.** Do `node.txt` and the lane environment files show one node, 4 lanes, 32 threads per lane,
   no GPU binding and no CPU binding (erratum 3's class, as quoted above)? Name anything that differs, such as thread
   variables, `SLURM_CPUS_PER_TASK`, or OMP/MKL settings.
6. **Code held fixed.** Does `pre.json` show each row's code files at that row's deploy pin (t0 rows at
   `ce85acbeb54ba9b50c19e9befcc021a39101cbaf`, E1 at `2741a8b0556c94ae7ce159655cc903d6acb58ae1`), and both deploys clean?
7. **Method.** In `EW/e_witness.py`'s compare step, and the `compare_witness` it calls in `nd-unfolding/fs4t1_manifest.py`:
   is "EQUAL" reachable only when the witness and reference agree on every array and on the non-excluded meta?
   Note any EXCLUDED key that could hide a numerical difference.
8. **Anything else** in the receipt that undermines or limits the claim.

## Final answer format

- One line: `VERDICT: SUPPORTS | DOES NOT SUPPORT | CANNOT TELL`. This is about whether the receipt supports "3 of 3 bit-equal at the stated node class, code held fixed".
- Then checks 1-8, each with PASS/FAIL/CANNOT TELL and citations.
- Then any blocker, and any minor issue.
