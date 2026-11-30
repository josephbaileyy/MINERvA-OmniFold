#!/usr/bin/env python3
r"""Section numbers that a published deposit cites: fail the build if the note renumbers them.

The rc11 deposit and replay READMEs (Zenodo, frozen) cite "Sections 3.3 and 5.3.3 of the accompanying note". Once
those READMEs are published they cannot change, so the note must keep printing these numbers for these sections.
PINS below holds each cited label, the number it must carry and the reason. After the arXiv posting, a change to PINS
needs a decision record (director, 2026-11-29).

The check reads main_note.aux after build_all.sh has built main_note. It fails closed:
  - the aux is missing, or older than any .tex file in main_note.tex's input closure (a stale build);
  - a pinned label is missing from the aux, or defined more than once;
  - a pinned label carries a different number;
  - PINS is empty, or no pinned label is found at all.
For each pin it prints the label, its number and the section title the aux records (the \newlabel's 4th field), so a
reader can see that the number names the right section.

  python3 check_frozen_numbers.py              # check main_note.aux next to this file; exit 1 on any failure
  python3 check_frozen_numbers.py --self-test  # each failure case on a planted copy must be caught; exit 1 if not

Written by journal-editor, 2026-11-29, on the director's approval (rewrite-helper's request).
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRIVER = "main_note"

# label -> (number it must carry, reason). Data, not code: edit here, with a decision record after the arXiv posting.
PINS = {
    "sec:coverage-tunes": ("3.3", "cited verbatim in the rc11 deposit and replay READMEs (Zenodo, frozen); 2026-11-29"),
    "sec:closure-interval-diagnostics": ("5.3.3", "cited verbatim in the rc11 deposit and replay READMEs (Zenodo, "
                                                  "frozen); 2026-11-29"),
}

# \newlabel{LABEL}{{NUMBER}{PAGE}{TITLE}{ANCHOR}{}} (hyperref's five fields; the title may hold one brace level)
NEWLABEL_RE = re.compile(r"^\\newlabel\{([^{}]+)\}\{\{([^{}]*)\}\{([^{}]*)\}\{((?:[^{}]|\{[^{}]*\})*)\}", re.M)
INPUT_RE = re.compile(r"\\(?:input|include)\{([^{}]+)\}")


def input_closure(note_dir: Path, driver: str = DRIVER) -> list[Path]:
    """main_note.tex and every .tex it inputs, recursively (comments removed first)."""
    seen, stack, out = set(), [driver], []
    while stack:
        name = stack.pop()
        name = name[:-4] if name.endswith(".tex") else name
        path = note_dir / f"{name}.tex"
        if name in seen or not path.exists():
            continue
        seen.add(name)
        out.append(path)
        text = "\n".join(re.sub(r"(?<!\\)%.*", "", line) for line in path.read_text(encoding="utf-8").split("\n"))
        stack += INPUT_RE.findall(text)
    return out


def check(note_dir: Path, pins: dict[str, tuple[str, str]] = PINS, quiet: bool = False) -> list[str]:
    """Return the failures (empty when every pin holds); print one line per pin unless quiet (the self-test)."""
    fails: list[str] = []
    if not pins:
        return ["PINS is empty: the check would pass on anything"]
    aux = note_dir / f"{DRIVER}.aux"
    if not aux.exists():
        return [f"{aux.name} is missing: build main_note first (build_all.sh)"]
    sources = input_closure(note_dir)
    if not sources:
        return [f"{DRIVER}.tex is missing, so the aux cannot be dated against its inputs"]
    newest = max(sources, key=lambda p: p.stat().st_mtime)
    if newest.stat().st_mtime > aux.stat().st_mtime:
        fails.append(f"{aux.name} is older than {newest.name}: the build is stale, rebuild before checking")
    entries: dict[str, list[tuple[str, str]]] = {}
    for label, number, _page, title in NEWLABEL_RE.findall(aux.read_text(encoding="utf-8", errors="replace")):
        entries.setdefault(label, []).append((number, title))
    found = 0
    for label, (want, reason) in pins.items():
        got = entries.get(label, [])
        if not got:
            fails.append(f"{label}: no \\newlabel in {aux.name} (pinned at {want}: {reason})")
            continue
        found += 1
        if len(got) > 1:
            fails.append(f"{label}: defined {len(got)} times in {aux.name} {got}")
            continue
        number, title = got[0]
        status = "ok  " if number == want else "FAIL"
        if not quiet:
            print(f"  {status} {label} = {number} ({title!r}); pinned {want}: {reason}")
        if number != want:
            fails.append(f"{label} is {number}, pinned {want} ({reason})")
    if found == 0:
        fails.append("no pinned label is in the aux: the pin table matches nothing")
    return fails


# ---- self-test: each failure case on a planted copy -------------------------------------------------------------

GOOD_AUX = (r"\newlabel{sec:coverage-tunes}{{3.3}{15}{Closure tests}{section*.25}{}}" "\n"
            r"\newlabel{sec:closure-interval-diagnostics}{{5.3.3}{23}{Coverage at held-out tunes}"
            r"{subsubsection.5.3.3}{}}" "\n"
            r"\newlabel{sec:other}{{4.1}{16}{Other}{section.4.1}{}}" "\n")


def _plant(tmp: Path, aux: str | None, stale: bool = False) -> Path:
    (tmp / "main_note.tex").write_text("\\input{sec3}\n")
    (tmp / "sec3.tex").write_text("text\n")
    if aux is not None:
        (tmp / "main_note.aux").write_text(aux)
        t = os.stat(tmp / "sec3.tex").st_mtime
        os.utime(tmp / "main_note.aux", (t - 60, t - 60) if stale else (t + 60, t + 60))
    return tmp


CASES = [
    # (name, aux text or None, stale, pins, must fail, substring the failure must name)
    ("good aux passes", GOOD_AUX, False, PINS, False, ""),
    ("3.3 -> 3.4 is caught", GOOD_AUX.replace("{{3.3}", "{{3.4}"), False, PINS, True, "sec:coverage-tunes is 3.4"),
    ("5.3.3 -> 5.4.3 is caught", GOOD_AUX.replace("{{5.3.3}", "{{5.4.3}"), False, PINS, True,
     "sec:closure-interval-diagnostics is 5.4.3"),
    ("a deleted label is caught", "\n".join(l for l in GOOD_AUX.split("\n") if "coverage-tunes" not in l), False,
     PINS, True, "sec:coverage-tunes: no \\newlabel"),
    ("a duplicated label is caught", GOOD_AUX + GOOD_AUX.split("\n")[0] + "\n", False, PINS, True,
     "sec:coverage-tunes: defined 2 times"),
    ("a stale aux (older than an input) is caught", GOOD_AUX, True, PINS, True, "older than sec3.tex"),
    ("a missing aux is caught", None, False, PINS, True, "is missing"),
    ("an empty pin table is caught", GOOD_AUX, False, {}, True, "PINS is empty"),
    ("a pin table that matches nothing is caught", GOOD_AUX, False, {"sec:nowhere": ("1", "test")}, True,
     "matches nothing"),
]


def run_case(case) -> tuple[bool, str]:
    name, aux, stale, pins, must_fail, needle = case
    with tempfile.TemporaryDirectory() as d:
        fails = check(_plant(Path(d), aux, stale), pins, quiet=True)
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
    print(f"FROZEN-NUMBERS :: {'PASS' if not fails else 'FAIL'} ({len(PINS)} pinned labels)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
