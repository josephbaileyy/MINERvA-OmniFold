#!/usr/bin/env python3
"""Inventory the analysis note's record appendices at a BASE tree and probe that a NEW tree lost none of them.

DECISION-20261021-joseph-da-and-note-records.md item 2: the analysis note posted as supplementary material is not a
records ledger. Its record appendices (provenance, superseded values and withdrawn results, and the record parts of
the release and codebase appendices) leave the posted build for the separately built, never-posted records document
main_records.tex. This script proves that the move lost nothing and left nothing behind.

usage:
  check_note_records.py inventory <base-note-dir> <out.json> [--sha SHA] [--post-move]   # freeze the base inventory
  check_note_records.py short-inventory <base-note-dir> <out.json> --sha SHA   # freeze the base short blocks (P5s)
  check_note_records.py probe <base-note-dir | inventory.json> <new-note-dir> [--ledger LEDGER.md]
  check_note_records.py --self-test <base-note-dir | inventory.json> <new-note-dir> [--ledger LEDGER.md]
  check_note_records.py pin [note-dir]          # the NoteRecords2026 pin (build_all.sh runs this)
  check_note_records.py --self-test-pin         # the pin check fires and skips where it should (build_all.sh)
  check_note_records.py redit-digest <file.tex>  # each printed paragraph's sha256, for an R-EDIT row
  check_note_records.py entry-numbers [--check | --check-aux] [note-dir]   # N2-1: write / check the generated
                                                 # records_entry_numbers.tex; --check-aux compares main_records.aux
  check_note_records.py --self-test-entry-numbers  # stale file and aux mismatch fail; generator = label hook
  check_note_records.py records-map --check-aux [note-dir]  # main_records' "Part~I follows the note" map vs both aux files
  check_note_records.py --self-test-records-map  # the built aux files pass; seven planted defects each fail

THE RE-BASE (2026-11-22). The probe's base is records-inventory-base-20261122.json, frozen with `inventory --post-move`
from the journal-voice note at BASE_20261122, with the ledger records-move-ledger-20261122.md and THIN_BASE =
BASE_20261122 (build_all.sh and record-checks.yml run it so). The first base (records-inventory-base.json, the ledger
records-move-ledger.md and THIN_BASE 563715b8) is the frozen 10-21/10-22 move record, kept in git and labelled: the
journal-voice rewrite replaced the note files it describes (records-reorg/README.md), so every probe failed on files
that no longer exist. A post-move inventory takes the records from the record files themselves (no READER paragraphs).
The base prints no records citation (DECISION-20261121b), so P8 also fails an unlisted ADDITION: a citation beyond
THIN_BASE's count must be listed as an A:<file>::<key> probe, whose target P7 checks as it checks a drop's. The
self-test's plants were re-anchored to the journal-voice files (in temporary copies only).

The first base was docs/analysis-note at the commit before the move (or the inventory frozen from it); the new tree is the
same directory after it. The new tree carries main_records.tex, whose \\input closure is the records document, and
main_note.tex, whose closure is the posted note. Everything is derived from the sources; the only hand-entered facts
are the line ranges of the record parts of the release and codebase appendices (RECORD_RANGES), and the inventory
fails if a range no longer starts with its heading. The ledger defaults to <new-note-dir>/records-move-ledger.md.

Inventory (base):                                    Probes (new):
  I1 every \\label in the four appendix files          P1 each label defined exactly once over note+records,
                                                         and no record label left in the posted note
  I2 every App. G tag (table rows and see-below)       P2 every tag still in the records' app_provenance.tex
  I3 every \\dead{} body in app_history.tex (multiset)  P3 the same multiset in the records closure; zero \\dead
                                                         in the posted note's closure
  I4 every \\repopath in App. G                         P4 every one still in the records closure
  I5 every printed paragraph of G, J and the record    P5 each RECORD paragraph verbatim (normalized) in the
     ranges of H and I (comment-stripped, collapsed)     records closure, or edited under an R-EDIT row (below),
                                                         and NOT in the posted note; each READER
                                                         paragraph in the note, unless the ledger lists its hash
  I6 every printed pointer into App. G (note closure)  P6 every App. G tag pointer survives: in the posted note
                                                         as a \\cite{NoteRecords2026} naming the same tag, or, if
                                                         its paragraph moved, as the same \\ref in the records,
                                                         or is a DROP the ledger lists (D: probe, below); a file
                                                         with a whole-appendix pointer still cites the records or
                                                         the ledger lists its (whole) drop
                                                     P7 every ledger row carries a probe, and every probe holds:
                                                         N:<file>::<text> prints in the posted note's <file>,
                                                         X:<file>::<text> no longer prints there,
                                                         R:<file>::<text> prints in the records closure's <file>,
                                                         D:<file>::<key> names a dropped citation whose target
                                                         still exists in the records (see THE THINNING),
                                                         A:<file>::<key> names an added citation (2026-11-22),
                                                         whose target must exist likewise,
                                                         M:<from>><to>::<key> names a citation that moved with
                                                         its passage from one note file to another; <to> must
                                                         print it (2026-11-19, the Part 3 group: H3-UQ.01)
                                                     P8 (THE THINNING) every NoteRecords2026 citation of the
                                                         posted note at THIN_BASE is still printed, or is a DROP
                                                         the ledger lists, and the ledger lists no drop of a
                                                         citation that is still printed; since the re-base, every
                                                         citation beyond THIN_BASE's is a listed ADDITION (A:)
                                                     P9 every App. G table row parses into cells; every tag
                                                         the posted note cites has a full-width entry
                                                         (\\item[\\texttt{<tag>}.], which the records number);
                                                         and an entry whose tag's row has a record other than
                                                         "see below" contains that row's record cell(s),
                                                         normalized, so a repeated record cannot drift

THE THINNING (DECISION-20261022-joseph-note-records-refs-and-stop.md item 1). The posted note keeps a records
citation only where a reader needs the record to check a number or claim printed there; every other citation is
dropped, and each drop is listed in the ledger as a probe D:<file>::<key>, where <key> is the citation's target:
\\texttt{<tag>} (an App. G tag), the heading words the citation printed ("superseded values: retired material",
"identities already fixed"; parts separated by ": "), or (whole) for a citation of the whole records document. P7
requires the target to exist, in the new tree's records sources and, in the canonical checkout, at HEAD: a tag must be
a tag of app_provenance.tex (where every tag is defined; app_history.tex defines none), and each part of a heading
key must be words of a section, subsection or paragraph heading of the records files (app_provenance, app_history,
app_release_records, app_codebase_records, main_records). So no dropped citation leaves a record unreachable. P8
compares the citations, keyed the same way, with those printed at THIN_BASE (origin/main before the thinning), read
from git; outside the canonical checkout P8 cannot run, P6 and P7 still hold, and the verdict word is SKIP (exit 0, as
for RECORDS-PIN), never PASS. Every kept citation has a ledger row whose N: probe pins it to its sentence, so a
citation moved to another sentence of its file fails P7.

R-EDIT (director ruling 2026-10-26). A RECORD paragraph may change only in its pointer tokens, and only under a
ledger row
  | R-EDIT-<n> | <old sha256> | <new sha256> | <reason> | <authority> |
where each sha256 is the digest of the paragraph as P5 reads it (printed text, comments removed, whitespace collapsed:
`redit-digest <file>` prints them). P5 then accepts the base paragraph whose digest is <old> if:
  - <old> is the digest of a base RECORD paragraph of the inventory;
  - that paragraph no longer prints verbatim in the records (otherwise the row is stale);
  - a records paragraph has the digest <new> (otherwise the edit is lost, or its text is not the row's);
  - with every pointer token masked, the old and new paragraphs are identical. The pointer tokens are \\S, \\S\\S
    (never the start of \\SI or \\SIrange), \\ref{..}, \\ref*{..}, \\nsec{..}, \\napp{..}, and a section number
    written after a section sign. A bare number is not a pointer token: a value is never an R-EDIT;
  - the two paragraphs have the same number of pointer tokens in each class (section signs; \\ref, \\ref*,
    \\nsec, \\napp; section numbers): an edit retargets a pointer and never deletes or adds one.
Reason and authority are required. Each failure names its row.

R-FIX (Joseph, DECISION-20261027-joseph-absence-audit-items-3-4.md item 2). A RECORD paragraph that is false as read is
corrected in place to the current fact; its history goes to the internal ledger, never into the note. Such an edit,
beyond pointer tokens, is accepted only under a ledger row
  | R-FIX-<n> | <old sha256> | <new sha256> | <reason> | <authority> |
with the digests as for R-EDIT. P5 then accepts the base paragraph whose digest is <old> if:
  - <old> is the digest of a base RECORD paragraph of the inventory;
  - that paragraph no longer prints verbatim in the records (otherwise the row is stale);
  - a records paragraph has the digest <new> (otherwise the edit is lost, or its text is not the row's);
  - <authority> names an existing decision record, a file DECISION-<...>.md under docs/ of this repository.
An R-FIX has no pointer-only constraint; an R-EDIT keeps its. Each failure names its row.

R-RENAME (the director's ruling on DECISION-20261127 sec. 5, 2026-11-27). A RECORD paragraph whose symbols are renamed
to the posted note's names changes only by a declared map, under a ledger row
  | R-RENAME-<n> | <old sha256> | <new sha256> | <map id> | <authority> |
The map is a committed, ordered table of literal LaTeX strings, RENAME_MAPS (records-rename-maps.tsv):
  map id <TAB> order <TAB> old <TAB> new <TAB> authority
applied in order by plain string replacement (every occurrence; no regex) to the base paragraph as P5 reads it.
P5 then accepts the base paragraph whose digest is <old> if:
  - <old> is the digest of a base RECORD paragraph, which no longer prints verbatim (otherwise the row is stale);
  - a records paragraph has the digest <new>;
  - the map exists, and <authority> and every entry's authority name an existing decision record;
  - with pointer tokens masked, the new paragraph equals the base paragraph with the map applied, and the pointer
    counts per class are unchanged. Any other difference fails.
Every entry of a map that some row uses must change at least one of that map's rows: an unused entry fails.
A later R-FIX of the same base paragraph supersedes its R-RENAME row (the director's VEW-ROW-P5-1221, 2026-12-21). The
row is then accepted, and the map entries it applied count as used, ONLY IF (1) the row's <old> is the <old> of an R-FIX
row that holds, and (2) that R-FIX's printed paragraph still carries the rename: no applied entry's old string prints in
it, and every applied entry's new string does. Without (2) a fix could quietly undo the rename; that fails.
Clause (2) reads EVERY R-FIX row on that base paragraph that holds (a split into several paragraphs: an old string may
print in none of them, and each new string must print in at least one). It is judged against the map-only rename of
the base, with the entries applied in order: an intermediate string of a chained map is not demanded, and an entry
whose new string contains its old one is not refused (infra-247's read of 474008dc). A superseded row's <new> digest
is not checked: the renamed text it names no longer prints by construction.

THE PIN (plan commit 3, 2026-10-21). The posted note cites the records as NoteRecords2026 (technote.bib), whose URL
names one full commit sha. `pin` requires, in the canonical repository:
  Q1 the entry names a full 40-hex commit sha (never a branch such as tree/main);
  Q2 that commit exists in this clone and is an ancestor of HEAD, so it cannot be rebased away from under the note;
  Q3 the records' app_provenance.tex and app_history.tex exist at that commit, and every App. G tag the posted note
     cites with NoteRecords2026 is a tag of app_provenance.tex there (a note that cites NoteRecords2026 nowhere passes:
     DECISION-20261121b retired the requirement that it cite the records);
  Q4 every heading the posted note names after the citation (", superseded values: retired material", ", identities
     already fixed", ...) is, part by part, words of a section, subsection or paragraph heading of the records files
     at that commit (app_provenance, app_history, app_release_records, app_codebase_records, main_records).
The canonical repository is a git checkout whose top level holds this directory as docs/analysis-note. Anywhere else
-- the standalone note repository (this directory is its top level), an export with no git, a scratch copy -- the
check reports SKIP and exits 0, as check_sec4_receipts.py does; the canonical build enforces it. --self-test-pin
builds a synthetic repository and requires Q1-Q4 each to fire, a good pin to pass, and both skip layouts to skip.

--self-test first requires the probe to be SILENT on the given (base, new) pair -- the delivered move -- and then
plants one defect at a time in a copy of the new tree (a dropped strike, a dropped and an edited record paragraph, a
record paragraph left in the note, an edited reader paragraph, a renamed tag, a lost path, a G and a J label left in
the note, a struck value in the note, a lost tag pointer, a false ledger probe) and requires the named probe to fire
on each. Since the thinning it also plants an unlisted tag, heading and whole-document drop (P6, P8 must fire), the
same tag and heading drops listed in the ledger (the probe must stay SILENT), a listed drop of a tag or of a heading
the records do not have and a listed drop whose tag left the records (P7 must fire), and a listed drop of a citation
that is still printed (P8 must fire), and a kept citation moved to another sentence of its file (P7 must fire).
For R-EDIT it plants, on one record paragraph: an unrecorded pointer edit (P5 must fire), a recorded pointer edit
(SILENT, the control), a row with a wrong old digest, a row whose new digest is not the edited text's, a recorded
word change and a recorded number change (each must fire as more than pointer tokens), a recorded pointer deletion
and a recorded pointer insertion (each must fire as deleting or adding pointer tokens), a deleted paragraph with a
row (must fire as lost), and a row whose paragraph is unchanged (must fire as stale). It also requires a row
whose new digest is wrong only in its last hex digit to fail with both digests printed in full and different
(R-EDIT messages print full digests). For R-FIX it plants, on the same paragraph, a word change: recorded (SILENT, the
control), and with a row that has no authority, a row whose authority names a decision record that does not exist, a
wrong old digest, new text that is not the row's, a deleted paragraph and an unchanged paragraph (each must fire). For P9 it drifts a repeated record from its table row (P9 must fire). Exit 0 only if every plant
behaves as named and the real pair is silent. The thinning plants
need THIN_BASE from git, so the self-test runs in the canonical checkout.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

COMMENT = re.compile(r"(?<!\\)%[^\n]*")
APPS = ("app_provenance", "app_release", "app_codebase", "app_history")
# Line ranges (1-based, inclusive) of the RECORD parts of Apps. H and I at the base (4ba0dd2f): the identity table
# and the construction and audit record of the release appendix, and the test-suite discipline of the codebase
# appendix. The inventory refuses a base on which a range no longer starts with its heading.
RECORD_RANGES = {"app_release": [(122, 173, r"\subsection{Identities already fixed}"),
                                 (244, 287, r"\subsection{Construction and audit record")],
                 "app_codebase": [(55, 72, r"\paragraph{Test-suite discipline")]}
# A record range that moved keeps its pointers in this file of the records document.
MOVED_TO = {"app_release_records.tex": "app_release.tex", "app_codebase_records.tex": "app_codebase.tex"}
CITE = "NoteRecords2026"
# THE RE-BASE (2026-11-22, the director's ruling on the rewrite-into-main integration, option A). The probe's first base
# was the note before the 2026-10-21 move: records-inventory-base.json (frozen at 247a98c88's base), the ledger
# records-move-ledger.md and THIN_BASE 563715b8 (DECISION-20261022). The journal-voice rewrite replaced the note files
# that inventory, ledger and THIN_BASE describe (records-reorg/README.md: "to be rewired at the end of the check
# stage"), so every probe failed on files that no longer exist. Those three stay in git, labelled, as the frozen
# 10-21/10-22 move record; the probe now runs against a base frozen from the journal-voice note itself:
# records-inventory-base-20261122.json (`inventory --post-move`, at BASE_20261122), the ledger
# records-move-ledger-20261122.md, and THIN_BASE = BASE_20261122. Every probe keeps guarding forward from that base.
LEDGER_1021 = "records-move-ledger.md"                                # the frozen 10-21/10-22 move record
THIN_BASE_1022 = "563715b839217e0e4e55993f42e1b223fa2432fb"           # origin/main before the 10-22 thinning
BASE_20261122 = "1ce680617792fd70345e38e2fc111a04a27b05fc"            # the integration branch, rewrite into main, Phase 2 (re-frozen from 2b06d7f28)
INVENTORY = "records-inventory-base-20261122.json"
LEDGER = "records-move-ledger-20261122.md"
THIN_BASE = BASE_20261122
# The compression skeleton (DECISION-20261119c) moved whole subsections verbatim into new files. For the thinning count
# (P8, citations per file against THIN_BASE) a citation in a new file counts toward the file it was moved from; every
# new file has exactly one source (skeleton_compression.py; move-manifest rows SK-01..SK-15).
SKELETON_FILE_MOVES = {
    "sec_tension.tex": "app_statmethods.tex",
}


def printed(text: str) -> str:
    return COMMENT.sub("", text)


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def closure(driver: Path) -> list[Path]:
    out, seen = [], set()

    def walk(p: Path) -> None:
        if p in seen or not p.exists():
            return
        seen.add(p)
        out.append(p)
        for name in re.findall(r"\\(?:input|include)\{([^}]+)\}", printed(p.read_text(errors="replace"))):
            walk(p.parent / (name if name.endswith(".tex") else name + ".tex"))
    walk(driver)
    return out


def paragraphs(text: str) -> list[str]:
    """Printed paragraphs: blank-line separated, comments removed, whitespace collapsed, >= 8 words."""
    paras = [norm(p) for p in re.split(r"\n\s*\n", printed(text))]
    return [p for p in paras if len(p.split()) >= 8]


# DN-SHORTPARA (director DN-SHORTPARA-DESIGN-1221). paragraphs() drops blocks under 8 words, so P5 could not see an edit
# to a record heading or a short record sentence. P5s checks those against a second frozen base, SHORT_INVENTORY, derived
# once from the inventory's own _base_sha by `short-inventory` (no git at run time). Structural blocks (\input, \label,
# \begingroup, preamble commands) are out of scope; a short block that is new since the base is counted, not failed
# (the same boundary as a new full paragraph, which P5 does not check either).
SHORT_INVENTORY = "records-short-base-20261122.json"


def short_blocks(text: str) -> list[str]:
    """Printed blocks of 1-7 words that print record words: a heading (HEADING_RE) or prose (a block that does not open
    with a command). Normalized as paragraphs() normalizes."""
    out = []
    for p in (norm(x) for x in re.split(r"\n\s*\n", printed(text))):
        if p and len(p.split()) < 8 and (HEADING_RE.match(p) or not p.startswith("\\")):
            out.append(p)
    return out


def short_inventory(src: Path, sha: str) -> dict:
    """The frozen base short blocks of the record files in `src`. Refuses unless `src` is a git checkout whose HEAD is
    `sha` and whose record files match HEAD: _base_sha is measured, not taken on trust (DN-SHORTPARA-BUILD-1221)."""
    head = git(src, "rev-parse", "HEAD")
    if head.returncode != 0 or head.stdout.strip() != sha:
        raise SystemExit(f"FAIL short-inventory: {src} is at {head.stdout.strip() or head.stderr.strip()!r}, not --sha "
                         f"{sha}: derive the base from a checkout of that commit")
    dirty = git(src, "status", "--porcelain", "--", *POST_MOVE_RECORD_FILES)
    if dirty.returncode != 0 or dirty.stdout.strip():
        raise SystemExit(f"FAIL short-inventory: record files in {src} differ from HEAD {sha}: {dirty.stdout.strip()!r}")
    return {"_base_sha": sha,
            "_derived_by": "docs/analysis-note/check_note_records.py short-inventory <base-note-dir> <out> --sha <base>",
            "record_short": [p for n in POST_MOVE_RECORD_FILES
                             for p in short_blocks((src / n).read_text(errors="replace"))]}


def short_base(inv: dict) -> list[str]:
    """The base short blocks P5s accounts for (empty for a base with no SHORT_INVENTORY)."""
    return inv.get("record_short", [])


def base_records(inv: dict) -> dict[str, str]:
    """{digest: block} of every base record block a ledger row may name: the paragraphs and the short blocks."""
    return {digest(p): p for p in inv["record_paragraphs"] + short_base(inv)}


def now_records(rtext: dict[str, str]) -> dict[str, str]:
    """{digest: block} of every printed records block a ledger row's new digest may name."""
    return {digest(p): p for t in rtext.values() for p in paragraphs(t) + short_blocks(t)}


# DN-HEADORDER (director DN-HEADORDER-P5h, accepted). P5h: the base headings that still print (verbatim, or as the new
# text of a ledger row on them) print in base order, over the four post-move record files read in POST_MOVE_RECORD_FILES
# order, so a heading moved within its file or into another file fails. The base order is the frozen order of
# SHORT_INVENTORY (short-inventory writes it in file, then block, order; the self-test re-derives it from the base tree
# and asserts it, and pins the file's sha). A new heading may print anywhere; \paragraph run-in headings and the order of
# full paragraphs are not checked. A base heading that is not placed (not a block of its own in those four files, nor is
# a ledger row's new text for it) fails by name. An intended reorder or unplaced heading is listed in REORDER_OK,
# reviewed by guard sha; it ships empty.
# Limits (director ruling on infra-247's read of 5fccece4; case ids are that read's). The order checked is
# POST_MOVE_RECORD_FILES order, not the printed one: main_records.tex prints the two release files first (through
# records_r10_reproducibility.tex), so ranking by its \input lines would fail the delivered tree. Not caught: \input
# lines reordered (F1); a heading moved over a file boundary with the four-file order kept (E1-E3); a heading moved
# past paragraphs but no base heading (G1); a renamed and moved heading whose ledger row names another block (B1, B5:
# the row's review is the check); a second, unlabelled copy of a heading (D1: the first print is the one placed).
UNPLACED = "not placed"
REORDER_OK: tuple[tuple[str, str, str], ...] = ()   # (director ruling id, base heading A, base heading B): A after B;
#                                                     (director ruling id, base heading A, UNPLACED): A not placed
SHORT_INVENTORY_SHA = "05fdcc18d362ed06f5a2050337e9f085c54adbf284559fb9a8b29449fa2d92ba"
HEAD_KEY = re.compile(r"\\(?:section|subsection|subsubsection)\*?\{[^{}]*\}")


def head_key(block: str) -> str | None:
    """The heading command and title a block opens with (its label command excluded), or None."""
    m = HEAD_KEY.match(block)
    return m.group(0) if m else None


def base_headings(inv: dict) -> list[str]:
    """The base short blocks that are headings, in base order."""
    return [p for p in short_base(inv) if head_key(p)]


def printed_blocks(text: str) -> list[tuple[int, str]]:
    """(line, normalized block) for each blank-line block of printed(text); printed() keeps every newline."""
    t, out, off = printed(text), [], 0
    for chunk in re.split(r"(\n\s*\n)", t):
        if chunk.strip() and not re.fullmatch(r"\n\s*\n", chunk):
            lead = len(chunk) - len(chunk.lstrip())
            out.append((t.count("\n", 0, off + lead) + 1, norm(chunk)))
        off += len(chunk)
    return out


def reorder_allowed(a: str, b: str) -> bool:
    """True if REORDER_OK lists exactly this pair: base heading `a` may print after base heading `b`."""
    return any(x == a and y == b for _, x, y in REORDER_OK)


def out_of_order(at_a: tuple[int, int, str], at_b: tuple[int, int, str]) -> bool:
    """A base-earlier heading at `at_a` (file index, line, file) prints after a base-later one at `at_b`."""
    return at_a[:2] > at_b[:2]


def heading_places(rtext: dict[str, str]) -> dict[str, tuple[int, int, str]]:
    """{digest: (file index, line, file)} of every printed block of the four post-move record files, first print wins."""
    at: dict[str, tuple[int, int, str]] = {}
    for fi, n in enumerate(POST_MOVE_RECORD_FILES):
        for line, b in printed_blocks(rtext.get(n, "")):
            at.setdefault(digest(b), (fi, line, n))
    return at


def unplaced_fails(missing: list[str]) -> list[str]:
    """P5h failures: each base heading that heading_places did not find, unless REORDER_OK lists it as UNPLACED."""
    return [f"P5h base heading not placed: {h!r} is not a block of its own in the four record files, nor is a ledger "
            "row's new text for it" for h in missing if not reorder_allowed(h, UNPLACED)]


def heading_order_fails(inv: dict, rtext: dict[str, str], ledger: Path, info: dict | None = None) -> list[str]:
    """P5h failures: every base heading not placed, and every pair of placed ones not in base order (each pair once).
    `info`, if given, receives head_placed: how many base headings were placed (the self-test asserts all of them on
    the clean tree, so a placement that silently finds nothing cannot pass)."""
    base = base_headings(inv)
    fails: list[str] = []
    keys = {head_key(h) for h in base}
    for e in REORDER_OK:
        if len(e) != 3 or not e[0] or e[1] not in keys or (e[2] not in keys and e[2] != UNPLACED):
            fails.append(f"P5h REORDER_OK entry {e!r}: want (director ruling id, base heading A, base heading B or "
                         "UNPLACED)")
    moved: dict[str, list[str]] = {}
    for rows in (redit_rows(ledger), rfix_rows(ledger), rrename_rows(ledger)):
        for _, c in rows:
            if len(c) >= 3:
                moved.setdefault(c[1], []).append(c[2])
    at = heading_places(rtext)
    pos, missing = [], []
    for h in base:
        d = digest(h)
        where = at.get(d) or next((at[x] for x in moved.get(d, []) if x in at), None)
        if where is None:
            missing.append(head_key(h))
        else:
            pos.append((where, head_key(h)))
    fails += unplaced_fails(missing)
    if info is not None:
        info["head_placed"] = len(pos)
    for i, (wa, a) in enumerate(pos):
        for wb, b in pos[i + 1:]:
            if out_of_order(wa, wb) and not reorder_allowed(a, b):
                fails.append(f"P5h base headings out of order: {a!r} now prints after {b!r} ({a} at {wa[2]}:{wa[1]}, "
                             f"{b} at {wb[2]}:{wb[1]})")
    return fails


def dead_bodies(text: str) -> list[str]:
    t, out = printed(text), []
    for m in re.finditer(r"\\dead\s*\{", t):
        i, depth = m.end() - 1, 0
        for j in range(i, len(t)):
            depth += {"{": 1, "}": -1}.get(t[j], 0)
            if depth == 0:
                out.append(norm(t[i + 1:j]))
                break
    return out


def g_tags(prov: str) -> list[str]:
    p = printed(prov)
    return sorted(set(re.findall(r"^\\texttt\{([a-z0-9-]+)\} &", p, re.M))
                  | set(re.findall(r"\\item\[\\texttt\{([a-z0-9-]+)\}", p)))


def pointers(files: list[Path], tags: set[str], target: str) -> Counter:
    """(file, tag) counts of printed pointers of form `target` over `files`; a pointer naming no tag is (whole)."""
    c: Counter = Counter()
    for f in files:
        t = printed(f.read_text(errors="replace"))
        for m in re.finditer(target, t):
            win = t[m.end():m.end() + 260]
            stop = min([x for x in (win.find(")"), win.find(". ")) if x >= 0] or [len(win)])
            # a citation names its tag as \texttt{<tag>} or, since N2-1, as \recentry{<tag>} (printed as its number)
            named = [x for x in re.findall(r"\\(?:texttt|recentry)\{([a-z0-9-]+)\}", win[:stop]) if x in tags] or ["(whole)"]
            for x in named:
                c[(MOVED_TO.get(f.name, f.name), x)] += 1
    return c


def inventory(base: Path) -> dict:
    src = {a: (base / f"{a}.tex").read_text(errors="replace") for a in APPS}
    lines = {a: src[a].splitlines() for a in APPS}
    rec, rdr = [], []
    for a in APPS:
        if a in ("app_provenance", "app_history"):
            rec += paragraphs(src[a])
            continue
        taken: set[int] = set()
        for lo, hi, head in RECORD_RANGES.get(a, []):
            if not lines[a][lo - 1].startswith(head):
                raise SystemExit(f"FAIL {a}.tex:{lo} does not start with {head!r}; the record range moved")
            taken |= set(range(lo, hi + 1))
            rec += paragraphs("\n".join(lines[a][lo - 1:hi]))
        rdr += paragraphs("\n".join(l for n, l in enumerate(lines[a], 1) if n not in taken))
    tags = g_tags(src["app_provenance"])
    ptr = pointers(closure(base / "main_note.tex"), set(tags), r"\\ref\{app:provenance\}")
    rec_labels = re.findall(r"\\label\{([^}]+)\}", printed(src["app_provenance"] + src["app_history"]))
    for a, ranges in RECORD_RANGES.items():
        for lo, hi, _ in ranges:
            rec_labels += re.findall(r"\\label\{([^}]+)\}", printed("\n".join(lines[a][lo - 1:hi])))
    return {
        "labels": sorted(l for a in APPS for l in re.findall(r"\\label\{([^}]+)\}", printed(src[a]))),
        "record_labels": sorted(rec_labels),
        "tags": tags,
        "dead": sorted(dead_bodies(src["app_history"])),
        "repopaths": sorted(set(re.findall(r"\\repopath\{([^}]+)\}", printed(src["app_provenance"])))),
        "record_paragraphs": rec,
        "reader_paragraphs": rdr,
        "g_pointers": {f"{f}|{t}": n for (f, t), n in sorted(ptr.items())},
    }


def inventory_post(base: Path) -> dict:
    """The base inventory frozen from a tree AFTER the move (2026-11-22 re-base): the records' own files hold what the
    four appendices held at the first base. RECORD paragraphs, labels and record labels come from the record files
    (app_provenance, app_history, app_release_records, app_codebase_records: the same records as the first base's four
    appendix files and record ranges); tags and repository paths from app_provenance; struck bodies over the whole
    records closure, as P3 counts them; App. G pointers as P6 counts them after a move (records citations in the posted
    note and \\ref{app:provenance} in the records). There are no READER paragraphs: the release and codebase
    appendices whose reader parts stayed in the note at the first base are not in the journal-voice note."""
    files = POST_MOVE_RECORD_FILES
    src = {n: (base / n).read_text(errors="replace") for n in files}
    missing = [n for n in files if not (base / n).is_file()]
    if missing:
        raise SystemExit(f"FAIL inventory --post-move: {missing} absent in {base}")
    tags = g_tags(src["app_provenance.tex"])
    recs, note = closure(base / "main_records.tex"), closure(base / "main_note.tex")
    after = pointers(note, set(tags), r"\\cite\{" + CITE + r"\}") + pointers(recs, set(tags), r"\\ref\{app:provenance\}")
    labels = sorted(l for n in files for l in re.findall(r"\\label\{([^}]+)\}", printed(src[n])))
    return {
        "labels": labels,
        "record_labels": labels,
        "tags": tags,
        "dead": sorted(b for p in recs for b in dead_bodies(p.read_text(errors="replace"))),
        "repopaths": sorted(set(re.findall(r"\\repopath\{([^}]+)\}", printed(src["app_provenance.tex"])))),
        "record_paragraphs": [x for n in files for x in paragraphs(src[n])],
        "reader_paragraphs": [],
        "g_pointers": {f"{f}|{t}": n for (f, t), n in sorted(after.items())},
    }


POST_MOVE_RECORD_FILES = ("app_provenance.tex", "app_history.tex", "app_release_records.tex", "app_codebase_records.tex")


def load_base(base: Path) -> dict:
    if base.is_file():
        inv = json.loads(base.read_text())
        if base.name == INVENTORY:
            short = base.parent / SHORT_INVENTORY
            if not short.is_file():
                raise SystemExit(f"FAIL {SHORT_INVENTORY} absent beside {base.name}: P5s has no base short blocks")
            s = json.loads(short.read_text())
            if s.get("_base_sha") != inv.get("_base_sha"):
                raise SystemExit(f"FAIL {SHORT_INVENTORY} is frozen at {s.get('_base_sha')}, {base.name} at "
                                 f"{inv.get('_base_sha')}: the two bases must be one tree")
            inv["record_short"] = s["record_short"]
        return {k: v for k, v in inv.items() if not k.startswith("_")}
    return inventory(base)


def ledger_rows(ledger: Path) -> list[tuple[str, list[str]]]:
    """(row id, probes) for every table row whose first cell starts with `L`."""
    rows = []
    if not ledger.exists():
        return rows
    for line in ledger.read_text().splitlines():
        if not line.startswith("| L"):
            continue
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip()[1:-1])]
        probes = [p.strip().strip("`") for p in cells[-2].split(" && ")] if len(cells) >= 2 else []
        rows.append((cells[0], [p for p in probes if p]))
    return rows


# R-EDIT: the pointer tokens a RECORD paragraph may change (docstring, "R-EDIT"). A section number counts only after
# a section sign, so a value can never pass as a pointer.
POINTER_TOKEN = re.compile(r"\\S\\S(?![A-Za-z])|\\S(?![A-Za-z])|\\(?:ref\*?|nsec|napp)\{[^}]*\}"
                           r"|\u00a7\u00a7?\s*[A-Z]?\d+(?:\.\d+)*")  # \S, never the start of \SI or \SIrange
REDIT_ROW = re.compile(r"\|\s*(R-EDIT-\d+)\s*\|")


def digest(paragraph: str) -> str:
    return hashlib.sha256(paragraph.encode()).hexdigest()


def unpointed(paragraph: str) -> str:
    return norm(POINTER_TOKEN.sub(" ", paragraph))


def redit_rows(ledger: Path) -> list[tuple[str, list[str]]]:
    """(row id, cells) for every ledger table row whose first cell is R-EDIT-<n>."""
    if not ledger.exists():
        return []
    return [(m.group(1), [c.strip() for c in line.strip()[1:-1].split("|")])
            for line in ledger.read_text().splitlines() if (m := REDIT_ROW.match(line))]


def pointer_counts(paragraph: str) -> Counter:
    """Pointer tokens per class. Masking alone would let an edit delete or add a pointer: a loss of record content."""
    return Counter("section sign" if t.startswith("\\S") else "reference" if t.startswith("\\") else "section number"
                   for t in POINTER_TOKEN.findall(paragraph))


def _first_difference(old: str, new: str) -> str:
    a, b = unpointed(old).split(), unpointed(new).split()
    i = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
    return f"{' '.join(a[i:i + 6])!r} -> {' '.join(b[i:i + 6])!r}"


def redit_accepted(inv: dict, rtext: dict[str, str], rall: str, ledger: Path, fails: list[str]) -> set[str]:
    """The base RECORD paragraphs an R-EDIT row accounts for; each row that does not hold appends its failure."""
    base = base_records(inv)
    now = now_records(rtext)
    accepted = set()
    for rid, cells in redit_rows(ledger):
        if (len(cells) != 5 or not all(re.fullmatch(r"[0-9a-f]{64}", c) for c in cells[1:3])
                or not cells[3] or not cells[4]):
            fails.append(f"P5 R-EDIT row {rid}: malformed (want | id | old sha256 | new sha256 | reason | authority |)")
            continue
        old_d, new_d = cells[1], cells[2]
        old = base.get(old_d)
        if old is None:
            fails.append(f"P5 R-EDIT row {rid}: old digest {old_d} is the digest of no base RECORD paragraph")
            continue
        if old in rall:
            fails.append(f"P5 R-EDIT row {rid}: stale: base paragraph {old_d} still prints verbatim in the "
                         f"records: {old[:60]!r}")
            continue
        new_p = now.get(new_d)
        if new_p is None:
            near = [p for p in now.values() if unpointed(p) == unpointed(old)]
            if near:
                fails.append(f"P5 R-EDIT row {rid}: the edited paragraph is not the row's new text: its digest is "
                             f"{digest(near[0])}, the row's {new_d}: {near[0][:60]!r}")
            else:
                fails.append(f"P5 R-EDIT row {rid}: base paragraph {old_d} is lost: no records paragraph has "
                             f"the row's new digest {new_d} or the base paragraph's words: {old[:60]!r}")
            continue
        if unpointed(new_p) != unpointed(old):
            fails.append(f"P5 R-EDIT row {rid}: the edit changes more than pointer tokens: "
                         f"{_first_difference(old, new_p)}")
            continue
        if pointer_counts(new_p) != pointer_counts(old):
            a, b = pointer_counts(old), pointer_counts(new_p)
            fails.append(f"P5 R-EDIT row {rid}: the edit deletes or adds pointer tokens: " + ", ".join(
                f"{k} {a[k]} -> {b[k]}" for k in sorted(set(a) | set(b)) if a[k] != b[k]))
            continue
        accepted.add(old)
    return accepted


RFIX_ROW = re.compile(r"\|\s*(R-FIX-\d+)\s*\|")
DECISION_NAME = re.compile(r"DECISION-[A-Za-z0-9._-]+?\.md")
REPO_ROOT = Path(__file__).resolve().parents[2]


def rfix_rows(ledger: Path) -> list[tuple[str, list[str]]]:
    """(row id, cells) for every ledger table row whose first cell is R-FIX-<n>."""
    if not ledger.exists():
        return []
    return [(m.group(1), [c.strip() for c in line.strip()[1:-1].split("|")])
            for line in ledger.read_text().splitlines() if (m := RFIX_ROW.match(line))]


def decision_exists(name: str) -> bool:
    return any(REPO_ROOT.glob(f"docs/**/{name}"))


def rfix_row_failure(rid: str, cells: list[str], base: dict[str, str], now: dict[str, str], rall: str) -> str | None:
    """None if this one R-FIX row holds (docstring, "R-FIX"), else its failure. Shared by rfix_accepted and by
    superseding_rfixes, so that a row counts as holding by its own cells only (infra-247's read of 474008dc, Q2)."""
    if len(cells) != 5 or not all(re.fullmatch(r"[0-9a-f]{64}", c) for c in cells[1:3]) or not cells[3]:
        return f"P5 R-FIX row {rid}: malformed (want | id | old sha256 | new sha256 | reason | authority |)"
    if not cells[4]:
        return f"P5 R-FIX row {rid}: no authority: an R-FIX must name the decision record that rules it"
    names = DECISION_NAME.findall(cells[4])
    if not names or not all(decision_exists(n) for n in names):
        return f"P5 R-FIX row {rid}: its authority names no existing decision record: {cells[4]!r}"
    old_d, new_d = cells[1], cells[2]
    old = base.get(old_d)
    if old is None:
        return f"P5 R-FIX row {rid}: old digest {old_d} is the digest of no base RECORD paragraph"
    if old in rall:
        return (f"P5 R-FIX row {rid}: stale: base paragraph {old_d} still prints verbatim in the "
                f"records: {old[:60]!r}")
    if now.get(new_d) is None:
        words = set(unpointed(old).split())
        near = [p for d, p in now.items() if d not in base
                and len(words & set(unpointed(p).split())) >= 0.5 * max(len(words), 1)]
        if near:
            return (f"P5 R-FIX row {rid}: the edited paragraph is not the row's new text: its digest is "
                    f"{digest(near[0])}, the row's {new_d}: {near[0][:60]!r}")
        return (f"P5 R-FIX row {rid}: base paragraph {old_d} is lost: no records paragraph has "
                f"the row's new digest {new_d}, or resembles the base paragraph: {old[:60]!r}")
    return None


def rfix_accepted(inv: dict, rtext: dict[str, str], rall: str, ledger: Path, fails: list[str]) -> set[str]:
    """The base RECORD paragraphs an R-FIX row accounts for (docstring, "R-FIX"); each row that does not hold appends
    its failure."""
    base = base_records(inv)
    now = now_records(rtext)
    accepted = set()
    for rid, cells in rfix_rows(ledger):
        failure = rfix_row_failure(rid, cells, base, now, rall)
        if failure is not None:
            fails.append(failure)
            continue
        accepted.add(base[cells[1]])
    return accepted



RRENAME_ROW = re.compile(r"\|\s*(R-RENAME-\d+)\s*\|")
RENAME_MAPS = "records-rename-maps.tsv"


def rrename_rows(ledger: Path) -> list[tuple[str, list[str]]]:
    """(row id, cells) for every ledger table row whose first cell is R-RENAME-<n>."""
    if not ledger.exists():
        return []
    return [(m.group(1), [c.strip() for c in line.strip()[1:-1].split("|")])
            for line in ledger.read_text().splitlines() if (m := RRENAME_ROW.match(line))]


def rename_maps(path: Path, fails: list[str]) -> dict[str, list[tuple[int, str, str, str]]]:
    """{map id: [(order, old, new, authority), ...] in order} from the committed TSV; a malformed line fails."""
    maps: dict[str, list[tuple[int, str, str, str]]] = {}
    if not path.exists():
        return maps
    for k, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cells = line.split("\t")
        if len(cells) != 5 or not cells[0] or not cells[1].isdigit() or not cells[2] or cells[2] == cells[3]:
            fails.append(f"P5 R-RENAME map {path.name}:{k}: malformed (want map id, order, old, new, authority; "
                         f"old non-empty and different from new)")
            continue
        maps.setdefault(cells[0], []).append((int(cells[1]), cells[2], cells[3], cells[4]))
    for mid, entries in maps.items():
        orders = [e[0] for e in entries]
        if orders != sorted(orders) or len(set(orders)) != len(orders):
            fails.append(f"P5 R-RENAME map {mid}: the order column is not strictly increasing in file order")
    return maps


def apply_rename_map(text: str, entries: list[tuple[int, str, str, str]]) -> str:
    """The declared literal replacements, in order, every occurrence."""
    for _, old, new, _ in entries:
        text = text.replace(old, new)
    return text


def superseding_rfixes(inv: dict, rtext: dict[str, str], rall: str, ledger: Path) -> dict[str, list[str]]:
    """{base digest: [printed paragraph of EVERY R-FIX row on it that holds]}, each row judged by its own cells
    (rfix_row_failure; the failures are reported by rfix_accepted). Clause (1) of a superseded R-RENAME (docstring,
    "R-RENAME"). Every row, not the last one: two rows on one base paragraph (a split) are both read by clause (2)."""
    base = base_records(inv)
    now = now_records(rtext)
    out: dict[str, list[str]] = {}
    for rid, cells in rfix_rows(ledger):
        if rfix_row_failure(rid, cells, base, now, rall) is None:
            out.setdefault(cells[1], []).append(now[cells[2]])
    return out


def applied_entries(text: str, entries: list[tuple[int, str, str, str]]) -> list[tuple[int, str, str, str]]:
    """The entries that change `text` when the map is applied in order (a chained entry is judged on the text the
    earlier entries left, not on the base)."""
    out = []
    for e in entries:
        if e[1] in text:
            out.append(e)
            text = text.replace(e[1], e[2])
    return out


def rename_still_holds(fixed: list[str], old: str, entries: list[tuple[int, str, str, str]]) -> bool:
    """Clause (2), judged against the map-only rename want = apply_rename_map(old, entries): an applied entry's old
    string that is absent from `want` prints in NONE of the fixed paragraphs, and an applied entry's new string that is
    present in `want` prints in at least one of them (a split may spread them). So a chained map's intermediate string
    is not demanded, and an entry whose new string contains its old one is not refused."""
    want = apply_rename_map(old, entries)
    applied = applied_entries(old, entries)
    gone = [o for _, o, _, _ in applied if o not in want]
    kept = [n for _, _, n, _ in applied if n in want]
    return (all(o not in p for o in gone for p in fixed) and all(any(n in p for p in fixed) for n in kept))


def rrename_accepted(inv: dict, rtext: dict[str, str], rall: str, ledger: Path, fails: list[str],
                     maps_path: Path | None = None) -> set[str]:
    """The base RECORD paragraphs an R-RENAME row accounts for (docstring, "R-RENAME"); each row that does not hold,
    and each unused entry of a map a row uses, appends its failure."""
    base = base_records(inv)
    now = now_records(rtext)
    rows = rrename_rows(ledger)
    if not rows:
        return set()
    maps = rename_maps(maps_path or ledger.parent / RENAME_MAPS, fails)
    sup = superseding_rfixes(inv, rtext, rall, ledger)
    used: dict[str, set[int]] = {}
    accepted = set()
    for rid, cells in rows:
        if len(cells) != 5 or not all(re.fullmatch(r"[0-9a-f]{64}", c) for c in cells[1:3]) or not cells[3]:
            fails.append(f"P5 R-RENAME row {rid}: malformed (want | id | old sha256 | new sha256 | map id | "
                         "authority |)")
            continue
        names = DECISION_NAME.findall(cells[4])
        if not names or not all(decision_exists(n) for n in names):
            fails.append(f"P5 R-RENAME row {rid}: its authority names no existing decision record: {cells[4]!r}")
            continue
        entries = maps.get(cells[3])
        if entries is None:
            fails.append(f"P5 R-RENAME row {rid}: no map {cells[3]!r} in {RENAME_MAPS}")
            continue
        bad = [e for e in entries if not DECISION_NAME.findall(e[3])
               or not all(decision_exists(n) for n in DECISION_NAME.findall(e[3]))]
        if bad:
            fails.append(f"P5 R-RENAME row {rid}: map {cells[3]} entry {bad[0][0]} names no existing decision record")
            continue
        old_d, new_d = cells[1], cells[2]
        old = base.get(old_d)
        if old is None:
            fails.append(f"P5 R-RENAME row {rid}: old digest {old_d} is the digest of no base RECORD paragraph")
            continue
        if old_d in sup:
            applied = applied_entries(old, entries)
            if not rename_still_holds(sup[old_d], old, entries):
                fails.append(f"P5 R-RENAME row {rid}: superseded by an R-FIX whose paragraph undoes the rename (map "
                             f"{cells[3]}: an old string prints, or a new one does not)")
                continue
            used.setdefault(cells[3], set()).update(e[0] for e in applied)
            accepted.add(old)
            continue
        if old in rall:
            fails.append(f"P5 R-RENAME row {rid}: stale: base paragraph {old_d} still prints verbatim in the "
                         f"records: {old[:60]!r}")
            continue
        new_p = now.get(new_d)
        if new_p is None:
            fails.append(f"P5 R-RENAME row {rid}: no records paragraph has the row's new digest {new_d}: the "
                         f"renamed text is not the row's ({old[:60]!r})")
            continue
        want = apply_rename_map(old, entries)
        if unpointed(new_p) != unpointed(want):
            fails.append(f"P5 R-RENAME row {rid}: the paragraph differs from the base with map {cells[3]} applied: "
                         f"{_first_difference(want, new_p)}")
            continue
        if pointer_counts(new_p) != pointer_counts(old):
            fails.append(f"P5 R-RENAME row {rid}: the rename deletes or adds pointer tokens")
            continue
        used.setdefault(cells[3], set()).update(e[0] for e in entries if e[1] in old)
        accepted.add(old)
    for mid in used:
        for order, o, n, _ in maps[mid]:
            if order not in used[mid]:
                fails.append(f"P5 R-RENAME map {mid}: entry {order} ({o!r} -> {n!r}) changes none of its rows")
    return accepted

def _split_top(text: str, sep: str) -> list[str]:
    """Split at `sep` outside braces, never at an escaped one (\\& or a \\\\ inside \\shortstack{...} stays)."""
    out, depth, cur, k = [], 0, [], 0
    while k < len(text):
        ch = text[k]
        if ch == "\\" and text.startswith(sep, k) and depth == 0 and sep == "\\\\":
            out.append("".join(cur)); cur = []; k += 2; continue
        if ch == "\\":  # an escaped character or a control sequence: copy it whole
            cur.append(text[k:k + 2]); k += 2; continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif ch == sep and depth == 0:
            out.append("".join(cur)); cur = []; k += 1; continue
        cur.append(ch); k += 1
    out.append("".join(cur))
    return out


TABLE_ROW = re.compile(r"^\s*\\texttt\{([a-z0-9-]+)\}\s*&", re.M)
ENTRY_LABEL = re.compile(r"\\item\[\\texttt\{([a-z0-9-]+)\}\.?\]")


def table_records(prov: str) -> dict[str, list[str]]:
    """tag -> the record cell(s) of its App. G table row (every cell after "Cited at"), normalized, printed text."""
    out = {}
    for table in re.findall(r"\\begin\{longtable\}(.*?)\\end\{longtable\}", printed(prov), re.S):
        for row in _split_top(table.split("\\endlastfoot", 1)[-1], "\\\\"):
            cells = [norm(c) for c in _split_top(row, "&")]
            m = re.fullmatch(r"\\texttt\{([a-z0-9-]+)\}", cells[0]) if cells else None
            if m and len(cells) >= 3:
                out[m.group(1)] = [c for c in cells[2:] if c]
    return out


def full_width_entries(prov: str) -> dict[str, str]:
    """tag -> the normalized printed text of its full-width entry (\\item[\\texttt{<tag>}.] to the next item)."""
    parts = ENTRY_LABEL.split(norm(printed(prov)))
    return {parts[i]: re.split(r"\\end\{description\}", parts[i + 1])[0] for i in range(1, len(parts) - 1, 2)}


def repeat_fails(prov: str, cited: set[str]) -> tuple[list[str], int]:
    """P9. (i) Every table row line parses; (ii) every tag the posted note cites has a full-width entry; (iii) an entry
    whose row's record is not "see below" contains that record. Returns the failures and how many records (iii)
    checked."""
    rows, entries = table_records(prov), full_width_entries(prov)
    fails = [f"P9 the App. G table row of {t} did not parse into cells" for t in TABLE_ROW.findall(printed(prov))
             if t not in rows]
    fails += [f"P9 tag {t} is cited by the posted note or recorded as an added entry, but has no full-width App. G "
              "entry" for t in sorted(cited - set(entries))]
    checked = 0
    for tag in sorted(set(rows) & set(entries)):
        if any(c.lower() == "see below" for c in rows[tag]):
            continue
        checked += 1
        for c in rows[tag]:
            if c not in entries[tag]:
                fails.append(f"P9 App. G entry {tag} does not contain its table row's record cell: {c[:80]!r}")
    return fails, checked


def probe_fails(inv: dict, new: Path, ledger: Path, thin: Counter | None = None,
                head: dict[str, str] | None = None, info: dict | None = None) -> list[str]:
    """Every failure of P0-P8. `thin` is the citation inventory at THIN_BASE (None: P8 is skipped); `head` the records
    files at HEAD (None: D targets are checked in the new tree only). `info`, if given, receives what ran."""
    fails: list[str] = []
    info = {} if info is None else info
    note = closure(new / "main_note.tex")
    recs = closure(new / "main_records.tex")
    if len(recs) <= 1:
        return ["P0 main_records.tex absent or inputs nothing; there is no records closure to probe"]
    ntext = {p.name: printed(p.read_text(errors="replace")) for p in note}
    rtext = {p.name: printed(p.read_text(errors="replace")) for p in recs}
    nall, rall = norm(" ".join(ntext.values())), norm(" ".join(rtext.values()))
    # P1 labels
    defs = Counter(l for d in (ntext, rtext) for t in d.values() for l in re.findall(r"\\label\{([^}]+)\}", t))
    for l in inv["labels"]:
        if defs[l] != 1:
            fails.append(f"P1 label {l} defined {defs[l]} times over note+records (want exactly 1)")
    for l in inv["record_labels"]:
        for n, t in ntext.items():
            if f"\\label{{{l}}}" in t:
                fails.append(f"P1 record label {l} is still defined in the posted note ({n})")
    # P2/P4 tags and paths
    prov = rtext.get("app_provenance.tex", "")
    fails += [f"P2 tag {t} missing from the records' app_provenance.tex" for t in inv["tags"]
              if not re.search(r"\\texttt\{" + re.escape(t) + r"\}", prov)]
    fails += [f"P4 repository path {p} missing from the records closure" for p in inv["repopaths"]
              if f"\\repopath{{{p}}}" not in rall]
    # P3 struck values
    got = Counter(b for t in rtext.values() for b in dead_bodies(t))
    want = Counter(inv["dead"])
    if got - want or want - got:
        fails.append(f"P3 \\dead multiset changed: lost {dict(want - got)}, added {dict(got - want)}")
    leaked = {n: dead_bodies(t) for n, t in ntext.items() if dead_bodies(t)}
    if leaked:
        fails.append(f"P3 the posted note's closure still strikes values: {leaked}")
    # P5 paragraphs
    edited = (redit_accepted(inv, rtext, rall, ledger, fails) | rfix_accepted(inv, rtext, rall, ledger, fails)
              | rrename_accepted(inv, rtext, rall, ledger, fails, new / RENAME_MAPS))
    for p in inv["record_paragraphs"]:
        if p not in rall and p not in edited:
            fails.append(f"P5 RECORD paragraph not verbatim in the records closure: {p[:90]!r}")
        if p in nall:
            fails.append(f"P5 RECORD paragraph still printed in the posted note: {p[:90]!r}")
    for p in short_base(inv):                        # P5s (DN-SHORTPARA): a base short block, as a base paragraph
        if p not in rall and p not in edited:
            fails.append(f"P5 RECORD short block (under 8 words) not verbatim in the records closure: {p[:90]!r}")
    base_short = set(short_base(inv))
    info["short_new"] = sum(1 for n in POST_MOVE_RECORD_FILES for p in short_blocks(rtext.get(n, ""))
                            if p not in base_short)
    fails += heading_order_fails(inv, rtext, ledger, info)   # P5h (DN-HEADORDER)
    rewritten = ledger.read_text() if ledger.exists() else ""
    for p in inv["reader_paragraphs"]:
        h = hashlib.sha256(p.encode()).hexdigest()[:12]
        if p not in nall and h not in rewritten:
            fails.append(f"P5 READER paragraph {h} neither in the note nor in the ledger as REWRITE: {p[:90]!r}")
    # The ledger's listed drops (D: probes), keyed as citation_keys keys them; validated under P7.
    rows = ledger_rows(ledger)
    drops: Counter = Counter()
    adds: Counter = Counter()                        # A: probes (2026-11-22): a citation listed as added since the base
    moves: list[tuple[str, str, str, str]] = []      # (row, from file, to file, key): a citation moved between files
    for rid, probes in rows:
        for pr in probes:
            m = re.match(r"D:([\w.]+)::(.+)$", pr, re.S)
            if m:
                drops[(m.group(1), drop_key(m.group(2)))] += 1
            m = re.match(r"A:([\w.]+)::(.+)$", pr, re.S)
            if m:
                adds[(m.group(1), drop_key(m.group(2)))] += 1
            m = re.match(r"M:([\w.]+)>([\w.]+)::(.+)$", pr, re.S)
            if m:
                moves.append((rid, m.group(1), m.group(2), drop_key(m.group(3))))
    info["drops"], info["adds"] = sum(drops.values()), sum(adds.values())
    # P6 pointers
    tags = set(inv["tags"])
    after = pointers(note, tags, r"\\cite\{" + CITE + r"\}") + pointers(recs, tags, r"\\ref\{app:provenance\}")
    whole_files = set()
    for key, n in inv["g_pointers"].items():
        f, t = key.split("|")
        if t == "(whole)":
            whole_files.add(f)
        elif after[(f, t)] + drops[(f, "tag:" + t)] < n:
            fails.append(f"P6 {f}: {n} pointer(s) to tag {t} before, {after[(f, t)]} after ({CITE} citation in "
                         f"the note, or the same reference in the records) and {drops[(f, 'tag:' + t)]} listed as "
                         "dropped in the ledger")
    for f in sorted(whole_files):
        if (f in ntext and f"\\cite{{{CITE}}}" not in ntext[f] and not any(k[0] == f for k in after)
                and not drops[(f, "(whole)")]):
            fails.append(f"P6 {f}: carried a whole-appendix pointer to App. G and cites {CITE} nowhere after, and the "
                         "ledger lists no (whole) drop for it")
    # P7 ledger probes
    rec_heads = headings([rtext.get(n, "") for n in RECORD_FILES])
    rec_tags = set(g_tags(rtext.get("app_provenance.tex", "")))
    head_heads = headings(list(head.values())) if head is not None else None
    head_tags = set(g_tags(head.get("app_provenance.tex", ""))) if head is not None else None
    info["head"] = head is not None
    for rid, probes in rows:
        if not probes:
            fails.append(f"P7 ledger row {rid} carries no probe")
        for pr in probes:
            m = re.match(r"([NXRDA]):([\w.]+)::(.+)$", pr, re.S) or re.match(r"(M):([\w.]+>[\w.]+)::(.+)$", pr, re.S)
            if not m:
                fails.append(f"P7 ledger row {rid}: malformed probe {pr[:80]!r}")
                continue
            kind, fname, text = m.groups()
            if kind == "M":
                continue                                  # validated with the thinning, below
            if kind in ("D", "A"):                       # a listed drop or addition: its target must exist
                fails += [f"P7 ledger row {rid}: {x}" for x in
                          drop_target_fails(fname, text, ntext, rec_tags, rec_heads, head_tags, head_heads, kind)]
                continue
            pool = rtext if kind == "R" else ntext
            body = norm(pool.get(fname, ""))
            if fname not in pool:
                fails.append(f"P7 ledger row {rid}: {fname} is not in the {'records' if kind == 'R' else 'note'} "
                             "closure")
            elif (kind == "X") == (norm(text) in body):
                fails.append(f"P7 ledger row {rid}: probe {kind}:{fname}::{text[:60]!r} does not hold")
    # P8 the thinning: base citations = printed + listed drops, exactly
    info["thin"] = thin is not None
    if thin is not None:
        now = Counter()
        for (f, key), n in citation_keys(ntext).items():
            # the skeleton moves map new files to the 10-22 base's names; the 2026-11-22 base already has its own names
            now[(SKELETON_FILE_MOVES.get(f, f) if THIN_BASE == THIN_BASE_1022 else f, key)] += n
        # a citation that moved with its passage (M: probe) counts at its new file: the base count moves with it
        thin = Counter(thin)
        for rid, src, dst, key in moves:
            if dst not in ntext:
                fails.append(f"P7 ledger row {rid}: M:{src}>{dst}: {dst} is not in the note closure")
            elif thin[(src, key)] < 1:
                fails.append(f"P8 ledger row {rid}: M:{src}>{dst} moves {key}, but {src} had no such citation at "
                             f"THIN_BASE {THIN_BASE[:8]}")
            else:
                thin[(src, key)] -= 1
                thin[(dst, key)] += 1
        info["thin_base"], info["thin_now"] = sum(thin.values()), sum(now.values())
        for k in sorted(set(thin) | set(drops)):
            f, key = k
            gone = max(thin[k] - now[k], 0)
            if gone > drops[k]:
                fails.append(f"P8 {f}: {thin[k]} citation(s) of {key} at THIN_BASE {THIN_BASE[:8]}, {now[k]} now, "
                             f"and the ledger lists {drops[k]} drop(s): an unlisted drop")
            elif drops[k] > gone:
                fails.append(f"P8 {f}: the ledger lists {drops[k]} drop(s) of {key}, but only {gone} of the "
                             f"{thin[k]} citation(s) at THIN_BASE {THIN_BASE[:8]} are gone")
        # 2026-11-22 (the re-base): the base prints no records citation (DECISION-20261121b), so a citation that comes
        # back is the change to guard. Every citation beyond THIN_BASE's count must be listed as an A: addition, and
        # every listed addition must be printed.
        for k in sorted(set(now) | set(adds)):
            f, key = k
            new_n = max(now[k] - thin[k], 0)
            if new_n > adds[k]:
                fails.append(f"P8 {f}: {now[k]} citation(s) of {key} now, {thin[k]} at THIN_BASE {THIN_BASE[:8]}, and "
                             f"the ledger lists {adds[k]} addition(s): an unlisted addition")
            elif adds[k] > new_n:
                fails.append(f"P8 {f}: the ledger lists {adds[k]} addition(s) of {key}, but only {new_n} citation(s) "
                             f"beyond the {thin[k]} at THIN_BASE {THIN_BASE[:8]} are printed")
    # P9 the App. G rows parse, every cited tag has a numbered entry, and a repeated record stays its row's
    cited = {k[4:] for (_, k) in citation_keys(ntext) if k.startswith("tag:")}
    # an entry the records-move ledger records as added must keep its label, cited or not (director, n2)
    added = set(re.findall(r"Section R1 entry \\texttt\{([a-z0-9-]+)\}", ledger.read_text() if ledger.exists() else ""))
    p9, info["repeats"] = repeat_fails(rtext.get("app_provenance.tex", ""), cited | added)
    info["cited_tags"], info["added_entries"] = len(cited), len(added)
    fails += p9
    return fails


def verdict(fails: list[str], info: dict) -> str:
    """FAIL on any failure; SKIP when P0-P7 are clean but P8 could not run (no THIN_BASE in git: an unlisted heading
    drop would then be guarded by nothing, so the word must not read as PASS); PASS only when every probe ran."""
    return "FAIL" if fails else ("PASS" if info.get("thin") else "SKIP")


def report(inv: dict, fails: list[str], info: dict | None = None) -> str:
    info = info or {}
    thin = (f"; thinning: {info.get('thin_base')} citation keys at {THIN_BASE[:8]}, {info.get('thin_now')} now, "
            f"{info.get('drops', 0)} listed drops, targets checked {'in the tree and at HEAD' if info.get('head') else 'in the tree only (no HEAD)'}"
            if info.get("thin") else f"; P8 SKIP (THIN_BASE {THIN_BASE[:8]} not readable from git here), "
            f"{info.get('drops', 0)} listed drops checked in the tree only")
    return (f"RECORDS-MOVE :: {verdict(fails, info)} ({len(inv['labels'])} labels, {len(inv['tags'])} "
            f"tags, {len(inv['dead'])} struck bodies, {len(inv['repopaths'])} paths, {len(inv['record_paragraphs'])} "
            f"record and {len(inv['reader_paragraphs'])} reader paragraphs, {sum(inv['g_pointers'].values())} App. G "
            f"pointers{thin}; P9: entries required for {info.get('cited_tags', 0)} cited tags and "
            f"{info.get('added_entries', 0)} added entries, {info.get('repeats', 0)} repeated records checked; "
            f"P5s: {len(short_base(inv))} base short blocks, {info.get('short_new', 0)} new since the base (counted); "
            f"P5h: {len(base_headings(inv))} base headings, {info.get('head_placed', 0)} placed; "
            f"{len(fails)} failure(s))")


def probe(base: Path, new: Path, ledger: Path) -> int:
    inv = load_base(base)
    info: dict = {}
    fails = probe_fails(inv, new, ledger, thin_base_citations(new), records_at_head(new), info)
    for f in fails:
        print("  FAIL " + f)
    print(report(inv, fails, info))
    # SKIP exits 0, as RECORDS-PIN's SKIP does: outside the canonical checkout (a build copy, an export) the probe
    # cannot read THIN_BASE, and build_all.sh's scratch builds must not fail for that. The verdict word says SKIP.
    return 1 if fails else 0


# ---------------------------------------------------------------------------------------------------------------
# The pin of the NoteRecords2026 citation (plan commit 3).

import os
import subprocess

PIN_URL_RE = re.compile(r"github\.com/josephbaileyy/MINERvA-OmniFold/(?:tree|blob)/([0-9A-Za-z._/-]+?)/docs/analysis-note")
SHA_RE = re.compile(r"[0-9a-f]{40}")
RECORD_FILES = ("app_provenance.tex", "app_history.tex", "app_release_records.tex", "app_codebase_records.tex",
                "main_records.tex", "records_noteapp_statmethods.tex", "records_noteapp_supplementary.tex")
REQUIRED_AT_PIN = ("app_provenance.tex", "app_history.tex")
HEADING_RE = re.compile(r"\\(?:section|subsection|subsubsection|paragraph)\*?\{")


def git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    """git in `cwd` with every GIT_* variable removed, so an inherited GIT_DIR cannot point the check elsewhere."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        return subprocess.run(["git", *args], cwd=str(cwd), env=env, capture_output=True, text=True)
    except FileNotFoundError:
        return subprocess.CompletedProcess(["git", *args], 127, "", "git not found")


def bib_pin(note: Path) -> tuple[str | None, str]:
    """(ref named by NoteRecords2026's URL, the entry text) from technote.bib."""
    bib = (note / "technote.bib").read_text(errors="replace")
    m = re.search(r"@misc\{NoteRecords2026,(.*?)\n\}", bib, re.S)
    if not m:
        return None, ""
    u = PIN_URL_RE.search(m.group(1))
    return (u.group(1) if u else None), m.group(1)


def mask_math(text: str) -> str:
    """Each $...$ becomes one opaque word, so commas and backslashes inside math neither end nor alter a phrase."""
    return re.sub(r"\$([^$]*)\$", lambda m: " m" + hashlib.sha1(re.sub(r"\s+", "", m.group(1)).encode()).hexdigest()[:10] + " ",
                  text)


def plain(text: str) -> str:
    """Heading or phrase text compared as words: math masked, \\texttt{x} -> x, other commands and braces dropped."""
    t = mask_math(text)
    t = re.sub(r"\\texttt\{([^{}]*)\}", r"\1", t)
    t = re.sub(r"\\[A-Za-z]+\*?", " ", t)
    t = re.sub(r"[{}~]", " ", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def plain_case(text: str) -> str:
    """plain() without the lower-casing: a heading the note quotes verbatim is compared with its capitals."""
    t = mask_math(text)
    t = re.sub(r"\\texttt\{([^{}]*)\}", r"\1", t)
    t = re.sub(r"\\[A-Za-z]+\*?", " ", t)
    t = re.sub(r"[{}~]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def verbatim_headings(text: str) -> list[str]:
    """Every capitalized phrase printed right after ", " following a NoteRecords2026 citation (`text` is printed
    text). claims_in_text reads only lowercase phrases (", superseded values: retired material"); a capitalized one
    is a records heading quoted whole (#3, the former Appendices A and C), so the pin compares it with the full
    headings, not with words of one. Returns the phrase windows (plain_case, 300 characters), one per citation."""
    t = norm(text)
    out = []
    for m in re.finditer(r"\\cite\{NoteRecords2026\}", t):
        rest = t[m.end():m.end() + 300]
        if rest.startswith(", ") and rest[2:3].isupper():
            out.append(plain_case(rest[2:]))
    return out


def verbatim_heading_fault(window: str, heads: list[str]) -> str:
    """'' when `window` starts with a whole heading of `heads` followed by , . ; ) or the end -- or by " and " and
    another capitalized phrase that passes the same test; else the words that matched no heading."""
    hs = sorted({plain_case(h) for h in heads if h}, key=len, reverse=True)
    w = window
    while True:
        h = next((h for h in hs if w.startswith(h) and (len(w) == len(h) or w[len(h)] in ",.;)" or
                                                          w[len(h):].startswith(" and "))), None)
        if h is None:
            return re.split(r"[,.;)]| and (?=[A-Z])", w)[0]
        w = w[len(h):]
        if w.startswith(" and ") and w[5:6].isupper():
            w = w[5:]
            continue
        return ""


def headings(texts: list[str]) -> list[str]:
    out = []
    for text in texts:
        t = printed(text)
        for m in HEADING_RE.finditer(t):
            depth, j = 1, m.end()
            while j < len(t) and depth:
                depth += {"{": 1, "}": -1}.get(t[j], 0)
                j += 1
            out.append(plain(t[m.end():j - 1]))
    return out


def headings_case(texts: list[str]) -> list[str]:
    """headings() with the capitals kept (for verbatim_heading_fault)."""
    out = []
    for text in texts:
        t = printed(text)
        for m in HEADING_RE.finditer(t):
            depth, j = 1, m.end()
            while j < len(t) and depth:
                depth += {"{": 1, "}": -1}.get(t[j], 0)
                j += 1
            out.append(plain_case(t[m.end():j - 1]).rstrip(". "))  # a paragraph heading ends with its period
    return out


def claims_in_text(text: str) -> list[tuple[list[str], list[str]]]:
    """(tags, heading parts) for every NoteRecords2026 citation printed in `text` (comments already stripped)."""
    out = []
    t = norm(text)
    for m in re.finditer(r"\\cite\{NoteRecords2026\}", t):
        rest = t[m.end():m.end() + 300]
        win = rest[:min([x for x in (rest.find(")"), rest.find(". ")) if x >= 0] or [len(rest)])]
        tags = re.findall(r"\\(?:texttt|recentry)\{([a-z0-9-]+)\}", win)
        parts: list[str] = []
        if rest.startswith(", "):
            phrase = mask_math(rest[2:])
            phrase = re.split(r"\)|;|,|\. |\\\\|\\texttt|\\recentry", phrase)[0]
            phrase = re.sub(r"\s+and\s*$", "", phrase).strip()
            if phrase and phrase[0].islower() and not phrase.startswith("which"):
                parts = [plain(x) for x in phrase.split(": ") if plain(x)]
        out.append((tags, parts))
    return out


def cited_claims(note: Path) -> list[tuple[str, list[str], list[str]]]:
    """(file, tags, heading parts) for every NoteRecords2026 citation printed in the posted note's closure."""
    return [(f.name, tags, parts) for f in closure(note / "main_note.tex")
            for tags, parts in claims_in_text(printed(f.read_text(errors="replace")))]


# ---------------------------------------------------------------------------------------------------------------
# The thinning (DECISION-20261022-joseph-note-records-refs-and-stop.md item 1): listed drops and the THIN_BASE count.

def citation_keys(texts: dict[str, str]) -> Counter:
    """(file, key) counts over {file name: printed text}: one key per tag (tag:<t>), one per heading named
    (head:<parts joined by ': '>), and (whole) for a citation that names neither."""
    c: Counter = Counter()
    for name, text in texts.items():
        for tags, parts in claims_in_text(text):
            keys = [f"tag:{x}" for x in tags] + ([f"head:{': '.join(parts)}"] if parts else [])
            for k in keys or ["(whole)"]:
                c[(name, k)] += 1
    return c


def drop_key(text: str) -> str:
    """The key of a D: probe's target: \\texttt{tag} -> tag:tag, (whole) -> (whole), else heading words."""
    text = norm(text)
    m = re.fullmatch(r"\\texttt\{([a-z0-9-]+)\}", text)
    if m:
        return "tag:" + m.group(1)
    if text == "(whole)":
        return "(whole)"
    return "head:" + ": ".join(plain(x) for x in mask_math(text).split(": ") if plain(x))


def drop_target_fails(fname: str, text: str, ntext: dict[str, str], rec_tags: set[str], rec_heads: list[str],
                      head_tags: set[str] | None, head_heads: list[str] | None, kind: str = "D") -> list[str]:
    """Why a listed drop D:<fname>::<text> is invalid: its file is not a posted file, or its target is missing from
    the records sources of the new tree or (when known) of HEAD."""
    out = []
    if fname not in ntext:
        out.append(f"{kind}:{fname}: {fname} is not in the posted note's closure")
    key = drop_key(text)
    where = [("the new tree", rec_tags, rec_heads)] + ([("HEAD", head_tags, head_heads)] if head_tags is not None else [])
    for label, tags, heads in where:
        if key.startswith("tag:"):
            if key[4:] not in tags:
                out.append(f"{kind}:{fname}::{text}: tag {key[4:]} is not a tag of app_provenance.tex in {label}, so the "
                           "listed citation's record would be unreachable")
        elif key.startswith("head:"):
            for part in key[5:].split(": "):
                if not part or not any(part in h for h in heads):
                    out.append(f"{kind}:{fname}::{text}: {part!r} is no heading's words in the records files in {label}")
        elif key != "(whole)":
            out.append(f"{kind}:{fname}::{text}: unreadable target")
    return out


def _repo_note(new: Path) -> Path | None:
    """The canonical checkout's top level when `new` is its docs/analysis-note, else None."""
    top = git(new.resolve(), "rev-parse", "--show-toplevel")
    if top.returncode != 0:
        return None
    toplevel = Path(top.stdout.strip()).resolve()
    return toplevel if toplevel / "docs" / "analysis-note" == new.resolve() else None


def records_at_head(new: Path) -> dict[str, str] | None:
    """The records files at HEAD, or None outside the canonical checkout."""
    top = _repo_note(new)
    if top is None:
        return None
    out = {}
    for name in RECORD_FILES:
        shown = git(top, "show", f"HEAD:docs/analysis-note/{name}")
        if shown.returncode == 0:
            out[name] = shown.stdout
    return out


def thin_base_citations(new: Path) -> Counter | None:
    """citation_keys of the posted note's closure at THIN_BASE, read from git; None where THIN_BASE is not readable."""
    top = _repo_note(new)
    if top is None or git(top, "cat-file", "-e", THIN_BASE + "^{commit}").returncode != 0:
        return None
    texts: dict[str, str] = {}

    def walk(name: str) -> None:
        if name in texts:
            return
        shown = git(top, "show", f"{THIN_BASE}:docs/analysis-note/{name}")
        if shown.returncode != 0:
            return
        texts[name] = printed(shown.stdout)
        for inc in re.findall(r"\\(?:input|include)\{([^}]+)\}", texts[name]):
            walk(inc if inc.endswith(".tex") else inc + ".tex")
    walk("main_note.tex")
    return citation_keys(texts) if texts else None


# ---------------------------------------------------------------------------------------------------------------
# N2-1 (director rulings 2026-10-26): the posted note cites a records entry by its number, R1.<n>, through
# \recentry{<tag>}. The numbers are GENERATED from app_provenance.tex into records_entry_numbers.tex, which preamble.tex
# inputs, so the posted note never reads the records build. The counting rule is the label hook's in main_records.tex:
# every full-width item \item[\texttt{<tag>}.] of app_provenance.tex, in file order, numbered within the records
# section that app_provenance.tex opens.

ENTRY_FILE = "records_entry_numbers.tex"
ENTRY_DEF = re.compile(r"\\@namedef\{recentry@([a-z0-9-]+)\}\{([^}]*)\}")
RECLABEL = re.compile(r"\\newlabel\{rec:([a-z0-9-]+)\}\{\{([^}]*)\}")


def records_section(main_records: str) -> int:
    """The number of the records section that app_provenance.tex opens: one more than the \\section commands that
    main_records.tex prints before it inputs app_provenance (app_provenance.tex begins with its \\section)."""
    text = printed(main_records)
    i = text.find("\\input{app_provenance}")
    return 1 + len(re.findall(r"\\section\{", text[:i if i >= 0 else 0]))


def entry_numbers(prov: str, section: int) -> dict[str, str]:
    """tag -> "R<section>.<n>", in the label hook's order."""
    out: dict[str, str] = {}
    for n, tag in enumerate(ENTRY_LABEL.findall(norm(printed(prov))), 1):
        out.setdefault(tag, f"R{section}.{n}")
    return out


def render_entry_numbers(numbers: dict[str, str]) -> str:
    lines = ["% GENERATED by `python3 check_note_records.py entry-numbers` from app_provenance.tex; never edit by hand.",
             "% The number of every full-width records entry, as main_records.tex's label hook numbers it, so the",
             "% posted note can cite an entry as \\recentry{<tag>} without reading the records build.",
             "% `entry-numbers --check` fails if this file is stale; `entry-numbers --check-aux` (build_all.sh, after",
             "% the records build) fails if a number differs from main_records.aux.",
             "\\makeatletter",
             "\\providecommand{\\recentry}[1]{\\@ifundefined{recentry@#1}{\\PackageError{records_entry_numbers}{no",
             "  records entry is numbered for the tag #1}{Regenerate with check_note_records.py entry-numbers.}}%",
             "  {\\@nameuse{recentry@#1}}}"]
    lines += [f"\\@namedef{{recentry@{t}}}{{{n}}}" for t, n in numbers.items()]
    return "\n".join(lines + ["\\makeatother", ""])


def generated_entry_numbers(note: Path) -> str:
    return render_entry_numbers(entry_numbers((note / "app_provenance.tex").read_text(errors="replace"),
                                              records_section((note / "main_records.tex").read_text(errors="replace"))))


def posted_entry_numbers(note: Path) -> dict[str, str]:
    f = note / ENTRY_FILE
    return dict(ENTRY_DEF.findall(f.read_text())) if f.exists() else {}


def entry_numbers_cmd(note: Path, mode: str) -> int:
    fresh = generated_entry_numbers(note)
    target = note / ENTRY_FILE
    if mode == "write":
        target.write_text(fresh)
        print(f"ENTRY-NUMBERS :: wrote {ENTRY_FILE} ({len(ENTRY_DEF.findall(fresh))} entries)")
        return 0
    if mode == "check":
        ok = target.exists() and target.read_text() == fresh
        print(f"ENTRY-NUMBERS :: {'PASS' if ok else 'FAIL'} ({ENTRY_FILE} "
              f"{'equals a fresh generation' if ok else 'is missing or stale: run check_note_records.py entry-numbers'}"
              f"; {len(ENTRY_DEF.findall(fresh))} entries)")
        return 0 if ok else 1
    aux = note / "main_records.aux"
    if not aux.exists():
        print("ENTRY-NUMBERS-AUX :: FAIL (main_records.aux is missing: run after the records build)")
        return 1
    built, posted = dict(RECLABEL.findall(aux.read_text(errors="replace"))), posted_entry_numbers(note)
    bad = [f"{t}: posted {posted.get(t)!r}, records {built.get(t)!r}" for t in sorted(set(built) | set(posted))
           if built.get(t) != posted.get(t)]
    for b in bad:
        print("  FAIL " + b)
    print(f"ENTRY-NUMBERS-AUX :: {'PASS' if not bad else 'FAIL'} ({len(posted)} posted numbers, {len(built)} "
          f"records labels; {len(bad)} mismatch(es))")
    return 1 if bad else 0


def entry_numbers_self_test(note: Path) -> int:
    """A stale numbers file fails --check; a records label that differs fails --check-aux; and, where pdflatex is
    installed, the generator and main_records.tex's label hook agree on a fixture with a \\shortstack row and an item
    whose label has no final period (the two cases the review of the records commit found)."""
    failures, done, skipped = [], [], []
    hook = re.search(r"\\newcounter\{recentry\}.*?\\textbf\{\\therecentry\}\\enspace #1\}",
                     (note / "main_records.tex").read_text(), re.S)
    fixture_prov = ("\\section{Provenance}\n{\\small\\begin{longtable}{@{}lll@{}}\n"
                    "\\texttt{tag-a} & \\shortstack[l]{x,\\\\ y} & see below \\\\\n\\end{longtable}}\n"
                    "\\begin{description}[leftmargin=0pt]\n  \\item[\\texttt{tag-a}.] A.\n"
                    "  \\item[\\texttt{tag-b}] B, no final period.\n\\end{description}\n"
                    "\\begin{description}[leftmargin=0pt]\n  \\item[\\texttt{tag-c}.] C.\n\\end{description}\n")
    fixture_main = ("\\section{Front}\n\\input{app_provenance}\n")
    with tempfile.TemporaryDirectory() as d:
        w = Path(d)
        (w / "app_provenance.tex").write_text(fixture_prov)
        (w / "main_records.tex").write_text(fixture_main)
        gen = entry_numbers(fixture_prov, records_section(fixture_main))
        if gen != {"tag-a": "R2.1", "tag-b": "R2.2", "tag-c": "R2.3"}:
            failures.append(f"generator on the fixture gave {gen}")
        else:
            done.append("generator numbers the fixture R2.1-R2.3")
        (w / ENTRY_FILE).write_text(generated_entry_numbers(w))
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            fresh_ok = entry_numbers_cmd(w, "check") == 0
            (w / ENTRY_FILE).write_text((w / ENTRY_FILE).read_text().replace("{R2.2}", "{R2.3}"))
            stale_fails = entry_numbers_cmd(w, "check") == 1
            (w / ENTRY_FILE).write_text(generated_entry_numbers(w))
            (w / "main_records.aux").write_text("\\newlabel{rec:tag-a}{{R2.1}{1}}\n\\newlabel{rec:tag-b}{{R2.3}{1}}\n"
                                                "\\newlabel{rec:tag-c}{{R2.3}{1}}\n")
            aux_fails = entry_numbers_cmd(w, "check-aux") == 1
        for ok, what in ((fresh_ok, "a fresh file passes --check"), (stale_fails, "a stale file fails --check"),
                         (aux_fails, "a records label that differs fails --check-aux")):
            (done if ok else failures).append(what if ok else f"NOT: {what}")
        if hook is None:
            failures.append("main_records.tex has no label hook to test")
        elif shutil.which("pdflatex") is None:
            skipped.append("the LaTeX agreement test: pdflatex is not installed (it runs in build_all.sh)")
        else:
            (w / "t.tex").write_text("\\documentclass{article}\\usepackage{enumitem}\\usepackage{longtable}\n"
                                     "\\renewcommand{\\thesection}{R\\arabic{section}}\n" + hook.group(0) +
                                     "\n\\begin{document}\n\\section{Front}\n\\begingroup\n"
                                     "\\setlist[description]{format=\\recentrylabel}\n\\input{app_provenance}\n"
                                     "\\endgroup\n\\end{document}\n")
            run = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "t.tex"], cwd=w,
                                 capture_output=True, text=True)
            built = dict(RECLABEL.findall((w / "t.aux").read_text())) if (w / "t.aux").exists() else {}
            if run.returncode == 0 and built == gen:
                done.append("the label hook, built with pdflatex, numbers the fixture as the generator does")
            else:
                failures.append(f"label hook and generator disagree: hook {built}, generator {gen} (rc {run.returncode})")
    for x in done:
        print("  ok     " + x)
    for x in skipped:
        print("  SKIP   " + x)
    for f in failures:
        print("  FAIL " + f)
    print(f"ENTRY-NUMBERS SELF-TEST :: {'PASS' if not failures else 'FAIL'} ({len(done)} checks as expected"
          f"{f', {len(skipped)} skipped' if skipped else ''})")
    return 1 if failures else 0


def pin_check(note: Path) -> tuple[str, list[str]]:
    """("PASS" | "FAIL" | "SKIP", messages)."""
    note = note.resolve()
    top = git(note, "rev-parse", "--show-toplevel")
    if top.returncode != 0:
        return "SKIP", [f"{note} is not in a git checkout (an export or a scratch copy); enforced by the canonical build"]
    toplevel = Path(top.stdout.strip()).resolve()
    if toplevel / "docs" / "analysis-note" != note:
        return "SKIP", [f"{note} is not <repo>/docs/analysis-note of its checkout {toplevel} (the standalone note "
                        "repository); enforced by the canonical build"]
    fails: list[str] = []
    ref, entry = bib_pin(note)
    if not entry:
        return "FAIL", ["Q1 technote.bib has no @misc{NoteRecords2026} entry"]
    if ref is None or not SHA_RE.fullmatch(ref):
        return "FAIL", [f"Q1 NoteRecords2026 names {ref!r}, not a full 40-hex commit sha: a branch moves, so the "
                        "citation would not identify the records the note cites"]
    if git(note, "cat-file", "-e", ref + "^{commit}").returncode != 0:
        return "FAIL", [f"Q2 pinned commit {ref} is not in this clone (a shallow or partial clone cannot verify it)"]
    anc = git(note, "merge-base", "--is-ancestor", ref, "HEAD")
    if anc.returncode == 1:
        fails.append(f"Q2 pinned commit {ref} is not an ancestor of HEAD: a rebase or an unmerged branch can lose it")
    elif anc.returncode != 0:
        fails.append(f"Q2 cannot decide whether {ref} is an ancestor of HEAD: {anc.stderr.strip()}")
    at_pin = {}
    for name in RECORD_FILES:
        shown = git(note, "show", f"{ref}:docs/analysis-note/{name}")
        if shown.returncode == 0:
            at_pin[name] = shown.stdout
        elif name in REQUIRED_AT_PIN:
            fails.append(f"Q3 docs/analysis-note/{name} does not exist at {ref}")
    tags = set(g_tags(at_pin.get("app_provenance.tex", "")))
    heads = headings(list(at_pin.values()))
    # N2-1: the number a \recentry{<tag>} prints (records_entry_numbers.tex) must be the tag's number at the pin,
    # generated from the pinned app_provenance.tex and main_records.tex, not from the working tree.
    pin_numbers = entry_numbers(at_pin.get("app_provenance.tex", ""), records_section(at_pin.get("main_records.tex", "")))
    posted = posted_entry_numbers(note)
    n_numbered = 0
    for f in closure(note / "main_note.tex"):
        for tag in re.findall(r"\\recentry\{([a-z0-9-]+)\}", printed(f.read_text(errors="replace"))):
            n_numbered += 1
            if posted.get(tag) != pin_numbers.get(tag):
                fails.append(f"Q3 {f.name} cites {tag} as {posted.get(tag)!r}, but at the pin {ref[:12]} its records "
                             f"entry is numbered {pin_numbers.get(tag)!r}")
    claims = cited_claims(note)
    n_tags = n_parts = 0
    for fname, ctags, parts in claims:
        for tag in ctags:
            n_tags += 1
            if tag not in tags:
                fails.append(f"Q3 {fname} cites tag {tag} with NoteRecords2026, but app_provenance.tex at {ref[:12]} "
                             "has no such tag")
        for part in parts:
            n_parts += 1
            if not any(part in h for h in heads):
                fails.append(f"Q4 {fname} names {part!r} after NoteRecords2026, which is no heading's words in the "
                             f"records at {ref[:12]}")
    # Q4, capitalized: a heading quoted whole after the citation must be a whole heading at the pin, capitals and all.
    heads_case = headings_case(list(at_pin.values()))
    for f in closure(note / "main_note.tex"):
        for window in verbatim_headings(printed(f.read_text(errors="replace"))):
            n_parts += 1
            bad = verbatim_heading_fault(window, heads_case)
            if bad:
                fails.append(f"Q4 {f.name} names {bad!r} after NoteRecords2026, which is no whole heading of the "
                             f"records at {ref[:12]}")
    # DECISION-20261121b (Joseph dropped the note-to-records pointers): a note that cites NoteRecords2026 nowhere is
    # allowed; the pin then checks only the bib entry (Q1, Q2) and the records files at the pin (Q3 file existence).
    summary = (f"{len(claims)} citations, {n_tags} tag ({n_numbered} by number) and {n_parts} heading references, "
               f"pinned to {ref}, "
               f"{len(tags)} tags, {len(pin_numbers)} numbered entries and {len(heads)} headings at the pin")
    return ("FAIL" if fails else "PASS"), fails + [summary]


def pin(note: Path) -> int:
    status, msgs = pin_check(note)
    for msg in msgs[:-1] if status != "SKIP" else []:
        print("  FAIL " + msg)
    print(f"RECORDS-PIN :: {status} -- {msgs[-1]}")
    return 1 if status == "FAIL" else 0


def pin_self_test() -> int:
    """A synthetic repository: a good pin passes; Q1-Q4 each fire; the standalone and no-git layouts skip."""
    failures, fired = [], 0
    prov = ("\\section{Provenance}\n\\label{app:provenance}\n{\\small\\begin{longtable}{@{}ll@{}}\n"
            "\\texttt{tag-a} & see below \\\\\n\\end{longtable}}\n"
            "\\begin{description}\n  \\item[\\texttt{tag-b}.] A record.\n\\end{description}\n")
    hist = ("\\section{Superseded values and withdrawn results}\n\\label{app:history}\n"
            "\\subsection{Struck values}\n\\subsubsection{The earlier direct $(\\Eavail,W)$ block sum}\nText.\n")
    good_body = ("Text (Ref.~\\cite{NoteRecords2026}, \\texttt{tag-a}) and (Ref.~\\cite{NoteRecords2026}, superseded "
                 "values: struck values) and (Ref.~\\cite{NoteRecords2026}, superseded values: the earlier direct "
                 "$(\\Eavail, W)$ block sum).\n")

    def bib(ref: str) -> str:
        return ("@misc{NoteRecords2026,\n  title = {{Records}},\n  howpublished = {\\url{https://github.com/josephbaileyy/"
                f"MINERvA-OmniFold/tree/{ref}/docs/analysis-note}}}}\n}}\n")

    with tempfile.TemporaryDirectory() as d:
        repo = Path(d) / "repo"
        note = repo / "docs" / "analysis-note"
        note.mkdir(parents=True)
        g = lambda *a: git(repo, "-c", "user.name=pin-self-test", "-c", "user.email=pin@self.test.invalid", *a)
        if g("init", "-q").returncode != 0:
            print("RECORDS-PIN SELF-TEST :: FAIL (git init failed: git is required)")
            return 1
        (note / "app_provenance.tex").write_text(prov)
        (note / "app_history.tex").write_text(hist)
        (note / "records_noteapp_statmethods.tex").write_text(
            "\\subsection{Bias, prior dependence, and numerical stability}\nText.\n"
            "\\paragraph{Conditions on the decisions.} Text.\n")
        (note / "main_note.tex").write_text("\\documentclass{article}\n\\begin{document}\n\\input{sec_a}\n\\end{document}\n")
        (note / "sec_a.tex").write_text(good_body)
        (note / "technote.bib").write_text(bib("main"))

        def commit(parent: str | None) -> str:
            g("add", "-A")
            tree = g("write-tree").stdout.strip()
            args = ["commit-tree", tree, "-m", "pin self-test"] + (["-p", parent] if parent else [])
            return g(*args).stdout.strip()
        a = commit(None)
        g("update-ref", "HEAD", a)
        (note / "technote.bib").write_text(bib(a))
        b = commit(a)
        g("update-ref", "HEAD", b)
        side = commit(None)                     # same tree, no parent: never an ancestor of HEAD

        def case(name: str, want: str, bib_ref: str, body: str = good_body) -> None:
            nonlocal fired
            (note / "technote.bib").write_text(bib(bib_ref))
            (note / "sec_a.tex").write_text(body)
            status, msgs = pin_check(note)
            ok = (status == want == "PASS") or (status == want == "SKIP") or (
                status == "FAIL" and want not in ("PASS", "SKIP") and any(x.startswith(want) for x in msgs))
            if ok:
                fired += 1
                print(f"  {'fired ' if want not in ('PASS', 'SKIP') else 'ok    '} {name:42} -> {status}: {msgs[0][:90]}")
            else:
                failures.append(f"{name}: expected {want}, got {status}: {msgs[:2]}")

        case("good pin passes", "PASS", a)
        case("branch name instead of a sha (tree/main)", "Q1", "main")
        case("non-ancestor sha", "Q2 pinned commit", side)
        case("unknown sha", "Q2 pinned commit", "0" * 40)
        case("pin lacking a cited tag", "Q3 sec_a.tex cites tag tag-c", a,
             good_body + "Also (Ref.~\\cite{NoteRecords2026}, \\texttt{tag-c}).\n")
        case("heading the records do not have", "Q4 sec_a.tex names 'retired material'", a,
             good_body + "Also (Ref.~\\cite{NoteRecords2026}, superseded values: retired material).\n")
        whole = ("See the records companion~\\cite{NoteRecords2026}, Bias, prior dependence, and numerical stability, "
                 "and the records companion~\\cite{NoteRecords2026}, Conditions on the decisions and Bias, prior "
                 "dependence, and numerical stability.\n")
        case("whole capitalized headings pass", "PASS", a, good_body + whole)
        case("capitalized heading, one word changed", "Q4 sec_a.tex names 'Conditions on the tests'", a,
             good_body + whole.replace("Conditions on the decisions", "Conditions on the tests"))
        case("capitalized heading the records lack", "Q4 sec_a.tex names 'Further supplementary figures'", a,
             good_body + "See the records companion~\\cite{NoteRecords2026}, Further supplementary figures.\n")
        case("no citation at all passes (DECISION-20261121b)", "PASS", a, "No citation.\n")
        # N2-1: tag-b is entry R1.1 at the pin a. A consistent numbers file passes; an entry inserted before it after
        # the pin, with the numbers file regenerated from the working tree, makes the posted number differ.
        (note / "records_entry_numbers.tex").write_text(render_entry_numbers({"tag-b": "R1.1"}))
        case("number cited as at the pin passes", "PASS", a,
             good_body + "And (Ref.~\\cite{NoteRecords2026}, \\recentry{tag-b}).\n")
        (note / "app_provenance.tex").write_text(prov.replace("  \\item[\\texttt{tag-b}.]",
                                                                "  \\item[\\texttt{tag-z}.] New.\n  \\item[\\texttt{tag-b}.]"))
        (note / "records_entry_numbers.tex").write_text(generated_entry_numbers(note) if (note / "main_records.tex").exists()
                                                        else render_entry_numbers(entry_numbers(
                                                            (note / "app_provenance.tex").read_text(), 1)))
        case("entry renumbered after the pin", "Q3 sec_a.tex cites tag-b as 'R1.2'", a,
             good_body + "And (Ref.~\\cite{NoteRecords2026}, \\recentry{tag-b}).\n")
        (note / "app_provenance.tex").write_text(prov)
        (note / "records_entry_numbers.tex").unlink()
        # The standalone note repository: this directory is the top level of its own checkout.
        standalone = Path(d) / "standalone"
        shutil.copytree(note, standalone)
        git(standalone, "init", "-q")
        status, msgs = pin_check(standalone)
        if status == "SKIP":
            fired += 1
            print(f"  ok     {'standalone note repository skips':42} -> SKIP: {msgs[0][:90]}")
        else:
            failures.append(f"standalone layout: expected SKIP, got {status}: {msgs[:2]}")
        plain_copy = Path(d) / "export" / "docs" / "analysis-note"
        shutil.copytree(note, plain_copy)
        status, msgs = pin_check(plain_copy)
        if status == "SKIP":
            fired += 1
            print(f"  ok     {'copy outside any git checkout skips':42} -> SKIP: {msgs[0][:90]}")
        else:
            failures.append(f"no-git layout: expected SKIP, got {status}: {msgs[:2]}")
    for f in failures:
        print("  FAIL " + f)
    print(f"RECORDS-PIN SELF-TEST :: {'PASS' if not failures and fired == 14 else 'FAIL'} ({fired} of 14 cases as expected: a good pin "
          "passes; a branch, a non-ancestor, an unknown sha, a missing tag and a missing heading fail; whole capitalized "
          "headings pass and a one-word change or an absent capitalized heading fails; a note with no citation passes; "
          "a number cited as at the pin passes and an entry renumbered after the pin fails; "
          "the standalone and no-git layouts skip)")
    return 1 if failures else 0


# ---------------------------------------------------------------------------------------------------------------
# Self-test: silent on the delivered move, and each planted defect fires its own probe.

def _drop_paragraph(path: Path, head: str) -> None:
    t = path.read_text()
    i = t.index(head)
    j = t.find("\n\n", i)
    path.write_text(t[:i] + t[j if j >= 0 else len(t):])


_R_ANCHOR = r"\paragraph{From \S\ref{sec:invert}, rank deficiency"  # app_history.tex: a record paragraph
_R_POINTER = _R_ANCHOR.replace("sec:invert", "sec:chisq")


_RF_AUTH = "DECISION-20261027-joseph-absence-audit-items-3-4.md"
_RF_NEW = _R_ANCHOR.replace("rank deficiency", "rank loss")


def _rfix_row(inv: dict, new: str, anchor: str = _R_ANCHOR, old_digest: str | None = None,
              authority: str = _RF_AUTH) -> str:
    """A planted R-FIX row for the base record paragraph holding `anchor`, corrected to hold `new` instead."""
    hits = [p for p in inv["record_paragraphs"] if anchor in p]
    if len(hits) != 1:
        raise SystemExit(f"self-test plant: {anchor!r} is in {len(hits)} base RECORD paragraphs, not 1")
    old = hits[0]
    return (f"| R-FIX-90 | {old_digest or digest(old)} | {digest(old.replace(anchor, new))} | planted | "
            f"{authority} |")


def _redit_row(inv: dict, new: str, anchor: str = _R_ANCHOR, old_digest: str | None = None) -> str:
    """A planted R-EDIT row for the base record paragraph holding `anchor`, edited to hold `new` instead."""
    hits = [p for p in inv["record_paragraphs"] if anchor in p]
    if len(hits) != 1:
        raise SystemExit(f"self-test plant: {anchor!r} is in {len(hits)} base RECORD paragraphs, not 1")
    old = hits[0]
    return (f"| R-EDIT-90 | {old_digest or digest(old)} | {digest(old.replace(anchor, new))} | planted | "
            "self-test |")



_RR_AUTH = "DECISION-20261127-joseph-note-symbols-records-rename-orphans.md"


def _rr_edit(new_anchor: str, map_lines: list[tuple[str, int, str, str]]):
    """A plant edit: the rank paragraph's anchor becomes `new_anchor`, and the copy's map file gains `map_lines`."""
    def edit(p: Path) -> None:
        p.write_text(p.read_text().replace(_R_ANCHOR, new_anchor, 1))
        with (p.parent / RENAME_MAPS).open("a") as fh:
            for mid, order, old, new in map_lines:
                fh.write(f"{mid}\t{order}\t{old}\t{new}\t{_RR_AUTH} sec. 5 (self-test)\n")
    return edit


def _rrename_row(inv: dict, new_anchor: str, map_id: str = "T-90", authority: str = _RR_AUTH) -> str:
    """A planted R-RENAME row for the base rank paragraph, whose anchor now reads `new_anchor`."""
    hits = [p for p in inv["record_paragraphs"] if _R_ANCHOR in p]
    if len(hits) != 1:
        raise SystemExit(f"self-test plant: {_R_ANCHOR!r} is in {len(hits)} base RECORD paragraphs, not 1")
    old = hits[0]
    return (f"| R-RENAME-90 | {digest(old)} | {digest(old.replace(_R_ANCHOR, new_anchor))} | {map_id} | "
            f"{authority} |")


_RR_NEW = _R_ANCHOR.replace("rank deficiency", "rank shortfall")
# "rank deficiency at" occurs once in the paragraph (the map replaces every occurrence; the anchor edit only one)
_RR_ONE = [("T-90", 1, "rank deficiency at", "rank shortfall at")]
_RR_TWO = [("T-90", 1, "rank deficiency at", "rank loss at"), ("T-90", 2, "rank loss at", "rank gap at")]
# the map application's mutant: the entries applied in reverse order; the out-of-order plant must kill it
RENAME_MUTANT_PLANT = "R-RENAME map applied out of order"
# VEW-ROW-P5-1221: an R-FIX that supersedes an R-RENAME. The fixed anchors: renamed and then fixed beyond the map
# (control); fixed back to the old words (reverts); fixed to neither word (drops the new words); both words print.
_RRF_NEW = _RR_NEW.replace("From", "Since")
_RRF_REVERT = _R_ANCHOR.replace("From", "Since")
_RRF_DROP = _R_ANCHOR.replace("rank deficiency", "rank gap")   # the anchor ends at "deficiency"; " at" follows it
_RRF_BOTH = _RR_NEW.replace("rank shortfall", "rank deficiency at, now rank shortfall")
# each plant must change its source text: a no-op plant would quietly become another test (VEW-ROW-P5-GUARD-R2-1221)
for _plant, _src in ((_RR_NEW, _R_ANCHOR), (_RRF_NEW, _RR_NEW), (_RRF_REVERT, _R_ANCHOR), (_RRF_DROP, _R_ANCHOR),
                     (_RRF_BOTH, _RR_NEW)):
    if _plant == _src:
        raise SystemExit(f"self-test plant is a no-op: {_plant!r} equals its source text")


def _sup_rows(fixed: str, **rfix_kw):
    """The two planted rows: R-RENAME-90 (base -> the map-only rename, which no longer prints) and R-FIX-90 (base ->
    `fixed`)."""
    return lambda inv: _rrename_row(inv, _RR_NEW) + "\n" + _rfix_row(inv, fixed, **rfix_kw)


# infra-247's read of 474008dc: a split into two paragraphs under two R-FIX rows on one base paragraph (the first row's
# paragraph reverts, the last one's carries the rename; and a control where both carry it), a chained map (A->B->C),
# and an entry whose new string contains its old one. Both maps' entries lie inside the anchor or at its "at".
_SPLIT_REVERT = r"\paragraph{Note.} The rank deficiency at issue here is recorded in this short planted note."
_SPLIT_KEEP = r"\paragraph{Note.} The rank shortfall at issue here is recorded in this short planted note."
for _plant in (_SPLIT_REVERT, _SPLIT_KEEP):   # paragraphs() keeps only >= 8 words: a shorter split part would vanish
    if len(_plant.split()) < 8:
        raise SystemExit(f"self-test plant is shorter than a printed paragraph (8 words): {_plant!r}")
_RRC_NEW = _R_ANCHOR.replace("rank deficiency", "rank gap")       # _RR_TWO applied in order
_RRC_FIX = _RRC_NEW.replace("From", "Since")
_RR_IN = [("T-90", 1, "invert}, rank", "invert}, rank and file rank")]
_RRI_NEW = _R_ANCHOR.replace("invert}, rank", "invert}, rank and file rank")
_RRI_FIX = _RRI_NEW.replace("From", "Since")
for _plant, _src in ((_RRC_NEW, _R_ANCHOR), (_RRC_FIX, _RRC_NEW), (_RRI_NEW, _R_ANCHOR), (_RRI_FIX, _RRI_NEW)):
    if _plant == _src:
        raise SystemExit(f"self-test plant is a no-op: {_plant!r} equals its source text")


def _split_edit(first: str):
    """The rank paragraph split in two: `first` as its own paragraph, then the map-only rename of the rest."""
    def edit(p: Path) -> None:
        p.write_text(p.read_text().replace(_R_ANCHOR, first + "\n\n" + _RR_NEW, 1))
        with (p.parent / RENAME_MAPS).open("a") as fh:
            for mid, order, old, new in _RR_ONE:
                fh.write(f"{mid}\t{order}\t{old}\t{new}\t{_RR_AUTH} sec. 5 (self-test)\n")
    return edit


def _split_rows(first: str):
    """R-RENAME-90, then R-FIX-90 (base -> `first`) and R-FIX-91 (base -> the renamed rest): the last row carries."""
    def rows(inv):
        old = [p for p in inv["record_paragraphs"] if _R_ANCHOR in p][0]
        return (_rrename_row(inv, _RR_NEW) + "\n"
                + f"| R-FIX-90 | {digest(old)} | {digest(first)} | planted | {_RF_AUTH} |\n"
                + f"| R-FIX-91 | {digest(old)} | {digest(old.replace(_R_ANCHOR, _RR_NEW))} | planted | {_RF_AUTH} |")
    return rows


def _rename_fix_rows(renamed: str, fixed: str):
    """R-RENAME-90 (base -> `renamed`, which no longer prints) and R-FIX-90 (base -> `fixed`)."""
    return lambda inv: _rrename_row(inv, renamed) + "\n" + _rfix_row(inv, fixed)


_REAL_SUPERSEDING_RFIXES = superseding_rfixes


def _m_sup_any_rfix(inv, rtext, rall, ledger):
    """Mutant of clause (1): any R-FIX row whose new text prints supersedes, whether or not the row holds."""
    now = now_records(rtext)
    out: dict[str, list[str]] = {}
    for _, c in rfix_rows(ledger):
        if len(c) == 5 and c[2] in now:
            out.setdefault(c[1], []).append(now[c[2]])
    return out


def _m_sup_last_only(inv, rtext, rall, ledger):
    """Mutant (474008dc's form): only the last holding R-FIX row per base paragraph is read."""
    return {k: v[-1:] for k, v in _REAL_SUPERSEDING_RFIXES(inv, rtext, rall, ledger).items()}


def _m_clause2_halves(old_half: bool, new_half: bool):
    """Clause (2) with only the chosen halves (the mutants of each half)."""
    def holds(fixed, old, entries):
        want, applied = apply_rename_map(old, entries), applied_entries(old, entries)
        ok_old = all(o not in p for _, o, _, _ in applied if o not in want for p in fixed)
        ok_new = all(any(n in p for p in fixed) for _, _, n, _ in applied if n in want)
        return (ok_old or not old_half) and (ok_new or not new_half)
    return holds


def _m_clause2_base_only(fixed, old, entries):
    """Mutant (474008dc's form): entries judged on the base alone, every applied old string absent, every new present."""
    applied = [e for e in entries if e[1] in old]
    return (all(o not in p for _, o, _, _ in applied for p in fixed)
            and all(any(n in p for p in fixed) for _, _, n, _ in applied))


# {plant: (mutant label, module global replaced, replacement)}; each plant must kill its mutant. A plant that must
# fire kills its mutant when its probe stops firing under it; a SILENT plant kills its mutant when the mutant fails it.
SUPERSEDE_MUTANTS = {
    "R-RENAME superseded by an R-FIX that does not hold": (
        "clause (1) dropped: any R-FIX supersedes", "superseding_rfixes", _m_sup_any_rfix),
    "R-FIX that reverts the rename": (
        "clause (2) dropped", "rename_still_holds", lambda fixed, old, entries: True),
    "R-FIX that keeps the renamed and the old words": (
        "clause (2) without its old-string half", "rename_still_holds", _m_clause2_halves(False, True)),
    "R-FIX that drops the renamed words": (
        "clause (2) without its new-string half", "rename_still_holds", _m_clause2_halves(True, False)),
    "split: the first R-FIX reverts, the last carries the rename": (
        "only the last R-FIX row per base paragraph", "superseding_rfixes", _m_sup_last_only),
    "chained map, fix keeps the final rename (control)": (
        "clause (2) on the base alone (chained)", "rename_still_holds", _m_clause2_base_only),
    "map entry whose new string contains its old one, fix keeps it (control)": (
        "clause (2) on the base alone (old in new)", "rename_still_holds", _m_clause2_base_only),
}
# DN-SHORTPARA (P5s) mutants; the swap mechanism is the one above.
SUPERSEDE_MUTANTS.update({
    "short heading edited, no row": (
        "P5s dropped: threshold back to 8 words", "short_base", lambda inv: []),
    "short heading edited under an R-FIX (control)": (
        "a printed short block cannot be a row's new text", "short_blocks", lambda text: []),
    "short sentence edited under an R-FIX (control)": (
        "a base short block cannot be a row's old text", "base_records",
        lambda inv: {digest(p): p for p in inv["record_paragraphs"]}),
})
# DN-HEADORDER (P5h) mutants.
SUPERSEDE_MUTANTS.update({
    "base heading moved to the end of its file": (
        "P5h order check dropped", "heading_order_fails", lambda inv, rtext, ledger, info=None: []),
    "base heading moved to another file": (
        "order compared within a file only", "out_of_order", lambda a, b: a[0] == b[0] and a[1] > b[1]),
    "REORDER_OK entry, the other pairs of the same swap still fail": (
        "REORDER_OK ignores the pair key", "reorder_allowed", lambda a, b: bool(REORDER_OK)),
    "REORDER_OK entry silences its own pair (control)": (
        "REORDER_OK not consulted", "reorder_allowed", lambda a, b: False),
    "base heading glued to the block below it": (
        "an unplaced base heading is only counted in the report", "unplaced_fails", lambda missing: []),
})


_SH_HEAD, _SH_HEAD_NEW = r"\subsection{Identities already fixed}", r"\subsection{Identities fixed before the release}"
_SH_LINE, _SH_LINE_NEW = "These are the audit details behind", "These are the audit notes behind"
for _plant, _src in ((_SH_HEAD_NEW, _SH_HEAD), (_SH_LINE_NEW, _SH_LINE)):
    if _plant == _src:
        raise SystemExit(f"self-test plant is a no-op: {_plant!r} equals its source text")
    if not 1 <= len(_plant.split()) < 8:                 # a P5s plant must stay a short block
        raise SystemExit(f"self-test plant is not a short block (1-7 words): {_plant!r}")


def _short_rfix_row(anchor: str, new: str):
    """A planted R-FIX row for the one base short block holding `anchor`, corrected to hold `new` instead."""
    def row(inv):
        hits = [p for p in short_base(inv) if anchor in p]
        if len(hits) != 1:
            raise SystemExit(f"self-test plant: {anchor!r} is in {len(hits)} base short blocks, not 1")
        return f"| R-FIX-90 | {digest(hits[0])} | {digest(hits[0].replace(anchor, new, 1))} | planted | {_RF_AUTH} |"
    return row


# DN-HEADORDER (P5h) plants: base headings moved within a file, swapped, moved to another file; a new heading; and
# REORDER_OK (in-guard, ships empty) set per plant in PLANT_REORDER_OK.
_HO_HISTORY, _HO_PROV = r"\section{Superseded values and withdrawn results}", r"\section{Provenance}"
_HO_WITHDRAWN = r"\subsection{Withdrawn arguments}"
_HO_SUPERSEDED = r"\subsection{Superseded uncertainty constructions and their figures}"
_HO_SCHEMA, _HO_RC7 = r"\subsection{Release schema}", r"\subsection{RC7 contents and verifier tolerances}"
_HO_EXAMPLE = r"\subsection{One minimal projection example}"


def _ho_want(a: str, b: str) -> str:
    """The P5h failure for base heading `a` printing after base heading `b`, up to its locations."""
    return f"P5h base headings out of order: {a!r} now prints after {b!r}"


def _cut_chunk(text: str, key: str) -> tuple[str, str]:
    """`text` without the one raw blank-line chunk holding `key`, and that chunk."""
    chunks = re.split(r"(\n\s*\n)", text)
    hits = [i for i, c in enumerate(chunks) if key in c and not re.fullmatch(r"\n\s*\n", c)]
    if len(hits) != 1:
        raise SystemExit(f"self-test plant: {key!r} is in {len(hits)} chunks, not 1")
    i = hits[0]
    chunk = chunks[i]
    if i + 1 < len(chunks):
        del chunks[i:i + 2]                          # the chunk and the blank line after it
    else:
        del chunks[i - 1:i + 1]                      # the last chunk and the blank line before it
    return "".join(chunks), chunk


def _move_chunk(key: str, dest: str | None = None):
    """Edit: move the chunk holding `key` to the end of its own file, or of `dest`."""
    def edit(p: Path) -> None:
        before = p.read_text()
        rest, chunk = _cut_chunk(before, key)
        q = p if dest is None else p.parent / dest
        if dest is not None:
            p.write_text(rest)
        base_text = rest if dest is None else q.read_text()
        q.write_text(base_text.rstrip("\n") + "\n\n" + chunk + "\n")
        if p.read_text() == before:
            raise SystemExit(f"self-test plant is a no-op: moving {key!r} left {p.name} unchanged")
    return edit


def _glue_chunk(key: str):
    """Edit: move the chunk holding `key` to directly above its file's last block, with no blank line between."""
    def edit(p: Path) -> None:
        rest, chunk = _cut_chunk(p.read_text(), key)
        parts = re.split(r"(\n\s*\n)", rest.rstrip())
        parts[-1] = chunk.strip("\n") + "\n" + parts[-1]
        p.write_text("".join(parts) + "\n")
    return edit


def _swap_chunks(ka: str, kb: str):
    """Edit: swap the raw chunks holding `ka` and `kb` (one file)."""
    def edit(p: Path) -> None:
        before = p.read_text()
        chunks = re.split(r"(\n\s*\n)", before)
        ia = [i for i, c in enumerate(chunks) if ka in c and not re.fullmatch(r"\n\s*\n", c)]
        ib = [i for i, c in enumerate(chunks) if kb in c and not re.fullmatch(r"\n\s*\n", c)]
        if len(ia) != 1 or len(ib) != 1 or ia == ib:
            raise SystemExit(f"self-test plant: {ka!r} and {kb!r} are not in two distinct chunks")
        chunks[ia[0]], chunks[ib[0]] = chunks[ib[0]], chunks[ia[0]]
        p.write_text("".join(chunks))
        if p.read_text() == before:
            raise SystemExit(f"self-test plant is a no-op: swapping {ka!r} and {kb!r}")
    return edit


_SHIPPED_REORDER_OK = REORDER_OK
PLANT_REORDER_OK = {
    "REORDER_OK entry silences its own pair (control)": (("PLANTED-RULING", _HO_WITHDRAWN, _HO_SUPERSEDED),),
    "REORDER_OK entry, the other pairs of the same swap still fail": (("PLANTED-RULING", _HO_SCHEMA, _HO_EXAMPLE),),
    "REORDER_OK entry lists a base heading as not placed (control)": (("PLANTED-RULING", _HO_WITHDRAWN, UNPLACED),),
}


PLANTS = [
    # (name, probe that must fire, file, old, new[, ledger row appended[, ledger row ids removed]])  -- old=None appends
    # `new`; a callable edits the file; a probe of None means the plant must leave the probe SILENT (no failure at all).
    # Re-anchored 2026-11-22 for the re-base (THE RE-BASE, above): the posted-note plants go into sec_intro.tex, a file
    # of the journal-voice note's closure, and only in the self-test's temporary copies. Retired with the old base: the
    # READER-paragraph plant (the new base has no reader paragraphs), the silent listed-drop plants and the
    # kept-citation-position plant (the new base prints no records citation to drop or keep), the unlisted-drop P6
    # whole-document plant (no note file carries a whole-appendix pointer), and the citation-move plants that needed a
    # real move (one M: plant stays, on a move from a file without the citation). The additions plants below take
    # their place: since the base prints no citation, a citation that comes back is what P8 now guards.
    ("dropped strike", "P3 \\dead multiset", "app_history.tex", r"$\dead{0.406}$", "$0.406$"),
    ("dropped record paragraph", "P5 RECORD paragraph not verbatim", "app_release_records.tex",
     lambda p: _drop_paragraph(p, r"\paragraph{Conditioning.}"), None),
    ("edited record paragraph", "P5 RECORD paragraph not verbatim", "app_codebase_records.tex",
     "as five rules rather than", "as six rules rather than"),
    ("record paragraph left in the note", "P5 RECORD paragraph still printed", "sec_intro.tex",
     lambda p: p.write_text(p.read_text() + "\n" + (p.parent / "app_codebase_records.tex").read_text()), None),
    ("renamed tag (every occurrence)", "P2 tag joint-5d", "app_provenance.tex",
     lambda p: p.write_text(p.read_text().replace(r"\texttt{joint-5d}", r"\texttt{joint-5e}")), None),
    # Every copy of one path is lost: since n2 two paths print twice in App. G (a table row and the full-width entry
    # that repeats it, P9), so losing only the first copy would leave the path in the records.
    ("lost repository path", "P4 repository path", "app_provenance.tex", lambda p: p.write_text(
        p.read_text().replace(_first_repopath(p), _first_repopath(p).replace("\\repopath{", "\\texttt{"))), None),
    ("G label left in the note", "P1 record label tab:prov-paths", "sec_intro.tex", None,
     "\n\\label{tab:prov-paths}\n"),
    ("J label left in the note", "P1 record label app:history-errata", "sec_intro.tex", None,
     "\n\\label{app:history-errata}\n"),
    ("record label defined twice in the records", "P1 label tab:prov-paths defined 2 times", "app_history.tex", None,
     "\n\\label{tab:prov-paths}\n"),
    ("struck value in the note", "P3 the posted note's closure still strikes", "sec_intro.tex", None,
     "\nWas $\\dead{9.876}$.\n"),
    # P6: the base's pointers are the records' own \\ref{app:provenance} references (six); losing one fires
    ("lost records pointer", "P6 app_history.tex: 1 pointer(s) to tag retracted-values", "app_history.tex",
     r"App.~\ref{app:provenance} (\texttt{retracted-values})", r"App.~\ref{app:history} (\texttt{retracted-values})"),
    ("lost records pointer (moved file key)", "P6 app_release.tex: 1 pointer(s) to tag z-projection",
     "app_release_records.tex", r"(App.~\ref{app:provenance}, \texttt{z-projection})", r"(\texttt{z-projection})"),
    ("false ledger probe", "P7 ledger row", LEDGER, None,
     "\n| L99 | planted | - | `N:sec_intro.tex::this sentence is not printed anywhere` | planted |\n"),
    # P8 additions (2026-11-22): a records citation that comes back must be listed as an A: addition
    ("unlisted tag citation added", "P8 sec_intro.tex: 1 citation(s) of tag:flux-index now, 0 at THIN_BASE",
     "sec_intro.tex", None, "\nSee (Ref.~\\cite{NoteRecords2026}, \\recentry{flux-index}).\n"),
    ("unlisted heading citation added", "P8 sec_intro.tex: 1 citation(s) of head:superseded values: retired material now",
     "sec_intro.tex", None, "\nSee (Ref.~\\cite{NoteRecords2026}, superseded values: retired material).\n"),
    ("unlisted whole-document citation added", "P8 sec_intro.tex: 1 citation(s) of (whole) now", "sec_intro.tex", None,
     "\nThe records are in a separate document, Ref.~\\cite{NoteRecords2026}.\n"),
    ("listed tag citation added (silent)", None, "sec_intro.tex", None,
     "\nSee (Ref.~\\cite{NoteRecords2026}, \\recentry{flux-index}).\n",
     "| L98 | planted | ADD | R1 | `A:sec_intro.tex::\\texttt{flux-index}` | planted |"),
    ("listed addition not printed", "P8 sec_intro.tex: the ledger lists 1 addition(s) of tag:flux-index", LEDGER, None,
     "\n| L98 | planted | ADD | R1 | `A:sec_intro.tex::\\texttt{flux-index}` | planted |\n"),
    ("listed addition of a tag the records lack", "P7 ledger row L98: A:sec_intro.tex::\\texttt{flux-indexx}: tag",
     "sec_intro.tex", None, "\nSee (Ref.~\\cite{NoteRecords2026}, \\recentry{flux-indexx}).\n",
     "| L98 | planted | ADD | R1 | `A:sec_intro.tex::\\texttt{flux-indexx}` | planted |"),
    # D: drops (the 10-22 mechanism, kept): a listed drop must name a citation printed at THIN_BASE and a live target
    ("listed drop still printed", "P8 sec_intro.tex: the ledger lists 1 drop(s) of tag:flux-index", LEDGER, None,
     "\n| L98 | planted | DROP | R1 | `D:sec_intro.tex::\\texttt{flux-index}` | planted |\n"),
    ("listed drop of a tag the records lack", "P7 ledger row L98: D:sec_intro.tex::\\texttt{coverage-fixed-truths}",
     LEDGER, None, "\n| L98 | planted | DROP | R1 | `D:sec_intro.tex::\\texttt{coverage-fixed-truths}` | planted |\n"),
    ("listed drop whose tag left the records", "P7 ledger row L98: D:sec_intro.tex::\\texttt{flux-index}: tag",
     "app_provenance.tex", lambda p: p.write_text(p.read_text().replace(r"\texttt{flux-index}", r"\texttt{flux-idx}")),
     None, "| L98 | planted | DROP | R1 | `D:sec_intro.tex::\\texttt{flux-index}` | planted |"),
    ("listed drop of a heading the records lack", "P7 ledger row L98: D:sec_intro.tex::superseded values: "
     "retired materials", LEDGER, None,
     "\n| L98 | planted | DROP | R4 | `D:sec_intro.tex::superseded values: retired materials` | planted |\n"),
    ("listed move from a file without it", "P8 ledger row L98: M:part1_intro.tex>sec_intro.tex moves tag:flux-index",
     LEDGER, None, "\n| L98 | planted | MOVE | R1 | `M:part1_intro.tex>sec_intro.tex::\\texttt{flux-index}` | planted |\n"),
    # P9 (n2): a repeated record drifts from its table row; the entries the ledger records as added keep their labels
    ("repeated record drifts from its row", "P9 App. G entry flux-index does not contain", "app_provenance.tex",
     r"\texttt{KNOWN\_ISSUES.md} row 91: the flux-universe", r"\texttt{KNOWN\_ISSUES.md} row 92: the flux-universe"),
    ("added entry deleted", "P9 tag flux-index is cited by the posted note", "app_provenance.tex",
     lambda p: p.write_text(re.sub(r"\n  \\item\[\\texttt\{flux-index\}\.\].*?(?=\n  \\item)", "", p.read_text(),
                                   count=1, flags=re.S)), None),
    ("added entry's label renamed", "P9 tag july-sweep is cited by the posted note or recorded as an added entry",
     "app_provenance.tex", "\\item[\\texttt{july-sweep}.]", "\\item[\\texttt{july-sweep-x}.]"),
    # a row whose cell holds a line break (\shortstack{...\\...}) is still parsed and compared
    ("record put into a row with a broken cell", "P9 App. G entry flux-repair does not contain", "app_provenance.tex",
     "App.~\\ref{app:release-schema}, App.~\\ref{app:history}} &\n  see below \\\\",
     "App.~\\ref{app:release-schema}, App.~\\ref{app:history}} &\n  a planted record \\\\"),
    ("table row that no longer parses", "P9 the App. G table row of flux-index did not parse", "app_provenance.tex",
     "the quoted universe block counts it once \\\\\n\\texttt{flux-index} &",
     "the quoted universe block counts it once\n\\texttt{flux-index} &"),
    # R-EDIT (director ruling 2026-10-26), all on one record paragraph of app_history.tex. A callable ledger row is
    # built from the inventory, so its digests are those of the real base paragraph.
    ("unrecorded pointer edit", "P5 RECORD paragraph not verbatim", "app_history.tex", _R_ANCHOR, _R_POINTER),
    ("recorded pointer edit (control)", None, "app_history.tex", _R_ANCHOR, _R_POINTER,
     lambda inv: _redit_row(inv, _R_POINTER)),
    ("R-EDIT row with a wrong old digest", "P5 R-EDIT row R-EDIT-90: old digest", "app_history.tex", _R_ANCHOR,
     _R_POINTER, lambda inv: _redit_row(inv, _R_POINTER, old_digest="0" * 64)),
    ("R-EDIT new text not the row's", "P5 R-EDIT row R-EDIT-90: the edited paragraph is not the row's new text",
     "app_history.tex", _R_ANCHOR, _R_POINTER,
     lambda inv: _redit_row(inv, _R_ANCHOR.replace("sec:invert", "sec:pull"))),
    ("recorded word change", "P5 R-EDIT row R-EDIT-90: the edit changes more than pointer tokens", "app_history.tex",
     _R_ANCHOR, _R_ANCHOR.replace("rank deficiency", "rank loss"),
     lambda inv: _redit_row(inv, _R_ANCHOR.replace("rank deficiency", "rank loss"))),
    ("recorded number change", "P5 R-EDIT row R-EDIT-90: the edit changes more than pointer tokens",
     "app_history.tex", "($N=50$ replicas", "($N=60$ replicas",
     lambda inv: _redit_row(inv, "($N=60$ replicas", anchor="($N=50$ replicas")),
    ("recorded pointer deletion", "P5 R-EDIT row R-EDIT-90: the edit deletes or adds pointer tokens",
     "app_history.tex", _R_ANCHOR, _R_ANCHOR.replace(r"\S\ref{sec:invert}", ""),
     lambda inv: _redit_row(inv, _R_ANCHOR.replace(r"\S\ref{sec:invert}", ""))),
    ("recorded pointer insertion", "P5 R-EDIT row R-EDIT-90: the edit deletes or adds pointer tokens",
     "app_history.tex", _R_ANCHOR, _R_ANCHOR.replace(r"\S\ref{sec:invert}", r"\S\ref{sec:invert} \S\ref{sec:chisq}"),
     lambda inv: _redit_row(inv, _R_ANCHOR.replace(r"\S\ref{sec:invert}", r"\S\ref{sec:invert} \S\ref{sec:chisq}"))),
    ("deleted paragraph with a row", "P5 R-EDIT row R-EDIT-90: base paragraph", "app_history.tex",
     lambda p: _drop_paragraph(p, _R_ANCHOR), None, lambda inv: _redit_row(inv, _R_POINTER)),
    ("R-EDIT row, paragraph unchanged", "P5 R-EDIT row R-EDIT-90: stale", LEDGER, None, "",
     lambda inv: _redit_row(inv, _R_POINTER)),
    # R-FIX (Joseph, DECISION-20261027 item 2): a word change of the same record paragraph, under an R-FIX row.
    ("recorded fix (control)", None, "app_history.tex", _R_ANCHOR, _RF_NEW, lambda inv: _rfix_row(inv, _RF_NEW)),
    ("R-FIX row with no authority", "P5 R-FIX row R-FIX-90: no authority", "app_history.tex", _R_ANCHOR, _RF_NEW,
     lambda inv: _rfix_row(inv, _RF_NEW, authority="")),
    ("R-FIX naming a missing decision record", "P5 R-FIX row R-FIX-90: its authority names no existing decision",
     "app_history.tex", _R_ANCHOR, _RF_NEW,
     lambda inv: _rfix_row(inv, _RF_NEW, authority="DECISION-20991231-nobody-no-such-record.md")),
    ("R-FIX row with a wrong old digest", "P5 R-FIX row R-FIX-90: old digest", "app_history.tex", _R_ANCHOR, _RF_NEW,
     lambda inv: _rfix_row(inv, _RF_NEW, old_digest="0" * 64)),
    ("R-FIX new text not the row's", "P5 R-FIX row R-FIX-90: the edited paragraph is not the row's new text",
     "app_history.tex", _R_ANCHOR, _RF_NEW,
     lambda inv: _rfix_row(inv, _R_ANCHOR.replace("rank deficiency", "rank shortfall"))),
    ("deleted paragraph with an R-FIX row", "P5 R-FIX row R-FIX-90: base paragraph", "app_history.tex",
     lambda p: _drop_paragraph(p, _R_ANCHOR), None, lambda inv: _rfix_row(inv, _RF_NEW)),
    ("R-FIX row, paragraph unchanged", "P5 R-FIX row R-FIX-90: stale", LEDGER, None, "",
     lambda inv: _rfix_row(inv, _RF_NEW)),
    # R-RENAME (DECISION-20261127 sec. 5): a declared literal symbol map, applied in order, on the same paragraph
    ("recorded rename (control)", None, "app_history.tex", _rr_edit(_RR_NEW, _RR_ONE), None,
     lambda inv: _rrename_row(inv, _RR_NEW)),
    ("R-RENAME with an extra word changed", "P5 R-RENAME row R-RENAME-90: the paragraph differs from the base",
     "app_history.tex", _rr_edit(_RR_NEW.replace("From", "Since"), _RR_ONE), None,
     lambda inv: _rrename_row(inv, _RR_NEW.replace("From", "Since"))),
    (RENAME_MUTANT_PLANT, "P5 R-RENAME row R-RENAME-90: the paragraph differs from the base", "app_history.tex",
     _rr_edit(_R_ANCHOR.replace("rank deficiency", "rank loss"), _RR_TWO), None,
     lambda inv: _rrename_row(inv, _R_ANCHOR.replace("rank deficiency", "rank loss"))),
    ("R-RENAME map with an unused entry", "P5 R-RENAME map T-90: entry 2", "app_history.tex",
     _rr_edit(_RR_NEW, _RR_ONE + [("T-90", 2, "no such words here", "none")]), None,
     lambda inv: _rrename_row(inv, _RR_NEW)),
    ("R-RENAME paragraph edited outside the map", "P5 R-RENAME row R-RENAME-90: the paragraph differs from the base",
     "app_history.tex", _rr_edit(_R_ANCHOR.replace("From", "Since"), _RR_ONE), None,
     lambda inv: _rrename_row(inv, _R_ANCHOR.replace("From", "Since"))),
    ("R-RENAME row naming no map", "P5 R-RENAME row R-RENAME-90: no map", "app_history.tex",
     _rr_edit(_RR_NEW, _RR_ONE), None, lambda inv: _rrename_row(inv, _RR_NEW, map_id="T-99")),
    # VEW-ROW-P5-1221 (docstring, "R-RENAME"): an R-FIX of a renamed paragraph supersedes its R-RENAME row only if the
    # fix holds and the rename still holds in the fixed paragraph.
    ("superseded rename (control)", None, "app_history.tex", _rr_edit(_RRF_NEW, _RR_ONE), None, _sup_rows(_RRF_NEW)),
    ("renamed paragraph edited, no R-FIX", "P5 R-RENAME row R-RENAME-90: no records paragraph has", "app_history.tex",
     _rr_edit(_RRF_NEW, _RR_ONE), None, lambda inv: _rrename_row(inv, _RR_NEW)),
    ("R-RENAME superseded by an R-FIX that does not hold", "P5 R-RENAME row R-RENAME-90: no records paragraph has",
     "app_history.tex", _rr_edit(_RRF_NEW, _RR_ONE), None, _sup_rows(_RRF_NEW, authority="")),
    ("R-FIX that reverts the rename", "P5 R-RENAME row R-RENAME-90: superseded by an R-FIX whose paragraph undoes",
     "app_history.tex", _rr_edit(_RRF_REVERT, _RR_ONE), None, _sup_rows(_RRF_REVERT)),
    ("R-FIX that keeps the renamed and the old words",
     "P5 R-RENAME row R-RENAME-90: superseded by an R-FIX whose paragraph undoes", "app_history.tex",
     _rr_edit(_RRF_BOTH, _RR_ONE), None, _sup_rows(_RRF_BOTH)),
    ("R-FIX that drops the renamed words", "P5 R-RENAME row R-RENAME-90: superseded by an R-FIX whose paragraph undoes",
     "app_history.tex", _rr_edit(_RRF_DROP, _RR_ONE), None, _sup_rows(_RRF_DROP)),
    # infra-247's read of 474008dc: every holding R-FIX row is read; clause (2) against the in-order map-only rename
    ("split: the first R-FIX reverts, the last carries the rename",
     "P5 R-RENAME row R-RENAME-90: superseded by an R-FIX whose paragraph undoes", "app_history.tex",
     _split_edit(_SPLIT_REVERT), None, _split_rows(_SPLIT_REVERT)),
    ("split: both paragraphs carry the rename (control)", None, "app_history.tex",
     _split_edit(_SPLIT_KEEP), None, _split_rows(_SPLIT_KEEP)),
    ("chained map, fix keeps the final rename (control)", None, "app_history.tex",
     _rr_edit(_RRC_FIX, _RR_TWO), None, _rename_fix_rows(_RRC_NEW, _RRC_FIX)),
    ("map entry whose new string contains its old one, fix keeps it (control)", None, "app_history.tex",
     _rr_edit(_RRI_FIX, _RR_IN), None, _rename_fix_rows(_RRI_NEW, _RRI_FIX)),
    # DN-SHORTPARA (P5s): a base short block edited with no row fires; under an R-FIX it is silent; a structural block
    # and a new short line since the base are out of scope and silent (the new line is counted in the report).
    ("short heading edited, no row", "P5 RECORD short block (under 8 words) not verbatim", "app_release_records.tex",
     _SH_HEAD, _SH_HEAD_NEW),
    ("short sentence edited, no row", "P5 RECORD short block (under 8 words) not verbatim", "app_release_records.tex",
     _SH_LINE, _SH_LINE_NEW),
    ("short heading edited under an R-FIX (control)", None, "app_release_records.tex", _SH_HEAD, _SH_HEAD_NEW,
     _short_rfix_row(_SH_HEAD, _SH_HEAD_NEW)),
    ("short sentence edited under an R-FIX (control)", None, "app_release_records.tex", _SH_LINE, _SH_LINE_NEW,
     _short_rfix_row(_SH_LINE, _SH_LINE_NEW)),
    ("structural short block added (control)", None, "app_release_records.tex", None, "\n\n\\clearpage\n"),
    ("short record line new since the base (control)", None, "app_release_records.tex", None,
     "\n\nA short planted record line.\n"),
    # DN-HEADORDER (P5h)
    ("base heading moved to the end of its file", _ho_want(_HO_WITHDRAWN, _HO_SUPERSEDED), "app_history.tex",
     _move_chunk(_HO_WITHDRAWN), None),
    ("two base headings swapped", _ho_want(_HO_SCHEMA, _HO_EXAMPLE), "app_release_records.tex",
     _swap_chunks(_HO_SCHEMA, _HO_EXAMPLE), None),
    ("base heading moved to another file", _ho_want(_HO_PROV, _HO_HISTORY), "app_provenance.tex",
     _move_chunk(_HO_PROV, "app_release_records.tex"), None),
    ("new heading inserted between two base headings (control)", None, "app_release_records.tex", _HO_SCHEMA,
     "\\subsection{A planted new heading}\n\n" + _HO_SCHEMA),
    ("REORDER_OK entry silences its own pair (control)", None, "app_history.tex", _move_chunk(_HO_WITHDRAWN), None),
    ("REORDER_OK entry, the other pairs of the same swap still fail", _ho_want(_HO_RC7, _HO_EXAMPLE),
     "app_release_records.tex", _swap_chunks(_HO_SCHEMA, _HO_EXAMPLE), None),
    ("base heading glued to the block below it", f"P5h base heading not placed: {_HO_WITHDRAWN!r}", "app_history.tex",
     _glue_chunk(_HO_WITHDRAWN), None),
    ("base heading moved to a records file outside the four", f"P5h base heading not placed: {_HO_WITHDRAWN!r}",
     "app_history.tex", _move_chunk(_HO_WITHDRAWN, "records_r11_trim.tex"), None),
    ("REORDER_OK entry lists a base heading as not placed (control)", None, "app_history.tex",
     _move_chunk(_HO_WITHDRAWN, "records_r11_trim.tex"), None),
]


def _first_repopath(path: Path) -> str:
    """The first \\repopath{...} of `path`, in full (a plant removes every copy of it)."""
    return re.search(r"\\repopath\{[^}]*\}", path.read_text()).group(0)


def _move_cite(text: str, cite: str, sentence: str) -> str:
    """Move the one occurrence of `cite` to the end of `sentence` (a planted change of a kept citation's position)."""
    if text.count(cite) != 1 or text.count(sentence) != 1:
        raise SystemExit(f"self-test plant: {cite!r} or {sentence!r} is not unique")
    return text.replace(cite, "").replace(sentence, sentence + cite)


def _unlink_cite(path: Path, tag: str) -> None:
    """Remove the one citation of `tag` (as printed: \\recentry{<tag>} since N2-1) from `path` (a planted drop)."""
    t = path.read_text()
    old = f" (Ref.~\\cite{{NoteRecords2026}}, {tag})"
    if t.count(old) != 1:
        raise SystemExit(f"self-test plant: {old!r} occurs {t.count(old)} times in {path.name}")
    path.write_text(t.replace(old, ""))


def _restore_record_fixture(inv: dict, work: Path, ledger: Path) -> None:
    """Restore the frozen paragraph only in temporary copies used by the plants."""
    base_paragraphs = [p for p in inv["record_paragraphs"] if _R_ANCHOR in p]
    history = work / "app_history.tex"
    chunks = re.split(r"(\n\s*\n)", history.read_text())
    positions = [i for i, chunk in enumerate(chunks) if _R_ANCHOR in chunk]
    if len(base_paragraphs) != 1 or len(positions) != 1:
        raise SystemExit("self-test fixture: expected one base and one current rank paragraph")
    chunks[positions[0]] = base_paragraphs[0]
    history.write_text("".join(chunks))
    old_digest = digest(base_paragraphs[0])
    # A real correction's binding is stale when its base text is restored for a plant.
    rows = []
    for line in ledger.read_text().splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if (
            len(cells) > 2
            and re.fullmatch(r"R-(?:EDIT|FIX)-\d+", cells[1])
            and cells[2] == old_digest
        ):
            continue
        rows.append(line)
    ledger.write_text("\n".join(rows) + "\n")


def _digest_message_check(inv: dict, new: Path, ledger: Path, thin: Counter | None, head: dict[str, str] | None) -> bool:
    """A recorded pointer edit whose row's new digest is the real one with its last hex digit changed must fail with a
    message that prints both digests in full, and they must differ (12-character prefixes printed them as equal)."""
    with tempfile.TemporaryDirectory() as d:
        work = Path(d) / "digest-message"
        shutil.copytree(new, work, ignore=shutil.ignore_patterns("*.pdf", "*.aux", "*.log", "*.bcf", "*.bbl", "*.fls",
                                                                 "*.fdb_latexmk", "*.out", "*.toc", "*.run.xml",
                                                                 "*.blg", "figures", "archive", "release-package-*",
                                                                 "__pycache__"))
        led = Path(d) / "digest-message.ledger.md"
        shutil.copyfile(ledger, led)
        _restore_record_fixture(inv, work, led)
        hist = work / "app_history.tex"
        hist.write_text(hist.read_text().replace(_R_ANCHOR, _R_POINTER, 1))
        row = _redit_row(inv, _R_POINTER)
        real = row.split("|")[3].strip()
        wrong = real[:-1] + ("0" if real[-1] != "0" else "1")
        led.write_text(led.read_text() + "\n" + row.replace(real, wrong) + "\n")
        got = [f for f in probe_fails(inv, work, led, thin, head) if "is not the row's new text" in f]
        shown = re.findall(r"[0-9a-f]{64}", got[0]) if got else []
        ok = len(shown) == 2 and shown[0] == real and shown[1] == wrong and shown[0] != shown[1]
        print(f"  {'fired ' if ok else 'FAILED'} R-EDIT digest message          -> "
              f"{'two distinct full digests: ' + real[-6:] + ' vs ' + wrong[-6:] if ok else got[:1]}")
        return ok


def self_test(base: Path, new: Path, ledger: Path) -> int:
    inv = load_base(base)
    failures, fired, silent = [], 0, 0
    thin, head = thin_base_citations(new), records_at_head(new)
    if thin is None or head is None:
        failures.append(f"THIN_BASE {THIN_BASE[:8]} or HEAD is not readable from git for {new}: the thinning plants "
                        "need the canonical checkout (run the self-test there)")
    real_info: dict = {}
    real = probe_fails(inv, new, ledger, thin, head, real_info)
    n_heads = len(base_headings(inv))
    if base.name == INVENTORY and not real_info.get("head_placed") == n_heads == 10:
        failures.append(f"P5h placement: the clean tree placed {real_info.get('head_placed')} of {n_heads} base headings "
                        "(want 10 of 10)")
    real_places = heading_places
    globals()["heading_places"] = lambda rtext: {}
    try:
        mutant_info: dict = {}
        probe_fails(inv, new, ledger, thin, head, mutant_info)
    finally:
        globals()["heading_places"] = real_places
    if mutant_info.get("head_placed") == n_heads:
        failures.append("mutant (placement finds nothing) SURVIVED the clean-tree placement assert")
    else:
        print(f"  killed mutant (placement finds nothing) by the clean-tree placement assert "
              f"(placed {mutant_info.get('head_placed')} of {n_heads})")
    if real:
        failures.append(f"the delivered move is not silent ({len(real)} failure(s)): {real[:3]}")
    with tempfile.TemporaryDirectory() as d:
        for name, want, fname, old, repl, *extra in PLANTS:
            globals()["REORDER_OK"] = PLANT_REORDER_OK.get(name, _SHIPPED_REORDER_OK)   # P5h plants only
            work = Path(d) / re.sub(r"\W+", "-", name)
            shutil.copytree(new, work, ignore=shutil.ignore_patterns("*.pdf", "*.aux", "*.log", "*.bcf", "*.bbl",
                                                                     "*.fls", "*.fdb_latexmk", "*.out", "*.toc",
                                                                     "*.run.xml", "*.blg", "figures", "archive",
                                                                     "release-package-*", "__pycache__"))
            led = work / LEDGER if ledger == new / LEDGER else Path(d) / (work.name + ".ledger.md")
            if led != work / LEDGER:
                shutil.copyfile(ledger, led)
            _restore_record_fixture(inv, work, led)
            if not fired and not silent:
                fixture_failures = probe_fails(inv, work, led, thin, head)
                if fixture_failures:
                    failures.append(f"the restored plant fixture is not silent: {fixture_failures[:3]}")
            target = led if fname == LEDGER else work / fname
            text = target.read_text()
            if callable(old):
                old(target)
            elif old is None:
                target.write_text(text + repl)
            elif old not in text:
                failures.append(f"{name}: UNAPPLIED, anchor {old!r} not found in {fname}")
                continue
            else:
                target.write_text(text.replace(old, repl, 1))
            if extra:
                # a real listed drop also retires the kept citation's position row (extra[1]), so the plant does too
                kept = [l for l in led.read_text().splitlines()
                        if not any(l.startswith(f"| {rid} |") for rid in (extra[1] if len(extra) > 1 else []))]
                row = extra[0](inv) if callable(extra[0]) else extra[0]
                led.write_text("\n".join(kept) + "\n" + row + "\n")
            got = probe_fails(inv, work, led, thin, head)
            if name == RENAME_MUTANT_PLANT:
                global apply_rename_map
                real_apply = apply_rename_map
                apply_rename_map = lambda text, entries: real_apply(text, list(reversed(entries)))
                try:
                    mutant_got = probe_fails(inv, work, led, thin, head)
                finally:
                    apply_rename_map = real_apply
                if any(f.startswith(want) for f in mutant_got):
                    failures.append(f"mutant (rename map applied in reverse order) SURVIVED plant {name!r}")
                else:
                    print(f"  killed mutant (rename map applied in reverse order) by plant {name!r}")
            if name in SUPERSEDE_MUTANTS:
                label, gname, repl_fn = SUPERSEDE_MUTANTS[name]
                real_fn = globals()[gname]
                globals()[gname] = repl_fn
                try:
                    mutant_got = probe_fails(inv, work, led, thin, head)
                finally:
                    globals()[gname] = real_fn
                survived = not mutant_got if want is None else any(f.startswith(want) for f in mutant_got)
                if survived:
                    failures.append(f"mutant ({label}) SURVIVED plant {name!r}")
                else:
                    print(f"  killed mutant ({label}) by plant {name!r}")
            if want is None:
                if got:
                    failures.append(f"{name}: expected SILENT, got {got[:3]}")
                else:
                    silent += 1
                    print(f"  silent {name:36} -> no failure")
            elif not any(f.startswith(want) for f in got):
                failures.append(f"{name}: expected a failure starting {want!r}, got {got[:3]}")
            else:
                fired += 1
                print(f"  fired  {name:36} -> {next(f for f in got if f.startswith(want))[:100]}")
    globals()["REORDER_OK"] = _SHIPPED_REORDER_OK
    # DN-HEADORDER: the frozen short base is pinned, and its order (P5h's base order) re-derives from its base tree.
    sib = base.parent / SHORT_INVENTORY if base.is_file() else None
    if sib is not None and sib.is_file():
        if hashlib.sha256(sib.read_bytes()).hexdigest() != SHORT_INVENTORY_SHA:
            failures.append(f"{SHORT_INVENTORY} is not the pinned {SHORT_INVENTORY_SHA[:8]}")
        top, bsha = _repo_note(new), json.loads(sib.read_text())["_base_sha"]
        shown = [git(top, "show", f"{bsha}:docs/analysis-note/{n}") for n in POST_MOVE_RECORD_FILES] if top else []
        if top is None or any(x.returncode != 0 for x in shown):
            failures.append(f"P5h base order: the record files at {bsha[:8]} are not readable from git here")
        elif [b for x in shown for b in short_blocks(x.stdout)] != short_base(inv):
            failures.append(f"P5h base order: the short blocks re-derived at {bsha[:8]} are not {SHORT_INVENTORY}, in order")
        else:
            print(f"  re-derived the base short blocks, in order, at {bsha[:8]}: equal to the pinned {SHORT_INVENTORY}")
        keys = [head_key(h) for h in base_headings(inv)]
        if len(set(keys)) != len(keys):
            failures.append("P5h base heading keys are not distinct")
    try:                                             # DN-SHORTPARA-BUILD-1221: --sha is checked against HEAD
        short_inventory(new, "0" * 40)
        failures.append("short-inventory accepted a --sha that is not the checkout's HEAD")
    except SystemExit as e:
        if not str(e).startswith("FAIL short-inventory:"):
            failures.append(f"short-inventory refused a wrong --sha with the wrong message: {e}")
        else:
            print("  refused short-inventory with a --sha that is not HEAD")
    if not _digest_message_check(inv, new, ledger, thin, head):
        failures.append("R-EDIT digest message: a new digest wrong only in its last digit did not print as two distinct "
                        "full digests")
    for f in failures:
        print("  FAIL " + f)
    n_fire = sum(1 for p in PLANTS if p[1] is not None)
    print(f"RECORDS-MOVE SELF-TEST :: {'PASS' if not failures else 'FAIL'} (delivered move silent: {not real}; "
          f"{fired} of {n_fire} planted defects fired their probe; {silent} of {len(PLANTS) - n_fire} listed drops "
          "and recorded pointer edits or fixes stayed silent)")
    return 1 if failures else 0


# ---------------------------------------------------------------------------------------------------------------
# records-map --check-aux (#3, main_records.tex "Part~I follows the note" paragraph; director-note 2026-12-07):
# after the records build, the paragraph's section map must be the build's, read from main_note.aux and
# main_records.aux. Fails closed when either aux or the paragraph is missing. CI has no LaTeX: build_all only.
RMAP_PARA_START = "Part~I follows the note section by section:"
RMAP_TOC = re.compile(r"\\contentsline \{(part|section)\}\{(?:\\numberline \{([^}]*)\}|([IVXL]+)\\hspace)")
RMAP_NEWLABEL = re.compile(r"\\newlabel\{([^}]+)\}\{\{([^}]*)\}")
RMAP_LITERAL = re.compile(r"(?:Sections?|Appendix|Appendices)[~ ](?!\\ref)[0-9A-Z]")


def rmap_toc(aux: str):
    """[(part, number)] in order: part is the current part's roman numeral ('' before any part)."""
    out, part = [], ""
    for kind, num, roman in RMAP_TOC.findall(aux):
        if kind == "part":
            part = roman
        else:
            out.append((part, num))
    return out


def rmap_paragraph(src: str) -> str:
    i = src.find(RMAP_PARA_START)
    if i < 0 or src.count(RMAP_PARA_START) != 1:
        return ""
    j = src.find("\n", i)
    return src[i:j if j >= 0 else None]


def rmap_check(note: Path) -> list[str]:
    bad = []
    na, ra, tex = note / "main_note.aux", note / "main_records.aux", note / "main_records.tex"
    for f in (na, ra, tex):
        if not f.exists():
            return [f"{f.name} is missing (run after the note and records builds)"]
    naux, raux = na.read_text(errors="replace"), ra.read_text(errors="replace")
    nlab, rlab = dict(RMAP_NEWLABEL.findall(naux)), dict(RMAP_NEWLABEL.findall(raux))
    para = rmap_paragraph(tex.read_text(errors="replace"))
    if not para:
        return [f"main_records.tex: the paragraph starting {RMAP_PARA_START!r} is missing or appears more than once"]
    if RMAP_LITERAL.search(para):
        bad.append(f"the paragraph prints a literal number: {RMAP_LITERAL.search(para).group(0)!r} (use \\ref)")
    refs = re.findall(r"\\ref\{([^}]+)\}", para)
    if not refs:
        bad.append("the paragraph has no \\ref")
    for r in refs:
        where = [n for n, d in (("note", nlab), ("records", rlab)) if r in d]
        if len(where) != 1:
            bad.append(f"\\ref{{{r}}} resolves in {where or 'neither build'} (expected exactly one)")
    note_top = [n for _, n in rmap_toc(naux)]
    numbered = [n for n in note_top if n.isdigit()]
    appx = [n for n in note_top if not n.isdigit()]
    rec = rmap_toc(raux)
    parts = list(dict.fromkeys(p for p, _ in rec if p))
    part_of = {n: p for p, n in rec}

    def num(lbl, d):
        return d.get(lbl, "?")
    # the note side: Sections first..last are all its numbered sections; its appendices are exactly the named ones,
    # in order, and the paragraph \refs each (Q12, 2026-12-13: app:bkg-closure became the note's second appendix;
    # Q12b, 2026-12-13: withdrawn again, so the note has one appendix)
    first, last = num("sec:part-intro", nlab), num("sec:discussion-and-conclusions", nlab)
    if not numbered or [first, last] != [numbered[0], numbered[-1]]:
        bad.append(f"note Sections {first}--{last} are not its numbered sections {numbered}")
    note_appx = ("app:reproducibility",)
    want_appx = [num(a, nlab) for a in note_appx]
    if appx != want_appx:
        bad.append(f"note appendices {appx} != {want_appx} (Appendices {', '.join(note_appx)}) the paragraph names")
    for a in note_appx:
        if a not in refs:
            bad.append(f"the paragraph does not \\ref the note's appendix {a}")
    if num("app:negative-weight-background", nlab).split(".")[0] not in numbered:
        bad.append("app:negative-weight-background is not inside a numbered note section")
    # the records side: R1..R6 pair one-to-one with the note's sections; the others sit in the parts the text says
    r_first, r_last = num("recsec:intro", rlab), num("recsec:limitations", rlab)
    rsecs = [n for _, n in rec]
    if r_first not in rsecs or r_last not in rsecs or \
            rsecs.index(r_last) - rsecs.index(r_first) != len(numbered) - 1:
        bad.append(f"records {r_first}--{r_last} do not pair one-to-one with note sections {numbered}")
    want = {"recsec:intro": "I", "recsec:limitations": "I", "recsec:negweight": "I", "recsec:repro": "I",
            "recsec:methods": "I", "recsec:supplementary": "I",
            "app:statistical-methods": "III", "app:supplementary-results": "III"}
    for lbl, p in want.items():
        if part_of.get(num(lbl, rlab)) != p:
            bad.append(f"{lbl} ({num(lbl, rlab)}) is in Part {part_of.get(num(lbl, rlab))!r}, not Part {p}")
    if parts != ["I", "II", "III"]:
        bad.append(f"records parts {parts} != ['I', 'II', 'III']")
    return bad


def records_map_cmd(note: Path) -> int:
    bad = rmap_check(note)
    for b in bad:
        print("  FAIL " + b)
    print(f"RECORDS-MAP-AUX :: {'PASS' if not bad else 'FAIL'} ({len(bad)} problem(s))")
    return 1 if bad else 0


def records_map_self_test(note: Path) -> int:
    """The real aux files pass; each planted defect fails."""
    base = {f: (note / f).read_text(errors="replace") for f in ("main_note.aux", "main_records.aux", "main_records.tex")}
    para = rmap_paragraph(base["main_records.tex"])
    mut = [
        ("note gains Appendix B", "main_note.aux", None,
         r"\@writefile{toc}{\contentsline {section}{\numberline {B}X}{1}{appendix.B}}" + "\n"),
        ("paragraph drops the note's appendix", "main_records.tex",
         "for its Appendix~\\ref{app:reproducibility}.", "for its reproducibility appendix."),
        ("records loses Part III", "main_records.aux", "{part}{III\\hspace", "{part}{IIX\\hspace"),
        ("literal note numbers", "main_records.tex", "Sections~\\ref{sec:part-intro}--\\ref{sec:discussion-and-conclusions}",
         "Sections~1--6"),
        ("unresolved ref", "main_records.tex", "\\ref{recsec:repro}", "\\ref{recsec:nope}"),
        ("paragraph missing", "main_records.tex", RMAP_PARA_START, "Part~I is"),
        ("aux missing", "main_note.aux", "DELETE", None),
    ]
    fails = 0
    with tempfile.TemporaryDirectory() as td:
        w = Path(td)
        for f, s in base.items():
            (w / f).write_text(s)
        ok0 = not rmap_check(w)
        print(f"  {'ok' if ok0 else 'FAIL'}  real build passes")
        fails += not ok0
        for name, f, old, new in mut:
            for g, s in base.items():
                (w / g).write_text(s)
            if old == "DELETE":
                (w / f).unlink()
            elif old is None:
                (w / f).write_text(base[f] + new)
            else:
                if base[f].count(old) < 1:
                    print(f"  FAIL  {name}: anchor not found")
                    fails += 1
                    continue
                (w / f).write_text(base[f].replace(old, new, 1))
            caught = bool(rmap_check(w))
            print(f"  {'caught' if caught else 'MISSED'}  {name}")
            fails += not caught
    print(f"RECORDS-MAP-SELFTEST :: {'PASS' if not fails else 'FAIL'} ({len(mut)} mutants, para {len(para)} chars)")
    return 1 if fails else 0


def main(argv: list[str]) -> int:
    args = list(argv)
    ledger = None
    if "--ledger" in args:
        i = args.index("--ledger")
        ledger = Path(args[i + 1])
        del args[i:i + 2]
    if len(args) >= 3 and args[0] == "inventory":
        inv = inventory_post(Path(args[1])) if "--post-move" in args else inventory(Path(args[1]))
        if "--sha" in args:
            inv = {"_base_sha": args[args.index("--sha") + 1],
                   "_derived_by": "docs/analysis-note/check_note_records.py inventory", **inv}
        Path(args[2]).write_text(json.dumps(inv, indent=1) + "\n")
        print({k: (len(v) if not isinstance(v, str) else v) for k, v in inv.items()})
        return 0
    if len(args) >= 3 and args[0] == "short-inventory":
        if "--sha" not in args:
            print(__doc__)
            return 2
        out = short_inventory(Path(args[1]), args[args.index("--sha") + 1])
        Path(args[2]).write_text(json.dumps(out, indent=1) + "\n")
        print(f"short-inventory: {len(out['record_short'])} base short blocks at {out['_base_sha']}")
        return 0
    if args and args[0] == "pin" and len(args) <= 2:
        return pin(Path(args[1]) if len(args) == 2 else Path(__file__).resolve().parent)
    if args == ["--self-test-pin"]:
        return pin_self_test()
    if args and args[0] == "entry-numbers":
        flags = [a for a in args[1:] if a.startswith("--")]
        rest = [a for a in args[1:] if not a.startswith("--")]
        note = Path(rest[0]) if rest else Path(__file__).resolve().parent
        mode = {(): "write", ("--check",): "check", ("--check-aux",): "check-aux"}.get(tuple(flags))
        if mode is None or len(rest) > 1:
            print(__doc__)
            return 2
        return entry_numbers_cmd(note, mode)
    if args and args[0] == "records-map":
        rest = [a for a in args[1:] if a != "--check-aux"]
        if "--check-aux" not in args[1:] or len(rest) > 1:
            print(__doc__)
            return 2
        return records_map_cmd(Path(rest[0]) if rest else Path(__file__).resolve().parent)
    if args == ["--self-test-records-map"]:
        return records_map_self_test(Path(__file__).resolve().parent)
    if args == ["--self-test-entry-numbers"]:
        return entry_numbers_self_test(Path(__file__).resolve().parent)
    if len(args) == 2 and args[0] == "redit-digest":
        for para in paragraphs(Path(args[1]).read_text(errors="replace")):
            print(digest(para), para[:80])
        return 0
    if len(args) == 3 and args[0] in ("probe", "--self-test"):
        base, new = Path(args[1]), Path(args[2])
        ledger = ledger or new / LEDGER
        return (probe if args[0] == "probe" else self_test)(base, new, ledger)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
