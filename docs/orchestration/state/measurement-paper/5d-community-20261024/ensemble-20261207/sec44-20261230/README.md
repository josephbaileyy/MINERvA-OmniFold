# Two further tests for Sec. 4.4: launch package

**State:** not run, and it can't run yet. The director binds both plans after the release. Then their sums go into the two programs (below), that change is merged, and its merge commit goes into `C` in `mk_sec44.py`.
Until then `mk_sec44.py` writes nothing, so there is no launcher.

| Job | Program | What it does | Limit | Expected |
|---|---|---|---|---|
| `sec44_res` | `nd-unfolding/resolution139/resolution_139.py` | eight unfoldings with a muon resolution that is wrong on purpose | 1:15 h | 0.6 h |
| `sec44_eav` | `nd-unfolding/eavail_feature139/eavail_feature_139.py` | six unfoldings and binned IBU: which part of the method loses the added E_avail feature? | 2:15 h | 1.1 h |

Each job has one whole CPU node of m5425, regular queue: at most 3.5 node-hours together, about 1.7 expected. They may run at the same time. Simulation only. The rules are the two plans named in the programs' READMEs; each test has its own.

## Still missing
| Where | What | From |
|---|---|---|
| both programs | `PLAN` | the director's binding |
| `mk_sec44.py` | `C` | the merge that brings both to main |

After that: `python3 -B mk_sec44.py` writes `inputs.sha256`, `submit_remote.sh` and `connect_sec44.sh`; `--check` compares them. The launcher then needs its row in `login-pins.txt`.

## Inputs, hashed in full before any job exists, and again by the programs
| File | Path on scratch |
|---|---|
| events, 139.57 MeV | `eav139-b1-run2/out/of_inputs_5d_v2.npz` |
| Sec. 4.4's numbers, only for the control that "today" repeats its five cells | `feat139-20261226T094446Z/out/numbers.json` |
| Sec. 4.4's control, only for the control that "nothing changed" gives the same bytes | `feat139-20261226T094446Z/out/control2.npz` |

Both of Sec. 4.4's files are taken by the sums in its committed record.

**They are opened with O_NOATIME only,** because other jobs watch the access times. If that fails, the step stops.

## Steps, each one connect on its own GO, inside cov2d's window
1. **submit:** one new folder `/pscratch/sd/j/josephrb/sec44-<UTC>`, the sent files, a sparse clone at `C` (more than 1,200 files and folders stops it), all three inputs checked, a hard link tried (the programs need them). Then two held jobs, each read back; only when both are right are they released. Any doubt after the first `sbatch` cancels both, by number and by name.
2. **fetch,** after both jobs have ended. Read-only.

If a connection breaks during the submission, look for jobs named `sec44_res` and `sec44_eav` on their own GO before anything else.
**A job that failed can't be repeated with this package:** once a job has started, the login step stops at its folder. The other job's results come home all the same.

## Who sees what
- **A fetch puts the results only into `/home/agent/ibu-chi-data/sec44-closed/fetch-<UTC>/s.out`,** a tar. The folder must be there before, ours and with mode 700, or the launcher refuses. `unpack139.py` unpacks it there and prints names, no number.
- **A job that Slurm doesn't call COMPLETED with exit code 0 gives no results,** only its logs.
- **The rest of the fetch is committed, and this repository is public.** It holds Slurm's record, the log lines that `public()` in `fetch_remote.sh` knows, and one sha256 of the list of all results. It shows whether the controls passed. Any other line is only said to exist.
- **Two reads, once each,** with the programs' own `read`, after the director's word. Whoever runs the jobs opens no product.

## Where it comes from
The login step and the launcher are made from those of `feat139-20261224`, which ran on 26 December. New are the second job, one state per job in the fetch, and the names. `tests/test_sec44.py` runs the login step, both jobs, the fetch and the unpacking on a made-up scratch folder, with stub Slurm commands and a real clone. The programs are replaced there; they have their own tests.
