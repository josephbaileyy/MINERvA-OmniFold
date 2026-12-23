#!/usr/bin/env python3
"""Write citation_ledger.tsv from the public INSPIRE literature API (NETWORK; run by hand, never in CI).

DIR-OK-CITATION-LEDGER-1220 (director, 2026-12-20). For each texkey cited in docs/analysis-note/*.tex (values*.tex
never read), one row: the query sent, the hit count, and, for a unique hit, INSPIRE's record id, arXiv number, DOI,
journal, volume and first page, with the source URL and the fetch time (UTC).

What leaves the machine: ONLY an arXiv number (q=arxiv:N) or a texkey (q=texkeys:"K"), with a generic User-Agent.
  - an entry with an eprint is looked up by its arXiv number;
  - an entry without one is looked up by texkey only if the key has INSPIRE's form (Author:YYYYabc) or is named in
    TEXKEY_SEARCH (the director named Hayato:2009zz and Holm:1979); any other key is NOT sent (status no-identifier),
    so the project's own record keys never leave the machine.
Status: ok (one hit, at most one distinct DOI), not-found (0 hits), not-unique (2+ hits), multi-doi (one hit with
several distinct DOIs), no-identifier (not queried). check_citation_ledger.py checks only "ok" rows against the bib.

usage: fetch_citation_ledger.py [--out PATH] [--dry-run]
  --dry-run prints the queries it would send and sends nothing.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_citation_ledger as chk  # noqa: E402

API = "https://inspirehep.net/api/literature"
FIELDS = "control_number,texkeys,dois,publication_info,arxiv_eprints"
UA = "citation-ledger-fetch/1.0 (python-urllib)"
TEXKEY_SEARCH = {"Hayato:2009zz", "Holm:1979"}
INSPIRE_KEY = re.compile(r"^[A-Za-z][A-Za-z0-9.\-]*:\d{4}[a-z]{2,3}$")
PAUSE_S = 0.5  # INSPIRE asks for at most 15 requests per 5 s


def query_for(key: str, entry: dict[str, str]) -> str | None:
    if entry["eprint"]:
        return "arxiv:" + re.sub(r"v\d+$", "", entry["eprint"])
    if key in TEXKEY_SEARCH or INSPIRE_KEY.match(key):
        return f'texkeys:"{key}"'
    return None


def get(url: str) -> dict:
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            last = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"INSPIRE request failed 3 times: {url}: {last}")


def row_from(key: str, entry: dict[str, str], q: str | None, data: dict | None, url: str, when: str) -> dict:
    r = {c: "" for c in chk.COLUMNS}
    r.update(texkey=key, bib=entry["bib"], query=q or "", source_url=url, fetched_utc=when)
    if q is None:
        r.update(hits="0", status="no-identifier")
        return r
    total = data["hits"]["total"]
    r["hits"] = str(total)
    if total != 1:
        r["status"] = "not-found" if total == 0 else "not-unique"
        return r
    md = data["hits"]["hits"][0]["metadata"]
    r["inspire_recid"] = str(md.get("control_number", ""))
    eps = [e["value"] for e in md.get("arxiv_eprints", [])]
    r["arxiv"] = eps[0] if eps else ""
    # the publication DOI: an erratum or addendum DOI on the same record is not the paper's own
    # Distinct case-insensitively (DOIs are), keeping INSPIRE's first-seen casing for the record.
    seen: dict[str, str] = {}
    for d in md.get("dois", []):
        if d.get("material", "publication") not in ("erratum", "addendum", "reprint", "translation"):
            seen.setdefault(d["value"].lower(), d["value"])
    dois = [seen[x] for x in sorted(seen)]
    pubs = [p for p in md.get("publication_info", []) if p.get("journal_title")
            and p.get("material", "publication") == "publication"]
    if pubs:
        p = pubs[0]
        r.update(journal=p.get("journal_title", ""), volume=str(p.get("journal_volume", "")),
                 page=str(p.get("artid") or p.get("page_start") or ""))  # artid first: APS/JINST article numbers
    if len(dois) > 1:
        r.update(doi=";".join(dois), status="multi-doi")
    else:
        r.update(doi=dois[0] if dois else "", status="ok")
    return r


def main(argv: list[str]) -> int:
    out = HERE / chk.LEDGER
    dry = "--dry-run" in argv
    if "--out" in argv:
        out = Path(argv[argv.index("--out") + 1])
    bib = chk.parse_bibs({b: (HERE / b).read_text() for b in chk.BIBS})
    cited = chk.cited_keys(chk.tex_sources())
    missing = sorted(k for k in cited if k not in bib)
    if missing:
        print(f"FETCH :: refused: cited keys with no bib entry: {missing}", file=sys.stderr)
        return 2
    rows = []
    for key in sorted(cited):
        q = query_for(key, bib[key])
        url = f"{API}?{urllib.parse.urlencode({'q': q, 'fields': FIELDS, 'size': 5})}" if q else ""
        if dry:
            print(f"  would send  {key}: {q or '(nothing: no-identifier)'}")
            continue
        when = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        data = get(url) if q else None
        rows.append(row_from(key, bib[key], q, data, url, when))
        print(f"  {rows[-1]['status']:<13} {key}: {q or '-'} hits={rows[-1]['hits']}")
        if q:
            time.sleep(PAUSE_S)
    if dry:
        return 0
    with out.open("w", newline="") as fh:
        fh.write("# citation_ledger.tsv: written by fetch_citation_ledger.py from the INSPIRE literature API; "
                 "do not edit by hand (check_citation_ledger.py checks the bib against it)\n")
        w = csv.DictWriter(fh, fieldnames=chk.COLUMNS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"FETCH :: wrote {out} ({len(rows)} rows: " + ", ".join(
        f"{s} {sum(r['status'] == s for r in rows)}" for s in sorted({r['status'] for r in rows})) + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
