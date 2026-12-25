#!/usr/bin/env python3
"""Mutation run for the v2 assembly's tests. Each mutant changes one place in a TEMPORARY copy of the two modules, and the
tests must then fail. The baseline must pass first. The worktree is never edited.

    python3 -I -B mutants_v2_assembly.py [NAME ...] > OUT.txt      exit 0: baseline green and every mutant run was killed
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
ND = "nd-unfolding"
A, U = f"{ND}/v2_s1_assemble.py", f"{ND}/v2_union_cells.py"
TEST = f"{ND}/tests/test_v2_s1_assemble.py"
FILES = (A, U, TEST, f"{ND}/s1_assemble.py", f"{ND}/s5p_stage1_inspect.py", f"{ND}/ensemble/ensemble_common.py",
         f"{ND}/pv-ladder/readouts/h2_definition.json", "2d-unfolding/pv2d/ratios/projections.json",
         "docs/orchestration/state/proj5d-published-r2-20261210/proj5d-out.json",
         "docs/orchestration/state/v2-20261130/v2-projection-20261222/DECLARATION.md",
         *((HERE / f).relative_to(REPO).as_posix() for f in ("binning-cells16.json", "FORMAT.md")),
         (HERE.parent / "v2-assembly-checker-20261222/check_v2_assembly.py").relative_to(REPO).as_posix(),
         (HERE.parent / "verify-arrays-run-20261211/fetch-20261211T074107Z/s.out").relative_to(REPO).as_posix())
CRASH = 99              # neither a test summary nor a refusal: the mutant broke Python, so it shows nothing
MUTANTS = [
    ("volume dropped", U, "weights=x[self._inside] * self._volume", "weights=x[self._inside]"),
    ("divisor dropped", U, "minlength=self.n) / self.divisor", "minlength=self.n)"),
    ("parent pT by index", U, "idx[0] = parent_pt()[idx[0]]", "idx[0] = np.minimum(idx[0], 13)"),
    ("X01 by union bin", U, "return parent_pt()[np.unravel_index(np.arange(N_UNION), UNION_SHAPE)[0]]",
     "return np.minimum(np.unravel_index(np.arange(N_UNION), UNION_SHAPE)[0], 13)"),
    ("fine map unpinned", U, 'if got != fine_map_sha256 or got != d["fine_map_sha256_int32le"]:', "if False:"),
    ("any union edge", U, "or not np.all(np.isin(e, UNION_EDGES[k])):", "or False:"),
    ("cells outside kept", U, "return np.where(inside, cell, -1), shape", "return np.clip(cell, 0, None), shape"),
    ("keep ignored", U, "kept = kept_cells(name, keep, n, \"keep\")", "kept = np.arange(n)"),
    ("keep read from the file dropped", U, 'd["value"], d.get("keep"), d.get("restrict"))', 'd["value"], None, d.get("restrict"))'),
    ("restrict read from the file dropped", U, 'd["value"], d.get("keep"), d.get("restrict"))', 'd["value"], d.get("keep"))'),
    ("restrict ignored", U, "cell = np.where(np.isin(r_cell, r_keep), cell, -1)", "pass"),
    ("restrict keeps every cell", U, "np.isin(r_cell, r_keep)", "r_cell >= 0"),
    ("kept cells keep their old numbers", U, "number[kept] = np.arange(kept.size)", "number[kept] = kept"),
    ("divisor of another cell", U, "divisor[kept], labels)", "divisor[:kept.size], labels)"),
    ("label of another cell", U, 'if names else "all" for c in kept]', 'if names else "all" for c in range(kept.size)]'),
    ("keep in any order", U, "or any(b <= a for a, b in zip(keep, keep[1:])):", "or False:"),
    ("keep beyond the grid", U, "type(v) is int and 0 <= v < n for v in keep", "type(v) is int for v in keep"),
    ("keep of another type", U, "type(v) is int and 0 <= v < n for v in keep", "0 <= v < n for v in keep"),
    ("density of no axis", U, ' or (value == "density" and edges == {}):', ":"),
    ("restrict without an axis", U, "if not r_names:", "if False:"),
    ("null keep means all", U, 'for k in ("keep", "empty")):', 'for k in ("empty",)):'),
    ("null empty", U, 'for k in ("keep", "empty")):', 'for k in ("keep",)):'),
    ("another key in restrict", U, """exact_keys({k: v for k, v in d["restrict"].items() if k != "keep"}, ("edges",), "the binning's restrict")""", "pass"),
    ("declaration table empty", U, '    "b73eef13fe91a705cc7223468fce8b555b72e6390974afe913ab1738634d89ae": v2_proj_binnings()}', "}"),
    ("declaration not needed", U, 'if d["declaration"]["sha256"] not in ACCEPTED_DECLARATIONS:', "if False:"),
    ("declaration bytes unread", U, 'pinned_bytes(d["declaration"], base, "the binning\'s declaration")\n    check',
     "check"),
    ("any binning under the declaration", U, 'check_declared(d, ACCEPTED_DECLARATIONS[d["declaration"]["sha256"]])', "pass"),
    ("name not listed", U, 'if d["name"] not in listed:', "if False:"),
    ("other edges", U, 'for k in ("edges", "value", "restrict"):', 'for k in ("value", "restrict"):'),
    ("other value", U, 'for k in ("edges", "value", "restrict"):', 'for k in ("edges", "restrict"):'),
    ("other restrict", U, 'for k in ("edges", "value", "restrict"):', 'for k in ("edges", "value"):'),
    ("empty cell not reported", U, "if not set(empty) <= set(reported):", "if False:"),
    ("keep unlike the declared", U, 'if d.get("keep", list(range(n))) != [c for c in reported if c not in empty]:', "if False:"),
    ("one more muon bin", U, "1, 2, 3, 5, 8]", "1, 2, 3, 5, 7]"),
    ("M205 keeps all 224", U, "one(muon, None, m205)", "one(muon)"),
    ("P-pT over every muon bin", U, 'one({"pt": PUBLISHED_PT}, inside)', 'one({"pt": PUBLISHED_PT})'),
    ("P-pz over every muon bin", U, 'one({"pz": fine["pz"]}, inside)', 'one({"pz": fine["pz"]})'),
    ("TOT over every muon bin", U, '"TOT": one({}, inside)', '"TOT": one({})'),
    ("hadronic views over the 205", U, "one({a: fine[a] for a in axes})", "one({a: fine[a] for a in axes}, inside)"),
    ("J-Eav-W on q3", U, '("J-Eav-W", ("eavail", "W"))', '("J-Eav-W", ("eavail", "q3"))'),
    ("LR to 40 GeV/c", U, '{"edges": {"pz": [1.5, 20.0]}}', '{"edges": {"pz": [1.5, 40.0]}}'),
    ("LR to E_avail 0.8", U, '"eavail": [0.0, 0.4]', '"eavail": [0.0, 0.8]'),
    ("member digest", U, "if got != expect_sha256:", "if False:"),
    ("side definition", U, ' or side_meta.get("definition") != definition:', ":"),
    ("side edges", U, "or not np.array_equal(s[f\"union_edges_{i}\"], e):", "or False:"),
    ("negative values", U, "if not np.all(np.isfinite(a)) or np.any(a < 0):", "if not np.all(np.isfinite(a)):"),
    ("non-finite values", U, "if not np.all(np.isfinite(a)) or np.any(a < 0):", "if np.any(a < 0):"),
    ("C-LINK", U, 'if side_meta.get("product_identity_sha256") != common.product_identity_sha256(p):', "if False:"),
    ("C-UNION", U, 'if not c["pass"]:', "if False:"),
    ("extra side arrays refused", U, "if not set(SIDE_ARRAYS) <= set(s):", "if set(s) != set(SIDE_ARRAYS):"),
    ("missing side arrays", U, "if not set(SIDE_ARRAYS) <= set(s):", "if False:"),
    ("pin unchecked", U, 'if got != pin["sha256"]:', "if False:"),
    ("repeated JSON key", U, "if len(keys) != len(set(keys)):", "if False:"),
    ("replicas beyond N", A, "if d[\"mode\"] == \"assembly\" and s[\"replicas\"] > d[\"n_stat\"]:", "if False:"),
    ("report not needed", A, 'if m["report"] is None and d["mode"] == "assembly":', "if False:"),
    ("C-REPEAT ignored", A, 'for k in ("C-COMPLETE", "C-REPEAT"))', 'for k in ("C-COMPLETE",))'),
    ("C-COMPLETE ignored", A, 'for k in ("C-COMPLETE", "C-REPEAT"))', 'for k in ("C-REPEAT",))'),
    ("another manifest's report", A, 'if not ok or (r.get("manifest") or {}).get("sha256") != m["sha256"]:', "if not ok:"),
    ("missing members", A, 'if d["mode"] == "assembly" and want - got:', "if False:"),
    ("roster short", A, "extra = sorted(got - want) + (sorted(got - stems) if stems is not None else [])", "extra = sorted(got - want)"),
    ("roster long", A, 'if d["mode"] == "assembly" and stems is not None and stems != want:', "if False:"),
    ("members beyond N", A, "extra = sorted(got - want) + (sorted(got - stems) if stems is not None else [])",
     "extra = sorted(got - stems) if stems is not None else []"),
    ("dropped band", A, "if any(sa.DROPPED in m for m in got | (stems or set())):", "if False:"),
    ("missing key equals null", A, "if key not in m or m[key] != want", "if m.get(key) != want"),
    ("type of a value", A, " or type(m[key]) is not type(want):", ":"),
    ("estimator capacity", A, "if est != [(100, 8, s)] * 3:", "if est[:1] != [(100, 8, s)]:"),
    ("refinement seed", A, "(400, 31, s + 3):", "(400, 31, s):"),
    ("lateral inputs", A, """        need("input_npz_sha256", pin_for(pins, f"lat_{w['band']}_{w['i']}_v2.npz"))\n""", ""),
    ("weight digests", A, "if got[k] != pin_for(pins,", "if False and got[k] != pin_for(pins,"),
    ("alignment", A, 'if (m.get("alignment") or {}).get("sentinel_rows") != SENTINEL_ROWS:', "if False:"),
    ("flux universe file", A, "if w[\"band\"] == sa.FLUX and not (", "if False and not ("),
    ("replica seed", A, '        need("bootstrap_seed", w["b"])\n', ""),
    ("phi_cv unchecked", A, "    if not ok:\n        refuse(f\"{stem}: X01's", "    if False:\n        refuse(f\"{stem}: X01's"),
    ("lossy flux dtype", A, "ok = np.array_equal(phi.astype(np.float64), phi_cv) and list", "ok = list"),
    ("central flux unchecked", A, 'if minos or klass == "central":', "if minos:"),
    ("MINOS flux unchecked", A, 'if minos or klass == "central":', 'if klass == "central":'),
    ("X01 dropped", A, "            if minos:\n", "            if False:\n"),
    ("X01 endpoints swapped", A, 'u = u * scale[e["i"]][pti]', 'u = u * scale[1 - e["i"]][pti]'),
    ("X01 on every lateral", A, 'minos = klass == "lateral" and e["band"] == sa.MINOS', 'minos = klass == "lateral"'),
    ("ddof 0", A, "np.cov(X_stat, rowvar=False, ddof=1)", "np.cov(X_stat, rowvar=False, ddof=0)"),
    ("flux unweighted", A, "w if band == sa.FLUX else None)", "None)"),
    ("every band weighted", A, "w if band == sa.FLUX else None)", "w if len(rows) == w.size else np.arange(1.0, 1 + len(rows)))"),
    ("seed 42 from all replicas", A, "means = [np.mean(X_stat[:n], axis=0)]", "means = [np.mean(X_stat, axis=0)]"),
    ("seed 42 left out", A, "    means = np.array(means)\n", "    means = np.array(means[1:])\n"),
    ("last seed replica lost", A, "for b in range(1, n + 1)], axis=0)", "for b in range(1, n)], axis=0)"),
    ("normalization fraction", A, "np.outer(q * f, q * f)", "np.outer(q * f, f)"),
    ("model on another central", A, "if not np.allclose(C_abs, ref, rtol=1e-12, atol=0.0):", "if False:"),
    ("no model needed", A, 'refuse("inputs: an assembly needs C_model on its binning; cmodel is null")', "pass"),
    ("an input with two digests", A, 'if out.setdefault(e["name"], e["sha256"]) != e["sha256"]:', "if False:"),
    ("Flux weight order", A, "w = np.array([got[i] for i in sorted(got)])", "w = np.array(list(got.values()))"),
    ("overwrite", A, "or any(os.path.lexists(p) for p in (out, js)):", "or os.path.lexists(js):"),
    ("overwrite readout", A, "or any(os.path.lexists(p) for p in (out, js)):", "or os.path.lexists(out):"),
    ("path outside the root", A, 'if p.is_absolute() or ".." in p.parts or not p.parts:', "if not p.parts:"),
    ("not labelled preliminary", A, 'STATUS = "PRELIMINARY"', 'STATUS = "FINAL"'),
    ("member name unchecked", A, 'if stem == row["member"] or Path(row["product"]).name != row["member"]:', "if False:"),
    ("bare member name allowed", A, 'if stem == row["member"] or Path(', "if Path("),
    ("member under another file name", A, 'if stem == row["member"] or Path(row["product"]).name != row["member"]:',
     'if stem == row["member"]:'),
    ("a member named twice", A, "            if stem in members:\n", "            if False:\n"),
    ("one product twice", A, 'if seen.setdefault(sha, e["stem"]) != e["stem"]:', "if False:"),
    ("blocks not mirrored", A, "return {name: mirrored(C) for name, C in blocks.items()}, X_stat, means", "return blocks, X_stat, means"),
    ("upper triangle kept", A, "return np.tril(C) + np.tril(C, -1).T", "return np.triu(C) + np.triu(C, 1).T"),
    ("not symmetric or not PSD", A, "if np.linalg.eigvalsh((C + C.T) / 2).min() < -PSD_TOL * top:", "if False:"),
]


def tree(tmp: Path) -> Path:
    for f in FILES:
        (tmp / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / f, tmp / f)
    return tmp


def tests(root: Path) -> tuple[int, str]:
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "TMPDIR": str(root)}
    r = subprocess.run([sys.executable, "-I", "-B", str(root / TEST), "-f"], capture_output=True, text=True, env=env)
    lines = [x for x in r.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:", "Ran ", "OK", "FAILED"))]
    if not lines:       # the assembler refused inside setUpClass: SystemExit ends unittest without a summary
        last = (r.stderr.strip().splitlines() or [""])[-1]
        at = last.find("refused:")
        return (r.returncode if at >= 0 else CRASH), last[max(at, 0):][:200]
    return r.returncode, " | ".join(lines)


def main() -> int:
    for f in FILES[:3]:
        print(f"{hashlib.sha256((REPO / f).read_bytes()).hexdigest()}  {f}")
    with tempfile.TemporaryDirectory(prefix="v2mut-") as t:
        rc, said = tests(tree(Path(t)))
    print(f"BASELINE rc {rc}: {said}", flush=True)
    if rc:
        return 1
    wanted = sys.argv[1:]       # names to run; none means all
    if set(wanted) - {x[0] for x in MUTANTS}:
        raise SystemExit(f"no such mutant: {sorted(set(wanted) - {x[0] for x in MUTANTS})}")
    chosen = [x for x in MUTANTS if not wanted or x[0] in wanted]
    alive = 0
    for name, path, old, new in chosen:
        text = (REPO / path).read_text()
        if text.count(old) != 1:
            print(f"BAD MUTANT {name}: the pattern occurs {text.count(old)} times", flush=True)
            alive += 1
            continue
        with tempfile.TemporaryDirectory(prefix="v2mut-") as t:
            root = tree(Path(t))
            (root / path).write_text(text.replace(old, new))
            rc, said = tests(root)
        alive += rc in (0, CRASH)
        print(f"{ {0: 'SURVIVED', CRASH: 'BAD MUTANT'}.get(rc, 'KILLED')} {name}: {said}", flush=True)
    print(f"{len(chosen) - alive} of {len(chosen)} mutants run were killed")
    return 1 if alive else 0


if __name__ == "__main__":
    raise SystemExit(main())
