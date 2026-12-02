# Audit fix batch 2: the reads (2026-12-02)

**Kind: meaning.** All three edits change what the note says the pseudo-experiments do. They use one convention:
"draw" is a variation sampled for each pseudo-experiment, and "apply ... as surrogates" is a shift made to the
unfolded output afterwards. rewrite-helper drafted the edits and ran the reads. journal-editor copied them here
byte for byte (cmp-verified) and pinned each new sentence in `docs/analysis-note/check_sec4_receipts.py` (AUDIT2).

| dir | family | what was read | rc | verdict |
|---|---|---|---|---|
| [`codex-sec549/`](codex-sec549/) | Codex (gpt-6.2-sol, read-only, `header.txt`) | the original sec5:49 against the B5D code and records | 0 | the original last sentence is accurate, and the factors use raw errors (answers 1-4) |
| [`grok-pair/`](grok-pair/) | Grok | the first draft of A and B ([`inputs/DRAFT-PAIR.md.txt`](grok-pair/inputs/DRAFT-PAIR.md.txt)) | 0 | A ACCEPT-WITH-FIX, B ACCEPT-WITH-FIX |
| [`grok-confirm/`](grok-confirm/) | Grok | the revised pair ([`inputs/FINAL-PAIR.md.txt`](grok-confirm/inputs/FINAL-PAIR.md.txt)) | 0 | A ACCEPT-WITH-FIX, B ACCEPT |
| [`grok-confirm2/`](grok-confirm2/) | Grok | the final three together ([`inputs/FINAL-TRIPLE.md.txt`](grok-confirm2/inputs/FINAL-TRIPLE.md.txt)) | 0 | S3 ACCEPT, A ACCEPT-WITH-FIX, B ACCEPT |

The record and note files each Grok read saw are listed in [`INPUTS-SHA256.txt`](INPUTS-SHA256.txt). Every one equals
its blob at main 5c489f3c, except the first two reads' `sec5_multidim.tex`, which is the blob at f845dbb5f, before
batch 1. Batch 1 changed only sec5:65, not lines 49 or 122.

## What the final read asked for, and what landed

The text that landed is FINAL-TRIPLE with the three fixes of the final read's A verdict folded in. rewrite-helper
checked them against LL5D-DECLARATION.md:116, :169-171 and :271, and journal-editor checked them again against the
same lines and bound them.

| final read's point | disposition |
|---|---|
| A: the later inflation clause on sec5:122 ("spread of the draws") reads as contradicting sec5:49 | fixed: "from the spread of the raw unfolded results at these same tunes, before those surrogates" (B5D-DECLARATION.md:119, b5d_build.py:291-299) |
| A: "recoil energy-response" is narrower than C_resp | fixed: "the energy-response variations" (LL5D:271) |
| A: "detector event-weight variations" over-claims for the primary sixteen-cell reading | fixed: "its primary reading omits the neutron and proton transport bands" (LL5D:116, :169-171), the phrase appA_methods.tex already uses |
| S3: the record names the five lateral bands only by count | the bands are the muon-variable shifts, `2d-unfolding/cov2d/cov2d.py:42` (BeamAngleX, BeamAngleY, MuonResolution, Muon_Energy_MINERvA, Muon_Energy_MINOS), bound by AUDIT2 |
| S3: whether the 2D laterals were remade at each tune or carried | not claimed by S3, and left as it is |
| B: "before any surrogate is applied" is an exclusion, not a pipeline step, and D is built on fixed mean pseudo-data | not changed. The next sentence on sec5:49 already says joint clipping and statistical resampling can move the ratios |
| B: the scaling also rescales GEANT_Neutron and GEANT_Proton (B5D-AMENDMENT-A1.md:43), which "those sources" does not name | not changed. The read gave B ACCEPT, and the sentence does not say the shifts and the normalization are the only enlarged parts |
| B: the errors are centered after they are formed (b5d_build.py:169-172) | not changed. "Raw" is the declaration's word (B5D-DECLARATION.md:119) |

## Coverage of the two families

Grok read all three final edits together. Codex read the substance of sec5:49 (raw errors, the reference without the
laterals or normalization, the scaling over all of C_e), which B now states, but it did not read the edited text of S3,
A or B. This is reported to the director with the PR.
