import json,sys,numpy as np
R=[json.loads(l) for l in open(sys.argv[1])]
n=len(R); print("records",n,"distinct",len({r["process"] for r in R}),"events",sum(r["events"] for r in R),"cc",sum(r["cc"] for r in R),"outside",[sum(r["outside_the_bins"][m] for r in R) for m in("139.57","135")],"identical rows",n-len({json.dumps(r["bins"]) for r in R}))
bad=0
for r in R:
    for m in("139.57","135"):
        a,b=(r["bins"][f"{v}/{m}"][1] for v in("FrInel_pi","FrAbs_pi"))
        bad+= a!=b or sum(a)!=r["inside"] 
    bad+= any(r["all_cc"][v][1]!=r["cc"] for v in r["all_cc"])
print("inconsistent nominal counts",bad, "largest weight",{v:max(r["largest_weight"][v] for r in R) for v in("FrInel_pi","FrAbs_pi")})
for m in("139.57","135"):
  for v in("FrInel_pi","FrAbs_pi"):
    B=np.array([r["bins"][f"{v}/{m}"] for r in R]); A=np.array([r["all_cc"][v] for r in R])
    f=lambda b,a:(b/a[...,None])/(b[...,1:2,:]/a[...,1:2,None])-1
    s=f(B.sum(0),A.sum(0)); j=f(B.sum(0)-B,A.sum(0)-A)
    e=np.sqrt((n-1)/n*((j-j.mean(0))**2).sum(0)); L=abs(s)+2*e
    for k,g in((0,-1),(2,1)):
        print(m,v,f"{g:+d}"," ".join(f"{100*x:+.4f}({100*y:.4f})" for x,y in zip(s[k],e[k])))
    k,i=max(((k,i) for k in(0,2) for i in range(s.shape[1])),key=lambda t:L[t])
    k2,i2=max(((k,i) for k in(0,2) for i in range(s.shape[1])),key=lambda t:abs(s[t]))
    print("  largest |shift|: bin",i2+1,"sigma",k2-1,repr(s[k2,i2]),"err",repr(e[k2,i2])," largest |shift|+2err",repr(L[k,i]),"bin",i+1,"below 1%:",bool(L[[0,2]].max()<.01))
