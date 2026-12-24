# review: test A, A = 2 and B = 11 from T1h's summed counts and a-1.json's printed misfits; opens no event file
import csv,json,numpy as np,itertools
S="/home/agent/director-tools/hub/science/"
j=json.load(open(S+"a/a-1.json")); h=np.load(S+"t1h/hist-h-1.npz"); rows=list(csv.DictReader(open(S+"t1h/in/cells.csv"))); V=json.load(open(S+"t1h/in/projection.json"))["views"]
E=[[0,.7,100],[1.5,4.5,60],None,None,None]
import re
src=open(S+"t1h/hist_h.py").read(); m=re.search(r"^EDGES = .*?(?=^\w)",src,re.S|re.M); ns={"np":np}; 
try: exec(m[0],ns); ED=[np.array(e,float) for e in ns["EDGES"]]
except Exception as x: print("edges",x); print(m and m[0]); raise SystemExit
shape=[len(e)-1 for e in ED]; print("grid",shape)
N=h["N"].reshape(shape); B=h["B"].reshape(shape); VB=h["VB"].reshape(shape)
name=["pt","pz","eavail","q3","W"]
def lab(k,i): return f"{name[k]} {ED[k][i]:g}-{ED[k][i+1]:g}"
sets={}
for s,ax,v in(("E_avail x W",(2,4),"J-Eav-W"),("E_avail",(2,),"P-Eav"),("q3",(3,),"P-q3"),("W",(4,),"P-W")):
    o=tuple(a for a in range(5) if a not in ax); n,b=N.sum(o).ravel(),B.sum(o).ravel(); L=[", ".join(lab(k,i) for k,i in zip(ax,t)) for t in itertools.product(*[range(shape[k]) for k in ax])]
    sets[s]=(L,n,b,np.array(V[v]["sigma"])/np.array(V[v]["f_B"]))
n,b=[],[]
for r in rows:
    sl=tuple(slice(int(np.searchsorted(ED[k],float(r[a+"_lo"]))),int(np.searchsorted(ED[k],float(r[a+"_hi"])))) for k,a in enumerate(name)); n.append(N[sl].sum()); b.append(B[sl].sum())
sets["sixteen"]=([r["cell"] for r in rows],np.array(n),np.array(b),np.array([float(r["sigma_cm2_per_nucleon"])/float(r["f_cm2_per_nucleon"]) for r in rows]))
F={}; tot=0
for s,(L,n,b,sig) in sets.items():
    t={x[0]:x for x in j["sets"]["IBU"][s]["[bin, misfit %, e %, reported %, counts]"]}; miss=[]; F[s]={}; bad=[]
    for l,nn,bb,sg in zip(L,n,b,sig):
        if l not in t: 
            print("  left out",s,l,int(nn)); continue
        _,mm,e,rep,c=t[l]; fold=(nn-bb)/(1+mm/100); F[s][l]=fold
        if c!=nn or abs(rep-100*sg)>.006 or e<100*np.sqrt(nn)/fold-.001: bad.append(l)
        if abs(mm)>100*sg and abs(mm)>3*e: miss.append(l)
    same=sorted(miss)==sorted(j["sets"]["IBU"][s]["above the whole"]); tot+=len(miss)*(s!="sixteen"); print(s,len(t),"bins, missed",len(miss),"same list",same,"wrong counts or uncertainties",bad, miss)
    near=[(l,round(abs(t[l][1])/t[l][3],2)) for l in t if .85<abs(t[l][1])/t[l][3]<1.15]; print("   close to the limit",near)
print("A",2,"B by own count",tot)
for k in(2,4):
    s={2:"E_avail",4:"W"}[k]; w={l:0. for l in sets[s][0]}
    for l,f in F["E_avail x W"].items(): w[l.split(", ")[0 if k==2 else 1]]+=f
    print(s,"spectrum against the sum of the E_avail x W folds, %:",[round(100*(w[l]/F[s][l]-1),3) for l in F[s]])
print("totals",{s:round(sum(f.values())) for s,f in F.items()})
f=np.load(S+"a/a-1.npz")["factor"]; one=np.flatnonzero(f==1); print("factor 1:",one,[tuple(int(x) for x in np.unravel_index(i,(2,)*5)) for i in one],"in a reported cell:",[r["cell"] for r in rows if set(map(int,r["h2_boxes"].split()))&set(one.tolist())])
