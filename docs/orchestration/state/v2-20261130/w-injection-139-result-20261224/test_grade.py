"""Made-up results only. usage: python3 -I -B test_grade.py"""
import copy, importlib.util, json
from pathlib import Path
s = importlib.util.spec_from_file_location("g", Path(__file__).parent/"grade_winj139.py"); g = importlib.util.module_from_spec(s); s.loader.exec_module(g)
H = {"declaration_sha256": g.DECL, "events_sha256": g.NPZ, "code_sha256": {"a": "b"}}
def one(seed, ratio, inj=.231024):
    r = ratio*inj; return {"seed": seed, "ratio": ratio, "injected": inj, "residual": r, "feature_bins": [1], "unfolded_over_reference_W": [1, 1-r, 1, 1, 1, 1], "unfolded_over_reference_eavail_W": [[1, 1-r*(1+k/10), 1, 1, 1, 1] for k in range(7)], "seconds": 1}
def make(ctrl=.1810, rs=(.17, .18, .19, .16, .15), rows=32846302, edit=None):
    U = {"rows": rows, "pseudo_data_rows": 20402537, "mean_factor": 1.05288, "feature": .2310241, "feature_bins": [1]}; ok = rows == 32846302 and abs(ctrl-.1799) <= .01
    F = [one(s, r) for s, r in zip(g.SEEDS, rs)]; j = {"control_135": H | {"untrained": U, "fit": one(42, ctrl), "pass": ok}}
    j |= {f"fit_139_s{f['seed']}": H | f for f in F}; j["result_139"] = H | {"untrained": U, "fits": F, "outcome": "meets its criterion" if rs[0] < .2 else "misses its criterion", "smallest_ratio": min(rs), "largest_ratio": max(rs)}
    j = copy.deepcopy(j)
    if edit: edit(j)
    f = {f"out/{n}.json": (json.dumps(v, indent=1)+"\n").encode() for n, v in j.items()}; f = {"products.sha256": "".join(f"{g.sha(b)}  out/{n[4:]}\n" for n, b in f.items()).encode()} | f
    return b"host=x\n" + b"".join(b"== FILE %s sha256=%s bytes=%d\n%s\n== END %s\n" % (n.encode(), g.sha(b).encode(), len(b), b, n.encode()) for n, b in f.items()) + b"end rc=0\n"
def stops(raw):
    try: g.grade(raw)
    except SystemExit: return True
    return False
t, m = g.grade(make()); assert m and "meets its criterion" in "\n".join(t) and "passes" in "\n".join(t)
t, m = g.grade(make(rs=(.2001, .1, .1, .1, .1))); assert m is False and "misses" in "\n".join(t)
t, m = g.grade(make(rs=(.2, .1, .1, .1, .1))); assert m is False                    # the limit itself misses
for c in (.1898, .1700): assert g.grade(make(ctrl=c))[1] is True
for kw in (dict(ctrl=.1901), dict(ctrl=.1697), dict(rows=1)): t, m = g.grade(make(**kw)); assert m is None and "FAILS" in "\n".join(t) and "139.57 MeV (section 4)" not in "\n".join(t)
bad = [lambda j: j["result_139"].update(outcome="misses its criterion"), lambda j: j["fit_139_s42"].update(ratio=.1), lambda j: j["result_139"]["fits"][0].update(ratio=.1), lambda j: j["control_135"].update({"pass": False}), lambda j: j["fit_139_s52"].update(declaration_sha256="0"), lambda j: j["result_139"].update(largest_ratio=.9), lambda j: j["result_139"]["untrained"].update(mean_factor=1.0), lambda j: j["result_139"]["fits"].reverse()]
assert all(stops(make(edit=e)) for e in bad); r = make(); assert stops(r.replace(b'"seconds": 1', b'"seconds": 2', 1)) and stops(r + b"FETCH-ERROR x\n") and stops(r + b"== NO FILE y\n")
print("all pass:", 2+1+2+3+len(bad)+3, "cases")
