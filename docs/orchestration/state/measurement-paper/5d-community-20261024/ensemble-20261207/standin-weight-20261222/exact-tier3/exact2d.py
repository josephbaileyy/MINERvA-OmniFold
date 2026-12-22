"""Noise-free binned loop in two truth variables (available energy e, W w), hidden class as in fs4's 'hard' case. Stand-in minus real, 5 iterations.
All spectra invented. Reports the signed slope of leftover on shift and the largest leftover, on coarse (e,w) blocks."""
import numpy as np
from math import erf
Phi=np.vectorize(lambda t:.5*(1+erf(t/2**.5)))
ne,nw,me,mw=14,12,18,16
ec=(np.arange(ne)+.5)/ne; wc=1+(np.arange(nw)+.5)/nw*1.5; ye=np.linspace(0,1.4,me+1); yw=np.linspace(.5,3.,mw+1)
def sm(c,edges,scale,res):
    T=np.stack([np.diff(np.r_[0,Phi((edges[1:-1]-scale*x)/(res*x*scale+.01)),1]) for x in c]); return T
def go(cw=2.,effr=.5,re=.6,rw=.6,eff0=.75,data=(.15,0.,0.),wreg=False,n=5,fr=(.1,.5),mix=1.,sp=(.35,1.3,.5)):
    Se=[sm(ec,ye,1,.2),sm(ec,ye,re,.2)]; Sw=[sm(wc,yw,1,.15),sm(wc,yw,rw,.15)]
    f=np.linspace(*fr,nw)[None,:]*np.ones((ne,1)); base=np.exp(-ec/sp[0])[:,None]*np.exp(-((wc-sp[1])/sp[2])**2)[None,:]
    P=np.stack([base*(1-f),base*f]); u=np.stack([np.ones((ne,nw)),np.full((ne,nw),cw)]); eff=np.array([eff0,eff0*effr])[:,None,None]*np.ones((1,ne,nw))
    ge,gw=np.linspace(-1,1,ne)[:,None],np.linspace(-1,1,nw)[None,:]
    T=P*np.exp(data[0]*ge*gw+data[1]*ge+data[2]*gw)*np.array([1,mix])[:,None,None]
    fold=lambda A:sum(Se[k].T@A[k]@Sw[k] for k in (0,1)); back=lambda r:np.stack([Se[k]@r@Sw[k].T for k in (0,1)])
    dat=fold(T*eff); R,M=P*eff,P*(1-eff)
    def loop(u,wm):
        p=np.ones((ne,nw))
        for _ in range(n):
            e=back(dat/fold(p*R*u)); q=R*u if wreg else R; b=(q*e).sum(0)/q.sum(0)
            p=p*((R*u*e).sum(0)+b*(M*wm).sum(0))/((R*u).sum(0)+(M*wm).sum(0))
        return p
    D=(P*u).sum(0); o=np.ones_like(u); blk=lambda A:np.add.reduceat(np.add.reduceat(A,[0,2,5,9],0),[0,3,6,9],1).ravel()
    a,r,c=blk(loop(u,o)*D),blk(loop(u,u)*D),blk(loop(o,o)*P.sum(0)); L,q=a/r-1,r/c-1
    return (L@q)/(q@q),L[abs(L).argmax()],q[abs(q).argmax()],np.sqrt((q*q).mean())
if __name__=='__main__':
    print('slope on shift, largest leftover (signed), largest shift (signed), shift rms')
    for nm,kw in {'hard, data as prior':dict(data=(0,0,0)),'hard, e*w term +.15 (as toy)':{},'hard, e*w term -.15':dict(data=(-.15,0,0)),'hard, e slope +.4':dict(data=(0,.4,0)),'hard, e slope -.4':dict(data=(0,-.4,0)),
      'hard, W slope +.4':dict(data=(0,0,.4)),'hard, W slope -.4':dict(data=(0,0,-.4)),'hard, only e response':dict(rw=1.),'hard, only W response':dict(re=1.),'class up in data x2':dict(mix=2.),'class response 1.3':dict(re=1.3,rw=1.2),
      'class weight .5':dict(cw=.5),'eff0 .9':dict(eff0=.9),'WEIGHTED regression, as toy':dict(wreg=True)}.items():
        print(f'{nm:32s}','%+.4f %+.5f %+.4f %.4f'%go(**kw))
    rng=np.random.default_rng(5); Z=np.array([go(cw=rng.uniform(.5,2),effr=rng.uniform(.4,1.2),re=rng.uniform(.6,1.2),rw=rng.uniform(.6,1.2),eff0=rng.uniform(.3,.9),data=rng.uniform(-.4,.4,3),fr=tuple(rng.uniform(.05,.6,2)),mix=rng.uniform(.6,1.6)) for _ in range(1500)])
    print('1500 random: slope negative in %.0f%%; |largest leftover|/|largest shift| 50/90/99/100%%:'%(100*(Z[:,0]<0).mean()),np.quantile(abs(Z[:,1]/Z[:,2]),[.5,.9,.99,1]).round(4),'slope 1/50/99%:',np.quantile(Z[:,0],[.01,.5,.99]).round(4))
    print('   most negative slope of the 1500: %+.4f'%Z[:,0].min())
    print("only fs4's hard class (weight 2, eff .5, response .6 on both, fraction .1 to .5), random spectra, data shapes and efficiencies:")
    for wreg in (False,True):
        Z=np.array([go(eff0=rng.uniform(.5,.95),data=rng.uniform(-.4,.4,3),sp=(rng.uniform(.1,1.),rng.uniform(1.,2.2),rng.uniform(.25,1.)),wreg=wreg) for _ in range(1500)])
        print('  weighted regression' if wreg else '  as coded','slope min/1/50/99/max%:',np.quantile(Z[:,0],[0,.01,.5,.99,1]).round(4),'negative in %.1f%%'%(100*(Z[:,0]<-1e-9).mean()),'|largest leftover|/|largest shift| 50/99/100%:',np.quantile(abs(Z[:,1]/Z[:,2]),[.5,.99,1]).round(4),'shift rms 1/99%:',np.quantile(Z[:,3],[.01,.99]).round(3))
