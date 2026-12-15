Mutant run 6 at 99395fc4cfd57dcc59d416d9fb478d6157299809 (ops GO, slot 2): START 2026-12-15T11:43:36Z, END
2026-12-15T11:49:04Z rc 0. 74/74 killed, each by an assertion in its named test. Census Ran 80=80, 0 skips, power 0.
Clone clean after.

Why run 5's 76 mutants became 74 (both removed as EQUIVALENT; run 5's receipts are in ../mutants-9469550b/):
- STILL_RELSTAT dropped the name half of still() (the re-lstat of the name after a read). On Linux, a rename over the
  inode being read moves that inode's ctime, so the fstat half refuses the same replacement. The closing check also
  compares every name with the descriptor keys.
- STILL_RELSTAT_COPY was the same edit, named against copy's post-link hash test. It is equivalent for the same
  reason, and copy's verify pass plus the closing check refuse the replacement in any case.
The other two run-5 non-kills were fixed, not removed. END_KEY now targets test_a_source_changed_during_the_closing_check.
RENAME's test now asserts the rc and the final's existence before its size.
