"""Own check of the correlation scan (RHO-SCAN-139-1223), written from the two declarations; uses no function of the scan. Output: mine.npz + print."""
import numpy as np, uproot, sys, time
from scipy.stats import chi2
D='/tmp/claude-1000/s/213295055587/scratchpad/'; n=205; eps=2.22e-16; t0=time.time()
h=uproot.open(D+'k3/in/release.root'); X=h['pt_pl_cross_section']; pz,pt=X.axis(0).edges(),X.axis(1).edges()
A=np.outer(np.diff(pt),np.diff(pz)).ravel(); Vt,Vs=(np.array(h[k].member('fElements')).reshape(224,224) for k in ('TotalCovariance','StatOnlyCovariance'))
c=np.flatnonzero(np.diag(Vs)>0); a=A[c]; P=X.values().T.ravel()[c]; V,VS=Vt[np.ix_(c,c)],Vs[np.ix_(c,c)]; VY=V-VS
p=np.load(D+'k3/in/projection.npz'); assert (p['M205/cells']==c).all()
E=p['M205/f']/a; aa=np.outer(a,a); Q=p['M205/V']/aa
b=np.load(D+'rs/blocks.npz'); B={k:b[k]/aa for k in b.files}
sd=np.sqrt(np.diag(Q)); print('sum of blocks vs total, max |diff|/sqrt(CiiCjj)',(abs(sum(B.values())-Q)/np.outer(sd,sd)).max(),'C_seed all zero',(b['C_seed']==0).all(),'C_stat==V_stat',np.array_equal(b['C_stat'],p['M205/V_stat']), 'max rel',abs(b['C_stat']/p['M205/V_stat']-1).max())
def root(M,tau):
    s=np.sqrt(np.diag(M)); R=M/np.outer(s,s); w,U=np.linalg.eigh((R+R.T)/2)
    w=np.where(abs(w)<=tau*w[-1],0,w); assert w[0]>=-10*n*eps*w[-1],w[0]
    return s[:,None]*((U*np.sqrt(np.clip(w,0,None)))@U.T),int((w==0).sum())
def K0(tau,plus=False):
    ours=B['syst']+((B['C_model']+B['C_resp']+B['inflation']) if plus else 0)
    F=[root(x,tau) for x in (B['C_stat'],VS,ours,VY)]; print('  zeroed eigenvalues stat ours/theirs, syst ours/theirs',[f[1] for f in F]); F=[f[0] for f in F]
    return F[0]@F[1].T+F[2]@F[3].T
tau=10*n*eps
KB=root(Q,0)[0]@root(V,0)[0].T
fam={'B':KB,'C':K0(tau),'C10':K0(10*tau),'C+':K0(tau,True)}
for k,K in fam.items():
    w=np.linalg.eigvalsh(np.block([[Q,K],[K.T,V]])); print('joint at rho=1',k,'min/max eigenvalue',w[0]/w[-1],'passes',w[0]>=-10*410*eps*w[-1])
def J(x): s=x/(a@x); return (np.eye(n)-np.outer(s,a))/(a@x)
u=a/np.linalg.norm(a); Z=np.linalg.svd(u[None])[2][1:].T; assert Z.shape==(n,n-1) and abs(Z.T@a).max()<1e-12*np.linalg.norm(a)
y=Z.T@(E/(a@E)-P/(a@P))
def shape(K,rho,JE,JP,cuts=(1e-15,1e-10)):
    C=JE@K@JP.T; M=Z.T@(JE@Q@JE.T+JP@V@JP.T-rho*(C+C.T))@Z; w,U=np.linalg.eigh((M+M.T)/2); q=(U.T@y)**2; out=[]
    for cut in cuts:
        k=w>cut*w[-1]; out+=[(q[k]/w[k]).sum(),k.sum(),chi2.sf((q[k]/w[k]).sum(),k.sum()),w[k][0]/w[-1]]
    return out+[w[0]/w[-1]]
d=a@E-a@P; v0=a@Q@a+a@V@a
def rate(K,rho): v=v0-2*rho*(a@K@a); return abs(d)/np.sqrt(v) if v>10*410*eps*v0 else np.inf
JE,JP=J(E),J(P); r=np.arange(1001)/1000; res={}
print('d',d,'v0',v0)
for k,K in fam.items():
    print(k,'a K0 a',a@K@a,'implied corr of integrals',a@K@a/np.sqrt((a@Q@a)*(a@V@a)),'per bin med/min/max',np.percentile(np.diag(K)/np.sqrt(np.diag(Q)*np.diag(V)),[50,0,100]).round(4))
    res[k]=np.array([shape(K,x,JE,JP)+[rate(K,x)] for x in r])
    for i in (0,250,500,750,900,950,990,1000): print('  rho %.3f  T_s %.6f rank %d p %.4g minkept %.2e | 1e-10: %.6f rank %d p %.4g | z %.6f'%(r[i],*res[k][i,:4],*res[k][i,4:7],res[k][i,9]))
    for nm,x in (('both at Ref.7',P),('both at ours',E)): print('  placement',nm,[ '%.6f'%shape(K,t,J(x),J(x))[0] for t in (0,1)])
def runs(m):
    i=np.flatnonzero(m); 
    return [] if not i.size else [(float(r[s[0]]),float(r[s[-1]])) for s in np.split(i,np.flatnonzero(np.diff(i)>1)+1)]
def star(m): 
    k=1001
    while k and m[k-1]: k-=1
    return None if k==1001 else float(r[k])
for cut,j in ((1e-15,2),(1e-10,6)):
  for two in (('B','C'),('B','C10'),('B','C+')):
    ab=[res[k][:,j]<.05 for k in two]; D_,N_=ab[0]&ab[1],~ab[0]&~ab[1]
    zz=[res[k][:,9]>2 for k in two]; Dr,Nr=zz[0]&zz[1],~zz[0]&~zz[1]
    print('cut',cut,two,'SHAPE D',runs(D_),'N',runs(N_),'rho*',star(D_),'each D',[runs(x) for x in ab],'| RATE D',runs(Dr),'N',runs(Nr),'rho*',star(Dr),'each',[runs(x) for x in zz])
np.savez(D+'rs/mine.npz',**{k.replace('+','p'):x for k,x in res.items()}); print('seconds',time.time()-t0)
