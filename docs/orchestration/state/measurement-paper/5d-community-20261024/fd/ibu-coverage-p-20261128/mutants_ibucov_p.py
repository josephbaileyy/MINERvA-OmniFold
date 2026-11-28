"""Mutation runner for IBUCOV-P: each mutant edits one exact text of ibucov_p.py in a temp-dir copy (never the file in
place) and must make test_ibucov_p.py fail (run with -f, so a killed mutant stops at its first failure).
Exit 0 iff the baseline passes and every mutant is killed; 9 if the baseline fails; 8 if a mutant's text does not occur
exactly once; 1 if any mutant survives or a source changed.

run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 -I -B mutants_ibucov_p.py
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["ibucov_p.py", "test_ibucov_p.py"]
P = "ibucov_p.py"
MUTANTS = [
    # --- tolerances and constants
    ("tol-of-loose", 'TOL_OF = 1e-12        # C-OF', 'TOL_OF = 1e-3        # C-OF'),
    ("tol-sa-loose", 'TOL_SA = 1e-12        # C-SA', 'TOL_SA = 1e-3        # C-SA'),
    ("tol-t2a-loose", 'TOL_T2A = 1e-10       # C-T2A', 'TOL_T2A = 1e-3       # C-T2A'),
    ("ranks", 'RANKS = (73, 139)', 'RANKS = (73, 140)'),
    ("approx-dropped", 'APPROX = "APPROXIMATE: OMNIFOLD\'S MATRIX, OMNIFOLD\'S NULL, OMNIFOLD\'S \\u0394_b(T)"',
     'APPROX = "OMNIFOLD\'S MATRIX"'),
    ("approx-ascii-delta", "OMNIFOLD'S \\u0394_b(T)\"", "OMNIFOLD'S DELTA_b(T)\""),
    # --- rel_close
    ("relclose-shape", "    if a.shape != b.shape:\n        return False\n", "    if False:\n        return False\n"),
    ("relclose-abs", "    return bool(np.all(np.abs(a - b) <= tol * scale))", "    return bool(np.all(np.abs(a - b) <= tol))"),
    # --- R3, the T2A split
    ("t2a-ddof1", "    f_k = Z.var(axis=0)\n", "    f_k = Z.var(axis=0, ddof=1)\n"),
    ("t2a-order", "    order = np.argsort(lam[keep])[::-1]", "    order = np.argsort(lam[keep])"),
    ("t2a-S-ddof1", "    S = R.T @ R / E.shape[0]", "    S = R.T @ R / (E.shape[0] - 1)"),
    ("t2a-share-spread", '"share_of_ebar_Cplus_ebar": part_mean / m}', '"share_of_ebar_Cplus_ebar": part_spread / m}'),
    ("t2a-cum-ranks", "for k in (*RANKS, int(ndf))}}}", "for k in RANKS}}}"),
    ("t2a-match-skip-byrank", 'for k in ("lambda_over_lambda1", "b_k", "f_k"):', 'for k in ():'),
    ("t2a-match-skip-cum", '                if not rel_close(mine["by_rank"]["cumulative_at"][r][k], v[k], tol):',
     '                if False:'),
    ("t2a-match-keys", 'if set(mine["by_rank"]["cumulative_at"]) != set(ref["by_rank"]["cumulative_at"]):', 'if False:'),
    # --- R2
    ("spread-no-cmodel", "chi2, ndf = nl.chi2_nonnull(E, np.asarray(C, np.float64) - np.asarray(C_model_abs, np.float64))",
     "chi2, ndf = nl.chi2_nonnull(E, np.asarray(C, np.float64))"),
    ("spread-min-median", '"min_p_hat": float(p.min())', '"min_p_hat": float(np.median(p))'),
    ("spread-threshold", '"threshold": "none: no null', '"threshold": "k_cell: no null'),
    # --- labels
    ("label-under-covers", 'return f"IBU{k} UNDER-COVERS UNDER OMNIFOLD\'S C_T\\u2032 ({APPROX})"',
     'return f"IBU{k} COVERS UNDER OMNIFOLD\'S C_T\\u2032 ({APPROX})"'),
    ("label-ascii-prime", 'return f"IBU{k} UNDER-COVERS UNDER OMNIFOLD\'S C_T\\u2032 ({APPROX})"',
     'return f"IBU{k} UNDER-COVERS UNDER OMNIFOLD\'S C_T\' ({APPROX})"'),
    ("label-weak-dropped", '+ (f"; weakened cells {weak}" if weak else "")', '+ ""'),
    ("label-invalid-default", '    return "INVALID"\n\n\ndef side_by_side', '    return "COVERS"\n\n\ndef side_by_side'),
    # --- the tune core: controls
    ("c-pin-ibub-off", 'check("C-PIN-IBUB", d["ibub_json"].get("errors_npz_sha256") == d["ibub_npz_sha"]',
     'check("C-PIN-IBUB", True'),
    ("c-seeds-E-off", 'seeds == list(c.TOY_SEEDS[T]) and d["E_seeds"] == list(c.TOY_SEEDS[T])',
     'seeds == list(c.TOY_SEEDS[T])'),
    ("c-seeds-natures-off", '          and [int(n["seed"]) for n in natures if n["role"] == "toy"] == list(c.TOY_SEEDS[T]))',
     '          and True)'),
    ("c-flat-off", 'check("C-FLAT", [int(i) for i in I["flat"]] == flat and len(flat) == 205)',
     'check("C-FLAT", len(flat) == 205)'),
    ("c-id-off", 'check("C-ID", np.array_equal(x_true + np.asarray(I["E_of"], np.float64), x_of))', 'check("C-ID", True)'),
    ("c-delta-off", 'check("C-DELTA", np.array_equal(D, deltas(Bo)))', 'check("C-DELTA", True)'),
    ("c-of-off", 'check("C-OF", rel_close(E_of, d["E_committed"], TOL_OF), tol=TOL_OF)', 'check("C-OF", True, tol=TOL_OF)'),
    ("c-g7-fields-off", "    diff = [k for k in grade_exact if r_of[\"R1\"].get(k) != g_ref.get(k)]", "    diff = []"),
    ("c-g7-chi2-off", 'check("C-G7", not diff and rel <= chi2_tol,', 'check("C-G7", not diff,'),
    ("c-sa-off", 'check("C-SA", all(rel_close(sa[k], sa_ref[k], TOL_SA) for k in ("p_hat", "pull_mean", "pull_sd")), tol=TOL_SA)',
     'check("C-SA", True, tol=TOL_SA)'),
    ("c-t2a-off", 'check("C-T2A", not bad, differing=bad, tol=TOL_T2A)', 'check("C-T2A", True, differing=bad, tol=TOL_T2A)'),
    ("c-finite-ibu-off", 'check(f"C-FINITE-IBU{k}", e.shape == (300, 205) and bool(np.all(np.isfinite(e))))',
     'check(f"C-FINITE-IBU{k}", True)'),
    ("check-no-raise", '        if not ok:\n            raise Stop(f"{name} failed at {T}: {detail}")', '        pass'),
    # --- the tune core: the computation
    ("ibu-x-wrong", "_, per[f\"IBU{k}\"] = run(x_true + e)", "_, per[f\"IBU{k}\"] = run(x_of + e)"),
    ("ibu10-is-ibu5", '(("10", "E_ibu10"), ("5", "E_ibu5"))', '(("10", "E_ibu5"), ("5", "E_ibu5"))'),
    ("errors-no-surrogate", "        E = cs.errors(xhat, x_true, natures, D, C)[0]", "        E = xhat - x_true"),
    ("ibu-before-controls", '    per = {"OF": r_of}\n', '    per = {"OF": r_of, "early": run(x_true + np.asarray(I["E_ibu10"]))[1]}\n'),
    ("delta-old-blocks", "    D = deltas(B)\n", "    D = deltas(Bo) * 1.0001\n"),
    # --- the I/O
    ("write-rc", 'return 0 if rec.get("status") == "OK" else 8', 'return 0'),
    ("write-allow-nan", 'text = json.dumps(rec, indent=1, allow_nan=False) + "\\n"     # refuses', 'text = json.dumps(rec, indent=1, allow_nan=True) + "\\n"     # refuses'),
    ("threads-not-checked", 'if any(rec["threads"][k] is not None for k in THREAD_VARS):', 'if False:'),
    ("threads-only-omp", 'if any(rec["threads"][k] is not None for k in THREAD_VARS):', 'if rec["threads"]["OMP_NUM_THREADS"] is not None:'),
    ("threads-cap-1-ok", 'if any(rec["threads"][k] is not None for k in THREAD_VARS):', 'if any(rec["threads"][k] not in (None, "1") for k in THREAD_VARS):'),
    ("env-not-recorded", '           "env": blas_env(),', '           "env": {},'),
    ("pinned-not-checked", "    if sha(b) != want:\n        raise Stop", "    if False:\n        raise Stop"),
    ("grade-exact-fallback", '    raise Stop("C-G7: GRADE_EXACT not found in g2r_readout.py")', '    return ()'),
    ("main-stopped-ok", 'rec["status"] = "OK" if not stopped else "STOP"', 'rec["status"] = "OK"'),
    # --- after the Grok read: the Cholesky tolerance, the catches, finite, fd_1b_mc's pin
    ("chol-tol-dropped", 'g = cs.score(E, C, null, T, flat, weak, [], chol_tol=chol["tol"])',
     'g = cs.score(E, C, null, T, flat, weak, [])'),
    ("tune-core-reraises", '        return _tune(T, d, mods, grade_exact, ctl)\n    except Exception as e:',
     '        return _tune(T, d, mods, grade_exact, ctl)\n    except Stop as e:'),
    ("invalid-drops-controls", '"why": f"{type(e).__name__}: {e}", "controls": ctl,', '"why": f"{type(e).__name__}: {e}",'),
    ("status-ok-missing", '    return {"status": "OK", "controls": ctl,', '    return {"controls": ctl,'),
    ("main-ignores-invalid", '        if rec["tunes"][T].get("status") != "OK":\n            stopped.append(T)',
     '        if False:\n            stopped.append(T)'),
    ("write-typeerror-uncaught", '    except (TypeError, ValueError) as e:', '    except ValueError as e:'),
    ("mc-not-pathchecked", '    for mod in (c, crd, cr, cs, nl, mc):', '    for mod in (c, crd, cr, cs, nl):'),
]


def suite(d: str) -> int:
    env = {k: v for k, v in os.environ.items() if not k.endswith("_NUM_THREADS") and k != "VECLIB_MAXIMUM_THREADS"}
    env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    if "IBUCOV_REPO" in os.environ:
        env["IBUCOV_REPO"] = os.environ["IBUCOV_REPO"]
    else:
        env["IBUCOV_REPO"] = os.path.abspath(os.path.join(HERE, *[".."] * 7))
    cmd = [sys.executable, "-I", "-B", "-W", "ignore", "test_ibucov_p.py", "-f", "Core", "Pieces", "Cli"]
    return subprocess.run(cmd, cwd=d, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode


def copy() -> str:
    d = tempfile.mkdtemp(prefix="ibucov-mut-")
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
    before = digests()
    print("sources: " + "; ".join(f"{f} {h}" for f, h in before.items()))
    with open(os.path.join(HERE, P)) as fh:
        src = fh.read()
    for name, old, _ in MUTANTS:
        if src.count(old) != 1:
            print(f"AMBIGUOUS {name}: text occurs {src.count(old)} times in {P}")
            return 8
    d = copy()
    try:
        base = suite(d)
    finally:
        shutil.rmtree(d)
    print(f"baseline: test_ibucov_p rc {base}")
    if base:
        return 9
    survived = []
    for name, old, new in MUTANTS:
        d = copy()
        try:
            with open(os.path.join(d, P), "w") as fh:
                fh.write(src.replace(old, new))
            rc = suite(d)
        finally:
            shutil.rmtree(d)
        verdict = "KILLED" if rc != 0 else "SURVIVED"
        print(f"{verdict} {name} (rc {rc})", flush=True)
        if rc == 0:
            survived.append(name)
    after = digests()
    print(f"sources unchanged after the campaign: {after == before}")
    print(f"{len(MUTANTS) - len(survived)}/{len(MUTANTS)} killed; survivors: {survived}")
    return 1 if survived or after != before else 0


if __name__ == "__main__":
    sys.exit(main())
