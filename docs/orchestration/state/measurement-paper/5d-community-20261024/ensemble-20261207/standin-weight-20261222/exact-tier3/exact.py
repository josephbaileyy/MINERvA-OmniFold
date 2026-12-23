"""Noise-free binned OmniFold loop (each fit replaced by its exact conditional mean): stand-in vs real weights for missed events.
x truth bins, y reco bins, hidden class k in {0,1}. Same update rules as omnifold_nn_core.omnifold_loop, including the UNWEIGHTED regression."""
import numpy as np
nx,ny=12,16
xc=(np.arange(nx)+.5)/nx; ye=np.linspace(0,1.3,ny+1)
from math import erf
Phi=np.vectorize(lambda t:.5*(1+erf(t/2**.5)))
def smear(scale,res):
    S=np.empty((nx,ny))
    for i,x in enumerate(xc):
        c=Phi((ye-scale*x)/(res*x+.02)); c[0],c[-1]=0,1; S[i]=np.diff(c)
    return S
def loop(P,u,eff,Sm,data,n,standin,wreg):
    # P[x,k] event counts, u[x,k] universe weight, eff[x,k], Sm[k][x,y]
    push=np.ones(nx); R=P*eff; M=P*(1-eff); wm=np.ones_like(u) if standin else u
    for _ in range(n):
        mc=sum(((push*R[:,k]*u[:,k])[:,None]*Sm[k]).sum(0) for k in (0,1)); nw=data/mc
        e=np.stack([Sm[k]@nw for k in (0,1)],1)                      # E[new_w | x,k] for reconstructed events
        r=R*u if wreg else R; b=(r*e).sum(1)/r.sum(1)                 # the regression's value at x
        push=push*((R*u*e).sum(1)+b*(M*wm).sum(1))/((R*u).sum(1)+(M*wm).sum(1))
    return push
def case(w,effr,resp,eff0=.6,res=.2,f=(.1,.5),mix=1.,slope=.4,n=5):
    fr=np.linspace(*f,nx); P=np.stack([1-fr,fr],1)*np.exp(-((xc-.4)/.3)**2)[:,None]
    u=np.stack([np.ones(nx),np.full(nx,w)],1)
    eff=np.stack([np.full(nx,eff0),np.full(nx,eff0*effr)],1); Sm=(smear(1,res),smear(resp,res))
    T=P*np.exp(slope*np.sin(5*xc))[:,None]*np.array([1,mix]); data=sum(((T[:,k]*eff[:,k])[:,None]*Sm[k]).sum(0) for k in (0,1))
    D=(P*u).sum(1); v=(P*eff*u+P*(1-eff)).sum(1); C=loop(P,np.ones_like(u),eff,Sm,data,n,False,False)*P.sum(1)
    out=[]
    for wreg in (False,True):
        a,r=(loop(P,u,eff,Sm,data,n,s,wreg)*D for s in (True,False)); L=a/r-1; q=r/C-1
        out+= [abs(L).max(),(L*q).sum()/(q*q).sum()]
    return abs(v/D-1).max(),np.sqrt(np.mean(q*q)),abs(q).max(),*out
print("case                                    n   max|c-1| shift_rms shift_max | as coded: max left, slope | weighted regression: max left, slope")
for nm,kw in {"fs4 'process' (1.5, eff .8, resp .85)":dict(w=1.5,effr=.8,resp=.85),"same, eff0 .3":dict(w=1.5,effr=.8,resp=.85,eff0=.3),
 "stronger class (1.5, .5, .6)":dict(w=1.5,effr=.5,resp=.6),"stronger, eff0 .3":dict(w=1.5,effr=.5,resp=.6,eff0=.3),"stronger, w 2":dict(w=2,effr=.5,resp=.6),
 "stronger, w .5":dict(w=.5,effr=.5,resp=.6),"stronger, class up in data too":dict(w=1.5,effr=.5,resp=.6,mix=1.5),"no response difference":dict(w=1.5,effr=.5,resp=1.)}.items():
    for n in (5,50,2000):
        z=case(n=n,**kw); print(f"{nm:38s} {n:5d} {z[0]:.4f}  {z[1]:.4f}  {z[2]:.4f} | {z[3]:.5f} {z[4]:+.4f} | {z[5]:.6f} {z[6]:+.5f}")
