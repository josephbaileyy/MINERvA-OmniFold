# For review's box run

## What is read at NERSC

| What | By | How |
|---|---|---|
| in the loop tests' folder: `log-first` and `log-trees` (`DONE`, `SHA256SUMS`; is there a `STOP` or `FAILED`?), `stage.json`, `rates.json` | the login step and the job | in the ordinary way |
| there: today's six runs | the job, once | in the ordinary way; copied only if the bytes carry the listed sum |
| there: the copies of the inputs in `stage/` | the job | hashed once, then read by the runs. They are our own copies, not shared inputs |
| the job's own folder `/pscratch/sd/j/josephrb/loopw-<UTC>` | the login step, the job, the fetch | in the ordinary way; the fetch reads what it sends home with O_NOATIME |
| the software: `/global/homes/j/josephrb/.conda/envs/root_6_28` and NERSC's conda | the login step, the job | in the ordinary way |

**Nothing else:** no shared input, no protected folder. Nothing is written into the loop tests' folder.

## Made-up stand-ins

- `MadeUp` and `loop_folder` in `nd-unfolding/w_first_fit/test_wf_probe.py` make the loop tests' folder with all inputs, six runs and records. `test_sbatch_wf.py` runs the real job script on them.
- `tests/test_loopw.py` here makes a smaller one that passes the real preflight, for the login step.
- **In the clone:** the 61 files of `files.txt`.
- **In the run folder:** `fence.txt`, `manifest.json`, `queues/w.tsv`; from the job `refs.json`, `ref/`, `runs/`, `log-w/`.
- **From the system:** `squeue`, `/usr/bin/time`, the conda setup in `setup_salloc_env.sh`.

## What behaves differently below /pscratch than below /tmp

| What | How it is covered |
|---|---|
| O_NOATIME is allowed only to the file's owner | what the fetch sends is our own; the loop tests' copy home uses the same `dd` |
| temporary files | `SCRATCH` is the job's folder, so `TMPDIR` is `<folder>/tmp`; a test checks what the job inherits |
| many small files are slower, and counted | at most 600; the job script counts the clone and its own files against 2,200 |

**The four test files at NERSC** work in `/dev/shm`, not below /pscratch, started by `run_tests.py` as in the first job's login step.

## What no box can show

The connection, NERSC's own Python, the real inputs, eight real fits side by side in the node's memory, and the times. The gate starts no further run if the job would pass its limit; it reckons with the time that `loop_first` measured for one run.
