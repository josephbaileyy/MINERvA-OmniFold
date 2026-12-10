#!/usr/bin/env python3
"""Mutation check of the T1 member rule (fs4_t1_members.py): each mutant plants one defect in a copy of the module,
and the named test must fail on it. The copy is fs4_t1_prep_probe_mutation's tree; the baseline must pass first.

    fs4_t1_members_mutation.py [--only SUBSTRING]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fs4_t1_prep_probe_mutation import ND, copy_tree  # noqa: E402

MOD, TESTS = "fs4_t1_members.py", "test_fs4_t1_members"
EXPECTED_TESTS = 19

MUTANTS = [  # (name, old, new, the test that must fail)
    ("sim hashes the whole fit, not its simulation rows", "sim[r] = rows_sha(fit[mask])", "sim[r] = rows_sha(fit)",
     "test_sim_is_each_roles_index_reference_digest_and_obs_the_counted_observed_rows"),
    ("sim hashes float32 bytes", "np.ascontiguousarray(np.asarray(x, np.float64)).tobytes()",
     "np.ascontiguousarray(np.asarray(x, np.float32)).tobytes()",
     "test_sim_is_each_roles_index_reference_digest_and_obs_the_counted_observed_rows"),
    ("obs hashes the whole ref fit", 'return {"sim": sim, "obs": rows_sha(ref_fit[:n_o])}',
     'return {"sim": sim, "obs": rows_sha(ref_fit)}',
     "test_sim_is_each_roles_index_reference_digest_and_obs_the_counted_observed_rows"),
    ("the digest is not key-sorted", "sort_keys=True,\n", "sort_keys=False,\n", "test_the_digest_is_the_agreed_json_form"),
    ("the digest omits obs", 'json.dumps({"sim": comp["sim"], "obs": comp["obs"]}', 'json.dumps({"sim": comp["sim"]}',
     "test_a_changed_simulation_row_or_counted_observed_row_is_another_member"),
    ("the role set is not checked", "    if set(mats) != set(ROLES) or set(sim_fit) != set(ROLES):\n",
     "    if False:\n", "test_the_wrong_roles_a_misshapen_mask_and_trailing_observed_rows_refuse"),
    ("the mask shape is not checked", "        if mask.shape != (fit.shape[0],):\n", "        if False:\n",
     "test_the_wrong_roles_a_misshapen_mask_and_trailing_observed_rows_refuse"),
    ("observed rows need not lead", "    if ref_mask[:n_o].any() or not ref_mask[n_o:].all():\n", "    if False:\n",
     "test_the_wrong_roles_a_misshapen_mask_and_trailing_observed_rows_refuse"),
    ("reuse takes any INDEX sha", "    if sha256_bytes(raw) != want_sha:\n", "    if False:\n",
     "test_an_index_not_at_its_pin_or_unreadable_refuses"),
    ("reuse ignores the policy", "    if {k: s.get(k) for k in SET_POLICY} != SET_POLICY:\n", "    if False:\n",
     "test_another_policy_or_another_roles_digest_refuses"),
    ("reuse ignores a role's digest", "        if got != comp[\"sim\"][r]:\n", "        if False:\n",
     "test_another_policy_or_another_roles_digest_refuses"),
    ("reuse ignores the pseudo seed", "    want = {k: inputs.get(k) for k in S_REUSE_INPUTS}\n",
     "    want = {k: inputs.get(k) for k in S_REUSE_INPUTS if k != \"pseudo_seed\"}\n", "test_another_rows_inputs_refuse"),
    ("reuse takes a missing E1", "    if s is None:\n        return", "    if s is None:\n        s = {}\n    if False:\n        return",
     "test_an_index_without_e1_refuses"),
    ("compose takes one member's two sets", "            if rc.get(\"role_files\") != m[\"role_files\"] or rc[\"roles\"] != m[\"roles\"]:\n",
     "            if False:\n", "test_one_member_with_two_different_sets_refuses"),
    ("compose ignores roles", " or rc[\"roles\"] != m[\"roles\"]:\n", ":\n",
     "test_one_member_with_two_different_sets_refuses"),
    ("compose takes a duplicate key", "        if rc[\"key\"] in by_key:\n", "        if False:\n",
     "test_a_duplicate_key_a_foreign_receipt_and_a_forged_member_refuse"),
    ("compose trusts a receipt's member", "        if member_digest({\"sim\": rc[\"sim\"], \"obs\": rc[\"obs\"]}) != rc[\"member\"]:\n",
     "        if False:\n", "test_a_duplicate_key_a_foreign_receipt_and_a_forged_member_refuse"),
    ("compose serves the last key's set", "    for rc in sorted(receipts, key=lambda r: r[\"key\"]):",
     "    for rc in sorted(receipts, key=lambda r: r[\"key\"], reverse=True):",
     "test_rows_map_to_members_and_two_keys_of_one_member_share_its_first_set"),
    ("compose drops a row without a receipt", "        if key not in by_key:\n            raise",
     "        if key not in by_key:\n            continue\n            raise", "test_a_row_whose_key_has_no_receipt_refuses"),
    ("resolve takes any INDEX", "    if got != entry[\"index_sha256\"]:\n", "    if False:\n",
     "test_an_unlisted_row_a_missing_member_a_missing_set_and_a_changed_index_refuse"),
    ("resolve takes any schema", "    if doc.get(\"schema\") != SCHEMA:\n", "    if False:\n",
     "test_an_unlisted_row_a_missing_member_a_missing_set_and_a_changed_index_refuse"),
    ("resolve reads a relative set from the cwd", "        edges = Path(members_path).resolve().parent / edges\n",
     "        edges = edges.resolve()\n", "test_a_built_set_resolves_under_the_root_and_a_reused_one_at_its_absolute_dir"),
    ("role_files trusts the INDEX", 'sha256_bytes((Path(edges) / v["file"]).read_bytes())', 'v.get("sha256")',
     "test_role_files_hash_the_files_the_index_names"),
]


def run_tests(nd: Path, test: str | None = None) -> tuple[int, str]:
    cmd = [sys.executable, "-B", "-W", "ignore", "-m", "unittest", "-q"] + (["-k", test] if test else [])
    r = subprocess.run(cmd + [TESTS], cwd=nd / "tests", capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    a = ap.parse_args(argv)
    todo = [m for m in MUTANTS if a.only is None or a.only in m[0]]
    if not todo:
        print(f"MUTATION CHECK :: FAIL (no mutation matches {a.only!r})")
        return 1
    with tempfile.TemporaryDirectory() as t:
        nd = Path(t) / "nd-unfolding"
        nd.mkdir()
        copy_tree(nd)
        rc, out = run_tests(nd)
        ran = [l for l in out.splitlines() if l.startswith("Ran ")]
        if rc != 0 or len(ran) != 1 or not ran[0].startswith(f"Ran {EXPECTED_TESTS} tests "):
            print(out[-3000:])
            print(f"MUTATION CHECK :: FAIL (baseline rc={rc}, {ran})")
            return 1
        bad = 0
        src = (ND / MOD).read_text()
        for name, old, new, test in todo:
            if src.count(old) != 1:
                print(f"STALE     {name}: the anchor occurs {src.count(old)} times in {MOD}")
                bad += 1
                continue
            (nd / MOD).write_text(src.replace(old, new))
            try:
                rc, out = run_tests(nd, test)
                if rc == 0:
                    print(f"SURVIVED  {name:48s} (expected {test})")
                    bad += 1
                elif "Ran 0 tests" in out:
                    print(f"NO SUCH   {name:48s} {test}")
                    bad += 1
                else:
                    print(f"KILLED    {name:48s} by {test}")
            finally:
                (nd / MOD).write_text(src)
    print(f"MUTATION CHECK :: {'PASS' if bad == 0 else 'FAIL'} ({len(todo)} mutations)")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
