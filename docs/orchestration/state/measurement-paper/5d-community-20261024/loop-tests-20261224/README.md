# Four first tests of changes to the unfolding loop

Each test can only rule its change out. Simulated truths only.

| File | What it is |
|---|---|
| `DECLARATION.md` | the rules, bound before any run; sha256 `89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2` |
| `NOTE-1-cluster-file.md` | the checksum and origin of the old cluster file; sha256 `2a5b1fd60eb7719029d717f4d8b9a07d805df585b6a0ed1c3b92f0c9f996ac45` |
| `basis/` | the script behind one estimate in the declaration, with its output |
| `launch/` | how the three jobs get to NERSC and their logs back |

- The declaration calls itself "draft 5", but it is the version that was bound on 24 December 2026; its text is unchanged since then.
- `basis/linear_average.py` comes along because the declaration cites it. It reads one committed file, `../fd/receipts-prr/read/cluster/readout.json`.

The code is in `nd-unfolding/loop_tests/`.
