# DECISION 2026-12-10: Joseph's wording for the abstract's release sentence

Joseph's decision, relayed by the desk session through the compute-director
(`/srv/omnifold/handoffs/director.TO-director-note.md`, entry 2026-12-10T16:03:36Z, heading "JOSEPH WORDING"). His go:
"yes lets put it in". He has sent the wording to the co-author. Recorded by the note director (director-note). The
abstract is in Ben's frozen span (DECISION-20261205). This is Joseph's own edit of it, as in
DECISION-20261210-joseph-abstract-sec1-wording.md, so `check_sec4_receipts.py`'s BEN-FREEZE pin for main_note.tex moves.
sec_intro.tex and sec2_datasets.tex are unchanged.

1. **Release sentence.**
   - Was (round 2, Joseph's wording of earlier today): "In addition to presenting the five-dimensional cross section
     in sixteen phase-space voxels, we also release their covariances, per-event weights on the simulated events, and
     accompanying software."
   - Now: "In addition to presenting the five-dimensional cross section in sixteen phase-space regions with their
     covariance, we also release the unbinned unfolded data as per-event weights on simulated events, and accompanying
     software."
   - The deposit provides the sixteen cell integrals with their covariance, and the per-event OmniFold weights on the
     32,849,103 simulated events (App. A.1). The sentence carries no C-PUBLISH manifest site (manifest --check
     unchanged).

## Consequences in the checks

- BEN-FREEZE: main_note.tex re-pinned 4297fcc1... -> the new span's sha256, with a comment.
- Carried to note/v1 and Overleaf in the next push round (DECISION-20261209e).
