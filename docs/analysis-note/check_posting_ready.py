#!/usr/bin/env python3
r"""Is the posted note ready for arXiv? Run before posting, on a tree that build_all.sh has just built.

It is not part of every build_all.sh run: a draft is allowed to fail it. It reads main_note.pdf (the printed text),
main_note.log and main_note.aux next to this file, plus check_sec4_receipts.py and build_all.sh. Each condition
prints PASS or FAIL, and any FAIL exits 1:
  1. no reviewer marker in the printed note: "Left off here", or any "--bpn" marker;
  2. no BEN-DRAFT waiver still active, either in check_sec4_receipts.py (a non-empty BEN_DRAFT_ROWS) or in
     build_all.sh (the bendraft citation waiver);
  3. no "draft for co-author" on the title page;
  4. no "[funding statement pending]" in the printed note;
  5. no undefined citation or reference in main_note.log;
  6. FROZEN-NUMBERS passes: each section the rc11 READMEs cite still resolves by its label in main_note.aux
     (check_frozen_numbers.py). Its number may change (Joseph, 2026-12-02);
  7. no "[date pending]" on the title page (the director, 2026-12-26).
Before reading the PDF and the log, it checks that main_note.pdf is newer than every .tex in main_note.tex's input
closure. A stale build fails closed.

  python3 check_posting_ready.py              # exit 1 on any FAIL
  python3 check_posting_ready.py --self-test  # plant each condition in a copy, which must fail; exit 1 if one is missed

Written by journal-editor, 2026-11-30, on the director's request (the mechanical pre-posting list).
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_frozen_numbers  # noqa: E402

MARKER_RE = re.compile(r"Left off here|(?:--|\u2013|\u2014)\s?bpn", re.I)   # LaTeX prints "--" as an en dash
UNRESOLVED_RE = re.compile(r"There were undefined (references|citations)|Reference .* undefined|Citation .* undefined")
BEN_ROWS_RE = re.compile(r"^BEN_DRAFT_ROWS\s*=\s*\(([^)]*)\)", re.M)


def pdf_text(pdf: Path) -> str:
    out = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"pdftotext failed on {pdf}: {out.stderr.strip()}")
    return out.stdout


def checks(d: Path) -> list[tuple[str, bool, str]]:
    rows: list[tuple[str, bool, str]] = []
    pdf, log = d / "main_note.pdf", d / "main_note.log"
    if not pdf.exists() or not log.exists():
        return [("built note present", False, "main_note.pdf or main_note.log is missing: run build_all.sh first")]
    srcs = check_frozen_numbers.input_closure(d)
    newer = [p.name for p in srcs if p.stat().st_mtime > pdf.stat().st_mtime]
    rows.append(("build is current", not newer, f"sources newer than main_note.pdf: {newer}" if newer else "main_note.pdf postdates every input"))
    text = pdf_text(pdf)
    hits = sorted({m.group(0) for m in MARKER_RE.finditer(text)})
    rows.append(("1. no reviewer marker in the printed note", not hits, f"found {hits}" if hits else "none"))
    c4 = (d / "check_sec4_receipts.py").read_text()
    m = BEN_ROWS_RE.search(c4)
    c4_active = bool(m and m.group(1).strip())
    ba_active = "bendraft_cite_re" in (d / "build_all.sh").read_text()
    rows.append(("2. no BEN-DRAFT waiver active", not (c4_active or ba_active),
                 f"check_sec4 BEN_DRAFT_ROWS={'(' + m.group(1) + ')' if m else 'absent'}; build_all.sh citation waiver "
                 f"{'present' if ba_active else 'absent'}"))
    title = text[:3000]
    rows.append(("3. no 'draft for co-author' on the title page", "draft for co-author" not in title.lower(),
                 "found" if "draft for co-author" in title.lower() else "none"))
    rows.append(("4. no '[funding statement pending]'", "funding statement pending" not in text.lower(),
                 "found" if "funding statement pending" in text.lower() else "none"))
    bad = [l.strip() for l in log.read_text(errors="replace").split("\n") if UNRESOLVED_RE.search(l)]
    rows.append(("5. no undefined citation or reference", not bad, f"{len(bad)} line(s), first: {bad[0][:100]!r}" if bad else "none"))
    fails = check_frozen_numbers.check(d, quiet=True)
    rows.append(("6. FROZEN-NUMBERS passes", not fails, "; ".join(fails) if fails else "the cited labels resolve to sections"))
    rows.append(("7. no '[date pending]'", "[date pending]" not in text.lower(), "found" if "[date pending]" in text.lower() else "none"))
    return rows


def report(rows) -> bool:
    for name, ok, info in rows:
        print(f"  {'PASS' if ok else 'FAIL'} {name}: {info}")
    ok = all(r[1] for r in rows)
    print(f"POSTING-READY :: {'PASS' if ok else 'FAIL'} ({sum(r[1] for r in rows)}/{len(rows)})")
    return ok


# ---- self-test: a clean synthetic tree passes; each planted condition fails its own row --------------------------
# The tree loads hyperref, as main_note does, so its \newlabel lines carry the section anchor FROZEN-NUMBERS reads.
CLEAN_TEX = r"""\documentclass{article}\usepackage{hyperref}\begin{document}\title{A note}\author{X}\maketitle
\section{Intro}Text cites a paper~\cite{a}.\label{sec:coverage-tunes}
\section{Other}\label{sec:closure-interval-diagnostics}
\begin{thebibliography}{1}\bibitem{a} A.\end{thebibliography}\end{document}
"""


def _tree(tmp: Path) -> Path:
    (tmp / "main_note.tex").write_text(CLEAN_TEX)
    (tmp / "check_sec4_receipts.py").write_text("BEN_DRAFT_ROWS = ()\n")
    (tmp / "build_all.sh").write_text("#!/bin/bash\n")
    return tmp


def _build(tmp: Path) -> None:
    # the synthetic sections print as 1 and 2, not the cited 3.3 and 5.3.3: numbers are not pinned (2026-12-02)
    for _ in range(2):
        subprocess.run(["pdflatex", "-interaction=nonstopmode", "main_note.tex"], cwd=tmp, capture_output=True)


def self_test() -> int:
    if not shutil.which("pdflatex") or not shutil.which("pdftotext"):
        print("POSTING-READY SELF-TEST :: FAIL (pdflatex and pdftotext are needed)")
        return 1
    plants = [
        ("clean tree passes", None, None),
        ("1. reviewer marker", "main_note.tex", lambda t: t.replace("Text cites", r"\textbf{Left off here --bpn} Text cites")),
        ("2. BEN-DRAFT rows in check_sec4", "check_sec4_receipts.py", lambda t: "BEN_DRAFT_ROWS = (8, 9, 16)\n"),
        ("2. BEN-DRAFT waiver in build_all.sh", "build_all.sh", lambda t: t + "bendraft_cite_re=x\n"),
        ("3. draft for co-author", "main_note.tex", lambda t: t.replace(r"\title{A note}", r"\title{A note\\ Version 1.1 (draft for co-author)}")),
        ("4. funding statement pending", "main_note.tex", lambda t: t.replace("Text cites", "[funding statement pending] Text cites")),
        ("5. undefined citation", "main_note.tex", lambda t: t.replace(r"~\cite{a}", r"~\cite{a,missing}")),
        ("6. cited label gone", "main_note.tex", lambda t: t.replace(r"\label{sec:coverage-tunes}", "")),
        ("7. date pending", "main_note.tex", lambda t: t.replace("Text cites", "[date pending] Text cites")),
    ]
    bad = 0
    for name, f, edit in plants:
        with tempfile.TemporaryDirectory() as d:
            tmp = _tree(Path(d))
            if f:
                (tmp / f).write_text(edit((tmp / f).read_text()))
            _build(tmp)
            rows = checks(tmp)
        failed = [r[0] for r in rows if not r[1]]
        if f is None:
            ok = not failed
        else:
            ok = any(r.startswith(name[:2]) for r in failed) and all(r.startswith(name[:2]) for r in failed)
        print(f"  {'ok  ' if ok else 'MISS'} {name}: failing rows {failed}")
        bad += not ok
    print(f"POSTING-READY SELF-TEST :: {'PASS' if not bad else 'FAIL'} ({len(plants) - bad} of {len(plants)})")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    if argv[1:] == ["--self-test"]:
        return self_test()
    if argv[1:]:
        print(__doc__)
        return 2
    return 0 if report(checks(HERE)) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
