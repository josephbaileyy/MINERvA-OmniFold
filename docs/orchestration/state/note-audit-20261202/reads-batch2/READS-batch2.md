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
| [`codex-final3/`](codex-final3/) | Codex (gpt-6.2-sol on codex-school, read-only, `header.txt`) | the three edits as they stood at bc8bc9d0 ([`inputs/EDITS.md.txt`](codex-final3/inputs/EDITS.md.txt)) | 0 | S3 ACCEPT, B ACCEPT-WITH-FIX, A ACCEPT-WITH-FIX |
| [`codex-reread2l/`](codex-reread2l/) | Codex (gpt-6.2-sol on codex-school, read-only, `header.txt`) | the two sentences changed after codex-final3, as they stood at d2a958d9 ([`inputs/CHANGES.md.txt`](codex-reread2l/inputs/CHANGES.md.txt)) | 0 | sec5:49 ACCEPT-WITH-FIX, sec5:122 ACCEPT |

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
| B: GEANT_Neutron and GEANT_Proton (the row above that reads "not changed") | superseded by [`codex-final3/`](codex-final3/) (out.txt 6ca371d7), which asked for the fix in the next section |

## What the Codex read of the final three asked for, and what landed

Codex read the three edits as they stood at the PR head bc8bc9d0, with the records and code they describe. Every
input equals its blob at bc8bc9d0 ([`INPUTS-SHA256.txt`](INPUTS-SHA256.txt)). It accepted S3 and gave B and A one fix
each. Both fixes landed as Codex worded them, and the director approved them on 2026-12-02. journal-editor checked
each against the records and bound it in AUDIT2.

| Codex read's point | disposition |
|---|---|
| B: "those sources" leaves out GEANT_Neutron and GEANT_Proton, which the primary toys omit and the same scaling acts on | fixed: "The scaling also enlarges those sources and the neutron and proton transport bands omitted from the primary pseudo-experiments, so it does not establish coverage." (B5D-AMENDMENT-A1.md:42-45, LL5D-DECLARATION.md:89-90) |
| A: the inflation clause names the wrong quantity, because the build measures raw unfolded-minus-truth errors against each toy's own truth | fixed: "the spread of the primary pseudo-experiments' raw errors relative to their own truths" (b5d_build.py:299). "Primary" holds because the factors use only the `minus2` toys (b5d_build.py:33, :426-427, B5D-DECLARATION.md:106, :133) |
| A: the sixteen-cell toys also resample MC and template statistics | not changed. Codex marked it as left implicit, not as a fix, and the director ruled that no change is needed |
| A: the supplied records do not establish which 2D lateral route ran | not changed, for the same reason. S3 makes no claim about the route |
| Reading the three lines together: no two conflict | no change |
| B: the fixed sentence in the first row of this table ("enlarges those sources and ...") | superseded by [`codex-reread2l/`](codex-reread2l/) (out.txt d8ee5380), in the next section |

## What the Codex re-read of the two changed sentences asked for, and what landed

Codex read only the two sentences that changed after codex-final3, as they stood at d2a958d9. Every input equals its
blob at d2a958d9 ([`INPUTS-SHA256.txt`](INPUTS-SHA256.txt)). It accepted sec5:122 and found that "primary" is right.
It gave sec5:49 one fix, which landed as Codex worded it, and the director approved it on 2026-12-02. The director
ruled that no further read follows, because the text is the reader's own replacement and the code confirms it.

| Codex re-read's point | disposition |
|---|---|
| sec5:49: "enlarges those sources" overstates what is shown for each source, because the inflation acts on the whole covariance along its active eigenmodes | fixed: "The scaling also rescales the covariance contributions from those sources and from the neutron and proton transport bands omitted from the primary pseudo-experiments, so it does not establish coverage." L is built from C_e's own eigenvectors (b5d_build.py:224-233, B5D-DECLARATION.md:142), so it rescales each source's share, not a size the record shows for each source |
| sec5:122: supported, and "primary" is right | no change |
| neither line conflicts with the rest of its line or with the other line | no change. Line 122's "It enlarges that whole term" stays true, because every applied multiplier is at least 1 (b5d_build.py:217-219, B5D-DECLARATION.md:137-138) |

## Coverage of the two families

Grok read all three final edits together. Codex read the substance of sec5:49 (raw errors, the reference without the
laterals or normalization, the scaling over all of C_e), which B now states, but it did not read the edited text of S3,
A or B. This is reported to the director with the PR.

Codex has since read the edited text of all three ([`codex-final3/`](codex-final3/)). The two lines that changed after
that read get a further Codex read of those lines only.

That re-read is [`codex-reread2l/`](codex-reread2l/). The one sentence it changed gets no further read, by the
director's ruling.
