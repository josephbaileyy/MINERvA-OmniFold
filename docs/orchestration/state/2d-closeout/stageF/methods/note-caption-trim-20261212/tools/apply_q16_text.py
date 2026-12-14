#!/usr/bin/env python3
"""Q16's note-text edits (note-exec, 2026-12-12; Joseph's approval of 2026-12-12T00:00Z via director-note): four whole
captions replaced verbatim from drafts.tex, two last sentences replaced, and one Sec. 3 sentence deleted. Each anchor
must occur exactly once; nothing is written unless every edit applies.
usage: python3 -I apply_q16_text.py <worktree> <drafts.tex>"""
import hashlib
import re
import sys
from pathlib import Path

W, DRAFTS = Path(sys.argv[1]), Path(sys.argv[2])
assert hashlib.sha256(DRAFTS.read_bytes()).hexdigest() == "111ba212af205545da69521e65d65d90c45cbd565ad607b91d7e8d8b83bb43f8"
N = W / "docs/analysis-note"
d = DRAFTS.read_text()


def braced(t, i):
    """t[i] is the char after an opening brace; return the index just past its matching close brace."""
    depth, j = 1, i
    while depth:
        c = t[j]
        if t[j - 1] != "\\":
            depth += (c == "{") - (c == "}")
        j += 1
    return j


drafts = {}
for m in re.finditer(r"^% (fig:[a-z0-9-]+) \(.*\n(\\caption\{)", d, re.M):
    k = m.end()
    drafts[m.group(1)] = d[m.start(2):braced(d, k)]
WHOLE = ("fig:sixteen-cell-generator-residuals", "fig:muon-projections", "fig:runperiod-steps", "fig:modedecomp")
assert set(WHOLE) <= set(drafts), sorted(drafts)

texts = {f: (N / f).read_text() for f in ("sec5_xsec.tex", "sec3_strategy.tex")}
for lab in WHOLE:
    pat = r"\\(?:label|paneltag\{[ab]\})\{" + re.escape(lab) + r"\}"
    where = [(f, m.start()) for f, t in texts.items() for m in re.finditer(pat, t)]
    assert len(where) == 1, (lab, where)
    f, h = where[0]
    t = texts[f]
    b0 = t.rindex("\\begin{figure", 0, h)
    caps = [m.start() for m in re.finditer(r"\\caption\{", t[b0:h])]
    assert len(caps) == 1, (lab, caps)
    c0 = b0 + caps[0]
    c1 = braced(t, c0 + len("\\caption{"))
    texts[f] = t[:c0] + drafts[lab] + t[c1:]
s5 = texts["sec5_xsec.tex"]

LAST = (("These central values come from an exploratory projection with no reported uncertainty, so they show where the "
         "excess lies but cannot test a model.}",
         "These central values come from an exploratory projection with no reported uncertainty.}"),
        ("These are not statistical pulls: a test against the combined uncertainty would need the covariance between the "
         "two results, which is not public.}",
         "These are not statistical pulls (Sec.~\\ref{sec:results-compare}).}"))
for a, b in LAST:
    assert s5.count(a) == 1, a[:70]
    assert b[:-1] in d, b
    s5 = s5.replace(a, b)

s3 = texts["sec3_strategy.tex"]
a = "The 3D and 4D results are reported as central values only. The \\resSixteen{} gives"
assert s3.count(a) == 1
s3 = s3.replace(a, "The \\resSixteen{} gives")

(N / "sec5_xsec.tex").write_text(s5)
(N / "sec3_strategy.tex").write_text(s3)
print("wrote sec5_xsec.tex, sec3_strategy.tex")
