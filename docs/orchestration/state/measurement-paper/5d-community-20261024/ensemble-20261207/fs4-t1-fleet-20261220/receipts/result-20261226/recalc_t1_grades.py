"""review's own recalculation of T1's grades from the report, T0's readout on main and the T1 manifest. Imports nothing of the project."""
import json,math,hashlib,sys
B="/Users/josephbailey/fs4-t1-fleet/fetch-readout-20261226T032826Z/root/read/"
def rd(p,s):
    b=open(p,"rb").read(); assert hashlib.sha256(b).hexdigest()==s,p; return json.loads(b)
R=rd(B+"fs4t1-readout-main.json","330ebbcaf80d1c9fe35f67ff939d59166875f71365006644e11d8e520c849fd3")
T=rd(sys.argv[1],"51fddc1adf1410a441b5e2bd447c1bcd3abe640bbe297ec3a75b95b7a142ef9a")
M=rd(B+"fs4t1-manifest-main.json",R["manifest"]["sha256"])
assert R["t0_readout"]["sha256"]=="51fddc1adf1410a441b5e2bd447c1bcd3abe640bbe297ec3a75b95b7a142ef9a"
F=3*1.20; bad=[]
A=R["g4"]["a"]; P=A["per_truth"]; sc,s0=A["s_c"],A["s_control"]
print("control spreads equal T0's:",s0==T["s_control"]["T0R"])
c0=T["closures_for_T1"]["T0R"]
print("control RMS and MAX equal T0's at",sum(c0[t]=={"rms":P[t]["rms_control"],"max":P[t]["max_control"]} for t in P),"of",len(P),"; T0 has besides:",sorted(set(c0)-set(P)))
print("g3b equals T0's:",R["g3"]["b"]["control"]==T["g3b"]["stability"],R["g3"]["b"]["informative"]==T["g3b"]["informative"])
lo,hi=F*min(s0)/4,F*max(s0)/4
print(f"RMS floor must lie in [{lo:.6g}, {hi:.6g}]\n{'truth':14s} {'dRMS':>10s} {'floor':>9s} {'dMAX':>10s} {'floor':>9s} cell grade report  settled without products")
worse=[]
for t,v in P.items():
    dr,dm=v["rms"]-v["rms_control"],v["max"]-v["max_control"]
    k=[i for i,s in enumerate(s0) if math.isclose(F*math.hypot(0,s),v["delta_max"],rel_tol=1e-12)]
    assert len(k)==1 and lo<=v["delta_rms"]<=hi,t
    # tighter limits: cell k holds MAX^2 of the sum of squares 16 RMS^2
    q=v["max_control"]**2/(16*v["rms_control"]**2); a2=q*s0[k[0]]**2; rest=[s for i,s in enumerate(s0) if i!=k[0]]
    l=F/4*math.sqrt(a2+(1-q)*min(rest)**2); h=F/4*math.sqrt(a2+(1-q)*max(rest)**2); assert l<=v["delta_rms"]*(1+1e-9) and v["delta_rms"]<=h*(1+1e-9),t
    ok=dr<=v["delta_rms"] and dm<=v["delta_max"]; ok or worse.append(t)
    sure="worse, for any floor" if dr>hi or dm>F*max(s0) else "worse if MAX's cell is right" if dm>v["delta_max"] else "no worse, if MAX's cell is right" if dr<=l else "needs the per-cell values"
    if ok!=v["no_worse"]: bad.append(t)
    print(f"{t:14s} {dr:10.3g} {v['delta_rms']:9.3g} {dm:10.3g} {v['delta_max']:9.3g} {k[0]:4d} {'ok' if ok else 'WORSE':5s} {v['no_worse']!s:6s} {sure}")
print("worse at",worse,"; same as report:",sorted(worse)==sorted(A["not_no_worse"]) and not bad, "; truths",len(P))
# (c)
N=R["functional_names"]; assert N==T["functional_names"] and len(set(N))==153
br,b0=R["b_bkg"]["T1R"],R["b_bkg"]["T1B0"]; J="J85 J88 J89 J90 J91 J93 J94 J97 J98 J106 J107".split(); W="total_integrated EW33 EW40 J161 EW15 EW9 J80 EW21 EW22 J93 EW16 EW10".split()
U=J+[w for w in W if w not in J]; assert len(U)==22
q={n:abs(x)/abs(y) for n,x,y in zip(N,br,b0)}
over=[n for n in U if q[n]>.2]
print("(c) within 0.2:",[(n,round(q[n],4)) for n in U if n not in over]); print("over:",[(n,round(q[n],4)) for n in over],len(over),"of 22")
print("ratios equal the report's:",all(q[n]==R["g4"]["c"]["by_name"][n] for n in N),"; list equal:",over==R["g4"]["c"]["union_22"]["over_bound"])
# spread of T1R from product hashes
S=[r for r in M["rows"] if r["cell"]=="T1R" and r["family"]=="S" and r["origin"]!="witness"]
print("stability products",len(S),"different arrays:",len({json.dumps(r["arrays"],sort_keys=True) for r in S}),"different files:",len({r["sha256"] for r in S}),"jitter seeds",len({r["jitter_seed"] for r in S}))
print("s_c all zero:",all(x==0 for x in sc))
a="FAIL" if worse else "PASS"; c="FAIL" if over else "PASS"; b=R["g4"]["b"]["reading"]
chk=all(x["pass"] and not x["problems"] for x in R["checks"].values()); st=R["g3"]["c"]["stability"]; g3c=st["mean_median"]<=.3 and st["mean_max"]<=1
inf=not(T["g3b"]["stability"]["mean_median"]<=.3 and T["g3b"]["stability"]["mean_max"]<=1)
v="INVALID" if not chk else "UNINFORMATIVE" if not inf else "G3-FAIL" if not g3c else "G4-FAIL-A" if a=="FAIL" else "G4-INVALID" if "INVALID" in (b,c) else "G4-FAIL-BC" if "FAIL" in (b,c) else "G4-PASS"
print("(a)",a,"(b) as reported",b,"(c)",c,"->",v,"; report:",R["verdict"],"/",R["route"])
