import json,sys,numpy as np
D="/tmp/claude-1000/"; A=D+"read-ibu-139/result.json",D+"review-repeats-20261229/ibu-truths.json"; B=D+"read-ibu-139-new/result.json",D+"review-newcov-202701/new-ibu.json"
g=json.load(open(A[0]))["table"]["gibuu_cv_s2170400"]["IBU, 5"]["grades"]; print("grades keys:",type(g).__name__, list(g) if isinstance(g,dict) else [list(x)[:12] if isinstance(x,dict) else x for x in g])
print(json.dumps(g)[:900])
print("=================== comparison")
for lab,(a,b) in (("RULES covariances",A),("new covariance",B)):
    T,M=json.load(open(a)),json.load(open(b)); n=0; bad=[]; worst=0.
    def eq(w,x,y,tol=1e-9):
        global n,worst; n+=1
        if x is None or y is None or isinstance(x,(bool,str,list)) and not (isinstance(x,list) and x and isinstance(x[0],float)): ok=x==y
        else:
            d=float(np.max(np.abs(np.asarray(x,float)-np.asarray(y,float))/np.maximum(1e-3 if "p" not in w.split()[-1:] else 1e-300,np.abs(np.asarray(y,float))))); ok=d<=tol; worst=max(worst,d)
        if not ok: bad.append((w,str(x)[:60],str(y)[:60]))
    assert set(T["table"])==set(M["table"])
    for r in T["table"]:
        for m,t in T["table"][r].items():
            u=M["table"][r][m.replace("IBU, ","IBU ",1)]; w=f"{r} {m}"
            eq(w+" rho",t["rho"],u["rho"]); eq(w+" rms",t["rms_b"],u["rms"]); eq(w+" bias",t["bias"],u["bias"],1e-7)
            for q in t["grades"]:
                if q["kind"]!="test" and len(t["grades"])>2: continue
                o=u["grade"][q["matrix"]]; v=w+" "+q["matrix"]
                eq(v+" z",q["z"],o["z"],1e-7); eq(v+" chi2",q["chi2"],o["chi2"],1e-7); eq(v+" p",q["probability"],o["p"],1e-6)
                eq(v+" cells",[int(c[1:]) for c in q["cells_abs_z_above_2"]],[int(str(c).lstrip("R")) for c in o["cells_beyond_2"]]); eq(v+" verdict",q.get("verdict","")=="exceeds",o["exceeds"])
    for t,x in T["truths"].items():
        for me,k in (("OmniFold","OmniFold"),("IBU","IBU 5")):
            for key,c in (("flagged","without"),("flagged_with_the_added_term","with")): eq(f"{t} {me} {key}",x[me][key],M["flags"][c][k][t])
        if t in M["readings"]: eq(t+" PR-2a",x["IBU against OmniFold"],M["readings"][t]["PR-2a"]); eq(t+" PR-2b",x["IBU with more iterations"],M["readings"][t]["PR-2b"]); eq(t+" words",[x["OmniFold"]["moves"],x["IBU"]["moves"]],[M["readings"][t]["OmniFold"],M["readings"][t]["IBU"]])
    eq("clears",str(T["clears_at_these_truths"]),str(M["clears_at_these_truths"])); eq("only IBU",T["flagged_with_IBU_only"],M["only_IBU"]); eq("only OF",T["flagged_with_OmniFold_only"],M["only_OmniFold"]); eq("spread",T["spread_of_the_difference"],M["spread"])
    print(lab,"compared",n,"different",len(bad),"largest relative difference %.1e"%worst); [print("  ",x) for x in bad[:12]]
    for t in ("gibuu_cv_s2170400","tilt_s2170400","nuwro_cv_s2170300","genie_cv_s2170100","genie_mec_s2170200"):
        for k in("OmniFold","IBU 5"): u=M["table"][t][k]; print("  ",t,k,"rho %.4f"%u["rho"],{c:("%.2f"%o["chi2"],"%.2g"%o["p"],"max|z| %.2f"%o["largest_abs_z"],o["exceeds"]) for c,o in u["grade"].items()})
