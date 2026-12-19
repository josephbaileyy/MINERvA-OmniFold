The F0 pre-verdict gate's real output on the committed 20261218 receipts, at gate rev 3. This is the fixture for the
class verifier. The rev-2 output it replaces is in git history: this directory as committed at f39d8fbb, with code
58b31a9e.

- Checkout: 5c3aaa864b5c6001b51b048c981c16f5caa493da, the lane head holding the rev-3 gate and its targeted mutant
  receipts. This directory's update is the next commit. The tree was clean before the run (git status --porcelain
  empty).
- Command, run from gates/, 2026-12-19T11:21:53Z to 2026-12-19T11:21:54Z:
    python3 -I -B f0_preverdict.py --fetch ../fetch-run-20261218/fetch-20261218T232159Z \
        --expect-fetch-sha256 81677b60286f4e1c07d0b50afc9724289ff0154d9718892303ca0399be6c9c17 \
        --submit ../submit-run-20261218/submit-20261218T203233Z \
        --expect-submit-sha256 6408b54680704184bace297aa323a0a1fafd195c6812269eed51fcbf6ba536f6 \
        --anchor-fetch ../fetch-run-20261218/fetch-20261218T232159Z \
        --expect-anchor-sha256 81677b60286f4e1c07d0b50afc9724289ff0154d9718892303ca0399be6c9c17
  The anchor is the 20261218 legacy fetch, pinned by its own sha. On these receipts it is the same file as --fetch;
  the (B) fetch, when committed, becomes --fetch and this one stays the anchor.
- Results:
  - rc=1 (rc.txt); stderr was empty.
  - out.txt is the stdout, sha256 a41da384657b3854f0b17f712eb4bf87fdfff069116156350385bb22636825c9.
  - f0_preverdict.py sha256 ed79fa34cd77a2a34a90f274cb44061b73a6c90eb2331ef2439a9a903ff4f13c, which is the
    GATE-RESULT code=.
  - 222 BIND lines. Their sha256, each line with its newline, is
    31d7934023d42b09258bbc2e869f22379a53369a2a3492c7671df4bb6113440d. That recomputes the GATE-RESULT bind= and is
    unchanged from rev 2.
- How it differs from the rev-2 output (diff checked line by line). Every other line is byte-identical. The
  differences are:
  - the head line `anchor ... MANIFEST rows=2347`;
  - one `PASS R-ANCHOR` line per member (222/222);
  - the MEMBER counts, now k/13 (7/13 for each member here) instead of k/12;
  - GATE-RESULT's code= and the new anchor= field.
- VERDICT FAIL is the expected result on this legacy fetch. R-RUNREC fails, and R-INPUT, R-RUN, R-ARGV, R-CODE,
  R-PRODUCT and R-DONE fail for 222/222 with "run record not in the fetch" (gates/README.md). R-FETCH, R-ROSTER (its
  plan rebuilt at M and matching the submit's plan digest) and R-DEPLOY pass. A PASS needs the (B) fetch of the HELD
  PW.
