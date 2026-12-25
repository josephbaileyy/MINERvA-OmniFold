# The launch package of the test with true weights at 139.57 MeV (truew139)

**State, 2026-12-25: written and tested here, not run.** It starts only on the director's GO for each step, inside cov2d's window.

- **CANNOT AUTHORIZE:** a connection, a job, the opening of a product, or a reading.
- **Never to Codex or agy**, in any form. It is made from scripts with that rule.
- **What it runs:** the 36 unfoldings of `../tasks-truew139.tsv` with `t3p139_probe.py`. The folder above says what they are for.

## Three jobs in one submission

| job | unfoldings | starts | limit, one CPU node each on m5425 |
|---|---|---|---|
| `truew139_first` | 8: B0 on all five splits, and MU, MW, MO on the first | at once | 2:15 |
| `truew139_tilt` | 8: the six variants for the tilt, and SO, OP on the first split | only if the first job passed | 2:00 |
| `truew139_splits` | 20: MU, MW, MO, SO, OP on the four other splits | only if the first job passed | 4:00 |

Together at most **8.25 node-hours**; the rules allow 10. If a job is refused because of its limit or the queue, nothing is shortened by hand; it goes to the director.

**If the first job fails or a control says "not equal", the two others end up cancelled.** They wait with `afterok` and `--kill-on-invalid-dep=yes`, and as a second lock `job.sh` refuses to start without the first job's mark. The three jobs are submitted on hold,
read back, and only then released, the first one last. If any call fails from the first `sbatch` on, all three are cancelled in the same step, by number and by name.

## Steps, each one connection on its own GO, `--check-only` first

1. `bash connect_truew139.sh <sha> <token> submit`: a new folder `/pscratch/sd/j/josephrb/truew139-<UTC>`, the clone, the checks, the three jobs.
2. `bash connect_truew139.sh <sha> <token> fetch <folder name>`: `sacct`, the jobs' own logs (names, times, the controls' answers), the three lists of products with their digests, and the sizes. It opens no product.
3. `bash connect_truew139.sh <sha> <token> results <folder name> <three digests from step 2>`: checks the 36 products and sends them in one tar to `/home/agent/ibu-chi-data/truew139-closed/results-<UTC>/`. It writes nothing at NERSC. The launcher refuses unless that folder is on the closed list.
   Then `python3 -I -B unpack_truew.py <OUT> <folder name> <three digests>` compares every file with its digest and unpacks them. Nobody opens them before the director's start.

If the connection breaks during step 1 (ssh returns 255, or no line `SUBMITTED` comes back), the jobs may still exist. Look for `truew139_*` before anything else, on its own GO.

## What the logs say

One line per file with its name and "equal" or "not equal"; for C-ZERO the number of events and "C-ZERO ok" or "C-ZERO above limit"; step names, return codes and times. No measured value. For a step that failed, the fetch prints the last 15 lines of its error
output, with every decimal number replaced by `<number>`.

## Inputs

`INPUTS-T139.sha256` lists eight files. They are read where they lie. The login step hashes all eight in full before it submits anything; each unfolding hashes the events, the background and `cv.npz` again. **Every open uses `noatime139.py`, so no access time moves**; `sums139.py` also
checks that.

Five of the eight are the joint test's half-simulation files. They are closed. The director allowed one use: the program compares two arrays of each, `xsec_flat` and `xtrue_flat`, and prints only "equal" or "not equal". They lie in `/pscratch/sd/j/josephrb/joint139setup-20261224T001458Z/run/pairs/gibuu_cv-half/`.

## Commit

`C` in `job.sh` and `submit_head.sh` has to be a commit on `main` that has `t3p139_probe.py`. **Now it is the head of pull request #2953, for the tests; after its merge it becomes the merge commit**, and the generated files are written again. `mk_truew.py` stops if a pinned file differs there.

## Room at NERSC

The clone has exactly the 33 files of `code.sha256`. Measured on 2026-12-25 with a real clone from GitHub: 108 files and folders, 792 MB, nearly all of it git's own data. The login step stops above 200. With the products and logs: about 300 files. The login step wants 1,300 files and 5 GiB free.

## What differs from the scripts these were made from

`against-models.diff` has every line. small139-20261222 is the model for the job, the submit, the fetch and the launcher; the missed-event test's `copy-home/` for the results step.

| script | what is new | why |
|---|---|---|
| `job.sh` | takes a job's name; the steps are the lines of that job, found by name | three jobs with one script |
| | `t3p139_probe.py run` instead of the older programs behind `mnv_guarded_run.py` | that import guard isn't used, as in the two packages since small139: the clone holds only the listed files, and the program checks each one's sha256 before every unfolding |
| | `OMP_NUM_THREADS=32`, `OPENBLAS_NUM_THREADS=4` | the joint test's jobs, which made the five comparison files, ran with these |
| | a mark `status/first-passed`; the two others also check the first job's products | they must not start after a failed control |
| | `t3p139_probe.py compare` instead of `check139.py` | the controls C-PAIR, C-X and C-ZERO |
| `submit_head.sh` | three names, three limits, 8.25 node-hours; the file cap for the smaller clone | the three jobs |
| | the function `cancel` | several jobs may exist when something fails; it is the one of `joint139-setup-20261223` |
| | no tag check | `C` is a commit on `main`, without a tag |
| `submit_tail.sh` | the clone holds exactly the listed files, not whole folders | fewer files; taken from the missed-event test |
| | `sums139.py` instead of `sha256sum -c` | cov2d's condition: no access time moves |
| | a link `run/bank/cv.npz` | the runner wants a folder with that file |
| | three `sbatch` calls, the dependency, and the read-back of each job with its dependency | the three jobs |
| `fetch_remote.sh` | three jobs' logs and lists; a file that isn't there is named, not an error; decimal numbers hidden | a cancelled job has no log; no value may appear in a message |
| `connect_truew139.sh` | a third mode, `results`, and a gate for the file `NERSC-STOP`; for `results` also the closed list, no link, and 12 GB free | from `copy-home/`. `REPOROOT` is left out because nothing reads it |
| `results_remote.sh`, `unpack_truew.py` | three lists instead of two, 36 products, no receipts; all three jobs must have passed | this test's files |

## Tests

```
nice -n 19 python3 -B tests/test_truew139.py          # numpy and scipy; under two minutes, 16 tests; one of them runs the program's own 36
python3 -B mk_truew.py --check                        # the generated files are the current ones
```

The login script runs for real on a made-up scratch folder with a small stand-in for Slurm (`tests/fake_slurm.py`) and a real sparse clone. The jobs then run the real program from that clone on made-up events; fetch, results and unpacking follow on what they made. Shown there:

- the whole way, with all access times of the eight inputs unchanged;
- the first job fails, says "not equal", or finds C-ZERO above the limit: the two others end up cancelled and have not run. Control: without `--kill-on-invalid-dep=yes` the stand-in leaves them waiting;
- eight failures between the first `sbatch` and the last release: all jobs cancelled;
- each wrong input, code file, commit or limit stops before any job;
- the launcher's gates for all three modes.
<!-- absence-ok: "have not run" describes what a test shows about two made-up jobs, not a missing result -->

**Not tested:** the real Slurm, `srun` and conda; LightGBM and ROOT on a node; the real events and the run time; and whether eight steps of 56 GB fit the node (small139 ran that way).
