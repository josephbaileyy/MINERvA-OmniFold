# The connect's ack and fence rule, rev 2 (after defratio read r3)

This package's reads r1–r3 read the first whole-field ack rule (`read-r1` MAJOR 4: `grep -w` took `A1` inside
`A1-old`). The director approved the same fix for the U-C connect on 2026-12-08, and that package's second reads found
the first rule still failed OPEN. This connect carries the corrected rule, so the defects and their fixes are recorded
here.

The U-C reads are codex-school, `gpt-6.2-sol`, reasoning effort high, read-only, rc 0. They are on branch
`lane/eav139-uc-token-fix-20261208`, under
`docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/read-uctoken-20261208/`:

- `r1/report.txt`, sha256 `8280fd3158c44cc1603cda346efad90e0c70eff80e668356c2dc0bfe32cd5414`;
- `r2/report.txt`, sha256 `47357dbb77ddf76f51ba5083d444ffcb1406684bc7bf0d01c7a86edd5f98e442`.

The reports are cited by sha256, not copied.

<!-- absence-ok: the rows restate a reader's findings about this connect's own rule, tests and mutants, not a claim that a result does not exist -->
| defect (U-C read) | fix here | test / mutant |
|---|---|---|
| r1 MAJOR, fail-open: `/` was a delimiter (`old/A1/new`, `PAIR/old` matched), and `rstrip(".")` took `A1...` | the ack text is split only at whitespace and `, ; = ( ) " ' < >`; a field matches exactly, or with ONE final `.` or `:` dropped | slash, `...`, `::`, `PAIR..` and `x/PAIR` refuse; `ACK_SLASH_DELIM`, `ACK_RSTRIP_ALL` |
| r1 MAJOR: refuses `window token A1: launch_by`, and an exact id ending in `.` | the same rule | the literal window format with `,` and `:`, quotes, brackets, a tab, and the id `A1.` pass; `A1` does not match `A1.`; `ACK_COLON_KEPT`, `ACK_QUOTES_KEPT`, `ACK_NO_PERIOD_STRIP` |
| r1 MAJOR: another lane's `124_[1-3]\|other_eav139_notes\|PENDING` refuses (`"eav139" in name`) | the fence owns rows whose stripped name starts `eav139_` | the row passes; `SACCT_OWN_SUBSTRING`, `SACCT_OWN_UNSTRIPPED` |
| r1 MINOR: the log parser needs single spaces | log lines split at any whitespace | a tab-separated log passes; `LOG_SINGLE_SPACE` |
| r1/r2 MINOR, coverage: field counts; a name-only membership check survived; the log's count, id and name checks had no separate case | tests added | a two-field other-lane row refuses; an unlogged id under a logged name refuses; four malformed log lines refuse; `SACCT_FIELD_COUNT_OFF`, `SACCT_NAME_ONLY`, `LOG_ID_LOOSE`, `LOG_NAME_LOOSE`, `LOG_COUNT_LOOSE` |

**A defect in this package's own mutant runner (found and fixed).** A zsh call passed a subset of mutant names as one
unsplit argument. The runner selected none and printed `0/0 killed` with rc 0. It now exits 2, naming any unknown
name, and a run that selects no mutant returns 1 (`44331fd4`).

The connect suite and the full mutant run at this package's final head are in `suites/` and `mutants.txt`.
