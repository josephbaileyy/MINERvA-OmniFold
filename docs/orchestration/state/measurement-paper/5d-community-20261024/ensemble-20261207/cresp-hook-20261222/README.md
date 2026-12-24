# C_resp class hook launcher (cresp135, then cresp139)

Owner: limitation-resolver (the director, 2026-12-22, taken over from ibu-chi). This package authorizes nothing. Each run
needs its own director GO naming `connect_hook.sh`'s sha256 and the PW name, inside a cov2d window.

**cresp135: VALIDATION PASS, 2026-12-22** (one run, GO-CRESP135-HOOK-1222). HOOK RC 0, the PW unchanged (59 entries), end rc=0.
The line is `receipts/hook-20261222T035124Z/cresp135-VERDICT.txt`; the two TSVs beside it are cut from `s.out` and match their
printed sha256 (`eacad54b…`, `cbc583f4…`). It certifies cresp135's one member and its repeat, not C-COMPLETE.

## What it is for

C_resp's DEF 139 array (cresp139) may be submitted only after cresp135's `VALIDATION PASS` line is committed with its two
TSVs. arrays-a's `class_manifest_arrays_a.py` prints that line (`../arrays-a-20261210/README.md`, "The class: cresp135"
and step 7), but no committed launcher ran it for either C_resp class. This one does: cresp135 now, and cresp139 after its
array has run (its line starts `CERTIFIED: cresp139, 11 of 11`).

## What a run does

    bash connect_hook.sh <its sha256> <cov2d token> hook <PW name> [--check-only]

One connect to a login node, no job, no node-hours. `hook_remote.sh` arrives on stdin and:
1. accepts only a production PW named `ensemble-arraysa-cresp135-<UTC>` or `…cresp139-<UTC>`, whose first, main and repeat
   jobs are all COMPLETED 0:0 in sacct;
2. runs the committed hook, carried verbatim and checked against its sha256. The hook re-hashes every product;
3. prints the hook's output, then both TSVs with their sha256;
4. lists the PW (the deploy excluded) before and after, and fails if anything changed.

It writes nothing in the PW. The hook needs an output directory, so its two TSVs go to a private directory under `/tmp` on
the login node, which is removed on exit. The hook reads the plan from the PW's `deploy/`, so the deploy must still exist.

Exit codes: 0 certified; 2 refused (by the hook or by a check before it); 3 the PW changed or an output could not be read;
124 the 900 s limit. Only exit 0 with the verdict line is a pass. Commit the OUT unread first. Then commit the two TSVs,
cut from `s.out` and checked against their printed sha256, with the line.

## Deviation on record: cresp139's debug smoke

cresp139's debug run was allowed BEFORE the hook line existed (the director, DIR-RULING CRESP139-GATE-1222, 2026-12-21).
The basis is that ENSEMBLE-DECLARATION.md:81-92 gates the DEF 139 array, and cresp135's committed production fetch
(`../arrays-a-run-20261211/fetch-20261217T132458Z/s.out`, sha256 `f5132eb4…`, commit `71fb06e2`) shows C-BIND and C-REPEAT
passing on two nodes. The deviation covers the debug smoke only. The committed hook line stays a hard gate on cresp139's
submit.

## Files

- `mk_hook.py` writes both scripts; `--check` (run by the tests) fails if either has drifted from its sources.
  `connect_hook.sh` is arrays-a's `connect_arrays_a.sh` with the edits listed there. `hook_remote.sh` is `remote_head.sh`,
  the hook, then `remote_tail.sh`. Its pin is named `SR_SHA`, so `check_login_pins.py` does not list this package: the
  `--check` test is its drift gate.
- `tests/test_cresp_hook.py`: 13 tests. `launch_suites.py` runs them (EXTRA_PACKAGES).
- `replay/`: the generated remote script, run unmodified in a local sandbox on cresp135's committed fetch records.
  **It is not a verdict.** The records, job states and digests are real; the npz contents, `run.json` and the done marker
  are stand-ins, because the fetch printed only their digests. It shows that the identity, layout and digest checks accept
  the real records. The products and `run.json` are certified only by the run itself.
