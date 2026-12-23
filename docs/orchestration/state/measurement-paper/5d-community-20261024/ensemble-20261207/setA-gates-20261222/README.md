# setA fix validation: the step gates (ibu-chi, 2026-12-22)

`setA_gate.py` turns each step's pass rule into one command, so the director can sign the submit and the fetches in
advance and cov2d can switch each on from an exit code. It is read-only and makes no connect. It is not part of what the
job runs: every launch is from a clone at M = b01d197d9b6fb9be3eaedec4fcf3843acd704602 (#2521).

| step | goes live when these exit 0 | values taken from the output |
|---|---|---|
| debug fetch | `submitted debug <debug OUT>`, then `terminal <IDS> <status.txt>` | `FETCH=` |
| submit | `debug-pass <debug fetch OUT>` | `RECEIPT=` |
| production fetch | `submitted prod <submit OUT>`, then `terminal <IDS> <status.txt>` | `FETCH=` |

- Every OUT dir is the committed one, after cov2d's prot check. `<status.txt>` is cov2d's own status read of the ids.
- `terminal` accepts a failed or cancelled chain: the fetch is read-only, and a failure is what it is needed for.
- `debug-pass` requires: rc 0; a whole fetch with one MANIFEST section and every block at its listed sha256; the job and
  every step COMPLETED 0:0; the package's packing check; and `debug-run.json` a PASS at M on the pinned table, plan and
  producer, with its one member at rc 0, PASS, all nine checks true, on the job's node, under 999 s. The debug fetch does
  not print the member's `run.json`; the driver's `run_json` and `digests` checks read it on the node.
- `prod-ran` is the same for the production fetch, plus C-REPEAT on two nodes and `run.json` PASS on every control with
  C-BIND a fix validation. **It does not accept the validation.** `make_arrays_a_tables.setA_validation` does, once the
  fixes from the outside review of #2521 (D1, D2, D3, D6) are merged.

Tests: `test_setA_gate.py` reads cresp135's real debug, submit and fetch outputs, relabelled as setA and re-hashed.
`mutants_setA_gate.py` disables each check in turn; its output is `mutants_setA_gate.txt`.
