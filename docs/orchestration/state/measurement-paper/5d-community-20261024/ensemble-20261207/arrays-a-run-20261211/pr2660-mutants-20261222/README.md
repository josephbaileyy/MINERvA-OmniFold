# #2660's mutants and suites (2026-12-22, ibu-chi)

**24 of 24 mutants killed**, at #2660's head `2aec60fb9d54d8e06db5712461d5e9fda396f7e1`. None survived, none was undecided.

- **Which mutants:** every committed login mutant whose changed line lies in `records`, `jobcheck` or `depcheck`, the functions #2660 changes. Ten are new
  (`LG-split-*`), two have updated patterns (`LG-records-off`, `LG-tasks-off`), and twelve are unchanged. The other login mutants were not rerun.
- **Controls:** the three no-op controls survived in both parts, as they must. No test was skipped.
- **How:** `mutfast.py` (sha256 `f1d4d972a7fec59344e14627506be484ff79c405849f573638689d46d5855013`), two processes, 17:17:42Z to 18:17:24Z. A timeout or an import error
  never counts as a kill. Each mutant ran the 50 Login tests.
- **Scored by** `mutreceipt.py` with `spec2660.json`, from the runs' own logs: no problems. `results.tsv` names the first failing test for each mutant.
- **Suites:** `suites.txt`, 36 suites with rc 0 at the same head, 17:04:04Z to 17:17:39Z.
