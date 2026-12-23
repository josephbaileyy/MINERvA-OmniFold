"""JOINT-139 section 5: the chance that a true hypothesis ever meets the rejection condition at one of the ten looks,
for each Holm threshold 0.05/j. A second program, by an outside reader, gives the same (outside-read-2.md).
MEASURES: that one error rate. CANNOT AUTHORIZE: anything."""
import numpy as np
from scipy import stats
looks=[200*i for i in range(1,10)]+[1999]
def cut(B,th):  # largest k whose 95% CP upper end is below th
    k=-1
    while k+1<B and stats.beta.ppf(0.975,k+2,B-k-1)<th: k+=1
    return k
def cross(th,ps):
    cs=[cut(B,th) for B in looks]; K=max(cs)+1
    out=np.zeros(len(ps))
    for n,p in enumerate(ps):
        s=np.zeros(K+1); s[0]=1; prev=0; hit=0.0        # states 0..K-1 exceedances, K = K or more (kept, may never cross later: absorbing)
        for B,c in zip(looks,cs):
            inc=stats.binom.pmf(np.arange(K+1),B-prev,p); new=np.zeros(K+1)
            for a in range(K):
                new[a:K]+=s[a]*inc[:K-a]
            new[K]=max(0.0,s.sum()-new[:K].sum()); s=new; prev=B
            if c>=0: hit+=s[:c+1].sum(); s[:c+1]=0
        out[n]=hit
    return cs,out
# Gauss-Legendre in p on [0,th*6] in pieces; beyond that the crossing probability is negligible (checked)
x,w=np.polynomial.legendre.leggauss(60)
for j in range(10,0,-1):
    th=0.05/j; tot=0
    for a,b in ((0,th/2),(th/2,th),(th,2*th),(2*th,6*th)):
        ps=(b-a)/2*x+(a+b)/2; cs,o=cross(th,ps); tot+=(b-a)/2*(w@o)
    print(f"threshold {th:.6f}: size {tot:.6f}  below: {tot<th}  max k per look {cs}  at 6x: {cross(th,[6*th])[1][0]:.1e}")
