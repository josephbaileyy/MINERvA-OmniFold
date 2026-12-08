"""Hand mutants of the ENSEMBLE (B) wrappers (nd-unfolding/ensemble/ens_*.py, overlay_check.py). Each mutant is one
exact substitution in a temp copy of nd-unfolding/ensemble/ plus the seven wrapper test files; the copy's tests run
(LR_REPO points test_ens_ll5d_lat's grader extraction at this checkout). The unmutated copy runs first (BASELINE) and
must pass. M-numbers are list positions, unchanged from the drafts (the declared survivors keep their numbers).
Run from anywhere: python3 -B mutants_wrappers.py > mutants-wrappers-out.txt"""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
REPO = Path(subprocess.run(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, check=True).stdout.strip())
SRC = REPO / "nd-unfolding"
PY = sys.executable
M = [
 ("ensemble/ens_capture.py", "    return a.shape == b.shape and a.tobytes() == b.tobytes()", "    return True"),
 ("ensemble/ens_capture.py", "    ok = bool(ours.size == n and np.array_equal(ours.astype(np.float64), hd))", "    ok = True"),
 ("ensemble/ens_capture.py", "        if self.n_unfolds_since_write != 1:", "        if False:"),
 ("ensemble/ens_capture.py", "        if dest.exists():\n            tmp.unlink()", "        if False:\n            tmp.unlink()"),
 ("ensemble/ens_capture.py", "    if out.exists() and (not out.is_dir() or any(out.iterdir())):", "    if False:"),
 ('ensemble/ens_capture.py', '            row["pass"] = bool(row["link_matches"] and row["definition_matches"] and row["no_raw_sha"]\n                               and row["xtrue_matches"] and not row["stop"])', '            row["pass"] = bool(row["definition_matches"] and row["no_raw_sha"]\n                               and row["xtrue_matches"] and not row["stop"])'),
 ('ensemble/ens_capture.py', '            row["pass"] = bool(row["link_matches"] and row["definition_matches"] and row["no_raw_sha"]\n                               and row["xtrue_matches"] and not row["stop"])', '            row["pass"] = bool(row["link_matches"] and row["definition_matches"] and row["no_raw_sha"]\n                                and not row["stop"])'),
 ("ensemble/ens_ll5d_b.py", "    if strip_values(argv) != strip_values(reference_argv):", "    if False:"),
 ("ensemble/ens_ll5d_b.py", "    if (ref.truth, ref.role, ref.item_list) != (a.truth, \"stat\", [\"1\"]):", "    if False:"),
 ("ensemble/ens_ll5d_b.py", "    finally:\n        ll5d_b_mod.STAT_REPLICAS = before", "    except Exception:\n        raise"),
 ("ensemble/ens_ll5d_b.py", "    if a.truth not in A2_TRUTHS:", "    if False:"),
 ("ensemble/ens_ll5d_b.py", "    if any(b not in A2_IDS for b in ids):", "    if False:"),
 ("ensemble/ens_ll5d_b.py", "XTRUE_ROLES = (\"central\", \"seed\", \"block\", \"toy\", \"clipmean\")", "XTRUE_ROLES = (\"central\", \"seed\", \"block\", \"toy\", \"clipmean\", \"stat\")"),
 ("ensemble/ens_ll5d_b.py", "                and m.get(\"jitter_seed\") == jitter_offset + b and", "                and"),
 ("ensemble/ens_ll5d_b.py", "    ok = (refused is None and rc is not None and (rc & ~atime_rc) == 0", "    ok = (rc is not None and (rc & ~atime_rc) == 0"),
 ("ensemble/ens_s5n_pseudo.py", "    if a.bkg_mode != \"negweight-refined\":", "    if False:"),
 ("ensemble/ens_s5n_pseudo.py", "        if any(x == f or x.startswith(f + \"=\") for x in argv):", "        if any(x == f for x in argv):"),
 ("ensemble/ens_s5n_pseudo.py", "    if cap.side_path(out).exists() or cap.stop_path(out).exists():", "    if False:"),

 ("ensemble/ens_capture.py", "        if box.get(\"calls\", 1) != 1:", "        if False:"),
 ("ensemble/ens_capture.py", "    return inputs[\"MCgen\"], np.asarray(inputs[\"pass_truth\"], bool), inputs[\"w_truth\"], r, 1.0, result[1]", "    return inputs[\"MCgen\"], np.asarray(inputs[\"pass_truth\"], bool), inputs[\"w_truth\"], r, 2.0, result[1]"),
 ("ensemble/ens_capture.py", "            tw = factor * np.asarray(twt)[sel] * np.asarray(r)[sel]", "            tw = np.asarray(twt)[sel] * np.asarray(r)[sel]"),
 ("ensemble/ens_capture.py", "        if \"input_npz_sha256\" in pmeta:", "        if False:"),
 ("ensemble/ens_capture.py", "            tw = factor * np.asarray(twt)[sel] * np.asarray(r)[sel]", "            tw = factor * np.asarray(twt)[sel]"),
 ("ensemble/ens_capture.py", "        w = push * np.asarray(w_truth)[m]", "        w = np.asarray(w_truth)[m]"),
 ("ensemble/ens_s5p_nullexp.py", "    cap.require_new_out(out)", "    pass"),
 ("ensemble/ens_s5p_nullexp.py", "                  complete=cap.complete(out, a.names, {n: True for n in a.names}, definition))", "                  complete=cap.complete(out, a.names, {n: False for n in a.names}, definition))"),
 ("ensemble/ens_pvl_unfold.py", "    if out.exists() or cap.side_path(out).exists() or cap.stop_path(out).exists():", "    if False:"),
 ("ensemble/ens_pvl_unfold.py", "                  complete=cap.complete(out.parent, [out.name], {out.name: a.closure}, definition))", "                  complete=cap.complete(out.parent, [out.name], {out.name: True}, definition))"),
 ("ensemble/ens_pvl_unfold.py", "    except SystemExit as exc:", "    except ZeroDivisionError as exc:"),
 ("ensemble/ens_pvl_unfold.py", "                         truth_target=(mods[\"pvl_lib\"], \"closure_inputs\", cap.rows_closure_inputs),", "                         "),
 ("ensemble/ens_capture.py", "        ok = bool(r_hs and r_sha == s_sha and r_hp and s_hp)", "        ok = bool(r_hs and r_hp and s_hp)"),
 ("ensemble/ens_capture.py", "        if not (s_hs and s_sha):", "        if False:"),
 ("ensemble/ens_capture.py", "            if r_par is None and s_par is None:", "            if r_par is None or s_par is None:"),
 ("ensemble/ens_capture.py", "    out[\"pass\"] = bool(out[\"pass\"] and all(v[\"pass\"] for v in paths.values()) and", "    out[\"pass\"] = bool(out[\"pass\"] and"),
 ("ensemble/ens_s5p_nullexp.py", "PATH_FIELDS = ((\"hypothesis.path\", \"hypothesis.sha256\"), (\"alternative.path\", \"alternative.sha256\"))", "PATH_FIELDS = ()"),
 ("ensemble/ens_pvl_unfold.py", "PATH_FIELDS = ((\"ratio_file\", \"ratio_sha256\"),)", "PATH_FIELDS = ()"),
 ("ensemble/ens_s5n_pseudo.py", "    if len(argv) < 3 or argv[0] != \"--candidate\" or argv[2] != \"--\":", "    if False:"),
 ("ensemble/ens_s5n_pseudo.py", "            rc = mods[\"s5e_candidate\"].main(argv)", "            rc = mods[\"s5n_pseudo\"].main(argv[3:])"),
 ("ensemble/overlay_check.py", "    it[\"head_is_pin\"] = {\"pass\": bool(re.fullmatch(r\"[0-9a-f]{40}\", pin)) and head == pin, \"head\": head}", "    it[\"head_is_pin\"] = {\"pass\": head.startswith(pin), \"head\": head}"),
 ("ensemble/overlay_check.py", "    it[\"no_tracked_change\"] = {\"pass\": wt == 0 and ix == 0, \"worktree_rc\": wt, \"index_rc\": ix}", "    it[\"no_tracked_change\"] = {\"pass\": wt == 0, \"worktree_rc\": wt, \"index_rc\": ix}"),
 ("ensemble/overlay_check.py", "    it[\"overlay_adds_only\"] = {\"pass\": not outside and not tracked_overlay and any(p.startswith(overlay) for p in untracked),", "    it[\"overlay_adds_only\"] = {\"pass\": not outside,"),
 ("ensemble/overlay_check.py", "        files[rel] = {\"pass\": disk is not None and disk == pinned and (want is None or want == disk),", "        files[rel] = {\"pass\": disk is not None and disk == pinned,"),
 ("ensemble/overlay_check.py", "            hk[h] = {\"pass\": rel in files and files[rel][\"pass\"], \"file\": rel}", "            hk[h] = {\"pass\": True, \"file\": rel}"),
 ("ensemble/ens_capture.py", "            if have != want:", "            if False:"),
 ("ensemble/ens_capture.py", "            if len(hits) != 1:", "            if not hits:"),
 ("ensemble/ens_capture.py", "        row_ok = bool(files) and not bad", "        row_ok = not bad"),
 ("ensemble/ens_capture.py", "    rows, ok = [], bool(references)", "    rows, ok = [], True"),
 ("ensemble/ens_capture.py", "        files = {k: v for k, v in record.items() if isinstance(v, str) and _HEX64.fullmatch(v)}", "        files = {k: v for k, v in record.items() if isinstance(v, str) and _HEX64.fullmatch(v) and \":\" not in k}"),
 ("ensemble/ens_capture.py", "        raise ec.Refused(\"code guard: \" + json.dumps([r for r in g[\"rows\"] if not r[\"pass\"]])[:2000])", "        pass"),
 ("ensemble/ens_s5p_nullexp.py", "    guard = cap.guard_or_refuse(code_refs, producer_repo)", "    guard = None"),
 ('ensemble/ens_capture.py', '            row["pass"] = bool(row["link_matches"] and row["definition_matches"] and row["no_raw_sha"]\n                               and row["xtrue_matches"] and not row["stop"])', '            row["pass"] = bool(row["link_matches"] and row["no_raw_sha"]\n                               and row["xtrue_matches"] and not row["stop"])'),
 ('ensemble/ens_capture.py', '            row["pass"] = bool(row["link_matches"] and row["definition_matches"] and row["no_raw_sha"]\n                               and row["xtrue_matches"] and not row["stop"])', '            row["pass"] = bool(row["link_matches"] and row["definition_matches"]\n                               and row["xtrue_matches"] and not row["stop"])'),
 ('ensemble/ens_capture.py', '        if definition not in ec.DEFINITIONS:', '        if False:'),
 ('ensemble/ens_capture.py', '        if "definition" in pmeta and pmeta["definition"] != self.definition:', '        if False:'),
 ('ensemble/ens_capture.py', '        ec.check_product_link(json.loads(str(side_back["meta"])), prod_back)', '        pass'),
 ('ensemble/ens_capture.py', '        if prod_sha_again != product_sha:', '        if False:'),
 ('ensemble/ens_capture.py', '    for need in ("--definition", "--producer-repo"):', '    for need in ():'),
 ('ensemble/ens_capture.py', '        elif head[0] in opts:', '        elif False:'),
 ('ensemble/ens_capture.py', '    if opts["--definition"] not in ec.DEFINITIONS:', '    if False:'),
 ('ensemble/ens_capture.py', '    if deploy_root is None:', '    if False:'),
 ('ensemble/ens_capture.py', '        sys.path[:] = [q for q in sys.path if not q or Path(q).resolve() != own]', '        pass'),
 ('ensemble/ens_capture.py', '    if missing:\n        raise ec.Refused(f"producer checkout', '    if False:\n        raise ec.Refused(f"producer checkout'),
 ('ensemble/ens_capture.py', '        if where not in allowed:', '        if False:'),
 ('ensemble/ens_capture.py', '    if not rec["pass"]:\n        raise ec.Refused(f"modules not loaded', '    if False:\n        raise ec.Refused(f"modules not loaded'),
 ('ensemble/ens_s5p_nullexp.py', '          and record.get("module_origins_after", {"pass": True})["pass"])', '          )'),
 ('ensemble/ens_ll5d_lat.py', '        x0 = x0 * s[0][parent][lift]', '        x0 = x0 * s[1][parent][lift]'),
 ('ensemble/ens_ll5d_lat.py', '        parent = ec.union_to_fine_pt(ue, fine_edges)', '        parent = np.minimum(np.arange(len(ue[0]) - 1), n_pt - 1)'),
 ('ensemble/ens_ll5d_lat.py', '        if scale is None:\n            raise', '        if False:\n            raise'),
 ('ensemble/ens_ll5d_lat.py', '    elif scale is not None:', '    elif False:'),
 ('ensemble/ens_ll5d_lat.py', '        if s.shape != (2, n_pt):', '        if False:'),
 ('ensemble/ens_ll5d_lat.py', 'reshape(tuple(len(e) - 1 for e in ue)) * ec.volume(ue))', 'reshape(tuple(len(e) - 1 for e in ue)))'),
 ('ensemble/ens_ll5d_lat.py', '        ok = rel <= LAT_RTOL', '        ok = rel <= 1e-8'),
 ('ensemble/ens_ll5d_lat.py', '        rel, ok = (0.0 if miss == 0.0 else float("inf")), miss == 0.0', '        rel, ok = 0.0, True'),
 ('ensemble/ens_ll5d_lat.py', '    if meta.get("fine_edges_sha256") != ec.edges_sha256(fe):', '    if False:'),
 ('ensemble/ens_ll5d_lat.py', '    if meta.get("union_edges_sha256") != ec.edges_sha256(ue):', '    if False:'),
 ('ensemble/ens_ll5d_lat.py', '        if not np.array_equal(np.asarray(side[f"union_edges_{k}"], float), e):', '        if False:'),
 ('ensemble/ens_ll5d_lat.py', '    if x.shape != shape:', '    if False:'),
 ('ensemble/ens_ll5d_lat.py', '    return x1 - x0', '    return x0 - x1'),
 ('ensemble/ens_capture.py', '        one_sided = [f for f in ec.PER_RUN if _has_dotted(r_meta, f) != _has_dotted(s_meta, f)]', '        one_sided = []'),
 ('ensemble/ens_capture.py', '    return _has_dotted(meta[head], rest) if rest else True', '    return True'),
 ('ensemble/ens_capture.py', 'got["saved"] == old and got["remade"] == new and relocation_verdict == "PASS"', 'got["remade"] == new and relocation_verdict == "PASS"'),
 ('ensemble/ens_capture.py', 'got["saved"] == old and got["remade"] == new and relocation_verdict == "PASS"', 'got["saved"] == old and relocation_verdict == "PASS"'),
 ('ensemble/ens_capture.py', 'got["saved"] == old and got["remade"] == new and relocation_verdict == "PASS"', 'got["saved"] == old and got["remade"] == new'),
 ('ensemble/ens_capture.py', '        if not (_hex64(old) and _hex64(new) and old != new):', '        if False:'),
 ('ensemble/ens_ll5d_b.py', 'per_run_symmetric=True,', 'per_run_symmetric=False,'),
 ('ensemble/ens_capture.py', ' and all(v["pass"] for v in a3.values()))', ')'),
 ('ensemble/ens_capture.py', '        s_meta.pop("pins_sha256", None)\n        r_meta.pop("pins_sha256", None)', '        pass'),
 ('ensemble/ens_capture.py', 'all(c in "0123456789abcdef" for c in x)', 'all(c in "0123456789abcdefABCDEF" for c in x)'),
 # M89-M95: each attempt's node in its run record and STOP file (C-REPEAT, V2-F2D section 3.4; 2026-12-08)
 ('ensemble/ens_ll5d_b.py', '**cap.attempt_node(), ', ''),
 ('ensemble/ens_s5n_pseudo.py', '**cap.attempt_node(), ', ''),
 ('ensemble/ens_s5p_nullexp.py', '**cap.attempt_node(), ', ''),
 ('ensemble/ens_pvl_unfold.py', '**cap.attempt_node(), ', ''),
 ('ensemble/ens_capture.py', 'code_digests(self.extra_code), **attempt_node()}', 'code_digests(self.extra_code)}'),
 ('ensemble/ens_capture.py', 'os.environ.get("SLURMD_NODENAME")', 'os.environ.get("SLURM_JOB_ID")'),
 ('ensemble/ens_capture.py', '"hostname": socket.gethostname()}', '"hostname": None}'),
]
TESTS = ["tests/test_ens_capture.py", "tests/test_ens_ll5d_b.py", "tests/test_ens_s5n_pseudo.py",
         "tests/test_ens_s5p_nullexp_pvl.py", "tests/test_overlay_check.py", "tests/test_code_guard.py",
         "tests/test_ens_ll5d_lat.py"]
DECLARED = {   # equivalent survivors, each with the reason no test can kill it
    15: "`refused is None` is redundant with `rc`: a refusal always leaves rc None",
    20: "the truth's constant factor (2 vs 1) cancels in phi_f (C-UNION (a) scale invariance)",
    21: "the truth's constant factor (2 vs 1) cancels in phi_f (C-UNION (a) scale invariance)",
    33: "and->or on the null parent: the differing `alternative` stays in the strict meta comparison and fails it",
    68: "MINOS `scale is None` refusal dropped: np.asarray(None) has shape (), so the shape check refuses the same call",
}


def run_all(root):
    env = dict(os.environ, LR_REPO=str(REPO))
    return all(subprocess.run([PY, "-B", str(root / t)], capture_output=True, cwd=root, env=env, timeout=1800)
               .returncode == 0 for t in TESTS)


def main():
    with tempfile.TemporaryDirectory(prefix="enswrapmut-") as td:
        base = Path(td) / "nd"
        shutil.copytree(SRC / "ensemble", base / "ensemble", ignore=shutil.ignore_patterns("__pycache__"))
        (base / "tests").mkdir()
        for t in TESTS:
            shutil.copy(SRC / t, base / t)
        ok = run_all(base)
        print("BASELINE", "PASS" if ok else "FAIL", flush=True)
        if not ok:
            print("STOP: the unmutated copy does not pass")
            return 2
        killed = declared = undeclared = 0
        for i, (f, a, b) in enumerate(M, 1):
            root = Path(td) / f"m{i}"
            shutil.copytree(base, root)
            p = root / f
            s = p.read_text()
            if s.count(a) != 1:
                print(f"M{i:02d} NOT-APPLIED ({s.count(a)} matches)  {f}")
                undeclared += 1
                continue
            p.write_text(s.replace(a, b))
            alive = run_all(root)
            shutil.rmtree(root)
            if not alive:
                killed += 1
                verdict = "killed"
            elif i in DECLARED:
                declared += 1
                verdict = "SURVIVED (declared: %s)" % DECLARED[i]
            else:
                undeclared += 1
                verdict = "SURVIVED (UNDECLARED)"
            print(f"M{i:02d} {verdict}  {f}: {a.strip()[:70]}", flush=True)
        print(f"mutants={len(M)} killed={killed} declared_survivors={declared} undeclared_or_not_applied={undeclared}")
        return 0 if undeclared == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
