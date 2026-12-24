#!/usr/bin/env python3
"""Tests of the T1 member rule (fs4_t1_members.py), on step (iii)'s synthetic experiment."""
import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
sys.path.insert(0, str(Path(__file__).parent))
import fb_pilot_probe as P  # noqa: E402
import fb_pilot_s as S  # noqa: E402
import fs4_t1_members as M  # noqa: E402
import test_fb_pilot_s as TS  # noqa: E402


def comp_of(e) -> dict:
    """The member's components as prep computes them: the base construction's float32 role matrices."""
    mats = P.role_matrices(e, np.float32)
    refs = S.references(e, mats)
    return M.components(mats, {r: refs[r]["sim_fit"] for r in M.ROLES})


def f64sha(x) -> str:
    return hashlib.sha256(np.ascontiguousarray(np.asarray(x, np.float64)).tobytes()).hexdigest()


class Tmp(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tmp = Path(self._t.name)

    def tearDown(self):
        self._t.cleanup()


class T1Components(unittest.TestCase):
    def test_sim_is_each_roles_index_reference_digest_and_obs_the_counted_observed_rows(self):
        e = TS.exp(seed=3)
        mats = P.role_matrices(e, np.float32)
        refs = S.references(e, mats)
        comp = M.components(mats, {r: refs[r]["sim_fit"] for r in M.ROLES})
        for r in M.ROLES:
            self.assertEqual(comp["sim"][r], S.reference_record(r, refs[r])["sha256_float64"], r)
        self.assertEqual(comp["obs"], f64sha(np.asarray(e["obs"])[np.asarray(e["obs_counts"]) > 0]))

    def test_the_digest_is_the_agreed_json_form(self):
        comp = comp_of(TS.exp(seed=1))
        want = hashlib.sha256(json.dumps({"sim": comp["sim"], "obs": comp["obs"]}, sort_keys=True,
                                         separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(M.member_digest(comp), want)

    def test_the_wrong_roles_a_misshapen_mask_and_trailing_observed_rows_refuse(self):
        e = TS.exp(seed=2)
        mats = P.role_matrices(e, np.float32)
        refs = S.references(e, mats)
        sim_fit = {r: refs[r]["sim_fit"] for r in M.ROLES}
        with self.assertRaisesRegex(M.Refusal, "the roles are"):
            M.components({r: mats[r] for r in M.LOOP_ROLES}, sim_fit)
        bad = dict(sim_fit, reg=sim_fit["reg"][:-1])
        with self.assertRaisesRegex(M.Refusal, "reg: the simulation mask has shape"):
            M.components(mats, bad)
        flipped = dict(sim_fit, ref=sim_fit["ref"][::-1].copy())
        with self.assertRaisesRegex(M.Refusal, "leading rows"):
            M.components(mats, flipped)


class T2Digest(unittest.TestCase):
    def test_two_builds_of_one_construction_are_one_member(self):
        self.assertEqual(M.member_digest(comp_of(TS.exp(seed=4))), M.member_digest(comp_of(TS.exp(seed=4))))

    def test_a_changed_simulation_row_or_counted_observed_row_is_another_member(self):
        e = TS.exp(seed=5)
        base = M.member_digest(comp_of(e))
        sim = copy.deepcopy(e)
        sim["MCgen"][0, 0] += np.float32(0.5)
        self.assertNotEqual(M.member_digest(comp_of(sim)), base)
        obs = copy.deepcopy(e)
        i = int(np.flatnonzero(np.asarray(obs["obs_counts"]) > 0)[0])
        obs["obs"][i, 1] += np.float32(0.5)
        self.assertNotEqual(M.member_digest(comp_of(obs)), base)

    def test_an_uncounted_observed_row_and_the_counts_values_do_not_change_the_member(self):
        e = TS.exp(seed=6)
        base = M.member_digest(comp_of(e))
        z = copy.deepcopy(e)
        i = int(np.flatnonzero(np.asarray(z["obs_counts"]) == 0)[0])
        z["obs"][i, 2] += np.float32(0.5)
        self.assertEqual(M.member_digest(comp_of(z)), base)
        c = copy.deepcopy(e)
        j = np.asarray(c["obs_counts"]) > 0
        c["obs_counts"][j] = c["obs_counts"][j] + 1
        self.assertEqual(M.member_digest(comp_of(c)), base)

    def test_a_signal_only_construction_has_a_member_whose_ref_population_is_empty(self):
        e = TS.exp(seed=7)
        e["tmpl_w"] = np.zeros_like(e["tmpl_w"])
        comp = comp_of(e)
        self.assertEqual(comp["sim"]["ref"], hashlib.sha256(b"").hexdigest())
        self.assertNotEqual(M.member_digest(comp), M.member_digest(comp_of(TS.exp(seed=7))))


def write_index(d: Path, comp: dict, inputs=None, policy=None) -> tuple[Path, str]:
    s = {**(policy or M.SET_POLICY), "roles": {r: {"file": f"E1_{r}.json", "reference": {"sha256_float64": comp["sim"][r]}}
                                              for r in M.ROLES}}
    d.mkdir(parents=True, exist_ok=True)
    for r in M.ROLES:
        (d / f"E1_{r}.json").write_text(json.dumps({"role": r}))
    p = d / "INDEX.json"
    p.write_bytes(json.dumps({"inputs": inputs if inputs is not None else dict(M.S_REUSE_INPUTS),
                              "sets": {"E1": s}}).encode())
    return p, hashlib.sha256(p.read_bytes()).hexdigest()


class T3Reuse(Tmp):
    def setUp(self):
        super().setUp()
        self.comp = comp_of(TS.exp(seed=8))

    def test_the_matching_index_at_its_pin_is_reusable(self):
        p, sha = write_index(self.tmp / "e", self.comp)
        self.assertEqual(M.reuse_problems(p, self.comp, dict(M.S_REUSE_INPUTS), sha), [])

    def test_an_index_not_at_its_pin_or_unreadable_refuses(self):
        p, sha = write_index(self.tmp / "e", self.comp)
        self.assertIn("is not at", M.reuse_problems(p, self.comp, dict(M.S_REUSE_INPUTS), "0" * 64)[0])
        self.assertIn("not readable", M.reuse_problems(self.tmp / "none.json", self.comp, dict(M.S_REUSE_INPUTS), sha)[0])

    def test_another_policy_or_another_roles_digest_refuses(self):
        p, sha = write_index(self.tmp / "a", self.comp, policy={"max_bin": 63, "offset": 0.0})
        self.assertTrue(any("policy" in b for b in M.reuse_problems(p, self.comp, dict(M.S_REUSE_INPUTS), sha)))
        other = copy.deepcopy(self.comp)
        other["sim"]["clf2"] = "f" * 64
        p, sha = write_index(self.tmp / "b", other)
        bad = M.reuse_problems(p, self.comp, dict(M.S_REUSE_INPUTS), sha)
        self.assertEqual(len(bad), 1)
        self.assertIn("clf2:", bad[0])

    def test_another_rows_inputs_refuse(self):
        p, sha = write_index(self.tmp / "e", self.comp)
        self.assertEqual(M.reuse_problems(p, self.comp, dict(M.S_REUSE_INPUTS), sha), [])
        for k, v in (("pseudo_seed", 990001), ("npz_sha256", "0" * 64), ("bkg_sha256", "0" * 64), ("truth", "x")):
            bad = M.reuse_problems(p, self.comp, dict(M.S_REUSE_INPUTS, **{k: v}), sha)
            self.assertTrue(bad and "inputs" in bad[-1], k)

    def test_an_index_without_e1_refuses(self):
        d = self.tmp / "n"
        d.mkdir()
        p = d / "INDEX.json"
        p.write_bytes(json.dumps({"inputs": dict(M.S_REUSE_INPUTS), "sets": {"E2": {}}}).encode())
        self.assertIn("no set E1", M.reuse_problems(p, self.comp, dict(M.S_REUSE_INPUTS),
                                                    hashlib.sha256(p.read_bytes()).hexdigest())[0])


def rcpt(key, comp, edges="sets/a", files=None, roles=None):
    return M.receipt(key, comp, edges, "1" * 64, None, {"build": 1.0}, files or {r: r * 4 for r in M.ROLES}, roles)


class T4Compose(unittest.TestCase):
    def setUp(self):
        self.a, self.b = comp_of(TS.exp(seed=9)), comp_of(TS.exp(seed=10))

    def test_rows_map_to_members_and_two_keys_of_one_member_share_its_first_set(self):
        doc = M.compose([rcpt("k2", self.a, "sets/k2"), rcpt("k1", self.a, "sets/k1"), rcpt("k3", self.b, "sets/k3")],
                        {"0": "k1", "1": "k2", "2": "k3"})
        ma, mb = M.member_digest(self.a), M.member_digest(self.b)
        self.assertEqual(doc["schema"], M.SCHEMA)
        self.assertEqual(doc["rows"], {"0": ma, "1": ma, "2": mb})
        self.assertEqual(set(doc["members"]), {ma, mb})
        self.assertEqual(doc["members"][ma]["keys"], ["k1", "k2"])
        self.assertEqual(doc["members"][ma]["edges"], "sets/k1")

    def test_one_member_with_two_different_sets_refuses(self):
        with self.assertRaisesRegex(M.Refusal, "built different sets"):
            M.compose([rcpt("k1", self.a), rcpt("k2", self.a, files={r: "x" for r in M.ROLES})], {"0": "k1"})
        roles = dict({r: "built" for r in M.ROLES}, ref=M.ESIG_REF)
        with self.assertRaisesRegex(M.Refusal, "built different sets"):
            M.compose([rcpt("k1", self.a), rcpt("k2", self.a, roles=roles)], {"0": "k1"})

    def test_a_duplicate_key_a_foreign_receipt_and_a_forged_member_refuse(self):
        with self.assertRaisesRegex(M.Refusal, "two receipts"):
            M.compose([rcpt("k1", self.a), rcpt("k1", self.b)], {})
        with self.assertRaisesRegex(M.Refusal, "not a fs4-t1-prep/1"):
            M.compose([dict(rcpt("k1", self.a), schema="x")], {})
        forged = dict(rcpt("k1", self.a), member=M.member_digest(self.b))
        with self.assertRaisesRegex(M.Refusal, "not its components'"):
            M.compose([forged], {})

    def test_a_row_whose_key_has_no_receipt_refuses(self):
        with self.assertRaisesRegex(M.Refusal, "row 5: its prep key k9 has no receipt"):
            M.compose([rcpt("k1", self.a)], {"0": "k1", "5": "k9"})


class T5Resolve(Tmp):
    def setUp(self):
        super().setUp()
        self.comp = comp_of(TS.exp(seed=11))
        self.root = self.tmp / "root"
        _, self.sha = write_index(self.root / "sets" / "k1", self.comp)
        self.doc = M.compose([M.receipt("k1", self.comp, "sets/k1", self.sha, None, {}, {})], {"7": "k1"})
        self.path = self.root / "members.json"
        self.path.write_text(json.dumps(self.doc))

    def test_a_built_set_resolves_under_the_root_and_a_reused_one_at_its_absolute_dir(self):
        member, entry, edges = M.resolve(self.path, "7")
        self.assertEqual(member, M.member_digest(self.comp))
        self.assertEqual(edges, (self.root / "sets" / "k1").resolve())
        abs_dir = self.tmp / "iii" / "edges"
        _, sha = write_index(abs_dir, self.comp)
        doc = M.compose([M.receipt("k1", self.comp, str(abs_dir), sha, str(abs_dir), {}, {})], {"7": "k1"})
        self.path.write_text(json.dumps(doc))
        self.assertEqual(M.resolve(self.path, "7")[2], abs_dir)

    def test_an_unlisted_row_a_missing_member_a_missing_set_and_a_changed_index_refuse(self):
        with self.assertRaisesRegex(M.Refusal, "row 8 is not in"):
            M.resolve(self.path, "8")
        d = copy.deepcopy(self.doc)
        d["members"] = {}
        self.path.write_text(json.dumps(d))
        with self.assertRaisesRegex(M.Refusal, "has no set"):
            M.resolve(self.path, "7")
        self.path.write_text(json.dumps(dict(self.doc, schema="x")))
        with self.assertRaisesRegex(M.Refusal, "is not a fs4-t1-members/1"):
            M.resolve(self.path, "7")
        self.path.write_text(json.dumps(self.doc))
        idx = self.root / "sets" / "k1" / "INDEX.json"
        idx.write_bytes(idx.read_bytes() + b"\n")
        with self.assertRaisesRegex(M.Refusal, "INDEX is not at"):
            M.resolve(self.path, "7")
        idx.unlink()
        with self.assertRaisesRegex(M.Refusal, "set is missing"):
            M.resolve(self.path, "7")

    def test_role_files_hash_the_files_the_index_names(self):
        files = M.role_files(self.root / "sets" / "k1")
        self.assertEqual(set(files), set(M.ROLES))
        p = self.root / "sets" / "k1" / "E1_reg.json"
        self.assertEqual(files["reg"], hashlib.sha256(p.read_bytes()).hexdigest())
        p.write_text("changed")
        self.assertNotEqual(M.role_files(self.root / "sets" / "k1")["reg"], files["reg"])


if __name__ == "__main__":
    unittest.main()
