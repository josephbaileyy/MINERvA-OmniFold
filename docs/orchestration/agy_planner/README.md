# agy planner (DIR-OK-AGY-PLANNER-DESIGN-1220)

An agy PLANNER task proposes up to 10 review tasks. `validate_planner_seed.py` is the only route from that proposal to
`build_agy_tasks.py`. agy never reads the repo: it only names allowlisted paths. The builder's P01, plus the
operator's strict P01 and marker check on every packet, still gate what leaves the host.

## Files

| file | what |
|---|---|
| `validate_planner_seed.py` | The validator: fail-closed rules A1, A2, S1, P1, P2, T1, T2, D1, O1, F1 (see its docstring). `--self-test` plants bad rows, each of which must be REFUSED by its named rule, plus good rows that must pass, and kills one MUTANT (T1/T2 matching without Unicode normalisation). It uses a synthetic P01 filter, never the live one. Rev 1 (DIR-RULING-AGY-PLANNER-R1-1220) fixes infra-247's second read (m1-m4, n1); rev 2 (DIR-RULING-AGY-PLANNER-R2-1220) its delta read (r1-r3). **Known limit:** T1/T2 fold fullwidth, zero-width, accented and variation-selector variants to ASCII and S1 refuses Cyrillic, but other cross-script look-alikes (Greek omicron, Armenian, Cherokee and similar) can still spell a refused word; Greek stays allowed for physics symbols. The strict P01 filter (F1) and the builder's own P01 still run on every question. |
| `allowlist.txt` | Pinned allowlist, from `--make-allowlist` at `7717cf2d04948cd345cbc2fcd93735ff2d1aad9a`. Repo lines: 49 `docs/analysis-note/*.tex` regular blobs, minus names matching `values*`, `*sec6*` and `*appA*` (stricter than the ruling's prefixes). Text lines: the 44 frozen citation texts, each pinned by its sha256 from MANIFEST `c0985bef…`. |
| `planner_question.txt` | Template for the planner task's question. `{ALLOWED_REPO}` and `{ALLOWED_TEXTS}` are filled from `allowlist.txt`. |

## Use (operator, host side)

1. Fill the template from the allowlist and seed ONE planner row: type CHECK; packet = the sections the planner
   should read, each P01-clean. Build it with `build_agy_tasks.py`, and run strict P01 plus the markers as usual.
2. When it finishes, read `rec/<task>/out.txt` and run:

   ```
   python3 -I docs/orchestration/agy_planner/validate_planner_seed.py --answer rec/<task>/out.txt \
     --allowlist docs/orchestration/agy_planner/allowlist.txt --allowlist-sha <pinned sha256> \
     --ref <40-hex main commit> --lane <agy lane dir> --repo <checkout> --out <seed.tsv>
   ```

3. Only `PLANNER-SEED :: OK` produces a seed. Then `build_agy_tasks.py <seed.tsv> <lane>`, followed by strict P01 and
   the markers on each packet, as for any seed.

Changing a byte of the validator or the allowlist means a new sha, sent to the director before use. infra-247 does an
independent second read before first live use.
