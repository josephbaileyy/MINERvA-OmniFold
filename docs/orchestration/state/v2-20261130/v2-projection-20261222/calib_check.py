import numpy as np,sys
share=float(sys.argv[1]); K=204; N=2000; rng=np.random.default_rng(20261222+int(share*100))
# correlated truth: stat = AR(1)-like, rest = smooth low-rank + diagonal
x=np.arange(K); st=0.6**np.abs(x[:,None]-x); L=rng.normal(size=(K,40)); re=L@L.T/40+0.3*np.eye(K)
Cs=share*st; Cr=(1-share)*re; A=np.linalg.cholesky(st)*np.sqrt(share) if share>0 else np.zeros((K,K))
def cov(R): R=R-R.mean(0); return R.T@R/(len(R)-1)
chi=lambda V,d: d@np.linalg.solve(V,d)
out=[]
for rep in range(12):
    d=np.linalg.cholesky(Cs+Cr)@rng.normal(size=K)
    R=rng.normal(size=(N,K))@A.T; V=Cr+cov(R); full=chi(V,d); h=[chi(Cr+cov(R[:1000]),d),chi(Cr+cov(R[1000:]),d)]
    # calibration: assembled V as truth, its stat block resampled
    B=np.linalg.cholesky(cov(R)+1e-14*np.eye(K)) if share>0 else np.zeros((K,K))
    def rho(n,m=25): return np.mean([chi(Cr+cov(rng.normal(size=(n,K))@B.T),d) for _ in range(m)])/full
    r2,r1=rho(2000),rho(1000); c=full/r2
    out.append((full/chi(Cs+Cr,d),c/chi(Cs+Cr,d),h[0]/r1/c,h[1]/r1/c))
o=np.array(out); print(f"stat share {share}: plain/true {o[:,0].mean():.3f}  calibrated/true {o[:,1].mean():.3f}  halves/full mean {o[:,2:].mean():.3f} worst |dev| {np.abs(o[:,2:]-1).max():.3f}  fails {int((np.abs(o[:,2:]-1).max(1)>0.1).sum())}/12")
