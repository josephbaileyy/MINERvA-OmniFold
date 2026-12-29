# The missed-event test at the other eight closure truths: submit and fetch of its main job

**State:** written and tested on stand-ins, not run (bias-plan, 2026-12-28). It authorizes nothing: each connection needs the director's GO and cov2d's window.

**What runs:** `sbatch_mt2.sh main`, one m5425 CPU node for at most 6:45 (6.75 node-hours): the 206 runs that the dry job left, eight at once, then the controls on all 214. It uses the dry job's folder, its clone and its copied inputs. With the dry job the test stays within its cap of 7.5 node-hours.

| File | What it is |
|---|---|
| `mk_mt2m.py` | makes the three generated files. It holds the full list of changes against the dry job's approved scripts (`../launch-2-dry`) |
| `submit_body.sh` | the rest of the login step, by hand |
| `submit_remote.sh`, `fetch_remote.sh`, `connect_mt2139.sh` | generated, not edited by hand |

- **Before it submits:** exactly one finished dry job whose controls passed and whose two repeated products are the stored ones; its sent files and its code unchanged; the main queue with 206 runs; the job's own first check, which compares the code, the stage record, the ratio files and the queue.
- **If it stops before `sbatch`,** nothing is left that blocks another try. **After `sbatch`,** it cancels the job. A job that has started once blocks every later submit.
- **Nothing here is private:** the four ratio files were sent by the dry job's step.
- **Room:** 2 GiB and 1,300 files.
- **When:** Perlmutter is down from 11 January 2027, 14:00Z, to 16 January, 06:00Z, with no connection after 11 January, 12:00Z. The job must end by 13:30Z on 11 January, so with its limit of 6:45 it starts by 06:45Z that day at the latest, or after the outage. The fetch needs a connection of its own, before 12:00Z or after the outage.
- **The fetch** is read-only: logs, controls, times, peak memory, digests, sizes. No bias, gain or spread.
- **Generated files:** `python3 -B mk_mt2m.py [--check]`. **Tests:** `python3 -B tests/test_mt2m_launch.py`, about one minute.
- **Not tested here:** the connection, NERSC's own Python setup, Slurm, and the real stage record.
