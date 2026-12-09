# U-C token fix: second reads r1 and r2, dispositions

**Reader:** codex-school, `gpt-6.2-sol`, reasoning effort high, read-only sandbox (`r*/err-header.txt`; rc 0 both).
Routing followed the director's change of 2026-12-08: codex-school2 was at 94 % weekly. Each packet held copies only:
the filled U-C connect, the test and mutant files, the real submission log, and the diff against main (r2 also had the
diff since r1 and the r1 report). `r*/report.txt` is the reader's report, verbatim; `r*/prompt.txt` the prompt.

The defect (the director, 2026-12-08): the connect matched cov2d's ack file with `grep -qwF`, so the ack id `A1` was
found inside `A1-old` and a pair inside `PAIR.x`, failing OPEN; the sacct fence matched our eav139_ jobs by id only,
with any `.suffix` stripped. r1 read the first fix (`d9b3351e`), r2 the second (`f6347092`).

<!-- absence-ok: the rows restate the reader's findings about this package's own rule, tests and mutants, not a claim that a result does not exist -->
| round | finding | disposition | test / mutant |
|---|---|---|---|
| r1 | MAJOR: still fail-open. `/` was a delimiter (`old/A1/new`, `PAIR/old` matched) and `rstrip(".")` took `A1...` | **fixed** in rev 2: the ack text is split only at whitespace and `, ; = ( ) " ' < >`; a field matches exactly or with ONE final `.` or `:` dropped. r2: CLOSED | slash, `...`, `::` and `PAIR..` cases refuse; `ACK_SLASH_DELIM`, `ACK_RSTRIP_ALL` |
| r1 | MAJOR: refuses `window token A1: launch_by` (colon kept) and an exact id ending in `.` | **fixed** by the same rule. r2: CLOSED | the literal window format with `,` and `:`, quotes, brackets, a tab; an id `A1.`; `ACK_COLON_KEPT`, `ACK_QUOTES_KEPT`, `ACK_NO_PERIOD_STRIP` |
| r1 | MAJOR: another lane's `124_[1-3]\|other_eav139_notes\|PENDING` refuses (`"eav139" in name`) | **fixed**: the fence owns rows whose stripped name starts `eav139_`; only those must be well-formed and logged as (id, name). r2: CLOSED | the row passes; `FENCE_OWN_SUBSTRING`, `FENCE_OWN_UNSTRIPPED` |
| r1 | MINOR: the log parser needs single spaces | **fixed**: log lines split at any whitespace. r2: PARTIAL (a form feed or vertical tab inside a line still refuses) — **accepted**: the writer emits single spaces, and such a line refuses (fails closed) | a tab-separated log passes; `FENCE_LOG_SINGLE_SPACE` |
| r1 | MINOR: coverage (delimiters, colon, window format, the fetch's ack, empty fields, field counts, other names containing eav139) | **fixed** in rev 2 and after r2 (below). r2: PARTIAL | `\|\|`, two- and four-field rows refuse or pass as specified; `FENCE_FIELD_COUNT_OFF` |
| r2 | MINOR: the fetch with the P exemption is untested | **fixed**: a fetch refuses a colliding ack (`A1-old`, `old/A1`) with no call and passes the window format | `FETCH_SKIPS_ACK` |
| r2 | MINOR: a name-only membership check survives; the log's count, id and name checks have no separate case | **fixed**: an unlogged id under a logged name refuses; five malformed log lines refuse | `FENCE_NAME_ONLY`, `LOG_ID_LOOSE`, `LOG_NAME_LOOSE`, `LOG_COUNT_LOOSE` |
| r2 | MINOR: the suffix mutant changes only the refusal message | **stated**: with the suffix allowed, `ID.batch` still refuses, as unlogged, because the pair is exact; the mutant is killed on the message. Exactness is held by `FENCE_ID_ONLY` and `FENCE_NAME_ONLY` | — |
| r2 | MINOR: an ack id containing a delimiter (`A=1`) passes the environment check but can never match | **accepted**: it fails closed, and cov2d's ids carry no delimiter | — |
| r2 | MINOR: a logged owned row with an empty State (`62433042\|eav139_b1\|`) passes | **accepted**: the fence's purpose is an unlogged job of ours; a logged pair is ours whatever sacct prints as its State | — |

**Not taken from the reports:** nothing. **No third read:** r2 found no blocker or major; each fix after it is a test
or a mutant, with no change to either connect.

The same rule and tests are in the defratio connect (`defratio-20261208/eav139_asc_connect.sh`), whose own reads
predate rev 2.
