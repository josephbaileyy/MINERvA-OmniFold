#!/usr/bin/env python3
"""Assert that struck (retracted) values reach the NOTE build and no other.

WHY THIS EXISTS, AND WHY IT IS NOT A BUILD FLAG
-----------------------------------------------
`\\dead{}` (preamble.tex) renders a retracted value struck-through and grey. Strike-not-erase is
right for an internal audit trail and wrong for anything outward-facing.

The oversight session reported that the macro "renders in all three builds" and recommended making
it build-conditional on `\\ifPAPER`. That premise was WRONG and the recommendation would have made
things worse. Measured 2026-08-11: the five struck magnitudes appear 8x in main_note.pdf and 0x in
main_paper.pdf / main_primer.pdf. The macro is DEFINED in the shared preamble but USED only in
`app_statmethods.tex` and `sec_pet.tex`, and those two files are `\\input` by main_note ONLY. A
build-conditional would have been a conditional guarding a case that cannot occur -- and an
unnecessary conditional is one more gate that can silently fail the wrong way.

But the containment is INCIDENTAL, not enforced: it holds because of which files the paper happens
to include. Add `app_statmethods` to paper_body, or write one `\\dead{}` into paper_body.tex, and
struck retracted numbers appear in a paper-bound PDF with nothing complaining. This test converts
that accident into an invariant.

BOTH DIRECTIONS ARE CHECKED ON PURPOSE
    paper/primer: no `\\dead{}` in the include closure   (the containment)
    note:         `\\dead{}` IS present, and the values DO appear in its PDF  (the positive control)
A test that only asserted absence would pass if `\\dead{}` vanished from the repo entirely, or if
the note quietly stopped marking its retractions. That is this repo's most-repeated defect shape --
a gate that cannot fail -- so the positive control is not optional.

A THIRD INVARIANT, ADDED 2026-10-03: inside the note, `\\dead{}` occurs only in `app_history.tex`.
The note's history (struck values, withdrawn arguments, superseded constructions) was moved into
that one appendix so the body reads as current state; the struck values now live there and nowhere
else in the note (the note before the move is commit 152ef7a6). A `\\dead{}` written into any other
note file is a struck value back in the body, and the check fails. The positive control above
still applies: the note must carry struck values, now all of them in `app_history.tex`.
test_build_all.py::StruckOnlyInHistoryTest plants one in a body file to show this check fires.

EXTENDED 2026-10-12 TO A SECOND NOTE BUILD. The PET studies left main_note for a companion note,
pet_note.tex, and their struck values moved with them, verbatim, from app_history.tex into
app_history_pet.tex. `STRUCK_ALLOWED` names each note-audience build with its one history file; the
invariant above holds per build, and each note runs its own positive control against its own PDF,
so neither note's strikes can vouch for the other's. The paper and primer are still checked against
every struck literal either note was shown to render.

MOVED 2026-10-21 OUT OF THE POSTED NOTE (DECISION-20261021-joseph-da-and-note-records.md item 2: the analysis note
posted as supplementary material is not a records ledger). app_history.tex is no longer input by main_note.tex; it is
input, verbatim, by the internal records document main_records.tex, which is never posted. `STRUCK_ALLOWED` therefore
names main_records, not main_note, and main_note is now checked as OUTWARD-FACING: no `\\dead{}` may reach its
closure, and its PDF is searched for every struck literal the records PDF (and the PET note's) was shown to render.
The PET note is unchanged. Making main_note outward exposed five digit coincidences in its PDF, measured on
2026-10-21 against the 64 literals the records PDF renders and the PET note's, and listed at `UNIT_REQUIRED` and
`CONTEXT_EXEMPT`; nothing else in it matched.
test_build_all.py::PostedNoteIsOutwardTest shows that a `\\dead{}` in main_note's closure, and a struck literal in
main_note.pdf, each now FAIL.

The struck values are DERIVED from the sources, never hardcoded: a hardcoded list silently stops
covering anything added after it was written. Macro-valued `\\dead{\\petRatio}` bodies are resolved
through values.tex, and any body this script cannot reduce to a literal is REPORTED rather than
skipped quietly.

Usage:  python3 check_dead_containment.py [--dir <analysis-note dir>]
Exit 0 = invariant holds. Exit 1 = violation or an unresolvable input.

THE VERDICT NAMES ITS OBJECT (KNOWN_ISSUES row 64). The PDFs are gitignored build products, so the
same sha is red in a clean checkout and green where somebody built the note. The `RESULT ::` line
therefore carries the HEAD sha, whether the note directory is clean, the mode (`strict` or
`source-only`), and the sha256 and freshness of every PDF the PDF stage read. Freshness is judged
from latexmk's own `<driver>.fdb_latexmk`, which records the md5 of every source the PDF was built
from: a PDF whose recorded sources no longer match the files on disk is STALE and fails strict
mode, because its text describes a different note from the one the source stage just read. A PDF
with no .fdb_latexmk is reported as freshness `unknown`, never as fresh.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

#: main_paper ("paper") was retired on 2026-11-21 (docs/POST_PUBLICATION_REORG_PLAN.md, family "short paper").
BUILDS = {"main_note": "note", "pet_note": "pet-note",
          "main_primer": "primer", "main_records": "records"}
#: The note-audience builds, each with the ONE file in it that may carry \dead{}. pet_note joined on
#: 2026-10-12, when the PET studies left main_note for a companion note and their struck values moved
#: with them, verbatim, from app_history.tex into app_history_pet.tex. Each listed build must carry
#: struck values (its positive control); every build NOT listed here is outward-facing and must
#: carry none. To make a note build strike-free, delete its entry -- it is then checked as outward.
#: 2026-10-21: main_note's entry was deleted and main_records holds app_history.tex instead (see the module docstring).
STRUCK_ALLOWED = {"main_records": "app_history.tex", "pet_note": "app_history_pet.tex"}

INPUT_RE = re.compile(r"\\(?:input|include)\{([^}]+)\}")
# `\s*` is load-bearing and BEN-090 is the reason. This read `r"\\dead\{"` from 4f75e50 until
# 2026-08-12: enforcement landed and was evadable by one character, because `\dead {x}` renders
# identically and did not match. The evasion form is NOT hypothetical and not an imagined careless
# author -- LaTeX EMITS it. `sec_pet.tex:91` was (at the time) `$\dead{\petRatio}$`, unspaced, and `\newlabel`
# serialises it into `main_note.aux:345` as `\dead {\petRatio }`. So the string this regex could not
# match is the string LaTeX writes when it round-trips its own input. Consequence worth keeping:
# the natural "robust" way to build an include closure is to read the build's own .aux or .fls
# instead of regex-parsing \input, and any check that does so reads precisely the form the old
# pattern was blind to -- the better instrument walks straight into the hole.
# `match_braced(text, m.end() - 1)` still holds: the match ends at `{` whatever precedes it.
#
# AND `\s*` ALONE IS STILL NOT ENOUGH. Session D demonstrated the residual end to end on a copy:
#
#     \noindent CommentEvade: $\dead%c
#     {9.87654}$ here.
#
# checker PASS exit 0, `latexmk -pdf main_paper` exit 0, and `pdftotext main_paper.pdf` line 1013
# reads "CommentEvade: 9.87654 here." TeX skips a comment AND its terminating newline while scanning
# for an undelimited argument, so `\dead%<comment>\n{x}` is the same token stream as `\dead{x}` --
# and `%` is not whitespace, so `\s*` does not reach it. Comments are therefore stripped BEFORE
# matching, and the negative lookbehind is load-bearing: without it `\dead{50\%}` would be corrupted
# by the strip and the check would stop finding a body that exists.
#
# Occupied vs latent, because they are not the same risk: the SPACED form is emitted by the build
# today (`\newlabel` serialises `\dead{\petRatio}` into `main_note.aux:345` as `\dead {\petRatio }`).
# [At the time, 2026-08-12. Measured 2026-10-03: no `\dead` sits in a caption or heading, so no
# build currently writes one into an .aux; the spaced form is latent again, and still covered.]
# Nothing emits the COMMENT form today. Both are covered; only one is currently occupied.
COMMENT_RE = re.compile(r"(?<!\\)%[^\n]*")  # `[^\n]*`, not `.*?\n`, so line positions are preserved
DEAD_RE = re.compile(r"\\dead\s*\{")


def strip_comments(text: str) -> str:
    """Remove TeX comments, honouring an escaped `\\%`. Newlines are preserved."""
    return COMMENT_RE.sub("", text)


def dead_spans(text: str) -> list[str]:
    """Bodies of every `\\dead{...}` in `text`, across whitespace and comment separation."""
    scanned = strip_comments(text)
    out = []
    for m in DEAD_RE.finditer(scanned):
        body = match_braced(scanned, m.end() - 1)
        if body is not None:
            out.append(body)
    return out
NEWCMD_RE = re.compile(r"\\newcommand\{\\([A-Za-z]+)\}\{([^}]*)\}")
# a decimal literal with at least one digit after the point -- bare integers are far too
# collision-prone to search for in a rendered PDF
NUM_RE = re.compile(r"\d+\.\d+")

# NARROWED 2026-08-21, on this check's own instruction ("narrow this check rather than deleting
# it") after the 6c negweight gate made it FAIL on five values that were ALL digit coincidences,
# verified by eye in both outward PDFs:
#     0.13 -> the arXiv id `2110.13372`      1.4  -> figure axis ticks `1.45`, `1.40`
#     12.6 -> the generator version `2.12.6`  6.8  -> the LIVE values `6.87 %` / `6.86 %`
#     0.3  -> figure axis ticks `0.25 < p_T < 0.33` and a bare tick `x 0.3`
# TWO INDEPENDENT NARROWINGS, because either alone still misfires:
#   (1) TOKEN BOUNDARY. The old test was `v in txt`, a substring, so `6.8` matched `6.87` -- it
#       reported a struck value leaking when what was present was a DIFFERENT, LIVE number that
#       happens to start with the same digits. A struck literal now has to appear as a whole
#       number token, with no digit or `.` adjacent on either side.
#   (2) MINIMUM SIGNIFICANT DIGITS. Boundary matching alone still fails on `0.3`, because a bare
#       `0.3` is a real axis tick in a document full of plots. The existing comment above already
#       reasons this way about bare integers ("far too collision-prone"); two significant digits
#       is the same problem one step along. Values below the threshold are NOT dropped silently --
#       they are reported in the same named coverage-gap line as integer-only bodies, so the gap
#       stays legible and the source stage still guards them.
# WHAT THIS DELIBERATELY DOES NOT DO: it does not weaken coverage of any value that can actually
# discriminate. Every 6b/6a literal stays covered -- 94.1, 77.6, 98.5, 1.006, 3.0727e-38, 0.9987,
# 0.986, 0.982, 0.999, 1.000, 10.9 all carry three or more significant digits.
SIG_MIN = 3

#: A GATE SCOPED TO ONE FILE CANNOT REACH A USAGE IN ANOTHER, and the 6c gate proved it: all 16
#: `\nw*` macros were struck in `app_negweight.tex` and the gate was recorded as complete, while
#: `sec_method.tex` quoted `\nwPctTot` LIVE the whole time. Found by the negweight durability lane,
#: not by this checker, which is the gap being closed here. Same mechanism as OI-146's derived
#: descendants: enumerate the USAGES, never one file's usages.
#: THE GATED SET IS DECLARED, NOT INFERRED, so ungating is a deliberate act that has to edit this
#: list. The four synthetic-toy values (nwToyNeg, nwToyPur, nwToyBias, nwToySeed) were never in it:
#: they are attested by a committed deterministic producer.
#:
#: EMPTIED 2026-08-21 BY THE NEGWEIGHT DURABILITY LANE, on Joseph's ruling, and empty rather than
#: deleted so the next gating has somewhere to go. The twelve real-data/production values were gated
#: because they rested on untracked scratch; their 247 backing ROOTs are now on tape, digest-verified
#: server-side, confirmed by a full read off tape, and RESTORED end to end -- 247 of 247 recovered,
#: digest-matched and reopened -- by a committed, adversarially tested route.
#: nwSystResid and nwStatResid leave with them because they are \fpeval-DERIVED from nwSystRatio and
#: nwStatRatio (OI-146): a descendant cannot be gated independently of its parent without the gate
#: asserting two different things about one number.
#: Evidence: docs/orchestration/RECEIPT-20260821-negweight-hpss-durability.md and
#: docs/orchestration/state/negweight-hpss-durability-20260821.json.
#: WHAT UNGATING DID NOT DO: it did not make negative-weight injection a supported production path
#: and it changed no default. That is a claim about the note's PROSE, which this checker does not and
#: should not police -- do not add a keyword rule here for it.
#: AN EMPTY SET MAKES THIS CHECK INERT, WHICH IS WHY IT NOW HAS A TEST. With no gated names the
#: detector iterates over nothing and reports success by looking at nothing -- this repo's most
#: repeated defect shape, and installing it silently would be worse than the gap it replaced.
#: test_build_all.py::GatedMacroDetectorTest exercises it against a synthetic note directory in both
#: directions, so the mechanism stays proven while the production set is empty.
GATED_NW_MACROS = ()


def gated_macro_usages(note_dir):
    r"""Every usage of a GATED macro outside values.tex, with whether it is inside `\dead{}`.

    Returns `(live, struck)` as lists of "file:line". A macro NAMED as text -- e.g.
    `\texttt{\textbackslash nwSigPur}` in a provenance notice -- is not a usage and is excluded,
    because printing a macro's NAME is how a gate notice explains itself without defeating itself.
    """
    live, struck = [], []
    for path in sorted(note_dir.glob("*.tex")):
        if path.name == "values.tex":
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        spans = []
        for m in DEAD_RE.finditer(text):
            body = match_braced(text, m.end() - 1)
            if body is not None:
                spans.append((m.start(), text.index(body, m.end() - 1) + len(body)))
        for name in GATED_NW_MACROS:
            for m in re.finditer(r"\\" + name + r"(?![A-Za-z])", text):
                # `\textbackslash nwFoo` is the macro's NAME in prose, not a use of it
                before = text[max(0, m.start() - 40):m.start()]
                if "textbackslash" in before:
                    continue
                where = f"{path.name}:{text.count(chr(10), 0, m.start()) + 1}"
                inside = any(a <= m.start() <= b for a, b in spans)
                (struck if inside else live).append(f"{where} \\{name}")
    return live, struck


def sig_digits(v: str) -> int:
    """Significant digits in a decimal literal: leading zeros are not significant."""
    return len(v.replace(".", "").lstrip("0"))


# The trailing boundary is `(?!\d|\.\d)`, not `(?![\d.])` (review F7, 2026-10-21): the old form refused a match
# followed by ANY full stop, so a struck value ending a sentence ("a ratio of 1.014.") was never a hit. A digit, or
# a point that continues the number ("1.0140", "1.014.5"), still blocks the match.
TOKEN_END = r"(?!\d|\.\d)"


def token_hit(value: str, text: str) -> bool:
    """True only if `value` appears as a complete number token, not inside a longer number."""
    return re.search(r"(?<![\d.])" + re.escape(value) + TOKEN_END, text) is not None


# NARROWED 2026-10-11, on this check's own instruction, after it FAILED main_paper.pdf on `0.564`,
# verified by eye in the outward PDFs: the paper and primer print the LIVE published-sigma pull RMS
# 0.564 (\pullRMS, re-measured for the LightGBM 2D central value; docs/publication/
# DECISION-20261011-joseph-2d-central-lightgbm-seed42.md), in Sec. IV A and in the Fig. 1 inset, while
# app_history.tex strikes `0.564\%`, the superseded 2D statistical per-bin median spread -- a different
# quantity that happens to share three digits. A leak of the struck value would print as a percentage,
# so for a literal listed here only the token FOLLOWED BY ITS UNIT is a hit in an outward build. Every
# other literal keeps the bare-token test. The note's positive control uses the same rule, so a listed
# literal counts as rendered in the note only WITH its unit (the live bare 0.564 cannot satisfy it). test_build_all.py::UnitRequiredLiteralTest checks both directions and that every key is
# struck WITH that unit in app_history.tex, so this cannot become a silent general exemption.
#
# EXTENDED 2026-10-21 when main_note became outward-facing (DECISION-20261021-joseph-da-and-note-records.md item 2).
# Measured on the posted note's PDF text against the 64 literals: three literals app_history.tex strikes WITH a percent
# sign print bare in the note as different, live quantities, verified at the source --
#     1.008 -> \medianBinRatio, the live median per-bin ratio ours/paper (values.tex), struck as `1.008\%`
#              (the superseded Flux-band median);
#     0.563 -> a live entry of the App. A estimator table (app_statmethods.tex), struck as `0.563\%`;
#     2.26  -> "0.08--2.26 of the band's sigma" (sec_systematics.tex), struck as `2.26\%`.
# The keys apply to every outward build, not only main_note, so for the paper and the primer the bare forms of these
# three literals stopped being hits on 2026-10-21 (review N6). Measured then: neither prints any of them bare.
# Added 2026-10-31 (the 5B text round, when the sixteen-cell tables began to print the run-period block's readouts),
# verified at the source:
#     3.65  -> the live NuWro pull in cell R14 under the reported covariance (values_fived16.tex g-nuwro-pull-R14, the
#              note's pulls table), struck as `3.65\%` (the superseded 2D Flux-band per-bin median, app_history.tex).
UNIT_REQUIRED = {"0.564": "%", "1.008": "%", "0.563": "%", "2.26": "%", "3.65": "%"}

# A struck literal whose bare form also prints as a different, live quantity in ONE outward build, in ONE declared
# context, and cannot be told apart by a unit. Added 2026-10-21 with main_note's move to outward-facing
# (DECISION-20261021-joseph-da-and-note-records.md item 2), each verified at the source:
#     1.014 -> RETIRED 2026-11-22 (rewrite into main): app_history.tex still strikes the bare 2D combined log-normal
#              chi2/ndf `1.014`, but the live "(mean weight 1.014)" context it exempted no longer prints: the
#              journal-voice rewrite's Part 5 (part5_validation.tex inputs sec5_multidim.tex) has no closure-table row
#              for the injected q3 bump, and main_note.pdf prints no 1.014. main() refused the entry as STALE. Without
#              it, any 1.014 in the posted note is a hit again.
#     0.912 -> app_history_pet.tex strikes \petRatio, the legacy PET/GBDT total ratio 0.912; the posted note prints
#              the live fixed-truth coverage fraction \covTwoDCTwo (values.tex). Until the journal-voice rewrite it
#              printed as "C2 = 0.912"; since then (appA_methods.tex, re-pointed 2026-11-22, each context checked by
#              eye in main_note.pdf) as "the two-standard-deviation score is 0.912" and, in the validation table,
#              "Coverage is 0.679 and 0.912, respectively". Only those two contexts are removed.
#              2026-12-07 (cuts, #3): appA_methods.tex became records_noteapp_statmethods.tex, input by main_records
#              only, so main_note's closure prints \covTwoDCTwo 0 times and the CONTEXT_MACRO cap exempts nothing in
#              main_note.pdf; the source is re-pointed, not deleted, because the fixtures in test_build_all.py exercise
#              the staleness guard through this entry. Deleting it with a fixture rewrite is on the follow-up list.
# Each entry is (build, literal): (regex of the declared context in that build's PDF text, source file, the source
# text that prints it); source and text may instead be equal-length tuples, each pair required to hold (0.912: the
# live macro's definition and each source sentence that prints it). An entry in CONTEXT_MACRO is also capped by its
# source: the PDF may show the context no more often than the build's closure prints the live macro, so a struck
# literal typed into a new sentence of the same wording still fails. Only the declared context is removed before the search, and only in the named build; the
# literal anywhere else in that PDF, or anywhere in another outward PDF, is still a hit.
# main() itself refuses a stale entry (review F8): the build FAILS if an entry's build is not outward-facing, if its
# source text no longer occurs in its source file, or if its literal is no longer struck in any strike-carrying build.
# test_build_all.py::ContextExemptLiteralTest checks both directions of the exemption and that this guard fires.
# Added 2026-10-31 (the 5B text round), each verified at the source:
#     [RETIRED 2026-11-26: under C_e^infl the pull is 1.58, so the entry below is removed]
#     1.65  -> the live MINERvA Tune v1 pull in cell R15 under the reported covariance (values_fived16.tex
#              g-tune-pull-R15, the note's pulls table); struck as the norm `1.65 x 10^-38 cm^2/nucleon` (the records'
#              removed conservative-variant shift), which prints with its "x 10". Only a bare 1.65 not followed by "x"
#              is removed, and only in main_note.
#     [RETIRED 2026-11-26: the note prints the C_e^infl (V_F) modes figure, fd/with-vf/figures 889e175b, whose NuWro
#     third mode is "sigma = 2.49%, distance +3.77 sigma" and which prints no 6.86; the entry below is removed]
#     6.86  -> the live relative sigma of NuWro's third chi2 mode, printed in the modes figure as "sigma = 6.86%,
#              distance +4.99 sigma" (GENCMP amendment E's with-arm fd_g_fig_modes.json plotted.panels, sigma
#              0.0685528; the figure the note prints since the E round, 2026-11-01); struck as `6.86\%` (the
#              superseded 2D per-bin median relative sigma). Only the figure's "= 6.86%, distance" context is removed.
# Added 2026-11-17 (the note's currency batch A, limitation-resolver), verified at the source:
#     0.377 -> the live retained fraction of IBU at 200 iterations at the q3 tilt, printed negative as "-0.377" in
#              sec_fived16.tex's prior-retention paragraph (values_fived16.tex prr-rho-ibu200-q3, the FD-PRR readout
#              9238f22b); struck as `0.377\%` (the superseded per-bin median of MaCCQE, app_history.tex:56). Only a
#              0.377 preceded by a minus sign and not followed by a digit, a point or a percent sign is removed, and
#              only in main_note.
# Added 2026-11-19 (DECISION-20261119g, the director's ruling; director-helper-3), verified at the source.
#     [RETIRED 2026-11-28, IBUSD-PE: ibusd-k10-sig is 3.075 on the published pT edges and no 3.066 prints live; the
#     entry below is removed]
#     3.066 -> the live descriptive chi2/ndf between the recorded OmniFold E_R and IBU on the signed target at ten
#              iterations, printed in sec_results.tex sec:results-benchmarks as "from 3.120 to 3.066 at ten
#              iterations" (values_fived16.tex ibusd-k10-sig, the signed-data readout a4ec72c1; OUTCOME-20261119-
#              ibu-signed-data.md row 20); struck as \SI{3.066e-38}{} (app_history_pet.tex:28, the retracted GBDT
#              absolute total), which prints with its "x 10^-38". A digit coincidence: only the 19g sentence's
#              context "from 1.623 to 1.621 at five iterations and from 3.120 to 3.066" is removed, and only in
#              main_note; a 3.066 anywhere else, the struck total included, is still a hit.
# Added 2026-12-24 (the release build at c98740fb stopped here), both verified at the source:
#     3.066 -> the live integrated cross section of version 2 (values_note.tex vp-int: make_values_projection.py reads it from the pinned
#              projection of the five-observable result), printed in Sec. 5.1 as "(3.066 x 10^-38 against 3.039 x 10^-38 cm^2"; struck as
#              the GBDT total at two iterations, a legacy number (app_history_pet.tex). Two estimates of one quantity that agree to three
#              digits, not the old number. Only the sentence's own "(3.066 x 10-38 against 3.039" is removed, or, since
#              2026-12-24, "integrated cross sections differ by 0.9% (3.066 x 10-38": a page break can fall inside the first.
#     6.24  -> the live share of the cross section in cell R02, in percent (values_note.tex f-R02, the sixteen-cell table); struck as an old
#              uncertainty norm in cm^2/nucleon (app_history.tex, \gbdtFiveCVTrace). Only the 6.24 between its neighbors R01 and R03 in the
#              table, 36.7 and 4.28, is removed.
# Added 2027-01-01 (the director's yes of that day), verified at the source:
#     1.65  -> the live median of the interaction-model term of muon-only OmniFold, in percent (values_note.tex mo-med-model, from
#              muon-only-20261231; 1.6490 in the record), printed in App. A.5's table of that uncertainty by source; struck as an old number
#              (app_history.tex). pdftotext gives the table column by column, so only the 1.65 between the medians above and below it, 3.72
#              (flux) and 1.67 (detector), is removed. Table 2 has the same row name with other neighbors.
CONTEXT_EXEMPT = {
    ("main_note", "0.912"): (r"(?:two-\s*standard-\s*deviation\s+score\s+is|Coverage\s+is\s+[0-9.]+\s+and)\s+0\.912(?!\d|\.\d)",
                             ("values.tex", "records_noteapp_statmethods.tex", "records_noteapp_statmethods.tex"),
                             (r"\newcommand{\covTwoDCTwo}{0.912}",
                              r"the two-standard-deviation score is \covTwoDCTwo{}",
                              r"Coverage is \covTwoDCOne{} and \covTwoDCTwo{}, respectively")),
    ("main_note", "1.65"): (r"(?<=\D3\.72)\s+1\.65(?=\s+1\.67(?!\d))", ("values_note.tex", "appD_reproducibility.tex"),
                            (r"\@namedef{fv@mo-med-model}{1.65}", r"Interaction model & \fvval{mo-med-model} & \fvval{mo-tr-model} \\")),
    # An earlier ("main_note", "1.65") REMOVED 2026-11-26, C_e^infl (V_F, readings #1368): g-tune-pull-R15 is 1.58, so 1.65 no longer prints live
    ("main_note", "0.377"): (r"[\u2212-]\s*0\.377(?![\d.%])", "values_fived16.tex", r"\@namedef{fv@prr-rho-ibu200-q3}{-0.377}"),
    # ("main_note", "6.86") REMOVED 2026-11-26, C_e^infl (V_F): the modes figure the note prints no longer shows 6.86%
    ("main_note", "3.066"): (r"integrated\s+cross\s+sections\s+differ\s+by\s+0\.9%\s+\(3\.066\s*\u00d7\s*10\s*[\u2212-]\s*38(?!\d)|\(3\.066\s*\u00d7\s*10\s*[\u2212-]\s*38\s+against\s+3\.039(?!\d)", ("values_note.tex", "sec5_xsec.tex"),
                             (r"\@namedef{fv@vp-int}{3.066\times10^{-38}}", r"($\fvval{vp-int}$ against $\num{\sigTwoDpaper}\,\mathrm{cm}^2$ per nucleon)")),
    ("main_note", "6.24"): (r"(?<=36\.7)\s+6\.24(?=\s+4\.28(?!\d))", "values_note.tex", r"\@namedef{fv@f-R02}{6.24}"),
    # ("main_note", "3.066") first REMOVED 2026-11-28, IBUSD-PE: ibusd-k10-sig is 3.075 on the published pT edges, so 3.066 no longer prints live
}
# The live macro that alone may print an exempt context (see above): (build, literal) -> macro name.
CONTEXT_MACRO = {("main_note", "0.912"): "covTwoDCTwo"}
# How an exempt context renders when its source is not the printed text (a figure's sidecar), for the tests.
CONTEXT_RENDERED = {("main_note", "0.912"): "the two-standard-deviation score is 0.912",
                    ("main_note", "3.066"): "differ by 0.9% (3.066 \u00d7 10\u221238\nagainst 3.039 \u00d7 10\u221238 cm2 per nucleon)",
                    ("main_note", "6.24"): "32.7\n36.7\n6.24\n4.28\n49.0",
                    ("main_note", "1.65"): "Run-period differences\n\n3.72\n1.65\n1.67\n3.05\n1.40"}


def exempt_text(driver: str, text: str) -> str:
    """`text` with every declared CONTEXT_EXEMPT context of `driver` removed."""
    for (build, _value), (pattern, _source, _printed) in CONTEXT_EXEMPT.items():
        if build == driver:
            text = re.sub(pattern, " ", text)
    return text


def canonical_layout(note_dir: Path) -> bool:
    """True iff note_dir is <git toplevel>/docs/analysis-note, the only layout with docs/orchestration/ beside it."""
    top = subprocess.run(["git", "-C", str(note_dir), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return top.returncode == 0 and Path(top.stdout.strip()).resolve() / "docs" / "analysis-note" == note_dir.resolve()


def outward_hit(value: str, text: str) -> bool:
    """token_hit, except that a UNIT_REQUIRED literal must be followed by its unit."""
    unit = UNIT_REQUIRED.get(value)
    if unit is None:
        return token_hit(value, text)
    return re.search(r"(?<![\d.])" + re.escape(value) + r"\s*" + re.escape(unit), text) is not None


def resolve_closure(root: Path, seen: set[Path] | None = None) -> list[Path]:
    """Transitive \\input/\\include closure of a driver .tex, in discovery order."""
    if seen is None:
        seen = set()
    out: list[Path] = []
    if root in seen or not root.exists():
        return out
    seen.add(root)
    out.append(root)
    for name in INPUT_RE.findall(root.read_text(encoding="utf-8", errors="replace")):
        child = root.parent / (name if name.endswith(".tex") else name + ".tex")
        out.extend(resolve_closure(child, seen))
    return out


def match_braced(text: str, open_idx: int) -> str | None:
    """Return the balanced-brace body starting at the '{' at open_idx."""
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[open_idx + 1 : i]
    return None


def dead_bodies(path: Path) -> list[str]:
    return dead_spans(path.read_text(encoding="utf-8", errors="replace"))


def macro_table(note_dir: Path) -> dict[str, str]:
    values = note_dir / "values.tex"
    if not values.exists():
        return {}
    return dict(NEWCMD_RE.findall(values.read_text(encoding="utf-8", errors="replace")))


def literals_from(body: str, macros: dict[str, str]) -> tuple[set[str], list[str]]:
    """Decimal literals implied by a \\dead{} body. Returns (literals, unresolved macro names)."""
    expanded = body
    unresolved = []
    for name in re.findall(r"\\([A-Za-z]+)", body):
        if name in macros:
            expanded += " " + macros[name]
    all_nums = set(NUM_RE.findall(expanded))
    nums = {v for v in all_nums if sig_digits(v) >= SIG_MIN}
    thin = sorted(all_nums - nums)
    if thin:
        unresolved.append(
            " ".join(body.split()) + f"  [PDF-uncoverable: {', '.join(thin)} "
            f"-- under {SIG_MIN} significant digits, indistinguishable from an axis tick or a "
            f"version number in a rendered PDF; source check only]")
    if not all_nums:
        # No decimal literal, so the PDF stage cannot search for this one. Usually an
        # integer-only body (`\approx\!70\%`): a bare integer collides with page numbers, bin
        # counts and years in a rendered PDF, so searching for it would produce false failures.
        # Report the body verbatim -- naming the LaTeX commands inside it would describe the
        # wrong thing, and this line's whole job is to make the coverage gap legible.
        unresolved = [" ".join(body.split()) or "<empty>"]
    return nums, unresolved


def _load_tree_state():
    """The repo's one sha+tree-state helper, loaded by file path (never via sys.path)."""
    here = Path(__file__).resolve().parent
    for candidate in (here / "tree_state.py", here.parents[1] / "lib" / "tree_state.py"):
        if candidate.is_file():
            spec = importlib.util.spec_from_file_location("tree_state", candidate)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
    return None


def tree_object(note_dir: Path) -> str:
    """`head=<sha> tree=<state> scope=<note dir>` for the directory the checks read."""
    ts = _load_tree_state()
    if ts is None:
        return "head=unknown tree=unknown scope=? (tree_state.py helper not found)"
    state = ts.describe(note_dir)
    if state["toplevel"]:
        rel = note_dir.resolve().relative_to(Path(state["toplevel"]).resolve()).as_posix()
        state = ts.describe(note_dir, rel or ".")
    return ts.format_state(state)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


FDB_RULE_RE = re.compile(r'^\["([^"]+)"\]\s+\S+\s+"([^"]*)"\s+"([^"]*)"')
FDB_SOURCE_RE = re.compile(r'^\s+"([^"]+)"\s+\S+\s+\d+\s+([0-9a-f]{32})\s+"([^"]*)"')


def pdf_freshness(note_dir: Path, driver: str) -> tuple[str, list[str]]:
    """("fresh" | "stale" | "unknown", detail) for `<driver>.pdf` against its recorded sources.

    Reads the latexmk rule whose destination is `<driver>.pdf` and compares the recorded md5 of
    every PRIMARY source (relative path, not produced by another rule) with the file on disk.
    Bounded claim: this proves the sources match the last latexmk run that wrote the database; it
    cannot prove the PDF beside it came from that same run.
    """
    fdb = note_dir / f"{driver}.fdb_latexmk"
    if not fdb.exists():
        return "unknown", [f"{fdb.name} absent"]
    in_rule, sources = False, []
    for line in fdb.read_text(encoding="utf-8", errors="replace").splitlines():
        rule = FDB_RULE_RE.match(line)
        if rule:
            in_rule = rule.group(3) == f"{driver}.pdf"
            continue
        if not in_rule:
            continue
        if line.strip().startswith("("):
            in_rule = False
            continue
        src = FDB_SOURCE_RE.match(line)
        if src and not src.group(3) and not Path(src.group(1)).is_absolute():
            sources.append((src.group(1), src.group(2)))
    if not sources:
        return "unknown", [f"{fdb.name} records no primary source for {driver}.pdf"]
    changed = []
    for name, md5 in sources:
        path = note_dir / name
        if not path.is_file():
            changed.append(f"{name} (missing)")
        elif hashlib.md5(path.read_bytes()).hexdigest() != md5:
            changed.append(name)
    return ("stale", changed) if changed else ("fresh", [f"{len(sources)} sources match"])


def pdf_text(pdf: Path, tmp: Path) -> str | None:
    """Extract searchable text without allowing an unavailable backend to skip the PDF gate."""
    if not pdf.exists():
        return None
    dest = tmp / (pdf.stem + ".txt")
    pdftotext = shutil.which("pdftotext")
    gs = shutil.which("gs")
    if pdftotext:
        command = [pdftotext, "-q", str(pdf), str(dest)]
    elif gs:
        # NERSC's TeX module has Ghostscript but not Poppler.  txtwrite supplies
        # the non-empty rendered-PDF text this literal-containment gate needs.
        command = [
            gs,
            "-q",
            "-dSAFER",
            "-dBATCH",
            "-dNOPAUSE",
            "-sDEVICE=txtwrite",
            f"-sOutputFile={dest}",
            str(pdf),
        ]
    else:
        return None
    try:
        subprocess.run(command, check=True)
    except (subprocess.CalledProcessError, OSError):
        return None
    if not dest.exists():
        return None
    # AN EMPTY EXTRACTION IS NOT A SEARCH. A PDF extractor can SUCCEED and produce nothing -- an
    # image-only or outlined PDF. Returning "" made `v in txt` false for every struck literal, so
    # an outward build reported "0 of 17 struck literals": literally true, completely uninformative,
    # and indistinguishable in the output from a real clean result. The note side was protected by
    # its positive control; the outward builds, which are the ones this check exists to protect,
    # were not. Found by Session D on 98b926a with a fake pdftotext that succeeded empty for
    # main_paper.pdf only, so the note control still passed and the run still exited 0.
    # LATENT, NOT OCCUPIED: D could not produce it from latexmk with a real PDF, only by simulating
    # an extractor. Same distinction as spaced (emitted by the build at the time) vs comment (not).
    # Returning None routes it into the existing strict-fatal path with no new mechanism.
    text = dest.read_text(encoding="utf-8", errors="replace")
    return text if text.strip() else None


_OLD_DEAD_RE = re.compile(r"\\dead\{")  # the pre-2026-08-12 pattern, kept ONLY as a power control


def self_test() -> int:
    """Power test for DEAD_RE. Every positive case must FAIL against the old pattern.

    A test that passes against both patterns is not a power test -- it would have shipped green
    beside the defect it exists to catch, which is the shape of the gate this repairs.
    """
    # THE BATTERY IS THE FORM SET, NOT ONE VARIANT (Session D). The first version of this suite
    # covered whitespace only: it passed against `\s*` and failed against the old pattern, so it
    # looked like a real power test while `\dead%c\n{` was still live and rendering. Every
    # separator TeX accepts between an undelimited control sequence and its argument belongs here.
    # (label, text, must_match)
    cases = [
        ("unspaced, the form already in the tree", r"$\dead{\petRatio}$", True),
        ("one space -- the BEN-090 evasion", r"$\dead {\petRatio}$", True),
        ("LaTeX \\newlabel serialisation, verbatim from main_note.aux:345",
         r"The PET/GBDT total ratio is $\dead {\petRatio }$", True),
        ("multiple spaces", r"\dead   {0.912}", True),
        ("tab", "\\dead\t{0.912}", True),
        ("newline", "\\dead\n{0.912}", True),
        ("newline + indent", "\\dead\n    {0.912}", True),
        ("comment -- D's demonstrated evasion, renders in main_paper.pdf",
         "\\dead%c\n{9.87654}", True),
        ("comment after a space", "\\dead %c\n{9.87654}", True),
        ("two consecutive comment lines", "\\dead%a\n%b\n{9.87654}", True),
        ("ESCAPED PERCENT must still be FOUND -- a naive comment strip breaks this",
         r"\dead{50\%}", True),
        ("negative control: a longer command name must NOT match", r"\deadline{2026}", False),
        ("negative control: prose mentioning the macro", r"the \\dead marker", False),
        ("negative control: no brace", r"\dead", False),
        ("negative control: the whole use is inside a comment", "% \\dead{0.912}\n", False),
    ]
    failures, powerless = [], []
    for label, text, must_match in cases:
        got = bool(dead_spans(text))
        if got != must_match:
            failures.append(f"{label}: expected match={must_match}, got {got}")
        # A positive case is only a POWER case if the old pattern misses it.
        if must_match and bool(_OLD_DEAD_RE.search(text)):
            powerless.append(label)

    # Matching is not enough: the BODY must survive comment-stripping intact, or the PDF stage
    # searches for the wrong literal and reports a clean paper because it looked for nothing.
    body_cases = [
        (r"\dead{50\%}", r"50\%"),
        ("\\dead%c\n{9.87654}", "9.87654"),
        (r"$\dead {\petRatio }$", r"\petRatio "),
    ]
    for text, want in body_cases:
        got_bodies = dead_spans(text)
        if got_bodies != [want]:
            failures.append(f"body extraction: {text!r} -> {got_bodies!r}, expected [{want!r}]")

    # Both directions: the negative controls must also be negative under the old pattern, or they
    # are not telling us anything about the change.
    if len(powerless) == len([c for c in cases if c[2]]):
        failures.append("NO positive case discriminates: every one also matches the old pattern, "
                        "so this suite would have passed before the fix and proves nothing")
    # And the fix must not have been achieved by matching everything.
    if not any(not c[2] for c in cases):
        failures.append("no negative controls present")

    for label, text, must_match in cases:
        mark = "power" if (must_match and label not in powerless) else "     "
        print(f"  {mark}  {'match ' if must_match else 'reject'}  {label}")
    n_power = len([c for c in cases if c[2]]) - len(powerless)
    print(f"  {n_power} of {len([c for c in cases if c[2]])} positive cases discriminate against "
          f"the pre-2026-08-12 pattern")
    for f in failures:
        print(f"  FAIL {f}")
    print("SELF-TEST :: " + ("PASS" if not failures else "FAIL"))
    return 0 if not failures else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parent))
    ap.add_argument("--tmp", default="/tmp")
    ap.add_argument("--self-test", action="store_true",
                    help="run the DEAD_RE power test and exit; checks no documents")
    ap.add_argument("--source-only", action="store_true",
                    help="DIAGNOSTIC MODE. Downgrade a missing/unreadable/empty PDF stage from FAIL "
                         "to a note. build_all.sh MUST NEVER pass this. Contract, worded to "
                         "match the code rather than wider than it: exit 0 means the source "
                         "stage passed AND the PDF stage RAN over every literal it can cover. "
                         "It does not mean every struck body was PDF-checked -- bodies with no "
                         "decimal literal are uncoverable by construction and are reported as a "
                         "named coverage gap, not silently. This flag is for a human debugging "
                         "without a TeX install, not so CI can look green without PDFs.")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    strict = not args.source_only
    note_dir = Path(args.dir).resolve()
    products: list[str] = []   # identity + freshness of every build product the PDF stage read
    tmp = Path(args.tmp)
    tmp.mkdir(parents=True, exist_ok=True)

    macros = macro_table(note_dir)
    failures: list[str] = []
    notes: list[str] = []

    # BUILDS is hardcoded, so a fourth outward-facing driver added later would be silently
    # unchecked -- BEN-095's corpus shape, where the instrument's scope is narrower than its claim
    # and nothing says so. Assert the dict against the tree rather than deriving it: derivation
    # would make a new driver checked-but-unnamed, and an outward build should not become
    # load-bearing here without someone writing down what audience it is for. (Session D's scope
    # note on 98b926a; complete at the time, which is exactly when to pin it.)
    on_disk = {p.stem for p in sorted(note_dir.glob("*.tex"))
               if "\\documentclass" in p.read_text(encoding="utf-8", errors="replace")}
    if on_disk != set(BUILDS):
        failures.append(
            f"BUILDS is stale: drivers on disk {sorted(on_disk)} != BUILDS {sorted(BUILDS)}. "
            f"Unlisted={sorted(on_disk - set(BUILDS))}, listed-but-absent="
            f"{sorted(set(BUILDS) - on_disk)}. An unlisted driver is an UNCHECKED build; add it to "
            f"BUILDS with its audience label rather than deleting this assert.")

    # ---- source-level: exact, and the hard invariant ---------------------------------------
    struck_by_note: dict[str, set[str]] = {driver: set() for driver in STRUCK_ALLOWED}
    unresolved: list[str] = []
    for driver, label in BUILDS.items():
        closure = resolve_closure(note_dir / f"{driver}.tex")
        if len(closure) <= 1:
            failures.append(f"{driver}: include closure did not resolve ({len(closure)} file) -- "
                            f"the check cannot vouch for this build")
            continue
        users = []
        for path in closure:
            # the definition itself lives in preamble.tex and is not a use
            if path.name == "preamble.tex":
                continue
            bodies = dead_bodies(path)
            if bodies:
                users.append((path.name, bodies))
        n_uses = sum(len(b) for _, b in users)
        if driver in STRUCK_ALLOWED:
            allowed_file = STRUCK_ALLOWED[driver]
            if n_uses == 0:
                failures.append(
                    f"{driver}: ZERO \\dead{{}} uses. Either the retraction marking was removed, or "
                    "this test is now vacuous. A containment test whose positive control is empty "
                    "proves nothing.")
            else:
                notes.append(f"{label}: {n_uses} \\dead{{}} uses across "
                             f"{', '.join(n for n, _ in users)}")
                for name, bodies in users:
                    if name != allowed_file:
                        failures.append(
                            f"{driver}: {len(bodies)} \\dead{{}} use(s) in {name}: "
                            f"{bodies[:3]}{'...' if len(bodies) > 3 else ''} -- inside the note a "
                            f"struck value belongs only in {allowed_file}; state the current "
                            f"value in the body and move the struck one there")
                for _, bodies in users:
                    for body in bodies:
                        nums, unres = literals_from(body, macros)
                        struck_by_note[driver] |= nums
                        unresolved.extend(unres)
        elif n_uses:
            for name, bodies in users:
                failures.append(f"{driver} ({label} build) reaches {n_uses} \\dead{{}} use(s) via "
                                f"{name}: {bodies[:3]}{'...' if len(bodies) > 3 else ''} -- struck "
                                f"retracted values would render in an outward-facing PDF")
        else:
            notes.append(f"{label}: clean, 0 \\dead{{}} in a {len(closure)}-file closure")

    # THE EXEMPTIONS' STALENESS GUARD (review F8). An exemption stays only while its reason does: the context still
    # prints from its declared source, the literal is still struck somewhere, and the build it narrows is outward.
    # A source outside the note tree (a figure's sidecar under docs/orchestration/) exists only in the canonical layout.
    # Missing there, it is STALE; missing elsewhere (the standalone note repository, a copy), it cannot be checked, and
    # the guard reports SKIP with its reason, as the other repository-dependent checks do. The canonical build enforces it.
    all_struck = set().union(*struck_by_note.values())
    canonical = canonical_layout(note_dir)
    for (build, value), (_pattern, sources, texts) in CONTEXT_EXEMPT.items():
        where = f"CONTEXT_EXEMPT[({build!r}, {value!r})]"
        if build not in BUILDS or build in STRUCK_ALLOWED:
            failures.append(f"{where} names {build}, which is not an outward build; the exemption has no object")
        pairs = list(zip(sources, texts)) if isinstance(sources, tuple) else [(sources, texts)]
        for source, printed in pairs:
            src = note_dir / source
            if not src.is_file() and not canonical and not src.resolve().is_relative_to(note_dir):
                notes.append(f"{where} SKIP: its source {source} lies outside the note tree, which is not "
                             f"<repo>/docs/analysis-note here (the standalone note repository or a copy); enforced by "
                             f"the canonical build")
            elif not src.is_file() or printed not in src.read_text(encoding="utf-8", errors="replace"):
                failures.append(f"{where} is STALE: {source} no longer contains {printed!r}, so the context it "
                                "exempts no longer prints from it. Delete the entry rather than keep a blind spot.")
            elif value not in all_struck:
                failures.append(f"{where} is STALE: {value} is no longer struck in any strike-carrying build, so a "
                                "printed one is no coincidence to exempt. Delete the entry.")
            else:
                notes.append(f"{where} holds: {source} prints {printed!r} and {value} is still struck")

    # THE CROSS-FILE GATE CHECK. Scoped to the USAGES, not to one file.
    gated_live, gated_struck = gated_macro_usages(note_dir)
    if gated_live:
        failures.append(
            f"{len(gated_live)} GATED \\nw* usage(s) are NOT inside \\dead{{}}: "
            f"{gated_live}. A gate recorded as complete while a usage survives in another file is "
            f"the 6c defect verbatim -- either strike these or remove the macro from "
            f"GATED_NW_MACROS deliberately.")
    elif not GATED_NW_MACROS:
        # Say INERT, not PASS. "all 0 gated usages are inside \dead{}" is true of any tree and would
        # read as coverage in a log skimmed months later.
        notes.append("GATED_NW_MACROS is EMPTY -- the gated-macro check is inert by declaration, not "
                     "passing on evidence. Nothing is currently gated; see this file's comment for "
                     "who emptied it and why. The detector itself stays covered by "
                     "test_build_all.py::GatedMacroDetectorTest.")
    else:
        notes.append(f"all {len(gated_struck)} gated \\nw* usage(s) are inside \\dead{{}}, across "
                     f"every .tex in the closure -- not just app_negweight.tex")

    if unresolved:
        uncovered = sorted(set(unresolved))
        notes.append(f"PDF stage does NOT cover {len(uncovered)} \\dead{{}} bod(ies) -- no decimal "
                     f"literal, or none with >={SIG_MIN} significant digits, so only the source "
                     f"check guards these: "
                     + "; ".join(uncovered))

    # ---- PDF-level ------------------------------------------------------------------------
    # CONTRACT CHANGED 2026-08-12 on Joseph's decision: "exit 0 must mean both the source and PDF
    # stages ran and passed. Missing PDFs or a supported text extractor must be nonzero in
    # build_all.sh." Previously
    # every skip below was a `note` and the run still returned 0, so on a machine without
    # a text extractor the check was silently HALF a check -- and worst of all it was machine-dependent,
    # passing here and skipping there with no difference in output status. A skip is now a FAILURE
    # unless --source-only is passed explicitly.
    _skip = notes.append if not strict else failures.append

    def _skipped(msg: str) -> None:
        _skip(msg + ("" if not strict else "  [PDF stage did not run; exit 0 would misreport it. "
                                           "Build the PDFs, install pdftotext or Ghostscript, or pass "
                                           "--source-only to accept a source-only check]"))

    def read_pdf(driver: str) -> str | None:
        """pdf_text, plus the identity and freshness of the build product it read."""
        pdf = note_dir / f"{driver}.pdf"
        if not pdf.exists():
            products.append(f"{pdf.name}=absent")
            return None
        state, detail = pdf_freshness(note_dir, driver)
        products.append(f"{pdf.name}@sha256:{sha256_file(pdf)}({state})")
        if state == "stale":
            _skip(f"{pdf.name} is STALE: {len(detail)} source(s) changed since latexmk recorded "
                  f"them ({', '.join(detail[:6])}{' ...' if len(detail) > 6 else ''}) -- its text "
                  f"describes a different note from the sources checked above; rebuild it")
        elif state == "unknown":
            notes.append(f"{pdf.name} freshness UNKNOWN: {'; '.join(detail)}")
        return pdf_text(pdf, tmp)

    # Each note build's positive control runs on its OWN struck literals and its OWN PDF, so a note
    # whose strikes stopped rendering cannot hide behind the other note's. The outward builds are
    # then checked against every literal some note PDF was shown to carry -- and only when every
    # note's control passed, as before the split, because an unproven derivation proves no absence.
    struck_values = set().union(*struck_by_note.values())
    if not struck_values:
        _skipped("no struck literals derived -- PDF stage cannot run")
    else:
        seen: set[str] = set()
        controls_ok = True
        for driver, literals in struck_by_note.items():
            if not literals:
                continue   # a ZERO-use note already failed above; uncoverable bodies are reported
            note_txt = read_pdf(driver)
            if note_txt is None:
                _skipped(f"{driver}.pdf absent, no PDF text extractor available, or the PDF extracted "
                         f"EMPTY -- PDF stage did not run")
                controls_ok = False
                continue
            hit = sorted(v for v in literals if outward_hit(v, note_txt))
            if not hit:
                failures.append(
                    f"none of the {len(literals)} derived struck literals appear in "
                    f"{driver}.pdf -- the derivation is broken, so absence elsewhere means nothing")
                controls_ok = False
            else:
                notes.append(f"{BUILDS[driver]}.pdf carries {len(hit)}/{len(literals)} struck "
                             f"literals (positive control OK)")
                seen.update(hit)
        if controls_ok:
            seen_in_note = sorted(seen)
            for driver, label in BUILDS.items():
                if driver in STRUCK_ALLOWED:
                    continue
                txt = read_pdf(driver)
                if txt is None:
                    _skipped(f"{driver}.pdf absent, unreadable, or extracted EMPTY -- {label} build "
                             f"NOT PDF-checked, and this is an outward-facing build the "
                             f"whole check exists to protect")
                    continue
                for (build, value), macro in CONTEXT_MACRO.items():
                    if build != driver:
                        continue
                    shown = len(re.findall(CONTEXT_EXEMPT[(build, value)][0], txt))
                    uses = sum(len(re.findall(r"(?<!\\newcommand\{)\\" + macro + r"(?![A-Za-z])", strip_comments(f.read_text(
                        encoding="utf-8", errors="replace")))) for f in resolve_closure(note_dir / f"{driver}.tex"))
                    if shown > uses:
                        failures.append(f"{driver}.pdf shows the exempt context of {value} {shown} time(s), but its "
                                        f"closure prints \\{macro} only {uses} time(s): a struck {value} in a "
                                        f"sentence of the same wording is not exempt")
                    else:
                        notes.append(f"CONTEXT_MACRO[({build!r}, {value!r})]: {driver}.pdf shows the context "
                                     f"{shown} time(s), its closure prints \\{macro} {uses} time(s)")
                searched = exempt_text(driver, txt)
                hits = sorted(v for v in seen_in_note if outward_hit(v, searched))
                if hits:
                    failures.append(
                        f"{driver}.pdf contains struck literal(s) {hits} that a note PDF "
                        f"also carries as \\dead{{}} -- verify by eye before treating as a "
                        f"digit coincidence, then narrow this check rather than deleting it")
                else:
                    notes.append(f"{label}.pdf: 0 of {len(seen_in_note)} struck literals")

    for n in notes:
        print(f"  ok   {n}")
    for f in failures:
        print(f"  FAIL {f}")
    # The object the verdict is about, on the verdict's own line (KNOWN_ISSUES row 64).
    print("RESULT :: " + ("PASS" if not failures else "FAIL")
          + f" :: {tree_object(note_dir)} mode={'strict' if strict else 'source-only'}"
          + f" products={','.join(products) if products else 'none-read'}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
