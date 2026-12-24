# Sensitivity of the smooth test, from committed old-edge sums and planted changes only. No result is compared with the counts.
import numpy as np
D="/home/agent/director-tools/hub/science/t1/in/"
p=np.load(D+"ibuchi_products.npz"); v=np.load(D+"vectors.npz")
M,T,N=p["BASE_M"],p["T"],p["BASE_N"]; use=N>0
PZ=np.array([1.5,2,2.5,3,3.5,4,4.5,5,6,7,8,9,10,15,20,40,60]); IP,IZ=np.divmod(np.arange(224),16)
u=np.log(np.sqrt(PZ[IZ]*PZ[IZ+1])); u=2*(u-u.min())/(u.max()-u.min())-1; w=2*IP/13-1
P={"p||":u,"pT":w,"p||^2":1.5*u*u-.5,"p|| pT":u*w,"pT^2":1.5*w*w-.5}
B=np.column_stack([np.ones(224)]+list(P.values()))
rho=np.divide(v["ur10"],T,out=np.ones(224),where=T>0); f=M@rho; e2=N+0.212405*(M@rho**2)
def Q(d):
    X=(B*f[:,None])[use]; W=1/e2[use]; y=d[use]
    chi=lambda X: float(np.sum(W*y*y)-(X.T@(W*y))@np.linalg.solve(X.T@(W[:,None]*X),X.T@(W*y)))
    return chi(X[:,:1])-chi(X)
for a in (.005,.0075,.01,.015,.02):
    print(a,{k:round(Q(M@(rho*(1+a*x))-f),1) for k,x in P.items()})
r=np.random.default_rng(5); q=[Q(r.normal(0,np.sqrt(np.where(use,e2,0)))) for _ in range(4000)]
print("noise only: mean",round(np.mean(q),2),"share above 18.2:",np.mean(np.array(q)>18.2),"max",round(max(q),1))
