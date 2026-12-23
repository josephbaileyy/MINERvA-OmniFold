"""Mutation run of the version-2 projection: each mutant is one change in a temporary copy of a module, run against
tests/test_v2_projection.py.

    python3 mutants_v2_projection.py [PART OF | NAME]      # 1 3: the first third; NAME: the mutants whose name holds it

A mutant counts as killed only when the tests ran and one failed: a run that reaches the time limit is a BAD MUTANT.
Exit 0: the baseline passes and every mutant of the part was killed."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[7]
ND = REPO / "nd-unfolding"
P, C, F, U, A = "v2_projection.py", "v2_projection_compare.py", "v2_projection_figure.py", "v2_union_cells.py", "v2_s1_assemble.py"
TEST, LIMIT = "test_v2_projection.py", 600
MUTANTS = [
    # the director's: a weight-only universe whose union histogram was summed from per-event weights with completeness 1
    ("universe summed over events with completeness 1", U, 'if not c["pass"]:\n        refuse(f"{name}: C-UNION', 'if False:\n        refuse(f"{name}: C-UNION'),
    ("another member's per-event weights are summed", P, 'if m.get("product_identity_sha256") != side_meta["product_identity_sha256"]:', "if False:"),
    # events
    ("last bin edge open", P, "    i[x == e[-1]] = e.size - 2\n", ""),
    ("bins closed above", P, 'side="right") - 1\n    i[x', 'side="left") - 1\n    i[x'),
    ("flux of a neighbouring bin", P, "phi, np.float64)[i] *", "phi, np.float64)[np.maximum(i - 1, 0)] *"),
    ("cm2 per m2", P, "CM2 = 1.0e4", "CM2 = 1.0"),
    ("exposure left out", P, "[i] * nucleons * pot)", "[i] * nucleons)"),
    ("completeness ignored", P, "* factor / completeness", "* factor"),
    ("selection ignored", P, "(cell >= 0) & select", "(cell >= 0)"),
    ("added events left out of f_B", P, '"all": event_sums(cell, w, factor)', '"all": event_sums(cell, w, factor, on_grid)'),
    ("prior is the unfolded weight", P, 'event_sums(cell, t["w_prior"], factor)', "event_sums(cell, w, factor)"),
    ("events the declaration does not cover", P, "if other or np.any(on_grid & undefined):", "if False:"),
    ("undefined event on the grid", P, "if other or np.any(on_grid & undefined):", "if other:"),
    ("negative weights", P, " or np.any(w < 0):", ":"),
    ("unreported corner in the sums", P, "    m[inside] = full[inside]\n", "    m[:] = full\n"),
    # replay
    ("replay: left-out share", P, "event_sums(cell, wu, 1.0, ~inside)", "event_sums(cell, wu, 1.0, inside)"),
    ("replay: bins not divided by area", P, "good, comp) / AREA", "good, comp)"),
    ("replay: values not compared", P, "bool(a <= 1e-9 and b <= 1e-9)", "bool(b <= 1e-9)"),
    ("replay: shares not compared", P, "bool(a <= 1e-9 and b <= 1e-9)", "bool(a <= 1e-9)"),
    ("replay: bins unchecked", P, """if cells != uc.v2_proj_binnings()["M205"]["reported"] or set(rec["dropped"]) != set(rec["values"]):""", "if False:"),
    # empty bins
    ("empty: restriction ignored", P, 'if b["restrict"] is not None:\n            r = grid_cell', "if False:\n            r = grid_cell"),
    ("empty: list not written", P, '        if lists[name]:\n            d["empty"] = lists[name]\n', ""),
    ("empty: another table's list", P, '"v2-projection-empty/1", DECLARATION, PINS["table"]) or', '"v2-projection-empty/1", DECLARATION, e.get("table_sha256")) or'),
    ("empty: another declaration's list", P, '"v2-projection-empty/1", DECLARATION, PINS["table"]) or', '"v2-projection-empty/1", e.get("declaration_sha256"), PINS["table"]) or'),
    ("empty: file and list differ", P, 'd.get("empty", []) != row["empty"] or', "False or"),
    ("empty: file of another binning", P, "if b.name != name or", "if"),
    ("empty: an empty bin with a value", P, "if np.any(whole[cells] != 0):", "if False:"),
    ("empty: blank bins kept", P, "filled = g_all > 0", "filled = g_all >= 0"),
    # gates
    ("GO line anywhere in the text", P, "if GO_LINE not in [ln.strip() for ln in raw.decode(\"utf-8\", \"replace\").splitlines()]:", "if GO_LINE.encode() not in raw:"),
    ("limits: max() again", P, "    return all(v <= limit for v in values)\n", "    return max(values) <= limit\n"),
    ("a value that is not finite stops controls.json", P, "\"controls\": finite(controls), ", "\"controls\": controls, "),
    ("projection.json may hold a value that is not finite", P, "allow_nan=False) + ", "allow_nan=True) + "),
    ("control 2: a value that is not a number", P, " or not np.all(np.isfinite(C)) or not np.all(np.isfinite(ref)):\n        return float(\"inf\")\n    return float(np.max(np.abs(C - ref)", ":\n        return float(\"inf\")\n    return float(np.max(np.abs(C - ref)"),
    ("GO need not be committed", P, "    if committed(base / pin[\"path\"]) != raw:\n", "    if False:\n"),
    ("any number of replicas", P, "    if d_asm[\"n_stat\"] != N_STAT and STATUS != MADE_UP:\n", "    if False:\n"),
    ("half the declared replicas", P, "N_STAT = 2000 ", "N_STAT = 1000 "),
    ("the program's own status is the made-up one", P, "STATUS = \"PRELIMINARY\" ", "STATUS = \"MADE-UP NUMBERS\" "),
    ("number of replicas not written", P, "\"n_stat\": d_asm[\"n_stat\"], ", ""),
    ("each block: without the muon scale", P, "{b: (s * np.sqrt(np.diag(m)[a])).tolist() for b, m in", "{b: np.sqrt(np.diag(m)[a]).tolist() for b, m in"),
    ("each block: the groups again", P, "for b, m in blocks.items()},\n", "for b, m in ((n, sum(blocks[x] for x in names)) for n, names in groups.items())},\n"),
    ("replay need not have passed", P, '("v2-projection-replay/1", True, code_digests())', '("v2-projection-replay/1", r.get("pass"), code_digests())'),
    ("replay by other code", P, '("v2-projection-replay/1", True, code_digests())', '("v2-projection-replay/1", True, r.get("code_sha256"))'),
    ("another ruling", P, 'if d["completeness_ruling"]["sha256"] != RULING:', "if False:"),
    ("values written after a failure", P, "    if not failed:\n        buf", "    if True:\n        buf"),
    ("failure exits 0", P, "return (3 if failed else 0)", "return (0)"),
    # inputs
    ("another central", P, 'if central["side_sha256"] != PINS["central_union"]:', "if False:"),
    ("truths: all periods from the central's input", P, 'PINS["input_npz_periods_all"] if P == "ALL"', 'PINS["input_npz"] if P == "ALL"'),
    ("truths: all periods, another pin", P, '"input_npz_periods_all": "68635d04', '"input_npz_periods_all": "78635d04'),
    ("another input npz", P, '("assembly", "139", PINS["input_npz"])', '("assembly", "139", d_asm["input_npz_sha256"])'),
    ("members the assembly did not read", P, 'if used != asm_meta["members_sha256"]:', "if False:"),
    ("assembly of another inputs file", P, '("v2-s1-assembly/1", d["assembly"]["inputs"]["sha256"])', '("v2-s1-assembly/1", asm_meta.get("inputs_file_sha256"))'),
    ("C_resp of another assembly", P, 'd["inputs"]["sha256"], asm_sha, d["npz"]["sha256"])', 'd["inputs"]["sha256"], said[3], d["npz"]["sha256"])'),
    ("C_resp's matrix unnamed", P, 'd["inputs"]["sha256"], asm_sha, d["npz"]["sha256"])', 'd["inputs"]["sha256"], asm_sha, said[4])'),
    ("run periods of another assembly", P, '(d["inputs"]["sha256"], asm_sha, cresp_sha)', '(d["inputs"]["sha256"], said.get("source_assembly"), cresp_sha)'),
    ("run periods of another C_resp", P, '(d["inputs"]["sha256"], asm_sha, cresp_sha)', '(d["inputs"]["sha256"], asm_sha, said.get("cresp"))'),
    ("another period central", P, ' or m["product_sha256"] != said["unfolds"][P]["None"]:', ":"),
    ("C_model verdict missing", P, 'if verdict not in ("PASS", "FAIL", "NOT_POWERED") or made', "if made"),
    ("C_model of other unfolds", P, " or made != {v: p for v, (p, _) in MODELS.items()}:", ":"),
    ("histograms of another run", P, 'if rep.get("tar_sha256") != d["histograms"]["sha256"]:', "if False:"),
    ("truth not the report's", P, """if (rep.get("truths") or {}).get(P, {}).get("union_sha256") != d[P]["sha256"]:""", "if False:"),
    ("truth of another period", P, '(common.SCHEMA_UNION, "139", P, npz)', '(common.SCHEMA_UNION, "139", m.get("period"), m.get("input_npz_sha256"))'),
    ("truth on other edges", P, 'if not all(np.array_equal(a[f"union_edges_{k}"], e) for k, e in enumerate(uc.UNION_EDGES)):', "if False:"),
    ("truth split from another truth", P, """if m.get("product_sha256") != said["truths"][P] or""", "if"),
    ("truth does not re-sum", P, 'if not c["pass"]:', "if False:"),
    ("truth zero in a filled bin", P, 'if not all(np.all(v > 0) for v in (*truth_x.values(), model_x["tune_v1"])):', "if False:"),
    # the blocks
    ("C_model: additive", P, 'model_x[v] / model_x["tune_v1"] - 1.0', '(model_x[v] - model_x["tune_v1"]) / g'),
    ("C_model: a model left out", P, 'VERTICES = ("genie_mec", "nuwro", "gibuu")', 'VERTICES = ("genie_mec", "nuwro")'),
    ("C_resp: one-sided", P, 'np.array([cresp_x[f"{s}_m1"], cresp_x[f"{s}_p1"]])', 'np.array([x[va.CENTRAL], cresp_x[f"{s}_p1"]])'),
    ("run periods: truth not divided out", P, "{P: per_x[P] / truth_x[P] for P in vp.PER}", "{P: per_x[P] for P in vp.PER}"),
    ("run periods: relative block", P, 'blocks["C_PL5D"] = C_rel * gg', 'blocks["C_PL5D"] = C_rel * g[0] ** 2'),
    ("inflation: by the bin's own total", P, "return out / np.bincount(r[r >= 0], weights=content[r >= 0], minlength=cells16.n)",
     "return out / np.maximum(out.sum(axis=1, keepdims=True), 1e-300)"),
    ("inflation left out of the total", P, "    total = sum(blocks.values())\n", '    total = sum(v for k, v in blocks.items() if k != "inflation")\n'),
    ("V not scaled to f_B", P, "V[k] = total[at_of[k], at_of[k]] * np.outer(s, s)", "V[k] = total[at_of[k], at_of[k]]"),
    ("V scaled once", P, "V[k] = total[at_of[k], at_of[k]] * np.outer(s, s)", "V[k] = total[at_of[k], at_of[k]] * np.sqrt(np.outer(s, s))"),
    ("statistical block not scaled", P, """blocks["C_stat"][a205, a205] * np.outer(scale["M205"], scale["M205"])""", 'blocks["C_stat"][a205, a205]'),
    ("replicas not scaled", P, """X_stat[:, a205] * scale["M205"]""", "X_stat[:, a205]"),
    ("block uncertainties not scaled", P, "(s * np.sqrt(sum(", "(np.sqrt(sum("),
    ("left-out share: union histogram over events", P, 'float(ev["added"].sum() / ev["all"].sum())', '1 - float(content.sum() / ev["all"].sum())'),
    ("left-out share by subtraction", P, 'float(ev["added"].sum() / ev["all"].sum())', '1 - float(ev["on_grid"].sum() / ev["all"].sum())'),
    ("added share by subtraction", P, "(added[k] / f[k])", "(1 - on_grid[k] / f[k])"),
    ("added share against g_B", P, "(added[k] / f[k])", "(added[k] / on_grid[k])"),
    # the prior and the neighbours in the hadronic binnings
    ("hadronic prior: 205 bins' events only", P, "    use = (cell >= 0) & on_grid ", '    use = np.isin(cell, uc.v2_proj_binnings()["M205"]["reported"]) & on_grid '),
    ("hadronic prior: added events counted", P, "    use = (cell >= 0) & on_grid ", "    use = (cell >= 0) "),
    ("hadronic prior: unfolded weights", P, 'prior = (np.asarray(t["w_prior"], np.float64) * factor)[use]', "prior = (np.asarray(w, np.float64) * factor)[use]"),
    ("hadronic prior: no factor", P, 'prior = (np.asarray(t["w_prior"], np.float64) * factor)[use]', 'prior = np.asarray(t["w_prior"], np.float64)[use]'),
    ("prior ratio: uncertainty not divided", P, "ratio_to_prior_sigma=(sig / prior[k]).tolist()", "ratio_to_prior_sigma=(sig / f[k]).tolist()"),
    ("neighbours: rows joined at their ends", P, "if k[a] + 1 < shape[a]:", "if True:"),
    ("neighbours: one axis only", P, "for a in range(len(shape)):", "for a in range(len(shape) - 1, len(shape)):"),
    ("neighbours: covariance, not correlation", P, "/ (s[at[a]] * s[at[b]])", "/ s[at[a]] ** 2"),
    ("neighbours: mean", P, "float(np.median(rho)) if rho", "float(np.mean(rho)) if rho"),
    # controls
    ("control 2: blocks unchecked", P, "within(1e-10, f16, *two.values()) and", "within(1e-10, f16) and"),
    ("control 2: total unchecked", P, '    two["total"] = scaled_max(tot16, infl[fv.REPORTED_F], tot16)\n', ""),
    ("control 2: C_e unchecked", P, """    two["C_e of the inflation file"] = scaled_max(infl["C_e"], asm["C_e"], tot16)\n""", ""),
    ("control 3 off", P, '"3": three <= 1e-3 and bool(big.any())', '"3": bool(big.any())'),
    ("control 3 with the added events", P, 'three = rel_max(on_grid["M205"][big]', 'three = rel_max(f["M205"][big]'),
    ("control 4: limit", P, "C_LIMIT = 1e-3", "C_LIMIT = 1.1e-3"),
    ("control 4: PB's cells for every period", P, 'PB_CELLS if k == "period_PB" and pb_input == PB_INPUT else {}', 'PB_CELLS if k.startswith("period_") and pb_input == PB_INPUT else {}'),
    ("control 4: PB's cells at any input", P, 'k == "period_PB" and pb_input == PB_INPUT else', 'k == "period_PB" else'),
    ("control 4: PB's cells at any value", P, "if off[c] > allowed.get(c, 0) * (1 + 1e-12)]", "if c not in allowed]"),
    ("control 4: a class may be missing", P, """            out["failed"][k] = "not measured"\n""", ""),
    ("control 4: weight without a denominator", P, "if np.any((d <= 0) & (w != 0)):", "if False:"),
    ("control 4: low values pass", P, "off = np.abs(np.divide(w, d, out=np.ones(w.shape), where=d > 0) - 1)", "off = np.divide(w, d, out=np.ones(w.shape), where=d > 0) - 1"),
    ("control 5: sums unchecked", P, "\"5\": within(1e-12, *five.values()) and ", "\"5\": "),
    ("control 7: asymmetry", P, "if np.abs(C - C.T).max() > 1e-12 * np.abs(C).max():", "if False:"),
    ("control 7: negative eigenvalue", P, "    if e.min() < -1e-12 * e.max(): ", "    if e.min() < -1e-1 * e.max(): "),
    ("control 7: an eigenvalue in the text", P, "eigenvalue {e.min() / e.max():.1e} of the largest", "eigenvalue {e.min():.1e} of {e.max():.1e}"),
    ("control 7: not finite", P, "    if not np.all(np.isfinite(C)):\n        return \"not finite\"\n", ""),
    ("a seed that changes something", P, "same_seed = bool(np.all(seed_means == seed_means[0]))", "same_seed = bool(np.allclose(seed_means, seed_means[0], rtol=1e-6, atol=0))"),
    ("zero reference accepts a value", P, " or np.any(a[~nz]):", ":"),
    # the comparisons
    ("a committed file may differ from its commit", P, "    if head != raw:\n", "    if False:\n"),
    ("compare: controls need not be committed", C, "raw = committed(folder / \"controls.json\")", "raw = (folder / \"controls.json\").read_bytes()"),
    ("compare: a made-up projection passes as preliminary", C, "    if c.get(\"status\") != pj.STATUS:\n", "    if False:\n"),
    ("compare: failed controls", C, '("v2-projection-controls/1", True, [])', '("v2-projection-controls/1", c.get("pass"), c.get("failed"))'),
    ("compare: one failed control", C, """            or not all(v.get("pass") is True for v in c["controls"].values()):""", "            or False:"),
    ("compare: other code", C, 'if c["code_sha256"] != pj.code_digests():', "if False:"),
    ("compare: run twice", C, "    if pj.os.path.lexists(out):\n        refuse(f\"{out} exists: each comparison is run once\")\n", ""),
    ("compare: seven iterations", C, "IBU_ITERATIONS = 10", "IBU_ITERATIONS = 7"),
    ("compare: MINERvA's transposed", C, "h.values(flow=False), float).T.ravel()", "h.values(flow=False), float).ravel()"),
    ("compare: densities", C, 'return {"x": x * pj.AREA,', 'return {"x": x,'),
    ("compare: low-recoil cell areas", C, "A[i, j] = (e1 - e0) * (p1 - p0)", "A[i, j] = (e1 - e0)"),
    ("shape: covariance only divided", C, "J = ((np.eye(x.size) - np.outer(y, np.ones(x.size))) / x.sum())[keep]", "J = (np.eye(x.size) / x.sum())[keep]"),
    ("shape: first bin dropped", C, "drop = int(np.argmax(f))", "drop = 0"),
    ("shape: covariance at our values", C, "ym, Cm = shape(m, Vm, drop)", "ym, Cm = shape(m, Vm, drop)[0], shape(f, Vm, drop)[1]"),
    ("shape: seed", C, "SEED, DRAWS, MIN_EIGEN, MAX_CHANGE = 20261222,", "SEED, DRAWS, MIN_EIGEN, MAX_CHANGE = 20261223,"),
    ("shape: eigenvalue condition", C, "    if ratio < MIN_EIGEN:\n        return out\n", ""),
    ("shape: half-replica condition", C, "if max(map(abs, change)) <= MAX_CHANGE:", "if True:"),
    ("shape: halves at the full rho", C, "+ rest) / r_half for X", "+ rest) / r_all for X"),
    ("shape: calibration multiplied", C, "whole = chi2(d, C) / r_all", "whole = chi2(d, C) * r_all"),
    ("shape: rest without the statistical part", C, "+ rest) for _ in range(draws)]", ") for _ in range(draws)]"),
    ("agreement: integral", C, "abs(a) <= 0.005", "a <= 0.005"),
    ("agreement: eleven bins", C, "int(b.sum()) <= 10", "int(b.sum()) <= 20"),
    ("agreement: two sigma", C, '"c": not c.any()', '"c": True'),
    ("closer: reversed", C, "np.abs(f - m) < np.abs(f - prior)", "np.abs(f - m) > np.abs(f - prior)"),
    ("low E_avail: numerator's error only", C, "g = (low - s) / f.sum()", "g = low / f.sum()"),
    ("quadrants: ranges", C, '"pT<0.7, p||>4.5": ((0.0, 0.7), (4.5, 60.0), range(4, 8))', '"pT<0.7, p||>4.5": ((0.0, 0.7), (4.5, 60.0), range(8, 12))'),
    ("four results: IBU and 2D swapped", C, """"separate_2d": (er[cells] / m).tolist(), "ibu_2d": (ibu[cells] / m).tolist()""", """"separate_2d": (ibu[cells] / m).tolist(), "ibu_2d": (er[cells] / m).tolist()"""),
    # after the outside review: the replay's record, the committed inputs files, the normalization, the table and the lists
    ("replay record: bins", P, '(r.get("bins"), r.get("inputs_sha256")) != (205, ', '(205, r.get("inputs_sha256")) != (205, '),
    ("replay record: files", P, '(r.get("bins"), r.get("inputs_sha256")) != (205, {**V1, **{p: s for p, s in V1_RECORDS.values()}})', 'r.get("bins") != 205'),
    ("replay record: numbers unchecked", P, 'if type(r.get(k)) is not float or not 0 <= r[k] <= 1e-9:', "if False:"),
    ("replay record: any type", P, "if type(r.get(k)) is not float or not", "if not"),
    ("replay record: shares unchecked", P, 'for k in ("values_max_rel", "dropped_share_max_abs"):', 'for k in ("values_max_rel",):'),
    ("inputs file need not be committed", P, 'committed_pin({"path": str(inputs), "sha256": expect_sha256}', 'pinned_bytes({"path": str(inputs), "sha256": expect_sha256}'),
    ("the assembly's inputs file need not be committed", P, 'committed_pin(d["assembly"]["inputs"]', 'pinned_bytes(d["assembly"]["inputs"]'),
    ("any normalization", P, 'if d_asm["normalization_fraction"] != NORMALIZATION:', "if False:"),
    ("another normalization", P, "NORMALIZATION = 0.014 ", "NORMALIZATION = 0.02 "),
    ("empty: lists not the table's", P, 'if empty_bins(read_table(base / d["central"]["table"])) != lists["empty"]:', "if False:"),
    ("table: a column of another length", P, 'if k not in t or t[k].shape != t["entry"].shape:', "if k not in t:"),
    ("table: values that are not finite", P, "        if not np.all(np.isfinite(t[k])):\n", "        if False:\n"),
    ("table: the prior weights may be not finite", P, 'for k in ("truth_pt", "truth_pz", "w_prior"):', 'for k in ("truth_pt", "truth_pz"):'),
    ("another central input npz pin", P, '"input_npz": "3fcf34c2', '"input_npz": "0fcf34c2'),
    ("control 2: f unchecked", P, "within(1e-10, f16, *two.values()) and", "within(1e-10, *two.values()) and"),
    ("control 5: unreported bins unchecked", P, "within(1e-9, abs(corner), *five_h.values())", "within(1e-9, *five_h.values())"),
    ("control 5: hadronic sums unchecked", P, "within(1e-9, abs(corner), *five_h.values())", "within(1e-9, abs(corner))"),
    ("C_model refused unless its control passes", P, 'if verdict not in ("PASS", "FAIL", "NOT_POWERED") or', 'if verdict != "PASS" or'),
    ("C_model changed by its label", P, 'blocks["C_model"] = S.T @ S * gg', 'blocks["C_model"] = S.T @ S * gg * (1 if verdict == "PASS" else 1 + 1e-11)'),
    ("compare: a control may be missing", C, 'if sorted(c["controls"]) != CONTROLS:', "if not set(c[\"controls\"]) <= set(CONTROLS):"),
    ("compare: a control may be added", C, 'if sorted(c["controls"]) != CONTROLS:', "if not set(c[\"controls\"]) >= set(CONTROLS):"),
    ("compare: projection.json at any digest", C, """pinned_bytes({"path": "projection.json", "sha256": c["outputs_sha256"].get("projection.json")}, folder,
                                 "projection.json")""", '(folder / "projection.json").read_bytes()'),
    ("compare: projection.json's own status", C, '("v2-projection/1", pj.STATUS, c["inputs_file_sha256"])', '("v2-projection/1", p.get("status"), c["inputs_file_sha256"])'),
    ("compare: projection.json of other inputs", C, '("v2-projection/1", pj.STATUS, c["inputs_file_sha256"])', '("v2-projection/1", pj.STATUS, p.get("inputs_file_sha256"))'),
    ("compare: projection.json's schema", C, '("v2-projection/1", pj.STATUS, c["inputs_file_sha256"])', '(p.get("schema"), pj.STATUS, c["inputs_file_sha256"])'),
    ("compare: spread over n", C, "float(p.std(ddof=1))", "float(p.std())"),
    ("low recoil: our uncertainty as MINERvA's", C, "(np.sqrt(np.diag(Vlr))[at] / lr[at])", '(np.sqrt(np.diag(a["LR/V"])) / lr[at])'),
    ("low recoil: a combined chi2", C, '"note": "no combined chi2"}', '"note": "no combined chi2", "chi2": 1.0}'),
    # the figure
    ("figure: bars on the separate result", F, 'if k == "projection":\n                ax.errorbar', 'if k != "ibu_2d":\n                ax.errorbar'),
    ("figure: bars are MINERvA's", F, 'yerr=r["projection_sigma"][at]', 'yerr=r["minerva_sigma"][at]'),
    ("figure: another number of iterations", F, """d.get("ratios_to"), d.get("ibu_iterations")) != ("v2-projection-four-results/1", "6a", "MINERvA's result", 10)""",
     """d.get("ratios_to")) != ("v2-projection-four-results/1", "6a", "MINERvA's result")"""),
    ("figure: bins out of order", F, "cells != sorted(set(cells)) or", "False or"),
    ("figure: points outside the panel", F, "ax.set_ylim(centres.min() - pad, centres.max() + 3 * pad)", "ax.set_ylim(0.95, 1.05)"),
    ("figure: not labelled preliminary", F, 'title=r["status"]', 'title=""'),
    ("figure: no bin hatched", F, "fig, files = draw(r, thin_bins()), {}", "fig, files = draw(r, []), {}"),
    ("figure: hatched one bin to the right", F, "ax.axvspan(c % 16, c % 16 + 1,", "ax.axvspan(c % 16 + 1, c % 16 + 2,"),
    ("figure: hatched in every panel", F, "for c in (c for c in thin if c // 16 == i):", "for c in thin:"),
    ("figure: hatching over the results", F, "lw=0, zorder=1.5)", "lw=0, zorder=9)"),
    ("figure: limit includes 100", F, "if 0 < k < 100]", "if 0 < k <= 100]"),
    ("figure: an empty bin hatched", F, "if 0 < k < 100]", "if k < 100]"),
    ("figure: counts of another table", F, '("v2-projection-bin-counts/1", pj.PINS["table"])', '("v2-projection-bin-counts/1", d.get("table_sha256"))'),
    ("figure: counts on other bins", F, " or [int(c) for c in n] != CELLS:", ":"),
    ("figure: counts at any digest", F, 'pinned_bytes(COUNTS, _ND.parent, "the count of simulated events")', '(_ND.parent / COUNTS["path"]).read_bytes()'),
    ("figure: caption without the hatched bin", F, "so our three results there are poorly\ndetermined.", "so our projected value there is poorly\ndetermined."),
]


def tests(module: str, text: str) -> tuple[int, str]:
    """The test file, run in a tree of links whose only real copy is the changed module."""
    with tempfile.TemporaryDirectory(prefix="v2mut-") as t:
        root = Path(t) / "repo"
        nd = root / "nd-unfolding"
        nd.mkdir(parents=True)
        for p in REPO.iterdir():
            if p.name not in ("nd-unfolding", ".git"):
                (root / p.name).symlink_to(p)
        for p in ND.iterdir():
            if p.name not in ("tests", "ensemble") and p.suffix != ".py":
                (nd / p.name).symlink_to(p)
            elif p.suffix == ".py":
                shutil.copy(p, nd / p.name)
        shutil.copytree(ND / "tests", nd / "tests", ignore=lambda d, names: [n for n in names if not n.endswith(".py")])
        shutil.copytree(ND / "ensemble", nd / "ensemble")
        (nd / module).write_text(text)
        env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "TMPDIR": t}
        try:
            r = subprocess.run([sys.executable, "-I", "-B", str(nd / "tests" / TEST), "-f"], capture_output=True, text=True, env=env, timeout=LIMIT)
        except subprocess.TimeoutExpired:
            return 99, f"no result after {LIMIT} s"
    said = [x for x in r.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:", "Ran ", "OK", "FAILED"))]
    return (r.returncode if said else 99), " | ".join(said) or r.stderr[-200:]


def main() -> int:
    part, of = map(int, sys.argv[1:3]) if len(sys.argv) == 3 else (1, 1)
    alive = 0
    for f in (*(ND / m for m in (P, C, F, U, A)), ND / "tests" / TEST):
        print(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  nd-unfolding/{f.relative_to(ND)}")
    rc, said = tests(P, (ND / P).read_text())
    print(f"BASELINE rc {rc}: {said}", flush=True)
    if rc:
        return 1
    chosen = [x for x in MUTANTS if len(sys.argv) != 2 or sys.argv[1] in x[0]][part - 1::of]
    if not chosen:
        raise SystemExit("no such mutant")
    for name, module, old, new in chosen:
        text = (ND / module).read_text()
        if text.count(old) != 1:
            alive += 1
            print(f"BAD MUTANT {name}: the pattern occurs {text.count(old)} times", flush=True)
            continue
        rc, said = tests(module, text.replace(old, new))
        alive += rc in (0, 99)
        print(f"{ {0: 'SURVIVED', 99: 'BAD MUTANT'}.get(rc, 'KILLED')} {name}: {said}", flush=True)
    print(f"part {part} of {of}: {len(chosen) - alive} of {len(chosen)} mutants killed")
    return 1 if alive else 0


if __name__ == "__main__":
    raise SystemExit(main())
