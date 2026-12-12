"""split_sets against the committed task tables at HEAD, and its refusals on edited tables.

Run from anywhere: python3 -m unittest <this file>.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import split_sets as ss     # noqa: E402

RAW = (Path(ss.__file__).parent / "member-sets.tsv").read_bytes()


def table(raw: bytes) -> list[list[str]]:
    return [ln.split("\t") for ln in raw.decode().splitlines()[2:]]


class Split(unittest.TestCase):
    def test_the_committed_file_is_the_build_at_head_below_its_header(self):
        self.assertEqual(ss.build("HEAD").split(b"\n", 1)[1], RAW.split(b"\n", 1)[1])

    def test_the_sets_and_roles(self):
        t = table(RAW)
        count = {}
        for product, role, source, s in t:
            count[(s, role)] = count.get((s, role), 0) + 1
        self.assertEqual(count, {("cbind", "block"): 350, ("cbind", "central"): 2, ("cbind", "clipmean"): 4,
                                 ("cbind", "control"): 3, ("cbind", "seed"): 2, ("fixval", "stat"): 99,
                                 ("refree", "stat"): 3900, ("fixval", "toy"): 1199, ("validation", "toy"): 1, ("validation", "stat"): 1,
                                 ("validation", "control"): 1})

    def test_the_validation_members_are_the_ruled_three_and_reruns(self):
        v = {(r[0], r[2]) for r in table(RAW) if r[3] == "validation"}
        self.assertEqual(v, {("ll5d_ar23_toy_all_4761060.npz", "rerun"), ("ll5d_ar23_stat_1.npz", "rerun"),
                             ("ll5d_data_control_setA_b1.npz", "rerun")})

    def test_setA_b1_is_the_only_affected_control(self):
        ctl = {r[0].split("_control_")[1][:-4]: r[3] for r in table(RAW) if r[1] == "control"}
        self.assertEqual(ctl, {"setA_b1": "validation", "MaRES_0": "cbind", "Flux_0": "cbind",
                               "GEANT_Pion_0": "cbind"})

    def test_every_new_stat_id_is_refree(self):
        new = [r for r in table(RAW) if r[2] == "new"]
        self.assertEqual(len(new), 3900)
        self.assertTrue(all(r[1] == "stat" and r[3] == "refree" for r in new))


class Refuses(unittest.TestCase):
    def edited(self, edit):
        real = ss.rows

        def rows(rev, name):
            return edit(name, [dict(r) for r in real(rev, name)])
        return mock.patch.object(ss, "rows", rows)

    def build_refuses(self, edit):
        with self.edited(edit):
            with self.assertRaises(ss.Refused):
                ss.build("HEAD")

    def test_an_unclassified_role_refuses(self):
        def edit(name, rs):
            if name == "rerun-tasks.tsv":
                rs[0]["role"] = "nullexp"
            return rs
        self.build_refuses(edit)

    def test_a_new_task_that_is_not_stat_refuses(self):
        def edit(name, rs):
            if name == "stat-new-tasks.tsv":
                rs[0]["role"] = "toy"
            return rs
        self.build_refuses(edit)

    def test_a_missing_validation_member_refuses(self):
        def edit(name, rs):
            return [r for r in rs if r["product"] != "ll5d_ar23_stat_1.npz"] if name == "rerun-tasks.tsv" else rs
        self.build_refuses(edit)

    def test_a_validation_product_under_another_role_refuses(self):
        def edit(name, rs):
            if name == "rerun-tasks.tsv":
                for r in rs:
                    if r["product"] == "ll5d_ar23_stat_1.npz":
                        r["role"] = "toy"
            return rs
        self.build_refuses(edit)

    def test_a_repeated_product_refuses(self):         # same length, same sets: only the repeat check sees it
        def edit(name, rs):
            if name == "rerun-tasks.tsv":
                blocks = [r for r in rs if r["role"] == "block"]
                blocks[1]["product"] = blocks[0]["product"]
            return rs
        self.build_refuses(edit)

    def test_a_count_off_by_one_refuses(self):         # a block relabelled toy: valid row by row, wrong totals
        def edit(name, rs):
            if name == "rerun-tasks.tsv":
                next(r for r in rs if r["role"] == "block")["role"] = "toy"
            return rs
        self.build_refuses(edit)


if __name__ == "__main__":
    unittest.main()
