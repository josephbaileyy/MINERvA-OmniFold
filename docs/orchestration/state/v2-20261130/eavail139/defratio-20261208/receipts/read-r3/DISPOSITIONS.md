# Read r3: dispositions

**Reader:** codex-school, `gpt-6.2-sol`, reasoning effort high, read-only sandbox (`err-header.txt`; rc 0). Routing
followed the director's change of 2026-12-08: codex-school2 was at 94 % weekly. The packet held copies of the package at
`61e457ff`, the diff from `7f7123fb`, the r2 report and the r1 excerpts. `report.txt` is the reader's report,
verbatim; `prompt.txt` is the prompt. The reader found **no blocker**. It closed r2's K8, fence-format and ctime
findings, and marked the rest partial. The fixes are at `c14b9dc5`.

<!-- absence-ok: the rows restate the reader's findings about this package's own tests and wording (test gaps and fixes), not a claim that a result does not exist -->
| finding | disposition | test / mutant |
|---|---|---|
| MAJOR 1: the fence validates every sacct row, so another lane's legitimate `123\|other\|CANCELLED by 1001` refuses before submission | **fixed**: every row must have three fields. Only a row naming eav139 must have a well-formed id and name. Other rows may carry any id or State | a cancelled row with a spaced State, an array id and an empty row pass; the padded and dotted eav139 rows still refuse; `SACCT_ALL_ROWS_STRICT`, `SACCT_FORMAT_LOOSE` |
| MAJOR 2: the fetch refuses a valid result whose primary denominator is empty | **fixed**: an empty cell is a valid output, which the readout reports; the fetch checks well-formedness only | an empty primary cell (S_a 3, S_b 0, nulls) passes |
| MINOR: the fetch accepts `1e400`, a negative S_a, an inconsistent ratio | **fixed**: every number must be finite (`math.isfinite`), S_a and S_b ≥ 0, ratio = S_a / S_b to 1e-12, pct = 100 (ratio − 1), and the error ≥ 0 | `1e400`, negative weights, a wrong ratio, a wrong pct and a negative error each refuse; `FETCH_INF_OK`, `FETCH_NEGATIVE_OK`, `FETCH_RATIO_INCONSISTENT_OK`, `FETCH_PCT_UNCHECKED`, `FETCH_ERR_SIGN_UNCHECKED` |
| MINOR: K7's tolerance is per row, while the rounding bound is per particle (thirty float32 70 GeV protons give 1.03e-4 GeV) | **stated** in README §3 and at `TOL_K7_GEV`. The JSON records the stored dtype. The bound is not raised: a row of thirty 70 GeV protons is not a low-recoil event, and K7 refusing it costs the job, not the number | — |
| MINOR: a failed cleanup after a failed rename raises | **fixed**: the cleanup is guarded and reports | the output-failure test |
| MINOR: the README's PDG sentence says excited states take their ground state's class | **fixed**: README §1 now says the digits give baryon, meson and strange baryon, and the `kaon` class is narrower | — |
| MINOR (residual): a same-inode, same-size rewrite between hash and load with mtime restored escapes the identity checks | **accepted**: it needs a deliberate mutation of a pinned input during the job. One descriptor is hashed and loaded | — |
| Note: step 0 reads the event loop's `MC_npip`, so a threshold pion counted differently there would fail K5 | **accepted as the design**: K5 refusing on such a disagreement is a real finding, not a false refusal. K6 found no charged pion at or below 139.57 MeV in step 0's 34,858,834 | — |
| Tests: restoring ctime, removing `allow_nan=False` or the output handler would escape | **fixed**: a ctime-only change passes; an `os.replace` failure and a NaN reading each refuse with nothing left | `CTIME_IN_IDENT`, `OUTPUT_HANDLER_OFF`, `ALLOW_NAN_ON` |
| Tests: K7's finite-result guard has no isolated test | **kept**: K8 now refuses first on every counted non-finite energy, so the guard is a second line that no fixture can reach alone | — |

**Not taken from the report:** nothing. **No fourth read:** r3 found no blocker. Each r3 fix is small and has its own
test and mutant.
