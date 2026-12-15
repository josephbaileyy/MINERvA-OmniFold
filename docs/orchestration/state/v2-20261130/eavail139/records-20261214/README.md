# eav139 records, 2026-12-14: S2, S5 and the POT_Total read spec

Text only. Nothing here runs, spends or contacts anyone. The three files are copied byte for byte from what was sent
to the director and accepted. SHA256SUMS.txt pins them.

| file | what it is | director's status |
|---|---|---|
| `S2-NEUT-ESTIMATE.md` | NEUT as a fifth generator: what exists publicly and what it would cost | ACCEPTED: no action before v2; a v2.1 pilot only under its own GO; publication terms are Joseph's |
| `S5-EXPOSURE-PROVENANCE.txt` | exposure provenance: Σ POT_Used 1.057394e21 vs the printed 1.061e21 | ACCEPTED (sent 2026-12-14T05:26:12Z) |
| `POT-TOTAL-SPEC.txt` | the POT_Total discriminating read, spec only | APPROVED at sha256 d8182039…; the rule is frozen |

The POT spec's text recommends route R1 (rolling stage). The director later ruled **route R2**, a direct ROOT open on
compute (DIR-RULING-POTREAD-ROUTE-20261214). The approved bytes stay unchanged here, and the launch package will
implement R2. The package is a separate PR, targeted for PR:head 2026-12-16T12:00Z, and it needs a director GO and a
cov2d window before anything runs.

The spec is kept as `.txt`, not `.md`, so that it stays a verbatim record. Its sha256 matches the approved d8182039….

Correction 2026-12-15 (the director's nit on #2198): the S5 file's preamble named the spec as `POT-TOTAL-SPEC.md`.
It now names `POT-TOTAL-SPEC.txt`, the file's real name. Only that preamble line changed. The verbatim answer below it
and the spec bytes (d8182039…) are unchanged, and SHA256SUMS.txt carries the new S5 sha256.

Correction 2026-12-15 (the director's ruling on read-1 finding 9, PR #2204): the spec's Job section says "The eav139
window token must list it in `EAV139_EXEMPT_JOBS`". That line is superseded. The family `eav139_potread` goes in the
cov2d window's FAMILIES argument (guard rev 13). `EAV139_EXEMPT_JOBS` lists only other lanes' live id:name pairs, and
it is written out explicitly even when the list is empty, as cov2d's ack gives it. Both launch scripts already refuse
an `eav139_*` pair in that list. The pinned spec bytes (d8182039…) stay as approved, so this note is the correction.
