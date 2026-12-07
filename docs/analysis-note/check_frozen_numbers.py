#!/usr/bin/env python3
r"""The sections a published deposit cites must still resolve. Their numbers may change.

The rc11 deposit and replay READMEs (Zenodo) cite "Sections 3.3 and 5.3.3 of the accompanying note". Until
2026-12-02 this check pinned those two numbers. Joseph's decision of 2026-12-02 (item 7 of
DECISION-20261202-joseph-freeze-posting-ledger-readability.md) is that no section or subsection number is a hard pin,
so a readability move that renumbers must pass. The check now reads LABELS: each cited section's \label, which
must resolve to one section. It prints the number each label carries now, so the next deposit README can cite the
current numbers. Which numbers that README cites is a separate step, not checked here.

The check reads main_note.aux after build_all.sh has built main_note. It fails closed:
  - the aux is missing, or older than any .tex file in main_note.tex's input closure (a stale build);
  - a cited label is missing from the aux, or defined more than once;
  - a cited label carries no number, or its anchor is not a section, subsection or subsubsection (the label has
    drifted onto a figure, a table, an equation or unnumbered text);
  - LABELS is empty, or no cited label is found at all.
A changed number is not a failure. For each label it prints the label, its number and the section title the aux
records (the \newlabel's 4th field), so a reader can see that the label still names the right section.

  python3 check_frozen_numbers.py              # check main_note.aux next to this file; exit 1 on any failure
  python3 check_frozen_numbers.py --self-test  # each failure case on a planted copy must be caught; exit 1 if not

Written by journal-editor, 2026-11-29, on the director's approval (rewrite-helper's request). Changed from number
pins to label checks by journal-editor, 2026-12-02, on the director's request (Joseph's decision of 2026-12-02).
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRIVER = "main_note"

# label -> (the number the rc11 READMEs cite, reason). The number is a record of what was cited, NOT a pin: the
# check prints it beside the current number and never compares them for a failure (Joseph, 2026-12-02, item 7).
LABELS = {
    "sec:coverage-tunes": ("3.3", "cited as Sec. 3.3 in the rc11 deposit and replay READMEs (Zenodo); 2026-11-29"),
    "sec:closure-interval-diagnostics": ("5.3.3", "cited as Sec. 5.3.3 in the rc11 deposit and replay READMEs "
                                                  "(Zenodo); 2026-11-29"),
}

# \newlabel{LABEL}{{NUMBER}{PAGE}{TITLE}{ANCHOR}{}} (hyperref's five fields; the title may hold one brace level)
NEWLABEL_RE = re.compile(r"^\\newlabel\{([^{}]+)\}\{\{([^{}]*)\}\{([^{}]*)\}\{((?:[^{}]|\{[^{}]*\})*)\}\{([^{}]*)\}", re.M)
SECTION_ANCHOR_RE = re.compile(r"^(?:sub){0,2}section\*?\.")   # hyperref's anchor for a (sub)(sub)section
INPUT_RE = re.compile(r"\\(?:input|include)\{([^{}]+)\}")


def input_closure(note_dir: Path, driver: str = DRIVER, missing: list[Path] | None = None) -> list[Path]:
    """main_note.tex and every .tex it inputs, recursively (comments removed first). An input whose file does not
    exist is skipped, and appended to `missing` when a list is passed (a caller that caches the walk re-checks them)."""
    seen, stack, out = set(), [driver], []
    while stack:
        name = stack.pop()
        name = name[:-4] if name.endswith(".tex") else name
        path = note_dir / f"{name}.tex"
        if name in seen:
            continue
        if not path.exists():
            if missing is not None and path not in missing:
                missing.append(path)
            continue
        seen.add(name)
        out.append(path)
        text = "\n".join(re.sub(r"(?<!\\)%.*", "", line) for line in path.read_text(encoding="utf-8").split("\n"))
        stack += INPUT_RE.findall(text)
    return out


def check(note_dir: Path, labels: dict[str, tuple[str, str]] = LABELS, quiet: bool = False) -> list[str]:
    """Return the failures (empty when every cited label resolves); print one line per label unless quiet."""
    fails: list[str] = []
    if not labels:
        return ["LABELS is empty: the check would pass on anything"]
    aux = note_dir / f"{DRIVER}.aux"
    if not aux.exists():
        return [f"{aux.name} is missing: build main_note first (build_all.sh)"]
    sources = input_closure(note_dir)
    if not sources:
        return [f"{DRIVER}.tex is missing, so the aux cannot be dated against its inputs"]
    newest = max(sources, key=lambda p: p.stat().st_mtime)
    if newest.stat().st_mtime > aux.stat().st_mtime:
        fails.append(f"{aux.name} is older than {newest.name}: the build is stale, rebuild before checking")
    entries: dict[str, list[tuple[str, str, str]]] = {}
    for label, number, _page, title, anchor in NEWLABEL_RE.findall(aux.read_text(encoding="utf-8", errors="replace")):
        entries.setdefault(label, []).append((number, title, anchor))
    found = 0
    for label, (cited, reason) in labels.items():
        got = entries.get(label, [])
        if not got:
            fails.append(f"{label}: no \\newlabel in {aux.name} ({reason})")
            continue
        found += 1
        if len(got) > 1:
            fails.append(f"{label}: defined {len(got)} times in {aux.name} {got}")
            continue
        number, title, anchor = got[0]
        bad = []
        if not number.strip():
            bad.append("it carries no number")
        if not SECTION_ANCHOR_RE.match(anchor):
            bad.append(f"its anchor {anchor!r} is not a section, subsection or subsubsection")
        moved = "" if number == cited else f"; renumbered from the cited {cited}, which passes"
        if not quiet:
            print(f"  {'ok  ' if not bad else 'FAIL'} {label} = {number} ({title!r}, {anchor}){moved}: {reason}")
        if bad:
            fails.append(f"{label}: {' and '.join(bad)} ({reason})")
    if found == 0:
        fails.append("no cited label is in the aux: the label table matches nothing")
    return fails


# ---- self-test: each failure case on a planted copy -------------------------------------------------------------

GOOD_AUX = (r"\newlabel{sec:coverage-tunes}{{3.3}{15}{Closure tests}{section*.25}{}}" "\n"
            r"\newlabel{sec:closure-interval-diagnostics}{{5.3.3}{23}{Coverage at held-out tunes}"
            r"{subsubsection.5.3.3}{}}" "\n"
            r"\newlabel{sec:other}{{4.1}{16}{Other}{section.4.1}{}}" "\n")


def _plant(tmp: Path, aux: str | None, stale: bool = False) -> Path:
    (tmp / "main_note.tex").write_text("\\input{sec3}\n")
    (tmp / "sec3.tex").write_text("text\n")
    t = os.stat(tmp / "sec3.tex").st_mtime
    # Explicit, distinct mtimes: on a coarse-timestamp filesystem (ext4 on Linux 6.1) the two files written back to
    # back share one mtime, so which one is "newest" would depend on the filesystem's timestamp resolution.
    os.utime(tmp / "main_note.tex", (t - 120, t - 120))
    if aux is not None:
        (tmp / "main_note.aux").write_text(aux)
        os.utime(tmp / "main_note.aux", (t - 60, t - 60) if stale else (t + 60, t + 60))
    return tmp


CASES = [
    # (name, aux text or None, stale, labels, must fail, substring the failure must name)
    ("good aux passes", GOOD_AUX, False, LABELS, False, ""),
    ("a renumber 3.3 -> 3.4 passes", GOOD_AUX.replace("{{3.3}", "{{3.4}"), False, LABELS, False, ""),
    ("a renumber 5.3.3 -> 5.4.3 passes",
     GOOD_AUX.replace("{{5.3.3}", "{{5.4.3}").replace("subsubsection.5.3.3", "subsubsection.5.4.3"), False, LABELS,
     False, ""),
    ("a move to a subsection in an appendix passes",
     GOOD_AUX.replace("{{5.3.3}{23}", "{{A.4.1}{61}").replace("subsubsection.5.3.3", "subsubsection.A.4.1"), False,
     LABELS, False, ""),
    ("a deleted label is caught", "\n".join(l for l in GOOD_AUX.split("\n") if "coverage-tunes" not in l), False,
     LABELS, True, "sec:coverage-tunes: no \\newlabel"),
    ("a duplicated label is caught", GOOD_AUX + GOOD_AUX.split("\n")[0] + "\n", False, LABELS, True,
     "sec:coverage-tunes: defined 2 times"),
    ("a label with no number is caught", GOOD_AUX.replace("{{3.3}", "{{}"), False, LABELS, True,
     "sec:coverage-tunes: it carries no number"),
    ("a label that drifted onto a figure is caught",
     GOOD_AUX.replace("{{5.3.3}{23}{Coverage at held-out tunes}{subsubsection.5.3.3}",
                      "{{12}{23}{Coverage at held-out tunes}{figure.12}"), False, LABELS, True,
     "its anchor 'figure.12' is not a section"),
    ("a stale aux (older than an input) is caught", GOOD_AUX, True, LABELS, True, "older than sec3.tex"),
    ("a missing aux is caught", None, False, LABELS, True, "is missing"),
    ("an empty label table is caught", GOOD_AUX, False, {}, True, "LABELS is empty"),
    ("a label table that matches nothing is caught", GOOD_AUX, False, {"sec:nowhere": ("1", "test")}, True,
     "matches nothing"),
]


def run_case(case) -> tuple[bool, str]:
    name, aux, stale, labels, must_fail, needle = case
    with tempfile.TemporaryDirectory() as d:
        fails = check(_plant(Path(d), aux, stale), labels, quiet=True)
    ok = (bool(fails) == must_fail) and (not needle or any(needle in f for f in fails))
    return ok, f"{name}: {'caught' if fails else 'passed'} {fails}"


def self_test() -> int:
    bad = 0
    for case in CASES:
        ok, msg = run_case(case)
        print(f"  {'ok  ' if ok else 'FAIL'} {msg}")
        bad += not ok
    print(f"FROZEN-NUMBERS SELF-TEST :: {'PASS' if not bad else 'FAIL'} ({len(CASES) - bad} of {len(CASES)} cases)")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    if argv[1:] == ["--self-test"]:
        return self_test()
    if argv[1:]:
        print(__doc__)
        return 2
    fails = check(HERE)
    for f in fails:
        print(f"  FAIL {f}")
    print(f"FROZEN-NUMBERS :: {'PASS' if not fails else 'FAIL'} ({len(LABELS)} cited labels resolve to sections; "
          f"numbers are not pinned)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
