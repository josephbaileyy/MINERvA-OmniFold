"""record139.py on made-up files: the selections by rule, the stops, no value in any message, and the copy step."""
import contextlib
import copy
import csv
import hashlib
import io
import json
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ensemble" / "ll5d139"))
import record139 as rec  # noqa: E402

N = {"eavail": 7, "q3": 7, "w": 6, "eavail_q3": 34, "eavail_w": 42}
T, READ = ("g18", "ar23"), ("tested", "scaled", "reported")
NAMED = ["eavail_q3 bin 4", "eavail_q3 bin 6", "eavail_q3 bin 30"]
SUMS = ["S1 made up", "S2 made up", "S3 made up"]
LOW_REGIONS = {"g18": [3, 7], "ar23": [7]}
LOW_BINS = {("eavail_q3", 4): T, ("eavail_q3", 9): ("g18",), ("eavail_w", 11): ("ar23",)}
sha = lambda x: hashlib.sha256(x).hexdigest()  # noqa: E731


def the_list(without=(), more=()):
    lines = [k for k in rec.LINES if k not in without]
    row = lambda a, b: f"| {a} | {b} of the made-up list | x | y |"  # noqa: E731
    part = lambda f: "\n".join(row(a, b) for a, b in lines if f(a))  # noqa: E731
    return ("# made up\n## 1. Tables\n| Table label | Rows | Columns | Rounding |\n|---|---|---|---|\n" + part(lambda a: a.startswith("tab:")) + "\n## 2. Text\n| Place | What | Rounding |\n|---|---|---|\n" +
            part(lambda a: a.startswith(("Sec", "App"))) + "".join("\n" + row(a, b) for a, b in more) + "\n## 3. Questions\n" + "\n".join(f"{i}. {b} made up?" for i, (a, b) in enumerate(lines, 1) if a == "question") + "\n## 4. Not here\n- x\n")


def tsv(rows):
    return "\n".join(["\t".join(rows[0]), *("\t".join(map(str, r.values())) for r in rows)]) + "\n"


def world(seed=1):
    """Every product, made up, with the same relations as the real ones. Planted: the low bins and regions above."""
    g = random.Random(seed)
    u = lambda a, b: g.uniform(a, b)  # noqa: E731
    bins = [(s, b) for s, n in N.items() for b in range(n)]
    low = lambda s, b, t: t in LOW_BINS.get((s, b), ())  # noqa: E731
    B, covered = [], {}
    for s, b in bins:
        r = {"spectrum": s, "bin": b, "name": f"{s} bin {b}", "state": "tested", "coverage": "x"}
        for t in T:
            n = g.randrange(20, 170) if low(s, b, t) else g.randrange(190, 290)
            covered[s, b, t] = n
            r |= {f"{t}_{k}": v for k, v in {"bias": u(-.1, .1), "bias_se": u(.001, .01), "bias_in_sigma": u(-1, 1), "covered": n, "of": 300, "target": u(.68, .69), "target_used": u(.67, .68), "largest_low_count": 180,
                                             "low": "yes" if low(s, b, t) else "no", "chance_low_without_noise": u(0, .001), "chance_low_with_noise": u(0, .001)}.items()}
        B.append(r)
    B.append({k: "-" for k in B[0]} | {"spectrum": "eavail_q3", "bin": 21, "name": "empty", "state": "empty"})
    joint = lambda: {"covered": g.randrange(100, 250), "of": 300, "largest_low_count": 184, "target": u(.68, .69), "target_used": u(.67, .68), "chance_low_without_noise": u(0, .01), "chance_low_with_noise": u(0, .01)}  # noqa: E731
    fact = lambda s: {"tested": N[s], "tunes": {t: {"joint": joint()} for t in T}}  # noqa: E731
    H = {"facts": {s: fact(s) for s in N}, "sensitivity_true_60_58_55": {k: [u(.3, .9) for _ in range(3)] for k in ("joint", "single bins", "pair bins")}}
    V = {"pairs": {s: fact(s) for s in rec.PAIRS}, "beside_no_verdict": {s: fact(s) for s in rec.ONE}}
    chance = lambda: g.choice([u(0, .02), u(.03, 1)])  # noqa: E731
    count = lambda: {"covered": g.randrange(300), "of": 300, "expected": u(200, 260), "chance_this_low": chance(), "chance_this_high": chance()}  # noqa: E731
    rows = [{"table": s, "bin": b, "name": f"{s} bin {b}", "tune": t, "reading": r, "tune_over_data": u(.6, 1.5), **count()} for s, b in bins for t in T for r in READ]
    D = {"tables": {s: {t: {r: {"joint": count()} for r in READ} for t in T} for s in N}}
    A, BB, nulls = {}, {}, {}
    for t in T:
        k = [178] * 16
        n = [g.randrange(100, 170) if i in LOW_REGIONS[t] else g.randrange(190, 290) for i in range(16)]
        A[t] = {"grade": {"counts": n, "k_cell": k, "joint_count": g.randrange(30), "k_joint": 195, "cell_flag": [i in LOW_REGIONS[t] for i in range(16)]}, "readouts": {"bias_over_sigma": [u(-1, 1) for _ in range(16)]}}
        BB[t] = {"of": 300, "counts": [g.randrange(150, 290) for _ in range(16)], "joint_count": g.randrange(250), "expected_cell": [u(.6, .7) for _ in range(16)], "expected_joint": u(.6, .7)}
        nulls[t] = {"nulls": {"C_T": {"p_cell": [u(.68, .7) for _ in range(16)], "q_joint": u(.7, .72), "thresholds": {"k_cell": k, "k_joint": 195, "p_used": [u(.67, .68) for _ in range(16)], "q_used": u(.69, .7)}}}}
    rows_C = [{"ranks": f"ranks {i}", "new": 2 + i, "se": .1, "carried": 1.9 + i if i else 1.0, "too_small": i == 0} for i in range(3)]
    spread = lambda: {"mean": u(1, 50), "p5": 0.0, "median": 7.0, "p95": 60.0}  # noqa: E731

    def by(n, lim=180, many=False):
        z = {"limits": {"low": [lim] * n}, "share_of_variance": [u(0, 1) for _ in range(n)], "this_low_fixed": [u(0, .5) for _ in range(n)], "low_anew": [u(0, .02) for _ in range(n)], "high_anew": [u(0, .02) for _ in range(n)],
             "bins_low_in_a_set": spread(), "bins_high_in_a_set": spread()}
        return z if many else z | {"joint": {"this_low_fixed": g.choice([{"value": u(0, .5), "se": .001}, {"below": u(0, 1e-5)}])}}
    O = {"bins": {s: list(range(n)) for s, n in N.items()}, "spectra": {s: {t: {"tested": {"counts": [covered[s, b, t] for b in range(n)], "by_limit": {"bound": by(n)}}} for t in T} for s, n in N.items()},
         "all": {t: {r: {"counts": [], "by_limit": {"2.5%": by(96, many=True), **({"bound": by(96, many=True)} if r == "tested" else {})}} for r in READ} for t in T}, "regions": {t: {"tested": {"by_limit": {"bound": by(16)}}} for t in T}}
    for s, n in N.items():
        for t in T:
            for r in READ:
                x = O["spectra"][s][t].setdefault(r, {"counts": [g.randrange(300) for _ in range(n)]})
                O["all"][t][r]["counts"] += x["counts"]
    names = dict(zip(N, ("E_avail", "q3", "W", "E_avail with q3", "E_avail with W")))
    limit = lambda n, k: {"count": n, "largest_low_count": k}  # noqa: E731
    X = {"A": {t: limit(list(A[t]["grade"]["counts"]), [177] * 16) | {"joint": limit(A[t]["grade"]["joint_count"], 194)} for t in T},
         "D": {names[s]: {t: limit([covered[s, b, t] for b in range(n)], [181] * n) for t in T} for s, n in N.items()}}
    for s in rec.ONE:
        for t in T:
            j = H["facts"][s]["tunes"][t]["joint"]
            j["covered"] = g.choice([g.randrange(100, 180), g.randrange(190, 250)])
            X["D"][names[s]][t]["joint"] = limit(j["covered"], 183)
    entries = [{"entry": n, "tune": t, "reading": r, **count()} for n in [*SUMS, "not printed"] for t in T for r in READ]
    return {"hadronic": H, "hadronic_bins": B, "pairs": V, "reported": D, "reported_bins": rows, "regions": {"A": A, "B": BB, "C": {"rows": rows_C}}, "regions_null_g18": nulls["g18"], "regions_null_ar23": nulls["ar23"],
            "first_regions": {"A": {t: {"grade": {k: v if k != "counts" else [n + 3 for n in v] for k, v in A[t]["grade"].items()}} for t in T}}, "first_hadronic": copy.deepcopy(H),
            "first_hadronic_bins": [r if r["state"] == "empty" else r | {f"{t}_covered": r[f"{t}_covered"] + 1 for t in T} for r in B], "offset": O, "named_bins": {"spectrum": "eavail_q3", "names": list(NAMED)}, "other_signs": X, "sums": entries}


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = Path(d.name)

    def run_it(self, w, text=None, names=SUMS, spoil=None, out="out", called=None):
        files = {}
        for k, x in w.items():
            raw = (tsv(x) if isinstance(x, list) else json.dumps(x)).encode()
            p = self.d / f"{k}.{'tsv' if isinstance(x, list) else 'json'}"
            p.write_bytes(raw)
            files[k] = {"path": str(p), "name": (called or {}).get(k, f"made-up/{k}"), "sha256": sha(raw)}
        if spoil:
            files[spoil]["sha256"] = "0" * 64
        a, b = (text or the_list()).encode(), json.dumps({"schema": rec.SCHEMA_SOURCES, "files": files, "sums": names}).encode()
        (self.d / "list.md").write_bytes(a)
        (self.d / "sources.json").write_bytes(b)
        return self.call("make", "--list", self.d / "list.md", "--expect-list-sha256", sha(a), "--sources", self.d / "sources.json", "--expect-sources-sha256", sha(b), "--out", self.d / out)

    def call(self, *argv):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            rc = rec.main([str(x) for x in argv])
        return rc, said.getvalue()

    def rows(self, name, out="out"):
        with open(self.d / out / name, newline="") as fh:
            return list(csv.DictReader(fh, delimiter="\t"))

    def got(self, entry, quantity=None, **k):
        rows = [r for n in rec.FILES.values() for r in self.rows(n)]
        return [r for r in rows if r["id"] == entry and (quantity is None or r["quantity"] == quantity) and all(r[a] == b for a, b in k.items())]


class Numbers(Base):
    def setUp(self):
        super().setUp()
        self.w = world()
        self.rc, self.said = self.run_it(self.w)
        self.assertEqual(self.rc, 0, self.said)

    def test_every_line_has_rows_and_every_row_a_line(self):
        self.assertEqual({r["id"] for n in rec.FILES.values() for r in self.rows(n)}, {e for x in rec.LINES.values() for e in x} | set(rec.ORDERED))
        self.assertEqual((self.d / "out").stat().st_mode & 0o777, 0o700)

    def test_the_low_bins_are_chosen_by_rule(self):
        name = lambda k: f"{k[0]}: {k[0]} bin {k[1]}"  # noqa: E731
        self.assertEqual({r["object"] for r in self.got("bins")}, {name(k) for k in LOW_BINS})
        self.assertEqual({(r["object"], r["tune"]) for r in self.got("offset-low-bins") if r["quantity"].startswith("chance") and r["tune"] != "both tunes"}, {(name(k), t.upper()) for k, v in LOW_BINS.items() for t in v})
        self.assertEqual({r["object"]: r["value"] for r in self.got("low-per-spectrum", "single bins at or below their limit")}, {"eavail": "0", "q3": "0", "w": "0", "eavail_q3": "2", "eavail_w": "1"})
        self.assertEqual([r["value"] for r in self.got("offset-bins", "bins at or below their limit, found")], ["2"] * 4)
        self.assertEqual({r["value"] for r in self.got("offset-low-bins", "at or below its limit with")}, {"50 replicas and 2,000 replicas"})

    def test_the_regions(self):
        self.assertEqual(self.got("regions-above")[0]["value"], "14")
        self.assertEqual({(r["tune"], r["object"]) for r in self.got("regions-low-scaled")}, {(t.upper(), f"region R{i:02d}") for t, x in LOW_REGIONS.items() for i in x})
        size = [abs(self.w["regions"]["A"][t]["readouts"]["bias_over_sigma"][i]) for t, x in LOW_REGIONS.items() for i in x]
        self.assertEqual([float(r["value"]) for r in self.got("regions-low-bias")], [min(size), max(size)])
        for t in T:
            r = self.got("regions-joint", "expected count", tune=t.upper(), reading="T")[0]
            self.assertEqual(float(r["value"]), 300 * self.w[f"regions_null_{t}"]["nulls"]["C_T"]["q_joint"])

    def test_three_uncertainties_by_a_second_way(self):
        x = self.w["reported_bins"]
        low = {(r["table"], r["bin"], r["tune"], r["reading"]) for r in x if r["chance_this_low"] <= .025}
        for r, name in zip(READ, "TSF"):
            self.assertEqual(self.got("of-192", "low by the 2.5% standard", reading=name)[0]["value"], str(len([k for k in low if k[3] == r])))
        shown = {f"{s}: {s} bin {b}" for s, b, *_ in low if s in rec.PAIRS}
        self.assertEqual({r["object"] for r in self.got("full-bins")}, shown)
        new = {k[:2] for k in low if k[3] == "scaled"} - set(LOW_BINS)
        first, second = self.got("low-with-scaling")
        self.assertEqual((first["value"], second["value"]), (str(len(new)), str(len(new & {k[:2] for k in low if k[3] == "reported"}))))
        for s in N:
            for t in T:
                for r, name in zip(READ, "TSF"):
                    mine = [z for z in x if (z["table"], z["tune"], z["reading"]) == (s, t, r)]
                    end = min(z["covered"] for z in mine)
                    rows = [z for z in self.got("full", "count", tune=t.upper(), reading=name) if z["object"].startswith(f"{s}: ")]
                    self.assertEqual(sorted(z["object"] for z in rows), sorted(f"{s}: {z['name']}, smallest count" for z in mine if z["covered"] == end))
        least = min((z for z in x if z["table"] in rec.ONE), key=lambda z: z["chance_this_low"])
        self.assertEqual([r["object"] for r in self.got("q3", "smallest chance of a count this low")], [f"{least['table']}: {least['name']}"])

    def test_expected_numbers_and_the_median(self):
        O = self.w["offset"]
        for r, name in zip(READ, "TSF"):
            want = sum(sum(O["all"][t][r]["by_limit"]["2.5%"]["high_anew"]) for t in T)
            self.assertAlmostEqual(float(self.got("of-192", "high by the 2.5% standard, expected if every term varies", reading=name)[0]["value"]), want, places=12)
        for t in T:
            v = sorted(x for s in rec.PAIRS for x in O["spectra"][s][t]["tested"]["by_limit"]["bound"]["share_of_variance"])
            self.assertAlmostEqual(float(self.got("offset-share", tune=t.upper())[0]["value"]), (v[37] + v[38]) / 2, places=15)
        bound = self.got("offset-largest-mean")
        self.assertEqual([(r["value"], r["source"], r["source_sha256"]) for r in bound], [("2.4", "calculated: 96 x 0.025", "none")])
        self.assertFalse([r for n in rec.FILES.values() for r in self.rows(n) if "ranks ranks" in r["object"] or (not r["source_sha256"].startswith(tuple("0123456789abcdef")) and r not in bound)])
        group = {}
        for (s, b), tunes in LOW_BINS.items():
            group[s, b] = [O["spectra"][s][t]["tested"]["by_limit"]["bound"]["this_low_fixed"][b] for t in tunes]
        above = [x for v in group.values() if min(v) > .025 for x in v]
        self.assertEqual([float(r["value"]) for r in self.got("offset-low-bins", object="the bins above 2.5% at every such tune")], [min(above), max(above)] if above else [])

    def test_how_large_an_offset(self):
        rows = self.got("offset-size")
        self.assertEqual([r["reading"] for r in rows], ["T, fixed offset", "S, fixed offset", "F, fixed offset"])
        for row, r in zip(rows, READ):
            at = [20 + int(n.split()[-1]) for n in NAMED]  # E_avail, q3 and W have 20 bins together
            p = max(self.w["offset"]["all"][t][r]["by_limit"]["bound" if r == "tested" else "2.5%"]["this_low_fixed"][i] for t in T for i in at)
            self.assertAlmostEqual(math.erfc(float(row["value"]) / math.sqrt(2)) / 2, p, places=12)
            self.assertTrue(all(n in row["object"] for n in NAMED))

    def test_an_offset_for_any_small_chance(self):
        for small in (1e-12, 1e-17, 1e-40, 1e-300):  # below about 1e-16, 1 - P rounds to 1
            w = world()
            for t in T:
                w["offset"]["all"][t]["tested"]["by_limit"]["bound"]["this_low_fixed"][24] = small
            rc, said = self.run_it(w, out=f"small{small}")
            self.assertEqual(rc, 0, said)
            self.assertEqual([r["value"] for r in self.rows(rec.FILES["text"], f"small{small}") if r["id"] == "offset-size"][1:], [r["value"] for r in self.got("offset-size")][1:])
            for t in T:
                for b in NAMED:
                    w["offset"]["all"][t]["tested"]["by_limit"]["bound"]["this_low_fixed"][20 + int(b.split()[-1])] = small
            rc, said = self.run_it(w, out=f"all{small}")
            self.assertEqual(rc, 0, said)
            z = float([r["value"] for r in self.rows(rec.FILES["text"], f"all{small}") if r["id"] == "offset-size"][0])
            self.assertAlmostEqual(math.erfc(z / math.sqrt(2)) / 2 / small, 1, places=9)

    def test_two_sets_of_low_bins(self):
        w = world()
        x = w["offset"]
        x["spectra"]["eavail_q3"]["g18"]["tested"]["counts"][9] = x["all"]["g18"]["tested"]["counts"][29] = 250  # low with 50 replicas only
        x["spectra"]["q3"]["g18"]["tested"]["counts"][2] = x["all"]["g18"]["tested"]["counts"][9] = 10  # low with 2,000 replicas only
        rc, said = self.run_it(w, out="two")
        self.assertEqual(rc, 0, said)
        rows = [r for r in self.rows(rec.FILES["text"], "two") if r["id"] == "offset-low-bins" and r["tune"] == "G18"]
        self.assertEqual({r["object"]: r["value"] for r in rows if r["quantity"].startswith("at or")}, {"q3: q3 bin 2": "2,000 replicas", "eavail_q3: eavail_q3 bin 4": "50 replicas and 2,000 replicas", "eavail_q3: eavail_q3 bin 9": "50 replicas"})
        self.assertEqual(len([r for r in rows if r["quantity"].startswith("chance")]), 2)

    def test_two_meanings_of_a_small_chance(self):
        """Low by the standard where every term varies, 17 bins in the mean, is not the same as a small chance with the fixed offset, at most 2.4 in the mean."""
        w = world()
        for t in T:
            for r in READ:
                w["offset"]["all"][t][r]["by_limit"]["2.5%"]["bins_low_in_a_set"]["mean"] = 17.0
        rc, said = self.run_it(w, out="seventeen")
        self.assertEqual(rc, 0, said)
        rows = self.rows(rec.FILES["text"], "seventeen")
        self.assertEqual([r["value"] for r in rows if r["id"] == "offset-largest-mean"], ["2.4"])
        self.assertEqual([float(r["value"]) for r in rows if r["id"] == "of-192" and r["quantity"] == "low by the 2.5% standard, expected with a fixed offset"], [34.0] * 3)

    def test_first_grading(self):
        rows = self.rows(rec.FILES["first"])
        self.assertEqual({(r["id"], r["place"]) for r in rows}, {("first-grading", "README of the record, both gradings")})
        count = {(r["tune"], r["object"]): int(r["value"]) for r in rows if r["quantity"] == "count"}
        again = {(r["tune"], r["object"]): int(r["value"]) for e in ("bins", "single", "regions") for r in self.got(e, "count")}
        self.assertTrue(set(again) <= set(count))
        for (t, name), n in again.items():
            self.assertEqual(count[t, name] - n, 1 if ": " in name else 0 if name.startswith("joint") else 3)
        self.assertEqual({k for k in count if k[1].endswith("joint region")}, {(t.upper(), f"{s}, joint region") for t in T for s in rec.ONE})
        self.assertEqual([r["value"] for r in rows if r["object"] == "eavail_q3, single bins"], ["2", "1"])

    def test_other_signs(self):
        two = "tests on the other side of their limit"
        self.assertEqual([self.got("signs-number", q)[0]["value"] for q in ("tests", two)], ["232", "0"])
        self.assertEqual([[(r["quantity"], r["value"]) for r in self.got(e)] for e in ("signs-joint", "signs-regions")], [[(two, "0")]] * 2)
        w = world()
        w["other_signs"]["A"]["g18"]["count"][7] = 200                      # planted: one region up, one joint region and one single bin to the other side
        j = w["hadronic"]["facts"]["q3"]["tunes"]["ar23"]["joint"]
        j["covered"], w["other_signs"]["D"]["q3"]["ar23"]["joint"]["count"] = 200, 150
        w["other_signs"]["D"]["E_avail with q3"]["g18"]["count"][9] = 199
        rc, said = self.run_it(w, out="second")
        self.assertEqual(rc, 0, said)
        rows = [r for r in self.rows(rec.FILES["text"], "second") if r["id"].startswith("signs-")]
        self.assertEqual([(r["id"], r["tune"], r["object"], r["value"], r["limit"]) for r in rows],
                         [("signs-regions", "G18", "region R07", "200", "178"), ("signs-joint", "AR23", "q3, joint region", "150", "184")] + [("signs-number", "both tunes", rows[-1]["object"], n, "none") for n in ("232", "3")])

    def test_sums_only_the_printed_ones(self):
        self.assertEqual({r["object"] for r in self.got("sums")}, set(SUMS))
        x = [r for r in self.w["sums"] if r["entry"] in SUMS and r["reading"] == "scaled"]
        self.assertEqual(self.got("sums-low-high", "low by the 2.5% standard", reading="S")[0]["value"], str(sum(r["chance_this_low"] <= .025 for r in x)))

    def test_numbers_stay_as_they_are_written(self):
        r = self.got("joint", "target", tune="G18", reading="T, 50 replicas", object="q3, joint region")
        self.assertEqual(r[0]["value"], repr(self.w["hadronic"]["facts"]["q3"]["tunes"]["g18"]["joint"]["target"]))

    def test_the_screen_has_no_value(self):
        for line in self.said.splitlines()[:-1]:
            self.assertRegex(line, r"^[0-9a-f]{64}  (hadronic/[a-z-]+\.tsv  \(\d+ rows\)|record\.json\.txt)$")


class Stops(Base):
    def stops(self, words, w=None, **k):
        rc, said = self.run_it(w or world(), **k)
        self.assertEqual(rc, rec.RC_STOP, said)
        self.assertRegex(said, words)
        self.assertFalse((self.d / "out").exists())
        self.assertEqual(said.count("\n"), 1)
        return said

    def test_inputs_and_list(self):
        self.stops("source pairs: another sha256", spoil="pairs")
        self.stops("without a source: App. A.4: a new number", text=the_list(more=[("App. A.4", "a new number")]))
        self.stops("not exactly one line for: App. A.4: cross sections", text=the_list(without=[("App. A.4", "cross sections at the two tunes")]))
        self.stops("not exactly one line", text=the_list(more=[("App. A.4", "cross sections at the two tunes")]))
        self.stops("a sum of the note is not in the table", names=[*SUMS, "S9"])
        self.stops("a sum is in the table twice", names=[SUMS[0], SUMS[0]])

    def test_an_entry_that_is_not_on_the_list(self):
        with mock.patch.dict(rec.LINES, {("Sec. 4.2", "expected count of a single bin"): ("joint",)}):
            self.stops("not on the list: expected-single")

    def test_a_line_without_a_row(self):
        with mock.patch.dict(rec.LINES, {("Sec. 4.2", "expected count of a single bin"): ("expected-single", "nothing")}):
            self.stops("without a row: nothing")

    def test_products_that_disagree(self):
        def change(f):
            w = world()
            f(w)
            return w

        def mark(w):
            w["hadronic_bins"][0]["g18_low"] = "yes"

        def other_set(w):
            w["offset"]["spectra"]["q3"]["g18"]["tested"]["counts"][2] = 10

        def limit(w):
            w["regions_null_g18"] = copy.deepcopy(w["regions_null_g18"])
            w["regions_null_g18"]["nulls"]["C_T"]["thresholds"]["k_cell"][5] = 179

        def factor(w):
            w["regions"]["C"]["rows"][1]["too_small"] = True

        def own_limit(w):
            w["other_signs"]["A"]["ar23"]["count"][2] = 178

        for f, words in ((own_limit, "two limits of a test"), (lambda w: w["other_signs"]["D"]["W"]["g18"]["count"].pop(), "another number of bins"), (lambda w: w["other_signs"]["D"]["q3"]["g18"].pop("joint"), "a joint test is missing"),
                         (mark, "a bin's mark"), (other_set, "another order than the spectra"), (lambda w: w["named_bins"]["names"].append("no such bin"), "a named bin is not among"),
                         (lambda w: w["offset"]["all"]["g18"]["tested"]["by_limit"]["bound"]["this_low_fixed"].__setitem__(24, 0.0), "no chance between 0 and 1"), (limit, "the regions' limits"), (factor, "a scaling factor's mark"),
                         (lambda w: w["reported_bins"].pop(), "has other bins"), (lambda w: w["regions"]["B"]["g18"].update(counts=None), "not sixteen regions"),
                         (lambda w: w["pairs"]["pairs"]["eavail_w"].update(tested=41), "have other bins")):
            with self.subTest(words):
                self.stops(words, change(f))

    def test_an_error_shows_no_value(self):
        w = world()
        w["reported_bins"][5]["chance_this_low"] = "secret0.1234"
        said = self.stops(r"^STOP ValueError at record139\.py:\d+$", w)
        self.assertNotIn("secret", said)
        w = world()
        del w["hadronic"]["sensitivity_true_60_58_55"]
        self.stops(r"^STOP KeyError at record139\.py:\d+$", w)

    def test_the_record_names_its_sources_without_a_path(self):
        for k, name, words in (("pairs", "", "without a name"), ("pairs", "/a/b.json", "without a name"), ("pairs", "~/b.json", "without a name"), ("pairs", "x/home/b", "without a name"), ("pairs", "made-up/offset", "two sources with one name")):
            rc, said = self.run_it(world(), called={k: name})
            self.assertEqual(rc, rec.RC_STOP)
            self.assertIn(words, said)
            self.assertFalse((self.d / "out").exists())
        rc, said = self.run_it(world(), called={"other_signs": "an independent calculation"})
        self.assertEqual(rc, 0, said)
        texts = [p.read_text() for p in (self.d / "out").rglob("*") if p.is_file()]
        self.assertFalse([t for t in texts if str(self.d) in t])
        self.assertTrue(any("an independent calculation" in t for t in texts))

    def test_an_existing_folder_stays(self):
        (self.d / "out").mkdir()
        rc, said = self.run_it(world())
        self.assertEqual((rc, list((self.d / "out").iterdir())), (rec.RC_STOP, []), said)

    def test_all_files_or_none(self):
        with self.assertRaises(FileNotFoundError):
            rec.write(self.d / "new", {"hadronic/a.tsv": b"x", "hadronic/no/b.tsv/c": b"y"}, 0o700)
        self.assertFalse((self.d / "new").exists())


class Deliver(Base):
    def test_exactly_the_agreed_bytes(self):
        self.assertEqual(self.run_it(world())[0], 0)
        names = [*rec.FILES.values(), rec.RECORD]
        agreed = lambda ns: "".join(f"{sha((self.d / 'out' / n).read_bytes())}  {n}\n" for n in ns).encode()  # noqa: E731

        def go(raw, to):
            (self.d / "agreed").write_bytes(raw)
            return self.call("deliver", "--made", self.d / "out", "--agreed", self.d / "agreed", "--expect-agreed-sha256", sha(raw), "--to", self.d / to)
        rc, said = go(agreed(names), "to")
        self.assertEqual(rc, 0, said)
        self.assertTrue(all((self.d / "to" / n).read_bytes() == (self.d / "out" / n).read_bytes() for n in names))
        whole = agreed(names)
        for raw, words in ((agreed(names[1:]), "not all files of one run"), (agreed(names[:-1]), "is not among the agreed"), (whole.replace(whole[:8], b"00000000"), "another sha256"), (whole + b"x\n", "a line of another form")):
            rc, said = go(raw, "no")
            self.assertEqual(rc, rec.RC_STOP)
            self.assertIn(words, said)
            self.assertFalse((self.d / "no").exists())


if __name__ == "__main__":
    unittest.main()
