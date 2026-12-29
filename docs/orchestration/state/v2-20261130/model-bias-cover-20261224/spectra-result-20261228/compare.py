import json,re
import numpy as np
D="/tmp/claude-1000/review-finer-20261228/"; M=json.load(open(D+"finer.json"))["counts"]; W={"J-Eav-W":6,"J-Eav-q3":7}
names=re.findall(r"[a-zA-Z]+3?(?=\d)", "")
def cell(v,b):
    p=b.split("/"); i=[int(x[-1]) for x in p]; return i[0]*W[v]+i[1] if len(i)==2 else i[0]
R={"covered":"covered","not covered":"not covered"}; words=set()
for tag,fn in (("today","result.json"),("scaled","result-scaled.json"),("unscaled","result-unscaled.json")):
    T=json.load(open("/tmp/claude-1000/finer-139/result/"+fn)); m=M[tag]; n=0; bad=[]; w=0.
    def eq(k,a,b,tol=1e-9):
        global n,w; n+=1
        if isinstance(b,(bool,str)) or b is None: ok=a==b
        else:
            a,b=np.asarray(a,float),np.asarray(b,float); ok=a.shape==b.shape and np.allclose(a,b,rtol=tol,atol=1e-10,equal_nan=True)
            if ok and a.size: w=max(w,float(np.nanmax(np.abs(a-b),initial=0)))
        if not ok: bad.append((k,str(a)[:80],str(b)[:80]))
    def spec(k,x,y,v):
        for s in ("first","second"):
            a,b=x[s],y[s]; q=f"{k} {v} {s}"
            eq(q+" above",a["above"],[b["above_1"],b["above_2"]]); eq(q+" largest",abs(a["largest"]),b["largest_in_sigma"][0]); eq(q+" bin",cell(v,a["largest_bin"]),b["largest_in_sigma"][1])
            for t in ("lowered","model_only","without_model","error","standard_error"): eq(q+" "+t,a[t],b[t])
            if v=="J-Eav-q3": eq(q+" thin",a["without_thin"],b["without_thin"])
            eq(q+" beyond",a["beyond_second_limits"],b["beyond"])
            g={cell(v,z["bin"]):(z["unfolded_over_true"],z["share"]) for z in a["bins_above_2"]}; h={int(c):tuple(z) for c,z in b["bins_above_2"].items()}
            eq(q+" bins2",sorted(g),sorted(h))
            if sorted(g)==sorted(h):
                for c in g: eq(q+f" bin{c}",g[c],h[c])
            eq(q+" share2",a["share_above_2"],sum(z[1] for z in h.values()))
            if s=="first": words.add((a["reading"],b["reading"]))
        eq(k+v+" zero",len(x["bins_from_means"]),len(y["zero_bins"])); eq(k+v+" out",len(x["left_out"]),len(y["left_out"]))
    for t in m:
        for v in m[t]["spectra"]: spec(t,T["truths"][t]["spectra"][v],m[t]["spectra"][v],v)
        r=T["truths"][t]["region"]; eq(t+" region",r["bins"]+[r["sum"]],m[t]["region"]["bins"]+[m[t]["region"]["sum"]])
        for s,z in T["truths"][t]["shares"].items(): eq(t+s,z["unfolded"]-z["true"],m[t]["shares"][s]["difference"]); eq(t+s+" sigma",z["shift_over_uncertainty"],m[t]["shares"][s]["in_sigma"])
    for v in m["gibuu_cv"]["below_10"]: spec("below10",T["gibuu_below_10"][v],m["gibuu_cv"]["below_10"][v],v)
    N=T["note"]; eq("named",str(sorted(N["named"])),str(sorted(t for t in m if m[t]["named"])))
    for t in N["named"]:
        eq(t+" note shares",str(sorted(N["shares"][t])),str(sorted(s for s,z in m[t]["shares"].items() if z["shifted"])))
        for v in W:
            g=m[t]["spectra"][v]; eq(t+v+" note",N["two_dimensional"][t][v]["above_2"],[g["first"]["above_2"],g["second"]["above_2"]]); eq(t+v+" note share",N["two_dimensional"][t][v]["largest_share"],max(sum(z[1] for z in g[s]["bins_above_2"].values()) for s in ("first","second")))
    for s in ("first","second"): eq("single "+s,N["single"][s][0],max(m[t]["spectra"][v][s]["largest_in_sigma"][0] for t in N["named"] for v in ("P-Eav","P-q3","P-W")))
    keep=[t for t in N["named"] if any({"5","11","17"}&set(m[t]["spectra"]["J-Eav-W"][s]["bins_above_2"]) for s in ("first","second"))]; eq("region out",str(sorted(set(N["named"])-set(keep))),str(sorted(N["region_left_out"]))); z=[x for t in keep for x in m[t]["region"]["bins"]]; eq("region note",N["region"],[min(z),max(z)])
    print(tag,"compared",n,"different",len(bad),"largest difference %.1e"%w); [print("  ",x) for x in bad[:15]]
print(words)
for tag in M:
    print("==",tag)
    for t,o in M[tag].items():
        print(t,o["named"],{v:[(g[s]["above_1"],g[s]["above_2"],g[s]["reading"][:3],g[s]["beyond"],"%.2f"%g[s]["largest_in_sigma"][0]) for s in ("first","second")] for v,g in o["spectra"].items()},{s:round(z["in_sigma"],2) for s,z in o["shares"].items()},[round(x,3) for x in o["region"]["bins"]])
