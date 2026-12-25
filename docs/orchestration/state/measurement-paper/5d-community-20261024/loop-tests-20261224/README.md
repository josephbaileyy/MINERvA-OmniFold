# Four first tests of changes to the unfolding loop

Each test can only rule its change out. Simulated truths only.

| File | What it is |
|---|---|
| `DECLARATION.md` | the rules, bound before any run; sha256 `89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2` |
| `NOTE-1-cluster-file.md` | the checksum and origin of the old cluster file; sha256 `2a5b1fd60eb7719029d717f4d8b9a07d805df585b6a0ed1c3b92f0c9f996ac45` |
| `NOTE-2-w-first-fit.md` | the rules of a small extra test: is anything lost if measured W is left out of the first fit? Bound on 25 December 2026, before any run; sha256 `bc51091890d15c535640e3766577644f2aca0dbc66e1d94c6ec8df60f3a00579` |
| `basis/` | the script behind one estimate in the declaration and the one behind section 1 of note 2, with their outputs |
| `launch/` | how the three jobs get to NERSC and their logs back |
| `copy-home/` | how their products get here for the one read |
| `launch-w/` | how the job of note 2 gets to NERSC, and its logs and products back |

- The declaration calls itself "draft 5", but it is the version that was bound on 24 December 2026; its text is unchanged since then. The same holds for "draft 1" in note 2.
- `basis/linear_average.py` comes along because the declaration cites it. It reads one committed file, `../fd/receipts-prr/read/cluster/readout.json`.
- `basis/prr_w.py` is the hub's script with its two input files as arguments and pinned; the output is the same.

The code is in `nd-unfolding/loop_tests/`, that of note 2 in `nd-unfolding/w_first_fit/`.
