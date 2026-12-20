The F0 pre-verdict gate (rev 3) on the real run records of the (B) fetch, for KNOWN_ISSUES row 163 (a).

- Checkout: 9b91de16575f873e2be6400cafeef4b7af33a4f6, the run-branch commit holding the (B) fetch OUT, committed
  unread (run/eav139-f0-fetch-b-20261220). The tree was clean before the run (git status --porcelain empty). This
  directory is the next commit.
- Command, run from gates/, 2026-12-20T02:38:33Z to 2026-12-20T02:38:33Z:
    python3 -I -B f0_preverdict.py --fetch ../fetch-run-20261220/fetch-20261220T023345Z \
        --expect-fetch-sha256 bf5059c9c5108435986b5741a3621fbc21d666dc1bcf15fdba808eb5740f0620 \
        --submit ../submit-run-20261218/submit-20261218T203233Z \
        --expect-submit-sha256 6408b54680704184bace297aa323a0a1fafd195c6812269eed51fcbf6ba536f6 \
        --anchor-fetch ../fetch-run-20261218/fetch-20261218T232159Z \
        --expect-anchor-sha256 81677b60286f4e1c07d0b50afc9724289ff0154d9718892303ca0399be6c9c17
  --fetch is the (B) fetch (DIR-GO-F0B-FETCH-20261220: connect_f0.sh fb204aab, fetch_f0.sh 0dba8b49, token
  ACK-COV2D-F0FETCH-20261220T023317Z, launcher rc 0). The anchor is the 20261218 legacy fetch, as planned in
  ../preverdict-run-20261219/README.txt.
- Results:
  - rc=0 (rc.txt); stderr was empty.
  - out.txt is the stdout, 3343 lines, sha256 df51fc8fab27f86f0902a163b06b0cff291dec937baefe00f8c7e96e1cda5618.
  - f0_preverdict.py sha256 ed79fa34cd77a2a34a90f274cb44061b73a6c90eb2331ef2439a9a903ff4f13c, which is the
    GATE-RESULT code= (the same as the 20261219 run).
  - 222 BIND lines. Their sha256, each line with its newline, is
    31d7934023d42b09258bbc2e869f22379a53369a2a3492c7671df4bb6113440d. That recomputes the GATE-RESULT bind=
    and is unchanged from the 20261219 run.
  - VERDICT PASS (222/222 members). "FAILED criteria: none". Every member line is (13/13 criteria): R-INPUT,
    R-RUN, R-ARGV, R-CODE, R-PRODUCT, R-DONE and R-ANCHOR pass for 222/222, as do the per-member rows that passed on
    the legacy fetch. The run-level R-FETCH, R-ROSTER, R-DEPLOY, R-RUNREC and C-BIND-CLASS pass.
- What this closes: KI-163 (a). R-RUN's module origins and producer_repo and the R-ARGV and R-CODE forms were
  PROVISIONAL until checked against a real deployed producer's run records. They now pass on the 666 records the (B)
  fetch printed (RUN RECORDS v2 files=666). The gate and its tests are unchanged.
- What it does not claim: this is the pre-verdict gate only (records, bindings, roster, code at M). It makes no
  physics claim. KI-163 (b) (no record of the bytes each writer opened) stays open, and (c) is an accepted residual
  (DIR-RULING-KI163C-RESIDUAL-1220).
