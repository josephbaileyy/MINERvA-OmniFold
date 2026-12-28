"""Compare eav139's RESULT.json with review's own result (recalc-167.py). RESULT.json: A, B, D are absolute shifts, g is the cross section, s the spread of the rounding repeats."""
import json,hashlib,numpy as np
D="/tmp/claude-1000/review-167-20261228/"; b=open(D+"eav139-RESULT.json","rb").read()
assert hashlib.sha256(b).hexdigest()=="d52e096dd6bc133a24f1a219d9efa250926ef162c5be5fd0c01607daf86a979b"
T=json.loads(b); M=json.load(open(D+"result.json")); n={k:np.array(v,float) for k,v in T["n"].items()}; nm=T["bins"]; bad=0; c=0
def eq(a,b):
    global bad,c; c+=1; ok=(abs(a-b)<=1e-9*max(1,abs(b))) if not isinstance(a,str) else a==b; bad+=not ok
    if not ok: print("DIFFERENT",a,b)
for t in ("table-scaled.tsv","table-unscaled.tsv"):
    raw=open(D+t,"rb").read(); print(t,hashlib.sha256(raw).hexdigest()[:12]); row=[l.split("\t") for l in raw.decode().splitlines() if l and l[0]!="#"]
    if not row[0][-1].replace(".","").replace("e-","").isdigit(): print("header",row[0]); row=row[1:]
    u=np.array([float(r[-1]) for r in row]); lab=[" ".join(r[:-1]) for r in row]; assert len(u)==350,len(u); print("order the same",lab==nm,lab[:1],nm[:1])
    for a,k in (("A","A"),("B","B"),("D","data_only")):
        p=100*n[a]/n["g"]; z=p/(100*u) if u.max()<5 else p/u
        for w,sel in (("sixteen",[i for i,x in enumerate(nm) if x.startswith("cells16")]),("all350",list(range(350)))):
            assert len(sel) in (16,350); sel=np.array(sel); m=M["sigma"][t][w+"_"+k]; j=sel[abs(z[sel]).argmax()]; q=sel[abs(p[sel]).argmax()]
            eq(abs(z[j]),abs(m["largest_in_sigma"])); eq(p[j],m["its_percent"]); eq(p[q],m["largest_in_percent"])
            if abs(p[q])>0: eq(nm[j],m["bin"]); eq(nm[q],m["bin_percent"])
            if a!="B" or w=="all350": print(t[6:-4],w,k,nm[j],round(z[j],4),nm[q],round(p[q],4))
    z=abs(n["A"]/n["g"]/(u if u.max()<5 else u/100)); L=M["sigma"][t]["all350_at_0.1_sigma"]; eq(str([nm[i] for i in np.flatnonzero(z>=.1)]),str(L)); eq(str(T["case"]),str(M["sigma"][t]["case"]))
    e=[nm[i] for i in np.flatnonzero(abs(n["A"])>3.5*2**.5*n["s"])]; eq(str(e),str(M["sigma"][t]["all350_beyond_rounding"]))
s=100*n["s"]/n["g"]; r=[s[i] for i,x in enumerate(nm) if x.startswith("cells16")]; eq(min(r),M["rounding_spread_percent_16"][0]); eq(max(r),M["rounding_spread_percent_16"][1])
i=nm.index("M205 2/13"); print("README's rounding section: s %.3f%%, limit %.2f%%, ratio %.2f / %.2f; rms %.2f, muon %.2f"%(s[i],3.5*2**.5*s[i],abs(n["A"][i])/n["s"][i],abs(n["A"][i])/n["s"][i]/2**.5,*[np.sqrt(np.mean((n["A"][k]/n["s"][k]/2**.5)**2)) for k in (slice(0,350),slice(0,205))]))
for x in ("M205 9/12","M205 9/13"): print(x,round(100*n["A"][nm.index(x)]/n["g"][nm.index(x)],3))
print("comparisons",c,"different",bad)
