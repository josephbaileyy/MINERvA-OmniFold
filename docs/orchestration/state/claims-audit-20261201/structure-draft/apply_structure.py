"""Batch 3 structure items B3-9..B3-11 (Joseph 2026-12-02). Applies to docs/analysis-note in the given tree.

Moves are verbatim: each moved sentence or block is cut from its old place and pasted byte-identical. The only other
edits are the named pointer edits and the text labelled NEW.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1]) / "docs/analysis-note"
s3p, s5p = root / "sec3_twod.tex", root / "sec5_multidim.tex"
s3, s5 = s3p.read_text(), s5p.read_text()


def once(text, old, new, tag):
    n = text.count(old)
    assert n == 1, f"{tag}: found {n} times"
    return text.replace(old, new)


# --- sentences of sec5:122 that leave Sec. 5.3.3 ---------------------------------------------------------------------
S10 = ("For the muon cross section, the per-bin test flags \\lrval{cov2d-ar23-nflagged} of the \\lrval{q-ncells} bins at "
       "the first tune and \\lrval{cov2d-g18-nflagged} at the second.")
S11 = ("The joint regions, however, contain the truth in \\lrval{cov2d-ar23-joint} and \\lrval{cov2d-g18-joint} of "
       "\\lrval{cov2d-ntoys} pseudo-experiments (Sec.~\\ref{sec:coverage-tunes}).")
S12 = "A bias that is small in every bin can still give a large joint distance when it is coherent across many bins."
S13 = ("Under the covariance rebuilt at each tune, the mean offset from the truth alone gives $\\chi^2/\\mathrm{ndf}$ of "
       "\\fvval{t2a-bias-ndf-ar23} at the first tune and \\fvval{t2a-bias-ndf-g18} at the second, so that covariance "
       "does not describe the estimator's bias at these tunes.")
NEW_PTR = "Section~\\ref{sec:coverage-tunes} gives the per-bin and joint results for the muon cross section."

# B3-10a: in Sec. 5.3.3, S10-S13 are replaced by one NEW pointer sentence. S10 and S11 repeat Sec. 3.3's counts,
# S12 repeats Sec. 3.3's "small but coherent" sentence, and S13 moves to Sec. 3.3 (B3-10b).
s5 = once(s5, " ".join([S10, S11, S12, S13]), NEW_PTR, "B3-10a")

# B3-10b: S13 moves verbatim into Sec. 3.3, after the "small but coherent" sentence, whose pointer to Sec. 5.3.3 is
# dropped (named pointer edit: that sentence's explanation now follows it in place).
OLD33 = ("The per-bin biases are small but coherent across bins, so their joint distance is large "
         "(Sec.~\\ref{sec:closure-interval-diagnostics}).")
NEW33 = "The per-bin biases are small but coherent across bins, so their joint distance is large. " + S13
s3 = once(s3, OLD33, NEW33, "B3-10b")

# B3-10c: Sec. 3.2's pointer for the mean offset now goes to Sec. 3.3 (named pointer edit).
s3 = once(s3, "The held-out-tune closures show a mean offset that the covariance does not describe "
              "(Sec.~\\ref{sec:closure-interval-diagnostics}).",
          "The held-out-tune closures show a mean offset that the covariance does not describe "
          "(Sec.~\\ref{sec:coverage-tunes}).", "B3-10c")

# B3-9: Sec. 3.3's title (NEW) and a paragraph heading for the held-out-tune block (NEW). \paragraph is unnumbered
# (no secnumdepth change), so sec:coverage-tunes still takes 3.3.
s3 = once(s3, "\\subsection{Closure tests}\n", "\\subsection{Closure and interval coverage}\n", "B3-9a")
s3 = once(s3, "\\phantomsection\\label{sec:coverage-tunes} We also test",
          "\\paragraph{Coverage at held-out tunes.} \\phantomsection\\label{sec:coverage-tunes} We also test", "B3-9b")

# B3-11: the two run-period paragraphs (with their label and search comment) move verbatim from the end of Sec. 5.2
# to the end of Sec. 5.1.
start = s5.index("\n\\phantomsection\n\\label{sec:fived16-pl}\n")
end = s5.index("\n\\subsection{Validation}")
block = s5[start:end]
assert block.count("In separate five-observable unfoldings") == 1 and block.count("The run-period covariance represents") == 1
s5 = s5[:start] + s5[end:]
anchor = "Appendix~\\ref{app:higher-dimensional-projections} gives the cell-by-cell decomposition and the correlation matrix.\n"
s5 = once(s5, anchor, anchor + block.rstrip("\n").lstrip("\n").join(["\n", "\n"]), "B3-11")

s3p.write_text(s3)
s5p.write_text(s5)
print("applied B3-9a, B3-9b, B3-10a, B3-10b, B3-10c, B3-11")
