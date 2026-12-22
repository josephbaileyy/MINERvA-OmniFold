"""Fewest nodes for T1's 202 main rows (and the 20 fallback rows) with four memory classes; <=8 rows and <=LIMIT GiB of measured peaks per node."""
import itertools,numpy as np
from scipy.optimize import milp,LinearConstraint,Bounds
C=dict(Rs=32,Ro=59,Bs=52,Bo=59)
def solve(S,Ro=29.20,Bs=15.81,Bo=11.52,limit=192.,counts=(32,59,52,59),lanes=8,minmax=True):
    pk=np.array([S,Ro,Bs,Bo]); comp=np.array([c for c in itertools.product(range(lanes+1),repeat=4) if 0<sum(c)<=lanes]); ld=comp@pk
    def n(lim):
        m=ld<=lim+1e-9; A=comp[m]
        r=milp(np.ones(len(A)),constraints=LinearConstraint(A.T,lb=counts),integrality=np.ones(len(A)),bounds=Bounds(0,np.inf),options=dict(time_limit=20))
        return (int(round(r.fun)),A,r.x.round().astype(int)) if r.x is not None else (None,)*3
    k,A,x=n(limit)
    if minmax and k:                                   # smallest per-node load at that node count, 1 GiB steps
        lo=limit
        while lo>100:
            k2,A2,x2=n(lo-2)
            if k2!=k: break
            lo-=2;A,x=A2,x2
        return k,lo,{tuple(int(v) for v in A[i]):int(x[i]) for i in np.flatnonzero(x)}
    return k,limit,None
if __name__=='__main__':
    print('average load / 192:',{S:round((32*S+59*29.2+52*15.81+59*11.52)/192,2) for S in(33.7,36,38,40,42,44,46)})
    for S in (33.7,36,38,40,42,44,46,48): print('S',S,*solve(S,minmax=S in(33.7,42)),flush=True)
    for S in (33.7,38.4,42,48): print('fallback S',S,solve(S,counts=(20,0,0,0),minmax=False)[0])
