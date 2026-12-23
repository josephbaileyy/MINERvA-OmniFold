# The power and calibration run of the joint generator tests at 139.57 MeV

**State:** draft, not run. `C`, the frozen commit, is empty until the frozen files are on main (`design.json`, `inputs.tsv`, `V.npz`, `pilot-design.json` and the shifts files, in
`docs/orchestration/state/v2-20261130/joint139-20261223/frozen`). Then `mk_joint139_main.py` writes `run.in.json`, `submit_remote.sh`, `fetch_remote.sh` and `connect_joint139main.sh`.

**What runs** (declaration, section 4, with amendments 1 and 2; the list is `nd-unfolding/joint139/rounds139.py`'s): simulation only, on m5425. 1,200 power experiments, then up to ten
rounds of calibration with up to 200 experiments for each generator. 314 jobs if every generator has a claim, each waiting for those before it. No job starts a round that would
go over 240 node-hours. The jobs stop by themselves; nobody decides anything during the run, and nobody reads a status file.

**How to read this package:** three of the four generated files are the setup runs' files (`../joint139-setup-20261223`, read by the review lane) with the edits listed in
`mk_joint139_main.py`. Each edit must fit exactly once. What is new:
- The login step copies the 37 files of `inputs.tsv` from scratch into `inputs/` beside the clone, each compared with its sha256, without moving its access time. The design names them there.
- It stops unless the account's number is the one in the run file, because the jobs use it to tell our own cancellations from NERSC's.
- After a broken submission it cancels by the numbers written down, then by name only the one job whose number may be lost, then whatever `squeue` still lists. 314 calls by name would take minutes.
  The first job, on hold, goes last, after two looks in a row found no other job. If another job can't be cancelled, the first stays on hold, so that nothing starts.
- `fetch` lists an experiment of a complete batch once, not again under `run/work`, where it has a second name.
- `copy` needs only `ibu-chi-data` on Codex's closed list. There are no half-simulation files here.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_joint139main.sh <sha> <token> submit`: a new scratch folder with `code/`, `inputs/` and `run/`, the whole list with the first job on hold, read back, then released.
2. `bash connect_joint139main.sh <sha> <token> fetch <folder name>`: the report, the end of each job's log, and the digest of every file with one sum over that list. Read-only.
   Go on only after the last job has ended.
3. `bash connect_joint139main.sh <sha> <token> copy <folder name> <sum>`: one tar with the products to `s.out`. Read-only.
4. At home, no connection: `python3 -I -B unpack_main139.py <s.out> <new directory> <sum>`. For the evaluation, a clone at C goes beside it as `code/`, and the gathered files as `inputs/`.

**If the submission stops or the connection breaks,** the setup runs' README holds, with two differences: the jobs are named `j139_…`, and the login step may take SECONDS (in
`mk_joint139_main.py`) plus three minutes. After a fault in the run, `rounds139.py end` runs only if the director's amendment says so, on its own GO.

**How long the submission takes:** about 12 minutes for 314 jobs, by the setup runs' 2.0 seconds per job. SECONDS is 30 minutes, which also covers 4 seconds for every job.

**Still to be set, from the setup runs:** the largest size of the copy (their products' sizes), with the time that a copy of that size needs.

**Tests:** `python3 -B tests/test_joint139_main.py`. The login step runs for real on stub Slurm commands, with a real sparse clone of HEAD plus a made-up set of frozen files.
**Replaced in the tests:** the inputs, the checks of the design and of the committed ratio files, the clone from GitHub, and Slurm. The jobs themselves are tested in `nd-unfolding/joint139`.
