"""Compare the two calculations of the second part, by the limits of COMPARE-SECOND.md. Prints differences and verdicts, no value.

    compare_second.py result.json.txt second.json.txt
"""
import hashlib
import json
import re
import sys

raw = [open(p, "rb").read() for p in sys.argv[1:3]]
for name, r in zip(("first", "second"), raw, strict=True):
    print(name, hashlib.sha256(r).hexdigest())
a, b = map(json.loads, raw)
ok = True


def say(what, good, more=""):
    global ok
    ok &= bool(good)
    print("agrees " if good else "DIFFERS", what, more)


def cell(name):                        # R02 here, cell2 there
    return int(re.fullmatch(r"(?:R|cell)0*(\d+)", name)[1])


rows = {"153": (a["quantities"], b["quantities_153"], str), "sixteen": (a["cells"], b["cells_16"], cell)}
for key, (x, y, name) in rows.items():
    x, y = {name(r["name"]): r for r in x}, {name(r["name"]): r for r in y}
    n = 153 if key == "153" else 16
    say(f"{key}: names", len(x) == len(y) == n and set(x) == set(y), str(len(y)))
    for k, limit, relative in (("sigma", 1e-9, True), ("mean_pull", 1e-9, False), ("t", 1e-7, False)):
        d = max(abs(x[m][k] - y[m][k]) / (abs(x[m][k]) if relative else 1) for m in x)
        say(f"{key}: {k}", d <= limit, f"largest difference {d:.1e}, limit {limit:.0e}")
    s, t = a["sets"][key], b["set_153" if key == "153" else "set_16"]
    met = {"meets": "met", "misses": "missed"}
    verdict = lambda v: met.get(v, v)
    say(f"{key}: verdict", verdict(s["verdict"]) == verdict(t["verdict"]), "" if verdict(t["verdict"]) in met.values() else f"their word: {t['verdict']!r}")
    ids = lambda q: {name(r["name"] if isinstance(r, dict) else r) for r in q}
    say(f"{key}: names with |t| > 3", ids(s["names_with_t_above_3"]) == ids(t["abs_t_above_3"]))
    say(f"{key}: misses", ids(s["misses"]) == ids(t["misses"]))
    say(f"{key}: sentence N", isinstance(t["sentence_N"], bool) and s["sentence_N"] == t["sentence_N"])
say("outcome", a["outcome"] == b["outcome"])
for k, j in (("153", "153"), ("sixteen", "16"), ("42", "EW42")):
    s, t, name = a["for_the_text"][k], b["largest_ratio"][j], cell if k == "sixteen" else str
    r = next(t[w] for w in ("ratio", "value", "largest_ratio") if w in t)
    q = next(t[w] for w in ("name", "quantity") if w in t)
    say(f"largest ratio, {k}", abs(s["ratio"] - r) <= 1e-9 and name(s["name"]) == name(q), f"difference {abs(s['ratio'] - r):.1e}")
print("ALL AGREE" if ok else "NOT ALL AGREE")
sys.exit(not ok)
