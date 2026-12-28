# review's own calculation of class 4's crossed power: generic least squares by QR in whitened space, own regions sums from the fine files, other seed
import csv, json, sys, numpy as np
from scipy.stats import chi2
I="/home/agent/director-tools/hub/science/gen/power-in/"
R=list(csv.DictReader(open(I+"vf-cells.csv")))[8:]; f=np.array([float(r["f_cm2_per_nucleon"]) for r in R])
Cs={n:np.genfromtxt(I+n+"-cov.csv",delimiter=",",skip_header=1)[:,1:][8:,8:] for n in("vf","cpl")}
P={p["name"]:p for p in json.load(open(I+"vf-pred.json"))["predictions"] if len(p["cells"])==16}
nw=json.load(open(I+"native.json"))["generator_definitions"]["native_chi2"]["reported"]
g={"G":np.array(P["genie_mec"]["g_cm2_per_nucleon"])[8:],"N":np.array(nw["g"])[8:]}
V={"G":np.array(P["genie_mec"]["V_g_cm4_per_nucleon2"])[8:],"N":(np.array(nw["sigma_Vg_over_f"])*np.array(nw["f"]))[8:]**2}
W=np.array([[float(r["W_lo"]),float(r["W_hi"])] for r in R]); base=(W[:,0]>=1.8).astype(float); mix=[i for i in range(8) if W[i,0]<1.8<W[i,1]]
ids=[r["cell"] for r in R]; print("mixed",[ids[i] for i in mix],"above",[ids[i] for i in range(8) if base[i]])
rng=np.random.default_rng(77); Z=rng.standard_normal((20000,8)); lim=chi2.isf(.05,7)
def fit(Y,A,off,L):   # Y rows; model off + k*A
    w=lambda x:np.linalg.solve(L,x.T).T
    a=w(A[None])[0]; d=w(Y-off); q=a/np.linalg.norm(a); t=d@q
    return t/np.linalg.norm(a), (d**2).sum(1)-t**2
def rate(t,u,at,au,C,detail=False):
    k=1+(f.sum()-g[t].sum())/(g[t]*at).sum(); Y=g[t]+(k-1)*g[t]*at+Z@np.linalg.cholesky(C).T
    L=np.linalg.cholesky(C+np.diag(V[u])); k4,x4=fit(Y,g[u]*au,g[u]*(1-au),L); kc,xc=fit(Y,g[u],0*f,L)
    ok=(x4<=lim)&(k4>=.5)&(k4<=2)&(xc-x4>=4)
    return (k,ok.mean(),(x4<=lim).mean(),((k4>=.5)&(k4<=2)).mean(),(xc-x4>=4).mean()) if detail else ok.mean()
def sh(a,b,r9=1.,r14=1.):
    s=base.copy(); s[mix]=a,b; s[ids.index("R09")]=r9; s[ids.index("R14")]=r14; return s
E=json.loads("{}")
z={"N":np.load(I+"mp3b_fine_nuwro.npz")["xsec_CH"],"G":np.load(I+"mp3a_fine_genie_cv.npz")["xsec_CH_frozen"]}
ed=[[0,.07,.15,.25,.33,.4,.47,.55,.7,.85,1,1.25,1.5,2.5,4.5],[1.5,2,2.5,3,3.5,4,4.5,5,6,7,8,9,10,15,20,40,60],[0,.1,.2,.4,.8,1.5,3,100],[0,.2,.4,.6,.8,1.2,2,100],[0,1.1,1.4,1.8,2.2,3,100]]
real={}
for n,x in z.items():
    x=x.reshape([len(e)-1 for e in ed]); x=np.einsum("abcde,a,b,c,d,e->abcde",x,*map(np.diff,ed)); mid=[(np.array(e[1:])+np.array(e[:-1]))/2 for e in ed]
    out=[]
    for i in mix:
        m=[(mid[j]>float(R[i][k+"_lo"]))&(mid[j]<float(R[i][k+"_hi"])) for j,k in enumerate(("pt","pz","eavail","q3","W"))]
        cube=x[np.ix_(*m)]; hi=cube[...,mid[4][m[4]]>1.8].sum(); out.append(hi/cube.sum())
    real[n]=out
print("shares R12,R15",real)
cv=np.array(P["genie_cv"]["g_cm2_per_nucleon"])[8:] if "genie_cv" in P else None; mm=g["G"]
G_ext=[[real["G"][j]*cv[i]/mm[i] for j,i in enumerate(mix)],[(real["G"][j]*cv[i]+mm[i]-cv[i])/mm[i] for j,i in enumerate(mix)]]
for c,C in Cs.items():
    C=(C+C.T)/2
    for t,u in ("GG","NN","NG","GN"):
        T=G_ext if t=="G" else [real["N"]]; U=G_ext if u=="G" else [real["N"]]
        r=[rate(t,u,sh(*a),sh(*b),C) for a in T for b in U if t!=u or a==b]; print(c,t,"->",u,np.round([min(r),max(r)],3))
C=(Cs["vf"]+Cs["vf"].T)/2; print("GN: factor, all, p>=5%, k in range, lead 4:",np.round(rate("G","N",sh(*G_ext[0]),sh(*real["N"]),C,True),3))
print("NG:",np.round(rate("N","G",sh(*real["N"]),sh(*G_ext[0]),C,True),3))
b=max((rate("G","N",sh(*G_ext[0],a,c),sh(*real["N"],d,e),C),a,c,d,e) for a in(1,.95,.85) for c in(1,.95,.85) for d in(1,.95,.85) for e in(1,.95,.85)); print("GN best with up to 15% of R09/R14 not class 4:",b)
b=max((rate("G","N",sh(max(0,G_ext[0][0]+i),max(0,G_ext[0][1]+j)),sh(max(0,real["N"][0]+k),max(0,real["N"][1]+l)),C),i,j,k,l) for i in(-.1,0,.1) for j in(-.1,0,.1) for k in(-.1,0,.1) for l in(-.1,0,.1)); print("GN best with the shares moved by 0.1:",b)
for s in (.8,.9,1.1): print("covariance x",s*s,"GN",rate("G","N",sh(*G_ext[0]),sh(*real["N"]),C*s*s))
for n in "GN": gap=(f.sum()-g[n].sum())/g[n].sum(); print(n,"gap",gap,"W<1.8 at most",1-(g[n]*base).sum()/g[n].sum())
