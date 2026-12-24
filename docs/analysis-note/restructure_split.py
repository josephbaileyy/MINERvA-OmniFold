#!/usr/bin/env python3
"""The body restructure into Ben's outline (PR #2, 2026-12-07; DECISION-20261207): a PURE MOVE.

Verbatim line slices of five body files at BASE (sec2_method, sec3_twod, sec4_higherdim, sec5_multidim,
appB_negweight; read with `git show BASE:./<file>`, never from the working tree) go into four new files, sec2_datasets,
sec3_strategy, sec4_closure and sec5_xsec. Only these lines are new: the J1 heading lines, `%` source comments and
blank separators. Sectioning commands are demoted where a slice moves one level down, and nothing else in a moved line
changes. Every \\label is kept. App. B folds into Sec. 3; part5_validation's text moves into the four files.

The script also rewires part2-part4, removes the \\input lines of part5_validation and appB_negweight from
main_note.tex, and writes history-cuts/move-manifest-restructure-20261207.tsv. Its rows are verified by
check_move_manifest.py (BODY-MOVES, build_all.sh step 8c) against BASE and the new files' landing blobs, given as
`# landing` lines (`git hash-object` of the bytes written here). It deletes nothing: the six removed files are
`git rm`'d by hand with literal paths. Fails closed: every slice boundary and every dropped line is asserted first.

Defaults built in (DECISION-20261207, J1-J3; each is a small edit if Joseph or Ben words it otherwise):
  J1 the new heading words of Ben's outline (NEW_HEADINGS in check_move_manifest.py);
  J2 "Particle-level simulations" has no text yet, so it prints no heading: a source comment marks its place;
  J3 "Estimators and cross-section extraction" is folded under 3.1 OmniFold overview (demoted one level).

usage: restructure_split.py BASE NOTE_DIR     (NOTE_DIR = docs/analysis-note of the checkout)

HISTORICAL (2026-12-09): the part*.tex wrappers this script rewires were removed in #1887, so it refuses to run and
exits 1 before reading or writing anything. It is kept as the record of how move-manifest-restructure-20261207.tsv
was made; check_move_manifest.py verifies that manifest without running this script.
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

sys.exit("RESTRUCTURE-SPLIT :: REFUSED (historical script: the part*.tex wrappers were removed in #1887; it is kept "
         "only as the record of move-manifest-restructure-20261207.tsv, which check_move_manifest.py verifies)")
BASE, D = sys.argv[1], Path(sys.argv[2]).resolve()
assert re.fullmatch(r"[0-9a-f]{40}", BASE), "BASE must be a full 40-hex commit sha"
NAMES = ("sec2_method", "sec3_twod", "sec4_higherdim", "sec5_multidim", "appB_negweight")


def show(name: str) -> list[str]:
    r = subprocess.run(["git", "-C", str(D), "show", f"{BASE}:./{name}.tex"], capture_output=True, check=True)
    t = r.stdout.decode("utf-8")
    assert t.endswith("\n"), f"{name}.tex at base does not end with a newline"
    return t[:-1].split("\n")


SRC = {n: show(n) for n in NAMES}
assert {n: len(v) for n, v in SRC.items()} == {"sec2_method": 181, "sec3_twod": 129, "sec4_higherdim": 65,
                                              "sec5_multidim": 202, "appB_negweight": 120}, \
    {n: len(v) for n, v in SRC.items()}
ORDER = ["section", "subsection", "subsubsection", "paragraph"]
SECT = re.compile(r"^(\s*)\\(section|subsection|subsubsection)(\*?)\{")


def ln(f, i):
    return SRC[f][i - 1]


def expect(f, i, prefix):
    assert ln(f, i).startswith(prefix), f"{f}:{i} is {ln(f, i)[:80]!r}, expected {prefix!r}"


# Each output line is (text, origin): origin ("src", file, line, k) for a moved line demoted k levels, or ("new",).
USED = {n: [] for n in SRC}


def sl(f, a, b, k=0):
    """Lines a..b of f at BASE, 1-based inclusive, demoted k levels (sectioning command name only)."""
    assert 1 <= a <= b <= len(SRC[f]), (f, a, b, len(SRC[f]))
    out = []
    for i in range(a, b + 1):
        x = SRC[f][i - 1]
        if k:
            m = SECT.match(x)
            if m:
                x = x[:m.start(2)] + ORDER[ORDER.index(m.group(2)) + k] + x[m.end(2):]
        USED[f].append(i)
        out.append((x, ("src", f, i, k)))
    return out


def new(*lines):
    return [(x, ("new",)) for x in lines]


# Boundary checks (the same anchors as the fast draft, which was written at 60609f70; these files are unchanged since)
for f, i, p in [("sec2_method", 1, "\\section{Data and unfolding methodology}"),
                ("sec2_method", 2, "\\label{sec:part-method}"),
                ("sec2_method", 6, "\\subsection{MINERvA data, simulation, and event selection}"),
                ("sec2_method", 39, "\\subsection{Observable definitions}"),
                ("sec2_method", 96, "\\subsection{OmniFold implementation and background subtraction}"),
                ("sec2_method", 103, "Truth signal events without"),
                ("sec2_method", 105, "For the principal results, we give each data event unit weight"),
                ("sec2_method", 107, "Before the first OmniFold classifier is trained"),
                ("sec2_method", 109, "\\subsection{Estimators and cross-section extraction}"),
                ("sec3_twod", 1, "\\section{Two-dimensional benchmark against MINERvA}"),
                ("sec3_twod", 2, "\\label{sec:part-2d}"), ("sec3_twod", 3, "\\label{sec:results}"),
                ("sec3_twod", 5, "\\subsection{Unfolded cross section and comparison"),
                ("sec3_twod", 41, "\\subsection{Uncertainty and covariance}"),
                ("sec3_twod", 109, "\\subsection{Closure and interval coverage}"),
                ("sec4_higherdim", 1, "\\section{Hadronic observables}"),
                ("sec5_multidim", 1, "\\section{Five-observable cross section}"),
                ("sec5_multidim", 2, "\\label{sec:part-illustrative-multidimensional}"),
                ("sec5_multidim", 4, "\\subsection{Reporting regions}"),
                ("sec5_multidim", 46, "\\subsection{Sixteen-cell cross section}"),
                ("sec5_multidim", 84, "\\subsection{Uncertainty budget}"),
                ("sec5_multidim", 105, "\\subsection{Projection consistency}"),
                ("sec5_multidim", 117, "\\subsection{Validation}"),
                ("sec5_multidim", 121, "\\subsubsection{Truth recovery and prior dependence}"),
                ("sec5_multidim", 176, "\\subsection{Comparison with generator predictions}"),
                ("appB_negweight", 1, "\\section{Negative-weight background subtraction}"),
                ("appB_negweight", 4, "")]:
    expect(f, i, p)
for f, i in [("sec2_method", 5), ("sec2_method", 38), ("sec2_method", 95), ("sec2_method", 104),
             ("sec2_method", 108), ("sec3_twod", 4), ("sec3_twod", 40), ("sec3_twod", 108),
             ("sec5_multidim", 3), ("sec5_multidim", 45), ("sec5_multidim", 83), ("sec5_multidim", 104),
             ("sec5_multidim", 116), ("sec5_multidim", 175)]:
    assert ln(f, i).strip() == "", f"{f}:{i} is not blank: {ln(f, i)[:60]!r}"

PROV = f"% Body restructure into Ben's outline (DECISION-20261207): lines moved verbatim from {BASE[:12]};"
PROV2 = "% history-cuts/move-manifest-restructure-20261207.tsv lists every line's source (BODY-MOVES checks it)."

sec2 = [*new(PROV, PROV2, "\\section{Datasets}"), *sl("sec2_method", 2, 5),
        *new("% J2 (DECISION-20261207 default): the subsection 'Particle-level simulations' of Ben's outline goes",
             "% here; it prints no heading until its text exists (brief model descriptions and settings).",
             "% sec2_method:6-38 (heading renamed from 'MINERvA data, simulation, and event selection')",
             "\\subsection{MINERvA data and detector-level simulations}"), *sl("sec2_method", 7, 38),
        *new("% sec2_method:39-95"), *sl("sec2_method", 39, 95),
        *new("% sec5_multidim:4-45 (the 5D reporting regions, demoted)"), *sl("sec5_multidim", 4, 45, 1)]

sec3 = [*new(PROV, PROV2, "\\section{Measurement strategy}", "",
             "% sec2_method:96-104 (heading renamed from 'OmniFold implementation and background subtraction')",
             "\\subsection{OmniFold overview}"), *sl("sec2_method", 97, 104),
        *new("% sec2_method:109-182 (J3, DECISION-20261207 default: folded under OmniFold overview, demoted)"),
        *sl("sec2_method", 109, 181, 1),
        *new("", "\\subsection{Background subtraction}", "", "% sec2_method:105-108"), *sl("sec2_method", 105, 108),
        *new("% appB_negweight:2-120 (App. B folded in, demoted)"), *sl("appB_negweight", 2, 3),
        *sl("appB_negweight", 4, 120, 1),
        *new("", "\\subsection{Uncertainty quantification}", "",
             "% sec3_twod:41-108 (heading renamed from 'Uncertainty and covariance', demoted)",
             "\\subsubsection{Muon cross section}"), *sl("sec3_twod", 42, 108),
        *new("% sec5_multidim:84-104 (heading renamed from 'Uncertainty budget', demoted)",
             "\\subsubsection{Five-observable cross section}"), *sl("sec5_multidim", 85, 104)]

sec4 = [*new(PROV, PROV2, "\\section{Closure tests}", "",
             "% sec3_twod:109-129 (heading renamed from 'Closure and interval coverage')",
             "\\subsection{Muon cross section}"), *sl("sec3_twod", 110, 129),
        *new("% sec5_multidim:117-175 (heading renamed from 'Validation')",
             "\\subsection{Hadronic observables and the five-observable cross section}"), *sl("sec5_multidim", 118, 175)]

sec5 = [*new(PROV, PROV2, "\\section{Cross-section measurement}", "",
             "% sec3_twod:5-40 (heading renamed from 'Unfolded cross section and comparison with the 2021 MINERvA",
             "% measurement'), with sec3_twod:2-3's section labels",
             "\\subsection{Comparison with the published muon cross section}"), *sl("sec3_twod", 2, 3),
        *sl("sec3_twod", 6, 40),
        *new("% sec4_higherdim:1-65 (the section heading becomes this subsection, its subsections demoted)",
             "\\subsection{Hadronic observables}"), *sl("sec4_higherdim", 2, 65, 1),
        *new("% sec5_multidim:46-83, 105-116, 176-202 (demoted), with sec5_multidim:2's section label",
             "\\subsection{Five-observable cross section}"), *sl("sec5_multidim", 2, 3),
        *sl("sec5_multidim", 46, 83, 1), *sl("sec5_multidim", 105, 116, 1), *sl("sec5_multidim", 176, 202, 1)]

# Every source line placed exactly once, except the dropped headings and blank separators listed here
for f, xs in USED.items():
    assert len(xs) == len(set(xs)), f"{f}: a line is copied twice"
dropped = {f: sorted(set(range(1, len(SRC[f]) + 1)) - set(xs)) for f, xs in USED.items()}
assert dropped == {"sec2_method": [1, 6, 96], "sec3_twod": [1, 4, 5, 41, 109], "sec4_higherdim": [1],
                   "sec5_multidim": [1, 84, 117], "appB_negweight": [1]}, dropped

OUT = {"sec2_datasets.tex": sec2, "sec3_strategy.tex": sec3, "sec4_closure.tex": sec4, "sec5_xsec.tex": sec5}
for name in OUT:
    assert not (D / name).exists(), f"{name} exists already: the split runs once, on the base tree"


def sha(lines):
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def blob(data: bytes) -> str:
    return subprocess.run(["git", "-C", str(D), "hash-object", "--stdin"], input=data, capture_output=True,
                          check=True).stdout.decode().strip()


rows, landing, n = [], {}, 0


def rid():
    global n
    n += 1
    return f"RS-{n:03d}"


for name, body in OUT.items():
    data = ("\n".join(x for x, _ in body) + "\n").encode("utf-8")
    (D / name).write_bytes(data)
    landing[name] = blob(data)
    i = 0
    while i < len(body):
        x, o = body[i]
        if o[0] == "new":
            rows.append([rid(), "-", f"{name}:{i + 1}-{i + 1}", "new line", sha([x]), x[:160]])
            i += 1
            continue
        _, f, a, k = o
        j = i
        while j + 1 < len(body) and body[j + 1][1][0] == "src" and body[j + 1][1][1] == f and \
                body[j + 1][1][2] == body[j][1][2] + 1 and body[j + 1][1][3] == k:
            j += 1
        b = body[j][1][2]
        piece = SRC[f][a - 1:b]
        first = next((y for y in piece if y.strip()), piece[0])
        rows.append([rid(), f"{f}.tex:{a}-{b} @{BASE}", f"{name}:{i + 1}-{j + 1}",
                     "verbatim move" + (f", demoted {k}" if k else ""), sha(piece), first[:160].replace("\t", " ")])
        i = j + 1
for f, xs in dropped.items():
    for i in xs:
        line = SRC[f][i - 1]
        mode = "dropped heading" if SECT.match(line) else "dropped blank"
        assert mode == "dropped heading" or line.strip() == "", (f, i, line)
        rows.append([rid(), f"{f}.tex:{i}-{i} @{BASE}", "-", mode, sha([line]), line[:160]])

hdr = ["# The body restructure into Ben's outline (PR #2, DECISION-20261207), made by restructure_split.py at base",
       f"# {BASE}. Verified by check_move_manifest.py (BODY-MOVES). Landing blobs (git hash-object of each new file as",
       "# written by the split, i.e. its blob at the pure-move commit):"]
hdr += [f"# landing {name} {oid}" for name, oid in landing.items()]
(D / "history-cuts" / "move-manifest-restructure-20261207.tsv").write_text(
    "\n".join(hdr + ["\t".join(["id", "from", "to", "mode", "sha256_utf8_no_newline", "sentence"])]
              + ["\t".join(r) for r in rows]) + "\n", encoding="utf-8")

parts = {"part2_method": ["sec2_datasets", "sec3_strategy"], "part3_reproduction": ["sec4_closure"],
         "part4_fivedim": ["sec5_xsec"]}
for p, inputs in parts.items():
    t = (D / f"{p}.tex").read_text(encoding="utf-8").split("\n")
    assert len(t) == 3 and t[1].startswith("\\input{") and t[2] == "", (p, t)
    (D / f"{p}.tex").write_text("\n".join([t[0]] + [f"\\input{{{x}}}" for x in inputs]) + "\n", encoding="utf-8")

mn = (D / "main_note.tex").read_text(encoding="utf-8")
for old in ("\\input{part5_validation}\n", "\\input{appB_negweight}\n"):
    assert mn.count(old) == 1, old
    mn = mn.replace(old, "")
(D / "main_note.tex").write_text(mn, encoding="utf-8")
print(f"RESTRUCTURE-SPLIT :: OK ({len(rows)} manifest rows; landing " +
      ", ".join(f"{k} {v[:8]}" for k, v in landing.items()) + ")")
