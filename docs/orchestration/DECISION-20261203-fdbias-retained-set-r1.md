# DECISION 2026-12-03: FDBIAS Amendment A's retained set is R1 (all 11 truths), as the conditional path

**Signed** by the director, 2026-12-03. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: this is the director's.
- DECISION-20261202-fdbias-buildset-amendment-bound, option (b1), and DECISION-20261203-fdbias-a0l-package-v22-bound.
- A0-L run-2 (#1682): 11 truths classified; GiBUU is EMPTY-WITHOUT-ADAPTERS; the verdict was HELD, with no retained set
  bound.

## What is decided

`RETAINED-SET-MEMO-20261203.md` **draft 2**, sha256
`4bfc6703b00a97589dd9573622cae54f693c97cab879c9f29c2d838af61fe5c9`, at limitation-resolver's commit
`2f677bceee3fd09609af2f7308295b4a46fe57ab` (branch `lane/fdbias-retained-memo-20261203`), §3 and its dependency order
stand as written.

1. **The retained set is R1: all 11 truths**, with adapters (i) and (ii) and a usable closure_nuwro dispatch, as the
   conditional path through the bound amendment.
   - It is the only option under which (b1) §3 can complete as bound, with no amendment to (b1) and no planned
     exclusion.
   - R2 and R3 need the same §3 inputs. Their exclusions would be choices made after A0-L, which neither rev 2's
     failure rule nor (b1) covers.
   - R4 cannot complete: GiBUU would be empty.
2. **Feasibility is tested, not assumed.**
   - A0-N's agree-or-FAIL rule, (b1) §3's exact comparison and rev 2 §7's failure rule all still apply.
   - A reduced set may come only from a genuine feasibility failure after a successful partition, as the memo's lawful
     attrition contingency states, ruled per family under rev 2 §7. Losing both pair members stops.
   - If closure_nuwro's dispatch proves impossible, the disposition (stop, or a new amendment to (b1)) comes back to
     the director.
3. **Start R1's pre-release items 1–3 now.** These are the adapters' binding, the closure_nuwro dispatch, and the A0-N
   package on legacy products. They are pre-release steps under rev 2 §7, they need no 139.57 products, and each is
   its own package, read and ruling. Items 4–7 follow in the memo's order.

## How it was read

Two families read draft 1 (`4bc227e3`) from flat git-object copies:
- codex-school (gpt-6.2-sol, high);
- agy (gemini-4-hydrogen-high).

Both found the classifications, pins, quoted rules and arithmetic correct, and both supported R1 as the only option
under which (b1) §3 completes. Both returned NEEDS CHANGES. All 8 findings are accepted in draft 2
(`reads/retained-1/DISPOSITIONS.md`). The director read draft 2's §2–§4.

## Scope

**This record authorizes no run and no spend.**
- Every NERSC step (a closure fetch if one is needed, and A0-N) needs cov2d's protected-path check, its full read-set
  fence, a fresh ack and the director's GO naming the launcher sha.
- The bulk still needs the written release, A2, F-CLIP, the balance re-read and A3's binding.
- N = 100 needs the director's funding ruling.
