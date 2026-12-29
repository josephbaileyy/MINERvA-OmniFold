# Larger GENIE and NuWro samples: the measuring job

**State:** launcher made from the programs at bf8230dc, tested on stand-ins. The first login step (28 December 2026, 22:09 UTC, programs at cfb27709) stopped at the job's own tests, before any submit:
the test wanted a peak memory above 0 KiB from every stand-in, and at least one of the 240 showed 0. The job itself is unchanged; the test now takes 0 from the tiny stand-ins and wants about 100 MB from one that really uses it. It authorizes nothing: each connection needs a plan line, the director's GO and cov2d's window.

**Why:** above p∥ = 15 GeV/c the differences between the models and our result are partly the models' own statistics: GENIE's error is 3 to 4 % at 15–40 GeV/c and 9 % at 40–60. The director
approved larger samples on 24 December 2026, at most 20 node-hours on m5425, not for version 2, and asked for time and memory of one small piece of each generator first. That is this job.

**What runs:** one job, `gensize`, on one CPU node of m5425 for at most 30 minutes (0.5 node-hours). Three samples in two slices of neutrino energy, twenty processes each, side by side:

| sample | slices | events per process | settings |
|---|---|---|---|
| GENIE | 0–10 and 10–50 GeV | 10,000 or 20,000 | as `3d-unfolding/genie/run_gen5d_supplement.sh` |
| GENIE with 2p2h | the same | the same | the same, with `Default+CCMEC` |
| NuWro on hydrocarbon | 0.5–10 and 10–50 GeV | 5,000 or 10,000 | as `fd/gencmp/receipts/d_card.sh` |

Two sample sizes separate the start-up from the time per event. NuWro starts at 0.5 GeV because it can crash below (`setup_nuwro.sh`), as in today's sample.
The flux is the committed `v2-5d-20261222/flux-tail-20261223/flux_phi_t.json`, cut into slices by `3d-unfolding/genie/larger_samples/slice_flux.py`.

**What it reads on scratch:** one file, GENIE's reduced cross-section table `gxspl_CH.xml.gz`, copied with O_NOATIME. The generators themselves are on CVMFS.

**A failure shows:** a process counts as failed if it ends with an error, writes no file, or makes another number of events than asked. Every process is stopped 25 minutes after the start,
so the table is written in any case.

**What it leaves:** logs and a table of time, peak memory, file size and number of events per process, well under 5 GiB and 300 files. The events stay in the node's memory and are deleted at the end.
A peak memory of 0 KiB in the table counts as "not measured" and isn't used for the memory of the main run.
No cross section is calculated. A run that has started is never continued or repeated by these scripts.

| File | What it is |
|---|---|
| `submit_remote.sh` | the login step: queue, balance and scratch limits; a clone of the listed files at the merge commit; the job's tests; one held job, checked, then released |
| `3d-unfolding/genie/larger_samples/sbatch_gensize.sh` | the job |
| `fetch_remote.sh` | the read-only fetch: logs, the table and the file sizes, all text |
| `mk_gensize.py`, `connect_gensize.sh` | the launcher and its generator: small139-20261222's, with its name, title, output folder and two checksums changed |

**Check the launcher:** `python3 -B mk_gensize.py --repo <clone> --check`.
**Tests:** `python3 -B tests/test_gensize_launch.py` and `python3 -I -B 3d-unfolding/genie/larger_samples/test_gensize.py`, one to two minutes each.

**Not tested here:** the connection, the clone from GitHub, NERSC's own Python setup, and the generators. The cross-section table was still on scratch on 28 December 2026, 22:09 UTC.

**Afterwards:** the table fixes the number of events per sample and the length of the main run, which gets its own declaration.
