# REF-G1-139's IBU units for version 2: launch package

**State:** complete, not reviewed yet, not run. `C`, the frozen commit, is main's 405de2cfccf8b4c057149baff1f611e0bf39a5de. Its `config.json` pins the replay of 26 December, which passed with a difference of 0.0, and
the class check of the model unfolds. The launcher is `connect_refg1u.sh`. Its first argument is its own sha256.

**What runs:** `run_units.py` on one node. It starts `nd-unfolding/ref_g1_139/ref_g1_139.py --config v2` for all 2,180 units of the declaration REF-G1-139: the central value, 2,000 replicas, 175 universes,
the CV universe and three generators. The configuration leaves out the closures.

## The job: one whole CPU node of m5425, at most 2:30 h, so at most 2.5 node-hours (the declaration allows 5)
1. **Measure.** One process makes the first unit of each of the seven kinds. The job takes each unit's time, the peak memory of that process, and the most that its copies of the inputs took in the node's
   memory. Because one process makes all seven, its peak is that of the largest kind, as it will be for the others.
2. **Memory.** It starts as many processes as fit, at most 24: their number times (peak memory + copies), plus 20 %, must fit into the node's free memory. The log line `PROCESSES n of 24` gives the number.
3. **Time.** It projects its whole length, with a factor of two for many processes at once. **Above 5 node-hours, the declaration's cap, it stops** (exit 7). That goes to the director.
4. **The units.** The processes, with four threads each, share the other 2,173 units.
5. **After 2.2 h it stops itself** and packs the units that are finished. A process that hasn't ended three minutes later is ended hard. That is a planned end: Slurm says COMPLETED. The log says `UNITS n of 2180`, `PART`, and names the missing ones (`MISSING`).
6. Each packed unit has a PASS marker for its own bytes. If a unit fails, is missing without a reason, or a file is there that shouldn't be, the job ends with an error. The finished units are packed
   then too, but the fetch doesn't bring them.

**A second job for missing units** is this package with the units already made named in `made.txt` (empty here), a new review and its own signatures. `made.txt` is the roster without the units in the log's `MISSING` line. `unpack_units.py` then takes both fetches.

In November eight processes made 233 units in 470 s, about 14 s per unit, with a peak of 13.5 GB each (job 60857388, 135 MeV, 32 threads each). With 2 GB of copies and 20 % more, 24 processes would need
about 450 of the node's 512 GB. At November's speed this job takes about 0.4 h, or 0.8 h with the factor of two. Nobody has measured 24 processes with four threads.

## Where the files lie
- **Read:** 707 files on scratch and /global/cfs, 63.7 GiB of them weights, with O_NOATIME only. cov2d has checked this list: none is protected (sum b3c0bdc5…, in the tests). **If the list changes, cov2d checks it again.**
- **Temporary copies:** in the node's own memory (`/tmp`), never on scratch. Each process holds about 2 GiB at once, so about 48 GiB for 24. The job asks for 80 GiB free there before it starts.
  It deletes this folder at its end, also after an error or at Slurm's time limit. That is the only thing the package deletes.
- **On scratch:** one new folder `/pscratch/sd/j/josephrb/refg1u-<UTC>` with the sent files, a sparse clone at C (more than 900 files and folders stops it), the logs and one tar. The single units never go there.
- **At home:** the tar goes only into `/home/agent/ibu-chi-data/refg1u-closed/fetch-<UTC>/`, a closed folder with mode 700 that must be there already.
- **Size:** a made-up unit written by the real writer has 4.8 kB, so the tar should have about 18 MiB and the unpacked files about 26 MiB at home. Without any compression it would be 46 and 51 MiB. The fetch refuses
  more than 256 MiB: a tar of that size would hold something else than units.

## Steps, each one connect on its own GO, inside cov2d's window
1. **submit:** the pinned inputs hashed in full, the 700 weight files compared by size, one held job, read back, then released. Any doubt after `sbatch` cancels it. The program records the sha256 of each weight
   file, and `ref_g1_139_read.py` compares them with those that OmniFold used.
2. **fetch,** after the job has ended. Read-only. The text part has Slurm's record and all logs; they name units, times and verdicts, never a value of a result. The tar comes only from a job that ended
   COMPLETED with exit code 0. If the job stopped itself at 2.2 h, it holds the finished units only, and the text part repeats which are missing.

Then `unpack_units.py` unpacks the tar in the closed folder. **Nobody opens a unit before the limits are committed and pushed.**
**Once a job has started, the login step refuses a second one.** A repeat needs a changed package, a new review and a new GO.

## Checks
`tests/test_refg1u.py` runs the login step, the job, the fetch and the unpacking on a made-up scratch folder with stub Slurm commands and a real clone, for all 2,180 units, and loads the real program from
that clone. Only the program that unfolds is replaced by a stand-in there. On 24 December 98 faults were planted one by one in copies of the package; the tests found each of them.
Not tested before the real run: Slurm itself, and the speed and memory of 24 processes on one node.

## Still to do
`review` reads the package and runs it once in its closed box (a new kind of job). Then cov2d's fence and the director's signature, one for each step.
