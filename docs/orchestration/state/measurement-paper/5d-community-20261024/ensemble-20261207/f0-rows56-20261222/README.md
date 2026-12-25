# F0 rows 5 and 6: design of the package (eav139, 2026-12-22)

**A design, approved by the director on 2026-12-22 (F0-ROWS56-1222). It authorizes no run.** It covers the 8,323
A7 calibration and power members, reproduced at DEF 135 (GPU-PLAN-1221 (B)). Whatever comes out is labelled the
**unfixed comparison**. Rows 5 and 6 are not in version 2 (DIR-RULING-F0-ROWS56-NOT-IN-V2-1220).

## The director's answers (F0-ROWS56-1222, 2026-12-22): yes to all four, with these conditions

1. The packed smoke runs **two waves** of 4, and compares each of its members with its reference by the class's own rule. A member over 751 s or
   over 56 GiB goes back to the director.
2. The tar is written under a temporary name, synced, read back, every file checked, and renamed. Only then does the task remove its own loose files,
   **by their exact list, never by a pattern**. If any member fails, nothing is removed. The director reads that code in full.
3. The loose references go after the verdict, in a cleanup with its own GO.
4. One producer holds only if the gate over all 8,323 records passes. Until then row 6 is expected, not shown.

**Rank:** after version 2 is on main, the T1 work and the reruns. No NERSC step while the hold of 2026-12-22 is in force.

## The decisions, as asked

| | question | proposal |
|---|---|---|
| 1 | How many members per node? | **4** (rows 1–4 ran 2). First a packed smoke at 4 with one row 5 and one row 6 member per wave, at most 0.5 node-h. |
| 2 | How are the output files kept? | **One tar per job.** Loose files would add about 101,000 inodes. |
| 3 | How are the 8,323 references staged? | As **loose files** under the stage's present credit rule (8,323 inodes), unless cov2d accepts reading them from the pinned `f0b.tar`. |
| 4 | One producer for all members? | **Yes, `4f5a613f383d3776db0be64eccc05e2d89af4a86`,** confirmed from every reference's own record before any submit. |

## The members

`roster_check.py` (output: `roster-check.txt`) reads the two committed records and passes:

- Each of the 7,176 + 1,147 references in `SHA256SUMS.f0b:143-8465` is made by exactly one task line of
  `state/s5p/prod/tables/`. None is missing and none is made twice.
- The lines differ only in seeds, tag, output folder, hypothesis and, for row 6, the alternative. The inputs, their
  sha256s, 5 iterations and 32 threads are the same in all of them.
- No line has `--no-nuisance` or `--mc-fraction`. Row 4's lines had both, so row 4's result does not carry over to the
  nuisance draw.

Each member is one seed in one run, as the declaration requires.

**The member table** (`make_rows56_tables.py`, `tables/`): the 8,323 members come from 11 commands that differ only in the seed, so the table holds the
11 commands once and one row per member. `expand` gives a member's full record, in the form rows 1–4's table uses. Its tests compare 55
members' commands with the ones that rows 1–4's own builder makes.

## The producer (decision 4)

- **Row 5:** all 7,176 products record `s5p_nullexp.py` at sha256 `789271bb`
  (`state/2d-closeout/stageF/methods/m2-archive/m2_archive_results.json`: 1,365 + 1,366 + 1,343 + 1,351 + 1,751). That is
  the file at `4f5a613f`.
- **Row 6:** that record does not count the power products. The commits that prepared the later production steps
  (`55a41765`, `5dc0fee2`, `ae85b7f2`, `b93445c4`, `5c0ec169`, `756e1d6c`) change no module the unfold imports, by
  their file lists against `4f5a613f`. So the same producer is expected, not yet shown.
- **One member has already run on it.** The first row 5 member (GENIE_2_12_10_CV, seed 1220000) passed in pilot-c's
  re-smoke on two GPU nodes with this producer (`pilot-c-run-20261209/resmoke-verdict-20261210.txt`). The wrapper compares
  the producer's code with the reference's record before it unfolds.
- **The gate:** after staging, `postrefs` prints all 8,323 records and `resolve_rows56.py` judges them. A second code record in either row stops
  the package and comes back to the director, as it did for row 4.

## Cost (decision 1)

Every figure here is measured, unless it says estimate.

- A GPU node gives a job 128 CPUs and 229,802 MB. A member's step takes 32 CPUs and 56 GiB, so four fit. Rows 1–4 ran
  two, which left half of each node's CPUs idle.
- The row 5 pilot member took 485 s and 444 s, and used at most 25.7 GiB, with one other member on the node.
- Row 4's steps took 605–719 s at two per node. Those jobs' own overhead was about 50 s.

| members per node | time per member | node-hours for 521 jobs of 16 members (estimate) |
|---|---|---|
| 2 | 485 s | 568 |
| **4** | 485 s: no slowdown | **288** |
| 4 | 631 s: 30% slower | 372 |
| 4 | 751 s: 55% slower | 442 |

Nobody has measured four of these members on one node. The packed smoke does, and sets the time limit (1.5 times its
largest member time, as for rows 1–4) and the cap that goes in the submit form.

**Jobs:** one array of 521 tasks, 16 members each in 4 waves of 4. A task holds members of one row only. The throttle is
the director's and cov2d's to set.

## Files and space (decision 2)

One row 4 member leaves 1,488,943 bytes in 9 files and 2 folders. I assume the same for rows 5 and 6: 12.4 GB.

| | inodes at the end, references included (estimate) |
|---|---|
| loose, as for rows 1–4 | about 101,000 |
| one tar per job | about 10,400 (four files per task: tar, list, log, setup log), plus up to 7,040 while 40 tasks run |

**The tar step, inside each task:** all 16 members must pass. The task then writes one tar and a sha256 list, reads the
tar back, checks every file against the list, and only then removes its own loose copies. If any check fails, the loose
files stay and the task fails.

**The code:** `task_tar.py`. A member leaves nine files and two folders, each named in its docstring; any other name in the member's folders refuses
the whole task. The order is: read and check all members, write and sync, read back from the file system, compare every file, check that no loose
file has changed, rename, remove. A refusal (exit 3) removes nothing. Exit 4 means that the tar is complete but some loose files could not be removed.
`task_tar.py check <tar> <list>` is the same check for use at home.

**Reading the tars back:** `open_tars.py` writes the 521 tars out as loose files on a node's own disk, so the F0 class verifier's code reads them
unchanged. It takes each submit folder with its committed fetch. Every tar must be the one the fetch hashed, every task must have exactly one, and
each must hold its own members' nine files. Each member's comparison must be of the product in the tar and of the reference in the table. A test runs the verifier's own member reader on the result.

## Checks and the job (`gates/`)

- **`rows56_gates.py`** runs rows 1–4's own checks (`f0_gates.py`, unchanged) on this table: credit of each staged file, the census, the
  protected paths, the submit line, and one member's run and comparison. Its docstring lists what it adds.
- **`resolve_rows56.py`** is the gate of decision 4. It reads the 8,323 code records and passes only if each row has one record, that
  record names exactly the nine files and two settings `s5p_nullexp.py` writes, and `4f5a613f` holds every file in it. Until its result is in the tables, nothing can be planned or started: the checks refuse
  a table without a producer.
- **`sbatch_rows56.sh`** runs one task: 4 waves of 4, then the tar. A wave with a failed member is the last one. The member names come from the table,
  never from the command line.
- **The packed smoke** runs 8 members with 8 different commands, two of each row in each wave, then the tar step. The time limit of the array job must be
  at least 1.5 times (the smoke's time outside its waves + 4 times its slowest member). The checks read this from the smoke's fetch.
  They refuse a smoke member over 751 s or over 56 GiB, and one without a measured memory use.
- **Space:** the free space and inodes that the array job asks for must cover at least what it writes, computed from its tasks and throttle (`space_floor`).
- **Reruns:** a second submit must list the tasks to repeat and name every earlier run. A task whose tar exists is refused. A submit that stopped before
  its job also leaves a folder; the next full submit then names it as earlier. A task list over 56 characters is refused, because Slurm shortens long
  lists in the read-back that the login checks. Such a rerun goes in parts.

## Launch scripts (`launch/`)

One connect per call, each with its own GO and cov2d window:

| mode | what it does at NERSC |
|---|---|
| `postrefs` | after the stage: reads all 8,323 references and prints their code records; submits nothing |
| `packsmoke` | full check of the inputs, then one debug node |
| `submit` | full check of the inputs, then the one array job, planned from the smoke's committed fetch |
| `fetch` | prints the job's records, logs and file hashes; reads nothing inside a tar and prints no npz |

- They are rows 1–4's scripts. Each `carryover-*.diff` shows every line that differs, and a test recomputes them. `fill_rows56_pins.py` writes the
  file hashes that the login and launcher check.
- **New in the login:** one array job in place of a list of jobs, so the read-back also checks the array's task list and throttle, and a cancel handles
  an array's id. The free inodes must hold the plan's need, as well as the free space.
- A job is submitted held and released only after its read-back. If anything stops the login before the end, the job is cancelled.
- **Fetch:** a finished task has its members' logs in its tar, so the fetch prints member logs only for tasks that did not finish, at most 400 files.
- The tests use a made-up NERSC. Nothing here has run there.

**Not tested against the real NERSC**

| what | what we know | what is left |
|---|---|---|
| the read-back of a large array (`scontrol`, `squeue`) | our earlier arrays there show the same forms: 975 tasks (`ensemble-20261207/ll5d-launch-run-20261218/fetch-20261219T012157Z/s.out:84853`), a list of single tasks (`ensemble-20261207/ll5d-launch-run-20261220/fetch-20261220T035122Z/s.out:351`). The scripts' patterns accept every array id in those logs | the form for 521 tasks with this throttle; if it differs, the login stops and cancels the held job |
| the accounting rows of an array and its steps (`sacct`) | `arrays-a-run-20261211/fetch-20261221T172333Z/s.out.txt` has them for 22 tasks | nothing known |
| the submit line that `sacct` gives for each task of an array, which the fetch checks | seen for single jobs only | first seen at the production's fetch. If it differs, the fetch says so and prints no job rows; it changes nothing at NERSC |

The packed smoke is a single job, so it can't show any of these array forms.

## References and inputs (decision 3)

- The bank, the detector files and both inputs are the ones staged for rows 1–4. The four `rho` files are the same
  in-place files as row 4's. The three `altR` files of row 6 are in the repo. Nothing else new is read.
- The references are in HPSS `f0b.tar` (1,590,736,896 bytes), where rows 1–4's came from. Rows 1–4's stage took 222 of
  them.
- **The stage** (`stage/`): `connect_refs56.sh` makes two connects. The first makes the references' own root,
  `/pscratch/sd/j/josephrb/eav139-f0-refs56-20261222`, and writes the table there. The second reads `f0b.tar` once as a
  stream and writes only the 8,323 listed files (1,540,648,097 bytes). Each is checked against its sha256, and none gets
  its final name until all have passed. A `RECEIPT.json` with verdict PASS comes last.
- **Reused code:** both steps are the programs that ran on 2026-12-15, with the six edits listed in `make_refs_stage.py`. The
  launcher is rows 1–4's without its other two steps (`carryover-launcher.diff`). The references need their own root because
  that program never runs twice in one root.
- The rows 1–4 stage root must still be whole. I have not checked it since rows 1–4 ran. The package's preflight re-hashes every
  staged file before a submit.

## Order of work

1. The director's decisions on this page.
2. The package PR: member table, stage of the references, gates, packed smoke, array job with the tar step, fetch. Tests
   and mutants for each.
3. Stage the references, then read all 8,323 code records. Then the packed smoke. Then the submit.
4. The class verdict. The F0 pre-verdict gate (`f0_preverdict.py`) and the verdict script (`verify_f0_class.py`) accept rows 1–4 only: their member table,
   job lists and submit folder names. Rows 5–6 need their own versions of both. **They are not in this package.** They are needed only after the
   production.

Each NERSC step has its own GO and cov2d window. This work ranks below T1's deploy and the production rerun, and the
~1,500 node-h reserve (GPU-PLAN-1221 (A)) stays untouched.
