#!/usr/bin/env python3
"""The committed record behind the note's hadronic coverage numbers at 139.57 MeV: every printed number, unrounded, taken by program from the closed products.

    record139.py make    --list F --expect-list-sha256 H --sources F --expect-sources-sha256 H --out NEW_DIR
    record139.py deliver --made DIR --agreed F --expect-agreed-sha256 H --to NEW_DIR

--list     what the note prints, without a value (LIST-hadronic-1.md). LINES below says which entries of this program answer each of its lines
--sources  ``ll5d139-record-sources/1``: {"files": {KEY: {"path": P, "name": N, "sha256": H}}, "sums": [the names of the note's
           sums and shares]}. The record prints N, never P
--agreed   lines "SHA256  NAME", as sha256sum prints them: the files that the checker has agreed to

One number per row. The bins that the checker named for the size of a fixed offset come from a closed input, ``named_bins``: {"spectrum": S, "names": [as in bins.tsv]}. Where the note's choice depends on a result (the lowest bin, the bins below their limit), the RULE is coded here and no bin is named.
T, S, F: the tested uncertainty; T with the scaling; the full one, S with the energy response and the run periods.

STOPS, each with nothing written: an input with another sha256; a line of the list that no entry answers, or an entry that answers no line; a line answered by no
row; a number twice; two products that should agree and don't. No message holds a value, whatever fails. Standard output: names, sha256 and row counts.
``deliver`` copies exactly the agreed files of one run, all or none, for a commit by somebody who doesn't open them.

MEASURES: nothing new. It copies, counts rows, adds and takes a median. CANNOT AUTHORIZE: a verdict, a sentence in the note, a push. Exit: 0 written, 3 STOP.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import statistics
import sys
import traceback
from pathlib import Path

SCHEMA, SCHEMA_SOURCES, RC_STOP, RECORD = "ll5d139-record/1", "ll5d139-record-sources/1", 3, "record.json.txt"
TUNES, READINGS = {"g18": "G18", "ar23": "AR23"}, {"tested": "T", "scaled": "S", "reported": "F"}
ONE, PAIRS = ("eavail", "q3", "w"), ("eavail_q3", "eavail_w")
SPECTRA, N_ONE, N_ALL, TAIL = (*ONE, *PAIRS), 20, 96, 0.025
COLUMNS = ("id", "place", "tune", "object", "reading", "quantity", "value", "experiments", "limit", "limit_from", "source", "source_sha256")
FILES = {"joint": "hadronic/joint-tests.tsv", "bins": "hadronic/single-bins.tsv", "three": "hadronic/three-uncertainties.tsv", "regions": "hadronic/sixteen-regions.tsv",
         "sums": "hadronic/sums-and-shares.tsv", "text": "hadronic/text-numbers.tsv", "yes": "hadronic/questions.tsv",
         "first": "hadronic/first-grading.tsv"}
NAME = re.compile(r"(hadronic|muon)/[a-z0-9-]+\.tsv")
FIXED = "fixed before the test: the largest count whose chance is below the bound limit of this family"
AFTER = "no limit was fixed before; marked where the chance is at most 2.5% if every term varies"
NONE = "none"
CALCULATED = "calculated: "
#: entries that the note doesn't print, but the director's order asks for -> the place in the record that they belong to
ORDERED = {"first-grading": "README of the record, both gradings"}
#: (place, how the line starts) -> the entries that answer it
LINES = {
    ("tab:hadronic-coverage139-joint", "the five spectra"): ("joint",),
    ("tab:hadronic-coverage139-joint, footnote", "with the other choice"): ("signs-joint",),
    ("tab:hadronic-coverage139-bins", "every bin of the two-dimensional"): ("bins",),
    ("tab:hadronic-coverage139-single", "for E_avail, q3, W at each tune"): ("single",),
    ("tab:hadronic-coverage139-full", "the five spectra, all with 2000"): ("full",),
    ("tab:hadronic-coverage139-full-bins", "every bin of the two-dimensional"): ("full-bins",),
    ("tab:sixteen-coverage139", "the sixteen regions and their joint region, T"): ("regions",),
    ("tab:sixteen-coverage139, footnote", "with the other choice"): ("signs-regions",),
    ("tab:sixteen-coverage139-scaled", "the sixteen regions and their joint region, S"): ("regions-scaled",),
    ("tab:sums-coverage139", "the sums and shares"): ("sums",),
    ("Sec. 4.2", "expected count of a single bin"): ("expected-single",),
    ("Sec. 4.2", "for each of the five spectra"): ("low-per-spectrum",),
    ("Sec. 4.2", "the single bin of all five spectra"): ("lowest-of-all",),
    ("Sec. 4.2", "joint counts of all five"): ("joint",),
    ("Sec. 4.2", "number of bins that are low by the 2.5% standard with S"): ("low-with-scaling",),
    ("Sec. 4.3", "number of the sixteen regions above"): ("regions-above", "regions-low"),
    ("Sec. 4.3", "bias over tested uncertainty of those"): ("regions-low-bias",),
    ("Sec. 4.3", "the same regions and tunes with S"): ("regions-low-scaled",),
    ("Sec. 4.3 and App. A.4", "joint count of the sixteen"): ("regions-joint",),
    ("App. A.4", "bias in % at both tunes"): ("lowest-of-all",),
    ("App. A.4", "chance that a true coverage of 60%"): ("sensitivity",),
    ("App. A.4", "share of the starting-shape term"): ("offset-share",),
    ("App. A.4", "with a fixed starting-shape offset of the right size"): ("offset-bins",),
    ("App. A.4", "chance of a count this low with a fixed offset"): ("offset-low-bins",),
    ("App. A.4", "the same chance for every joint region"): ("offset-joint", "offset-regions"),
    ("App. A.4", "with correct uncertainties and a fixed offset"): ("offset-largest-mean",),
    ("App. A.4", "other choice of signs"): ("signs-number",),
    ("App. A.4", "for the bins that tier3-design names"): ("offset-size",),
    ("App. A.4", "cross sections at the two tunes"): ("tune-over-data",),
    ("App. A.4", "smallest single-bin count in"): ("full",),
    ("App. A.4", "T, S, F: of the 192"): ("of-192",),
    ("App. A.4", "joint regions of E_avail, q3 and W"): ("full",),
    ("App. A.4", "the 25 sums and shares"): ("sums-low-high",),
    ("App. A.4", "the three scaling factors"): ("factors",),
    ("question", "For each bin of tab:hadronic-coverage139-bins"): ("q1",),
    ("question", "For the joint regions of E_avail"): ("q2",),
    ("question", "For every single bin of E_avail"): ("q3",),
    ("question", "Does a scaling factor"): ("q4",),
}


class Stop(Exception):
    """A refusal. Its words never hold a value."""


def need(ok, why: str) -> None:
    if not ok:
        raise Stop(why)


def sha(x: bytes) -> str:
    return hashlib.sha256(x).hexdigest()


def pinned(path: Path, expect: str, what: str) -> bytes:
    need(re.fullmatch(r"[0-9a-f]{64}", expect or ""), f"{what}: no sha256 to compare with")
    need(path.is_file(), f"{what}: not there")
    raw = path.read_bytes()
    need(sha(raw) == expect, f"{what}: another sha256")
    return raw


# --------------------------------------------------------------------------------------------------------------- inputs

def list_lines(text: str) -> list[tuple[str, str]]:
    """The lines of the note's list: (table label, its rows), (place, what), and ("question", text)."""
    out, part, label = [], 0, None
    for x in text.splitlines():
        if x.startswith("## "):
            part = int(x[3]) if x[3].isdigit() else 0
        elif part in (1, 2) and x.startswith("| ") and not x.startswith(("| Table label", "| Place")):
            a, b = [c.strip() for c in x.strip("| ").split("|")][:2]
            label = label if a.startswith("same") else a
            out.append((f"{label}, footnote" if a.startswith("same") else a, b))
        elif part == 3 and re.match(r"\d+\. ", x):
            out.append(("question", x.split(". ", 1)[1]))
    return out


def answered(lines: list[tuple[str, str]], also: dict) -> dict[str, list[str]]:
    """entry -> the places it answers. Each line has exactly one key here and each key exactly one line."""
    table, places, left = {**LINES, **also}, {}, dict.fromkeys(range(len(lines)))
    for (place, start), entries in table.items():
        hits = [i for i, (a, b) in enumerate(lines) if a == place and b.startswith(start)]
        need(len(hits) == 1 and hits[0] in left, f"the list has not exactly one line for: {place}: {start}")
        del left[hits[0]]
        for e in entries:
            places.setdefault(e, []).append(place)
    need(not left, "on the list, but without a source: " + "; ".join(f"{lines[i][0]}: {lines[i][1][:60]}" for i in left))
    return places


class Products:
    """The closed products, each read once and at its sum. Numbers stay the texts that they are in the files."""

    def __init__(self, files: dict):
        names = [str(x.get("name", "")) for x in files.values()]
        need(all(n and not n.startswith(("/", "~")) and "home" not in n for n in names), "a source without a name for the record, or with a path of this machine in it")
        need(len(set(names)) == len(names), "two sources with one name")
        self.files = files
        self.raw = {k: pinned(Path(x["path"]), x["sha256"], f"source {k}").decode() for k, x in files.items()}

    def json(self, key: str):
        return json.loads(self.raw[key], parse_float=str, parse_int=str)

    def table(self, key: str) -> list[dict]:
        rows = list(csv.DictReader(io.StringIO(self.raw[key]), delimiter="\t", quoting=csv.QUOTE_NONE))
        need(rows and all(None not in r and None not in r.values() for r in rows), f"source {key}: a row has another number of columns")
        return rows


class Record:
    """The rows, by output file."""

    def __init__(self, places: dict, files: dict):
        self.places, self.files, self.rows, self.seen = places, files, {k: [] for k in FILES}, set()

    def add(self, file: str, entry: str, tune: str, obj: str, reading: str, quantity: str, value, source: str, limit=None, limit_from: str = NONE, of="300") -> None:
        need(entry in self.places, f"not on the list: {entry}")
        key = (entry, tune, obj, reading, quantity)
        need(key not in self.seen, f"{entry}: a number twice")
        self.seen.add(key)
        value = repr(value) if isinstance(value, float) else str(value)
        need(value not in ("None", "nan", "inf", "-inf", "-", "True", "False"), f"{entry}: {quantity}: no number in the source")
        used = [] if source.startswith(CALCULATED) else source.split("+")
        row = (entry, "; ".join(dict.fromkeys(self.places[entry])), tune, obj, reading, quantity, value, str(of), NONE if limit is None else str(limit), limit_from,
               "; ".join(self.files[k]["name"] for k in used) or source, "; ".join(self.files[k]["sha256"] for k in used) or NONE)
        need(all(c and not re.search(r"[\t\r\n]", c) for c in row), f"{entry}: an empty field, or one with a tab or a new line")
        self.rows[file].append("\t".join(row))

    def texts(self) -> dict[str, bytes]:
        have = {k[0] for k in self.seen}
        need(have == set(self.places), "without a row: " + ", ".join(sorted(set(self.places) - have)))
        return {FILES[k]: ("\n".join(["\t".join(COLUMNS), *x]) + "\n").encode() for k, x in self.rows.items() if x}


# -------------------------------------------------------------------------------------------------------------- entries

yes = lambda x: "yes" if x else "no"  # noqa: E731
both = "both tunes"
all_of = lambda rows, f: sorted((r for r in rows if f(r)), key=lambda r: (SPECTRA.index(r["spectrum"]), int(r["bin"])))  # noqa: E731


def lowest(rows: list[dict], value) -> list[dict]:
    """Every row with the smallest value, ties included."""
    end = min(value(r) for r in rows)
    return [r for r in rows if value(r) == end]


def bound_tests(R: Record, P: Products) -> dict:
    """The tests with a limit: joint regions and single bins of the five spectra, T. Returns the bound bins and the sets that later entries use."""
    H, B, V = P.json("hadronic"), P.table("hadronic_bins"), P.json("pairs")
    bins = [r for r in B if r["state"] == "tested"]
    n_bins = {s: sum(r["spectrum"] == s for r in bins) for s in SPECTRA}
    need(sum(n_bins.values()) == N_ALL and sum(n_bins[s] for s in ONE) == N_ONE, "another number of tested bins")
    low = {(r["spectrum"], r["bin"], t) for r in bins for t in TUNES if r[f"{t}_low"] == "yes"}
    for r in bins:
        for t in TUNES:
            need((int(r[f"{t}_covered"]) <= int(r[f"{t}_largest_low_count"])) == ((r["spectrum"], r["bin"], t) in low), "a bin's mark doesn't follow from its limit")
    tests = [(s, "T, 50 replicas", H["facts"][s], "hadronic", True) for s in ONE] + [(s, "T, 2,000 replicas", V["pairs"][s], "pairs", True) for s in PAIRS]
    for s, reading, x, key, counts in [*tests, *((s, "T, 2,000 replicas, repeated beside the test", V["beside_no_verdict"][s], "pairs", False) for s in ONE)]:
        need(int(x["tested"]) == n_bins[s], f"{s}: the two products have other bins")
        for t, T in TUNES.items():
            j, put = x["tunes"][t]["joint"], lambda q, v, **k: R.add("joint", "joint", T, f"{s}, joint region", reading, q, v, key, of=j["of"], **k)
            put("count", j["covered"], limit=j["largest_low_count"], limit_from=FIXED if counts else "the same rule; no verdict was set for the repeat")
            put("target", j["target"])
            put("target_used", j["target_used"])
            put("chance of a false too low, without replica noise", j["chance_low_without_noise"])
            put("chance of a false too low, with replica noise", j["chance_low_with_noise"])
            if counts:
                R.add("joint", "joint", T, f"{s}, joint region", reading, "bins tested", n_bins[s], key)
                R.add("joint", "joint", T, f"{s}, single bins", "T, 50 replicas", "single bins at or below their limit", sum((s, r["bin"], t) in low for r in bins if r["spectrum"] == s), "hadronic_bins")

    def one(entry: str, r: dict, t: str, first: bool, second: bool) -> None:
        x, name = {k: r[f"{t}_{k}"] for k in ("covered", "of", "target", "target_used", "largest_low_count", "bias", "bias_se", "bias_in_sigma", "chance_low_without_noise", "chance_low_with_noise")}, f"{r['spectrum']}: {r['name']}"
        put = lambda q, v, **k: R.add("bins", entry, TUNES[t], name, "T, 50 replicas", q, v, "hadronic_bins", of=x["of"], **k)  # noqa: E731
        if first:
            put("count", x["covered"], limit=x["largest_low_count"], limit_from=FIXED)
            put("target", x["target"])
            put("target_used", x["target_used"])
        if entry == "bins":
            put("chance of a false too low, without replica noise", x["chance_low_without_noise"])
            put("chance of a false too low, with replica noise", x["chance_low_with_noise"])
        if second:
            put("bias, relative to the mean truth", x["bias"])
            put("standard error of the bias", x["bias_se"])
            put("bias over the tested uncertainty", x["bias_in_sigma"])

    pair_low = all_of(bins, lambda r: r["spectrum"] in PAIRS and any((r["spectrum"], r["bin"], t) in low for t in TUNES))
    for r in pair_low:
        for t in TUNES:
            one("bins", r, t, True, True)
    shown = {(r["spectrum"], r["bin"]) for r in pair_low}
    for s in ONE:
        mine = [r for r in bins if r["spectrum"] == s]
        for t in TUNES:
            a, b = lowest(mine, lambda r: int(r[f"{t}_covered"])), lowest(mine, lambda r: -abs(float(r[f"{t}_bias_in_sigma"])))
            for r in mine:
                if r in a or r in b:
                    shown.add((s, r["bin"]))
                    one("single", r, t, r in a, r in b)
                    R.add("bins", "single", TUNES[t], f"{s}: {r['name']}", "T, 50 replicas", "why this bin", " and ".join(["smallest count"] * (r in a) + ["largest bias over uncertainty"] * (r in b)), "hadronic_bins")
    for s in SPECTRA:
        R.add("text", "low-per-spectrum", "one or both tunes", s, "T, 50 replicas", "single bins at or below their limit", len({b for z, b, _ in low if z == s}), "hadronic_bins", limit_from=FIXED)
        R.add("text", "low-per-spectrum", both, s, "T, 50 replicas", "single bins tested", n_bins[s], "hadronic_bins")
    for r in lowest(bins, lambda r: min(int(r[f"{t}_covered"]) for t in TUNES)):
        for t, T in TUNES.items():
            name = f"{r['spectrum']}: {r['name']}"
            R.add("text", "lowest-of-all", T, name, "T, 50 replicas", "count", r[f"{t}_covered"], "hadronic_bins", limit=r[f"{t}_largest_low_count"], limit_from=FIXED)
            R.add("text", "lowest-of-all", T, name, "T, 50 replicas", "bias, relative to the mean truth", r[f"{t}_bias"], "hadronic_bins")
    x = H["sensitivity_true_60_58_55"]
    for k, what in (("joint", "joint region of a spectrum in one observable"), ("single bins", "one bin of a spectrum in one observable"), ("pair bins", "one bin of a two-dimensional spectrum")):
        R.add("text", "sensitivity", "either tune", what, "T, 50 replicas", "chance that a true coverage of 60% is called too low", x[k][0], "hadronic", limit_from=FIXED)
    return {"bins": bins, "low": low, "pair_low": pair_low, "shown": shown}


def three_uncertainties(R: Record, P: Products, got: dict) -> None:
    """T, S and F with 2,000 replicas: no limit was fixed for S and F."""
    D, rows = P.json("reported"), P.table("reported_bins")
    at = {(r["table"], r["bin"], r["tune"], r["reading"]): r for r in rows}
    need(len(at) == len(rows) == N_ALL * len(TUNES) * len(READINGS), "the additional reading has other bins")
    need({(s, b) for s, b, _, _ in at} == {(r["spectrum"], r["bin"]) for r in got["bins"]}, "the two products have other bins")
    is_low = {k: float(r["chance_this_low"]) <= TAIL for k, r in at.items()}
    is_high = {k: float(r["chance_this_high"]) <= TAIL for k, r in at.items()}
    keys = sorted({(s, b) for s, b, _, _ in at}, key=lambda k: (SPECTRA.index(k[0]), int(k[1])))
    name = {(s, b): f"{s}: {r['name']}" for (s, b, _, _), r in at.items()}

    def pair(file, entry, t, obj, r, x, key, of):
        R.add(file, entry, TUNES[t], obj, READINGS[r], "count", x["covered"], key, limit_from=AFTER, of=of)
        R.add(file, entry, TUNES[t], obj, READINGS[r], "expected count", x["expected"], key, of=of)

    for s in SPECTRA:
        for t in TUNES:
            for r in READINGS:
                j = D["tables"][s][t][r]["joint"]
                pair("three", "full", t, f"{s}, joint region", r, j, "reported", j["of"])
                R.add("three", "full", TUNES[t], f"{s}, joint region", READINGS[r], "chance of a count this low if every term varies", j["chance_this_low"], "reported")
                mine = [at[s, b, t, r] for z, b in keys if z == s]
                for x in lowest(mine, lambda x: int(x["covered"])):
                    pair("three", "full", t, f"{s}: {x['name']}, smallest count", r, x, "reported_bins", x["of"])
    for s, b in keys:
        if s in PAIRS and any(is_low[s, b, t, r] for t in TUNES for r in READINGS):
            for t in TUNES:
                for r in READINGS:
                    pair("three", "full-bins", t, name[s, b], r, at[s, b, t, r], "reported_bins", at[s, b, t, r]["of"])
                    R.add("three", "full-bins", TUNES[t], name[s, b], READINGS[r], "low by the 2.5% standard", yes(is_low[s, b, t, r]), "reported_bins")
    tested = sorted((float(r["expected"]) for k, r in at.items() if k[3] == "tested"))
    for what, v in (("smallest", tested[0]), ("largest", tested[-1])):
        R.add("text", "expected-single", both, "all 96 single bins", "T", f"expected count, {what}", v, "reported_bins")
    ever = lambda k, r: any(is_low[*k, t, r] for t in TUNES)  # noqa: E731
    new = [k for k in keys if ever(k, "scaled") and not any((*k, t) in got["low"] for t in TUNES)]
    R.add("text", "low-with-scaling", "one or both tunes", "all 96 single bins", "S", "low by the 2.5% standard with S, but above the limit with T at both tunes", len(new), "reported_bins+hadronic_bins", limit_from=AFTER)
    R.add("text", "low-with-scaling", "one or both tunes", "all 96 single bins", "F", "of these, also low by the 2.5% standard with F", sum(ever(k, "reported") for k in new), "reported_bins+hadronic_bins", limit_from=AFTER)
    ratio = [float(r["tune_over_data"]) for r in rows]
    for what, v in (("smallest", min(ratio)), ("largest", max(ratio))):
        R.add("text", "tune-over-data", both, "all 96 single bins", "all", f"cross section at the tune over that in the data, {what}", v, "reported_bins", of="no pseudo-experiment")
    for r, T in READINGS.items():
        for what, z in (("low", is_low), ("high", is_high)):
            R.add("text", "of-192", both, "all 192 single-bin counts", T, f"{what} by the 2.5% standard", sum(v for k, v in z.items() if k[3] == r), "reported_bins", limit_from=AFTER)
    # the questions
    for x in got["pair_low"]:
        k = (x["spectrum"], x["bin"])
        for t in TUNES:
            for r in ("scaled", "reported"):
                R.add("yes", "q1", TUNES[t], name[k], READINGS[r], "low by the 2.5% standard", yes(is_low[*k, t, r]), "reported_bins")
    for s in ONE:
        for t in TUNES:
            for r in READINGS:
                j = D["tables"][s][t][r]["joint"]
                for what in ("low", "high"):
                    R.add("yes", "q2", TUNES[t], f"{s}, joint region", READINGS[r], f"{what} by the 2.5% standard", yes(float(j[f"chance_this_{what}"]) <= TAIL), "reported")
    single = [k for k in at if k[0] in ONE]
    for s, b, t, r in sorted(single, key=lambda k: (keys.index(k[:2]), *map(list((*TUNES, *READINGS)).index, k[2:]))):
        R.add("yes", "q3", TUNES[t], name[s, b], READINGS[r], "low by the 2.5% standard", yes(is_low[s, b, t, r]), "reported_bins")
    for k in lowest(single, lambda k: float(at[k]["chance_this_low"])):
        R.add("yes", "q3", TUNES[k[2]], name[k[:2]], READINGS[k[3]], "smallest chance of a count this low", at[k]["chance_this_low"], "reported_bins")


def sixteen(R: Record, P: Products) -> dict:
    """The sixteen regions: T with its limits, S without."""
    d, low = P.json("regions"), {}
    region = [f"region R{i:02d}" for i in range(16)]
    for t, T in TUNES.items():
        nl = P.json(f"regions_null_{t}")["nulls"]["C_T"]
        g, b, bias = d["A"][t]["grade"], d["B"][t], d["A"][t]["readouts"]["bias_over_sigma"]
        need(nl["thresholds"]["k_cell"] == g["k_cell"] and nl["thresholds"]["k_joint"] == g["k_joint"], "the regions' limits are not the expected counts' own")
        need(b["counts"] is not None and all(len(x) == 16 for x in (g["counts"], g["k_cell"], nl["p_cell"], nl["thresholds"]["p_used"], bias, b["counts"], b["expected_cell"])), "not sixteen regions")
        low[t] = [i for i in range(16) if int(g["counts"][i]) <= int(g["k_cell"][i])]
        need(low[t] == [i for i, x in enumerate(g["cell_flag"]) if x], "a region's mark doesn't follow from its limit")
        keys = f"regions+regions_null_{t}"
        for i, name in [*enumerate(region), (None, "joint region of the sixteen")]:
            joint = i is None
            count, k, p, q = (g["joint_count"], g["k_joint"], nl["q_joint"], nl["thresholds"]["q_used"]) if joint else (g["counts"][i], g["k_cell"][i], nl["p_cell"][i], nl["thresholds"]["p_used"][i])
            R.add("regions", "regions", T, name, "T", "count", count, "regions", limit=k, limit_from=FIXED)
            R.add("regions", "regions", T, name, "T", "target", p, keys)
            R.add("regions", "regions", T, name, "T", "target_used", q, keys)
            if not joint:
                R.add("regions", "regions", T, name, "T", "bias over the tested uncertainty", bias[i], "regions")
            R.add("regions", "regions-scaled", T, name, "S", "count", b["joint_count"] if joint else b["counts"][i], "regions", limit_from=AFTER, of=b["of"])
            R.add("regions", "regions-scaled", T, name, "S", "target", b["expected_joint"] if joint else b["expected_cell"][i], "regions", of=b["of"])
        for i in low[t]:
            R.add("text", "regions-low", T, region[i], "T", "count", g["counts"][i], "regions", limit=g["k_cell"][i], limit_from=FIXED)
            R.add("text", "regions-low", T, region[i], "T", "expected count", 300 * float(nl["p_cell"][i]), keys)
            R.add("text", "regions-low-scaled", T, region[i], "S", "count", b["counts"][i], "regions", limit_from=AFTER, of=b["of"])
        for r, n, p, k in (("T", g["joint_count"], nl["q_joint"], g["k_joint"]), ("S", b["joint_count"], b["expected_joint"], None)):
            R.add("text", "regions-joint", T, "joint region of the sixteen", r, "count", n, "regions", limit=k, limit_from=FIXED if r == "T" else AFTER)
            R.add("text", "regions-joint", T, "joint region of the sixteen", r, "expected count", 300 * float(p), keys if r == "T" else "regions")
    need(any(low.values()), "no region is at or below its limit: the list's lines about them have no answer")
    R.add("text", "regions-above", both, "the sixteen regions", "T", "regions above their limit at both tunes", 16 - len({i for x in low.values() for i in x}), "regions", limit_from=FIXED)
    size = sorted(abs(float(d["A"][t]["readouts"]["bias_over_sigma"][i])) for t, x in low.items() for i in x)
    for what, v in (("smallest", size[0]), ("largest", size[-1])):
        R.add("text", "regions-low-bias", both, "the regions at or below their limit, at that tune", "T", f"size of the bias over the tested uncertainty, {what}", v, "regions")
    for x in d["C"]["rows"]:
        need(x["new"] is not None, "a scaling factor was not measured")
        name = f"scaling factor, {x['ranks']}"
        for q, v in (("measured again", x["new"]), ("standard error", x["se"]), ("in use", x["carried"]), ("measured again less in use, in standard errors", (float(x["new"]) - float(x["carried"])) / float(x["se"]))):
            R.add("text", "factors", both, name, "S", q, v, "regions")
        far = float(x["new"]) - float(x["carried"]) > 3 * float(x["se"])
        need(far == x["too_small"], "a scaling factor's mark doesn't follow from its numbers")
        R.add("yes", "q4", both, name, "S", "larger than the one in use by more than three standard errors", yes(far), "regions")
    return low


def fixed_offset(R: Record, P: Products, got: dict, low_regions: dict) -> None:
    """The chances with one fixed starting-shape offset per tune (offset139.py), calculated after the results were known."""
    O, bins, how = P.json("offset"), {(r["spectrum"], r["bin"]): r for r in got["bins"]}, "T, fixed offset"
    order = [(s, b) for s in SPECTRA for b in O["bins"][s]]
    need(set(order) == set(bins) and len(order) == N_ALL, "the fixed offset was calculated for other bins")

    def chance(file_entry: str, T: str, obj: str, x) -> None:
        q, v = "chance of a count this low with a fixed offset", x
        if isinstance(x, dict):
            q, v = (q, x["value"]) if "value" in x else (f"{q}, upper bound", x["below"])
        R.add("text", file_entry, T, obj, how, q, v, "offset")

    groups = {}
    for t, T in TUNES.items():
        part = {s: O["spectra"][s][t]["tested"]["by_limit"]["bound"] for s in SPECTRA}
        hit = {(s, b) for s in SPECTRA for b, n, k in zip(O["bins"][s], O["spectra"][s][t]["tested"]["counts"], part[s]["limits"]["low"], strict=True) if int(n) <= int(k)}
        mine = {(s, b) for s, b, z in got["low"] if z == t}
        for s, b in order:  # the two sets can differ: the text then names both
            if (s, b) in hit | mine:
                R.add("text", "offset-low-bins", T, f"{s}: {bins[s, b]['name']}", "T", "at or below its limit with", " and ".join(["50 replicas"] * ((s, b) in mine) + ["2,000 replicas"] * ((s, b) in hit)), "offset+hadronic_bins", limit_from=FIXED)
        share = statistics.median(float(v) for s in PAIRS for v in part[s]["share_of_variance"])
        R.add("text", "offset-share", T, "median of the 76 two-dimensional bins", "T", "share of the starting-shape term in the variance", share, "offset", of="no pseudo-experiment")
        n = O["all"][t]["tested"]["by_limit"]["bound"]["bins_low_in_a_set"]
        for q, k in (("mean", "mean"), ("5% quantile", "p5"), ("95% quantile", "p95")):
            R.add("text", "offset-bins", T, "all 96 single bins", how, f"bins at or below their limit if the uncertainty is right, {q}", n[k], "offset", limit_from=FIXED)
        R.add("text", "offset-bins", T, "all 96 single bins", "T, 50 replicas", "bins at or below their limit, found", len(mine), "hadronic_bins", limit_from=FIXED)
        R.add("text", "offset-bins", T, "all 96 single bins", "T, 2,000 replicas", "bins at or below their limit, found", len(hit), "offset", limit_from=FIXED)
        for s, b in order:
            if s in PAIRS and (s, b) in mine:
                v = part[s]["this_low_fixed"][O["bins"][s].index(b)]
                chance("offset-low-bins", T, f"{s}: {bins[s, b]['name']}", v)
                groups.setdefault((s, b), []).append(float(v))
        for s in SPECTRA:
            chance("offset-joint", T, f"{s}, joint region", part[s]["joint"]["this_low_fixed"])
        g = O["regions"][t]["tested"]["by_limit"]["bound"]
        chance("offset-joint", T, "joint region of the sixteen", g["joint"]["this_low_fixed"])
        for i in low_regions[t]:
            chance("offset-regions", T, f"region R{i:02d}", g["this_low_fixed"][i])
    above, other = ([x for v in groups.values() if (min(v) > TAIL) == up for x in v] for up in (True, False))
    for name, x, ends in (("the bins above 2.5% at every such tune", above, (min, max)), ("the other bins", other, (max,))):
        for f in ends if x else ():
            R.add("text", "offset-low-bins", both, name, how, f"chance of a count this low with a fixed offset, {'smallest' if f is min else 'largest'}", f(x), "offset")
    # a bin's own chance with the fixed offset is at most 2.5% in at most 2.5% of all sets, whatever the offset: no product holds the mean, this is its upper bound
    R.add("text", "offset-largest-mean", "either tune", "all 96 single bins", "T, S or F, fixed offset", "bins whose chance with a fixed offset is at most 2.5% if the uncertainty is right, mean, upper bound",
          N_ALL * 25 / 1000, f"{CALCULATED}{N_ALL} x {TAIL}")
    for r, T in READINGS.items():
        for what in ("low", "high"):
            y = [O["all"][t][r]["by_limit"]["2.5%"] for t in TUNES]
            R.add("text", "of-192", both, "all 192 single-bin counts", T, f"{what} by the 2.5% standard, expected if every term varies", math.fsum(float(v) for z in y for v in z[f"{what}_anew"]), "offset", limit_from=AFTER)
            R.add("text", "of-192", both, "all 192 single-bin counts", f"{T}, fixed offset", f"{what} by the 2.5% standard, expected with a fixed offset", math.fsum(float(z[f"bins_{what}_in_a_set"]["mean"]) for z in y), "offset", limit_from=AFTER)


def offset_size(R: Record, P: Products, got: dict) -> None:
    """How large a fixed offset would at least have to be for counts this low to be as likely as not, in units of the starting-shape uncertainty.

    P is the chance of a count this low or lower with a right uncertainty and a fixed offset, z0 the size in question. Every offset beyond z0 makes such a count more
    likely still, so P is at least half the chance that a normal number lies more than z0 from zero, 1 - Phi(z0). Hence z0 is at least the quantile at 1 - P."""
    O, named, name = P.json("offset"), P.json("named_bins"), {(r["spectrum"], r["bin"]): r["name"] for r in got["bins"]}
    order = [(s, b) for s in SPECTRA for b in O["bins"][s]]
    use = [i for i, (s, b) in enumerate(order) if s == named["spectrum"] and name[s, b] in named["names"]]
    need(use and len(use) == len(named["names"]) == len(set(named["names"])), "a named bin is not among the tested bins, or not once")
    chances = {}
    for r in READINGS:
        for t in TUNES:
            x = O["all"][t][r]
            need(x["counts"] == [n for s in SPECTRA for n in O["spectra"][s][t][r]["counts"]], "the set of all bins has another order than the spectra")
            p = x["by_limit"]["bound" if r == "tested" else "2.5%"]["this_low_fixed"]
            need(len(p) == N_ALL and all(0 < float(p[i]) < 1 for i in use), "a named bin has no chance between 0 and 1")
            chances[r, t] = [float(p[i]) for i in use]
    for r, T in READINGS.items():
        z = min(-statistics.NormalDist().inv_cdf(p) for t in TUNES for p in chances[r, t])  # the quantile at 1 - P, also where 1 - P rounds to 1
        R.add("text", "offset-size", both, f"{named['spectrum']}: " + "; ".join(name[order[i]] for i in use), f"{T}, fixed offset",
              "offset in units of the starting-shape uncertainty from which a count this low is as likely as not, lower bound, smallest", z, "offset+named_bins")


def first_grading(R: Record, P: Products, got: dict) -> None:
    """The first grading of the tests with 50 replicas that this record shows. Its covariance has the variations as they were before they were repeated with each
    tune's own weights for the missed events; the second grading, everywhere else in this record, has the repeated ones. Same pseudo-experiments, same rules."""
    d, H, B = P.json("first_regions"), P.json("first_hadronic"), {(r["spectrum"], r["bin"]): r for r in P.table("first_hadronic_bins") if r["state"] == "tested"}
    need(set(B) == {(r["spectrum"], r["bin"]) for r in got["bins"]}, "the two gradings have other bins")

    def put(T: str, name: str, count, limit, key: str) -> None:
        for q, v, k in (("count", count, {"limit": limit}), ("at or below its limit", yes(int(count) <= int(limit)), {})):
            R.add("first", "first-grading", T, name, "T, 50 replicas, first grading", q, v, key, limit_from=FIXED, **k)

    for t, T in TUNES.items():
        g = d["A"][t]["grade"]
        need(len(g["counts"]) == len(g["k_cell"]) == 16, "first grading: not sixteen regions")
        for i in range(16):
            put(T, f"region R{i:02d}", g["counts"][i], g["k_cell"][i], "first_regions")
        put(T, "joint region of the sixteen", g["joint_count"], g["k_joint"], "first_regions")
        for s in ONE:
            j = H["facts"][s]["tunes"][t]["joint"]
            put(T, f"{s}, joint region", j["covered"], j["largest_low_count"], "first_hadronic")
        for r in all_of(got["bins"], lambda r: (r["spectrum"], r["bin"]) in got["shown"]):
            x = B[r["spectrum"], r["bin"]]
            put(T, f"{r['spectrum']}: {x['name']}", x[f"{t}_covered"], x[f"{t}_largest_low_count"], "first_hadronic_bins")
        for s in SPECTRA:
            R.add("first", "first-grading", T, f"{s}, single bins", "T, 50 replicas, first grading", "single bins at or below their limit",
                  sum(int(x[f"{t}_covered"]) <= int(x[f"{t}_largest_low_count"]) for (z, _), x in B.items() if z == s), "first_hadronic_bins", limit_from=FIXED)


def other_signs(R: Record, P: Products, got: dict) -> None:
    """The second calculation with the other choice of random signs (by another lane, with limits of its own). Here each of its counts is held against the limit of
    the test itself, and its own limit has to give the same answer."""
    X, H, d, how = P.json("other_signs"), P.json("hadronic"), P.json("regions"), "T, other random signs"
    theirs = dict(zip(SPECTRA, ("E_avail", "q3", "W", "E_avail with q3", "E_avail with W")))
    tests, crossed = 0, 0

    def test(entry, t: str, name: str, count, own, limit, was_low: bool, key: str) -> bool:
        nonlocal tests, crossed
        is_low = int(count) <= int(limit)
        need(is_low == (int(count) <= int(own)), "other signs: the two limits of a test don't give the same answer")
        tests, moved = tests + 1, is_low != was_low
        crossed += moved
        if moved and entry:
            R.add("text", entry, TUNES[t], name, how, "count, on the other side of its limit", count, "other_signs", limit=limit, limit_from=f"{FIXED} ({key})")
        return moved and bool(entry)

    shown = dict.fromkeys(("signs-joint", "signs-regions"), 0)
    for t in TUNES:
        g, a = d["A"][t]["grade"], X["A"][t]
        need(len(a["count"]) == len(a["largest_low_count"]) == 16, "other signs: not sixteen regions")
        regions = [(f"region R{i:02d}", a["count"][i], a["largest_low_count"][i], g["k_cell"][i], int(g["counts"][i]) <= int(g["k_cell"][i])) for i in range(16)]
        for x in [*regions, ("joint region of the sixteen", a["joint"]["count"], a["joint"]["largest_low_count"], g["k_joint"], int(g["joint_count"]) <= int(g["k_joint"]))]:
            shown["signs-regions"] += test("signs-regions", t, *x, "regions")
        for s in SPECTRA:
            z, mine = X["D"][theirs[s]][t], all_of(got["bins"], lambda r: r["spectrum"] == s)
            need(len(z["count"]) == len(z["largest_low_count"]) == len(mine), f"{s}: other signs: another number of bins")
            need(("joint" in z) == (s in ONE), f"{s}: other signs: a joint test is missing, or there is one too many")
            for r, n, own in zip(mine, z["count"], z["largest_low_count"]):
                test(None, t, "", n, own, r[f"{t}_largest_low_count"], (s, r["bin"], t) in got["low"], "")
            if s in ONE:
                j = H["facts"][s]["tunes"][t]["joint"]
                shown["signs-joint"] += test("signs-joint", t, f"{s}, joint region", z["joint"]["count"], z["joint"]["largest_low_count"], j["largest_low_count"],
                                             int(j["covered"]) <= int(j["largest_low_count"]), "hadronic")
    for entry, n in shown.items():
        if not n:
            R.add("text", entry, both, "the tests of this table", how, "tests on the other side of their limit", 0, "other_signs")
    R.add("text", "signs-number", both, "sixteen regions, their joint region, 96 single bins, three joint regions", how, "tests", tests, "other_signs")
    R.add("text", "signs-number", both, "sixteen regions, their joint region, 96 single bins, three joint regions", how, "tests on the other side of their limit", crossed, "other_signs+regions+hadronic+hadronic_bins",
          limit_from=FIXED)


def sums(R: Record, P: Products, names: list[str]) -> None:
    rows = P.table("sums")
    at = {(r["entry"], r["tune"], r["reading"]): r for r in rows}
    need(len(at) == len(rows) and names and len(set(names)) == len(names), "a sum is in the table twice")
    need(all((n, t, r) in at for n in names for t in TUNES for r in READINGS), "a sum of the note is not in the table")
    for r, T in READINGS.items():
        for n in names:
            for t in TUNES:
                x = at[n, t, r]
                R.add("sums", "sums", TUNES[t], n, T, "count", x["covered"], "sums", limit_from=AFTER, of=x["of"])
                R.add("sums", "sums", TUNES[t], n, T, "expected count", x["expected"], "sums", of=x["of"])
        for what in ("low", "high"):
            R.add("sums", "sums-low-high", both, f"the {len(names)} sums and shares at two tunes", T, f"{what} by the 2.5% standard", sum(float(at[n, t, r][f"chance_this_{what}"]) <= TAIL for n in names for t in TUNES), "sums", limit_from=AFTER)


# ----------------------------------------------------------------------------------------------------------------- main

def make(a) -> dict[str, bytes]:
    places = answered(list_lines(pinned(a.list, a.expect_list_sha256, "--list").decode()), {})
    places |= {e: [x] for e, x in ORDERED.items()}
    told = json.loads(pinned(a.sources, a.expect_sources_sha256, "--sources"))
    need(told.get("schema") == SCHEMA_SOURCES, "--sources has another schema")
    P = Products(told["files"])
    R = Record(places, told["files"])
    got = bound_tests(R, P)
    three_uncertainties(R, P, got)
    fixed_offset(R, P, got, sixteen(R, P))
    offset_size(R, P, got)
    first_grading(R, P, got)
    other_signs(R, P, got)
    sums(R, P, told["sums"])
    texts = R.texts()
    texts[RECORD] = (json.dumps({"schema": SCHEMA, "status": "PRELIMINARY", "list_sha256": a.expect_list_sha256, "sources_sha256": a.expect_sources_sha256,
                                 "program_sha256": sha(Path(__file__).read_bytes()), "inputs_sha256": {k: x["sha256"] for k, x in told["files"].items()},
                                 "rows": {n: x.count(b"\n") - 1 for n, x in texts.items()}, "outputs_sha256": {n: sha(x) for n, x in texts.items()}}, indent=1, sort_keys=True) + "\n").encode()
    return texts


def deliver(a) -> dict[str, bytes]:
    texts = {}
    for line in pinned(a.agreed, a.expect_agreed_sha256, "--agreed").decode().splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (\S+)", line)
        need(m and (NAME.fullmatch(m[2]) or m[2] == RECORD) and m[2] not in texts, "--agreed has a line of another form, or a name twice")
        texts[m[2]] = pinned(a.made / m[2], m[1], m[2])
    need(RECORD in texts, f"{RECORD} is not among the agreed files")
    told = json.loads(texts[RECORD])
    need(told.get("schema") == SCHEMA and told["outputs_sha256"] == {n: sha(x) for n, x in texts.items() if n != RECORD}, "the agreed files are not all files of one run")
    return texts


def write(out: Path, texts: dict[str, bytes], mode: int) -> None:
    """All files or none, in a new folder."""
    need(not out.exists() and out.parent.is_dir(), "the output folder exists, or the folder above it doesn't")
    out.mkdir(mode=mode)
    made = [out]
    try:
        for name, text in texts.items():
            p = out / name
            if not p.parent.exists():
                p.parent.mkdir(mode=mode)
                made.append(p.parent)
            with open(p, "xb") as fh:
                made.append(p)
                fh.write(text)
    except BaseException:                                           # this run made every one of them
        for p in reversed(made):
            p.rmdir() if p.is_dir() else p.unlink()
        raise


def parse(argv) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="record139.py", allow_abbrev=False)
    q = p.add_subparsers(dest="step", required=True)
    m, d = q.add_parser("make", allow_abbrev=False), q.add_parser("deliver", allow_abbrev=False)
    for k in ("list", "sources"):
        m.add_argument(f"--{k}", type=Path, required=True)
        m.add_argument(f"--expect-{k}-sha256", required=True)
    m.add_argument("--out", type=Path, required=True)
    for k in ("made", "agreed", "to"):
        d.add_argument(f"--{k}", type=Path, required=True)
    d.add_argument("--expect-agreed-sha256", required=True)
    return p.parse_args(argv)


def main(argv=None) -> int:
    a = parse(argv)
    try:
        texts = make(a) if a.step == "make" else deliver(a)
        write(a.out if a.step == "make" else a.to, texts, 0o700 if a.step == "make" else 0o755)
    except Stop as x:
        print(f"STOP {x}", flush=True)
        return RC_STOP
    except Exception as x:                                          # its own words could hold a value: only type and place
        at = traceback.extract_tb(x.__traceback__)[-1]
        print(f"STOP {type(x).__name__} at {Path(at.filename).name}:{at.lineno}", flush=True)
        return RC_STOP
    for n, x in texts.items():
        print(f"{sha(x)}  {n}" + ("" if n == RECORD else f"  ({x.count(bytes([10])) - 1} rows)"))
    print("LL5D139-RECORD written: the values are only in the files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
