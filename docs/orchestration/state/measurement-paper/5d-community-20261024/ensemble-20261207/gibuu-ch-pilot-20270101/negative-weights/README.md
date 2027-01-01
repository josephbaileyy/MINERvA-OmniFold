# GiBUU on carbon: what the events with a negative weight add

**Not run.** One read-only login step over all 80 files of the GiBUU carbon sample that version 2 compares with. No job.

GiBUU gives some events of the one-pion background (channel 33) a negative weight. They correct the other events and have to be counted with their sign. Our programs keep only weights above 0, so today's prediction is slightly too high. The reading of 1 January 2027 found this in the first file: 150 of 23,767 events, −0.43% of the sum of weights. In all 80 files there should be 10,864 such events of 1,904,367, which is October's count of all events minus the positive ones.

## What it does

1. It makes today's prediction again with the program of 22 December 2026 (`fd_gencmp_rebuild.py`, called by `gencmp139-20261222/rebuild139.py`), both unchanged, with the code files that were sent then.
2. It runs the same functions again with one condition switched in their source: `(w_e > 0)` becomes `(w_e < 0)` for the negative events alone, and `(w_e != 0)` for all events. The program stops if that condition isn't there exactly once.
3. It does both again with a charged-pion mass of 135 MeV, only for the variant without changes (`gen`). The muon-only result's starting-shape term and the older joint tests use that version.
4. It counts the weights of the 80 hydrogen files. There should be no negative ones.

It prints, for each of the nine variants, the negative events' cross section, sum of squared weights and number in every cell of the fine grid (65,856 cells) where there are any. For 135 MeV it prints today's values too, since we have no copy of that file. It also prints the events themselves (momentum, energies, weight, E_avail for both masses, q3).

Every binning in the note is a sum over the fine grid, and so are the 72 cells of the joint tests and the GiBUU/GENIE ratios of the starting-shape term. The corrected values are made at home from today's files plus this part. No second login is needed.

## Checks inside the step

Each is a fault (exit 3) if it fails; what was computed is printed all the same.

- All nine of today's files come out again bit for bit (`AS-NOW.json` holds the sums of their arrays).
- At 135 MeV, today's file comes out again bit for bit as well.
- The numbers of events are those on record: 1,904,367 in all and 1,893,503 positive. None is without a muon or has weight zero.
- The first file has the 150 negative events of 1 January, with the same sum.
- In the two variants without a random muon direction (`gen`, `wonly`), all events give the sum of both parts, within 1e-12, and the numbers of events agree exactly. There, our reader also agrees with the original converter, switched in the same way.
- Hydrogen: 1,529,523 muons, none with weight zero or below.

In the seven other variants each event's muon direction is drawn at random. The negative events get their own random numbers, so today's events keep theirs, and the difference is the negative events alone.

## Reading and writing

- Each file is opened once, one after another, and is compared with its known sum (`INPUTS.sha256`, 183 lines, every path written out) before it is used. Nothing from a file with another sum is used. If a file is missing, the program names it and stops before it opens any. It lists and searches no folder.
- Files below /pscratch are opened so that their access time doesn't move; if that is refused, the file isn't read. The flux file on CVMFS isn't ours, so it's the one file opened in the ordinary way.
- The sent files go into one new folder below /tmp on the login node, and the nine rebuilt files too. That folder is removed at the end, also after a stop. Nothing is written below /pscratch.
- One process, one thread, lowest priority, at most 30 minutes.

## Files

| file | what |
|---|---|
| `negative_weights.py` | the program |
| `AS-NOW.json` | sums of the arrays in today's nine files |
| `read_head.sh.in`, `read_tail.sh.in` | the shell lines around it |
| `build.py` | makes the next three; `--check` compares them |
| `INPUTS.sha256` | the files it reads, with their sums |
| `read_remote.sh` | everything that is sent |
| `connect_negw.sh` | the launcher: the small test's own, with one mode `read` |
| `test_negative_weights.py` | the tests, with invented events |

## Tests

`python3 -B test_negative_weights.py`, about 20 seconds, needs numpy. They run the real sent script on invented files. Today's files are made there by December's program itself, without this package. The negative part is compared with an own calculation from the invented events. Planted: a changed product, wrong numbers of events, a converter or reader without the switch, and files that are changed or missing. The tests also check that no access time moves and nothing is left behind.

`python3 -B test_negative_weights.py --size DIR` runs it once with files of the real size and prints time and memory.
