#!/usr/bin/env python3
"""Grade of the injected W shape at 139.57 MeV, by DECLARATION.md (b83a50be...), sections 3 to 5.
usage: python3 -I -B grade_winj139.py <s.out> <sha256 of s.out>
Prints the grade as Markdown. Every number is formed again from the result files inside s.out; the job's own words are only compared."""
import hashlib, json, re, sys
from pathlib import Path
DECL = "b83a50beefa678d1f57ad8d936ecdd1c8a33e869e5a7c2120c850d635d26dc49"
NPZ = {"135": "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f", "139.57": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"}
SEEDS = (42, 52, 62, 72, 82); LIMIT = 0.20; NAMES = ["control_135", *(f"fit_139_s{s}" for s in SEEDS), "result_139"]
sha = lambda b: hashlib.sha256(b).hexdigest()
def need(ok, what):
    if not ok: raise SystemExit("STOP: " + what)
def sections(raw):
    out = {}
    for m in re.finditer(rb"^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n", raw, re.M):
        n, s, k = m[1].decode(), m[2].decode(), int(m[3]); b = raw[m.end():m.end()+k]
        need(n not in out and sha(b) == s and raw[m.end()+k:].startswith(b"\n== END " + m[1]), f"{n}: bytes or sha256"); out[n] = b
    return out
def fit(d, seed):
    """The ratio formed again from the W spectrum: one feature bin, so ratio = |unfolded/reference - 1| / injected."""
    need(d["seed"] == seed and d["feature_bins"] == [1], f"seed {seed}: seed or feature bins")
    r = d["unfolded_over_reference_W"][1] - 1
    need(abs(abs(r) - d["residual"]) < 1e-9 and abs(abs(r)/d["injected"] - d["ratio"]) < 1e-9, f"seed {seed}: ratio doesn't follow from the spectrum"); return d["ratio"], r
def grade(raw):
    f = sections(raw); need(b"FETCH-ERROR" not in raw and b"== NO " not in raw, "the fetch reports something missing")
    p = dict(reversed(l.split(None, 1)) for l in f["products.sha256"].decode().splitlines() if l.strip()); p = {Path(k.strip().lstrip("*")).name: v for k, v in p.items()}
    j = {n: json.loads(f[f"out/{n}.json"]) for n in NAMES}
    for n in NAMES: need(p.get(n + ".json") == sha(f[f"out/{n}.json"]), f"{n}: not the sum in products.sha256"); need(j[n]["declaration_sha256"] == DECL and j[n]["events_sha256"] == NPZ and j[n]["code_sha256"] == j[NAMES[0]]["code_sha256"], f"{n}: declaration, event files or code")
    c, res = j["control_135"], j["result_139"]; o = ["# W injection at 139.57 MeV: grade by the declaration", "", "PRELIMINARY. Simulation only.", "", "## 1. Control at 135 MeV (section 3)", "", "| quantity | found | declared |", "|---|---|---|"]
    u = c["untrained"]; rows = [("rows", u["rows"], 32846302), ("pseudo-data rows", u["pseudo_data_rows"], 20402537), ("mean factor", round(u["mean_factor"], 4), 1.0529), ("injected feature", round(u["feature"], 6), 0.231024), ("feature bins", u["feature_bins"], [1])]
    cr, _ = fit(c["fit"], 42); ok = all(a == b for _, a, b in rows) and abs(cr - 0.1799) <= 0.010
    o += [f"| {n} | {a} | {b} |" for n, a, b in rows] + [f"| ratio, seed 42 | {cr:.4f} (difference {cr-0.1799:+.4f}) | 0.1799 within 0.010 |", "", f"**The control {'passes' if ok else 'FAILS'}.**"]
    need(ok == c["pass"], "the job's control verdict differs")
    if not ok: return o + ["Nothing below is graded. It goes to the director."], None
    v = res["untrained"]; need(v["mean_factor"] >= 1.01, "INVALID: the injection is not real")
    for s, a in zip(SEEDS, res["fits"], strict=True): need(all(j[f"fit_139_s{s}"][k] == a[k] for k in a), f"seed {s}: the two files differ")
    R = [fit(a, s) for s, a in zip(SEEDS, res["fits"])]; q = [x for x, _ in R]; meets = q[0] < LIMIT; word = "meets its criterion" if meets else "misses its criterion"
    need(res["outcome"] == word and res["smallest_ratio"] == min(q) and res["largest_ratio"] == max(q), "the job's own verdict or range differs")
    m = res["fits"][0]; W = m["unfolded_over_reference_W"]; peak = [row[1] for row in m["unfolded_over_reference_eavail_W"]]; need(None not in peak and len(peak) == 7, "peak cells"); pc = lambda x: f"{100*(x-1):+.2f}%"
    o += ["", "## 2. The rule at 139.57 MeV (section 4)", "", f"Mean factor {v['mean_factor']:.4f} (at least 1.01), injected feature {v['feature']:.6f} in W bin {v['feature_bins']}.", "", "| seed | ratio | peak bin, unfolded over truth |", "|---|---|---|"]
    o += [f"| {s}{' (decides)' if s == 42 else ''} | {a:.4f} | {100*b:+.2f}% |" for s, (a, b) in zip(SEEDS, R)] + ["", f"**W {word}:** ratio {q[0]:.4f} for seed 42, limit {LIMIT:.2f}. Five seeds: {min(q):.4f} to {max(q):.4f}.", "", "## 3. Printed without a rule, seed 42", ""]
    o += ["- W spectrum, unfolded over truth, six bins: " + ", ".join(map(pc, W)), "- (E_avail, W) cells with W 1.1 to 1.4 GeV, E_avail upward: " + ", ".join(map(pc, peak)) + f". Range {pc(min(peak))} to {pc(max(peak))}.", f"- Allowed in the peak bin: {100*LIMIT*m['injected']:.2f}%. Control, same bin: {pc(c['fit']['unfolded_over_reference_W'][1])}; same cells: " + ", ".join(pc(r[1]) for r in c["fit"]["unfolded_over_reference_eavail_W"])]
    o += ["- The same cells, all five seeds: " + "; ".join(f"{s}: {pc(min(r[1] for r in a['unfolded_over_reference_eavail_W']))} to {pc(max(r[1] for r in a['unfolded_over_reference_eavail_W']))}" for s, a in zip(SEEDS, res["fits"]))]
    return o, meets
if __name__ == "__main__":
    need(len(sys.argv) == 3, "usage"); raw = Path(sys.argv[1]).read_bytes(); need(sha(raw) == sys.argv[2], "sha256 of the file")
    print("\n".join(grade(raw)[0] + ["", f"Input sha256 {sys.argv[2]}; program sha256 {sha(Path(__file__).read_bytes())}."]))
