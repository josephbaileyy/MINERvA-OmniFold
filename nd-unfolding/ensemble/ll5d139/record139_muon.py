#!/usr/bin/env python3
"""The committed record behind the note's muon coverage numbers at 139.57 MeV, beside record139.py (the hadronic part), whose rows, stops and copy step it uses.

    record139_muon.py make    --list F --expect-list-sha256 H --sources F --expect-sources-sha256 H --out NEW_DIR
    record139_muon.py deliver --made DIR --agreed F --expect-agreed-sha256 H --to NEW_DIR

--list     what the note prints, without a value (LIST-muon-2.md). LINES says which entries of this program answer each of its lines
--sources  ``ll5d139-record-sources/1``: {"files": {KEY: {"path": P, "name": N, "sha256": H}}, "sums": [the 25 sums and shares of the hadronic part]}.
           Instead of "path" a file can have "repository" and "blob" (COMMIT:PATH): it is then read from git. The record prints N, never P
--agreed   lines "SHA256  NAME": the files that the checker has agreed to

Every bin and every entry is written, whatever it shows, so the choice of a row is no result. Rules (tier3-design, ANSWERS-tier3-design-2.md):
- low or high by the 2.5% standard: the chance of a count this low or this high is at most 2.5% if every term varies
- limit by the rule of the 135 MeV test (V2-COVCMP, section 4 b): the largest count with a chance below 0.025 / 198, from a target less three standard errors
  of its 2,000,000 draws. The rule was not fixed for this version beforehand: no verdict. Seven bins are not judged
- two calculations of the chance with a fixed offset: both are shown. The note's counts follow the first, offset139.py

STOPS, each with nothing written: as record139.py, and: counts, bins or marks that differ between two sources; a chance of the 135 MeV rule that is not the
independent calculation's to 1e-9. No message holds a value. Standard output: names and sha256.

MEASURES: nothing new but the limits by the bound rule. CANNOT AUTHORIZE: a verdict, a sentence in the note, a push. Exit: 0 written, 3 STOP.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
import traceback
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parents[1]):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import fd_1b_null  # noqa: E402
import record139 as rec  # noqa: E402
from fd_1b_null import binom_cdf  # noqa: E402
from record139 import AFTER, CALCULATED, READINGS, TAIL, TUNES, both, need, sha, yes  # noqa: E402

SCHEMA = "ll5d139-record-muon/1"
FILES = {"entries": "total-and-spectra.tsv", "ends": "smallest.tsv", "bins": "single-bins.tsv", "text": "text-numbers.tsv", "yes": "questions.tsv"}
NAME = re.compile(r"[a-z0-9-]+\.tsv")
N, N_BINS, N_JUDGED, N_DRAWS = 300, 205, 198, 2_000_000
ALPHA = TAIL / N_JUDGED
NOT_JUDGED = {12, 13, 14, 15, 29, 30, 31}                            # cell = 16 x p_T row + p_par column: row 0 from column 12, row 1 from column 13
SETS = {"C1 ": ("shares in p_T", 14), "C2 ": ("shares in p_par", 16), "B5 ": ("cross sections in p_T", 14), "B6 ": ("cross sections in p_par", 16)}
RULE = "the rule of the 135 MeV test; not fixed for this version beforehand, so no verdict"
FIRST, SECOND = "first calculation", "second calculation"
LOW = f"chance of a count this low with a fixed offset, {FIRST}"
LOW2 = f"chance of a count this low with a fixed offset, {SECOND}"
ORDERED = {"two-sides": "the two calculations with a fixed offset"}
#: (section, how the line starts) -> the entry that answers it
LINES = {
    (1, "count, expected count"): "entry-count", (1, "chance of a count this low if every term varies"): "entry-chance", (1, "chance of a count this low with a fixed offset"): "entry-fixed",
    (1, "the same chance from the second calculation"): "entry-second", (1, "bin with the smallest count"): "smallest-count", (1, "bin with the smallest chance"): "smallest-chance",
    (1, "how many of the 122 counts"): "low-high-122", (1, "mean number of the 122 counts"): "mean-122",
    (2, "how many of the 172"): "low-high-172", (2, "mean number low and mean number high with a fixed"): "mean-172-fixed", (2, "mean number low if every term varies"): "mean-172",
    (2, "with correct uncertainties and a fixed offset"): "bound-172",
    (3, "count and expected count"): "bin-count", (3, "limit by the rule of the 135 MeV test"): "bin-limit", (3, "number of judged bins"): "judged",
    (3, "low by the 2.5% standard or not"): "bin-standard", (3, "chance of a count this low with a fixed offset"): "bin-fixed", (3, "how many of the counts that are low"): "low-above",
    (3, "chance that at least one of all 410"): "any-of-410", (3, "share of the starting-shape term"): "bin-share", (3, "mean number of low counts at one tune"): "mean-bins",
    (4, "Is the set of low counts"): "q1", (4, "For each low count"): "q2", (4, "Is any bin at or below the limit"): "q3",
}


# --------------------------------------------------------------------------------------------------------------- inputs

def list_lines(text: str) -> list[tuple[int, str]]:
    out, part = [], 0
    for x in text.splitlines():
        if x.startswith("## "):
            part = int(x[3]) if x[3].isdigit() else 0
        elif part in (1, 2, 3) and x.startswith("| ") and not x.startswith("| What |"):
            out.append((part, x.strip("| ").split(" | ")[0].replace("**", "").strip()))
        elif part == 4 and re.match(r"\d+\. ", x):
            out.append((part, x.split(". ", 1)[1]))
    return out


def answered(lines: list[tuple[int, str]]) -> dict[str, list[str]]:
    """entry -> its place. Each line has exactly one key and each key exactly one line."""
    left, places = dict.fromkeys(range(len(lines))), {}
    for (part, start), entry in LINES.items():
        hits = [i for i, (a, b) in enumerate(lines) if a == part and b.startswith(start)]
        need(len(hits) == 1 and hits[0] in left, f"the list has not exactly one line for: {part}: {start}")
        del left[hits[0]]
        places[entry] = [f"list, section {part}"]
    need(not left, "a line of the list has no source: " + "; ".join(f"{lines[i][0]}: {lines[i][1][:60]}" for i in left))
    return places | {e: [x] for e, x in ORDERED.items()}


class Products(rec.Products):
    """As record139.Products; a file can also come from a commit."""

    def __init__(self, files: dict):
        super().__init__({k: x for k, x in files.items() if "path" in x})
        for k, x in files.items():
            if "path" not in x:
                need(x.get("name") and not re.search(r"^[/~]|home", x["name"]), f"source {k}: no name for the record, or a path in it")
                got = subprocess.run(["git", "-C", x["repository"], "cat-file", "blob", x["blob"]], capture_output=True)
                need(got.returncode == 0, f"source {k}: not in that commit")
                need(sha(got.stdout) == x["sha256"], f"source {k}: another sha256")
                self.raw[k] = got.stdout.decode()
        need(len({x["name"] for x in files.values()}) == len(files), "two sources with one name")
        self.files = files


class Record(rec.Record):
    def __init__(self, places: dict, files: dict):
        super().__init__(places, files)
        self.rows = {k: [] for k in FILES}

    def texts(self) -> dict[str, bytes]:
        have = {k[0] for k in self.seen}
        need(have == set(self.places), "without a row: " + ", ".join(sorted(set(self.places) - have)))
        return {FILES[k]: ("\n".join(["\t".join(rec.COLUMNS), *x]) + "\n").encode() for k, x in self.rows.items()}


# -------------------------------------------------------------------------------------------------------------- entries

def limit_of(p: float) -> int:
    """fd_1b_null.flag_count(p, 300, ALPHA), the largest count k with P(Bin(300, p) <= k) < ALPHA, with one running sum; then checked with the rule's own
    binom_cdf on both sides of the limit."""
    k, term, total = -1, (1 - p) ** N, 0.0
    while total + term < ALPHA:
        k, total = k + 1, total + term
        term *= (N - k) / (k + 1) * p / (1 - p)
    need(binom_cdf(k, N, p) < ALPHA <= binom_cdf(k + 1, N, p), "a limit is not the rule's")
    return k


def says(low: bool, high: bool) -> str:
    need(not (low and high), "a count is low and high")
    return "low" if low else "high" if high else "neither"


def sides(R: Record, tune: str, obj: str, reading: str, a, b, source: str) -> int:
    """Both calculations of one chance; a row of its own where they fall on different sides of 2.5%."""
    apart = (float(a) <= TAIL) != (float(b) <= TAIL)
    if apart:
        R.add("text", "two-sides", tune, obj, f"{reading}, fixed offset", "the two calculations fall on different sides of 2.5%; the note's count follows", "the first", source)
    return apart


def spectra(R: Record, P: Products, hadronic: list[str]) -> int:
    """Sections 1 and 2, and questions 1 and 2: the total, the muon spectra, and all 86 sums and shares."""
    at, O, S2 = {(r["entry"], r["tune"], r["reading"]): r for r in P.table("sums")}, P.json("closed")["sums"], P.json("second_sums")
    names = O["names"]
    mine = [n for n in names if n not in hadronic]
    need(len(names) == len(set(names)) == 86 and len(mine) == 61 and len(at) == len(P.table("sums")) == 86 * 6, "not 86 entries, 61 of them muon entries")
    need(sum(n.startswith("B1 ") for n in mine) == 1 and all(sum(n.startswith(k) for n in mine) == m for k, (_, m) in SETS.items()), "not one total, and 14 and 16 bins twice")
    low, high, apart = set(), set(), 0
    for r in READINGS:
        for t in TUNES:
            z = O["tunes"][t][r]
            y = z["by_limit"]["2.5%"]
            for i, n in enumerate(names):
                x = at[n, t, r]
                a, b = float(x["chance_this_low"]) <= TAIL, float(x["chance_this_high"]) <= TAIL
                need(x["covered"] == z["counts"][i] and int(x["of"]) == N, "two sources have another count of an entry")
                need(a == (int(x["covered"]) <= int(y["limits"]["low"][i])) and b == (int(x["covered"]) >= int(y["limits"]["high"][i])), "two sources mark an entry differently")
                low |= {(n, t, r)} if a else set()
                high |= {(n, t, r)} if b else set()
    fixed = lambda n, t, r: O["tunes"][t][r]["by_limit"]["2.5%"]["this_low_fixed"][names.index(n)]  # noqa: E731
    for r, T in READINGS.items():
        for t, tune in TUNES.items():
            for n in mine:
                x, second = at[n, t, r], S2[f"{n}|{t}|{r}"]
                need(second["count"] == x["covered"], "the second calculation has another count of an entry")
                R.add("entries", "entry-count", tune, n, T, "count", x["covered"], "sums")
                R.add("entries", "entry-count", tune, n, T, "expected count", x["expected"], "sums")
                R.add("entries", "entry-count", tune, n, T, "by the 2.5% standard", says((n, t, r) in low, (n, t, r) in high), "sums", limit_from=AFTER)
                R.add("entries", "entry-chance", tune, n, T, "chance of a count this low if every term varies", x["chance_this_low"], "sums")
                R.add("entries", "entry-fixed", tune, n, f"{T}, fixed offset", LOW, fixed(n, t, r), "closed")
                R.add("entries", "entry-second", tune, n, f"{T}, fixed offset", LOW2, second["chance_fixed"], "second_sums")
                apart += sides(R, tune, n, T, fixed(n, t, r), second["chance_fixed"], "closed+second_sums")
            for k, (words, _) in SETS.items():
                group = [(n, at[n, t, r]) for n in mine if n.startswith(k)]
                for entry, by in (("smallest-count", lambda x: int(x[1]["covered"])), ("smallest-chance", lambda x: float(x[1]["chance_this_low"]))):
                    for n, x in rec.lowest(group, by):
                        for q, v in (("count", x["covered"]), ("expected count", x["expected"]), ("chance of a count this low if every term varies", x["chance_this_low"])):
                            R.add("ends", entry, tune, f"{words}: {n}", T, q, v, "sums")
        for entry, use in (("122", mine), ("172", names)):
            what = f"the {entry} counts at both tunes"
            for w, found in (("low", low), ("high", high)):
                R.add("text", f"low-high-{entry}", both, what, T, f"{w} by the 2.5% standard", sum((n, t, r) in found for n in use for t in TUNES), "sums", limit_from=AFTER)
            R.add("text", f"mean-{entry}", both, what, T, "low by the 2.5% standard, mean if every term varies",
                  math.fsum(float(O["tunes"][t][r]["by_limit"]["2.5%"]["low_anew"][names.index(n)]) for n in use for t in TUNES), "closed", limit_from=AFTER)
        for w in ("low", "high"):
            R.add("text", "mean-172-fixed", both, "the 172 counts at both tunes", f"{T}, fixed offset", f"{w} by the 2.5% standard, mean with a fixed offset",
                  math.fsum(float(O["tunes"][t][r]["by_limit"]["2.5%"][f"bins_{w}_in_a_set"]["mean"]) for t in TUNES), "closed", limit_from=AFTER)
    R.add("text", "bound-172", both, "the 172 counts at both tunes", "T, S or F, fixed offset", "counts whose chance with a fixed offset is at most 2.5% if the uncertainty is right, mean, upper bound", 172 * 25 / 1000,
          f"{CALCULATED}172 x {TAIL}")
    per = {r: {(n, t) for n, t, q in low if q == r and n in mine} for r in READINGS}
    R.add("yes", "q1", both, "the 122 counts", "T, S, F", "the set of low counts is the same with all three", yes(len({frozenset(x) for x in per.values()}) == 1), "sums", limit_from=AFTER)
    some = [(n, t) for t in TUNES for n in mine if any((n, t) in x for x in per.values())]
    R.add("yes", "q2", both, "the 122 counts", "T, S, F", "counts that are low with at least one of the three", len(some), "sums", limit_from=AFTER)
    for n, t in some:
        for r, T in READINGS.items():
            for q, v, key in ((FIRST, fixed(n, t, r), "closed"), (SECOND, S2[f"{n}|{t}|{r}"]["chance_fixed"], "second_sums")):
                R.add("yes", "q2", TUNES[t], n, f"{T}, fixed offset", f"chance of a count this low above 2.5%, {q}", yes(float(v) > TAIL), key)
    return apart


def single_bins(R: Record, P: Products) -> int:
    """Section 3 and question 3: the 205 single bins, T, 50 replicas."""
    rows, O, X, old = P.table("muon_own"), P.json("closed")["muon"], P.json("second_bins"), {r["cell"]: r for r in P.table("at_135")}
    cells = [r["cell"] for r in rows]
    need(len(cells) == len(set(cells)) == N_BINS and cells == O["cells"] == X["bin"] and set(old) == set(cells), "two sources have other single bins")
    judged = [int(c) not in NOT_JUDGED for c in cells]
    need(judged == X["judged_at_135"] == [old[c]["judged"] == "yes" for c in cells] and sum(judged) == N_JUDGED, "two sources judge other bins")
    edges = ("pt_low", "pt_high", "pz_low", "pz_high")
    need(all(float(r[k]) == float(old[r["cell"]][k]) for r in rows for k in edges), "the 135 MeV table has other edges")
    name = [f"p_T {float(r['pt_low']):g} to {float(r['pt_high']):g}, p_par {float(r['pz_low']):g} to {float(r['pz_high']):g} (bin {r['cell']})" for r in rows]
    T, how, apart, chances = "T, 50 replicas", "T, 50 replicas, fixed offset", 0, {}
    below, standard = {w: {t: set() for t in TUNES} for w in ("with", "without")}, {t: set() for t in TUNES}
    for t, tune in TUNES.items():
        z, x, rule = O["tunes"][t]["tested"], X[t]["bins"], X["rule_b"][t]
        y = z["by_limit"]["2.5%"]
        need(len(x) == len(rule["target_drawn"]) == len(rule["chance"]) == len(y["this_low_fixed"]) == N_BINS, f"{tune}: a list has another number of bins")
        for i, r in enumerate(rows):
            count, put = r[f"{t}_covered"], lambda f, e, q, v, s, h=T, i=i, **k: R.add(f, e, tune, name[i], h, q, v, s, **k)  # noqa: E731
            need(count == z["counts"][i] == x[i]["count"] and int(r[f"{t}_of"]) == N, "two sources have another count of a single bin")
            k, p = int(count), float(rule["target_drawn"][i])
            need(0 < p < 1, "a target is not a share")
            less = p - 3 * math.sqrt(p * (1 - p) / N_DRAWS)
            need(math.isclose(binom_cdf(k, N, less), float(rule["chance"][i]), rel_tol=1e-9, abs_tol=0), "the chance by the 135 MeV rule is not the second calculation's")
            put("bins", "bin-count", "count", count, "muon_own")
            put("bins", "bin-count", "expected count", x[i]["expected"], "second_bins")
            for w, q in (("with", less), ("without", p)):
                words = f"limit, {w} the allowance for scatter in the target"
                if judged[i]:
                    limit = limit_of(q)
                    need((k <= limit) == (binom_cdf(k, N, q) < ALPHA), "a limit doesn't follow from its chance")
                    put("bins", "bin-limit", words, limit, "second_bins", limit_from=RULE)
                    put("bins", "bin-limit", f"at or below the {words}", yes(k <= limit), "muon_own+second_bins", limit_from=RULE)
                    below[w][t] |= {i} if k <= limit else set()
                else:
                    put("bins", "bin-limit", words, "not judged", "second_bins", limit_from=RULE)
            low = k <= int(y["limits"]["low"][i])
            standard[t] |= {i} if low else set()
            put("bins", "bin-standard", "low by the 2.5% standard", yes(low), "muon_own+closed", limit_from=AFTER)
            put("bins", "bin-fixed", LOW, y["this_low_fixed"][i], "closed", h=how)
            put("bins", "bin-fixed", LOW2, x[i]["chance_fixed"], "second_bins", h=how)
            put("bins", "bin-share", "share of the starting-shape term in the variance", y["share_of_variance"][i], "closed")
            apart += sides(R, tune, name[i], T, y["this_low_fixed"][i], x[i]["chance_fixed"], "closed+second_bins")
            chances[t, i] = float(y["this_low_fixed"][i])
        for words, v in ((FIRST, [float(q) for q in y["this_low_fixed"]]), (SECOND, [float(q["chance_fixed"]) for q in x])):
            R.add("text", "low-above", tune, "the single bins that are low by the 2.5% standard", how, f"chance of a count this low above 2.5%, {words}", sum(v[i] > TAIL for i in standard[t]),
                  "muon_own+closed" if words == FIRST else "muon_own+closed+second_bins", limit_from=AFTER)
        R.add("text", "bin-standard", tune, "the 205 single bins", T, "low by the 2.5% standard", len(standard[t]), "muon_own+closed", limit_from=AFTER)
        R.add("text", "bin-standard", tune, "the seven bins that are not judged", T, "low by the 2.5% standard", sum(not judged[i] for i in standard[t]), "muon_own+closed", limit_from=AFTER)
        R.add("text", "mean-bins", tune, "the 205 single bins", T, "low by the 2.5% standard, mean if every term varies", math.fsum(map(float, y["low_anew"])), "closed", limit_from=AFTER)
        for q, k in (("mean", "mean"), ("5% quantile", "p5"), ("95% quantile", "p95")):
            R.add("text", "mean-bins", tune, "the 205 single bins", how, f"low by the 2.5% standard with a fixed offset, {q}", y["bins_low_in_a_set"][k], "closed", limit_from=AFTER)
    R.add("text", "bin-standard", both, "the 205 single bins", T, "low by the 2.5% standard at both tunes", len(set.intersection(*standard.values())), "muon_own+closed", limit_from=AFTER)
    R.add("text", "judged", both, "the 205 single bins", T, "bins that the 135 MeV rule judges", N_JUDGED, "second_bins+at_135", limit_from=RULE)
    either = {w: set.union(*x.values()) for w, x in below.items()}
    need({cells[i] for i in either["with"]} == set(X["rule_b"]["low"]) and int(X["rule_b"]["of"]) == N_JUDGED, "the second calculation has other bins at or below the limit")
    for w, x in either.items():
        R.add("text", "judged", "one or both tunes", "the 198 judged bins", T, f"at or below the limit, {w} the allowance", len(x), "muon_own+second_bins", limit_from=RULE)
    least = min(chances.values())
    need(least > 0, "a chance is not above zero")
    for t, i in (k for k, v in chances.items() if v == least):
        R.add("text", "any-of-410", TUNES[t], name[i], how, "the smallest chance of a count this low with a fixed offset", least, "closed")
    R.add("text", "any-of-410", both, "all 410 counts", how, "chance that at least one count has a chance this small, upper bound: 410 x the smallest", min(1.0, 410 * least), "closed")
    then = {i for i, c in enumerate(cells) if old[c]["coverage"] == "low"}
    need(all(old[c]["coverage"] in ("low", "not low", "not judged") and (old[c]["coverage"] == "not judged") != judged[i] for i, c in enumerate(cells)), "the 135 MeV table marks a bin in another way")
    shared = sorted(then & either["with"])
    R.add("yes", "q3", "one or both tunes", "the 198 judged bins", T, "a bin is at or below its limit here and in the 135 MeV test", yes(shared), "muon_own+second_bins+at_135", limit_from=RULE)
    for i in shared:
        R.add("yes", "q3", "one or both tunes", name[i], T, "at or below its limit here and in the 135 MeV test", "yes", "muon_own+second_bins+at_135", limit_from=RULE)
    return apart


# ----------------------------------------------------------------------------------------------------------------- main

def make(a) -> dict[str, bytes]:
    places = answered(list_lines(rec.pinned(a.list, a.expect_list_sha256, "--list").decode()))
    told = json.loads(rec.pinned(a.sources, a.expect_sources_sha256, "--sources"))
    need(told.get("schema") == rec.SCHEMA_SOURCES and len(told["sums"]) == len(set(told["sums"])) == 25, "--sources has another schema, or not 25 sums and shares")
    P = Products(told["files"])
    R = Record(places, told["files"])
    apart = spectra(R, P, told["sums"]) + single_bins(R, P)
    R.add("text", "two-sides", both, "the 366 chances of the muon entries and the 410 of the single bins", "fixed offset", "chances for which the two calculations fall on different sides of 2.5%", apart,
          "closed+second_sums+second_bins")
    texts = R.texts()
    texts[rec.RECORD] = (json.dumps({"schema": SCHEMA, "status": "PRELIMINARY", "list_sha256": a.expect_list_sha256, "sources_sha256": a.expect_sources_sha256,
                                     "programs_sha256": {p.name: sha(p.read_bytes()) for p in (Path(__file__), Path(rec.__file__), Path(fd_1b_null.__file__))}, "inputs_sha256": {k: x["sha256"] for k, x in told["files"].items()},
                                     "rows": {n: x.count(b"\n") - 1 for n, x in texts.items()}, "outputs_sha256": {n: sha(x) for n, x in texts.items()}}, indent=1, sort_keys=True) + "\n").encode()
    return texts


def deliver(a) -> dict[str, bytes]:
    """Exactly the agreed files of one run."""
    texts = {}
    for line in rec.pinned(a.agreed, a.expect_agreed_sha256, "--agreed").decode().splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (\S+)", line)
        need(m and (NAME.fullmatch(m[2]) or m[2] == rec.RECORD) and m[2] not in texts, "--agreed has a line of another form, or a name twice")
        texts[m[2]] = rec.pinned(a.made / m[2], m[1], m[2])
    need(rec.RECORD in texts, f"{rec.RECORD} is not among the agreed files")
    told = json.loads(texts[rec.RECORD])
    need(told.get("schema") == SCHEMA and told["outputs_sha256"] == {n: sha(x) for n, x in texts.items() if n != rec.RECORD}, "the agreed files are not all files of one run")
    return texts


def main(argv=None) -> int:
    a = rec.parse(argv)
    try:
        texts = make(a) if a.step == "make" else deliver(a)
        rec.write(a.out if a.step == "make" else a.to, texts, 0o700 if a.step == "make" else 0o755)
    except rec.Stop as x:
        print(f"STOP {x}", flush=True)
        return rec.RC_STOP
    except Exception as x:                                          # its own words could hold a value: only type and place
        at = traceback.extract_tb(x.__traceback__)[-1]
        print(f"STOP {type(x).__name__} at {Path(at.filename).name}:{at.lineno}", flush=True)
        return rec.RC_STOP
    for n, x in texts.items():
        print(f"{sha(x)}  {n}")
    print("LL5D139-RECORD-MUON written: the values are only in the files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
