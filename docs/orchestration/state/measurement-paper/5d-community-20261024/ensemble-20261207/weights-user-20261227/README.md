# Programs for users of the per-event weights

**PRELIMINARY.** These programs go into the package of per-event weights in place of `../weights-pack-20261228/newbins.py`. That folder is bound for its packing job and stays unchanged.

| file | what |
|---|---|
| `newbins.py` | cross section and covariance in bins of one's own |
| `compare.py` | compares a result with ours in the same bins |
| `mk_comparison.py` | writes our own cross section and uncertainties in ten binnings, the files that `compare.py` reads |
| `test_user.py` | runs all tests of `../weights-pack-20261228/test_newbins.py` on this `newbins.py`, and tests what is new. The made-up events have negative weights in two unfoldings, as version 2 does |
| `test_comparison.py` | tests of `compare.py` and `mk_comparison.py`, on made-up values |
| `faults_user.py` | plants one fault at a time in `newbins.py`; `test_user.py` has to notice each |

**What is new in `newbins.py`.** An outside user's test (the lane coverage-139, 27 December 2026, made-up events) gave the same numbers with a program of its own, and found places where a user could go wrong. No formula changed. Point 4 came from its second test, on 28 December, and points 5 to 7 from a first reading of the program by Codex on the same day.
1. The program and its description say in which order the bins come: always pt, pz, eavail, q3, W, whatever the order in the file.
2. The result holds the edges, as `edges_<variable>`.
3. `--bins N` keeps empty bins at the end when the bins are given as numbers. Without it, the program says how many bins it found.
4. A bin may hold events, but no simulated events of one of the three run periods. Its run-period term is then a ratio to nothing. The program used to warn and still give a number; now that term and the totals are `nan` in the bin's row and column. The same holds for the starting shape. None of the ten binnings with our own result has such a bin.
5. The program keeps the bin numbers in a temporary file while it runs. It used the name of the result with `.bins.npy`. A user whose own file had that name lost it. Now the name is always a new one.
6. The program says how much of a bin's cross section lies in fine cells that the bins cut, and the result holds it as `share_cut_cells`. Inside such a cell the division between the bins follows the event weights alone.
7. It stops if one of the sixteen cells has no cross section. Before, every bin's scaling would have become `nan` without a reason given. This can't happen with the released files.

**To run:** Python with numpy and h5py. `NDU=<repository>/nd-unfolding python3 test_user.py`, `python3 test_comparison.py`, `NDU=... python3 faults_user.py`.
