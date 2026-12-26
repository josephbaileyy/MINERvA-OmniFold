# Copying pinned files home from NERSC, read-only (limitation-resolver, 2026-12-22)

One launcher and twenty-five sets of files from scratch, a second launcher for two archives on tape, and a third for the results of small139 and purity139 (last two sections). Each run of the first makes one connect, checks every file against its pinned sha256 and size (138 files of `native`: size only), and sends one tar
only if all of them pass (`dnrepeat`, `run5a` and `jan4` may go without a file that is no longer there, see below). It writes, submits and deletes nothing on NERSC, and its reads leave the access times unchanged. Each finished copy has a receipt under `receipts/`, landed after the copy.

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
| `v2members` | 630 | 234 MB | the members of version 2's ensemble that exist so far: batch 1 of the statistical replicas (50), the universes (175), the seeds (80) and the laterals (10). Two files each, the product and the union histogram |
| `v1replay` | 3 | 1.74 GB | version 1's `weights.npz`, `constants.npz` and `constants.json`: the projection code must reproduce version 1 from them (control 6) before it opens any version-2 file |
| `v2added` | 28 | 10 MB | the other version-2 members that exist: C_resp's 11, and the 3 run-period centrals (**accepted, inputs only**). Two files each, the product and the union histogram |
| `u1c` | 272 | 408 MB | eavail139's accepted 2b products at 139.57 (job 62880831): 168 universes, 80 seed products and 24 background dumps. A safety copy: their first home copy was on the laptop and is not on the fleet machine |
| `order3` | 14 | 18.5 MB | the 12 generator grids at 139.57 MeV, `phi_t.npz` and `phi_t.json` of eavail139's order 3, for the ratio files of the 139.57 reruns |
| `v2b2` | 1,280 | 0.48 GB | batch 2 of version 2's statistical replicas (b51 to b690), for its assembly: two files per member, the product and the union histogram. All or none. This set and the next two have their own remote script, `fetch_v2batches.sh`, and are not in `files.tsv` |
| `v2b3` | 1,280 | 0.48 GB | the same for batch 3 (b691 to b1330) |
| `v2b4` | 1,340 | 0.50 GB | the same for batch 4 (b1331 to b2000), the last one |
| `periods139r` | 30 | 2.7 MB | the 30 run-period replicas (10 per period) with the fix of KNOWN_ISSUES 113, for version 2's run-period block: the products only. **Accepted, inputs only** |
| `tunes139` | 2 | 1.1 MB | a safety copy of the bridged truth ratios (`out/prep/bridged/`) of the GENIE v3 tunes G18 and AR23 at 139.57 MeV. The coverage test's jobs read the originals on scratch (`../tunes139-20261222/`, job 63728341). **Not for `tune-generator` or COVFIX** |
| `jan4` | 4 | 1.19 GB | the 2D weights per event (`evw2d-20261126/out/weights.npz`), for `science`; and three generator grids at 135 MeV (GENIE with MEC, NuWro, GiBUU), for note-exec. Its own section is at the end |
| `covcmp` | 9,938 | 4.5 GB | LL5D's completeness-fix reruns at 135, for the projection half of V2-COVCMP: the union histogram and the product of each of tier3-design's 4,969 members. All or none. It has its own remote script, `fetch_covcmp.sh`, and is not in `files.tsv`: its rows come from the two tables in `docs/orchestration/state/v2-20261130/v2-covcmp-20261222/projection/`. 18 files have no recorded size and are checked by sha256 alone |

**The 138 event files in `native` (`nuwro.root`) are checked by size only.** No record holds their sha256, so a wrong file of the right
size would pass. The copy logs each one's sha256 as read on NERSC, and `unpack.py` requires the same bytes at home; that shows the
transfer was exact, not that the file is the right one. What would show it is the 135 macro reproducing the pinned flat file beside it
(`../gencmpN139-20261222/`, rule 2). Until then, call them unverified. The 138 flat files beside them are checked by sha256.

`central`, `ptruth`, `v2members`, `v2b2`, `v2b3`, `v2b4`, `v2added` and `periods139r` are inputs only. No projected value may be computed from them before the projection declaration is bound and its own GO exists.

**`v2members` is all or nothing,** and every file has a pinned sha256 and size. Both come from the listing in each class's committed production fetch, and a
test compares the digests with the ones that the production jobs printed themselves. The copy doesn't replace the class verification: the assembler and its checker
use a class only through its accepted manifest and report, and refuse a file that differs from them. The per-event weights (131 MB each) stay on NERSC. Batches 2 to 4 of the
replicas (1,950 members, about 1.45 GB) are the sets `v2b2`, `v2b3` and `v2b4`. The copied files stay out of git.

**`v2b2`, `v2b3` and `v2b4` work like `v2members`:** the same two files per member, with the digests and sizes of each batch's committed production fetch. Each batch is a set of its
own with its own GO, so a problem in one doesn't hold up the others.
- **Copied is not accepted.** A batch may be copied before its class verification ends. Until it has passed, nothing may use the copied files. If it fails, the files here
  are not used; any rerun is in another folder with other digests, so it needs a new set.
- **Checks:** the generator stops unless batches 1 onward together are replicas b1, b2, … with none missing or twice. A test compares the digests with those that the
  jobs printed themselves. ens-build made its own list of the same files from the same records; batches 2 and 3 were compared with it row by row and are equal. For batch 4
  this lane ran the same program of ens-build's, and its list is equal too.
- **Batch 3's folder** is `ensemble-arraysa-setA139b3-20261222T165400Z`. The similarly named `…T164136Z` is its stopped first try, and no row may point there.

**`v2added` holds two classes with different standing.** All or nothing, and every file has the sha256 and size of its class's committed production fetch.
- **C_resp (`cresp139`, 11 members): accepted.** Its record is `../cresp-hook-20261222/out/cresp139-hook-20261222T070426Z/`, and a test compares the pins with that record's manifest.
- **Run periods (`periods139`, 3 centrals): accepted, inputs only.** The director accepted them on 22 December. The class verification passed, and so did the join with the
  30 reruns (33 of 33 members, `class-join-139-20261222/`). The class's 30 old replicas stay on NERSC: they lack the fix of KNOWN_ISSUES 113 and are superseded by the set `periods139r`.
- **Who reads them:** `v2_cresp.py` and `v2_run_periods.py` read the products, and `v2_projection.py` reads the products and the union histograms. The 5A program
  (`v2_period_offsets.py`) reads none of these members. None of these four reads the members' per-event weights, so those stay on NERSC.

**`periods139r` is all or nothing.** The class is accepted (the director, 22 December), so its label is "accepted, inputs only": no version 2 value may be computed from the files
before the GO for the first number.
- **Pins:** paths and digests come from the accepted class manifest (`class-reports-139-20261222/periods139r-replicas/class-manifest.tsv`), sizes from the committed production
  fetch. The generator stops if the two differ on any file, and a test finds the same digests in the jobs' own output.
- **Products only:** `v2_run_periods.py` opens no other file of these members, and `v2_projection.py` opens only the three centrals, which are in `v2added`. The replicas' union
  histograms stay on NERSC.
- **To find the files,** `parts.replicas.root` in `v2_run_periods.py`'s inputs file is the folder `ensemble-arraysa-periods139r-20261222T215543Z` below `unpacked`.

**`tunes139` is all or nothing.** Digests and sizes come from the job's committed END fetch; the generator stops unless the job's list of outputs, its log and its own
record give the same digest for each file. The files compare two GENIE truths and hold no measured value. By the director's ruling of 22 December, neither goes to the
`tune-generator` lane or COVFIX without a new ruling.

**`u1c` is all or nothing,** and every file has a pinned sha256 and size, from the manifest of its committed fetch (`fetch-uc-20261209`). The job's own step
records hold the same digests. The files were written on 2026-12-08, from 16:28Z, and last read on record by that fetch, on 2026-12-09 at 09:54Z. With the 56 days
that this project counts for scratch's purge, the earliest date is 2027-02-02T16:28Z. If the laptop's copy turns up and matches the same digests, this copy is not needed.

**`order3` is all or nothing,** and every file has a pinned sha256 and size. The two digest lists of its committed fetch (as hashed on NERSC and at
home) must agree, or the generator stops; a test finds the same digests and sizes in the job's own receipt, which lists all of them but `phi_t.json`.
(note-exec, 2026-12-22, the director's order.)
- **The analysis grid:** the ratio builder (`f0_ratio139.py`) also reads the bin edges from the analysis event file. It gets them from a 2 kB file made here, so no
  events are copied: `python3 -B mk_grid_edges.py <new file>`. The edges are those of order 3's own converter, and the program stops unless two committed records hold
  the same ones: version 1's release README (all five axes), and the two 135 MeV ratio files whose edges were read from the event file itself (all axes but q3).
  A ratio record will then name this file's sha256 as its grid, not the event file's.
- **What it does not allow:** building a ratio. The 135 control comes first, with its limits declared before it runs; and the joint-test tools write no 139.57 file
  until they check the grid's pion mass.

**`v1replay` holds version 1 only.** Its three digests are the ones that the projection's declaration names. They and the sizes stand in two records, the
input manifest of version 1's projection and the logs of the files' HPSS archive, and the generator stops if the two differ. If scratch has purged a file, nothing is
sent; the same bytes are in `/home/j/josephrb/mnv-evw5d-20261125-r2/evw5d-20261125-r2.tar` on HPSS, which would need its own step and GO.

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

**Limits:** the remote command stops after 25 minutes (`central`, `pool`, `native`, `v1replay` and `covcmp`: 55), and the key must have 45 minutes left (those five: 75).

**Tests:** `python3 -B tests/test_copyhome.py`: the remote script on synthetic files, the unpacker, and the launcher's gates.

## The tape archives: `connect_covcmptape.sh`

LL5D's original files, for control 2 of V2-COVCMP. The director's ruling COVCMP-LL5D-ORIGINALS-1222 requires each one's sha256 to be checked
after the tape read. This part needs its own GO.

```
connect_covcmptape.sh <sha256 of this file> <cov2d window token> covcmptape [--check-only]
python3 -I -B unpack_covcmptape.py <OUT>/s.out <new directory>
```

- **On NERSC:** `fetch_covcmptape.sh` lists LL5D's HPSS folder with `hsi`. Only if `toys.tar` (423,021,056 bytes) and `null_roles.tar`
  (76,614,656 bytes) are each listed once at that size does it stream both to stdout. It writes nothing on scratch, CFS or HPSS.
- **At home:** `s.out` must be exactly those two archives, at the md5s that LL5D recorded with `hsi hashcreate`. Then the 1,054 files of
  `COVCMP-ORIGINALS.tsv` are each checked by sha256 and written. The archives hold other files too: their names are read, their contents are not.
- **Not tried yet on NERSC:** `hsi -q "get - : ..."` has streamed archives there before, but not from a login node into an ssh connection. If
  `hsi` printed anything into the stream, the size or md5 check at home would refuse it.
- **Local checks:** the tests use a made-up `hsi` and made-up archives.

## The results of small139 and purity139: `connect_results139.sh` (note-exec, 2026-12-23)

**State:** written and tested before the two jobs finished; not run. Each copy needs its job's END fetch first, then cov2d's fence and window, a plan line and its own GO.

| Mode | Files | What |
|---|---|---|
| `small139` | 81 and `products.sha256` | 20 rounding repeats, the control, 40 nominal and 20 hidden-q3 closure runs (`../small139-20261222/`) |
| `purity139` | 14, `products.sha256` and `background_share.json` | 13 pseudo-experiments, the data fit and the background share (`../purity139-20261222/`) |

```
connect_results139.sh <sha256 of this file> <cov2d window token> small139 <PW name> <sha256 of products.sha256> [--check-only]
connect_results139.sh <sha256 of this file> <cov2d window token> purity139 <PW name> <sha256 of products.sha256> <sha256 of background_share.json, or none> [--check-only]
python3 -I -B unpack_results139.py small139 <OUT>/s.out <new directory> <PW name> <sha256 of products.sha256>
python3 -I -B unpack_results139.py purity139 <OUT>/s.out <new directory> <PW name> <sha256 of products.sha256> <sha256 of background_share.json, or none>
```

- **Where the digests come from:** the job's END fetch prints them, as `== FILE products.sha256 sha256=…` and `== SHARE out/background_share.json sha256=…`. They go
  into the GO and on the command line, so the script needs no change once the job has ended.
- **All or nothing:** the results' names are fixed in `fetch_results139.sh`. It sends nothing unless `products.sha256` lists exactly those names, and every file is there at its
  digest. A test compares the names with those that each job's own check expects. A job with a failed fit therefore needs a new decision, not this copy.
- **`none`** copies the 14 fits without the background share, for a job whose share step failed.
- **Size:** over 500 MB in all, it stops before it reads a result. The END fetch lists every size, so add them up before asking for the GO.
- **Copied is not opened.** Both programs hash the files and show no content. Who may open what, and when, stays as declared:
  `docs/orchestration/state/v2-20261130/closure139-20261222/DECLARATION.md` and `docs/orchestration/state/v2-20261130/purity139-20261222/RULES.md`.
  `out/data/data.npz` holds the total cross section in its record, so nobody opens it before "V2-PROJ FIRST NUMBER GO" and the director's OK. The files stay out of git.

## The 139.57 MeV event file: `connect_events139.sh` (note-exec, 2026-12-23)

**Why:** the joint generator tests (JOINT-139) need the list of test cells made again from the 139.57 MeV simulation. `nd-unfolding/joint139/cells139.py` (it comes with its own pull request) counts events for that, and
the only copy of its input is on NERSC. **State:** run once, 2026-12-23T04:44:11Z, return code 0, 1,548,458,731 bytes;
receipts in `receipts/fetch-events139-20261223T044411Z/`. Another run needs cov2d's window and its own GO.

```
connect_events139.sh <sha256 of this file> <cov2d window token> events139 [--check-only]
python3 -I -B unpack_events139.py <OUT>/s.out <new directory>
```

- **One file:** `eav139-b1-run2/out/of_inputs_5d_v2.npz`, sha256 `3fcf34c2…`, as recorded by eavail139's fetches. The sha256 is checked on NERSC before anything is sent, and again at home.
- **Size:** 1,548,458,731 bytes; the copy stops above 6 GB. The launcher also refuses unless 12 GB are free at home.
- **One copy on the disk:** `s.out` is the file itself, not a tar, and `unpack_events139.py` gives it its name with a hard link.
- **It also holds the data events.** The two programs here only hash and link it. Nobody opens it before `cells139.py` is on main:
  that program refuses every array that isn't simulation, and its test checks that.
  The file stays out of git.
- **Limits:** the remote command stops after 55 minutes, and the key must have 75 minutes left.

## 38 small files from MINERvA's archive: `connect_calib4.sh` (limitation-resolver, 2026-12-26)

**Why:** the first look at neutrons and the electromagnetic calorimeter needs MINERvA's calorimeter constants by detector part, one file for data and one for
simulation, and two files with tunings. The other 34 belong to MINERvA's own two corrections for neutrons (`NeutronInelasticReweighter.h` and
`MnvHadronReweight.cxx` in MAT-MINERvA), which may be tested later; the director wanted them in the same read. **State: run once, on 26 December.** Its receipts come to `receipts/` with the pull request of the branch `receipts/nersc-20261224-key3`.

```
connect_calib4.sh <sha256 of this file> <cov2d window token> calib4 [--check-only]
python3 -I -B unpack_calib4.py <OUT> <new directory>
```

- **Where they lie:** in no unpacked folder at NERSC, but inside the public parameter archive that `docs/orchestration/state/data-survey-20261022/` fetched to scratch
  on 22 October 2026 (2,596,125,261 bytes, sha256 `aa75e629…`): `PolyLineWeightCalorimeterConstantsBySubdet_DATA.txt`, `PolyLineWeightCalorimeterConstantsBySubdet_MC.txt`,
  `EMTunings.txt` and `CCNueCalorimetryTunning.txt` in `MParamFiles/data/Calibrations/energy_calib/`, 2,174 bytes together; and in
  `MATFluxAndReweightFiles/neutronInelasticReweight/` seven `.csv` files (`inelastic`, `nGamma`, `threeAlpha`, `BeAlpha`, `Bnp`, `Bp`, `Cnn`) and
  `minerva_neutron_cross_sections.root`, 18,513 bytes together; in `MATFluxAndReweightFiles/hadronReweight/` all 14 `.root` files, 227,193 bytes; and in
  `MATFluxAndReweightFiles/mhrwKineRenorm/` the 12 files `Renorm_Kine_Truth_MinervaME1?_v10_HD_withElastics_RwgtNeutronCV_z5991-8408_a850.root` of the FHC playlists
  (A to G and L to P), 9,163,495 bytes. 9,411,375 bytes in all. A name counts only in its own folder.
- **If the archive is gone or has another size,** the step stops before it reads anything. Scratch may have deleted it since 17 December. A new download from
  MINERvA's public release would be another step.
- **One pass:** the files are sent only if the whole archive has its recorded sha256 and each file is there once with its recorded size. Nothing is unpacked at NERSC.
- **No earlier sums exist for the 38 files themselves.** What vouches for them is the archive's sha256; the log gives theirs, and `unpack_calib4.py` checks them at home.
- **The files stay out of git** and of every public folder, and so does `s.out`. In git go the log, with names, sizes and sums, and the sha256 of `s.out`.
- **Limits:** the remote command stops after 25 minutes, and the key must have 45 minutes left.

## Four files for January: the set `jan4` (limitation-resolver, 2026-12-26)

**State: written and tested here, needs its own form, the director's signature and cov2d's window.**

| file on scratch | bytes | for |
|---|---|---|
| `evw2d-20261126/out/weights.npz` | 1,182,583,158 | `science`: the 2D weights per event, read by its programs only |
| `s5p-20260926/gen5d_fluxfix/genie_mec_xsec5d_full.npz` | 1,632,624 | note-exec: comparisons at 135 MeV |
| `s5p-20260926/gen5d_fluxfix/nuwro_cv_xsec5d_full.npz` | 1,637,412 | the same |
| `s5p-20260926/gen5d_fluxfix/gibuu_cv_xsec5d_fluxfix.npz` | 1,720,180 | the same |

- **Digests and sizes** come from the committed record of the weights run and from the archive list of the grids; the grids' sizes were read on NERSC in the block check of 25 November. A test
  compares them with a second record (`run.json`, `nd-unfolding/pv-ladder/config.json`).
- **A file that is gone is reported and the others are sent** (exit 4), because the grids are from 27 September and scratch may have purged them. Both groups are also on tape, but reading
  tape is a separate step with its own form. A file that is there but differs stops all four.
- **When:** the weights were written on 26 November, so with the 56 days that this project counts, scratch keeps them until 21 January.
- **None of the four goes into git.** They are 135 MeV files.

```
connect_copyhome.sh <sha256 of this file> <cov2d window token> jan4 [--check-only]
python3 -I -B unpack.py jan4 <OUT>/s.out <new directory> <OUT>/s.err
```
