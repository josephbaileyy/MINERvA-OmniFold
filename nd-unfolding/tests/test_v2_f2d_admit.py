"""Tests for v2_f2d_admit: section 6's failure rule and section 3.5's roster resolution, on synthetic owners and
planted check failures (section 7.2, "The optional rosters")."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

_ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ND))
import v2_f2d_admit as ad  # noqa: E402  (first, so the module under test is the one beside these tests)

RESP = [f"resp/s{i}" for i in range(1, 9)]
PL = [f"pl/u{i}" for i in range(1, 4)] + [f"pl/t{i}" for i in range(1, 4)]
NUWRO = ["nuwro/a", "nuwro/b"]
SAVED = ["nuwro/saved-a", "nuwro/saved-b"]


def owners(resp=RESP, pl=PL):
    o = {"req/central": ad.Owner("required", "req/central"), "req/toy1": ad.Owner("required", "req/toy1"),
         "maps": ad.Owner("shared", "maps"), "model-spread:class": ad.Owner("shared", "model-spread:class")}
    o.update({m: ad.Owner("block", m, "C_resp") for m in resp})
    o.update({m: ad.Owner("block", m, "C_PL5D") for m in pl})
    if resp:
        o["resp:class"] = ad.Owner("block", "resp:class", "C_resp", evidence=True)
    if pl:
        o["pl:class"] = ad.Owner("block", "pl:class", "C_PL5D", evidence=True)
    o.update({m: ad.Owner("nuwro", m) for m in NUWRO})
    o.update({m: ad.Owner("nuwro-saved", m) for m in SAVED})
    return o


class Planted:
    """Checks that fail where planted, counting every call."""
    def __init__(self, fails=()):
        self.fails, self.calls = dict(fails), []

    def check(self, name):
        def run(member):
            self.calls.append((name, member))
            return [self.fails[(name, member)]] if (name, member) in self.fails else []
        return (name, run)

    def checks(self, *names):
        return [self.check(n) for n in names]


BLOCK_CHECKS = ("present", "digest", "receipt", "class", "control9", "control10")


def admitted(fails=(), nuwro_fails=(), saved_fails=(), own=None):
    a = ad.Admission(own or owners())
    a.require_model_spread(True)
    p = Planted(fails)
    kept = {b: a.resolve_block(b, p.checks(*BLOCK_CHECKS)) for b in ad.OPTIONAL_BLOCKS}
    n = Planted(nuwro_fails)
    s = Planted(saved_fails)
    choice = a.resolve_nuwro(NUWRO, n.checks("present", "digest", "receipt", "control9", "control10"),
                             SAVED, s.checks("pin", "schema"))
    return a, kept, choice, p


class Classify(unittest.TestCase):
    def setUp(self):
        self.own = owners()
        self.mapping = {"saved/central.npz": ad.Located("req/central"),
                        "reruns/resp/A1/x.npz": ad.Located("resp/s1", "A1"),
                        "reruns/resp/A0/STOP.json": ad.Located("resp/s1", "A0"),
                        "reruns/resp/B0/STOP.json": ad.Located("resp/s2", "B0")}

    def test_rejected_attempt_is_set_aside_only_on_an_authenticated_receipt(self):
        kept, aside = ad.classify(self.mapping, self.mapping, self.own, {"resp/s1": {"A0"}})
        self.assertEqual(aside, ["reruns/resp/A0/STOP.json"])
        # resp/s2's receipt is missing: its record is not set aside, it stays block-local
        self.assertEqual(kept["reruns/resp/B0/STOP.json"], self.own["resp/s2"])
        self.assertEqual(kept["saved/central.npz"].kind, "required")

    def test_a_rejected_id_of_another_member_sets_nothing_aside(self):
        kept, aside = ad.classify(self.mapping, self.mapping, self.own, {"resp/s2": {"A0"}})
        self.assertEqual(aside, [])
        self.assertIn("reruns/resp/A0/STOP.json", kept)

    def test_an_unassigned_file_stops(self):
        with self.assertRaises(ad.Stop):
            ad.classify(list(self.mapping) + ["saved/stray.npz"], self.mapping, self.own, {})
        with self.assertRaises(ad.Stop):
            ad.classify(["x"], {"x": ad.Located("no-such-member")}, self.own, {})


class Owners(unittest.TestCase):
    def test_owner_validation(self):
        for bad in (("nope", "m", None), ("block", "m", None), ("required", "m", "C_resp"), ("block", "m", "C_x")):
            with self.assertRaises(ValueError):
                ad.Owner(*bad)
        with self.assertRaises(ValueError):
            ad.Owner("shared", "m", evidence=True)

    def test_a_partial_roster_in_the_mapping_stops(self):
        with self.assertRaises(ad.Stop):
            ad.Admission(owners(resp=RESP[:7]))
        with self.assertRaises(ad.Stop):
            ad.Admission({"a": ad.Owner("required", "b")})
        ad.Admission(owners(resp=[], pl=[]))                 # no rerun roster at all is not partial


class FailureRule(unittest.TestCase):
    def test_required_and_shared_failures_stop(self):
        for m in ("req/toy1", "maps"):
            with self.assertRaises(ad.Stop):
                ad.Admission(owners()).fail(m, "digest")
        with self.assertRaises(ad.Stop):
            ad.Admission(owners()).fail("unmapped", "digest")

    def test_model_spread_failure_stops(self):
        with self.assertRaises(ad.Stop):
            ad.Admission(owners()).require_model_spread(False, "C-COMPLETE FAIL")

    def test_nuwro_failure_outside_the_rule_stops(self):
        a = ad.Admission(owners())
        a.require_model_spread(True)
        for m in (NUWRO[0], SAVED[0]):
            with self.assertRaises(ad.Stop):
                a.fail(m, "digest")
        with self.assertRaises(ad.Stop):
            ad.Admission(owners()).resolve_nuwro(NUWRO, [], SAVED, [])


class Blocks(unittest.TestCase):
    def test_all_pass_keeps_both(self):
        a, kept, choice, p = admitted()
        self.assertEqual(kept, {"C_resp": True, "C_PL5D": True})
        self.assertEqual(a.omitted, {})
        self.assertEqual(len(p.calls), len(BLOCK_CHECKS) * (9 + 7))

    def test_absent_partial_failed_each_omit_the_block_and_nothing_stops(self):
        cases = {"absent": ("present", "resp/s3"), "corrupt digest": ("digest", "resp/s8"),
                 "run record of another attempt": ("receipt", "resp/s2"),
                 "missing receipt beside a failed attempt's record": ("receipt", "resp/s5"),
                 "class verifier fails": ("class", "resp:class"), "class output missing": ("present", "resp:class"),
                 "comparator key path": ("control9", "resp/s1"), "failed resume": ("present", "resp/s4"),
                 "side file": ("control10", "resp/s6")}
        for why, (check, member) in cases.items():
            with self.subTest(why):
                a, kept, choice, p = admitted({(check, member): why})
                self.assertEqual(kept, {"C_resp": False, "C_PL5D": True})
                self.assertEqual(a.omitted["C_resp"], {"member": member, "check": check, "detail": why})
                roster = a.freeze()
                self.assertTrue(set(RESP).isdisjoint(roster["members"]))
                self.assertTrue(set(PL) <= set(roster["members"]))

    def test_no_later_check_runs_on_an_omitted_block(self):
        a, kept, choice, p = admitted({("digest", "resp/s1"): "bad"})
        self.assertFalse(any(m.startswith("resp") and n in ("receipt", "class", "control9", "control10")
                             for n, m in p.calls))
        a.freeze()
        a.fail("resp/s2", "control10", "not checked again")          # ignored: the block is omitted

    def test_a_block_with_no_roster_is_a_named_omission(self):
        a = ad.Admission(owners(resp=[]))
        a.require_model_spread(True)
        self.assertFalse(a.resolve_block("C_resp", []))
        self.assertEqual(a.omitted["C_resp"]["check"], "roster")
        with self.assertRaises(ad.Stop):
            a.resolve_block("C_x", [])

    def test_a_kept_block_failing_after_the_freeze_stops(self):
        a, kept, choice, p = admitted()
        a.freeze()
        with self.assertRaises(ad.Stop):
            a.fail("resp/s3", "control6", "a denominator")
        with self.assertRaises(ad.Stop):
            a.fail("req/central", "control6")
        with self.assertRaises(ad.Stop):
            a.resolve_block("C_resp", [])


class Nuwro(unittest.TestCase):
    def test_reruns_kept(self):
        a, kept, choice, p = admitted()
        self.assertEqual(choice, "rerun")
        r = a.freeze()
        self.assertTrue(set(NUWRO) <= set(r["members"]) and set(SAVED).isdisjoint(r["members"]))

    def test_a_failing_rerun_brings_in_the_saved_pair(self):
        a, kept, choice, p = admitted(nuwro_fails={("control9", "nuwro/b"): "meta differs"})
        self.assertEqual(choice, "saved")
        r = a.freeze()
        self.assertTrue(set(SAVED) <= set(r["members"]) and set(NUWRO).isdisjoint(r["members"]))
        self.assertIn("nuwro/b", r["nuwro_reason"]["rerun"])

    def test_a_failing_saved_file_omits_the_nuwro_lines(self):
        for check in ("pin", "schema"):
            with self.subTest(check):
                a, kept, choice, p = admitted(nuwro_fails={("present", "nuwro/a"): "absent"},
                                              saved_fails={(check, "nuwro/saved-b"): "bad"})
                self.assertEqual(choice, "omitted")
                r = a.freeze()
                self.assertTrue(set(SAVED + NUWRO).isdisjoint(r["members"]))
                self.assertEqual(set(r["nuwro_reason"]), {"rerun", "saved"})
                a.fail("nuwro/saved-a", "control6")                    # not kept: ignored

    def test_one_staged_rerun_is_a_failure_of_the_pair(self):
        a = ad.Admission(owners())
        a.require_model_spread(True)
        self.assertEqual(a.resolve_nuwro(NUWRO[:1], [], SAVED, []), "saved")

    def test_a_kept_nuwro_file_failing_after_the_freeze_stops(self):
        for fails, kept_member in (({}, "nuwro/a"), ({("digest", "nuwro/a"): "x"}, "nuwro/saved-a")):
            a, kept, choice, p = admitted(nuwro_fails=fails)
            a.freeze()
            with self.assertRaises(ad.Stop):
                a.fail(kept_member, "control6")

    def test_one_saved_file_omits_the_lines(self):
        a = ad.Admission(owners())
        a.require_model_spread(True)
        self.assertEqual(a.resolve_nuwro(NUWRO[:1], [], SAVED[:1], []), "omitted")

    def test_members_of_another_kind_stop(self):
        for reruns, saved in ((["req/central", NUWRO[1]], SAVED), (NUWRO, [SAVED[0], NUWRO[0]])):
            a = ad.Admission(owners())
            a.require_model_spread(True)
            with self.assertRaises(ad.Stop):
                a.resolve_nuwro(reruns, [], saved, [])

    def test_resolved_once(self):
        a, kept, choice, p = admitted()
        with self.assertRaises(ad.Stop):
            a.resolve_nuwro(NUWRO, [], SAVED, [])


class Freeze(unittest.TestCase):
    def test_freeze_order_and_digest(self):
        a = ad.Admission(owners())
        with self.assertRaises(ad.Stop):
            a.freeze()                                         # before the model-spread PASS
        a.require_model_spread(True)
        with self.assertRaises(ad.Stop):
            a.freeze()                                         # before the NuWro rule
        a1, *_ = admitted({("digest", "pl/t2"): "x"})
        a2, *_ = admitted({("digest", "pl/t2"): "x"})
        r1, r2 = a1.freeze(), a2.freeze()
        self.assertEqual(r1, r2)
        self.assertEqual(len(r1["sha256"]), 64)
        self.assertEqual(r1["omitted"], {"C_PL5D": {"member": "pl/t2", "check": "digest", "detail": "x"}})
        self.assertIn("req/toy1", r1["members"])
        self.assertIn("maps", r1["members"])
        self.assertNotIn("pl:class", r1["members"])
        self.assertIn("resp:class", r1["members"])
        with self.assertRaises(ad.Stop):
            a1.freeze()
        self.assertNotEqual(r1["sha256"], admitted()[0].freeze()["sha256"])

    def test_kept(self):
        a, *_ = admitted({("class", "pl:class"): "x"}, nuwro_fails={("digest", "nuwro/a"): "x"})
        a.freeze()
        self.assertEqual([a.kept(m) for m in ("req/central", "resp/s1", "pl/u1", "nuwro/a", "nuwro/saved-a")],
                         [True, True, False, False, True])


if __name__ == "__main__":
    unittest.main()
