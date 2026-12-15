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
| `sbatch_rebind.sh` | the job: its own scontrol record must show Account m3246_g, QOS **exactly** debug or gpu_debug, one node and a GPU TRES; the clone must be clean at M; the bound blobs must match; the interpreter must be 3.11 and import numpy under an empty environment |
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

## U-B's bytes, and what is DECLARED

The director asked for a test that the rebind reproduces U-B 2e's rebind bytes on one endpoint. That is not possible
byte for byte: the zip timestamps differ on every run. What *is* reproducible is tested
(`Driver.test_two_runs_give_the_same_arrays_and_meta_only_the_zip_timestamps_may_differ`): two independent runs give
the same zip members with the same decompressed bytes. The arrays are the input's, bit for bit, and the meta is the
input's with the three rebind fields set. Because the tool records its own blob digest, a run from a clone at M
writes U-B's meta form exactly.

DECLARED (stage 2): the laterals139 members are **reference-free**. No 139 lateral reference exists to compare them
to. Their admission rests on C-SAMECODE with §8 run 3 (wrapper code shas equal) and on C-INPUT pins from the stage-1
fetch.
