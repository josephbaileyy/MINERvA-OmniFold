# Second round's first tests: submit and fetch of the two jobs

**State:** tested on stand-ins, not run (loop-tests, 2026-12-29). It authorizes nothing: each connection needs the director's GO and cov2d's window.
The rules and the code are in `../code-20261229` (its `README.md`). This folder only brings the jobs to NERSC, and their logs and products back.

| job | what runs | limit |
|---|---|---|
| `sr_test0` | 58 fits that unfold nothing | 1:00 |
| `sr_methods` | the unfolds of the case that the director names: 43, 15 or 32 | 1:30, 0:48 or 1:12 |

One m5425 CPU node each, never both at once: at most 2.5 node-hours.

## To run, each connection with its own GO

```
bash connect_round2.sh <sha256 of this file> <cov2d token> submit test0 <sha256 of the case file> [--check-only]
bash connect_round2.sh <sha256> <token> submit methods <round2-UTC> [--check-only]
bash connect_round2_fetch.sh <sha256 of this file> <token> fetch <round2-UTC> <test0|methods> [--check-only]
python3 -I -B unpack_round2.py <OUT> <round2-UTC> <test0|methods>
```

- **The case stays closed,** because it says something about an earlier result. The director writes it into `/home/agent/ibu-chi-data/round2-closed/case.txt`: line 1 is `all`, `3` ("3 alone") or `3-13` ("3 and 1 + 3"), line 2 at least 32 random hex digits. The signed line names only the file's sha256.
- **No receipt names it.** The launcher sends the case only if the file has that sum, and `remote-commands.txt` keeps the sum. The login step doesn't print how many runs the second queue has. But its sums of the manifest and the queue, and the second job's time limit in the queue, would tell someone who looks for it.
- **The case is fixed with the first job.** Its manifest holds it, and both jobs share one folder.
- **After a technical failure** a job may run once more: `submit <test0|methods> <round2-UTC> repeat`, on its own signed line. A job that stopped at a check isn't repeated.
- **The second job** starts only if the first ended with its controls passed, or stopped at its time check. In every other case it asks for the director.
- **If the first job dies before the columns are finished,** the folder can't be continued. The first form then makes a new one.

## Files

| File | What it is |
|---|---|
| `mk_round2.py` | writes all files below, except `files.txt`, from the reviewed package of the test without W (`../../../loop-tests-20261224/launch-w`). **Its five lists are all the differences** |
| `submit_remote.sh`, `connect_round2.sh` | the login step and its launcher |
| `fetch_remote.sh`, `connect_round2_fetch.sh` | the read-only fetch and its launcher |
| `unpack_round2.py` | shows the fetched logs, checks the products and unpacks them |
| `code.sha256`, `files.txt` | the files of the clone, with their digests at commit `C` |

## What is new against that package

- **Two jobs in one folder.** For the second job and for a repeat, the login step makes no folder and no clone. It checks that the sent files are the same and the clone is unchanged, and runs the job's own preflight.
- **Test D's nine stored runs** are read at the first login and must carry their pinned sums. If one has been tidied away, that shows before a job is in the queue.
- **The time limit** comes from the program and must be one of the four above.
- **Room:** 20 GiB and 1,300 files and folders for the first submit, 8 GiB and 700 for a later one. By the test's count, both jobs end with at most 988.
- **Fetch:** one job per connection. At most 900 MB; the columns stay at NERSC.
- **The folder at home,** `/home/agent/ibu-chi-data/round2-closed`, must have its line in `codex-closed.tsv` before the first fetch.

## What is read at NERSC

| What | By | How |
|---|---|---|
| the six inputs of the loop tests | the first login step | size only |
| | the first job | hashed and copied through O_NOATIME; the runs read the copies |
| the old cluster file | the first job, once | as test D read it |
| test D's nine runs of today's method, in `loop139-20261226T080948Z/run/runs` | the first login step, both jobs | in the ordinary way; our own files |
| the jobs' own folder `round2-<UTC>` | everything here | in the ordinary way; the fetch reads what it sends home with O_NOATIME |

Nothing is written outside the jobs' own folder.

## More

- **If the code changes,** `C` changes in `mk_round2.py`, and perhaps the six test counts; a test compares them. `python3 -B mk_round2.py --repo <clone> [--check]`
- **Tests:** `python3 -B tests/test_round2.py`, 17 tests, about two minutes one after the other. One of them sends the made-up runs of the code's own tests through fetch and unpacking and asks the real reader for the same answer. 52 planted faults: 51 are noticed, and the last one changes nothing, because the next check refuses the same call.
- **Not tested here:** the connection, the clone from GitHub, NERSC's own Python, the real inputs, eight real fits side by side, and the times.
