# laterals139 stage 1: re-pair the ten lateral backgrounds to their 139.57 npz

Lane ibu-chi. Plan approved by the director on 2026-12-15 (two stages; the arrays-a wrapper stays untouched, because
C-SAMECODE identity with §8 run 3 is the reason for this route).

## Why a stage 1

The laterals' DEF 139 inputs are binding 2's ten `lat_<E>_v2.npz` (EAVAIL139-BINDING-2.md §1). Each endpoint's
background dump `lat_<E>_bkg.npz` is unchanged by the patch, but its `meta.npz_sha256` still names the 135 dump it was
cut with, so every `s5p_numerics.py` pin refuses it. binding-u1's `eavail139_bkg_rebind.py` (blob `2398410e…`, the
digest every `config-ub-lane*.json` records) re-pairs it, with the arrays byte-identical.

The output digest cannot be predicted: `np.savez_compressed` writes zip member timestamps. The wrapper's
reference-free C-INPUT pins every read from a committed manifest *before* it runs. So stage 1 runs the rebind on
Perlmutter, and stage 2 (the arrays-a laterals139 class) pins each rebound background from **stage 1's fetched
SHA256SUMS and run.json, never from a prediction**.

## What runs

ONE job, `ensrbd_lat`. It uses one GPU node of `m3246_g` at QOS debug with a 00:30:00 limit (at most 0.5 node-h). It
runs `rebind_139.py --pass run` over the table's ten endpoints, in order. Each endpoint gets a subprocess
`python3 -I -B <clone>/eavail139_bkg_rebind.py …`, and the driver then checks the result:
- the tool exited 0, and its one JSON line names exactly this endpoint's inputs and output;
- the output, re-hashed by the driver, equals the tool's `out_sha256`;
- when re-opened, the output holds exactly `bkg_reco, bkg_w, bkg_nd, meta`, and its meta pairs it with the patched npz
  (`npz_sha256`), the original background (`eavail139_rebound_from`) and the tool blob (`eavail139_rebind_code_sha256`).

The first failure stops the run, and `run.json` is written LAST. Everything is written under a NEW PW,
`/pscratch/sd/j/josephrb/ensemble-rebind139-<UTC>/`. No input is opened on the login node: the preflight only lstats
the inputs.

The inputs (`tables/rebind139.json`, built by `make_rebind_table.py` from committed receipts only):

| endpoints | v2 npz admitted by | background |
|---|---|---|
| 8 bands (BeamAngleX_0, BeamAngleY_0/1, MuonResolution_0/1, MINERvA_0/1: binding-2 prod; BeamAngleX_1: pilot 2) | the job's C-EXACT and check at rc 0, plus its SHA256SUMS row | the job's consume-bkg read-back = SHA256SUMS row |
| MINOS_0, MINOS_1 | C-EXACT DIFFER (rc 3), released by ERRATUM §10.11: the ledger's last row is RELEASED, and the release-phase pins-check (MINOS_1 release, MINOS_0 rerun) verified that file at that digest | consume-bkg read-back |

The MINOS release ledger is the approval authority for those two bands (ERRATUM §10.11). The table binds the ledger's
last row and the pins-check, not the ratio evidence the row cites. A consume record binds the source path and its
read-back digest; it carries no destination path. Each background's path is the binding-2 output dir, and the job
reads it at its pin (the driver's own pinned read, then the tool's), so a wrong file at that path refuses.

Each source dump must be the laterals' 135 task line's `--expect-npz-sha256` (`state/s5p/s3-latunfold-tasks.tsv`
lines 2–11), which makes it the dump the 135 class unfolded. No path read or written lies under the fence's 36 cov2d
protected paths.

## The launch package

Derived from arrays-a's fleet-ported connect. binding-u1's own connect tooling is laptop-only (pmset, ioreg,
caffeinate), so it is not used.

| file | what |
|---|---|
| `connect_rebind.sh` | `connect_arrays_a.sh` with only the modes, scripts, pins, PW names, OUT root and blinding rows changed. `connect-vs-arrays-a.diff` is the whole difference (a test regenerates it). Generator: `mk_connect.py`. |
| `login_rebind.sh` | glue plus `verify-arrays-20261211/login_verify.sh` lines 56–100, 257–275 (VDIR→PW), 301–319 and 325–376, all VERBATIM (generator `mk_login.py`; a test compares them). Its `SB=(…)` line is `login_arrays_a.sh:279` verbatim; it asks for `-q debug` and reads back `debug` or `gpu_debug`. |
| `sbatch_rebind.sh` | the job: its own scontrol record (exactly one, each checked key exactly once) must show JobId this job, Account m3246_g, QOS **exactly** debug or gpu_debug, NumNodes 1 or 1-1, TresPerNode gres/gpu:4 and AllocTRES with exactly one gres/gpu=4. These fields come from real records: arrays-a's debug job 62989600 (`arrays-a-run-20261211/fetch-20261211T024754Z/s.out` lines 5 and 101). The clone must be clean at M; the bound blobs must match; the interpreter must be 3.11 and import numpy under an empty environment |
| `rebind_139.py` | the driver: preflight (login) and run (job) |
| `fetch_rebind.sh` | read-only: sacct, the logs, run.json, SHA256SUMS, records and per-endpoint tool output; each npz is listed by digest only |
| `fill_rebind_pins.py` | fills the login's BOUND block (driver, job script, table, tool, fence) and TSPEC, plus the connect's SL/SF pins; `--check` fails on drift |
| `u1-pins.sha256` | every top-level binding-u1 file except its prose `.md`. `test_rebind139.U1Untouched` holds them byte-identical (the director's condition). |

Registered ACTIVE in `docs/orchestration/login-pins.txt` and in `fleet-power/test_portability.py` P_LAUNCHERS.

## Commands (each needs the director's GO for the launcher sha, inside cov2d's window for family `ensrbd_lat`)

    bash connect_rebind.sh <launcher sha> <cov2d token> run <M> --check-only
    bash connect_rebind.sh <launcher sha> <cov2d token> run <M>
    bash connect_rebind.sh <launcher sha> <cov2d token> fetch ensemble-rebind139-<UTC>

The OUT goes to `~/ibu-chi-data/laterals139-rebind/<mode>-<UTC>/` and is committed before it is read.

Perlmutter maintenance (ops, 2026-12-15): DOWN 16T14:00Z → 17T06:00Z, and the key ends at 16T16:52Z. Stage 1
therefore runs after 17T06:00Z and the key renewal. The stage-2 PR:head is then the stage-1 fetch + 10 h.

## Tests

    python3 -B -m unittest discover -s tests -p 'test_*.py'

The tests cover:
- the table regenerates byte for byte at its commit, and each refusal fires on a planted record;
- the driver runs U-B's real tool on ten synthetic endpoints;
- each refusal leaves no `run.json`;
- the scripts: the diff, the verbatim ranges, the SB line, and the QOS self-check (debug and gpu_debug pass; regular,
  gpu_regular and debug_preempt stop);
- the login's early refusals and the fetch;
- the pins.

## Stage 2's admission of this stage's outputs

The fetch only reports. It exits 0 even when the job is pending or failed, and it never decides. Stage 2's table
generator must refuse unless the committed fetch shows all of the following:
- the job in `rebind.jobid` at sacct `COMPLETED 0:0`;
- `out/run.json` with verdict PASS, `wrapper_head` = M, `tool_sha256` = 2398410e and `table_sha256` = this table;
- for each of the ten endpoints, the same path, size and digest in `run.json`, `SHA256SUMS`, `records/<E>.json`,
  the tool's `rebind.out` and the fetch's MANIFEST rows.

Only then are the ten digests pinned. The patched inputs keep their binding-2 admission (above, including the MINOS
erratum).

## U-B's bytes, and what is DECLARED

The director asked for a test that the rebind reproduces U-B 2e's rebind bytes on one endpoint. No U-B artifact
exists for these inputs: U-B rebound C_resp backgrounds, not laterals. File bytes are not a stable target anyway:
np.savez_compressed writes zip member timestamps from the clock, and the deflate stream can depend on the zlib
build. So the job checks the *content* in place. The output's three arrays must equal the pinned background's (dtype,
shape and bytes). Its meta must be exactly the background's meta with `npz_sha256`, `eavail139_rebound_from` and
`eavail139_rebind_code_sha256` set, which is U-B's form, since the tool records its own blob digest. run.json records
the Python, numpy and zlib versions. A test (`Driver.test_two_runs_give_the_same_arrays_and_meta_only_the_zip_timestamps_may_differ`)
shows that two independent runs give identical zip members and decompressed bytes.

DECLARED (stage 2): the laterals139 members are **reference-free**. No matched 139 lateral *unfold* reference exists
to compare them to. They are admitted on:
- C-SAMECODE with §8 run 3 (wrapper code shas equal);
- C-INPUT pins from two sources: the rebound backgrounds from this stage's fetch (above), and the patched inputs
  from binding 2's admission evidence, including the MINOS erratum.

## Read 1

`reads/read1-7ef8a342-codex-school/`: NOT GO-READY (1 BLOCKER, 7 MAJOR, 12 MINOR); dispositions in `response.txt`.

## Mutant runs

`mutant-runs/20261216-7a97573e/`: the full set at 7a97573e killed 69 of 72. The two kills by ERROR lines only were read; both are real. The three survivors were test gaps. Commit 4dbe5117 adds one test for each, and a run of those three alone killed 3 of 3, for a total of 72 of 72. The details are in that directory's README.txt.
