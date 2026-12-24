# F0 launch mutants at 1b1b9503 (2026-12-14, fleet)

- Head 1b1b9503ec70d5d801e5924b2f6d6a57bc931b3c, tree clean. Ops slot GO; it ran beside ibu-chi's 1-proc cresp139.
- START 2026-12-14T10:22:15Z, END 2026-12-14T10:32:54Z.
- Run: `TMPDIR=/home/agent/.t-eav139 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 timeout 900 nice -n 19 python3 -I tests/mutants_f0_launch.py`, with /usr/bin/python3 3.12.3.
- Output: `full-run.txt`, verbatim. BASELINE rc=0 OK; 37/38 killed; rc=1.
- The 4 survivors of the d8b8705a run (D3, P2, S7, S8) are killed here, D3 as D3-fold-reverted, the director's condition.
- login_f0.sh is byte-identical at the next head: the #2170 merge changed none of the 18 bound files.

## Survivor and disposition

| mutant | why it survived | disposition |
|---|---|---|
| X4-fence-task-base | Equivalent as written. It changed the base comparison but kept the `[[ $xi != *_* ]]` guard, so an `id_N` entry still could not reach the base rule. When the entry has no `_`, `${xi%%_*}` equals `$xi`. | Redefined: drop the guard AND compare bases. Then `999_3:one_task` would exempt row `999_4`, which `test_a_task_entry_covers_that_task_only` must STOP. Re-run at the next head. |
