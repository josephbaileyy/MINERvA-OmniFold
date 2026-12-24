# REF-G1-139's IBU units for version 2: launch package

**State:** in work, not reviewed, not run. `C`, the frozen commit, is open. It must be a commit of main whose `config.json` pins the replay's record and the class check of the model unfolds. Until then
`mk_refg1u.py` refuses to write the generated files, so there is no launcher here yet.

**What runs:** `run_units.py` on one node. It starts `nd-unfolding/ref_g1_139/ref_g1_139.py --config v2` for all 2,180 units of the declaration REF-G1-139: the central value, 2,000 replicas, 175 universes,
the CV universe and three generators. The configuration leaves out the closures.

## The job: one whole CPU node of m5425, at most 2:30 h, so at most 2.5 node-hours (the declaration allows 5)
1. One process makes one unit of each of the seven kinds. From their times the job projects its whole length, with a factor of two for 24 processes at once. **Above 2.2 h it stops** (exit 7). That goes to
   the director; nothing is made smaller to fit.
2. 24 processes with four threads each share the other 2,173 units.
3. Every unit must be there with a PASS marker for its own bytes, and nothing else may be there. Then all of them go into one tar.

In November eight processes made 233 units in 470 s, about 14 s per unit, with 13.5 GB each (job 60857388, 135 MeV, 32 threads each). At that speed this job takes about 0.4 h, or 0.8 h with the factor of
two. Nobody has measured 24 processes with four threads; the first step and Slurm's limit guard against that.

## Where the files lie
- **Read:** 707 files on scratch and /global/cfs, 63.7 GiB of them weights, with O_NOATIME only. cov2d has checked this list: none is protected (sum b3c0bdc5…, in the tests). **If the list changes, cov2d checks it again.**
- **Temporary copies:** in the node's own memory (`/tmp`), never on scratch. Each process holds about 2 GiB at once, so about 48 GiB for 24. The job asks for 80 GiB free there before it starts.
- **On scratch:** one new folder `/pscratch/sd/j/josephrb/refg1u-<UTC>` with the sent files, a sparse clone at C (more than 900 files and folders stops it), the logs and one tar. The single units never go there.
- **At home:** the tar goes only into `/home/agent/ibu-chi-data/refg1u-closed/fetch-<UTC>/`, a closed folder with mode 700 that must be there already.

## Steps, each one connect on its own GO, inside cov2d's window
1. **submit:** the pinned inputs hashed in full, the 700 weight files compared by size, one held job, read back, then released. Any doubt after `sbatch` cancels it. The program records the sha256 of each weight
   file, and `ref_g1_139_read.py` compares them with those that OmniFold used.
2. **fetch,** after the job has ended. Read-only. The text part has Slurm's record and all logs; they name units, times and verdicts, never a value of a result. The tar comes only from a job that ended
   COMPLETED with exit code 0.

Then `unpack_units.py` unpacks the tar in the closed folder. **Nobody opens a unit before the limits are committed and pushed.**
**Once a job has started, the login step refuses a second one.** A repeat needs a changed package, a new review and a new GO.

## Checks
`tests/test_refg1u.py` runs the login step, the job, the fetch and the unpacking on a made-up scratch folder with stub Slurm commands and a real clone, for all 2,180 units, and loads the real program from
that clone. Only the program that unfolds is replaced by a stand-in there. Two tests wait for C. On 24 December 62 faults were planted one by one in copies of the package; the tests found each of them.
Not tested before the real run: Slurm itself, and the speed and memory of 24 processes on one node.

## Still to do
Fill in C, write the generated files, list the launcher in `login-pins.txt`, and let `review` run the package once in its closed box (a new kind of job).
