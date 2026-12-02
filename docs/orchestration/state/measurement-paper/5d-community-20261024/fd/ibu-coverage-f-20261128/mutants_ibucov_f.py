"""Mutation runner for IBUCOV-F: each mutant edits one exact text of one source in a temp-dir copy (never the files in
place) and must make test_ibucov_f.py fail (run with -f, fastest classes first).
Exit 0 iff the baseline passes and every mutant is killed; 9 if the baseline fails; 8 if a mutant's text does not occur
exactly once; 7 if the test file's TestCase classes are not exactly CLASSES (a class the runner does not name would be
skipped silently); 1 if any mutant survives or a source changed.

run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python3 -I -B mutants_ibucov_f.py
"""
import ast
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["ibucov_f_core.py", "ibucov_f_readout.py", "ibucov_f_unit.py", "ibucov_f_jobs.py", "test_ibucov_f.py"]
C, R, U, J = "ibucov_f_core.py", "ibucov_f_readout.py", "ibucov_f_unit.py", "ibucov_f_jobs.py"
MUTANTS = [
    # --- core
    ("wcov-unweighted-mean", C, "    mu = (w[:, None] * X).sum(axis=0) / w.sum()", "    mu = X.mean(axis=0)"),
    ("wcov-divisor", C, "    return (w[:, None] * R).T @ R / w.sum()", "    return (w[:, None] * R).T @ R / len(w)"),
    ("norm", C, "NORM = 0.014", "NORM = 0.015"),
    ("x01-scale-index", C, "(H[u] * s[u][:, None])", "(H[u] * s[1 - u][:, None])"),
    ("x01-scale-axis", C, "(H[u] * s[u][:, None])", "(H[u] * s[u][None, :NY])"),
    ("x01-shape-check", C, "    if s.shape != (2, NX):", "    if False:"),
    ("flux-weight-off", C, "out[b] = wcov(X, w_flux if b == flux else np.ones(X.shape[0]))",
     "out[b] = wcov(X, np.ones(X.shape[0]))"),
    ("minos-not-replaced", C, "        X = minos_x if b == minos else bands[b]", "        X = bands[b]"),
    ("c-stat-ddof0", C, "    C_stat = np.cov(X_rep, rowvar=False)", "    C_stat = np.cov(X_rep, rowvar=False, bias=True)"),
    ("c08-no-mean", C, "    return np.cov(Y.mean(axis=1), rowvar=False)", "    return np.cov(Y[:, 0], rowvar=False)"),
    ("c08-col-check-off", C, '    if not np.array_equal(np.asarray(Y_c08)[0], X_rep[:C08_REPLICAS]):', '    if False:'),
    ("c-model-unscaled", C, "    C_model_abs = x_T[:, None] * np.asarray(C_model, np.float64) * x_T[None, :]",
     "    C_model_abs = np.asarray(C_model, np.float64)"),
    ("c-t-drops-c08", C, "    C_T = C_univ + C_lat + C_norm + C_stat + C08 + C_model_abs",
     "    C_T = C_univ + C_lat + C_norm + C_stat + C_model_abs"),
    ("recon-tol", C, "TOL_RECON = 1e-12", "TOL_RECON = 1e-6"),
    ("psd-sign", C, '    return {"pass": bool(lam.min() >= -1e-12 * lam.max())', '    return {"pass": bool(lam.min() >= -1e-3 * lam.max())'),
    ("reduced-no-subtract", C, '    r["C_T"] = np.asarray(blocks["C_T"], np.float64) - np.asarray(blocks["C_model_abs"], np.float64)',
     '    r["C_T"] = np.asarray(blocks["C_T"], np.float64)'),
    ("reduced-keeps-cmodel", C, '    r["C_model_abs"] = np.zeros_like(r["C_T"])', '    pass'),
    ("reduced-keeps-minus", C, 'r = copy.deepcopy({k: v for k, v in blocks.items() if k != "C_T_minus"})',
     'r = copy.deepcopy(dict(blocks))'),
    ("label-f-tail", C, '    tail = " (C_model carried from OmniFold)" if grade_name == "F" else ""', '    tail = ""'),
    ("label-invalid-tail", C, '    return "INVALID" + tail', '    return "INVALID"'),
    ("label-cells", C, "    cells = len(g.get(\"flagged_cells\") or [])", "    cells = 0"),
    ("cmp-invalid-ignored", C, '    if bad or len(tunes) != 2:', '    if len(tunes) != 2:'),
    ("cmp-not-with-ibu-loose", C, "    elif of_j and ibu_covers:", "    elif of_j and not ibu_j:"),
    ("cmp-also-any", C, "    ibu_j = all(per_tune[T][ibu].get(\"joint_flag\") for T in tunes)",
     "    ibu_j = any(per_tune[T][ibu].get(\"joint_flag\") for T in tunes)"),
    ("flux-check-loose", C, "    ok = w.shape == (100,) and s == SIGMA_W[0] and ne == SIGMA_W[1]", "    ok = w.shape == (100,)"),
    # --- readout
    ("ro-cmap-off", R, '            if not cmap_ok(U[n]["meta"], f"{b}:{i}"):', '            if False:'),
    ("ro-cmap-check-pass-off", R, 'return bool(mc.get("pass") is True and mc.get("bound_sha256") == MAP_SHA',
     'return bool(mc.get("bound_sha256") == MAP_SHA'),
    ("ro-cmap-bound-off", R, 'return bool(mc.get("pass") is True and mc.get("bound_sha256") == MAP_SHA',
     'return bool(mc.get("pass") is True'),
    ("ro-cmap-link-off", R, 'and mm.get("sha256") == mc.get("staged_sha256") and mm.get("universe") == universe)',
     'and mm.get("universe") == universe)'),
    ("ro-cmap-universe-off", R, 'and mm.get("sha256") == mc.get("staged_sha256") and mm.get("universe") == universe)',
     'and mm.get("sha256") == mc.get("staged_sha256"))'),
    ("ro-cmap-one-map-off", R, '    if len(staged) != 1:\n        raise Stop(f"C-MAP failed at {T}: the universe units read',
     '    if False:\n        raise Stop(f"C-MAP failed at {T}: the universe units read'),
    ("ro-pilot-cmap-one-off", R, 'for n in unis) and len(staged) == 1},', 'for n in unis)},'),
    ("ro-pilot-cmap-first-only", R, 'all(cmap_ok(U[n]["meta"], universe_of(n)) for n in unis)',
     'cmap_ok(U[unis[0]]["meta"], universe_of(unis[0]))'),
    ("ro-cmap-nonuni-off", R, '        if not n.startswith("uni_") and U[n]["meta"].get("miss_map") is not None:',
     '        if False:'),
    ("ro-seed-offset", R, "            if rs != s + 3:", "            if rs != 45:"),
    ("ro-x01-tol", R, "X01_TOL = 1e-15            # re2c_rollup.py:103", "X01_TOL = 1e-9            # re2c_rollup.py:103"),
    ("ro-cells-off", R, "        if bad:\n            raise Stop(f\"C-CELLS", "        if False:\n            raise Stop(f\"C-CELLS"),
    ("ro-verdict-off", R, '    if marker.get("unit") != name or marker.get("verdict") != "PASS":', '    if marker.get("unit") != name:'),
    ("ro-job-off", R, '    if marker.get("job") not in bound["jobs"] or marker.get("deploy_head") != bound["deploy_head"]:',
     '    if marker.get("deploy_head") != bound["deploy_head"]:'),
    ("ro-digest-off", R, '    if sha(b) != marker.get("sha256"):', '    if False:'),
    ("ro-unit-controls-set-off", R, 'if meta.get("unit") != name or set(ctl) != UNIT_CONTROLS[kind] or not all(v.get("pass") is True',
     'if meta.get("unit") != name or not all(v.get("pass") is True'),
    ("ro-unit-controls-pass-off", R, 'if meta.get("unit") != name or set(ctl) != UNIT_CONTROLS[kind] or not all(v.get("pass") is True',
     'if meta.get("unit") != name or set(ctl) != UNIT_CONTROLS[kind] or not all(True'),
    ("ro-data-sha-off", R, '    if (ctl["C-DATA"].get("dataFileSha256") != DATA_SHA[tune]\n            or meta.get("job")',
     '    if (False\n            or meta.get("job")'),
    ("ro-meta-job-off", R, 'or meta.get("job") != marker.get("job") or', 'or'),
    ("ro-root-off", R, '    if root_p.is_symlink() or not root_p.is_file() or sha(read_nofollow(root_p)) != marker.get("root_sha256"):',
     '    if False:'),
    ("ro-fetch-sums-off", R, '        if (units / name).is_symlink() or sha(read_nofollow(units / name)) != digest:', '        if False:'),
    ("ro-fetch-listing-off", R, '    if present != set(sums):', '    if False:'),
    ("ro-fetch-declared-off", R, '    if done != declared:', '    if False:'),
    ("ro-fetch-ignored", R, '            if not rec["fetch"]["pass"]:', '            if False:'),
    ("ro-null-sink-late", R, '        if null_sink is not None:          # each null written', '        if False:          # each null written'),
    ("ro-keep-of-dropped", R, '            rec["tunes"][T] = {"status": "INVALID", "why": f"{type(e).__name__}: {e}", **(ofrec or {})}',
     '            rec["tunes"][T] = {"status": "INVALID", "why": f"{type(e).__name__}: {e}"}'),
    ("ro-of-label-f", R, '                     "of_label_F": core.label("OF", "F", g_full)}', '                     "of_label_F": core.label("OF", "R", g_full)}'),
    ("ro-write-per-tune-off", R, '            rec["tunes"][T] = {"status": "INVALID", "why": f"C-FINITE: {e}"}\n            rec["status"] = "STOP"',
     '            pass'),
    ("ro-pilot-nullu-tol", R, "TOL_NULLU = 1e-8           # RE-2's null-universe rule", "TOL_NULLU = 1e-3           # RE-2's null-universe rule"),
    ("ro-pilot-pass-ignores", R, '    out["pass"] = all(v["pass"] for k, v in out.items() if k.startswith("C-"))', '    out["pass"] = True'),
    ("ro-at-k-wrong", R, '    return u["xsec"][u["ks"].index(K)]', '    return u["xsec"][0]'),
    ("ro-grade-r-full", R, '        gR = cs.score(E, red["C_T"], nr["null"], T,', '        gR = cs.score(E, blocks["C_T"], nr["null"], T,'),
    ("ro-null-red-full", R, '        nr = cn.null_at_T(red, bands, minos_x, B["w_flux"], **kw)', '        nr = cn.null_at_T(blocks, bands, minos_x, B["w_flux"], **kw)'),
    ("ro-surrogate-of-deltas", R, '        D = cs.lateral_deltas(bands, minos_x)\n        E = np.asarray(cs.errors(x_true + np.asarray(I[f"E_ibu{K}"]',
     '        D = cs.lateral_deltas(bands, minos_x) * 0\n        E = np.asarray(cs.errors(x_true + np.asarray(I[f"E_ibu{K}"]'),
    ("ro-ofr-off", R, "            if canonical(now) != canonical(frozen[\"tunes\"][T]):", "            if False:"),
    ("ro-of-e-off", R, '    check("C-OF-E", m["ip"].rel_close(E_of, d["E_committed"], TOL_OF), tol=TOL_OF)',
     '    check("C-OF-E", True, tol=TOL_OF)'),
    ("ro-of-s-off", R, '    check("C-OF-S", all(m["ip"].rel_close(sa[k], ref[k], 1e-12) for k in ("p_hat", "pull_mean", "pull_sd")))',
     '    check("C-OF-S", True)'),
    ("ro-recon-off", R, '    check("C-RECON-OF", rec.pop("pass"), **rec)', '    rec.pop("pass")\n    check("C-RECON-OF", True, **rec)'),
    ("ro-flux-off", R, '    check("C-FLUX", fc.pop("pass"), **fc)', '    fc.pop("pass")\n    check("C-FLUX", True, **fc)'),
    ("ro-of-grade-full", R, "    g = cs.score(E_of, red[\"C_T\"], nr[\"null\"], T,", "    g = cs.score(E_of, C, nr[\"null\"], T,"),
    ("ro-threads-off", R, '    if any(v is not None for v in env["thread_vars"].values()):', '    if False:'),
    ("ro-status-ok-always", R, '    rec["status"] = "OK" if all(rec["tunes"][T]["status"] == "OK" for T in TUNES) else "STOP"',
     '    rec["status"] = "OK"'),
    ("ro-ks", R, "KS = (10, 5)", "KS = (10, 4)"),
    # --- unit runner
    ("un-miss-map-everywhere", U, '    if unit["kind"] == "universe":\n        a += ["--miss-map", cfg["staging"]["map_uni"]]',
     '    a += ["--miss-map", cfg["staging"]["map_uni"]]'),
    ("un-miss-map-bound", U, 'a += ["--miss-map", cfg["staging"]["map_uni"]]', 'a += ["--miss-map", str(stage / cfg["staging"]["map"])]'),
    ("un-mc-staged-is-bound", U, '    bound, staged = root / st["map"], Path(st["map_uni"])', '    bound, staged = root / st["map"], root / st["map"]'),
    ("un-uni-original", U, '"$UNI": str(stage / cfg["staging"]["UNI"])}', '"$UNI": cfg["inputs"]["UNI"]["path"]}'),
    ("un-mapcheck-pass-ignored", U, 'ok = mc["pass"] and mm.get("sha256") == mc["staged_sha256"]', 'ok = mm.get("sha256") == mc["staged_sha256"]'),
    ("un-mapcheck-link-off", U, 'ok = mc["pass"] and mm.get("sha256") == mc["staged_sha256"]', 'ok = mc["pass"]'),
    ("un-mc-bound-sha-off", U, 'rec["pass"] = bool(rec["bound_sha256"] == i["MAP"]["sha256"] and equal', 'rec["pass"] = bool(equal'),
    ("un-mc-equal-off", U, 'and equal and was == i["UNI"]["path"]', 'and was == i["UNI"]["path"]'),
    ("un-mc-was-off", U, 'and equal and was == i["UNI"]["path"]', 'and equal'),
    ("un-mc-now-off", U, '\n                           and now == str(root / st["UNI"]))', ')'),
    ("un-mc-dtype-off", U, 'equal = shaped and all(zb[k].dtype == zu[k].dtype and zb[k].shape == zu[k].shape',
     'equal = shaped and all(zb[k].shape == zu[k].shape'),
    ("un-mc-shape-off", U, 'equal = shaped and all(zb[k].dtype == zu[k].dtype and zb[k].shape == zu[k].shape',
     'equal = shaped and all(zb[k].dtype == zu[k].dtype'),
    ("un-mc-bytes-off", U, '\n                                   and zb[k].tobytes() == zu[k].tobytes() for k', ' for k'),
    ("un-mc-keys-off", U, 'shaped = keys == set(zu.files) and {"omnifile", "omnifile_size"} <= keys',
     'shaped = {"omnifile", "omnifile_size"} <= keys'),
    ("un-seed-not-set", U, '    a[a.index("--seed") + 1] = str(unit["seed"])', '    pass'),
    ("un-g2r-nonuni-off", U, '    if unit["kind"] != "universe" and n:', '    if False:'),
    ("un-g2r-count-off", U, '    if unit["kind"] == "universe" and n != 1:', '    if False:'),
    ("un-readable-uni-back", U, '    return (Path(cfg["staging"]["root"]),)',
     '    return (Path(cfg["staging"]["root"]), Path(cfg["inputs"]["UNI"]["path"]))'),
    ("un-cseed-want", U, '"pass": rs == unit["seed"] + 3}', '"pass": rs == 45}'),
    ("un-cmap-universe-off", U, 'and mm.get("universe") == unit["extra"]', ''),
    ("un-cdata-sha-off", U, '    controls["C-DATA"]["pass"] = bool(controls["C-DATA"]["argv_equal"] and prov.get("dataFileSha256") == want_data)',
     '    controls["C-DATA"]["pass"] = bool(controls["C-DATA"]["argv_equal"])'),
    ("un-parse-c08-range", U, "(s in C08_SEEDS[1:] and 1 <= n <= 20)", "(s in C08_SEEDS[1:] and 1 <= n <= 21)"),
    ("un-maxrel-nan", U, "    if a.shape != b.shape or not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):",
     "    if a.shape != b.shape:"),
    # --- jobs
    ("jb-limit-factor", J, "    return int(math.ceil(1.25 * (longest_lane_s + PREFLIGHT_S) / 60) * 60)",
     "    return int(math.ceil(1.0 * (longest_lane_s + PREFLIGHT_S) / 60) * 60)"),
    ("jb-cap", J, "CAP_NODE_H = 56.4", "CAP_NODE_H = 60.0"),
    ("jb-reprice-factor", J, "REPRICE_FACTOR = 1.25", "REPRICE_FACTOR = 2.0"),
    ("jb-share", J, "    return {k: job_node_h * lane_seconds[k] / total / counts[k] for k in lane_seconds}",
     "    return {k: job_node_h * lane_seconds[k] / total for k in lane_seconds}"),
    ("jb-own-family-free", J, "        if name.startswith(FAMILY):\n            if jid not in own_log_ids:\n                bad.append(ln.strip())\n        elif name.startswith(families) and not terminal(state):",
     "        if name.startswith(FAMILY):\n            pass\n        elif name.startswith(families) and not terminal(state):"),
    ("jb-squeue-foreign-free", J, "        elif name.startswith(families):\n            bad.append(ln.strip())\n    return bad",
     "        elif False:\n            bad.append(ln.strip())\n    return bad"),
    ("jb-cancelled-by", J, '    return s in TERMINAL or s == "CANCELLED" or s.startswith("CANCELLED ")', '    return s in TERMINAL or s == "CANCELLED"'),
    ("jb-gate-terminal-at-limit", J, '        used += (a["elapsed_s"] if terminal(a["state"]) else a["limit_s"]) / 3600 * max(1.0, a.get("nodes", 1.0))',
     '        used += a["elapsed_s"] / 3600 * max(1.0, a.get("nodes", 1.0))'),
    ("jb-sbatch-family", J, "    if not job_name.startswith(FAMILY):", "    if False:"),
    ("jb-fenced-c2dnoise", J, '"center2d", "c2dnoise_")', '"center2d",)'),
    ("jb-reprice-rule3-off", J, '            "stop": bool(over) or held > CAP_NODE_H or not pilot_controls_pass}',
     '            "stop": bool(over) or held > CAP_NODE_H}'),
    ("jb-reprice-kinds-off", J, '    if set(measured_node_h) != set(UPPER) or set(measured_wall_s) != set(UPPER):', '    if False:'),
    ("jb-attempts-unknown-ok", J, '        if p[0] not in log:\n            raise ValueError', '        if False:\n            raise ValueError'),
    ("jb-attempts-missing-unpriced", J, '    out += [{"state": "PENDING", "limit_s": lim, "elapsed_s": 0, "nodes": 1.0} for jid, lim in log.items() if jid not in seen]',
     '    pass'),
    ("jb-submit-no-fence", J, '    if bad:\n        return {"pass": False, "fence": bad}', '    if False:\n        return {"pass": False, "fence": bad}'),
    ("jb-sbatch-no-deploy-check", J, """             f'test "$(git rev-parse HEAD)" = "{deploy}" || {{ echo "[ibucovf] deploy is not {deploy}"; exit 3; }}',""", ''),
    ("jb-sbatch-last-wait", J, """    lines += ["rc=0", 'for p in "${pids[@]}"; do wait "$p" || rc=1; done', '[ "$rc" = 0 ] || exit 1',""",
     """    lines += ["rc=0", 'wait', 'true',"""),
    ("jb-lane-share-sum", J, "        out[k] = max(out.get(k, 0.0), float(s) / LANES / 3600)", "        out[k] = out.get(k, 0.0) + float(s) / LANES / 3600"),
    ("jb-billing-floor-off", J, "    return max(1.0, int(m[1]) / 256) if m else 1.0", "    return int(m[1]) / 256 if m else 1.0"),
    ("jb-billing-anchor-off", J, 'r"(?:^|,)billing=(\\d+)(?:,|$)"', 'r"billing=(\\d+)"'),
    ("jb-gate-unbilled", J, ' * max(1.0, a.get("nodes", 1.0))', ''),
    ("jb-submit-families-dropped", J, "    bad = fence(sacct_lines, squeue_lines, set(log), families)", "    bad = fence(sacct_lines, squeue_lines, set(log))"),
    ("jb-attempts-nodes-dropped", J, '"elapsed_s": int(p[3]), "nodes": billing_nodes(p[4])}', '"elapsed_s": int(p[3])}'),
    ("un-out-ns-free", U, '    return str(out.resolve()).startswith(ns.rstrip("/") + "/")', '    return True'),
    ("un-out-ns-prefix", U, '    return str(out.resolve()).startswith(ns.rstrip("/") + "/")', '    return str(out.resolve()).startswith(ns.rstrip("/"))'),
    ("jb-lanes-allowed", J, '    return max(1, min(LANES, int(headroom * node_mem_kb // worst)))', '    return LANES'),
]


CLASSES = ("Core", "NeverReached", "Unit", "Jobs", "Readout", "OFSide", "Orchestration")   # fastest first


def test_classes(path: str) -> set:
    """Every unittest.TestCase subclass the file defines, directly or through another class it defines (by ast)."""
    with open(path) as fh:
        tree = ast.parse(fh.read())
    bases = {n.name: {b.attr if isinstance(b, ast.Attribute) else getattr(b, "id", None) for b in n.bases}
             for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    out, grew = set(), True
    while grew:
        new = {c for c, bs in bases.items() if c not in out and ("TestCase" in bs or bs & out)}
        out |= new
        grew = bool(new)
    return out


def suite(d: str) -> int:
    env = {k: v for k, v in os.environ.items() if not k.endswith("_NUM_THREADS") and k != "VECLIB_MAXIMUM_THREADS"}
    env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    env["IBUCOVF_REPO"] = os.environ.get("IBUCOVF_REPO") or os.path.abspath(os.path.join(HERE, *[".."] * 7))
    cmd = [sys.executable, "-I", "-B", "-W", "ignore", "test_ibucov_f.py", "-f", *CLASSES]
    return subprocess.run(cmd, cwd=d, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode


def copy() -> str:
    d = tempfile.mkdtemp(prefix="ibucovf-mut-")
    for f in FILES:
        shutil.copy2(os.path.join(HERE, f), d)
    return d


def digests() -> dict:
    out = {}
    for f in FILES:
        with open(os.path.join(HERE, f), "rb") as fh:
            out[f] = hashlib.sha256(fh.read()).hexdigest()
    return out


def main() -> int:
    defined = test_classes(os.path.join(HERE, "test_ibucov_f.py"))
    if defined != set(CLASSES):
        print(f"CLASS-LIST: test_ibucov_f.py defines {sorted(defined)}; the runner names {sorted(CLASSES)}")
        return 7
    before = digests()
    print("sources: " + "; ".join(f"{f} {h}" for f, h in before.items()))
    srcs = {}
    for f in (C, R, U, J):
        with open(os.path.join(HERE, f)) as fh:
            srcs[f] = fh.read()
    for name, f, old, _ in MUTANTS:
        if srcs[f].count(old) != 1:
            print(f"AMBIGUOUS {name}: text occurs {srcs[f].count(old)} times in {f}")
            return 8
    d = copy()
    try:
        base = suite(d)
    finally:
        shutil.rmtree(d)
    print(f"baseline: test_ibucov_f rc {base}")
    if base:
        return 9
    survived = []
    for name, f, old, new in MUTANTS:
        d = copy()
        try:
            with open(os.path.join(d, f), "w") as fh:
                fh.write(srcs[f].replace(old, new))
            rc = suite(d)
        finally:
            shutil.rmtree(d)
        verdict = "KILLED" if rc != 0 else "SURVIVED"
        print(f"{verdict} {name} ({f}, rc {rc})", flush=True)
        if rc == 0:
            survived.append(name)
    after = digests()
    print(f"sources unchanged after the campaign: {after == before}")
    print(f"{len(MUTANTS) - len(survived)}/{len(MUTANTS)} killed; survivors: {survived}")
    return 1 if survived or after != before else 0


if __name__ == "__main__":
    sys.exit(main())
