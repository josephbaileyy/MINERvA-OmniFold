# V2-COVCMP, the 2D half

**What it is.** The separate 2D result's bias, the bias's standard error, and the spread, per bin and per tune, from its
existing 300 pseudo-experiments. The declaration is `../DECLARATION.md` (sha256 18dce403..., bound at 234dada4).

**State: it has run once, and its results are on main.** The projection half ran on 2026-12-23 (#2757). Its
`../projection/run-20261223/bins-own.tsv` holds every column of the two tables below, at full precision.
`rebuild_bins.py` makes both tables from that file again, byte for byte. The tables themselves were never committed.

**Lanes that must not see T2A results** (`tune-generator` and COVFIX, for example) must not open `bins-own.tsv` or run
`rebuild_bins.py`: these numbers come from the T2A pseudo-experiments.

| table, kept only in the project machine's protected store | sha256 |
|---|---|
| `bins_G18.tsv` | `b33b5ed5f178cffc49e558cb36e5c878c41d370f8e6f18ec1d2b808243cf1a16` |
| `bins_AR23.tsv` | `a72e970ff1df000021be4bf702049f56209e1eff9920be3683e8a90dcd00e918` |

**CANNOT AUTHORIZE:** a second run, a comparison, a covered count, a sentence in the paper, or deleting a file.

| file | what it is |
|---|---|
| `FILE-LIST.md` | every input with its sha256 and commit, the class verdict's reading, and the lines that show the refined estimator. Committed before the run |
| `covcmp_2d.py` | the 2D half |
| `covcmp_stats.py` | the bias, standard error and spread. The projection half is meant to import the same file |
| `test_covcmp_2d.py`, `test_covcmp_2d.out.txt` | 21 tests on made-up data |
| `check_estimator.py`, `check_estimator.out.txt` | shows from committed records that all 300 pseudo-experiments at each tune used the refined estimator |
| `rebuild_bins.py` | rebuilds the two tables from `bins-own.tsv` and compares their sha256. It prints no value |
| `ORIGINALS-20261223.md` | the five local originals that were removed after their copy into the protected store, the way back for each, and the receipt |
| `record.json` | the run's record: input and code hashes, counts, the round-trip check and the tables' hashes. No result |

**The run:** 2026-12-22T14:02:14Z, once, with the code committed at afab4008045c5f17e0197747ea557478313b3c22. The director
accepted it on 2026-12-22 without opening a table.
