# Test C6a: a first look at neutrons and the electromagnetic calorimeter (c6a-20261226)

**State, 2026-12-31: written and tested here with made-up events. Nothing has run at NERSC, and this folder starts nothing.**

- **Question** (science's test C6a): would a wrong visible energy of neutrons, or in the electromagnetic calorimeter (ECAL), make our counts possible? This package makes only the simulated events' extra columns for it. It draws no conclusion.
- **Bound rules:** `FIRST-LOOK-RULES.md` 1272afabf93a8cc4f93cab0af2335cd1514c9f876189d3f31f3f5d05b5d10747 and `C6A-INTERFACE.md` e8776bb81e9a843268a635178bcae9cb0014501c9e4125a0270fededf1561d98, both in science's folder on the director's computer.
- **CANNOT AUTHORIZE:** a connection, a job, the opening of the event file, or a reading.

## What it does

One job on one CPU node (m5425) runs MINERvA's event program over all 12 playlists of the simulation, with extra columns for the selected events. No measured event is read: the program opens the first measured file at its start and looks up the measured exposure, as it always does, but the loop over measured events is skipped.

1. It checks the sent files, MINERvA's six pinned sources, all 24 playlist lists and every file in them, and the files behind the neutron weights. It makes its own parameter folder (next section).
2. It compiles the event program: the production version that made the existing event file, plus `src/`. **If that fails, the log says "not compiled", no event has been read, and `out/` is empty.**
3. It runs playlist 1L, the smallest, alone, with checks 1 to 3. If one fails, the other 11 don't start.
4. The other 11 run side by side, each with its own checks. Then one file, `out/c6a-columns.npz`, and its receipt, `out/c6a-receipt.json`.

| check | what has to hold |
|---|---|
| 1 | the same events in the same order as in the existing event files, all five variables bit for bit, and the event weights equal up to one common factor, to 1e-6 |
| 2 | the nine parts of the tracker's and of the ECAL's recoil energy add up to the total, to 1e-6 |
| 3 | the same for the ten parts of the calorimeters' response, in total and in the ECAL, and for the three proton parts |

**An unset energy (-9999) in the files:** in the nine and ten parts it counts as 0. In the tracker's or the ECAL's total it stays, because the existing event files' E_avail contains it and check 1 wants the same value. The shares of neutrons and ECAL mean nothing for such an event. The receipt gives their number ("with an unset recoil total"), and science's program stops if shares outside 0 to 1 have more than 0.1% of the weight.

**What check 1 can't see:** the event files carry no event numbers, so two events with the same five variables could be exchanged. The absolute exposure isn't tested, only one common factor for each file.

The log shows pass or fail, counts, average weights, and largest deviations, never an event.

## The protected flux file

The event program's library reads a flux file from its installed parameter folder. That file is protected: its access time mustn't move. So the job never lets the program use the installed folder:

- `py/private_params.py` makes `<PW>/MParamFiles`: links to everything in the installed folder, and a copy of the flux file only. It reads the original with `O_NOATIME`; if that is refused, the job stops. The copy must have the pinned sha256. The function is the reviewed one of `nd-unfolding/moved_pass/run_moved.py`.
- `MPARAMFILESROOT` and `MPARAMFILES` point there for all 12 playlists. They are set after `setup_salloc_env.sh`, which sets them too, and looked at again before each playlist.
- The original's times are written to the log before and after, also after a step that failed. If they moved, the job fails and says "tell cov2d", and there is no list of products. Another job that reads the original meanwhile gives the same stop.
- If Slurm cuts the job off at its time limit, the second look is missing. The times from before are then in the log and in `<PW>/flux-times.json`.

## Columns

As in `C6A-INTERFACE.md`: `x5`, `q0`, `A_low|mid|high|ecal`, `P_low|mid|high|ecal`, `P`, `G_up`, `G_down`, `vtx_z`, for signal and background. `src/event/C6aColumns.h` defines each one.

**Two optional columns, not used by C6a:** `W_total` (MINERvA's own correction of the neutrons' total cross section, `GeantNeutronCVReweighter`) and `KE_n` (true kinetic energy of the fastest neutron that leaves the nucleus). If one has a value that can't be right, only that column is left out; the receipt's field "optional columns" names those that are in.
`W_channel` is **not** in: its input files aren't in the recorded list of MINERvA's files at NERSC, and its class can stop the whole program.

**Which events:** the existing signal file was made with the filter from before commit 07c18aee0 (`--rows legacy` in `nd-unfolding/eavail139_patch.py`), the background file with today's. `py/c6a_columns.py` does the same; with today's filter for both, check 1 would fail.

## Files

| file | what it is |
|---|---|
| `src/event/C6aColumns.h`, `src/runEventLoopOmniFold-c6a.patch` | the columns, and the change to the event program. Without the switch `MNV101_C6A` the program writes the same file as before |
| `py/c6a_columns.py` | filter, checks 1 to 3, and the file and its receipt |
| `py/private_params.py` | the private parameter folder, and the look at the original's times |
| `launch/job.sh` | the job |
| `launch/submit_remote.sh`, `connect_c6a.sh` | generated by `mk_c6a.py` from feat139's login step and truew139's launcher; `mk_c6a.py` lists every edit |
| `launch/fetch_remote.sh`, `results_remote.sh`, `unpack_c6a.py` | the logs; the event file; unpacking at home |
| `test/` | tests; `test/prod/` holds the two production sources that are in git, for the tests only |

## Steps, each one connection on its own signed line, `--check-only` first

1. `bash connect_c6a.sh <sha> <token> submit`: a new folder `/pscratch/sd/j/josephrb/c6a-<UTC>`, the files, one job.
2. `bash connect_c6a.sh <sha> <token> fetch <folder name>`: after the job has ended, however it ended: Slurm's record, the log, the list of products and all sizes. Goes to `/home/agent/ibu-chi-data/c6a/`.
3. `bash connect_c6a.sh <sha> <token> results <folder name> <sha256 of products.sha256, from step 2>`: only if the job is COMPLETED. Sends the event file and its receipt in one tar to `/home/agent/ibu-chi-data/c6a-closed/`. The launcher refuses unless that folder is on the closed list and 30.7 GB are free.
   Then `python3 -I -B <full path>/unpack_c6a.py <OUT>`. It prints names, sums, and PASS or REFUSED. Only science's programs open the file, each on the director's signed reading.

If the connection breaks during step 1 (ssh returns 255, or no line `SUBMITTED` comes back), the job may still exist. Look for `c6a` before anything else, on its own signed line. A failed job isn't repeated.

## Why the 139.57 MeV files serve for check 1

`C6A-INTERFACE.md` names the two files that science compares with at home: `of_inputs_5d.npz` (07fccc1a) and `bkg_dump.npz` (2addac8f). The job at NERSC reads the 139.57 MeV files instead (3fcf34c2 and d1ea28f5, `inputs.sha256`). What check 1 uses is the same in both, bit for bit:

- **Signal:** `MCreco`, `pass_reco`, and `w_reco` passed the comparison C-NULL when 3fcf34c2 was made from 07fccc1a. Only the true available energy and `denom_nd` changed (`docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/READOUT.txt`, entry A1).
- **Background:** `bkg_reco` and `bkg_w` have the same shape, type, and sha256 in both files, 621,547 rows (`docs/orchestration/state/v2-20261130/bkg-same-events-20261223/receipts/`, the two files `s.out.txt`).

## Time, size, room

- **Time:** about 1.7 hours expected, from October's runs of the same program (playlist 1A: 5,242 s on one core; the 11 run side by side). **Limit 2:50, at most 3 node-hours** (the director raised the cap on 2026-12-26). A job that is cut off keeps its finished playlists in `roots/` and `out/`, but it can't go on from there;
  the longer limit was chosen instead of two jobs because it needs no new code.
- **Memory:** at most 14.7 GB for each playlist in October.
- **Event file:** about 3.4 GB: 20 numbers of 8 bytes for each of 20,498,013 selected signal events (`docs/orchestration/state/q0-study-20261124/PLAN.md`) and roughly 0.6 million background events. The results step refuses above 5 GB.
- **Scratch:** about 17 GB expected; the login step wants 50 GiB and 3,000 files free.
  - October's 12 ROOT files of the same program have 4.84 GB in all (`docs/orchestration/state/measurement-paper/5d-community-20261024/FD-CT-5B-DECLARATION.md`, line 131).
  - The new columns add at most 5.5 GB for the signal: 21 numbers of 8 bytes in 32,849,103 rows, without compression. The background's rows that aren't selected come on top; their number isn't on record here.
  - The event file is there twice, as parts and joined: 6.8 GB.
  - The folder stays until its removal has a signed line of its own.

## Tests

With Python 3.10, numpy 2.2.6, uproot 5.6.9 and awkward 2.8.11 (NERSC's versions; there it is Python 3.10.19), and g++:

```
nice -n 19 python3 -B test/test_cpp.py
nice -n 19 python3 -B test/test_c6a_columns.py            # 17 tests, about a minute
nice -n 19 python3 -B test/test_job.py Passes Stops Flux  # 21 tests: job.sh itself, only MINERvA's software replaced
nice -n 19 python3 -B test/test_launch.py Chain Refuses   # 6 tests: submit, job, logs, event file, unpacking
nice -n 19 python3 -B test/test_connect.py                # inside the repository: the launcher's gates, the generated files
nice -n 19 python3 -B test/faults.py                      # 36 deliberate faults, a few minutes
nice -n 19 python3 -B test/faults_flux.py                 # 13 deliberate faults around the protected flux file
```

All 13 faults around the flux file are found, among them each of the two variables left at the installed folder.

35 of the 36 faults in the Python part are found. The one left accepts several places in the existing file for check 1; it changes nothing, because the comparison of the weights then fails anyway. The faults are only in the Python part; the C++ part has its own test.

**Not tested:** the event program with MINERvA's software, which isn't on this computer. The first real compile is step 2 of the job. `W_total`'s call was compiled against MINERvA's own reweighter header (MAT-MINERvA `50d7631416d1c93edd4db6886a2ca29da64fee60`, the version recorded at NERSC), with stand-ins for the rest.
