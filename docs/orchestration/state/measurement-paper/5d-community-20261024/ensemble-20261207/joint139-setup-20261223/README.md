# The setup runs of the joint generator tests at 139.57 MeV

**State:** second submission, not run. `C`, the frozen commit, is a4ba72c59a2325fd1d84ead58841fd7a81b491d9, the merge of #2845, the last change to the programs.

**The first submission stopped on 2026-12-23 in its first job, before any experiment** (folder `joint139setup-20261223T161311Z`, code c7e36f6f3a76a18345505f3be35b66620c3d7233, 0.010 node-hours).
The other 15 jobs were cancelled without a charge. The fetch's output is `receipts/fetch-20261223T223807Z/s.out.txt` in commit 51ad76d99e03746df57bc2caed2f1912f94ba796, on the branch
`receipts/nersc-20261224`; it was not on main when this was written. The bank folder holds 32 files that its list didn't name. Since then, by amendment 3 (sha256 0d5f766d47085eeb69ec3a19239456e1d3622f153d4c96833f29da0df705b8fb):
- the experiments draw a fixed list of 33 interaction bands, without `Rvp1pi`;
- the setup file names the 32 files as present but not used (`"unread"`, with the reason): `Rvp1pi`, and the GEANT bands, which the experiments read from the folder of the detector universes.

That folder stays where it is. The submission script accepts it, by its full name, as the only earlier run. Its 0.010 node-hours count towards the limit of 12, but the programs only add up the jobs of
their own list.

`submit_remote.sh`, `connect_joint139setup.sh` and `setup.in.json` are generated from it. The list has 16 jobs on 17 nodes.

**What runs** (declaration, sections 4 and 8; the list is `nd-unfolding/joint139/setupjobs139.py`'s): simulation only, about 8.8 node-hours expected, limit 12, on m5425.

**Largest possible charge: 26 node-hours, 14 above the limit.** A job starts only while the charges are below 12, but jobs that have started finish. This is the sum if every job
before the last four pilot jobs runs up to its time limit of 2 hours, on 13 nodes in all. The four then don't start. If they do, the total stays below 20. `setupjobs139.py largest`
prints the number for the setup file. The rules are in amendment 1, clarification 1 (sha256 efe5cef09bbe835620e9d32533da3500554c255d2ff64512b8d2e9ddb38961be), section 3.

| Jobs | What | Waits for |
|---|---|---|
| `start` | the sha256 of every input, 757 files, and that the two folders of universes hold no file besides these and the 32 named ones | the release |
| `flux` | control 2: the weighted mean of the 100 flux versions, within 1% of the central flux in every test cell | `start` |
| `pilot-1` | the first 40 experiments of the spread pilot, and the same 40 a second time on another node | `flux` |
| `pairs-1` to `-5` | the 16 half/quarter pairs of each of the five generators | `start` |
| `fits-1`, `-2` | the 12 noise-free fits | `start` |
| `rfits-1`, `-2` | the same fits with the changed ratio files (amendment 2), only for generators with affected cells, up to one fifth | `start` |
| `pilot-2` to `-5` | the other 160 pilot experiments. Each job starts only if the charges plus 1.15 x `pilot-1`'s charge per node for each pilot job still to do are at most 12 | `pilot-1` passed, all others ended |

If `start` or `flux` fails, Slurm drops every job that waits for it. No job compares the data with a generator. **Nobody computes r before the director allows it,** with a line that names
the sha256 of the frozen V: `GO-JOINT139-R <date>T<time>Z V <sha256>`.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_joint139setup.sh <sha> <token> submit`: a new scratch folder, a sparse clone at C, the whole list with the first job on hold,
   read back from Slurm, then released.
2. `bash connect_joint139setup.sh <sha> <token> fetch <folder name>`: the report (what is missing, the charge, the peak memory), the end of each
   job's log, and the digest of every file with one sum over that list. Read-only.
   Go on only after the last job has ended: a job that still runs can add files.
3. `bash connect_joint139setup.sh <sha> <token> copy <folder name> <sum>`: one tar with the products to `s.out`, only if the list still has that sum and holds
   all 80 half-simulation files. Read-only. The launcher refuses unless `ibu-chi-data` and the closed folder below are on Codex's closed list.
4. At home, no connection: `python3 -I -B unpack_setup139.py <s.out> <new directory> <sum>`. It compares every file in the tar with fetch's list by that sum, so a cut or
   changed copy is refused, and then unpacks.

**The 80 half-simulation files** (16 for each of the five generators) also serve the closure tests. They go into a folder of their own,
`/home/agent/ibu-chi-data/joint139-half-closed`. Nobody opens them before `FREEZE.json` is bound and the director says so. The one exception is `setup139.py shifts`, which has to
read them for the shifts that `FREEZE.json` names. **It may run only after the line that CLOSURE-139 gets for this use is bound and on main,** for all five generators. The first line
(`docs/orchestration/state/v2-20261130/closure139-20261222/FIVE-TRUTHS.md`) names the stopped run's setup file. `FIVE-TRUTHS-AMENDMENT-1.md` beside it has the line for this submission's, `HALF_ALLOWED` in
`setup139.py` names that file and line, and `shifts` refuses any other line or setup file. Its output is used for `FREEZE.json` only; nobody grades a closure test from it. It prints nothing about a closure test. `s.out` holds them too and stays closed.

**If the submission stops,** the login step cancels every job of the list: by the numbers in `run/jobs.tsv`, then by each name, then whatever `squeue` still lists. It says
"cancelled" only if `squeue` lists none any more, and prints the job numbers. The same text is in `stopped.txt` in the run's folder, and `fetch` prints it. **If the connection breaks** (ssh returns 255, or no `SUBMITTED` line comes
back), jobs may be queued. The login step can go on for up to 16 minutes after its start, so wait until then, and then look for jobs named `j139s_…` on
their own GO. The submission refuses while such a job is queued, and after one has started, except for the run of 23 December. **A failed job** is not repeated by any program; it needs its own GO.

## What it is made from
- **The setup file** (`setup.in.json`) is written by `runfile139.py` in a clone of C with `cone.txt`'s directories, the same clone that the login step makes. The input
  sums come from `../inputs-139-20261211/inputs-139.json` and from order 3's receipt.
- **The clone** holds about 2,170 files and folders, 47 MB without `.git` (measured here at C). More than 3,500 stops the login step.
- **The scripts:** the first part of the login step and the launcher are small139's with the edits in `mk_joint139_setup.py`. `../small139-20261222/README.md`
  explains the environment check and the code copy.
- **Access times:** the jobs read the shared input files without moving their access times, because other jobs watch them (`nd-unfolding/joint139/noatime139.py`).
  A file that can't be opened that way stops the job. That works only for our own files, so the login step first looks at the owner of each and submits nothing if one isn't ours.
- **The environment** is version 2's central fits' (Python 3.11.14, NumPy 1.26.4, LightGBM 4.6.0). Each job checks it. `job139.sh` sets 32 OpenMP threads and 4 for OpenBLAS.

**Generated files:** `python3 -B mk_joint139_setup.py [--check]`. **Tests:** `python3 -B tests/test_joint139_setup.py`. The login step runs for real on stub Slurm commands, with a
real sparse clone. **Replaced in the tests:** the input files, the checks of the committed ratio files, the clone from GitHub, and Slurm. The jobs themselves are tested in `nd-unfolding/joint139`.
