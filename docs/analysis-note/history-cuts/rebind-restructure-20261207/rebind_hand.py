#!/usr/bin/env python3
"""The hand re-bindings of check_sec4_receipts.py for the body restructure (PR #2, DECISION-20261207): the sites
rebind_sec4.py refuses, plus the prose that names a removed file. Usage: rebind_hand.py CHECKER OUT

Each edit is (id, line in CHECKER, old, new, evidence). `old` must occur on that line exactly `n` times (default 1),
every occurrence is replaced, and the edit is refused otherwise: nothing is written unless every edit applies. Line
numbers are CHECKER's (the file at the tooling commit); edits never add or remove a line before another edit's line
is resolved, because all are applied by index to the original line list. rebind_sec4.py then runs on OUT and must
refuse nothing.

Rules used (each edit names its rule):
  H-ANCHOR  the row's anchor is a sentence or label whose new file is given by a count (where.py, pasted in the PR).
  H-ABS     an ABSENT row (the phrase stays out of the whole scope; the home only has to be in the scope and is where
            the self-test re-inserts it). The home is the new file holding the replacement lines of the commit that
            removed the phrase (absent_homes.py: verbatim line, else a 40-character window), else the file holding
            the paragraph the removed phrase sat in (its label or first sentence), else the sibling row's home.
  H-GONE    a per-file GONE tuple (the phrase is found 0 times in ONE file): split into one tuple per new file that
            received lines of the old file (the manifest), so the check covers everything the old file held.
  H-LIST    a file list or count table, recomputed on the new files.
  H-PROSE   a comment, docstring or message naming a removed file. Row labels are left byte-identical.
"""
import sys
from pathlib import Path

D2, S3, C4, X5 = "sec2_datasets.tex", "sec3_strategy.tex", "sec4_closure.tex", "sec5_xsec.tex"
DEST = {"sec2_method.tex": (D2, S3), "sec3_twod.tex": (S3, C4, X5), "sec5_multidim.tex": (D2, S3, C4, X5)}


def q(f: str) -> str:
    return f'"{f}"'


def gone(line: int, old: str, phrase_src: str, ident: str):
    """H-GONE: one tuple per destination of `old`, with the line's own indentation and phrase literal."""
    return (ident, line, f'    ({q(old)}, {phrase_src}),',
            "\n".join(f'    ({q(f)}, {phrase_src}),' for f in DEST[old]),
            f"H-GONE: {old} -> {', '.join(DEST[old])}")


EDITS = [
    # H-LIST
    ("L1", 307, '{"sec2_method.tex": 2, "sec3_twod.tex": 1,', '{"sec3_strategy.tex": 2, "sec5_xsec.tex": 1,',
     "H-LIST: EDGE_STEP_COPY matches per new file: sec2_datasets 0, sec3_strategy 2, sec4_closure 0, sec5_xsec 1 "
     "(appC 1, appD 1 unchanged); at base sec2_method 2, sec3_twod 1"),
    ("L2", 4845, '"values.tex", "sec3_twod.tex", "appB_negweight.tex",', '"values.tex", "sec2_datasets.tex", "sec3_strategy.tex",',
     "H-LIST: load(): the 5 removed body files out, the 4 new ones in"),
    ("L3", 4847, '"records_r03_twod.tex", "sec2_method.tex",', '"records_r03_twod.tex", "sec4_closure.tex",', "H-LIST: load()"),
    ("L4", 4848, '"sec5_multidim.tex", ', '"sec5_xsec.tex", ', "H-LIST: load()"),
    ("L5", 4849, '"sec4_higherdim.tex", "values_landed.tex",', '"values_landed.tex",', "H-LIST: load()"),
    # S6-2D: the two cited labels now sit in two files (grep -l '\label{...}' *.tex)
    ("S1", 3801, "# S6_2D_LABEL_FILE, the 2D section. The moves PR re-binds S6_2D_LABEL_FILE.",
     "# S6_2D_LABEL_FILES, the 2D sections. The moves PR (#2) re-bound it: sec:uq-2d-scope is in sec3_strategy.tex and\n"
     "# sec:results-benchmarks in sec5_xsec.tex.", "H-ANCHOR: grep -l of each \\label"),
    ("S2", 3809, 'S6_2D_LABEL_FILE = "sec3_twod.tex"',
     'S6_2D_LABEL_FILES = {"sec:uq-2d-scope": "sec3_strategy.tex", "sec:results-benchmarks": "sec5_xsec.tex"}',
     "H-ANCHOR: the labels' new files"),
    ("S3", 3819, "sources[S6_2D_LABEL_FILE].count(", "sources[S6_2D_LABEL_FILES[lab]].count(", "H-ANCHOR: per-label file"),
    ("S4", 3823, "labels in {S6_2D_LABEL_FILE} {labs}", "labels in {S6_2D_LABEL_FILES} {labs}", "H-ANCHOR: message"),
    ("S5", 3833, 's6, s3 = "sec6_conclusions.tex", S6_2D_LABEL_FILE',
     's6, lf = "sec6_conclusions.tex", S6_2D_LABEL_FILES', "H-ANCHOR: the plants take each label's own file"),
    ("S6", 3845, '2D section", s3, "\\\\label{sec:uq-2d-scope}"', '2D section", lf["sec:uq-2d-scope"], "\\\\label{sec:uq-2d-scope}"',
     "H-ANCHOR"),
    ("S7", 3847, '2D section", s3, "\\\\label{sec:results-benchmarks}"',
     '2D section", lf["sec:results-benchmarks"], "\\\\label{sec:results-benchmarks}"', "H-ANCHOR"),
    # H-ANCHOR sites the script refused
    ("A1", 2557, q("sec3_twod.tex"), q(C4), "H-ANCHOR: the B3-6 sentence: old sec3_twod 1, new sec4_closure 1"),
    ("A2", 3923, 's["sec2_method.tex"]', f's["{D2}"]', "H-ANCHOR: the raw R9 comment line: sec2_datasets 1, others 0"),
    ("A3", 4294, q("sec5_multidim.tex"), q(X5), "H-ANCHOR: all 17 R11_SENT sentences: sec5_xsec 1 each"),
    ("A4", 5840, q("sec5_multidim.tex"), q(C4),
     "H-ANCHOR: 'defined twice' plant: a body file other than the label's (sec5_xsec), as at base", 2),
    ("A5", 5866, q("sec5_multidim.tex"), q(X5),
     "H-ANCHOR: A1's sentence planted in Sec. 5, a file that is not its own (appA)", 2),
    ("A6", 6181, q("sec3_twod.tex"), q(X5),
     "H-ANCHOR: sec3_twod's copy of 'differ by \\SI{0.005}{GeV/c}' landed in sec5_xsec (1); sec2_method's in sec3_strategy"),
    ("A7", 6911, '("sec4_higherdim.tex", "\\\\times10^{-38}\\\\,\\\\mathrm{cm}^2$ per nucleon", "\\\\times10^{-37}',
     '("sec5_xsec.tex", "3.07\\\\times10^{-38}\\\\,\\\\mathrm{cm}^2$ per nucleon", "3.07\\\\times10^{-37}',
     "H-ANCHOR + anchor lengthened: sec5_xsec now holds 2 copies (sec4_higherdim's and sec5_multidim's); "
     "'3.07' makes it the 3D anchor's, same exponent change"),
    ("A8", 6474, q("sec3_twod.tex"), q(C4), "H-ANCHOR: both T2A mutation strings: sec4_closure 1"),
    ("A9", 6477, q("sec3_twod.tex"), q(C4), "H-ANCHOR: T2A loop"),
    ("A10", 6510, q("sec3_twod.tex"), q(S3), "H-ANCHOR: all 3 C2 mutation strings: sec3_strategy 1"),
    ("A11", 6513, q("sec3_twod.tex"), q(S3), "H-ANCHOR: C2 loop"),
    ("A12", 6729, q("sec3_twod.tex"), q(S3), "H-ANCHOR: both run-period mutation strings: sec3_strategy 1", 2),
    ("A13", 7040, q("sec2_method.tex"), q(D2), "H-ANCHOR: the E_avail definition sentence: sec2_datasets 1", 2),
    # A4_PINS read (root / path); appB_negweight.tex:4-120 moved verbatim to sec3_strategy.tex:100-216 (RS-030), +96
    ("P1", 2807, '("docs/analysis-note/appB_negweight.tex", 116,', '("docs/analysis-note/sec3_strategy.tex", 212,',
     "H-ANCHOR: RS-030 maps appB:116 -> sec3_strategy:212"),
    ("P2", 2826, '("docs/analysis-note/appB_negweight.tex", 83,', '("docs/analysis-note/sec3_strategy.tex", 179,',
     "H-ANCHOR: RS-030 maps appB:83 -> sec3_strategy:179"),
    ("P3", 2827, '("docs/analysis-note/appB_negweight.tex", 86,', '("docs/analysis-note/sec3_strategy.tex", 182,',
     "H-ANCHOR: RS-030 maps appB:86 -> sec3_strategy:182"),
    # H-ABS homes
    ("B1", 1888, q("sec5_multidim.tex"), q(D2), "H-ABS: the regions block (B3-12) is in sec2_datasets ('The sixteen "
     "reporting regions retain', 'The bin-purity cut acts': sec2_datasets 1 each)"),
    ("B2", 1890, q("sec5_multidim.tex"), q(S3), "H-ABS: removed in 0958a0ed, its '+' line verbatim in sec3_strategy"),
    ("B3", 1909, q("sec4_higherdim.tex"), q(X5), "H-ABS: ABSENT_MOVED_FROM: sec4_higherdim's text is all in sec5_xsec"),
    ("B4", 2152, q("sec3_twod.tex"), q(C4), "H-ABS: removed in 3248386e from the sec:coverage-tunes paragraph, now in sec4_closure"),
    ("B5", 2154, q("sec5_multidim.tex"), q(C4), "H-ABS: removed in 3248386e, '+' line window in sec4_closure"),
    ("B6", 2156, q("sec5_multidim.tex"), q(C4), "H-ABS: removed in 3248386e, window in sec4_closure"),
    ("B7", 2158, q("sec5_multidim.tex"), q(C4), "H-ABS: removed in 3248386e, window in sec4_closure"),
    ("B8", 2160, q("sec5_multidim.tex"), q(S3), "H-ABS: removed in 3248386e, window in sec3_strategy"),
    ("B9", 2162, q("sec5_multidim.tex"), q(C4), "H-ABS: removed in 3248386e, window in sec4_closure"),
    ("B10", 2165, q("sec5_multidim.tex"), q(C4), "H-ABS: removed in d2a958d9, window in sec4_closure"),
    ("B11", 2167, q("sec5_multidim.tex"), q(S3), "H-ABS: removed in d2a958d9, window in sec3_strategy"),
    ("B12", 2169, q("sec5_multidim.tex"), q(S3), "H-ABS: removed in 366b07aa, window in sec3_strategy"),
    ("B13", 2593, q("sec3_twod.tex"), q(C4), "H-ABS: removed in 941a8026, '+' line verbatim in sec4_closure"),
    ("B14", 2595, q("sec3_twod.tex"), q(X5), "H-ABS: removed in 941a8026 from the paragraph 'The 205 reported bins "
     "follow the phase space' (sec5_xsec 1)"),
    ("B15", 2596, q("sec3_twod.tex"), q(S3), "H-ABS: removed in 941a8026, '+' line verbatim in sec3_strategy"),
    ("B16", 2598, q("sec3_twod.tex"), q(S3), "H-ABS: removed in 941a8026, '+' line verbatim in sec3_strategy"),
    ("B17", 2600, q("sec3_twod.tex"), q(C4), "H-ABS: removed in 941a8026 from the sec:coverage-tunes paragraph (sec4_closure)"),
    ("B18", 2601, q("sec3_twod.tex"), q(C4), "H-ABS: removed in 941a8026 from the sec:coverage-tunes paragraph (sec4_closure)"),
    ("B19", 2603, q("sec3_twod.tex"), q(C4), "H-ABS: never in the file (a proposed form); sibling B3-7's home"),
    ("B20", 2607, q("sec4_higherdim.tex"), q(X5), "H-ABS: removed in 941a8026, '+' line verbatim in sec5_xsec"),
    ("B21", 2610, q("sec4_higherdim.tex"), q(X5), "H-ABS: never in the file (Sec. 1's form); sibling B3-8's home"),
    ("B22", 3130, q("appB_negweight.tex"), q(S3), "H-ABS: App. B is all in sec3_strategy (RS-029, RS-030)"),
    ("B23", 3131, q("appB_negweight.tex"), q(S3), "H-ABS: App. B -> sec3_strategy"),
    ("B24", 3136, q("appB_negweight.tex"), q(S3), "H-ABS: App. B -> sec3_strategy"),
    ("B25", 3137, q("appB_negweight.tex"), q(S3), "H-ABS: App. B -> sec3_strategy"),
    ("B26", 3138, q("appB_negweight.tex"), q(S3), "H-ABS: App. B -> sec3_strategy"),
    ("B27", 3140, q("appB_negweight.tex"), q(S3), "H-ABS: App. B -> sec3_strategy"),
    ("B28", 3143, q("sec2_method.tex"), q(D2), "H-ABS: removed in 3d4e662d from eq:muon-fiducial (sec2_datasets)"),
    ("B29", 3144, q("sec2_method.tex"), q(D2), "H-ABS: removed in 3d4e662d, '+' line verbatim in sec2_datasets"),
    ("B30", 3257, q("appB_negweight.tex"), q(S3), "H-ABS: App. B -> sec3_strategy"),
    ("B31", 3261, q("appB_negweight.tex"), q(S3), "H-ABS: App. B -> sec3_strategy"),
    # H-GONE splits
    gone(3487, "sec3_twod.tex", '"so the comparison is descriptive"', "G1"),
    gone(3488, "sec2_method.tex", '"descriptive shape comparisons"', "G2"),
    gone(3489, "sec2_method.tex", '"Descriptive comparison with generator predictions"', "G3"),
    gone(3490, "sec5_multidim.tex", '"descriptively, since no 3D covariance is reported"', "G4"),
    gone(3491, "sec5_multidim.tex", '"Descriptive comparisons of the cell integrals"', "G5"),
    gone(3878, "sec2_method.tex",
         '"and the neutrino--electron scattering constraint~\\\\cite{MINERvA:2016iqn,Valencia:2019nue,MINERvA:2021owq}"', "G6"),
    gone(3879, "sec3_twod.tex", '"the rest of the difference"', "G7"),
    gone(3880, "sec3_twod.tex", '"comes from the flux constraint"', "G8"),
    gone(3881, "sec3_twod.tex", '"About a third of the difference"', "G9"),
    # H-PROSE
    ("W1", 5, "values.tex, sec3_twod.tex, appC_supplementary.tex, appB_negweight.tex",
     "values.tex, sec3_strategy.tex, sec5_xsec.tex, appC_supplementary.tex", "H-PROSE"),
    ("W2", 27, "(appB_negweight.tex), where these checks are re-anchored (DECISION-20261127 sec. 6, 2026-11-28).",
     "(appB_negweight.tex), where these checks are re-anchored (DECISION-20261127 sec. 6, 2026-11-28); the restructure\n"
     "(DECISION-20261207, PR #2) moved App. B verbatim into sec3_strategy.tex.", "H-PROSE"),
    ("W3", 32, "the note's Table tab:uq (sec3_twod.tex);", "the note's Table tab:uq (sec3_strategy.tex);",
     "H-PROSE: \\label{tab:uq} is in sec3_strategy"),
    ("W4", 247, "the four edge bins sec3_twod.tex:11 names", "the four edge bins the edge sentence (sec5_xsec.tex) names",
     "H-PROSE: EDGE_SENTENCE is in sec5_xsec"),
    ("W5", 288, '"""sec3_twod.tex:11 prints', '"""The edge sentence (sec5_xsec.tex) prints', "H-PROSE"),
    ("W6", 792, "# The high-p_par open issue in sec3_twod.tex and appC_supplementary.tex",
     "# The high-p_par open issue in sec5_xsec.tex and appC_supplementary.tex", "H-PROSE: its rows' file, by the script"),
    ("W7", 1553, "(sec4_higherdim.tex sec:3d-spectrum and sec:3d-anchor;", "(sec5_xsec.tex sec:3d-spectrum and sec:3d-anchor;",
     "H-PROSE: both labels in sec5_xsec"),
    ("W8", 1856, "# two rows and their self-test plants now read sec2_method.tex.",
     "# two rows and their self-test plants read sec2_method.tex, and since the restructure (PR #2) its new file.",
     "H-PROSE"),
    ("W9", 4393, "data_rounding_probe_over_data_sigma), sec5_multidim.tex",
     "data_rounding_probe_over_data_sigma), sec4_closure.tex", "H-PROSE: its row's file, by the script"),
    ("W10", 4397, "# OOFVC (oofv-convention-20261126, r3 score.json), sec3_twod.tex",
     "# OOFVC (oofv-convention-20261126, r3 score.json), sec5_xsec.tex", "H-PROSE: its row's file, by the script"),
    ("W11", 4403, "(precharge-20261125), sec3_twod.tex and appC_supplementary.tex",
     "(precharge-20261125), sec5_xsec.tex and appC_supplementary.tex", "H-PROSE: its row's file, by the script"),
    ("W12", 4498, "# print in App. B (appB_negweight.tex), where they are re-anchored (DECISION-20261127 sec. 6, the second PR).",
     "# print in App. B (appB_negweight.tex), where they are re-anchored (DECISION-20261127 sec. 6, the second PR); since\n"
     "    # the restructure (PR #2), in sec3_strategy.tex.", "H-PROSE"),
    ("W13", 4636, "times in sec3_twod.tex (expected 1)", "times in sec5_xsec.tex (expected 1)", "H-PROSE: message"),
]


def main() -> int:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    lines = src.read_text().splitlines(keepends=True)
    bad = []
    seen = set()
    for e in EDITS:
        ident, ln, old, new, why = e[:5]
        n = e[5] if len(e) > 5 else 1
        if ln in seen:
            bad.append(f"{ident}: line {ln} edited twice")
        seen.add(ln)
        k = lines[ln - 1].count(old)
        if k != n:
            bad.append(f"{ident}: line {ln} holds {old!r} {k} time(s), expected {n}: {lines[ln - 1].rstrip()[:140]!r}")
            continue
        lines[ln - 1] = lines[ln - 1].replace(old, new)
    if bad:
        print("REBIND-HAND :: REFUSED\n  " + "\n  ".join(bad))
        return 1
    out.write_text("".join(lines))
    print(f"REBIND-HAND :: {len(EDITS)} edits applied -> {out}")
    for e in EDITS:
        print(f"  {e[0]}\t{e[1]}\t{e[4]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
