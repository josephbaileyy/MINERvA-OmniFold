# Native NuWro on CH at DEF 139

**Status, 2026-12-22: built and tested locally. Nothing submitted yet.**

**Any DEF 139 value committed here is preliminary and not released.**

The generator comparison's `gnat` record compares NuWro run on CH itself with carbon plus hydrogen added by hand. The added pieces are
rebuilt at DEF 139 (E_avail with the 139.57 MeV pion mass) by `gencmp139-20261222` and `gencmpH139-20261222`. This package rebuilds the
native sample, `nuwro_CHnative`, in the same 8 variants.

**It starts from the event files, not the flat files.** NuWro's E_avail is fixed when its events are flattened, and a flat file keeps no
pion count, so a 135 flat file cannot be converted afterwards. The 138 event files are on scratch only, and scratch may purge them from
2026-12-27T20:45Z.

## Rules fixed before the run

Every comparison with a 135 record is bit for bit. A failure stops everything after it, and nothing at 139 runs until all of 135 passes.

1. **Copies.** The 138 flat files and the 135 rebuild's 8 arrays must have their recorded sha256. **The event files have no recorded
   digest: they are checked by size only**, against the listing of 2026-12-22T06:57Z, until rule 2.
2. **Flattening at 135.** The 135 macro on each event file must give its pinned flat file in all 12 branches and the event total. This is
   what identifies the event file. All 138 are checked, and every file that fails is named.
3. **Arrays at 135.** All 8 variants must equal the 135 rebuild's own.
4. **Flattening at 139.** Only E_avail may differ from 135, and only by a whole number of charged pions times 0.00457 GeV (to 1e-6 of a pion).

**What has no check at 139:** no earlier native product at 139 exists. The 139 arrays rest on rules 1 to 4 and on the driver's own
event-alignment test.

## Steps

1. **Submit** (NERSC: one connect): `bash connect_gencmpN139.sh <sha> <token> submit --check-only`, then the same without
   `--check-only`. It writes the code into one new folder `/pscratch/sd/j/josephrb/gencmpN139-<UTC>` (no clone), checks that all 33 pinned
   inputs and 284 native files exist, and submits ONE job, named `gencmpn139`.
2. **Fetch** after the job ends (one read-only connect, its own window): the same with `fetch gencmpN139-<UTC>`. No npz is printed.
3. **Commit each OUT** under `receipts/` before reading it.
4. **Copy home** `out/` in a third window, with a `copyhome-20261222` set. That set is not written yet.

## Limits for the GO

| | |
|---|---|
| job | one debug node, `m3246_g`, 30 minutes at most (0.5 node-h); uses no GPU |
| expected time | about 6 minutes for the two rebuilds (EST: the 135 run of this sample and two others took 158 s in all), plus copying 2.9 GB and two rounds of 138 flattenings, 20 at a time, which are untimed until the hydrogen job's log is read |
| scratch | about 3.2 GB and 1,200 files, all in the new folder; 2.9 GB of it is the staged copies |
| source files | read without changing their access times |

## Not tested here

There is no ROOT on this machine. The steps ran end to end through the unchanged driver on synthetic events, in the driver tests' fake
ROOT. The macro itself and the reading of the two flux histograms were stubbed, so the job's own 135 controls are their first real test.

## Files

`mk_gencmpN139.py` writes `NATIVE.sha256`, `NATIVE-RAW.sizes`, `REF135-N.json`, `INPUTS-N139.sha256`, `submit_remote.sh` and the launcher
from the committed 135 records, the hydrogen submit's receipt and the hydrogen package's code; `--check` compares them. `job.sh` and
`nat139.py` run on the node, with `hyd139.py` for the driver's set-up. Tests: `python3 -B tests/test_gencmpN139.py` (needs numpy).

**Cannot authorize:** a connect, a job, or any claim.
