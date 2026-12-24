# F0 launch mutants at caea7a9a (2026-12-14, omni-fleet, ops slot 1)

- Head: caea7a9a46d7ab2dfe5b4cbb4c2cb9ec1afe04ad, tree clean. The read-2 fixes (33c377db) merged with main (f8e357d2), plus receipts.
- Run: `chain.sh.txt` (verbatim copy of the detached chain), which ran both runners back to back.
  - nice 19; OMP/OPENBLAS/MKL threads 1; TMPDIR=/home/agent/.t-eav139; /usr/bin/python3 3.12.3.
  - 1 worker: the PGREP lines in `slot-log.txt` show one runner and one unittest subprocess.
- `slot-log.txt` is verbatim:
  - launch START 15:47:07Z, END 16:09:07Z, stop 1800 s;
  - connect START 16:09:07Z, END 16:21:11Z, stop 960 s.
- Outputs `launch-full-run.txt` and `connect-full-run.txt` are verbatim.
  - Each begins with the skip gate: LIVE 0 skips; BASELINE rc=0 OK, 0 skips (reason by reason).
  - The no-.git plant (BAD, 12 power-predicate skips, rc 2) is the f8e357d2 receipt. The runner code is unchanged at this head.
- Result: login 52/53, survivor A6-date-unchecked; launcher and fetch 35/39, survivors K5-cert-margin, F2-symlink, F4-pw-re, F6-no-pw-dir.
- F14-pw-replaced (read 2's High 1) is KILLED.

## Survivors and dispositions (sent to the director at 20:35Z)

In each case a later gate in the same script masked the mutated one, so the existing test passed on a different
refusal. None is claimed equivalent. Each gets a test that only the mutated gate can pass; the targeted re-run is at
the next head.

| mutant | why it survived | the killing test |
|---|---|---|
| A6-date-unchecked | The fixture fakes only a failing `date`. The status check (A7) stops that first. | `date` exits 0 and prints junk: only the regex STOPs. |
| K5-cert-margin | T_CERT=1000 still gave rc 4, from step()'s cert re-check (wall+300). | (a) T_CERT=1000 with `--check-only` must be rc 4 (the mutant gives rc 0); (b) T_CERT=2500 must be rc 4 with no ssh call (the mutant passes 2500 ≥ 2100 in step(), and ssh runs). |
| F2-symlink | The leaf-symlink fixture is still SKIPPED by same(), on an inode mismatch. Not equivalent: a directory replaced by a link after `find` lists a file under it passes same() (lstat follows the directory). | The find shim emits a record under a linked directory that points outside PW: FETCH-ERROR, and no outside digest. The leaf fixture also asserts the reason "(not a plain file:". |
| F4-pw-re | The refusal fixture's postfetch PW does not exist, so the mutant stops at "no PW". | Create the postfetch PW: fetch must STOP "not an F0 smoke PW name". |
| F6-no-pw-dir | The PWID stat stops a missing PW, and walk's PW check stops a linked PW from printing. | PW is a symlink to a real smoke dir: STOP "no PW", rc 2 (the mutant runs on, rc 0). |
<!-- absence-ok: 'none is claimed equivalent' scopes this receipt's dispositions, not a claim that a result does not exist -->
