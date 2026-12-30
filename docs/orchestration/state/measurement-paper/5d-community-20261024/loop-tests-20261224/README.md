# Four first tests of changes to the unfolding loop

Each test can only rule its change out. Simulated truths only.

| File | What it is |
|---|---|
| `DECLARATION.md` | the rules, bound before any run; sha256 `89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2` |
| `NOTE-1-cluster-file.md` | the checksum and origin of the old cluster file; sha256 `2a5b1fd60eb7719029d717f4d8b9a07d805df585b6a0ed1c3b92f0c9f996ac45` |
| `NOTE-2-w-first-fit.md` | the rules of a small extra test: is anything lost if measured W is left out of the first fit? Bound on 25 December 2026, before any run; sha256 `bc51091890d15c535640e3766577644f2aca0dbc66e1d94c6ec8df60f3a00579` |
| `NOTE-3-cluster-energies.md` | how test D goes on although some clusters have a bad energy; bound on 26 December 2026, sha256 `6ca13244ac1d683ef37d9219751c074fba1b0847961e2a6ba6149711d02a2f4e` |
| `basis/` | the script behind one estimate in the declaration and the one behind section 1 of note 2, with their outputs |
| `launch/` | how the three jobs get to NERSC and their logs back |
| `copy-home/` | how their products get here for the one read |
| `launch-w/` | how the job of note 2 gets to NERSC, and its logs and products back |

- The declaration calls itself "draft 5", but it is the version that was bound on 24 December 2026; its text is unchanged since then. The same holds for "draft 1" in note 2.
- `basis/linear_average.py` comes along because the declaration cites it. It reads one committed file, `../fd/receipts-prr/read/cluster/readout.json`.
- `basis/prr_w.py` is the hub's script with its two input files as arguments and pinned; the output is the same.

**Record, 25 December 2026, before any run: one exception in control 5, allowed by the director.** At the unchanged simulation the true weights are all 1, so the last fit has nothing to learn, and LightGBM stops after one empty tree.
- **Where:** only runs with true weights at the unchanged simulation whose last fit uses trees (`opS`, `opL`, `opR`, `opC`), and only if every weight is exactly 1.
- **What:** any number from 1 tree to the declared one is accepted. The limit on the leaves stays. In every round the last fit's answer must equal the starting simulation to 1e-12.
- Everywhere else the exact number of trees stays. The declaration's text is unchanged.

**Record, 28 December 2026: the limit of that exception is now 1e-6, allowed by the director for this check only.** The old limit was 1e-12.
- **When:** it was changed after a stop, and after the tests of the code. `loop_trees` (job 64039371) stopped on 27 December at this check, in the run `lp_opL_nominal_s997000`. No result of any of these runs had been read before the change.
- **Not known:** how far from 1 the answer was in the failed run. The distance was only written into a product, and a refused run writes none.
- **Cause:** 1e-12 is less than the rounding of LightGBM. It adds the weights of both classes, which are the same here, but on many events the two sums differ in the last digits. The trees split on that difference. The tests before the runs had used too few events to show it.
- **Measured at home on 28 December,** with the 16,426,374 simulated events of one half and their weights at 135 MeV, 8 threads, all true weights 1. The largest distance of any answer from 1:

  | last fit | rounds | largest distance |
  |---|---|---|
  | 400 trees, 31 leaves | 2 | 3.1e-9 |
  | 100 trees, 8 leaves, continued | 5 | 3.9e-9, growing by about 0.8e-9 per round |

- **How:** `lp_from_one.py` sets the limit in the unchanged code. It prints the distance of each round, also when the run passes, and the product's record names both limits. A run whose answers are all off by the same factor, or one single event, is still refused above 1e-6.
- **What runs again:** the 54 runs that `loop_trees` didn't finish, as `loop_trees2`. The eight finished ones stay. The new job will count only seven of them, because the eighth, test D's cluster run, isn't in its list of 61 runs.
- **The one read** must start `lp_read.py` through `lp_from_one.py` too, or control 5 fails there.

The code is in `nd-unfolding/loop_tests/`, that of note 2 in `nd-unfolding/w_first_fit/`.
