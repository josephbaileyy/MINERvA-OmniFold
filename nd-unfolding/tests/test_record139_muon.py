"""record139_muon.py on made-up files: every bin and entry, the limits by the bound rule, two calculations on two sides, the stops, no value in any message, the copy step."""
import contextlib
import csv
import io
import json
import math
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ensemble" / "ll5d139"))
import record139_muon as mu  # noqa: E402

from fd_1b_null import flag_count  # noqa: E402

rec, sha = mu.rec, mu.sha
T, READ = ("g18", "ar23"), ("tested", "scaled", "reported")
HADRONIC = [f"A{i} made up" for i in range(25)]
MUON = ["B1 total", *(f"{k}made up {i}" for k, (_, n) in mu.SETS.items() for i in range(n))]
NAMES = HADRONIC[:10] + MUON[:30] + HADRONIC[10:] + MUON[30:]        # the two kinds are mixed in the file
LOW = {("C1 made up 3", "g18"): READ, ("B6 made up 2", "ar23"): ("tested", "scaled"), ("A4 made up", "g18"): READ}
HIGH = {("C2 made up 7", "ar23"): ("reported",)}
CELLS = [c for c in range(224) if c not in range(205, 224)]
BELOW = {("g18", 40): 150, ("ar23", 40): 151, ("ar23", 77): 149}     # at or below the limit of the 135 MeV rule
LOW_ONLY = {("g18", 100): 180, ("g18", 13): 170, ("ar23", 30): 181}  # low by the 2.5% standard only; cells 13 and 30 are not judged


def the_list(without=()):
    part = lambda n: "\n".join(f"| {'**' + b + '** if x' if b.startswith('bin with') else b + ' of the made-up list'} | x | y |" for (a, b) in mu.LINES if a == n and (a, b) not in without)  # noqa: E731
    return "# made up\n" + "".join(f"## {n}. x\n\n| What | For | Rounding |\n|---|---|---|\n{part(n)}\n" for n in (1, 2, 3)) + "## 4. Questions\n" + "\n".join(
        f"{i}. {b} made up?" for i, b in enumerate([b for a, b in mu.LINES if a == 4 and (a, b) not in without], 1)) + "\n## 5. Not here\n- x\n"


def world(seed=3):
    g = random.Random(seed)
    u = g.uniform
    E, S2 = [], {}
    O = {"names": list(NAMES), "tunes": {t: {} for t in T}}
    spread = lambda: {"mean": u(1, 9), "p5": 0.0, "median": 2.0, "p95": 17.0}  # noqa: E731
    for t in T:
        for r in READ:
            y = {"limits": {"low": [180] * 86, "high": [230] * 86}, "this_low_fixed": [u(.1, 1) for _ in NAMES], "low_anew": [u(0, .025) for _ in NAMES], "bins_low_in_a_set": spread(), "bins_high_in_a_set": spread()}
            counts = []
            for i, n in enumerate(NAMES):
                low, high = r in LOW.get((n, t), ()), r in HIGH.get((n, t), ())
                k = g.randrange(150, 180) if low else 240 if high else g.randrange(185, 226)
                counts.append(k)
                E.append({"entry": n, "kind": "x", "tune": t, "reading": r, "covered": k, "of": 300, "expected": u(200, 210), "chance_this_low": u(0, .02) if low else u(.03, 1), "chance_this_high": .01 if high else u(.03, 1)})
                S2[f"{n}|{t}|{r}"] = {"count": k, "chance_fixed": y["this_low_fixed"][i] + 1e-4, "first": 0}
            O["tunes"][t][r] = {"counts": counts, "by_limit": {"2.5%": y}}
    rows, M, X = [], {"cells": CELLS, "tunes": {}}, {"bin": CELLS, "judged_at_135": [c not in mu.NOT_JUDGED for c in CELLS], "rule_b": {"of": 198, "low": [40, 77]}}
    for c in CELLS:
        a, b = divmod(c, 16)
        rows.append({"cell": c, "pt_row": a, "pz_col": b, "pt_low": a / 10, "pt_high": (a + 1) / 10, "pz_low": 1.5 + b, "pz_high": 2.5 + b})
    for t in T:
        k = [BELOW.get((t, c), LOW_ONLY.get((t, c), 0)) or g.randrange(190, 226) for c in CELLS]
        p = [u(.675, .69) for _ in CELLS]
        for r, n in zip(rows, k):
            r |= {f"{t}_covered": n, f"{t}_of": 300}
        less = [q - 3 * math.sqrt(q * (1 - q) / 2e6) for q in p]
        fixed = [u(.05, 1) if n > 186 else u(.03, .2) for n in k]
        X[t] = {"bins": [{"count": n, "expected": u(200, 210), "chance_fixed": f + 1e-4} for n, f in zip(k, fixed)]}
        X["rule_b"][t] = {"target_drawn": p, "chance": [mu.binom_cdf(n, 300, q) for n, q in zip(k, less)]}
        M["tunes"][t] = {"tested": {"counts": k, "by_limit": {"2.5%": {"limits": {"low": [186] * 205, "high": [230] * 205}, "this_low_fixed": fixed, "low_anew": [u(0, .025) for _ in k], "share_of_variance": [u(0, 1) for _ in k],
                                                                     "bins_low_in_a_set": spread()}}}}
    old = [{k: r[k] for k in ("cell", "pt_low", "pt_high", "pz_low", "pz_high")} | {"judged": "yes" if r["cell"] not in mu.NOT_JUDGED else "no",
            "coverage": "not judged" if r["cell"] in mu.NOT_JUDGED else "low" if r["cell"] in (77, 90) else "not low"} for r in rows]
    return {"sums": E, "closed": {"sums": O, "muon": M}, "second_sums": S2, "second_bins": X, "muon_own": rows, "at_135": old}


def fixed_of(w, n, t, r):
    return w["closed"]["sums"]["tunes"][t][r]["by_limit"]["2.5%"]["this_low_fixed"], NAMES.index(n)


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = Path(d.name)

    def run_it(self, w, text=None, spoil=None, out="out", more=None):
        files = {}
        for k, x in w.items():
            raw = ("\n".join(["\t".join(x[0]), *("\t".join(map(str, r.values())) for r in x)]) + "\n" if isinstance(x, list) else json.dumps(x)).encode()
            p = self.d / f"{k}.in"
            p.write_bytes(raw)
            files[k] = {"path": str(p), "name": f"made-up/{k}", "sha256": "0" * 64 if k == spoil else sha(raw)}
        files |= more or {}
        a, b = (text or the_list()).encode(), json.dumps({"schema": rec.SCHEMA_SOURCES, "files": files, "sums": HADRONIC}).encode()
        (self.d / "list.md").write_bytes(a)
        (self.d / "sources.json").write_bytes(b)
        self.files = files
        return self.call("make", "--list", self.d / "list.md", "--expect-list-sha256", sha(a), "--sources", self.d / "sources.json", "--expect-sources-sha256", sha(b), "--out", self.d / out)

    def call(self, *argv):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            rc = mu.main([str(x) for x in argv])
        return rc, said.getvalue()

    def rows(self, out="out"):
        return [r | {"file": n} for n in mu.FILES.values() for r in csv.DictReader(io.StringIO((self.d / out / n).read_text()), delimiter="\t")]

    def good(self, w, **k):
        rc, said = self.run_it(w, **k)
        self.assertEqual(rc, 0, said)
        self.all = self.rows(k.get("out", "out"))

    def got(self, entry, quantity=None, **k):
        return [r for r in self.all if r["id"] == entry and (quantity is None or r["quantity"] == quantity) and all(r[a] == b for a, b in k.items())]

    def one(self, *a, **k):
        r = self.got(*a, **k)
        self.assertEqual(len(r), 1, (a, k))
        return r[0]["value"]


class Numbers(Base):
    def setUp(self):
        super().setUp()
        self.w = world()
        self.good(self.w)

    def test_every_entry_and_every_bin(self):
        self.assertEqual({r["id"] for r in self.all}, set(mu.LINES.values()) | set(mu.ORDERED))
        for e in ("entry-chance", "entry-fixed", "entry-second"):
            self.assertEqual({(r["object"], r["tune"], r["reading"][0]) for r in self.got(e)}, {(n, t.upper(), q) for n in MUON for t in T for q in "TSF"})
        for q in ("count", "expected count"):
            self.assertEqual(len(self.got("bin-count", q)), 410)
        self.assertEqual((self.d / "out").stat().st_mode & 0o777, 0o700)

    def test_low_and_high(self):
        marks = {(r["object"], r["tune"].lower(), r["reading"]): r["value"] for r in self.got("entry-count", "by the 2.5% standard")}
        for (n, t, q), v in marks.items():
            r = READ["TSF".index(q)]
            self.assertEqual(v, "low" if r in LOW.get((n, t), ()) else "high" if r in HIGH.get((n, t), ()) else "neither")
        for q, l122, h122, l172 in (("T", "2", "0", "3"), ("S", "2", "0", "3"), ("F", "1", "1", "2")):
            self.assertEqual((self.one("low-high-122", "low by the 2.5% standard", reading=q), self.one("low-high-122", "high by the 2.5% standard", reading=q), self.one("low-high-172", "low by the 2.5% standard", reading=q)), (l122, h122, l172))

    def test_means(self):
        O = self.w["closed"]["sums"]
        for r, q in zip(READ, "TSF"):
            y = [O["tunes"][t][r]["by_limit"]["2.5%"] for t in T]
            self.assertAlmostEqual(float(self.one("mean-172", reading=q)), sum(sum(z["low_anew"]) for z in y), places=12)
            self.assertAlmostEqual(float(self.one("mean-122", reading=q)), sum(v for z in y for n, v in zip(NAMES, z["low_anew"]) if n in MUON), places=12)
            self.assertAlmostEqual(float(self.one("mean-172-fixed", "high by the 2.5% standard, mean with a fixed offset", reading=f"{q}, fixed offset")), sum(z["bins_high_in_a_set"]["mean"] for z in y), places=12)
        r = self.got("bound-172")
        self.assertEqual([(x["value"], x["source"], x["source_sha256"]) for x in r], [("4.3", "calculated: 172 x 0.025", "none")])
        self.assertEqual(self.one("mean-bins", "low by the 2.5% standard with a fixed offset, 95% quantile", tune="G18"), "17.0")

    def test_smallest_with_ties(self):
        w = world()
        for n in ("C2 made up 1", "C2 made up 5"):
            row = next(r for r in w["sums"] if (r["entry"], r["tune"], r["reading"]) == (n, "g18", "scaled"))
            row["covered"] = w["second_sums"][f"{n}|g18|scaled"]["count"] = w["closed"]["sums"]["tunes"]["g18"]["scaled"]["counts"][NAMES.index(n)] = 181
        row = next(r for r in w["sums"] if (r["entry"], r["tune"], r["reading"]) == ("C2 made up 9", "g18", "scaled"))
        row["chance_this_low"] = .026
        self.good(w, out="ties")
        self.assertEqual({r["object"] for r in self.got("smallest-count", "count", tune="G18", reading="S") if "shares in p_par" in r["object"]}, {"shares in p_par: C2 made up 1", "shares in p_par: C2 made up 5"})
        self.assertEqual([r["object"] for r in self.got("smallest-chance", "count", tune="G18", reading="S") if "shares in p_par" in r["object"]], ["shares in p_par: C2 made up 9"])

    def test_limits_by_the_rule_of_135(self):
        alpha = .025 / 198
        for t in T:
            p, k = self.w["second_bins"]["rule_b"][t]["target_drawn"], self.w["closed"]["muon"]["tunes"][t]["tested"]["counts"]
            for w in ("with", "without"):
                limit = {r["object"].split("(bin ")[1][:-1]: r["value"] for r in self.got("bin-limit", f"limit, {w} the allowance for scatter in the target", tune=t.upper())}
                self.assertEqual({c for c, v in limit.items() if v == "not judged"}, {str(c) for c in mu.NOT_JUDGED})
                for c, q, n in zip(CELLS, p, k):
                    if c not in mu.NOT_JUDGED:
                        q = q - 3 * math.sqrt(q * (1 - q) / 2e6) if w == "with" else q
                        terms = [math.exp(math.lgamma(301) - math.lgamma(i + 1) - math.lgamma(301 - i) + i * math.log(q) + (300 - i) * math.log1p(-q)) for i in range(301)]
                        m = int(limit[str(c)])
                        self.assertTrue(sum(terms[:m + 1]) < alpha <= sum(terms[:m + 2]))
        for q in (.6, .6751, .68269, .69, .75):  # the running sum gives what the rule's own function gives
            self.assertEqual(mu.limit_of(q), flag_count(q, 300, mu.ALPHA))
        self.assertEqual(self.one("judged", "at or below the limit, with the allowance"), "2")
        self.assertEqual(self.one("judged", "bins that the 135 MeV rule judges"), "198")

    def test_numbers_of_single_bins(self):
        self.assertEqual([self.one("bin-standard", "low by the 2.5% standard", tune=t, object="the 205 single bins") for t in ("G18", "AR23")], ["3", "3"])
        self.assertEqual([self.one("bin-standard", "low by the 2.5% standard", tune=t, object="the seven bins that are not judged") for t in ("G18", "AR23")], ["1", "1"])
        self.assertEqual(self.one("bin-standard", "low by the 2.5% standard at both tunes"), "1")
        least = min(v for t in T for v in self.w["closed"]["muon"]["tunes"][t]["tested"]["by_limit"]["2.5%"]["this_low_fixed"])
        self.assertEqual(float(self.one("any-of-410", "the smallest chance of a count this low with a fixed offset")), least)
        self.assertEqual(float(self.got("any-of-410")[-1]["value"]), min(1, 410 * least))
        self.assertEqual([r["value"] for r in self.got("low-above")], ["3"] * 4)

    def test_questions(self):
        self.assertEqual(self.one("q1"), "no")
        self.assertEqual({(r["object"], r["tune"]) for r in self.got("q2") if r["tune"] != "both tunes"}, {(n, t.upper()) for n, t in LOW if n in MUON})
        self.assertEqual([(r["object"][-8:], r["value"]) for r in self.got("q3")], [("ged bins", "yes"), ("(bin 77)", "yes")])
        w = world()
        for r in w["at_135"]:
            r["coverage"] = "not low" if r["coverage"] == "low" else r["coverage"]
        self.good(w, out="none")
        self.assertEqual([r["value"] for r in self.got("q3")], ["no"])

    def test_two_calculations_on_two_sides(self):
        self.assertEqual([r["value"] for r in self.got("two-sides")], ["0"])
        w = world()
        x, i = fixed_of(w, "C1 made up 3", "g18", "tested")
        x[i], w["second_sums"]["C1 made up 3|g18|tested"]["chance_fixed"] = .0249, .0251
        w["closed"]["muon"]["tunes"]["ar23"]["tested"]["by_limit"]["2.5%"]["this_low_fixed"][77], w["second_bins"]["ar23"]["bins"][77]["chance_fixed"] = .026, .024
        self.good(w, out="sides")
        rows = self.got("two-sides")
        self.assertEqual([(r["object"].split(" (")[-1], r["value"]) for r in rows[:-1]], [("C1 made up 3", "the first"), ("bin 77)", "the first")])
        self.assertEqual((len(rows), rows[-1]["value"]), (3, "2"))
        self.assertEqual([self.one("entry-fixed", object="C1 made up 3", tune="G18", reading="T, fixed offset"), self.one("entry-second", object="C1 made up 3", tune="G18", reading="T, fixed offset")], ["0.0249", "0.0251"])
        self.assertEqual([r["value"] for r in self.got("low-above", tune="AR23")], ["3", "2"])

    def test_a_source_from_a_commit(self):
        repo = self.d / "repo"
        repo.mkdir()
        git = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=x", "-c", "user.email=x@x.invalid", "-c", "core.hooksPath=/dev/null", *a], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
        git("init", "-q")
        raw = (self.d / "at_135.in").read_bytes()
        (repo / "t.tsv").write_bytes(raw)
        git("add", "t.tsv")
        git("commit", "-q", "-m", "x")
        x = {"repository": str(repo), "blob": f"{git('rev-parse', 'HEAD')}:t.tsv", "name": "main/t.tsv", "sha256": sha(raw)}
        self.good(world(), out="blob", more={"at_135": x})
        self.assertIn("main/t.tsv", self.got("q3")[0]["source"])
        for change, words in (({"sha256": "0" * 64}, "another sha256"), ({"blob": "HEAD:no"}, "not in that commit"), ({"name": "/a"}, "no name for the record")):
            rc, said = self.run_it(world(), out="no", more={"at_135": x | change})
            self.assertEqual(rc, rec.RC_STOP)
            self.assertIn(words, said)


class Stops(Base):
    def stops(self, words, w, **k):
        rc, said = self.run_it(w, **k)
        self.assertEqual(rc, rec.RC_STOP, said)
        self.assertRegex(said, words)
        self.assertFalse((self.d / "out").exists())
        return said

    def test_inputs_and_list(self):
        self.stops("source closed: another sha256", world(), spoil="closed")
        self.stops("not exactly one line for", world(), text=the_list(without=[(2, "how many of the 172")]))
        self.stops("has no source", world(), text=the_list().replace("## 2. x\n\n| What | For | Rounding |\n|---|---|---|\n", "## 2. x\n\n| What | For | Rounding |\n|---|---|---|\n| one more | x | y |\n"))

    def test_sources_that_disagree(self):
        def entry(w):
            w["second_sums"]["B1 total|g18|tested"]["count"] += 1

        def chance(w):
            w["second_bins"]["rule_b"]["g18"]["chance"][50] *= 1 + 1e-7

        def mark(w):
            next(r for r in w["sums"] if r["entry"] == "C1 made up 3")["chance_this_low"] = .5

        for f, words in ((entry, "another count of an entry"), (chance, "chance by the 135 MeV rule"), (mark, "mark an entry differently"),
                         (lambda w: w["second_bins"]["rule_b"]["low"].pop(), "other bins at or below the limit"), (lambda w: w["second_bins"]["judged_at_135"].__setitem__(0, False), "judge other bins"),
                         (lambda w: w["second_bins"]["ar23"]["bins"][9].update(count=1), "another count of a single bin"), (lambda w: w["at_135"].pop(), "other single bins"),
                         (lambda w: w["at_135"][4].update(pz_low=9), "other edges"), (lambda w: w["at_135"][40].update(coverage="x"), "marks a bin in another way")):
            with self.subTest(words):
                w = world()
                f(w)
                self.stops(words, w)

    def test_an_error_shows_no_value(self):
        w = world()
        w["second_bins"]["rule_b"]["g18"]["target_drawn"][7] = "secret0.68"
        self.assertNotIn("secret", self.stops(r"^STOP ValueError at record139_muon\.py:\d+$", w))

    def test_what_is_printed_shows_no_result(self):
        rc, said = self.run_it(world())
        self.assertEqual(rc, 0)
        for line in said.splitlines()[:-1]:
            self.assertRegex(line, r"^[0-9a-f]{64}  [a-z0-9.-]+$")


class Deliver(Base):
    def test_exactly_the_agreed_bytes(self):
        self.assertEqual(self.run_it(world())[0], 0)
        names = [*mu.FILES.values(), rec.RECORD]
        whole = "".join(f"{sha((self.d / 'out' / n).read_bytes())}  {n}\n" for n in names).encode()

        def go(raw, to):
            (self.d / "agreed").write_bytes(raw)
            return self.call("deliver", "--made", self.d / "out", "--agreed", self.d / "agreed", "--expect-agreed-sha256", sha(raw), "--to", self.d / to)
        rc, said = go(whole, "to")
        self.assertEqual(rc, 0, said)
        self.assertTrue(all((self.d / "to" / n).read_bytes() == (self.d / "out" / n).read_bytes() for n in names))
        first = whole.splitlines(keepends=True)
        for raw, words in ((b"".join(first[1:]), "not all files of one run"), (b"".join(first[:-1]), "is not among the agreed"), (whole.replace(whole[:8], b"00000000"), "another sha256"), (whole + b"x\n", "a line of another form")):
            rc, said = go(raw, "no")
            self.assertEqual(rc, rec.RC_STOP)
            self.assertIn(words, said)
            self.assertFalse((self.d / "no").exists())


if __name__ == "__main__":
    unittest.main()
