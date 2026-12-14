# Checks on the final-members fetch OUTs (LR, 2026-12-11)

## Verdict

The director (director-bailey) ruled final-members PRODUCTION = **PASS** on the committed checks below, merged in #2040.

- Jobs: main 63004281 and repeat 63004282 (kind `submit`, M `07d8a932`).
- Receipt: `../fetch-20261211T094714Z/s.out`, sha256 `1f56af85…`.
- The pass line is `../production-pass.txt`.

## The files

| file | what | result |
|---|---|---|
| `check_fetch_out_f.py`, `test_check_fetch_out_f.py` | the F4 compensating check (the director's ruling on tier3's F4) and its 14 planted-negative tests | — |
| `smoke-receipt-check.txt` | the compensating check on the smoke receipt `d948cc76` | PASS |
| `production-fetch-check.txt` | the compensating check on the production receipt | PASS: (a), (b), (c) and framing ok |
| `compensating-check-tests.txt` | the planted negatives, one or more per clause | 14 OK |
| `run_pinned_receipt_check.py`, `production-receipt-check.txt` | the pinned receipt check, BEFORE the pass line existed (below) | PASS; 3 planted negatives REFUSE |
| `production-pass-cli-check.txt` | the pinned checker's own CLI, on the committed pass line | PASS; 1 planted negative REFUSES |

## The compensating check

fetch_f.sh `6d579bb7` has three inherited pilot-c fail-opens:

1. **:42.** A regular file where `ensemble-union/` or `product/` is expected makes the RUN/STOP globs miss silently.
2. **:55-60.** A tab in a name breaks the `find -printf`/IFS split.
3. **:32/:58.** A failed `sha256sum` prints an empty digest with rc 0.

The director ruled that the production fetch runs with that fenced fetch_f anyway. Before any production pass line,
`check_fetch_out_f.py` checks the COMMITTED s.out instead. It fails if:

- **(a)** a roster attempt lacks its RUN-/STOP-*.json section (fetch_f.sh:42's three globs), or the MANIFEST lists
  `ensemble-union` or `product` as a file;
- **(b)** a digest is empty or not 64 hex;
- **(c)** a listed name holds a tab or a control character.

It also fails closed on anything it cannot frame. The three fixes are to be ported into fetch_f itself, with tests and
mutants, before final-members' next fetch use or in C5 post-v2, whichever comes first.

## Why the pinned checker was wrapped (the director accepted this, 2026-12-11)

`../../final-members-20261210/check_smoke_receipt_f.py` is the package's receipt checker. connect_f.sh `d9040182`
pins it at sha256 `b3963fcd…`.

Its CLI first looks up a committed line `<kind> PASS M=<M> RECEIPT=<path> SHA256=<sha>`, then runs `check_receipt`
on the cited receipt. For production, that pass line could be written only AFTER the check passed and the director
ruled. So the check could not use the CLI as it stands.

`run_pinned_receipt_check.py` therefore does two things:

1. It verifies the checker's bytes against connect_f's pin, and refuses on any difference.
2. It calls the same `check_receipt` on the receipt blob read from the commit with `git show`, never from the
   working tree. It passes the submit kind's job prefix, PW, roster and tables as `login_f.sh` defines them.

The planted negatives (the smoke kind's prefix, a short roster, another M) each REFUSE.

After the ruling, the pass line was committed as `../production-pass.txt`, in the package's format. The checker's own
CLI then verified it end to end at that commit (`production-pass-cli-check.txt`).
