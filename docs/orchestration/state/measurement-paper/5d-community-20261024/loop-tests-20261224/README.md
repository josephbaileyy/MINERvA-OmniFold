# Four first tests of changes to the unfolding loop

Each test can only rule its change out. Simulated truths only.

| File | What it is |
|---|---|
| `DECLARATION.md` | the rules, bound before any run; sha256 `89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2` |
| `NOTE-1-cluster-file.md` | the checksum and origin of the old cluster file; sha256 `2a5b1fd60eb7719029d717f4d8b9a07d805df585b6a0ed1c3b92f0c9f996ac45` |
| `NOTE-3-cluster-energies.md` | how test D goes on although some clusters have a bad energy; bound on 26 December 2026, sha256 `6ca13244ac1d683ef37d9219751c074fba1b0847961e2a6ba6149711d02a2f4e` |
| `basis/` | the script behind one estimate in the declaration, with its output |
| `launch/` | how the three jobs get to NERSC and their logs back |

- The declaration calls itself "draft 5", but it is the version that was bound on 24 December 2026; its text is unchanged since then.
- `basis/linear_average.py` comes along because the declaration cites it. It reads one committed file, `../fd/receipts-prr/read/cluster/readout.json`.

**Record, 25 December 2026, before any run: one exception in control 5, allowed by the director.** At the unchanged simulation the true weights are all 1, so the last fit has nothing to learn, and LightGBM stops after one empty tree.
- **Where:** only runs with true weights at the unchanged simulation whose last fit uses trees (`opS`, `opL`, `opR`, `opC`), and only if every weight is exactly 1.
- **What:** any number from 1 tree to the declared one is accepted. The limit on the leaves stays. In every round the last fit's answer must equal the starting simulation to 1e-12.
- Everywhere else the exact number of trees stays. The declaration's text is unchanged.

The code is in `nd-unfolding/loop_tests/`.
