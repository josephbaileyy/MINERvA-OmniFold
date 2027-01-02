# GiBUU carbon and hydrogen production 8

Unsigned package for compute-prep to read under additions 2 through 5. `DIFFERENCE.patch` applies to production 7 with `patch -p1`. The package binds the conditional judgment and the earlier window-reading receipt separately. It uses the frozen GiBUU v2019 transport card from `gibuu-ch-pilot-3`. Science has answered on T6 and the zero-weight rows: the card and the rule stay. The director's signature is pending.

## First step on the node

The job reads both pinned full logs and event files for fine pilot runs 3001 and 3101 with access-time updates disabled. A complete, calendar-valid normal log ending and absence of error text are required. T3 checks every energy and T4 checks every event and run number, including negative-weight rows. It records T2, T6 and signed T7 boundary moments for information where the event checks pass. An absent or changed file, invalid log or failed T3/T4 names the file in `pilot_gate.json` and exits 5 before generation. The terminal fetch includes that JSON. The package refuses none and coarse.

For both pilot and production, `limits.json` supplies the fixed acceptance limits. Carbon may have zero or one zero-weight nucleon row, or up to two in channels 35 and 36. Hydrogen requires exactly one zero-weight proton. The report counts events with zero, one and two such rows by channel. Any excess is shown separately on rejected input. The settings file cannot replace these limits.

On the new sample, all files pass T3/T4 and the target-level carbon negative-weight limit before the job builds reportable moments. Failed files remain on scratch. The final JSON has signed T6 shares by category and target, plus the same shares from the single pinned old carbon run. That old file is read without changing its access time. Its read error, if any, is informational and recorded in the JSON.

For protons within 6 fm of the centre, each carbon run, the carbon mean and the old carbon file also list energy minus mass in steps of 10 MeV, by protons and by signed cross section (an event counts once per line). If the total weight is zero, the share is null and there is no alert. A share above 50 MeV of more than 2% in a run or in the old file is listed among the alerts. It stops nothing.

## Package

- `settings.json` holds pilot and reference pins, run identifiers, measured resource fields and the production schedule. The simulation time settings are also here. The known pilot grid hashes are checked against both grids.
- `job.sh` runs five carbon waves of 16 tasks and two hydrogen waves of 40 tasks. It retains each card, exit, log and event file and clears disposable node work. Job manifests and task outputs are created exclusively. Whole-node allocation is capped at 90 minutes. The submit keeps a persistent reservation and releases only after the held readback confirms the requested job, command, work directory and CPU feature. Cancellation uses only a confirmed job ID. An unclear receipt or mismatched identity stays reserved for reconciliation.
- The fetch requires one exact terminal accounting record for the requested job ID and name before printing files. SchedMD documents the accounting fields and constraint options. The pilot's held readback reported `Features=cpu`, an absolute script path and the submission directory. NERSC records the regular queue as `regular_1`: that stopped the first submit on 2 January 2027 (job 64363703, cancelled on hold, run time 0). The readback accepts exactly `regular` or `regular_1`. The reservation is now `.gibuuchprod-registered-2`; the first one stays. [Slurm accounting](https://slurm.schedmd.com/sacct.html) · [Slurm batch options](https://slurm.schedmd.com/sbatch.html)
- `production.json` includes both whole-log searches and all five weight summaries per run, T1–T7, target summaries, the two 20 GeV jump checks and the carbon–hydrogen combination. The fetch returns the JSON, log tails, checksums and accounting after termination. Event files stay on scratch.
- `compare_carbon.py` is the home program for the below-20-GeV old-carbon comparison. It is outside the node payload. `FORM.md` has the unsigned request and handoff.

## Resource estimates and observations

The pilot reports bounds of 409 seconds for one carbon task and 109 seconds for one hydrogen task. Five carbon and two hydrogen waves give 2,263 seconds before overhead. With 300 seconds of estimated overhead that gives 2,563 seconds, or 5,126 seconds with the factor of two. The 840-second carbon and 240-second hydrogen limits plus a 600-second overhead allowance give 5,280 seconds within the 5,400-second allocation. The pilot's MaxRSS covers its whole batch step. The estimates in `settings.json` are labeled with their basis and remain distinct from the pilot observations.

At startup the job records the node temporary filesystem type and total memory. Before every wave it checks that available memory covers the doubled task-memory and temporary-space estimates together. It also checks free temporary space, target filesystem space and target quota separately. The journal records the copied event files and cleared task directories. Leftovers stop the next wave, and the final wave also has a cleanup check. During each wave it samples per-task node space, records GNU time's maximum RSS and elapsed time for each task, and measures the retained files. The result and comparison are written after each wave, including the first, in `wave_resources.jsonl`. Disk sampling can miss brief peaks. Exit 6 means a wave could not fit or failed its resource comparison. The fetch prints the available resource journal and retained diagnostics.

## Arithmetic

The fine grid uses signed native event weights and their squares. T7 records signed moments in the five subcells on each side of 20 GeV alongside the original unweighted sampling-count diagnostic. Carbon and hydrogen are checked separately at 20 GeV with the ratio of levels in 20–30 and 15–20 GeV. A level divides its signed muon weight by the integral of energy times source flux. The ratio must lie in [0.92, 1.05] with relative statistical error below 1%.

A nonpassing hard condition or a carbon run with no negative event sets `stop_use`. The report names all carbon runs with no negative event, records invalid negative events and lists T6/T7 alerts for the director. The JSON can contain intermediate numbers when use is stopped. Read the verdict before using any of them.

Average weight sums over the 80 runs for each target and divide the summed squares by 80². Combine the two means with 12/13 and 1/13. The one-third hydrogen statistical limit is checked in the 205 reported muon cells and the inclusive cross section. `muon_bins.json` uses the supplied `binning-M205.json` (SHA-256 `7948a6d86efb55aa75d9ffbd1396d3818a9e4bc548df016c83c5048537c13b94`), with the frozen comparison's `theta_mu < 20°` cut. The four energy windows are diagnostics.

## Home comparison

Use the sealed, filled settings from production. Provide local, checksum-verified copies of the production tree and old carbon files. The old manifest uses `sha256sum` lines rooted at `--old-root`, one `FinalEvents.dat` path per independent run. The old sampling flux is JSON with ordered GeV `edges` and integrated bin `content`, for the spectrum that generated the old sample. Bring its exact conversion and checksum to the reader. Regenerate the two grids in an empty local directory with `hc_flux.write_grids`.

```sh
python3 -B compare_carbon.py \
  --production-root PROD --production-json-sha256 PROD_SHA \
  --old-root OLD --old-manifest OLD.sha256 --old-manifest-sha256 MANIFEST_SHA \
  --old-flux OLD_FLUX.json --old-flux-sha256 FLUX_SHA \
  --grids GRIDS --out comparison.json
```

Both samples use the same source flux normalized on [0,20) GeV. Reweight the old sample by the ratio of that flux to the old sampling flux normalized over the same range. For the new fine sample apply the common normalization over [0,20). The program reports signed predictions, sums of squares and differences per muon bin. The order gives a comparison and no threshold for verdicts on these differences.

## Offline checks

```sh
sha256sum -c SHA256SUMS
python3 -B build.py --check
for f in *.sh; do bash -n "$f" || exit 1; done
python3 -B -m unittest -v test_production test_connector
```

Use a private, writable `TMPDIR`. The tests replace GiBUU, Slurm, the input tree, certificates, power checks and transport with local fixtures. They exercise the startup gate, all 160 mock task paths, the terminal fetch, the old-file T6 diagnostic, and the home comparison. No production job, real sample, credential, live scheduler, NERSC connection or socket was used. The scale estimates and old sample's sampling spectrum still need verification on the runner side. The reported pilot and window-reading receipt pins came from limitation-resolver. This lane had no local copies of those receipts to verify independently. The patch excludes the two checksum manifests and the patch itself.
