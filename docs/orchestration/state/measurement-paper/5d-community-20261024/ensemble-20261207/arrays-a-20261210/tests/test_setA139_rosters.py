"""make_setA139_rosters.py and the three committed rosters of b51-b2000 (DIR-RULING SETA139-BATCHES-1222)."""
import hashlib
import json
import re
import sys
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import make_setA139_rosters as mr  # noqa: E402
import test_setA139 as ts  # noqa: E402

ROST = HERE.parent / "tables" / "rosters"
HEAD = ["# ensemble-roster/1", "definition\tclass\twriter\tstem\ttask_argv_sha256"]
SHAS = {"setA-139-b2.tsv": "f08c1a38ca5e6ba2944d311fd8e3d3ceab45efc31861dac5aa2b062fcbef195b",
        "setA-139-b3.tsv": "2200ed5cebccafcf6709c47956c73b0d62442a204168c83cc527fc2e381ce6d9",
        "setA-139-b4.tsv": "e4994f143012682f9c8c199902cf57e2ca07c7c8d009d6b3ce05f4768a3c6b99"}


def read(name):
    lines = (ROST / name).read_text().split("\n")
    assert lines[:2] == HEAD and lines[-1] == ""
    return [ln.split("\t") for ln in lines[2:-1]]


class Rosters(unittest.TestCase):
    def setUp(self):
        ts.need_history(self)

    def test_the_frozen_files_are_the_generated_ones(self):
        self.assertEqual({n: hashlib.sha256((ROST / n).read_bytes()).hexdigest() for n in SHAS}, SHAS)
        self.assertEqual({n: hashlib.sha256(t.encode()).hexdigest() for n, t in
                          mr.rosters(str(ts.REPO), ts.BASE).items()}, SHAS)

    def test_together_they_are_b51_to_b2000_once_each_in_order(self):
        got = [r for n in SHAS for r in read(n)]
        self.assertEqual([r[3] for r in got], [f"data_b{b}_j{100 + b}" for b in range(51, 2001)])
        self.assertEqual({tuple(r[:3]) for r in got}, {("139", "C_stat set A", "s5p_numerics")})
        self.assertEqual([len(read(n)) for n in SHAS], [640, 640, 670])
        self.assertEqual(len({r[4] for r in got}), 1950)

    def test_the_rule_gives_setA139s_own_roster_for_b1_to_b50(self):
        """the same rule at b1-b50 is byte for byte the roster setA139's table builder writes from the ten task lines"""
        table, files = ts.build()
        tmpl = mr.template(str(ts.REPO), ts.BASE)
        self.assertEqual(ts.mt.roster_text(mr.rows(tmpl, 1, 50)), files[ts.mt.ROSTER_SA139])
        first = table["members"][0]["producer_argv"]
        self.assertEqual(mr.member_argv(tmpl, 1), first)
        # and a later member differs from the first in its pair alone
        diff = [(x, y) for x, y in zip(first, mr.member_argv(tmpl, 2000), strict=True) if x != y]
        self.assertEqual(diff, [("--pairs=1:101", "--pairs=2000:2100")])

    def test_a_digest_is_its_argv_files(self):
        """recomputed here from setA139's first argv, with the generator's json layout"""
        table, files = ts.build()
        text = files[f"{ts.mt.ATT_SA139}/data_b1_j101/argv.json"]
        rows = {r[3]: r[4] for n in SHAS for r in read(n)}
        self.assertEqual(json.loads(text), table["members"][0]["producer_argv"])
        for b in (51, 690, 691, 1330, 1331, 2000):
            want = hashlib.sha256(text.replace("--pairs=1:101", f"--pairs={b}:{100 + b}").encode()).hexdigest()
            self.assertEqual(rows[f"data_b{b}_j{100 + b}"], want)

    def test_the_wrappers_own_reader_takes_each_row(self):
        import run_arrays_a as ra
        for n in SHAS:
            got = ra.roster_139((ROST / n).read_bytes(), "s5p_numerics", "C_stat set A")
            self.assertEqual(got, {r[3]: r[4] for r in read(n)})

    def test_batches_that_skip_overlap_or_stop_short_refuse(self):
        good = dict(mr.BATCHES)
        mr.check_batches(good)
        for what, new in (("a gap", {"setA139b3": (692, 1330, "x.tsv")}), ("an overlap", {"setA139b3": (690, 1330, "x.tsv")}),
                          ("short", {"setA139b4": (1331, 1999, "x.tsv")}), ("long", {"setA139b4": (1331, 2001, "x.tsv")}),
                          ("b50 again", {"setA139b2": (50, 690, "x.tsv")}),
                          ("one file for two", {"setA139b3": (691, 1330, "setA-139-b2.tsv")})):
            with self.subTest(what), self.assertRaises(mr.mt.Refused):
                mr.check_batches({**good, **new})

    def test_another_template_refuses(self):
        for patch, why in ((unittest.mock.patch.object(mr.ra, "SA139_ARGV_TEMPLATE", "0" * 64), "not the one the driver binds"),
                           (unittest.mock.patch.dict(mr.mt.SA139, {"lines": (6, 17)}), "templates, not one")):
            with self.subTest(why), patch, self.assertRaisesRegex(mr.mt.Refused, why):
                mr.template(str(ts.REPO), ts.BASE)

    def test_the_seeds_shared_with_the_periods_are_the_documented_ten(self):
        """README "Shared bootstrap seeds": b alone seeds a replica's draws (s5n_pseudo.bootstrap_replica)"""
        per = {int(m[1]) for m in re.finditer(r"5b_P[ABC]_b([0-9]+)_j-", (ROST / "periods-139.tsv").read_text())}
        self.assertEqual(sorted(per & set(range(1, 2001))), list(range(1001, 1011)))
        self.assertEqual(len(per), 30)


if __name__ == "__main__":
    unittest.main()
