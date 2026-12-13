#!/usr/bin/env python3
"""EAVAIL139-V1 Option R, C-PUBLISH: build manifest.tsv from the curated items.tsv (the spec agreed with
journal-editor, 2026-12-04; OPTR scoping, "The C-PUBLISH manifest spec").

items.tsv (curated, committed) gives each item: its id, kind, the macro patterns it owns, any literal sites
(file|anchor), a file filter, its section-5 row (D<line> of the pinned declaration), clause, disposition, receipt,
qualifier, withheld anchor and note. This builder expands and checks, deterministically, and FAILS CLOSED:

- every macro pattern expands against the macros the committed values files define (values_fived16.tex fv@*,
  values_landed.tex lr@*); a pattern matching nothing refuses;
- note_sites: each printed use of an item's macros (\\fvval{m} / \\lrval{m} in the note, the primer and the records
  build, after check_sec4's text(): comments stripped, whitespace collapsed), filtered by the item's `files`, becomes
  file:anchor with the anchor EXACTLY ONCE in that file's text() (widened word by word until unique); a literal
  site's anchor must already occur exactly once;
- sec_label: per site, the nearest preceding \\label{sec:...} or \\label{app:...} in that file's text();
- s5_row: the section-5 row's first words, the shortest prefix of at least four words (or the whole row
  title if shorter) that no other row shares;
- coverage: every key of make_values_fived16.READOUTS / NOPL_READOUTS and make_values_landed.READOUTS has at least
  one item, and every macro the posted note prints belongs to at least one item;
- dispositions are REBUILD / LABEL-135 / WITHHOLD / UNAFFECTED; a WITHHOLD row names its withheld anchor
  (file|anchor, exactly once now; journal-editor binds it ABSENT after the rewrite); with
  --strict, no UNRESOLVED row may remain;
- conflicts: a printed macro owned by items of different dispositions is listed in the build report (the
  mixed-evidence rule decides it; the report is committed beside the manifest).

Usage: build_manifest.py [--strict] [--check]   (--check compares a fresh build with the committed manifest.tsv)
"""
from __future__ import annotations

import fnmatch
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
AN = REPO / "docs/analysis-note"
DECL = REPO / "docs/orchestration/state/v2-20261130/eavail139/v1-declaration/EAVAIL139-V1-DECLARATION.md"
GROUPS = {
    "note": "sec_intro sec2_datasets sec3_strategy sec4_closure sec5_xsec sec6_conclusions "
            "appD_reproducibility app_bkg_closure main_note".split(),  # app_bkg_closure: Q12's appendix (2026-12-12)
    "primer": ["primer_body"],
    "records": "records_earlier_labels records_r01_intro records_r02_method records_r03_twod sec_tension "
               "records_r04_higherdim sec_fps records_r05_sixteen records_r06_limitations sec_q1_limitations "
               "records_r07_statistics records_r08_negweight records_r09_supplementary records_r10_reproducibility "
               "app_release_records app_codebase_records app_provenance app_history app_verification records_estimators "
               "records_results_index records_noteapp_statmethods records_noteapp_supplementary records_r11_trim "
               "records_r12_sec4 records_r13_sec5 records_r14_appA records_r15_captions records_r16_appA_2801 records_r17_joseph_sec6_flux main_records".split(),  # records_r11_trim: the trim round's earlier wording (2026-12-08);
    # records_r12_sec4: the Sec. 4 rewrite's earlier wording (2026-12-08)
    # records_r14_appA: App. A round 1's earlier wording (2026-12-10)
    # records_r15_captions: the caption round's earlier captions (2026-12-10)
    # records_r16_appA_2801: App. A.1's 2,801-row sentence, earlier wording (2026-12-10)
    # records_r17_joseph_sec6_flux: Joseph's Sec. 6 / shared-flux decisions, earlier wording (2026-12-10)
}
DISPOSITIONS = ("REBUILD", "LABEL-135", "WITHHOLD", "UNAFFECTED")
ITEM_COLS = ["item_id", "kind", "macros", "literal_sites", "files", "s5_ref", "clause", "disposition", "receipt",
             "qualifier_id", "withheld_text", "note"]
OUT_COLS = ["item_id", "kind", "macros", "note_sites", "sec_label", "s5_row", "clause", "disposition", "receipt",
            "qualifier_id", "withheld_text", "note"]


class Fail(Exception):
    pass


def text(src: str) -> str:
    """check_sec4_receipts.text(): LaTeX comments removed, whitespace collapsed."""
    return re.sub(r"\s+", " ", re.sub(r"(?<!\\)%[^\n]*", "", src))


def defined() -> set[str]:
    fv = re.findall(r"\\@namedef\{fv@([^}]*)\}", (AN / "values_fived16.tex").read_text())
    lr = re.findall(r"\\@namedef\{lr@([^}]*)\}", (AN / "values_landed.tex").read_text())
    return set(fv) | set(lr)


def sources() -> dict[str, str]:
    return {f"{n}.tex": text((AN / f"{n}.tex").read_text()) for g in GROUPS.values() for n in g}


def group_of(name: str) -> str:
    return next(g for g, ns in GROUPS.items() if name[:-4] in ns)


def expand(pattern: str, names: set[str]) -> set[str]:
    """brace alternation {a,b}, ranges R00…R15, placeholders {X} (any run without spaces) and * globs"""
    m = re.search(r"\{([^{}]*,[^{}]*)\}", pattern)
    if m:
        return set().union(*(expand(pattern[:m.start()] + a + pattern[m.end():], names) for a in m.group(1).split(",")))
    rx = ""
    i = 0
    while i < len(pattern):
        if pattern.startswith("R00…R15", i):
            rx += r"R(?:0[0-9]|1[0-5])"; i += 7; continue
        c = pattern[i]
        if c == "*":
            rx += r"[^ ]*"
        elif c == "{":
            j = pattern.index("}", i); rx += r"[^ ]+"; i = j + 1; continue
        else:
            rx += re.escape(c)
        i += 1
    r = re.compile("^" + rx + "$")
    return {n for n in names if r.match(n)}


def unique_anchor(t: str, pos: int, length: int) -> str:
    """the smallest window around t[pos:pos+length], grown a word at a time each side, whose EMITTED (stripped) form
    occurs once in t (JE, 2026-12-05: the space-padded window was tested, so a stripped anchor could occur twice)"""
    a, b = pos, pos + length
    while True:
        w = t[a:b].strip()
        if w and t.count(w) == 1:
            return w
        if a == 0 and b == len(t):
            raise Fail(f"no unique window around {t[pos:pos + length]!r}")
        na = t.rfind(" ", 0, max(a - 1, 0)); a = 0 if na < 0 else na
        nb = t.find(" ", b + 1); b = len(t) if nb < 0 else nb


def label_before(t: str, pos: int) -> str:
    labs = list(re.finditer(r"\\label\{((?:sec|app):[^}]*)\}", t[:pos]))
    return labs[-1].group(1) if labs else "-"


def s5_rows() -> dict[str, str]:
    """{"D<line>": first words} for the declaration's section-5 table rows"""
    lines = DECL.read_text().splitlines()
    rows = {}
    for i, l in enumerate(lines, 1):
        if l.startswith("| ") and i > 1 and "| disposition |" not in l and not l.startswith("|---") and \
                any("## 5." in x for x in lines[:i]) and not any("## 6." in x for x in lines[:i]):
            words = re.sub(r"[*`]", "", l.strip("| ").split(" | ")[0]).split()
            rows[f"D{i}"] = words
    out = {}
    for k, w in rows.items():
        for n in range(min(4, len(w)), len(w) + 1):
            pre = " ".join(w[:n])
            if not any(" ".join(v[:n]) == pre for j, v in rows.items() if j != k):
                out[k] = pre
                break
        else:
            raise Fail(f"section-5 row {k} has no unique prefix")
    return out


def read_items(path: Path) -> list[dict]:
    lines = path.read_text().splitlines()
    if lines[0].split("\t") != ITEM_COLS:
        raise Fail(f"{path.name}: header is not {ITEM_COLS}")
    items = []
    for n, l in enumerate(lines[1:], 2):
        c = l.split("\t")
        if len(c) != len(ITEM_COLS):
            raise Fail(f"{path.name}:{n}: {len(c)} columns")
        items.append(dict(zip(ITEM_COLS, c)))
    ids = [i["item_id"] for i in items]
    if len(set(ids)) != len(ids):
        raise Fail("duplicate item_id")
    return items


def generator_keys() -> set[str]:
    sys.path.insert(0, str(AN))
    import make_values_fived16 as F
    import make_values_landed as L
    return ({f"fived16:with:{k}" for k in F.READOUTS} | {f"fived16:nopl:{k}" for k in F.NOPL_READOUTS}
            | {f"landed:-:{k}" for k in L.READOUTS})


def build(items_path: Path, strict: bool):
    items = read_items(items_path)
    names, src, s5 = defined(), sources(), s5_rows()
    uses = {}                                                     # macro -> [(file, pos, len)]
    for f, t in src.items():
        for m in re.finditer(r"\\(?:fvval|lrval)\{([^}]+)\}", t):
            uses.setdefault(m.group(1), []).append((f, m.start(), m.end() - m.start()))
    owned, rows, report = {}, [], []
    for it in items:
        if it["disposition"] not in DISPOSITIONS and not (it["disposition"] == "UNRESOLVED" and not strict):
            raise Fail(f"{it['item_id']}: disposition {it['disposition']!r}")
        if it["disposition"] == "WITHHOLD" and it["withheld_text"] == "-":
            raise Fail(f"{it['item_id']}: a WITHHOLD row names no withheld anchor")
        if it["withheld_text"] != "-":                         # file|anchor, the sentence JE binds ABSENT after (b)
            wf, _, wa = it["withheld_text"].partition("|")
            if wf not in src or src[wf].count(wa) != 1:
                raise Fail(f"{it['item_id']}: withheld anchor {it['withheld_text']!r} is not exactly once in {wf}")
        macros = set()
        for p in it["macros"].split():
            if p == "-":
                continue
            got = expand(p, names)
            if not got:
                raise Fail(f"{it['item_id']}: the macro pattern {p!r} matches nothing defined")
            macros |= got
        files = it["files"].split() if it["files"] != "-" else ["*"]
        sites, labels = [], []
        for m in sorted(macros):
            for f, pos, ln in uses.get(m, []):
                if not any(fnmatch.fnmatch(f, g) or g == group_of(f) for g in files):
                    continue
                owned.setdefault(m, set()).add(it["disposition"])
                sites.append(f"{f}:{unique_anchor(src[f], pos, ln)}")
                labels.append(label_before(src[f], pos))
        for s in it["literal_sites"].split(";") if it["literal_sites"] != "-" else []:
            f, anchor = s.split("|", 1)
            t = src.get(f)
            if t is None:
                raise Fail(f"{it['item_id']}: literal site file {f} is not a note, primer or records source")
            n = t.count(anchor)
            if n != 1:
                raise Fail(f"{it['item_id']}: literal anchor {anchor!r} occurs {n} times in {f}")
            sites.append(f"{f}:{anchor}")
            labels.append(label_before(t, t.index(anchor)))
        if it["s5_ref"] != "-" and it["s5_ref"] not in s5:
            raise Fail(f"{it['item_id']}: section-5 row {it['s5_ref']} is not a row of the declaration")
        rows.append({"item_id": it["item_id"], "kind": it["kind"], "macros": " ".join(sorted(macros)) or "-",
                     "note_sites": " ; ".join(sites) or "-", "sec_label": " ; ".join(labels) or "-",
                     "s5_row": s5.get(it["s5_ref"], "-"), "clause": it["clause"], "disposition": it["disposition"],
                     "receipt": it["receipt"], "qualifier_id": it["qualifier_id"],
                     "withheld_text": it["withheld_text"], "note": it["note"]})
    base = {i["item_id"].split("#")[0] for i in items}
    miss = sorted(generator_keys() - base)
    if miss:
        raise Fail(f"generator keys with no item: {miss[:8]} ({len(miss)})")
    for r in rows:                         # fail closed: every emitted anchor is exactly once in its file's text()
        for site in r["note_sites"].split(" ; ") if r["note_sites"] != "-" else []:
            f, anchor = site.split(":", 1)
            if src[f].count(anchor) != 1:
                raise Fail(f"{r['item_id']}: emitted anchor {anchor!r} occurs {src[f].count(anchor)} times in {f}")
    printed = {m for m, us in uses.items() if any(group_of(f) == "note" for f, _, _ in us)}
    unowned = sorted(printed - set(owned))
    if unowned:
        raise Fail(f"printed note macros owned by no item: {unowned[:12]} ({len(unowned)})")
    for m in sorted(owned):
        if len(owned[m]) > 1:
            report.append(f"CONFLICT\t{m}\t{','.join(sorted(owned[m]))}")
    unres = [r["item_id"] for r in rows if r["disposition"] == "UNRESOLVED"]
    report += [f"UNRESOLVED\t{u}" for u in unres]
    rows.sort(key=lambda r: r["item_id"])
    text_out = "\t".join(OUT_COLS) + "\n" + "".join("\t".join(r[k] for k in OUT_COLS) + "\n" for r in rows)
    return text_out, report


def main(argv):
    strict, check = "--strict" in argv, "--check" in argv
    try:
        out, report = build(HERE / "items.tsv", strict)
    except Fail as e:
        print(f"C-PUBLISH-MANIFEST :: FAIL {e}")
        return 1
    rep = "".join(l + "\n" for l in report)
    if check:
        same = (HERE / "manifest.tsv").read_text() == out and (HERE / "build-report.tsv").read_text() == rep
        print(f"C-PUBLISH-MANIFEST :: {'PASS' if same else 'FAIL (stale: rebuild)'}")
        return 0 if same else 1
    (HERE / "manifest.tsv").write_text(out)
    (HERE / "build-report.tsv").write_text(rep)
    print(f"C-PUBLISH-MANIFEST :: built {out.count(chr(10)) - 1} rows, sha256 "
          f"{hashlib.sha256(out.encode()).hexdigest()}; report {len(report)} lines")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
