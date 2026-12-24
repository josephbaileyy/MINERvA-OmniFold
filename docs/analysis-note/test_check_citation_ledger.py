"""Offline tests for check_citation_ledger.py (no network): the committed files pass, and each kind of drift fails.

Each plant edits an in-memory copy of the real ledger, bib or .tex sources, then asserts the exact rule that must
fire. Run with pytest, or with `python3 check_citation_ledger.py --self-test` (run_all below, no pytest needed).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_citation_ledger as chk  # noqa: E402

KEY = "MINERvA:2015pi0"  # an "ok" row in technote.bib with eprint, DOI, journal, volume and pages


def base():
    ledger, bibs, sources = chk.load()
    return ledger, dict(bibs), dict(sources)


def entry_span(text: str, key: str) -> tuple[int, int]:
    m = re.search(r"^@\w+\s*\{\s*" + re.escape(key) + r"\s*,.*?^\}", text, re.S | re.M)
    assert m, key
    return m.start(), m.end()


def edit_entry(bibs: dict[str, str], key: str, pat: str, new: str) -> None:
    b = next(b for b, t in bibs.items() if re.search(r"\{\s*" + re.escape(key) + r"\s*,", t))
    s, e = entry_span(bibs[b], key)
    body, n = re.subn(pat, new, bibs[b][s:e], count=1)
    assert n == 1, (key, pat)
    bibs[b] = bibs[b][:s] + body + bibs[b][e:]


def fails_of(ledger, bibs, sources, exceptions=None):
    return chk.check(ledger, bibs, sources, exceptions)[0]


def has(fails, rule, key, what=""):
    return any(f.startswith(f"{rule} {key}") and what in f for f in fails)


def test_committed_files_pass():
    assert fails_of(*base()) == []


def test_every_cited_key_has_a_row_and_every_ok_row_was_checked():
    ledger, bibs, sources = base()
    rows = chk.read_ledger(ledger)
    assert {r["texkey"] for r in rows} == set(chk.cited_keys(sources))
    assert sum(r["status"] == "ok" for r in rows) >= 90


def test_a_changed_doi_fails():
    ledger, bibs, sources = base()
    edit_entry(bibs, KEY, r"doi = \{[^}]*\}", "doi = {10.1016/j.physletb.2015.07.040}")
    assert has(fails_of(ledger, bibs, sources), "L3", KEY, "doi is 10.1016/j.physletb.2015.07.040")


def test_a_changed_eprint_fails():
    ledger, bibs, sources = base()
    edit_entry(bibs, KEY, r"eprint\s*=\s*\{[^}]*\}", "eprint = {1503.99999}")
    assert has(fails_of(ledger, bibs, sources), "L3", KEY, "arxiv is 1503.99999")


def test_a_changed_volume_page_or_journal_fails():
    for pat, new, what in ((r"volume = \{[^}]*\}", "volume = {748}", "volume is 748"),
                           (r"pages = \{[^}]*\}", "pages = {131}", "page is 131"),
                           (r"journal = \{[^}]*\}", "journal = {Phys. Rev. B}", "journal is Phys. Rev. B")):
        ledger, bibs, sources = base()
        edit_entry(bibs, KEY, pat, new)
        assert has(fails_of(ledger, bibs, sources), "L3", KEY, what), what


def test_a_removed_doi_fails_as_missing():
    ledger, bibs, sources = base()
    edit_entry(bibs, KEY, r"\n\s*doi = \{[^}]*\},", "")
    assert has(fails_of(ledger, bibs, sources), "L3", KEY, "doi missing from the bib")


def test_case_prefix_version_and_leading_zeros_are_not_drift():
    ledger, bibs, sources = base()
    edit_entry(bibs, KEY, r"doi = \{([^}]*)\}", lambda m: "doi = {" + m.group(1).upper() + "}")
    edit_entry(bibs, KEY, r"eprint\s*=\s*\{([^}]*)\}", lambda m: "eprint = {arXiv:" + m.group(1) + "v3}")
    assert not has(fails_of(ledger, bibs, sources), "L3", KEY)
    assert chk.norm("page", "012") == chk.norm("page", "12") and chk.norm("page", "L051504") == "L051504"


def test_a_cited_key_without_a_row_fails():
    ledger, bibs, sources = base()
    lines = [ln for ln in ledger.split("\n") if not ln.startswith(KEY + "\t")]
    assert has(fails_of("\n".join(lines), bibs, sources), "L1", KEY, "has 0 ledger rows")


def test_a_duplicated_row_fails():
    ledger, bibs, sources = base()
    row = next(ln for ln in ledger.split("\n") if ln.startswith(KEY + "\t"))
    assert has(fails_of(ledger + row + "\n", bibs, sources), "L1", KEY, "has 2 ledger rows")


def test_a_new_cite_without_a_row_fails():
    ledger, bibs, sources = base()
    bibs["technote.bib"] += "\n@article{Planted:2026zzz,\n  title = {{X}},\n  eprint = {2601.00001},\n}\n"
    sources["sec5_xsec.tex"] += "\nA planted sentence~\\cite{Planted:2026zzz}.\n"
    assert has(fails_of(ledger, bibs, sources), "L1", "Planted:2026zzz", "has 0 ledger rows")


def test_a_row_for_an_uncited_or_missing_entry_fails():
    ledger, bibs, sources = base()
    for name in sources:
        sources[name] = sources[name].replace("\\cite{" + KEY + "}", "")
    assert has(fails_of(ledger, bibs, sources), "L2", KEY, "not cited")
    ledger, bibs, sources = base()
    s, e = entry_span(bibs["technote.bib"], KEY)
    bibs["technote.bib"] = bibs["technote.bib"][:s] + bibs["technote.bib"][e:]
    assert has(fails_of(ledger, bibs, sources), "L2", KEY, "no entry in")


def test_a_comment_or_a_values_file_does_not_count_as_a_cite():
    src = {"sec5_xsec.tex": "text % \\cite{OnlyInComment}\n", "values_landed.tex": "\\cite{OnlyInValues}\n",
           "Values_X.tex": "\\cite{OnlyInValuesUpper}\n"}
    assert chk.cited_keys(src) == {}


def test_a_stale_or_uncited_exception_fails():
    ledger, bibs, sources = base()
    f = fails_of(ledger, bibs, sources, {**chk.EXCEPTIONS, KEY: "planted: matches the ledger, so stale"})
    assert has(f, "L5", KEY, "no longer suppresses")
    f = fails_of(ledger, bibs, sources, {**chk.EXCEPTIONS, "NotCited:2026": "planted"})
    assert has(f, "L5", "NotCited:2026", "not cited")


def test_without_its_exception_a_routed_key_fails():
    ledger, bibs, sources = base()
    f = fails_of(ledger, bibs, sources, {k: v for k, v in chk.EXCEPTIONS.items() if k != "Golan:2012wx"})
    assert has(f, "L3", "Golan:2012wx", "doi is 10.1016/j.nuclphysbps.2012.09.136")


def test_a_row_that_is_not_ok_is_reported_not_checked():
    ledger, bibs, sources = base()
    row = next(r for r in chk.read_ledger(ledger) if r["status"] == "not-found")
    edit_entry(bibs, row["texkey"], r"eprint\s*=\s*\{[^}]*\}", "eprint = {0000.00000}")
    fails, notes = chk.check(ledger, bibs, sources)
    assert not any(row["texkey"] in f for f in fails)
    assert any(n.startswith(f"L4 {row['texkey']}") for n in notes)


def test_a_key_defined_twice_and_bad_ledger_columns_fail():
    ledger, bibs, sources = base()
    s, e = entry_span(bibs["technote.bib"], KEY)
    bibs["publication.bib"] += "\n" + bibs["technote.bib"][s:e] + "\n"
    assert any(f.startswith("L0 texkey " + KEY) for f in fails_of(ledger, bibs, sources))
    ledger, bibs, sources = base()
    bad = ledger.replace("\tstatus\n", "\tstate\n", 1)
    assert any(f.startswith("L0 ledger columns") for f in fails_of(bad, bibs, sources))


def test_the_field_parser_reads_several_fields_on_one_line():
    got = chk.fields("  year = {2025}, eprint = {2510.11708},\n  title = {{X {Y} z}}, volume = 26,\n")
    assert got == {"year": "2025", "eprint": "2510.11708", "title": "X {Y} z", "volume": "26"}


def run_all() -> int:
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    bad = 0
    for n, f in tests:
        try:
            f()
            print(f"  ok   {n}")
        except AssertionError as e:
            bad += 1
            print(f"  FAIL {n}: {e}")
    print(f"CITATION-LEDGER self-test :: {'FAIL' if bad else 'PASS'} ({len(tests)} cases)")
    return 1 if bad else 0
