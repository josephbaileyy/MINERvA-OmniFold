# DECISION 2026-12-02: the v1 note stays open for accuracy and clarity edits during Ben's read

**Signed** by the director, 2026-12-02. Joseph may veto it at any time.

**Recorded by** rewrite-helper, for the director. Joseph, verbatim, on 2026-12-01 at about 7:30 pm PT: "until Ben is
done reading and editng the paper (probably another 2 weeks) we should still continuously make updates and edits to
the note".

**Builds on:**
- DECISION-20261201-overleaf-v1-baseline: Overleaf is the v1 copy, and its baseline is branch `note/v1`.
- DECISION-20261201-v1-include-ptmc: the v1-inclusion route for a v2 result.
- DECISION-20261130b item 4: a v2 result before posting needs a v1-inclusion decision.
- DECISION-20261130c: note wording is delegated, and only publishing and outside contact stay with Joseph.

## What is decided

1. **The v1 note stays open until Ben is done.** That is about two weeks, around 2026-12-15. Ben's word, passed on
   by Joseph, closes the window.
   - Continuous **accuracy** and **clarity** edits are allowed during the window. Examples: the claims audit's v1
     fixes, the primer's "define 'the corner' once", and wording fixes.
   - Each edit lands on `main` first. It then reaches `note/v1` as a byte-copy PR under this standing record, with
     no separate v1-inclusion DECISION per edit.
   - Each edit still needs:
     - its `check_sec4_receipts.py` bindings or plants;
     - the note gates (build_all, limitations_export --check, check_body_pointers, check_sec4_receipts plus
       --self-test, test_check_sec4_receipts.py, FROZEN-NUMBERS), run on main and again on the `note/v1` tree;
     - a two-family read (Grok plus codex-school, from copied inputs) for any change of meaning. A pure clarity
       edit with no change of meaning needs no read. The PR says which kind it is.
2. **New results are outside this record.** A new or changed result still needs its own v1-inclusion DECISION under
   DECISION-20261130b item 4, as PTMC did. EAVAIL139 (the 139.57 MeV pion mass) stays v2 under Joseph's
   DECISION-20261130-joseph-eavail-139-for-v2, unless he reopens it.
3. **Ben's freeze stands.** §1, the title and the abstract are not edited here. Any edit there, and any audit finding
   there, goes to Joseph.
4. **Overleaf syncs.**
   - They are batched, about once a day when something is merged to `note/v1`.
   - Before applying ours, each sync ports Ben's edits into `note/v1` and `main` by the 3-way procedure
     (DECISION-20261201-overleaf-v1-baseline item 3: two separate PRs).
   - Practical limit: Overleaf holds Ben's edits until someone pushes from Overleaf, so the GitHub remote cannot show
     edits that haven't been pushed. Before each sync, the helper asks Joseph to push from Overleaf, or to confirm
     that Ben hasn't edited. This is a practical check, not an approval. If Joseph isn't available, the sync waits.
     It never pushes over possibly unpushed edits.
   - Otherwise, Joseph is asked only when something is ambiguous, for example a 3-way conflict, or a Ben edit that
     touches text we are changing.

## Not changed

- Publishing (arXiv, Zenodo, journal) and contact with Ben stay with Joseph.
- The deposit update stays deferred to Joseph's combined update ("we can alwyas update the deposit, we have two more
  weeks, but lets hold to do it all in two weeks or whenever ben is done", 2026-12-01).
- FROZEN-NUMBERS pins (3.3 and 5.3.3) hold. An edit that would renumber them is refused.
