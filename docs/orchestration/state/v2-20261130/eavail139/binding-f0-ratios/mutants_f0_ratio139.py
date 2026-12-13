#!/usr/bin/env python3
"""Mutants for the F0 ratio139 package: the builder, the DEF 139 guard and its translation, and the 139 entry.

    python3 -B mutants_f0_ratio139.py OUT.json      (on the VM only, in vm_campaign.sh's throwaway worktree)

Each mutant replaces one anchor (it must occur exactly once) in one file of this directory, runs test_f0_ratio139.py,
and restores the file. A mutant is KILLED only when its named test FAILs. An ERROR, a missing test, an anchor that
does not occur exactly once, or a mutant that does not compile is INVALID, never a kill. The baseline (every test ok)
runs first, and the tree must be clean (git status) before and after.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEST = "test_f0_ratio139.py"
G, B, E = "ratio_guard139.py", "f0_ratio139.py", "s5e_candidate139.py"
# (name, file, old, new, the test that must FAIL)
M = [
    ("G_DEF_UNKNOWN", G, "    if not isinstance(definition, str) or definition not in MASS_PI_PM:\n        raise ValueError(f\"unknown E_avail definition {definition!r}\")\n    if not isinstance(ratio, dict):",
     "    if False:\n        raise ValueError(f\"unknown E_avail definition {definition!r}\")\n    if not isinstance(ratio, dict):", "test_an_unknown_definition_is_refused"),
    ("G_MARK_OFF", G, "    if MARK in ratio:", "    if False:", "test_a_translation_fed_back_is_refused_under_every_definition"),
    ("G_135_V2_OFF", G, "        if schema in SCHEMA2 or KEY2 in ratio:", "        if False:", "test_135_refuses_a_def139_file"),
    ("G_135_DECL_OFF", G, "        if decl is not None and decl != want:", "        if False:", "test_135_refuses_a_def139_file"),
    ("G_139_SCHEMA_OFF", G, "    if schema not in SCHEMA2:", "    if False:", "test_139_refuses_a_v1_file"),
    ("G_139_KEY_OFF", G, "    if KEY2 not in ratio or \"shape_ratio\" in ratio:", "    if False:", "test_139_refuses_a_wrong_or_partial_file"),
    ("G_139_DECL_OFF", G, "    if decl != want:", "    if False:", "test_139_refuses_a_wrong_or_partial_file"),
    ("G_LABEL_OFF", G, "        if masses != [MASS_TEXT[definition]]:", "        if False:", "test_139_refuses_a_wrong_or_partial_file"),
    ("G_LABEL_SUPERSET", G, "        if masses != [MASS_TEXT[definition]]:", "        if MASS_TEXT[definition] not in masses:",
     "test_139_refuses_a_wrong_or_partial_file"),
    ("G_RECEIPT_OFF", G, "    if not isinstance(digest, str) or not re.fullmatch(r\"[0-9a-f]{64}\", digest):",
     "    if False:", "test_139_refuses_a_wrong_or_partial_file"),
    ("G_DIGEST_COERCED", G, "    if not isinstance(digest, str) or not re.fullmatch(r\"[0-9a-f]{64}\", digest):",
     "    if not re.fullmatch(r\"[0-9a-f]{64}\", str(digest)):", "test_139_refuses_a_wrong_or_partial_file"),
    ("G_DIGEST_LOOSE", G, "    if not isinstance(digest, str) or not re.fullmatch(r\"[0-9a-f]{64}\", digest):",
     "    if not isinstance(digest, str) or not re.fullmatch(r\".+\", digest):", "test_139_refuses_a_wrong_or_partial_file"),
    ("G_CLAUSE_COUNT_OFF", G, "    return found if len(found) == len(_CLAUSE.findall(label)) else []", "    return found",
     "test_139_refuses_a_wrong_or_partial_file"),
    ("G_135_SCHEMA1_OFF", G, "        if schema not in SCHEMA1:", "        if False:", "test_135_refuses_a_def139_file"),
    ("G_135_KEY2_OFF", G, "        if schema in SCHEMA2 or KEY2 in ratio:", "        if schema in SCHEMA2:", "test_135_refuses_a_def139_file"),
    ("G_INSTALL_ORDER_OFF", G, "    if not getattr(inner, \"_s5e_ratio_nd\", False):\n        raise ValueError(\"install",
     "    if False:\n        raise ValueError(\"install", "test_the_guard_refuses_to_install_before_the_dispatch"),
    ("G_LABEL_NO_BOUNDARY", G, "_CLAUSE = re.compile(r\"(?<![A-Za-z0-9_])pi\\+-\")\n_LABEL_MASS = re.compile(r\"(?<![A-Za-z0-9_])pi",
     "_CLAUSE = re.compile(r\"pi\\+-\")\n_LABEL_MASS = re.compile(r\"pi", "test_139_refuses_a_wrong_or_partial_file"),
    ("G_LABEL_COMMA_OPTIONAL", G, "\\+E-([0-9.]+),\")", "\\+E-([0-9.]+)(?=,|$)\")", "test_139_refuses_a_wrong_or_partial_file"),
    ("G_ND_FLAG_FALSE", G, "    guarded._s5e_ratio_nd = True", "    guarded._s5e_ratio_nd = False",
     "test_a_dispatch_reinstalled_after_the_guard_leaves_it_outermost"),
    ("G_135_COPIES", G, "        return ratio\n", "        return dict(ratio)\n", "test_legacy_v1_file_is_byte_identical_through_both"),
    ("G_VALUES_DROPPED", G, "    out[\"shape_ratio\"] = ratio[KEY2]", "    out[\"shape_ratio\"] = [1.0] * len(ratio[KEY2])",
     "test_the_guard_at_139_feeds_the_consumers_the_translated_values"),
    ("G_SCHEMA_KEPT", G, "    out[\"schema\"] = SCHEMA2[schema]", "    out[\"schema\"] = schema",
     "test_a_translation_fed_back_is_refused_under_every_definition"),
    ("G_MARK_UNSET", G, "    out[MARK] = {\"definition\": definition, \"schema\": schema}", "    pass",
     "test_a_translation_fed_back_is_refused_under_every_definition"),
    ("G_INSTALL_NOCHECK", G, "        if r is not None:\n            r = check_ratio_definition(r, definition)",
     "        if False:\n            r = check_ratio_definition(r, definition)", "test_the_139_entry_refuses_a_legacy_file_and_takes_a_def139_file"),
    ("G_INSTALL_REDEF", G, "        if have != definition:", "        if False:", "test_install_is_idempotent_and_refuses_a_second_definition"),
    ("B_V2_SCHEMA_OFF", B, "        out[\"schema\"] = out[\"schema\"][:-2] + \"/2\"", "        pass", "test_the_builder_writes_v2_at_139_and_v1_at_135"),
    ("B_V2_KEY_OFF", B, "        out[\"shape_ratio_def139\"] = out.pop(\"shape_ratio\")", "        pass", "test_the_builder_writes_v2_at_139_and_v1_at_135"),
    ("B_LABEL_MASS_OFF", B, "    if pred[\"mass_text\"] != ratio_guard139.MASS_TEXT[definition]:", "    if False:", "test_a_label_naming_the_other_mass_stops"),
    ("B_RECEIPT_MISSING_OFF", B, "        if got is None:", "        if False:", "test_a_receipt_that_does_not_list_the_input_under_its_name_stops"),
    ("B_RECEIPT_NAME_OFF", B, "        if got != want_rel:", "        if False:", "test_a_receipt_that_does_not_list_the_input_under_its_name_stops"),
    ("B_IN135_OFF", B, "    elif in135().get(want_rel) != pred[\"sha256\"]:", "    elif False:", "test_a_135_input_that_is_not_the_recorded_file_stops"),
    ("B_PAIRING_OFF", B, "    if (definition == \"139\") != (receipt_p is not None):", "    if False:", "test_def_135_takes_no_receipt"),
    ("B_NONPOS_OFF", B, "            if np.any(m <= 0):", "            if False:", "test_a_non_positive_eavail_bin_stops_and_writes_nothing"),
    ("B_KEEP_SWAPPED", B, "\"keep\": (2, 4)", "\"keep\": (4, 2)", "test_the_references_are_at_their_recorded_sha"),
    ("B_GATE_OFF", B, "        ok.append(rep[\"shape_ratio_max_abs_rel_dev\"] <= gates[\"shape_ratio\"])", "        ok.append(True)",
     "test_a_reproduction_passes_and_one_past_the_gate_fails_with_its_report"),
    ("B_COUNTS_OFF", B, "    if gates.get(\"counts_equal\"):", "    if False:", "test_w2_needs_equal_counts"),
    ("B_REFSHA_OFF", B, "    if ref_sha != spec[\"ref_sha256\"]:", "    if False:", "test_a_reference_not_at_its_committed_sha_stops"),
    ("B_W2_LOOSE", B, "\"W2\": {\"shape_ratio\": 1e-12, \"counts_equal\": True}", "\"W2\": {\"shape_ratio\": 1e-9, \"counts_equal\": True}",
     "test_the_declared_gates"),
    ("B_LINK_OUT", B, "    if a.out.exists() or a.out.is_symlink():", "    if a.out.exists():", "test_an_existing_or_linked_out_is_refused"),
    ("B_GRID_OFF", B, "        if not (np.allclose(num[\"edges\"][a], den[\"edges\"][a]) and np.allclose(num[\"edges\"][a], grid[a])):",
     "        if not np.allclose(num[\"edges\"][a], den[\"edges\"][a]):", "test_edges_that_differ_stop"),
    ("B_NUM_ZERO_UNCHECKED", B, "        for m, p in ((mn, num_p), (md, den_p)):", "        for m, p in ((md, den_p),):",
     "test_a_non_positive_eavail_bin_stops_and_writes_nothing"),
    ("B_DUP_NAME_OFF", B, "            if rel in out.values():", "            if False:", "test_a_receipt_naming_two_products_alike_stops"),
    ("B_MARGINAL_FINITE_OFF", B, "    if not (np.all(np.isfinite(m)) and np.all(np.isfinite(v)) and np.isfinite(m.sum())):", "    if False:",
     "test_a_non_finite_marginal_or_ratio_stops_and_writes_nothing"),
    ("B_RATIO_FINITE_OFF", B, "        if not (np.all(np.isfinite(fn / fd)) and np.all(fn / fd > 0)):", "        if False:",
     "test_a_non_finite_marginal_or_ratio_stops_and_writes_nothing"),
    ("B_ALLOW_NAN", B, "allow_nan=False", "allow_nan=True", "test_a_non_finite_comparison_stops"),
    ("B_SUMW2_NEG_OFF", B, "and np.all(np.isfinite(w2)) and np.all(w2 >= 0)):", "and np.all(np.isfinite(w2))):", "test_a_bad_sumw2_stops"),
    ("B_SUMW2_NAN_OFF", B, "and np.all(np.isfinite(w2)) and np.all(w2 >= 0)):", "and np.all(w2 >= 0)):", "test_a_bad_sumw2_stops"),
    ("B_PRED_FROM_PATH", B, "        z = np.load(io.BytesIO(data), allow_pickle=False)\n        shape", "        z = np.load(path, allow_pickle=False)\n        shape",
     "test_inputs_are_parsed_from_the_bytes_that_are_hashed"),
    ("B_RELERR_DEN_DROPPED", B, "np.hypot(np.sqrt(vn) / mn, np.sqrt(vd) / md)", "np.sqrt(vn) / mn", "test_the_statistical_relative_error_from_sumw2"),
    ("B_RELERR_SQUARES", B, "np.hypot(np.sqrt(vn) / mn, np.sqrt(vd) / md)", "np.sqrt(vn / mn ** 2 + vd / md ** 2)",
     "test_rel_err_survives_extreme_magnitudes_and_clipping"),
    ("B_RELERR_CLIPPED_KEPT", B, "        err = rel_err(mn, vn, md, vd, raw_ok & unclipped)", "        err = rel_err(mn, vn, md, vd, raw_ok)",
     "test_rel_err_survives_extreme_magnitudes_and_clipping"),
    ("B_CHI2_EMPTY_ZERO", B, " if use.any() else None", " if True else None", "test_the_chi2_is_none_without_errors"),
    ("B_CHI2_FINITE_OFF", B, "chi2 if chi2 is not None and math.isfinite(chi2) else None", "chi2", "test_the_chi2_is_none_when_it_overflows"),
    ("B_GRID_CHANGED_OFF", B, "    if before != after:", "    if False:", "test_a_grid_that_changes_while_it_is_read_stops"),
    ("B_RECEIPT_ROOTS_OFF", B, "        if len(roots) != 1:", "        if False:", "test_a_receipt_with_products_outside_one_new_root_stops"),
    ("B_RECEIPT_DIR_OFF", B, "            if p.parent.name not in (\"gen5d\", \"gen5d_fluxfix\"):", "            if False:",
     "test_a_receipt_with_products_outside_one_new_root_stops"),
    ("B_RECEIPT_TWICE", B, "    data, digest = read_bytes(path)\n    try:\n        rec = json.loads(data.decode())",
     "    data, digest = read_bytes(path)\n    try:\n        rec = json.loads(path.read_text())", "test_inputs_are_parsed_from_the_bytes_that_are_hashed"),
    ("B_CDIFF_AXES_OFF", B, "    if t139[\"schema\"] == \"s5e-shape-ratio/1\" and list(t139[\"axes\"]) != list(t135[\"axes\"]):", "    if False:",
     "test_swapped_or_unlike_builds_stop"),
    ("B_CDIFF_OPERANDS_OFF", B, "    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b)) and np.all(a > 0) and np.all(b > 0)):", "    if False:",
     "test_swapped_or_unlike_builds_stop"),
    ("B_CDIFF_SCHEMA_ONLY", B, "        t139 = ratio_guard139.check_ratio_definition(r139, \"139\")",
     "        t139 = {**r139, \"schema\": r139[\"schema\"][:-2] + \"/1\", \"shape_ratio\": r139.get(\"shape_ratio_def139\")}",
     "test_swapped_or_unlike_builds_stop"),
    ("B_CDIFF_MALFORMED", B, "            except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:", "            except OSError as e:",
     "test_malformed_cdiff_inputs_stop"),
    ("B_CTL_NOT_A_REBUILD", B, "    built = build(row, \"135\", num_p, den_p, grid_p, None)\n",
     "    built = json.loads(ref_p.read_text())\n    built[\"shape_ratio_rel_err_stat\"] = [None] * len(built[\"shape_ratio\"])\n",
     "test_a_reproduction_passes_and_one_past_the_gate_fails_with_its_report"),
    ("B_CHI2_ABS", B, "(r[use] - r0[use]) / (r[use] * e[use])", "(r[use] - r0[use]) / e[use]", "test_w3_reports_the_sumw2_chi2"),
    ("B_CDIFF_139_UNCHECKED", B, "        t139 = ratio_guard139.check_ratio_definition(r139, \"139\")", "        t139 = r139",
     "test_swapped_or_unlike_builds_stop"),
    ("B_CDIFF_DECL_OFF", B, "    if (r135.get(\"eavail_definition\") or {}).get(\"name\") != \"135\":", "    if False:", "test_swapped_or_unlike_builds_stop"),
    ("B_CDIFF_EDGES_OFF", B, "        raise Stop(\"the two builds' edges differ\")", "        pass", "test_swapped_or_unlike_builds_stop"),
    ("B_CDIFF_INVERTED", B, "    q = a / b", "    q = b / a", "test_the_per_cell_ratio"),
    ("E_GUARD_DROPPED", E, "    ratio_guard139.install(s5n_pseudo, \"139\")", "    pass", "test_the_139_entry_refuses_a_legacy_file_and_takes_a_def139_file"),
    ("E_GUARD_135", E, "    ratio_guard139.install(s5n_pseudo, \"139\")", "    ratio_guard139.install(s5n_pseudo, \"135\")",
     "test_the_139_entry_refuses_a_legacy_file_and_takes_a_def139_file"),
]
DRIVER = """
import json, sys, unittest
sys.path.insert(0, ".")
suite = unittest.defaultTestLoader.loadTestsFromName("test_f0_ratio139")
names = []
def walk(s):
    for t in s:
        walk(t) if isinstance(t, unittest.TestSuite) else names.append(t._testMethodName)
walk(suite)
res = unittest.TestResult()
suite.run(res)
out = {n: [] for n in names}
for kind, rows in (("FAIL", res.failures), ("ERROR", res.errors)):
    for t, _ in rows:                      # a failing subTest is reported here as a _SubTest of its test
        t = getattr(t, "test_case", t)
        out.setdefault(getattr(t, "_testMethodName", str(t)), []).append(kind)
for n in out:
    out[n] = out[n] or ["ok"]
print("RESULTS " + json.dumps(out))
"""


def run_tests():
    """{test name: ["ok"] or the FAIL/ERROR verdicts of it and its subTests}, read from unittest's own result."""
    p = subprocess.run([sys.executable, "-I", "-B", "-c", DRIVER], cwd=HERE, capture_output=True, text=True)
    line = [x for x in p.stdout.splitlines() if x.startswith("RESULTS ")]
    res = json.loads(line[-1][8:]) if line else {}
    rc = 0 if res and all(v == ["ok"] for v in res.values()) else 1
    return rc, res


def clean():
    return subprocess.run(["git", "status", "--porcelain", "--", "."], cwd=HERE, capture_output=True, text=True).stdout == ""


def main(out: str) -> int:
    rec = {"schema": "f0-ratio139-mutation/1",
           "head": subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True).stdout.strip(),
           "harness_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "files": {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in (G, B, E, TEST)}, "mutants": []}
    if not clean():
        print("STOP: the tree is not clean before the run")
        return 2
    rc, base = run_tests()
    bad = {k: v for k, v in base.items() if v != ["ok"]}
    rec["baseline"] = {"rc": rc, "tests": len(base), "not_ok": bad}
    print(f"baseline: rc={rc} tests={len(base)} not_ok={bad}", flush=True)
    if rc != 0 or bad or not base:
        Path(out).write_text(json.dumps(rec, indent=1) + "\n")
        return 2
    killed = 0
    for name, f, old, new, target in M:
        src = HERE / f
        text = src.read_text()
        n = text.count(old)
        if n != 1:
            v, why = "INVALID", f"anchor occurs {n} times"
        elif target not in base:
            v, why = "INVALID", f"no test named {target}"
        else:
            mt = text.replace(old, new, 1)
            try:
                compile(mt, f, "exec")
            except SyntaxError as e:
                v, why = "INVALID", f"does not compile: {e}"
            else:
                try:
                    src.write_text(mt)
                    _, res = run_tests()
                finally:
                    src.write_text(text)
                got = res.get(target, ["missing"])
                errors = sorted(k for k, x in res.items() if "ERROR" in x)
                fails = sorted(k for k, x in res.items() if "FAIL" in x)
                if "FAIL" in got:
                    v, why = "killed", f"{target} FAIL" + (f" (+{len(fails) - 1} more)" if len(fails) > 1 else "")
                elif not fails and not errors:
                    v, why = "SURVIVED", "every test passed"
                else:
                    v, why = "INVALID", f"{target} is {got}; FAIL {fails[:3]}, ERROR {errors[:3]}"
        killed += v == "killed"
        rec["mutants"].append({"name": name, "file": f, "test": target, "verdict": v, "why": why})
        print(f"{name}: {v} ({why})", flush=True)
    rec["killed"], rec["total"], rec["clean_after"] = killed, len(M), clean()
    Path(out).write_text(json.dumps(rec, indent=1) + "\n")
    print(f"mutants: {killed}/{len(M)} killed; clean after: {rec['clean_after']}")
    return 0 if killed == len(M) and rec["clean_after"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else 2)
