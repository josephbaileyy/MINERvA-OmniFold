#!/usr/bin/env python3
"""Offline check: every cited bib entry agrees with the committed citation ledger (citation_ledger.tsv).

DIR-OK-CITATION-LEDGER-1220 (director, 2026-12-20, after note-exec's cite-key audit 148d17a9). The ledger maps each
texkey cited in docs/analysis-note/*.tex to its INSPIRE record: arXiv number, DOI, journal, volume and first page,
with the source URL and the fetch time. fetch_citation_ledger.py writes it (network, run by hand). This file reads
it with no network and fails on any drift:

  L1  every texkey cited in the active text of docs/analysis-note/*.tex has exactly one ledger row;
  L2  every ledger row names a texkey that is cited and that exists in publication.bib or technote.bib;
  L3  for a row with status "ok": the bib entry's eprint, DOI (case-folded), journal (letters and digits only),
      volume and first page (leading zeros dropped) each equal the
      ledger's value where the ledger has one, and none of them is missing from the bib;
  L5  an EXCEPTIONS entry must still suppress at least one L3 failure, and its key must be cited;
  L4  a row whose status is not "ok" (not-found, not-unique, no-identifier, multi-doi) is reported, not failed:
      the ledger records that INSPIRE gives no single answer, and the bib is not checked against it.

values*.tex files are never read (director ruling 2026-12-19, item 7): they carry no citations, and the scan of
\\cite commands skips them by name.

usage: check_citation_ledger.py [--self-test]
Exit 0 when every check passes, 1 on any failure.
"""
from __future__ import annotations

import csv
import fnmatch
import io
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEDGER = "citation_ledger.tsv"
BIBS = ("publication.bib", "technote.bib")
COLUMNS = ("texkey", "bib", "query", "hits", "inspire_recid", "arxiv", "doi", "journal", "volume", "page",
           "source_url", "fetched_utc", "status")
CHECKED = ("arxiv", "doi", "journal", "volume", "page")
# Reviewed exceptions: a routed key whose bib entry is NOT changed to the ledger, with the reason. Its L3 failures are
# reported as notes. An exception that no longer suppresses anything (the key matches, or is not cited) FAILS (L5).
EXCEPTIONS = {
    "Golan:2012wx": ("texkey collision: INSPIRE's Golan:2012wx is PRC 86 015505 (arXiv 1202.4197, 'Final State "
                     "Interactions Effects in Neutrino-Nucleus Interactions'); the bib entry is the NuWro proceedings "
                     "(DOI 10.1016/j.nuclphysbps.2012.09.136). Cited in Ben-frozen sec_intro.tex:17 and "
                     "sec2_datasets.tex:15, so routed 2026-12-20 (note-exec); the entry is not changed."),
    "Gran:2013kda": ("the bib lacks the DOI 10.1103/PhysRevD.88.113007 that INSPIRE gives for its arXiv 1307.8105. "
                     "Cited in Ben-frozen sec2_datasets.tex:13, so routed 2026-12-20 (note-exec) rather than edited."),
}
CITE = re.compile(r"\\[a-zA-Z]*cite[a-zA-Z]*\*?(?:\[[^\]]*\]){0,2}\{([^}]*)\}")
ENTRY = re.compile(r"^@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)(?=^@|\Z)", re.S | re.M)


def is_values(name: str) -> bool:
    return fnmatch.fnmatchcase(Path(name).name.lower(), "values*")


def tex_sources(root: Path = HERE) -> dict[str, str]:
    """The top-level .tex files, values*.tex excluded by name before any read."""
    return {p.name: p.read_text() for p in sorted(root.glob("*.tex")) if not is_values(p.name)}


def cited_keys(sources: dict[str, str]) -> dict[str, list[tuple[str, int]]]:
    """texkey -> [(file, line)] for \\cite-family commands in the active text (before an unescaped %)."""
    out: dict[str, list[tuple[str, int]]] = {}
    for name, text in sources.items():
        if is_values(name):
            continue
        for n, line in enumerate(text.split("\n"), 1):
            m = re.search(r"(?<!\\)%", line)
            for c in CITE.finditer(line[:m.start()] if m else line):
                for k in c.group(1).split(","):
                    if k.strip():
                        out.setdefault(k.strip(), []).append((name, n))
    return out


def fields(body: str) -> dict[str, str]:
    """name -> value for every `name = {…}` / `name = "…"` / `name = bare` in an entry body, braces balanced, so that
    several fields on one line (`year = {2025}, eprint = {2510.11708},`) are all read. Outer braces are dropped."""
    out, i, n = {}, 0, len(body)
    while True:
        m = re.compile(r"([A-Za-z][\w\-]*)\s*=\s*").search(body, i)
        if not m:
            return out
        j = m.end()
        if j < n and body[j] in "{\"":
            close, depth, k = ("}" if body[j] == "{" else "\""), 0, j
            while k < n:
                c = body[k]
                if body[j] == "{":
                    depth += (c == "{") - (c == "}")
                    if depth == 0:
                        break
                elif k > j and c == "\"" and body[k - 1] != "\\":
                    break
                k += 1
            val, i = body[j + 1:k], k + 1
        else:
            mm = re.compile(r"[^,\s}]+").match(body, j)
            val, i = (mm.group(0), mm.end()) if mm else ("", j)
        out.setdefault(m.group(1).lower(), re.sub(r"\s+", " ", unwrap(val.strip())).strip())


def unwrap(v: str) -> str:
    """Drop outer {…} layers only where one pair encloses the whole value ({{X {Y} z}} -> X {Y} z)."""
    while len(v) >= 2 and v[0] == "{" and v[-1] == "}":
        depth = 0
        for i, c in enumerate(v):
            depth += (c == "{") - (c == "}")
            if depth == 0 and i < len(v) - 1:
                return v
        v = v[1:-1].strip()
    return v


def field(body: str, name: str) -> str:
    return fields(body).get(name.lower(), "")


def parse_bibs(texts: dict[str, str]) -> dict[str, dict[str, str]]:
    """texkey -> {bib, type, line, eprint, doi, volume, page, journal}. A key in two places is an error (raised)."""
    out: dict[str, dict[str, str]] = {}
    for bib, text in texts.items():
        for m in ENTRY.finditer(text):
            key, body = m.group(2), m.group(3)
            if key in out:
                raise ValueError(f"texkey {key} is defined twice ({out[key]['bib']} and {bib})")
            out[key] = {"bib": bib, "type": m.group(1).lower(), "line": str(text[:m.start()].count("\n") + 1),
                        "eprint": field(body, "eprint"), "doi": field(body, "doi"), "volume": field(body, "volume"),
                        "page": re.split(r"\s*-+\s*", field(body, "pages"))[0] if field(body, "pages") else "",
                        "journal": field(body, "journal")}
    return out


def read_ledger(text: str) -> list[dict[str, str]]:
    rows = list(csv.DictReader(io.StringIO("\n".join(ln for ln in text.split("\n") if not ln.startswith("#"))),
                               delimiter="\t"))
    if rows and tuple(rows[0].keys()) != COLUMNS:
        raise ValueError(f"ledger columns {tuple(rows[0].keys())} != {COLUMNS}")
    return rows


def norm(col: str, v: str) -> str:
    """DOIs compare case-folded; arXiv numbers without an "arXiv:" prefix or a version suffix."""
    v = v.strip()
    if col == "doi":
        return v.lower()
    if col == "arxiv":
        return re.sub(r"v\d+$", "", re.sub(r"(?i)^arxiv:", "", v))
    if col == "journal":  # "Phys. Rev. D" (bib) == "Phys.Rev.D" (INSPIRE)
        return re.sub(r"[^a-z0-9]", "", v.lower())
    if col == "page" and v.isdigit():  # a SciPost or JHEP article number: "012" == "12"
        return v.lstrip("0") or "0"
    return v


def check(ledger_text: str, bib_texts: dict[str, str], sources: dict[str, str],
          exceptions: dict[str, str] | None = None) -> tuple[list[str], list[str]]:
    """(failures, notes). Pure: no file or network access."""
    exceptions = EXCEPTIONS if exceptions is None else exceptions
    fails, notes = [], []
    try:
        rows = read_ledger(ledger_text)
        bib = parse_bibs(bib_texts)
    except ValueError as e:
        return [f"L0 {e}"], notes
    cited = cited_keys(sources)
    by_key: dict[str, list[dict[str, str]]] = {}
    for r in rows:
        by_key.setdefault(r["texkey"], []).append(r)
    for k in sorted(cited):  # L1
        n = len(by_key.get(k, []))
        if n != 1:
            fails.append(f"L1 {k}: cited at {cited[k][0][0]}:{cited[k][0][1]} but has {n} ledger rows (want 1)")
    for k in sorted(by_key):  # L2
        if k not in cited:
            fails.append(f"L2 {k}: has a ledger row but is not cited in any docs/analysis-note/*.tex")
        if k not in bib:
            fails.append(f"L2 {k}: has a ledger row but no entry in {' or '.join(BIBS)}")
    for k, rs in sorted(by_key.items()):
        if len(rs) != 1 or k not in bib:
            continue
        r, e = rs[0], bib[k]
        if r["bib"] != e["bib"]:
            fails.append(f"L3 {k}: ledger says {r['bib']}, entry is in {e['bib']}")
        if r["status"] != "ok":  # L4
            notes.append(f"L4 {k} ({e['bib']}:{e['line']}): ledger status {r['status']} ({r['query']}, "
                         f"{r['hits']} hits); bib not checked")
            continue
        mine = []
        for col in CHECKED:  # L3
            want = r[col]
            have = e["eprint"] if col == "arxiv" else e[col]
            if not want:
                continue
            if not have:
                mine.append(f"L3 {k} ({e['bib']}:{e['line']}): {col} missing from the bib; ledger has {want}")
            elif norm(col, have) != norm(col, want):
                mine.append(f"L3 {k} ({e['bib']}:{e['line']}): {col} is {have} in the bib, {want} in the ledger")
        if k in exceptions:
            notes += [f"excepted, routed: {m}" for m in mine]
            if not mine:
                fails.append(f"L5 {k}: EXCEPTIONS entry no longer suppresses anything; remove it")
        else:
            fails += mine
    for k in sorted(set(exceptions) - set(cited)):
        fails.append(f"L5 {k}: EXCEPTIONS entry names a key that is not cited")
    return fails, notes


def load() -> tuple[str, dict[str, str], dict[str, str]]:
    return ((HERE / LEDGER).read_text(), {b: (HERE / b).read_text() for b in BIBS}, tex_sources())


def main(argv: list[str]) -> int:
    if argv[:1] == ["--self-test"]:
        import test_check_citation_ledger as t  # noqa: E402  (the pytest cases, run here without pytest)
        return t.run_all()
    ledger, bibs, sources = load()
    fails, notes = check(ledger, bibs, sources)
    for line in notes:
        print(f"  note {line}")
    for line in fails:
        print(f"  FAIL {line}")
    rows = read_ledger(ledger)
    ok = sum(r["status"] == "ok" for r in rows)
    print(f"CITATION-LEDGER :: {'FAIL' if fails else 'PASS'} ({len(rows)} rows, {ok} ok and checked, "
          f"{len(rows) - ok} reported, {len(fails)} failures)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    sys.exit(main(sys.argv[1:]))
