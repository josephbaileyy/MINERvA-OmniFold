# EAVAIL139 BINDING 1 (DRAFT, 2026-12-02): patch the pscratch v1 dumps to 139.57 MeV, in one compute job

**By** ibu-chi, for the director's review. **It authorizes nothing until the director binds it** and gives the submit
GO. Each connect also needs a separate, unpiped cert check and a fresh cov2d ack.

**Under:**
- `EAVAIL139-DECLARATION.md` rev 1, §7 step 4;
- `EAVAIL139-CODE-DESIGN.md` (D3, the patch tool);
- the director's rulings of 12-01 and 12-02, collected in §9;
- DECISION-20261130c: only publishing and outside contact are Joseph's.

## 1. Scope (the director, 12-02, option (a))

Binding 1 is **pscratch-only**. One compute job in a fresh namespace runs `eavail139_patch.py` six times, in this order:

1. copy (`bkg_dump.npz`);
2. A1 npz (`of_inputs_5d.npz`);
3. A2 bank;
4. A3 detector;
5. size (C-SIZE);
6. check (D5).

**Not in binding 1:**
- **A4** (the lateral re-dump) is binding 2. It needs the CFS active_universe read, staged first by remote.py 697e3099
  in a compute job (cov2d bac9e099's compute × CFS row at main b0727136).
- **Nothing reads CFS**, and no step runs on a login node or the DTN.

**The node and filesystem pair:** compute × pscratch × `read_noatime`. It is SAFE at cov2d f82440e2
(run-20261201b/reclassify-3.1: 4 MiB and 2 GiB/39-day rows), so the pscratch suspension is lifted.

## 2. Code (every sha by command, at the binding commit M)

| file | sha256 | evidence |
|---|---|---|
| `nd-unfolding/eavail139_patch.py` | `52a5eda1…` | reads 1–4 and the scoped verification (`receipts/part2-code/reads/`); mutation: 204 re-classified run-9 kills at test sha `daecf97b`, plus supplementary run 1's 5 at `18df3917`, making 209 of 209 (`receipts/part2-code/mutation/`); Linux guard: 96 tests at 8baec1b1 |
| `eavail139_b1_job.py` (the driver) | `4b5060224c8a4f4a8513cc3e3098aed1cbbf9c587609d1033263ca4861e3f553` | harness `test_eavail139_b1_job.py`: 44 tests; mutants `mutants_eavail139_b1.py`: 43/43 killed, with a clean control and the NameError probe detected |
| `config.json` / `protected-list.txt` | `7687dfd2f607466aac6fc7c4d5f38ff412274cbcce8feab2809071fefdfd31e5` / `8573f1f70b4c88a7bb4e5cc1dc10d6156cbaa38c8d77b6cdf175c29b2f9bee79` | written by `make_config.py` from committed records (§3) |
| `eavail139_b1.sbatch.template` / `eavail139_b1_connect.sh` | `7a5e9c04c6df0b4c9b33232d00ed812739427d7141acc3295f8bcaec325738ef` / `574f5880e32db09b6f60d3e1e2e91f938b17a7e5e7096a8d73639bccde5a6e73` | the template is filled at submit; the job script's sha is recorded in `remote-sha.txt` |

**The probe carryover:** `read_noatime` and its call path are `open_noatime`, `noatime_flags`, `lstat4`, `_fd_state`,
`GUARDED` and `PatchRefused`. Their inspect-level sha256s are equal at 9a502665 and 52a5eda1 (proof.py). cov2d's own
AST check agrees (cov2d, 12-01; re-verified at pushed head c9a8d885). So cov2d's probe result covers this file.

## 3. The steps

$P = `/pscratch/sd/j/josephrb`.
- **Namespace:** NS = `$P/eav139-b1-run1`, created at submit with plain `mkdir`, never `-p`.
- **Deploy clone:** `NS/deploy` (a git clone at M).
- **Outputs:** `NS/out`.
- **Python:** `/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3`, after `conda activate`.

The recorded sha256s are from `docs/orchestration/state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt`:
- line 1: `of_inputs_5d.npz` = `07fccc1a…`, also `mp2_s1_dump.py:50`;
- line 2: `bkg_dump.npz` = `2addac8f…`;
- line 110: `bank_sweep_5d_bkgaware/cv.npz` = `072643e1…`.

| step | invocation (abridged; full argv in config.json) | pins | protected ORIGINALS it reads directly (count) |
|---|---|---|---|
| copy | `copy --src $P/s5c-20260924/runs/p2/bkg_dump.npz --dst NS/out/bkg_dump.npz --sha256 2addac8f…` | none | `bkg_dump.npz` (1) |
| A1 | `npz --dump …/of_inputs_5d.npz --omnifile …_5D_MEFHC.root …_5D_MEFHC_universes_full.root --rows legacy --out NS/out/of_inputs_5d_v2.npz` | `of_inputs_5d.npz` at `07fccc1a…` | `of_inputs_5d.npz` (1) |
| A2 | `bank --bankdir …/bank_sweep_5d_bkgaware --omnifile …_universes_full_bkgaware.root --out-dir NS/out/bank_v2 --require-free-bytes 100000000000` | `cv.npz` at `072643e1…` | the bank directory's listing, plus all **701** files in it: `cv.npz` loaded, the other 700 copied and re-hashed |
| A3 | `detector --detector-dir $P/s5p-20260926/bank_detector --omnifile …_bkgaware.root --npz-v1 …/of_inputs_5d.npz --npz-v2 NS/out/of_inputs_5d_v2.npz --out-dir NS/out/bank_detector_v2 --require-free-bytes 10000000000` | A1's output, by `{"receipt": …}` | all **33** files in `bank_detector/` (each hashed, then copied or reloaded), plus `of_inputs_5d.npz` (1) |
| size | `size --v1 …/of_inputs_5d.npz --v2 NS/out/of_inputs_5d_v2.npz` | `07fccc1a…`; A1's output by its receipt | `of_inputs_5d.npz` (1) |
| check | `check --target-mev 139.57 NS/out/of_inputs_5d_v2.npz NS/out/bank_v2/cv.npz` | A1's output by its receipt; the bank's v2 `cv.npz` at A2's checked `cv_sha256`, a literal pin the driver takes from A2's receipt (the director, 12-02) | none |

**The ROOT-opened omnifiles** (`…_5D_MEFHC.root`, `…_universes_full.root` and `…_universes_full_bkgaware.root`) are
not protected (cov2d, 12-01, at origin/main 50849266; re-checked 12-02 against the 297 atime-named files). ROOT opens
them by path, without O_NOATIME. The tool's input fence refuses a listed path or inode. **The 36 include a different
file of the same name, `2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root`. This binding never opens it:** A1's
`--omnifile` is the `nd-unfolding/…_5D_MEFHC_universes_full.root`, and the tool's fence would refuse the 2D one.

**A1's `--rows legacy`, with its sources:**
- The tool's docstring says the legacy rows are those that "kept non-finite truth values as -9999 rows (KNOWN_ISSUES 76's
  2,801 rows in of_inputs_5d.npz)" (`nd-unfolding/eavail139_patch.py:17-18`). KNOWN_ISSUES row 76 (`KNOWN_ISSUES.md:66`)
  says "2,801 pass_truth rows carry q3 or W = −9999".
- The dump's recorded producer is `nn_dump_inputs.py --omnifile "${REPO}/nd-unfolding/runEventLoopOmniFold_5D_MEFHC_universes_full.root" --axes eavail,q3,W --out of_inputs_5d.npz`
  (`nd-unfolding/sbatch_nn_dump_5d.sh:13-15`).
- The director's order (12-01) puts MEFHC.root first, and universes_full after it. Only a C-NULL refusal moves on to
  the next candidate.

**cov2d's per-invocation term, stated in writing.** A2 reads 701 protected files and A3 reads 34 in one invocation each.
If a file's atime moves, `read_noatime` reports it and the invocation goes on reading its remaining files. The driver
STOPs only after that invocation exits. cov2d accepts this, because pscratch is SAFE on all three node classes
(cov2d, 12-02).

## 4. The in-job driver

`eavail139_b1_job.py` never opens a protected path; it only lstats them, and a harness case spies on `os.open` to
show it.

**The pre-flight**, on the compute node, before the first tool step. It refuses (exit 10) unless:
- **P8:** the interpreter is python **3.11.14**, the interpreter f82440e2 measured (cov2d, 12-02), and it is the
  configured root_6_28 python that the tool steps run under. Any other version STOPs before step 1, and the job's
  stdout records the version line.
- **P5:** the job is inside Slurm, on a `nid*` host.
- **P1:** each of the 36 protected paths lstats without error (ENOENT is recorded as absent), and none is a symlink.
  This closes R4-3(b).
- **P7:** no listed file's directory holds the namespace.
- **P6:** the protected-list file is at its sha, and names exactly the 36 paths.
- **P3:** each of the 7 code files of the tool's import closure lstats as a regular file with nlink 1, and is at its sha.
  This closes V-c.
- **P2:** every planned input, output and receipt is absolute, has no `//`, and equals its `realpath`. This closes
  V-a and V-j.
- **P4:** NS is under $P, `out` is under NS and empty, and every output and receipt is under `out` and does not
  exist yet.
  <!-- absence-ok: P4 states a precondition the driver checks (lexists), not a claim that a result does not exist -->

**After each step**, it STOPs fail-closed (cov2d 12-01; the director 12-02) on any of these:
- **Exit 5:** it writes `STOP-COV2D.txt` with every `[LEFT-IN-PLACE]` and `[COV2D]` line, verbatim, and touches
  nothing. At the fetch, those lines go to cov2d and the director at once. None of those files is touched until cov2d
  has recorded them; then the director rules on cleanup.
- **Exit 1** (an OSError, or an uncaught error): the outputs are UNKNOWN. It writes `NS-LISTING.json` (lstat only)
  before anything else (V-d).
- **Any `[ATIME]` line on stderr,** even if the receipt says no change.
- **Any other non-zero exit.**
- **Stdout** that is not one JSON object with `atime_changed == []`.
- **A receipt problem:** the receipt is missing, not a regular file, or not JSON; its `atime_changed` is not `[]`;
  it has no reads; or any read's `atime_changed` is not exactly `false` (a missing or `None` value STOPs too).
- **V-f:** the receipt's digest field differs from the one the step printed on stdout (`sha256`, `out_sha256`,
  `cv_sha256`, `source_receipt_sha256`).

**Before a step consumes an earlier receipt** (A1's by A3, size and check; A2's by check):
- **V-f:** the receipt's sha256 must equal the sha256 the driver took right after the producing step ran.
- **V-g:** its `out` (A2: `out_dir`) must equal the planned absolute path.
- **The bank's pin:** only then does the driver write A2's recorded `cv_sha256` into check's pins file, as a literal
  pin. It must be 64 lowercase hex, and the step must consume A2.

**V-f, in the director's words (12-02):** the tool prints no receipt sha. So the receipt's recorded digest equal to the
step's printed digest, PLUS the driver's own hash of the receipt taken right after the step and re-checked just before
consumption, meets "the sha the producing step printed".

**A clean run** prints `RESULT ok copy A1 A2 A3 size check` and writes `SHA256SUMS` of `NS/out`'s top-level files.

## 5. Connects (`eavail139_b1_connect.sh`; each on its own GO)

**`submit OUT M`:**
- **Local gates:** the pins; HEAD = M, clean, and on origin/main; `EAV139_LOG` and `EAV139_COV2D_ACK`; the cert,
  with ≥ 2 h left.
- **The fence:** no job of ours pending or running, and no unlogged `eav139_` job in 14 days. This is the eav139_ quiet
  window; no other lane connects during it, by the director's announcement.
- **`showquota`:** ≤ 90 % after 80 GB more. It was 85.6 % on 12-01. The check is live, against whatever is there at
  submit, with **no override** (the director, 12-02). IBUCOV-F's stage adds about 0.156 TiB, and its projection was
  88.8 % alone. If the two together would exceed 90 %, whichever submits second refuses, and space is freed rather than
  the cap raised.
- **Inputs:** every input is canonical on login (`realpath -e`).
- **`sbatch --test-only`.**
- **`mkdir` NS and `NS/out`**, and the deploy clone at M.
- **Remote shas:** the job script and every binding and code file are checked by sha256 on the remote.
- **`sbatch --parsable`,** and the job is logged.

**`fetch JID OUT M`:**
- the sacct row;
- the job's stdout and stderr;
- **every `[STOP]` line printed first**, for cov2d and the director, verbatim;
- a tar of `out`'s top-level files and the three receipts inside the built directories, with no payloads and no links;
- then, on a clean run: COMPLETED 0:0, regular, m3246, a single `RESULT ok` line, and `SHA256SUMS` verified locally.

**END:** rc and UTC times go to cov2d after each connect. Nothing outside NS is written on NERSC.

**cov2d's ack conditions (12-02):**
- each ack is for one specific connect, on a guard run at that time; there is no provisional ack;
- the request gives the wall limit, `-t 06:00:00`;
- while `eav139_b1` is queued or running, cov2d's guard refuses every other ack;
- the connect is timed outside any announced wifi gap, with a fresh guard;
- exit 5's `STOP-COV2D.txt` goes to cov2d and the director verbatim at the fetch, and the files are left in place
  until cov2d records them.

## 6. Wall, cap and charge

The rates, each with its source. #622 found no measured wall for the A1 and A2 dumps, so the ROOT reads are priced
from analogues: other programs reading the same files or the same class of file.
Search: measured wall or node-h for the `of_inputs_5d.npz` dump, the universe-bank dump and the 5D, lateral and 5B event loops, over every `LEDGER.tsv`/`LEDGER.psv` under `docs/orchestration/state/`, the FD-*, S1-, MP-1, RE-1 and CT reports, the `state/s5p` meter records and `nd-unfolding/CORRECTED_UQ_PRODUCTION_STATUS.md` @ c7c3ab21
- **The detector dump of `…_bkgaware.root`:** job 58947238 ran **39 min** before its own alignment guard refused it
  (`state/s5p/campaign-state.json`, "ran 39 min"). That guard runs after the read. The job was on a shared node, and
  the meter charged 0.1524 node-h. Job 58953705 was charged 0.1576 node-h; its wall isn't recorded.
- **An `nn_dump` of a 5B merged file:** 7:12 (`FD-CT-5B-REPORT.md:86`).
- **The copy and re-hash passes:**
  - priced at about 0.5 GB/s, the rate RE2 states for a re-hash on Lustre (`2d-closeout/stageF/methods/re2/RE2-DECLARATION-B.md:276`);
  - this is slower than the 1.3–1.5 GB/s RE2 cites for its staging reads and writes (`:341`), and slower than the
    1.07 GB/s O_NOATIME hash read measured on dtn01 (inventory).

| step | estimate at those rates | at half rate |
|---|---:|---:|
| copy (0.016 GB) | < 1 min | < 1 min |
| A1: MEFHC first (analogue 7:12); universes_full only if MEFHC fails C-NULL (analogue 39 min) | 7–46 min | 14–92 min |
| A2: the `…_bkgaware.root` read (analogue 39 min), plus 71.58 GB × 4 passes (copy read and write, the same-fd re-hash, the post-publish re-hash) at 0.5 GB/s ≈ 9.5 min | 49 min | 97 min |
| A3: the `…_bkgaware.root` read (analogue 39 min), plus 2.13 GB × 4 passes | 40 min | 80 min |
| size, check, pre-flight | ≈ 3 min | ≈ 6 min |
| **total** | **≈ 1.7–2.3 h** | **≈ 3.3–4.6 h** |

**The limit:** `--time 06:00:00`, which is 1.3 × the half-rate worst case. It is one exclusive regular CPU node, so the
cap is 6.0 node-h and the expected charge is ≈ 2.3. The m3246 CPU balance was 142.3 on 11-30.

**The measured post-publication re-hash time** goes into the receipt: the `seconds` in each step's row of `steps.json`.

## 7. Residuals (each ruled; none needs a code change)

1. **The ruled residual class** (the director, read 3): a race between a check and the next syscall that needs a
   concurrent writer under our own named output dirs or in the omnifile's path. Its instances are in the appendix of
   `receipts/part2-code/reads/read3/DISPOSITIONS.txt`, plus instance 6′:
   - V-e: cleanup after a failed `close()`, with no live fd.

   The mitigations:
   - the eav139_ quiet window;
   - cov2d's guard;
   - the in-run identity checks;
   - for this binding, the fresh namespace, which only this job writes.
2. **The MC_npip gap.** Each receipt records `npip_as_read`.
3. **The ctime-tick limit.**
4. **V-b** (a directory first seen at a ROOT check is not retained). It needs a writer at cov2d's listed path. It is
   mitigated by cov2d's guard and by P1.
5. **V-d** (rollback skipping on EIO). It needs an I/O fault, and the harm is misleading text. The driver treats an
   exit 1 as outputs unknown and lists NS first.
6. **V-f** (receipt provenance), under ruling 3. The driver checks each receipt's digest against the producing step's
   stdout, and checks the receipt's own sha before it is consumed.
7. **A writer in cov2d's namespace** between P1 and the open (the pre-flight's own window).

## 8. What happens after

- The fetched receipts are committed before they are read.
- C-SIZE's result is size's stdout.
- The v2 products' use in A5 and later is a later binding.
- **On any STOP:** the lines go to cov2d and the director at once, and nothing on NERSC is touched until they rule.

## 9. Rulings this binding carries (all 2026-12-01/02)

**The director:**
- one residual class;
- the binding split;
- the in-job pre-flight, with a lstat of all 36 paths and a refusal on a symlink;
- KILL_RULE "failure";
- runtime pins from the tool's own npz receipt;
- exit 5, loud and routed;
- setup errors count as kills (run 9 re-classified);
- P_FENCE_NPZ_OFF etc., killed by tests added after run 9;
- no code fix round after the scoped verification: V-a/c/g/j go to the pre-flight, and V-b/d/e/f are residuals;
- scope (a);
- the wall from measured rates.

**cov2d:**
- the read terms;
- the probe carryover;
- the fail-closed STOP after each invocation;
- the per-invocation names and counts;
- the sha check of the CFS copy, in binding 2.

**CANNOT AUTHORIZE:** any connect or run without the director's GO, a separate cert check and a fresh cov2d ack.
