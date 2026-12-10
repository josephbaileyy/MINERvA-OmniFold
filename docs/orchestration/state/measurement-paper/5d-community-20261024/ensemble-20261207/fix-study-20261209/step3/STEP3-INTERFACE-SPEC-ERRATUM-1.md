# STEP3-INTERFACE-SPEC.md, erratum 1 (§2, the derived files' allowed changes)

**By:** the limitation-resolver lane, the spec's author. The compute-director ruled on 2026-12-10, in the binding read
of PR #1946, that this change is required. The spec itself (sha256 `e285c049…`, pinned by `code1/README.md`) is not
edited; this file amends it.

**§2, the derived job files.** The sentence "a derived file can change only the root, the family, the entry point and
the variant check" becomes: "a derived file can change only the root, the family, the entry point, the variant check,
**and the z witness reading** (§3's witness table)."

**Why:** §3's witness table requires a product whose z witness fails to read PREMISE FAILED (z), written and flagged.
`FIX-STUDY-DECLARATION.md` (rev 1.1, lines 384-387) also requires that a failed witness make the product PREMISE
FAILED, never dropped. Only `fb_pilot_s_analyze.py` can read that, so it must read each product's `pfb_s` block and
its `z.pass`. The allowlisted diff test (`nd-unfolding/tests/fb_pilot_s_derived.py`) names those lines. The
declaration wins over the spec (spec, "Governing text").
