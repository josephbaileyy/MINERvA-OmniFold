# The factor on the measured available energy: 1.67 against 1.17

**State:** run, fetched and read once (eav139, 2026-12-27). Every step is used up. The launch outputs are in `receipts/`. The result is in `reading/`, which is closed to some lanes: its README names them.

**Question (Joseph's):** does version 2 change if the measured available energy is multiplied by 1.67 instead of 1.17, in data and simulation alike?

**Rules:** the plan `PLAN.md`, sha256 `51d31882e975d3d59b005b5e8b6ce33a8eb139076e4e9767db0661183383fd22`, bound by the director on 2026-12-27; it lies in `/home/agent/director-tools/hub/resume/eav139-files/factor167/`. It fixes the eight lines, the limits and the seven cases.
The study changes no number of version 2.

**What runs:** one job on one CPU node of m5425, at most 0.5 node-hours, expected about 0.3. Eight unfoldings of the real data, side by side, with version 2's program, settings, inputs and training seed:

| line of `tasks-139.tsv` | factor in simulation / data | rounding repeat | window | compared with |
|---|---|---|---|---|
| `c117` | 1.17 / 1.17 | none | new | version 2's result: must be equal in every cell |
| `m167` | 1.67 / 1.67 | none | new | `c117` |
| `m167_r1` to `m167_r4` | 1.67 / 1.67 | 1 to 4 | new | version 2's repeats 1 to 4 (small139-20261222) |
| `same_r1` | 1.67 / 1.67 | 1 | as with 1.17 | version 2's repeat 1: should be equal in every cell |
| `data167` | 1.17 / 1.67 | none | new | `c117`: must move clearly. Its size is no uncertainty |

"New window": data and background are cut at 100 GeV after the multiplication, so events now stored between 70.06 and 100 GeV drop out.

## How the factor gets in
The event loop multiplies the measured E_avail by 1.17, stores it for signal, background and data, and uses it nowhere else (the plan, section 1). So `entry167.py` multiplies these three columns by 1.67/1.17 when version 2's program builds its events, after the rounding change of a
repeat. Each column keeps its number format, and the marks for "no value" stay. With 1.17 the arrays are not touched. The entry program then runs `s5p_numerics.py` unchanged. It stops if that program builds or writes anything but once. Each product's record names the factors, the
window, the number of events moved out of it, and `entry167.py` by its sum; the job's own check compares them with the task list.

## What differs from the earlier packages
**`CHANGES.md` has every differing line of the scripts, with its reason.** `mk_factor167.py` makes them by that same list, so nothing else can differ. Login step, job, fetch, launcher and unpacker come from shapes139-20261225, which has run. The check of the products comes from
small139-20261222, because it compares a control with version 2's central result. `tasks-diff.txt` shows each task line against small139's control line.

- **The producer commit** stays `1a08792570e688c0ff428a5d0c57848559b49531` (tag `producer-abdc88c5-ki113`). `code.sha256` begins with small139's list, unchanged. Two programs are added to the code copy: `entry167.py` and `noatime139.py`, which opens the inputs without moving their access times.
- **The submit script** lies in this folder again: nothing here has to stay out of the public repository.

**What the job prints:** names, sizes, sums and verdicts, and whether `c117` equals version 2's central result. No cross section and no shift.

## Inputs at NERSC, all three small139's
| file below /pscratch/sd/j/josephrb/ | sha256 |
|---|---|
| `eav139-b1-run2/out/of_inputs_5d_v2.npz` | 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f |
| `eav139-u1a/lane4/out/bkg/bkg_dump.npz` | d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a |
| `ensemble-refree-leg-20261211/main/r1/product/data_b-_j-.npz` | 91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365 |

## Files, room and time
- **Files:** about 600 files and folders in the job's folder, about 528 of them in the clone (small139's had 525 at NERSC). More than 700 in the clone stops the login step.
- **Room:** about 0.75 GiB, nearly all of it the clone.
- **Time:** in job 63727618, eight side by side, an unfolding took 689 s as stored and 669 s per rounding repeat. The job's limit is 30 minutes.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_factor167.sh <sha> <token> submit`
2. `bash connect_factor167.sh <sha> <token> fetch <folder name>`, after the job has ended. The closed folder `/home/agent/ibu-chi-data/factor167-closed` must exist, ours and with mode 700. Then `python3 -B unpack167.py fetch-<UTC> <OUT>/s.err`.
3. The reading, once, after cov2d's CLEAN: `make_inputs.py`, then `read_factor167.py` (their first lines say how). The director gets the reader's sum before it runs.

- **If the connection breaks during the submit,** a job may still exist: look for one named `factor167` before anything else, on its own GO.
- **If a line fails,** the fetch sends no product. That is case 1 of the plan: nothing is read.

## The reading program
`read_factor167.py` opens only files named with their sums. It uses science's `read_repeats.py` (sha256 `58d510ab92e552ed82a642af98f29c91c57fc461a729c62b80d81cb6071ad1d5`, in the hub, not here) for the 350 printed bins and the projection. The sixteen cells are 16 of these bins, and their printed
uncertainties there equal those of version 2's covariance of the sixteen cells exactly. In 102 bins (96 of the 205 muon bins and 6 of the 14 pT bins) a pT edge of our grid differs slightly from the printed one; none of the sixteen cells is among them.
It prints the case, and the shifts in percent and in standard deviations. In cases 1 and 2 it prints no shift of 1.67. It saves the shifts, so a later covariance needs no second opening of the products.
The result stays closed to the lanes that the plan names.

## Tests
- `python3 -B tests/test_factor167.py` (18 tests, about 15 s): login step, job, fetch and unpacking run for real, on stub Slurm commands and a real sparse clone, with the real entry program and drivers. Only the events and the fit are replaced, so the tests compare every E_avail value that each fit gets.
- `python3 -B tests/test_read_factor167.py` (7 tests, about 1 s): every case and both sides of each limit, on made-up numbers. One test uses science's real table and is skipped where that isn't at hand.
- `tests/faults_factor167.py` puts 47 faults in; the tests notice all of them.

**Not tested:** the fit, the clone from GitHub, conda, LightGBM, ROOT and `srun`. small139 and shapes139 ran with the same ones.
