# Version 2's variations with the missed events' own weights

**State:** all 180 runs are done, home and checked (27 December 2026, `check-20261227/`). The results stay closed until the new covariance is checked. This folder authorizes nothing.

**Why:** in every weight-only variation of version 2, an event that the reconstruction missed carried its central weight. Here it carries its own, taken from the list of
all true events by the map of `../match`. From these runs comes version 2's new covariance. **The rules are in RULES.md**, a page outside this folder until the director says how it comes in unchanged
(`new-covariance-rules-20261227/RULES.md` in the lanes' shared folder; bound by the director on 26 December 2026,
sha256 `1a5acd5ea50bacdb924e941736e8e30467afcd3288f61db4466110aeedefb204`): the new covariance is adopted whatever it shows, and only a failed check stops it.

**What runs:** 180 unfoldings with version 2's own programs, inputs, settings and seed, on CPU nodes of m5425, eight side by side.

| Class | Runs | Missed events' weights | Must equal version 2, bit for bit | Limit on the correction factor c |
|---|---|---|---|---|
| `own-weights` | 167 | the variation's own | – | \|c − 1\| ≤ 1e-3 in every fine cell |
| `old-weights` | 1 (Flux 0) | central, as in version 2 | event weights and cross section | – |
| `detector` | 8 | central, and nothing to change | event weights and cross section | – |
| `starting-shape` | 4 | – | cross section | – |

| Step | Runs | Nodes, limit | Node-hours at most | Starts only after |
|---|---|---|---|---|
| `trial` | the 4 starting shapes, Flux 0 with old and with own weights, GEANT_Neutron 0, MaRES 0 | 1, 0:45 | 0.75 | the match wrote DONE |
| `all` | the other 172 | 4, 1:45 | 7 | the trial wrote DONE, and `check_runs.py` passed at home |

Together at most 7.75 node-hours; the director's limit is 8. One such unfolding took 689 s with eight jobs side by side on one node (small139, step 63727618.4), so I expect 5 to 6.

**How the weights get in:** each node copies the original files into its memory without moving their access times, and compares every sum. In the copy of a variation's truth
weights, each missed event then takes the value at its own row of the variation's true-event list: `wt[missed] = tdw[truth_row[missed]]` (`fv_batch.swap`). The originals
stay as they are, and no corrected copy is kept. Each corrected file's sha256 is in the table (`own_wt_sha256`). It must be the sum of the file that the unfolding read, and
whoever makes the same file again from the originals and the map can compare it.

**Some variations can't change:** where a missed event's own weight is the central one. The match's report, made before any of these runs, says for each variation how many missed events
get another weight (`missed_weights_changed`). `check_runs.py` prints the variations with 0. Their truth weights must stay the original file, bit for bit, and all others must differ from it. The same holds for the cross sections: `check_runs.py` prints how many of the 167
equal version 2's old ones, with their names. One that equals it although the match changes weights is a stop, and so is one that differs although nothing changes.

**No two files can change places.** `record.added.npz` carries `run`, `product_sha256`, `weights_sha256` (the event weights that the run wrote; empty if it stored none), `own_wt_sha256`
(the truth weights that it read; empty for a starting shape) and `flux_universe` (0 to 99, otherwise -1). `check_runs.py` compares all five with the list and with the product's own
header, which names the universe, the truth weights, or the starting shape. The covariance program does the same again with `members.tsv`.

**The map** is taken only if there is exactly one match on scratch that wrote DONE, its report says "passed", and the report and its list of sums name the same map. Each node
compares the map's sha256 once more.

**When it stops:**
- A run fails if one of its checks fails: a known answer, the limit on c, the rows, the grid, or the weights read back. Then its event weights aren't kept, and on that node
  no further run of its class starts. The part writes STOP.
- The step `all` refuses to start unless the trial wrote DONE, which it does only if all eight runs passed, the six known answers among them.
- If one of the 13 known answers is wrong, everything stops and no new result is opened (RULES.md, section 3).
- A run that has started is never continued or repeated by these scripts. The one repeat that RULES.md allows after a technical failure would be a package of its own, with its own review.

**The full job** (63997134, 27 December 2026) passed: all four parts COMPLETED, 71 minutes each. `check_runs.py` says PASS for the 172 runs: the seven known cross sections equal version 2's bit for bit, and of the new
ones exactly the eight that the match named beforehand equal version 2's old ones. `check-20261227/` holds both steps' check output, their `members.tsv`, `own.json.txt` (which names the files for the covariance) and the
sha256 of the fetched and unpacked files.

**The trial** (job 63991705, 27 December 2026) passed: all six known cross sections bit for bit, 938 s, 15.75 GiB at most. `members.tsv` has the sha256
7be5525b2cae844ed288de97cb39b15b68b9161288d714ff5259326eba01fa5c.

**The side files of the four starting shapes aren't equal to version 2's in every bit, and needn't be.** The product (the cross section) is equal bit for bit. The side file
`record.union.npz` holds the same cross section with some pT bins split in two (`SLIVER_PAIRS` in `nd-unfolding/ensemble/ens_capture.py`: at 0.075, 0.325 and 0.475 GeV). Version 2's program filled it with the
weights in double precision, as they stood in memory (`side()` in `ens_capture.py`). `fv_member.py` fills it with the stored weights, which are in single precision (`DTYPE`). In a whole bin the rounding cancels,
because both parts are scaled to the product's value there. Between the two parts of a split bin it doesn't. Measured in the trial for all four shapes: a relative difference of at most 6.03e-8, about one rounding
step of single precision (2^-24 = 5.96e-8), only in the six split bins; everywhere else at most 4.0e-14. The covariance doesn't use these four side files: the part from the starting shapes is taken over from
version 2.

**The limit on c** has one exception, named in RULES.md: the cells (1,3,2,1,1) and (1,4,2,1,1) share an edge in p∥ with one event on it, so they count together.

**What each run leaves**

| Where | File | What |
|---|---|---|
| project space, `/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226/fv5d-<step>-<time>/<class>/` | `<product>.w.npz`, 0.13 GB | the weight of every event, in version 2's rows; written under a temporary name, read back, compared, renamed |
| the same | `<product>.push.txt`, about 0.1 MB | the last iteration's second classifier as text, only if the text read back gives every push weight bit for bit |
| scratch, in one archive per node | `product/`, `record.json`, `record.union.npz`, `record.added.npz`, `log.txt` | version 2's product and side file; the sums of the 2,801 events without a true q3 or W per muon bin, with the names it belongs to (below) |

**What is fetched stays on this machine at first.** The archives hold the new cross sections, and pushed branches are public. So the receipt in the repository holds the checksums of the
fetched files and the output of `check_runs.py`. The files themselves follow once the new results may be opened (RULES.md, section 7).

| File | What it is |
|---|---|
| `nd-unfolding/few_vars/fv_member.py` | one unfolding: starts version 2's own writer, checks, and stores the weights. It can also unfold in fewer variables; that needs a change to `s5c_unfold.py` which isn't on main yet, comes with #2973 and isn't used here |
| `nd-unfolding/few_vars/fv_batch.py` | one node's share: copies, sums, the map, eight runs side by side, one table and one archive |
| `nd-unfolding/few_vars/test_fv_five.py`, `test_fv_batch.py` | their tests: the first with the real unfolding on made-up events. A run with own weights equals, bit for bit, version 2's unchanged program on a bank whose weights were right from the start; without the change the limit on c stops it, and with a map shifted by one event too. Four rows of the real list (a flux, a model and a detector variation, and a starting shape) run to their end with the real options and made-up files |
| `runs.tsv`, `mk_runs.py` | the 180 runs: version 2's own arguments and input sums, from its records |
| `known.tsv`, `known_answers.py` | the 13 known cross sections as sha256, from version 2's copies at home |
| `job.sh` | the array job, one part per node |
| `submit.tmpl`, `fetch.tmpl`, `mk_steps.py` | make `trial/` and `all/`: the login step, the read-only fetch, the list of the inputs' full paths, and the launcher |
| `unpack.py`, `check_runs.py` | write the fetched files at home, and check every run there once more. The match's report must belong to the map that the job's logs name. `check_runs.py` writes `members.tsv`, the list of all files with their sha256, and beside it a small JSON with `pass`, `step`, `runs` and `members_sha256`. If a check fails, it writes neither |
| `test_launch.py`, `test_check.py` | from the submit to the files at home on stand-ins; every fault that `check_runs.py` must see |

**Room:** on scratch one new folder per step, each with at most 250 files and folders and 2 GiB (0.8 GB of it the clone). In the project space 360 files, 25 GB.

**Commands:** `trial/connect_fv5d_trial.sh <its sha256> <window token> submit`, later `… fetch fv5d-trial-<UTC>`; then the same with `all`. With `--check-only` they stop before they connect. Then
`unpack.py <s.out> <new folder> <parts>` and `check_runs.py --step trial|all --files <folder> --copies /home/agent/ibu-chi-data/copyhome --match <the match's report.json> --out members.tsv`.

**Tests:** `python3 -B test_launch.py` (it also checks that no program of ours is missing from the job's list of files; with `FV_REAL=1`, lightgbm and ROOT it runs the programs' tests from the listed files alone, as the login step does), `python3 -I -B test_check.py`,
`python3 -I -B nd-unfolding/few_vars/test_fv_batch.py` and `…/test_fv_five.py` (needs lightgbm and ROOT).
