# Copying pinned files home from NERSC, read-only (limitation-resolver, 2026-12-22)

One launcher, thirteen sets of files. Each run makes one connect, checks every file against its pinned sha256 and size (138 files of `native`: size only), and sends one tar
only if all of them pass (`dnrepeat` and `run5a` may go without a file that is no longer there, see below). It writes, submits and deletes nothing on NERSC, and its reads leave the access times unchanged. Each finished copy has a receipt under `receipts/`, landed after the copy.

| set | files | size | what for |
|---|---|---|---|
| `gencmp <PW name> <sha256 of its out.sha256>` | 33 arrays, `rebuild.json`, `out.sha256` | ~53 MB | Table IV and the generator comparisons at 139 |
| `gencmpH <PW name> <sha256 of its out.sha256>` | up to 41 and `out.sha256` | ~60 MB (EST) | the hydrogen half of those comparisons (`../gencmpH139-20261222/`) |
| `gencmpN <PW name> <sha256 of its out.sha256>` | up to 20 and `out.sha256` | ~28 MB (EST) | the native NuWro-on-CH sample (`../gencmpN139-20261222/`) |
| `native` | 276 | 2.90 GB | a fallback for the inputs of `../gencmpN139-20261222/`. **Closed, not run:** that job was fetched and verified on 2026-12-22 |
| `ms139` | 36 | 5.9 MB | the class verify of the 139 model-spread unfolds |
| `closure` | 224 | ~290 MB | tier3-design's closure study (135 MeV); all 224 or none |
| `central` | 3 | 1.35 GB | v2's central member: its weight per event, the kinematics table in the same row order, and its union histogram |
| `ptruth` | 4 | 0.86 MB | the DEF 139 truths for the whole run and its three periods, which the sixteen cells need for the run-period uncertainty |
| `carbon135` | 5 | 7.9 MB | the 135 rebuild's NuWro-on-carbon seed variants (`nuwro_C12_ana_s202611011` to `015`), so that gnat's agreement test can reproduce its 135 answer in the analysis definitions |
| `dnrepeat` | 2 | 0.11 MB | `D_N.npz` for the IBU replay, and the repeat run of v2's central product for its class report. That one has the same name as the main run's file in `run5a`, so keep the folders |
| `run5a` | 5 | under 2 MB (EST) | the 139 run-period readout: the main run of v2's central product and `playlist_term.npz`, which it cannot run without; and version 1's `s1_assembly.npz`, `cresp.npz` and Tune v1 prediction, to check it on version 1's inputs |
| `period2d` | 36 | not recorded; 500 MB limit | the 2D unfolds by run period (three periods; seeds 42 and 43 and ten replicas each), for the audit of the run-period uncertainty |
| `pool` | 6 | 1.60 GB | the neutrino-direction arrays `pool_b0..5.npy` that the Table IV job reads; last access on record 2026-10-22, so scratch may purge them |

**The 138 event files in `native` (`nuwro.root`) are checked by size only.** No record holds their sha256, so a wrong file of the right
size would pass. The copy logs each one's sha256 as read on NERSC, and `unpack.py` requires the same bytes at home; that shows the
transfer was exact, not that the file is the right one. What would show it is the 135 macro reproducing the pinned flat file beside it
(`../gencmpN139-20261222/`, rule 2). Until then, call them unverified. The 138 flat files beside them are checked by sha256.

`central` and `ptruth` are inputs only. No projected value may be computed from them before the projection declaration is bound and its own GO exists.

**If a `pool` file is already gone**, nothing is sent and the log names it. It is not replaced: the remake is the MP-5 job's first step
(`measurement-paper/phase1/mp5/mp5_tune.py`), and needs its own decision.

**`dnrepeat` and `run5a` may come home incomplete.** A file that is no longer on scratch is logged as `MISSING`, the others are still sent, and both the copy and
`unpack.py` exit 4. A file that is there but differs from its pin still stops the whole set. `playlist_term.npz` and the 36 files of `period2d` are checked by sha256 only, because no
record found holds their sizes.

**`period2d` is all or nothing.** The script first logs every size (`SIZE`) and their total, and names every missing file. If any file is missing or the total
is over 500 MB, it stops before reading any of them.

**Where the pins come from:** committed records, read by `mk_copyhome.py` (`--check` fails if a generated file differs). `gencmp` is the
exception: the job still has to write its files. They are pinned by the job's own `out.sha256`, whose sha256 the job's fetch
(`../gencmp139-20261222/`) prints; that number goes on the command line and in the GO. `gencmpH` and `gencmpN` work the same way, with one difference: their `out.sha256` is the
whole list, with no fixed count, because the job may skip GENIE's 135 step or stop early. Read the fetch before asking for the copy.

**To run** (each set needs its own GO and cov2d window):

```
bash connect_copyhome.sh <launcher sha256> <token> ms139 --check-only
bash connect_copyhome.sh <launcher sha256> <token> ms139
bash connect_copyhome.sh <launcher sha256> <token> gencmp gencmp139-<UTC> <sha256> [--check-only]
```

The output goes to `/Users/josephbailey/ibu-chi-data/copyhome/<set>-<UTC>/`. `s.out` is the tar and stays on disk. `s.err` is the log:
commit it with the tar's sha256 and the small receipts before reading it. Then unpack:

```
python3 -I -B unpack.py ms139 <OUT>/s.out <new directory>
python3 -I -B unpack.py native|dnrepeat|run5a <OUT>/s.out <new directory> <OUT>/s.err
```

`unpack.py` checks the whole set again before it writes anything, and it refuses links, extra files and missing files.

**Limits:** the remote command stops after 25 minutes (`central`, `pool` and `native`: 55), and the key must have 45 minutes left (`central`, `pool` and `native`: 75).

**Tests:** `python3 -B tests/test_copyhome.py`: the remote script on synthetic files, the unpacker, and the launcher's gates.
