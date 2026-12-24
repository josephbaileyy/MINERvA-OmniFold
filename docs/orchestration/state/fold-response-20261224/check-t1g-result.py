# second reading of science's after_c.py from the printed numbers only (read-c-1.json)
import json, math
r = json.load(open("/home/agent/director-tools/hub/science/t1g/read-c-1.json")); L = r["limits L"]; r = r["every response alone, no reading"]
S = ("proton", "meson", "em", "other"); C = [k for k in r["A_zero"] if k.startswith("misfit")][0]
for k in L:
    X0 = r["A_zero"]["X"][k]; g = lambda n: r[n]["X"][k]
    print(f"== {k}: X0 {X0}, L {L[k]}")
    lin = quad = dmin = 0; allK = []
    for s in S + ("xtalk",):
        u, d = g(f"A_{s}_p1"), g(f"A_{s}_m1"); off = X0 - (u + d) / 2; lo = ((u - d) / 4) ** 2 / X0; allK.append(off)
        print(f"  T1j {s:7s} up-down {u-d:8.1f}  X0-average {off:7.1f}  smallest possible X(D) {lo:6.1f}" + ("" if s == "xtalk" else f" | B4 largest possible X(D) {((math.sqrt(g(f'B4_{s}_p1'))+math.sqrt(g(f'B4_{s}_m1')))/2)**2:5.1f}"))
        if s != "xtalk":
            lin += abs(u - d)
            # largest gain over |z|<=2 of |z||u-d|/2 + z^2*(off) (K scaled with z^2, own |D|^2, |K|^2 terms left out)
            quad += max(z * abs(u - d) / 2 + z * z * off for z in [i / 100 for i in range(201)])
    d = sum(math.sqrt(g(f"B4_{s}_p1")) + math.sqrt(g(f"B4_{s}_m1")) for s in S)
    print(f"  T1j linear {100*lin/X0:.1f}%  | from the averages' centre {100*lin/(X0-sum(allK[:4])/4):.1f}% | with K growing as z^2, first order {100*quad/X0:.1f}%  | B4 {100*(1-max(0,1-d/math.sqrt(X0))**2):.1f}%, largest X of the sum {d*d:.0f} | T1j sizes only, from X(D)<L: {100*(1-max(0,1-8*math.sqrt(L[k])/math.sqrt(X0))**2):.0f}%")
print("cells: misfit; T1j 2*sum|D|; B4; K of the five T1j changes; K of the four B4 changes")
for i, c in enumerate(("R02", "R03", "R07", "R10", "R11")):
    m = r["A_zero"][C][i]; f = lambda n: r[n][C][i]
    t = {n: sum(abs(f(f"{n}_{s}_p1") - f(f"{n}_{s}_m1")) for s in S) for n in ("A", "B4")}
    print(c, m, f"{t['A']:.2f} ({100*t['A']/m:.0f}%)", f"{t['B4']:.2f} ({100*t['B4']/m:.0f}%)", [round((f(f"A_{s}_p1") + f(f"A_{s}_m1")) / 2 - m, 2) for s in S + ("xtalk",)], [round((f(f"B4_{s}_p1") + f(f"B4_{s}_m1")) / 2 - f("C0"), 2) for s in S])
