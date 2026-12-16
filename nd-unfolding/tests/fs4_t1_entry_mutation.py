#!/usr/bin/env python3
"""Mutation check of the T1 entry (fs4_t1_entry.py) and the member grouping it relies on: each mutant plants one
defect in a copy, and the named test of tests/test_fs4_t1_entry.py must fail on it (STEP4-T1-INTERFACE-SPEC.md §7's
mutants, and the T1 GO's for erratum E1 and the pair widening). The copy is fs4_t1_prep_probe_mutation's tree; the
baseline must pass first.

    fs4_t1_entry_mutation.py [--only SUBSTRING]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fs4_t1_prep_probe_mutation import ND, copy_tree  # noqa: E402

ENTRY, MEMBERS, TESTS = "fs4_t1_entry.py", "fs4_t1_members.py", "test_fs4_t1_entry"
EXPECTED_TESTS = 28
EVERY = "test_every_prep_and_row_ran"
CHAINS = "test_each_chain_trains_every_role_on_its_members_forced_bounds"

MUTANTS = [  # (name, file, old, new, the test that must fail)
    # §7 test 1: edges act on every chain
    ("the closure chain's capture is skipped", ENTRY,
     "                        x.enter_context(rebound(P.s5p_numerics, unfold_one=self.capture(st, self.unfold_one0)))",
     "                        pass", CHAINS),
    ("the C3 chain's capture is skipped", ENTRY,
     "                        x.enter_context(rebound(P.s5n_pseudo, unfold_negweight=self.capture(",
     "                        (lambda *a: None)(P.s5n_pseudo, dict(unfold_negweight=self.capture(", CHAINS),
    ("prep builds every set, not E1 alone", ENTRY, "index = build(matrices, out_dir, {T1_SET: E.SETS[T1_SET]})",
     "index = build(matrices, out_dir, sets)", "test_a_built_index_carries_its_member_and_e_sigs_has_no_ref"),
    ("the product keeps T0's schema", ENTRY, '"schema": SCHEMA, "t0_schema"', '"schema": block["schema"], "t0_schema"',
     "test_the_product_block_is_t0s_plus_the_t1_keys"),
    # §7 test 2: the member rule
    ("the digest is taken over the jittered rows", ENTRY, '            if self.t1["rm_calls"] == 1:',
     "            if True:", "test_a_jittered_row_reuses_its_bases_set_and_no_row_builds"),
    ("a row's base is not checked against its member", ENTRY,
     '                if self.mode == "run" and self.t1["base_digest"] != self.member:',
     "                if False:", "test_a_row_whose_base_is_another_member_refuses"),
    ("each key keeps its own set", MEMBERS, "        if m is None:\n", "        if True:\n",
     "test_two_keys_with_one_digest_share_one_set_and_unequal_digests_get_two"),
    ("a set without its member is used", ENTRY, '    if entry["reused_from"] is None and index.get("member") != member:',
     "    if False:", "test_a_members_file_pointing_a_member_at_another_members_set_refuses"),
    ("step (iii)'s set is reused unchecked", ENTRY, "                    if not bad:\n", "                    if True:\n",
     "test_a_step_iii_set_at_another_sha_or_input_is_rebuilt_here"),
    ("reuse is allowed off the S chain", ENTRY, '    if a.reuse_step3 and r["chain"] != "s5p_numerics":',
     "    if False:", "test_prep_refuses_an_existing_key_and_reuse_off_the_s_chain"),
    ("prep overwrites an existing key", ENTRY, "        if p.exists() or p.is_symlink():\n            raise Refusal(f\"{p} exists\")",
     "        if False:\n            raise Refusal(f\"{p} exists\")", "test_prep_refuses_an_existing_key_and_reuse_off_the_s_chain"),
    # §7 test 4: (T1, B0)
    ("W1 is not composed (R everywhere)", ENTRY, "    with layer.installed():\n        rc = T0.run(t0_argv, repo)",
     "    with layer.installed():\n        rc = T0.run([\"--install\", \"R\"] + t0_argv[2:], repo)",
     "test_b0s_refinement_parameters_and_the_fixed_edges_on_every_fit"),
    # erratum E1
    ("the E_sig exception is widened to any row", ENTRY,
     '    if not r["esig"]:\n        out.append("the row is not E_sig")', "", "test_a_row_that_is_not_e_sig_missing_ref_fails"),
    ("a set without ref is taken on any row", ENTRY, "    elif roles != set(M.ROLES):",
     "    elif roles not in (set(M.ROLES), set(M.LOOP_ROLES)):", "test_a_row_that_is_not_e_sig_missing_ref_fails"),
    ("a superset check in place of the exact list", ENTRY, '    if missing != ["ref"]:', '    if "ref" not in missing:',
     "test_an_e_sig_row_missing_another_role_fails"),
    ("the signal-only witness is dropped", ENTRY, "    out += T0.signal_only_problems(1, meta)\n", "",
     "test_a_failed_signal_only_witness_is_refused"),
    ("T0's signal_only flag is not read", ENTRY, '    if fs4.get("signal_only") is not True:', "    if False:",
     "test_a_failed_signal_only_witness_is_refused"),
    ("E_sig keeps four roles", ENTRY, '        if self.r["esig"]:\n            names.append((E, "ROLES", M.LOOP_ROLES))', "", EVERY),
    ("E_sig's roles are the loop roles only at prep (the z witness sees four)", ENTRY,
     '        if self.r["esig"]:\n            names.append((E, "ROLES", M.LOOP_ROLES))',
     '        if self.r["esig"] and self.mode == "prep":\n            names.append((E, "ROLES", M.LOOP_ROLES))',
     "test_the_z_witness_sees_the_three_loop_roles_on_e_sig"),
    # the pair widening
    ("the pairs are widened to any", ENTRY,
     "        if len(pairs) != 1 or pairs[0] not in set(P.s5p_numerics.parse_pairs(\",\".join(S_PAIRS))):",
     "        if False:", "test_e1_takes_the_base_and_jitters_1_to_51_one_per_invocation"),
    ("the bound rules are skipped on a widened pair", ENTRY,
     '        why = cn0(argparse.Namespace(**{**vars(ns), "pairs": "-:-"}), s)', "        why = None",
     "test_every_other_rule_is_the_bound_checks_on_a_base_copy"),
    # refusals
    ("a closure or C3 row may hold several experiments", ENTRY,
     '                if seeds is None or len(set(seeds.split(":"))) != 1:', "                if seeds is None:",
     "test_a_closure_or_c3_row_of_more_than_one_experiment_refuses"),
    ("O3 is not checked", ENTRY, "        o3 = S.o3_check(lightgbm_version)", "        o3 = {}",
     "test_another_lightgbm_refuses"),
    ("the write's member check (defensive)", ENTRY, '            if self.t1["base_digest"] != self.member:\n',
     "            if False:\n", None),
]
EXEMPT = {  # mutant name: why no test kills it
    "the write's member check (defensive)": "reached only if no role_matrices call preceded the write; every chain's "
                                            "capture makes one, and a mismatch refuses at that call (killed above)",
}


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
        for name, f, old, new, test in todo:
            src = (ND / f).read_text()
            if src.count(old) != 1:
                print(f"STALE     {name}: the anchor occurs {src.count(old)} times in {f}")
                bad += 1
                continue
            (nd / f).write_text(src.replace(old, new))
            try:
                if test is None:
                    if name in EXEMPT:
                        print(f"EXEMPT    {name:48s} {EXEMPT[name]}")
                    else:
                        print(f"NO TEST   {name}")
                        bad += 1
                    continue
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
                (nd / f).write_text(src)
    print(f"MUTATION CHECK :: {'PASS' if bad == 0 else 'FAIL'} ({len(todo)} mutations)")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
