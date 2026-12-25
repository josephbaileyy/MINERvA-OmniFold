# The freeze gate of the smooth candidates C2 and C3' (freeze-gate-20261223)

By estimators, 2026-12-23. It continues ens-build's design of 2026-12-22 (sha256 8a509f42..., approved by the director; last text e2c00b64...).
**State: the gate ran on 23 December (job 63742593), and C2 and C3' passed.** It got its programs from main at eb118729e8fad9e73b285cf49e9a31b9f131e084.
`smooth_candidate.py` has changed since: C3' takes two more values of c, 0.00001 and 0.000001 (C3P-GRID-1223). Because only that list changed, C3''s part (G6) doesn't run again
before C3''s smoke. It runs once more before C3''s first G3 or G4 row, with the selected setting (tier3-design, amendment 3, section 4, #2818). The records here are the run's own and stay as they are. The test of the sent files compares the programs as that commit has them. `mk_gate.py --check` gives OK only on a checkout of a commit that still has them.

**C4 is not in this gate.** torch isn't installed in the study's Python at NERSC (read on 2026-12-23, GO-TORCH-LOOK-1223). The gate doesn't wait for it
(the director, 2026-12-22): once torch is there, C4 gets a gate of its own, after C2's last counted run if code of C2 has to be touched. The package can already
do it (`--candidates C2 C4`), and the rehearsal here runs all three.

## What it shows
`smooth_candidate.py` and `fs4_sm_entry.py` have been tested only against stand-ins for the runners and the inputs. The gate runs them once, on the
final files, with the real runners and the real simulated inputs. It checks that the runs finish, that each product carries the right evidence, and that
what must be refused is refused. It says nothing about whether a candidate is good: one iteration, one configuration, no comparison with any result.

## The job
One exclusive CPU node, debug queue, account m5425, limit 30 minutes: at most 0.5 node-hours. In order:

1. **The sent files** are at their sha256, and the environment is the one version 2's central ran with.
2. **The cheap check** (`cheap_check.py`). The two staged inputs, the bank's cv.npz and the four staged fine ratios are at their sha256; they have been on
   scratch since 8 and 10 December. Every input that `runs.tsv` names must be in the list, and every configuration of `configs.tsv` must be there. The template statistics, computed again with the job's numpy, equal the configurations bit for bit. If any of
   this fails, nothing runs.
3. **Six runs at once,** each a Slurm step with its own 32 CPUs and 64 GB (G6: 96 GB), stopped after 19 minutes:

| run | program and route | what is special | candidate |
|---|---|---|---|
| G1 | entry, PROBE stability | base row, no jitter | C2 |
| G2 | entry, PROBE closure | nominal hypothesis | C2 |
| G3 | as G2 with `--signal-only` | the refinement must not run | C2 |
| G4 | `smooth_candidate.py`, its own main | nominal truth, seed 990000 | C2 |
| G5 | entry, PROBE closure, row P2g | a generator F null, read from its staged fine ratio | C2 |
| G6 | as G2 | its own configuration | C3' |
| (G7) | as G2; not in this gate | its own configuration; `MKL_DYNAMIC=FALSE`, or torch takes fewer than the pinned 32 threads | C4 |

4. **Two runs that must be refused:** G1 with `--data` (exit 2, "observed data") and G1 with one digit of the configuration's sha256 changed (exit 4).
   Neither may leave a file.
5. **`freeze_gate_check.py`** judges the runs and writes `verdict.json`. It compares the command that GNU time recorded for each run, and its exit status, with the run's
   row in `runs.tsv` and with `rc`. A problem names the field, never the value found there. The job stops if `runs/` or a run's folder exists already, so old files
   can't be judged, and it checks the sent files (programs, pins, tables) before and after the runs.

G1, G2, G3 and G5 are the committed T0 rows of `fs4_t0_queue.py`; `mk_gate.py` changes only the install, `--iters` (1 instead of 5), `--tag` and `--out`.

## How it is judged (fixed before any run)
- **C2** needs the cheap check, G1 to G5 and both refusals. **C3'** needs the cheap check and G6, **C4** the cheap check and G7.
- **If only G6 or G7 fails, C2 WAITS** until the cause is written down, because it may lie in code that C2 also uses. Then the director decides. If a run of C2
  failed, a passing C3' or C4 waits for the same reason.
- **A fault in code that C2 also uses stops everything.** Nothing is repaired between C2's first and last counted run.
- Every rerun needs a new GO.
- The overlap check must have taken the path "subsample" on the real rows. "full" is a failure (ruling SRFF-OVERLAP-1221).

## What nobody sees
- **Observed data are never unfolded.** Both programs refuse the option before they open a file. The input file also holds the observed events; it is loaded
  whole, as in every T0 and T1 row, and the closure compares those columns with the bank's copy. No run uses them otherwise.
- **No number of a candidate comes home.** A run's stdout holds two refinement numbers. It stays on scratch: neither the job's log nor the fetch
  prints it, and no product is opened except by the checker, which prints no value.

## The configurations are private (CONFIG-PRIVATE-1223)
The three files hold statistics of the real simulated background, so they are not committed. `gate_configs.py` (2b95f5b1...) wrote them from the input pair
07fccc1a..., 2addac8f... at main 7d38970e577e893f378f8f277033554e404a1e39; `GATE-CONFIGS.sha256` holds their sha256. Anyone with the two inputs can write them again:

    python3 -I -B gate_configs.py --nd <checkout>/nd-unfolding --npz <npz>:07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f \
      --bkg <bkg>:2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955 --out <new folder>

`submit_remote.sh` carries them to NERSC, so it is private too, and `SUBMIT.sha256` holds its sha256. The launcher refuses any other bytes.
Settings, for the gate only; they choose nothing: C2 D 64, c 1e-3; C3' c 1e-3; C4 two layers of width 64.

## Time, memory and room
- **Time:** the full T0 rows, with 5 iterations and eight at once on a node, took 567 s on average for a closure. Here it is one iteration. So I
  expect about 10 minutes. The closure runs (G2, G5, G6) fit 10.8 million rows, 3.3 times as many as the timing run. Its slowest fit with these
  settings, C3' in 72.5 s with one thread, becomes about 4 minutes; with a whole closure of five iterations that is about 13 of the 19. The limits add up to 27. (C4's fit is 20 epochs; a wider network took 26 s for one with one thread on our own machine.)
- **Memory:** T0's closures without a candidate peaked at 11.6 GiB. The fit adds, on 10.8 million rows, about 11.4 GiB for C2 with D 64 and 38.5 GiB for C3'
  (tier3-design, 1.1 and 3.8 kB for each row). So C3' may reach about 50 GiB and gets 96 GB. Together 5 x 64 + 96 = 416 GB; purity139 asks for 448 GB on the
  same kind of node.
- **Room on scratch:** one new folder `freezegate-<UTC>`; the rehearsal left 157 files and folders. The products are about 1 MB each at most.
  To reserve: 300 files and folders, 1 GiB. Nothing is deleted.

## Files
`mk_gate.py` writes `runs.tsv`, `INPUTS-GATE.sha256`, `CODE.json`, `configs.tsv`, `SUBMIT.sha256`, `connect_gate.sh` and the private `submit_remote.sh`:

    python3 -B mk_gate.py --private /home/agent/estimators-private/gate-7d38970e5 [--check]

**It must be run again after the last merge that changes a sent file.** The launcher then has a new sha256, and the GO names that one.
The launcher is purity139's with its name, two pins and one path changed.

`tests/test_gate_job.py` (needs bwrap and a Python with torch; about 90 s) rehearses the whole chain at the real paths in a closed box: the real submit script,
job, programs, runners and checker, with made-up inputs and stand-ins for Slurm, conda, iris, lfs and LightGBM. `test_freeze_gate_check.py`,
`test_cheap_check.py` and `test_gate_configs.py` test those three programs.

## What it doesn't show
- One iteration and one configuration for each candidate. For C2 with D 256 the fit alone peaked at 13.1 GB in the timing run.
- One of the four generator F nulls is run. The other three go through the same loader, each with its own staged file.
- The rehearsal can't show how the real LightGBM, the node's Slurm steps or the conda environment behave. That is what the gate is for.
