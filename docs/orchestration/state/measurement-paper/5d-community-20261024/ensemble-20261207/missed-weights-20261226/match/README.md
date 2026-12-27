# The match of the missed events with their true weights

**State:** it ran once, on 27 December 2026, and **passed** (job 63976918, 130 s). It authorizes nothing: each connection needs a plan line, the director's GO and cov2d's window.

**The result**

| What | Result |
|---|---|
| Events matched | 32,849,103 in 12 playlists, one to one; 8,999,007 of them missed |
| The 167 variations | all checks passed |
| Before, with the central weight in missed events | in one of 16 regions the summed weights of MaRES_1 are off by up to 11.9 %, those of MaRES_0 by 11.4 %: the two largest |
| After, with the events' own weights | every fine cell agrees exactly with the truth list, in all 167 variations |
| Variations in which nothing changes | 8: EtaNCEL, MaNCEL, NormDISCC and NormNCRES, both directions each. There the missed events' own weights are the central ones |

The report has sha256 `7c6daed904110abab29d40d61c060dfd8f04cbe87d871abd252b82ad2d46cf00`, and the map in the project space `c780ae74510818d07ace197a37f365a356116ef9997e9f7c16976979608400e2`
(`missmap-20261227T011354Z/miss_map.npz`). Submit and fetch are in `receipts/`; both were committed before anybody read them. The report itself is inside the fetch's `s.out.txt`, and `unpack.py` writes it out.

**Why:** a simulated event that the reconstruction missed carries the central weight in every variation (`runEventLoopOmniFold.cpp`, `AppendTruthOnlyMisses`).
Its own varied weight stands in the list of all true events, in another row order. This job finds the row of every event in that list.
With it, all weight-only variations of version 2 are made again (next package). The central value doesn't change.

**What runs:** one job, `missmap`, on one CPU node of m5425 for at most 30 minutes (0.5 node-hours).

1. `miss_job.py copy` copies 335 files (`cv.npz`, and the weights of 167 variations in both lists; about 44 GB) from `eav139-b1-run2/out/bank_v2` into the
   node's memory. It doesn't move their access times, and it compares every sum with `inputs-139.json`.
2. `miss_map.py` matches the 32,849,103 events of both lists, playlist by playlist, by their five true variables bit for bit. Then it tests all 167 variations.
3. `miss_job.py check` tests the finished map once more, by the order of the rows.
4. The map (0.17 GB) goes into the project space, `/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226/missmap-<time>/miss_map.npz`, is read back and compared.

**When it stops.** One failure of any kind ends the job, and no map is stored. No event is left out, guessed or given a stand-in:

| It stops if | Limit |
|---|---|
| two events of one playlist have the same five variables | none allowed |
| an event of one list has no partner in the other | none allowed |
| the missed events aren't the last rows of their playlist, or there aren't 8,999,007 of them | exact |
| the missed events aren't in the order of the truth list | exact |
| a missed event doesn't carry the central weight, in any variation | exact |
| a seen event's weight differs from its partner's, in any variation | 2.4e-7 of the weight, twice the rounding of the saved numbers |
| with the true weights put in, the events of a fine cell don't add up to the truth list; a missed event has the same number in both sums, so this tests only the seen ones | 1e-6, in every cell and variation |

These are the checks of the 2D matcher (`2d-closeout/stageB/diagnostics/p5/build_miss_override.py`, KNOWN_ISSUES 114): equal lengths, stand-in weights on the missed
rows, unique events, every one found, increasing order, and the rest equal to the seen events. The 2,801 events without a true q3 or W take part like all others:
they are matched, and the weights of the seen ones are compared in all 167 variations. For a missed event only the central weight can be compared, because no other list
has its varied ones; a wrong partner with the same central weight is caught by the order.

If the two lists don't fit, `explain.log` says for every playlist how many events look alike and how many stand alone. Then nobody runs it again: the log goes to
the director, who decides. If only the kind of "no value" (NaN) differs, that is a small change; otherwise the original event file is used instead.

After a time limit a file `miss_map.npz.part` could be left in the project space. It is not a map: the next package takes only `miss_map.npz`, only if the job wrote DONE, and only with the
sum in the fetched report.

**What it prints:** counts, sums, verdicts, and for each variation the ratio of simulated to true weight in the 16 regions before and after. That is a property of the
simulation. No cross section is made or read.

| File | What it is |
|---|---|
| `nd-unfolding/missed_event/miss_map.py`, `test_miss_map.py` | the matcher and its 15 tests, written by an open Codex lane, unchanged |
| `nd-unfolding/missed_event/miss_job.py`, `test_miss_job.py` | the copy, the check of the order, the explanation; 5 tests |
| `job.sh` | the job |
| `inputs.txt` | the 335 files the job opens on scratch, by full path; the login step checks its sum and compares it with `inputs-139.json` |
| `submit_remote.sh` | the login step: queue, balance and scratch limits; a clone of the listed files; the tests above with the job's Python; one held job, checked, then released |
| `fetch_remote.sh`, `unpack.py` | the read-only fetch of logs and report, and writing the report at home |
| `mk_launch.py`, `connect_missmap.sh` | the launcher and its generator: small139-20261222's, with the names, two checksums and the depth of its folder changed, and the hub's stop file as one gate more |
| `test_launch.py` | from the submit to the report at home, with the real programs on a small made-up bank, also with two events alike and with one wrong weight |

**Room:** scratch, one new folder with at most 150 files and folders and 1.2 GiB, nearly all of it the clone (it brings the repository's history, 0.8 GB). Project space: one file, 0.17 GB.

**Measured here:** on 32.8 million made-up events the match took 21 seconds and 2.2 GiB with 16 threads. The rest of the time goes into copying and reading.

**Commands:** `connect_missmap.sh <its sha256> <window token> submit`, later `… fetch missmap-<UTC>`; with `--check-only` they stop before they connect. A run that has
started is never continued or repeated.

**Tests:** `python3 -B test_launch.py`, `python3 -I -B nd-unfolding/missed_event/test_miss_map.py` and `…/test_miss_job.py`.
