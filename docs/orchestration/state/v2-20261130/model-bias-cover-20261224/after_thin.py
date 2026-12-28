"""After the result: (E_avail, q3) without the three thin bins of make_values_projection.py's THIN (39, 87 and 36 simulated events)."""
import json
j = json.load(open("spectra-1.json"))["sets"]["J-Eav-q3"]; THIN = {"eavail2/q30", "eavail3/q31", "eavail4/q33"}
assert THIN <= set(j["labels"]); keep = [i for i, l in enumerate(j["labels"]) if l not in THIN]; n = len(keep)
for k, t in j["truths"].items():
    q = [abs(t["e"][i])/j["sigma"][i] for i in keep]; a, b = sum(x > 1 for x in q), sum(x > 2 for x in q)
    print(f"{k:14s} {a:2d} {b:2d} of {n}, largest {max(q):.2f}, reading with the declared limits {'covered' if a == 0 else 'normal' if a <= 10 and b <= 1 else 'NOT'}, limits for {n} bins: {int(.32*n)}, {int(.05*n)}")
