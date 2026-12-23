import tarfile,io,json,sys,numpy as np
t=tarfile.open(sys.argv[1]); d={}
for m in t:
    if m.name.endswith('.npz'): d[m.name[:-4]]=dict(np.load(io.BytesIO(t.extractfile(m).read())).items())
E=[d['bank'][f'edges_{i}'] for i in range(5)]
def q(x): return np.round(np.quantile(x,[0,.01,.1,.5,.9,.99,1]),5)
b,c=d['bank'],d['detector']; nz=(c['denom_nd']>0)&(b['denom_nd']>0)
n=c['fine_n'][nz]
rn=b['fine_sumw'][nz]/c['fine_sumw'][nz]; rd=b['denom_nd'][nz]/c['denom_nd'][nz]; cc=rn/rd
print('total num ratio',b['fine_sumw'].sum()/c['fine_sumw'].sum(),'den ratio',b['denom_nd'].sum()/c['denom_nd'].sum(),'c total',b['fine_sumw'].sum()/b['denom_nd'].sum())
print('num ratio q',q(rn)); print('den ratio q',q(rd)); print('c q',q(cc))
w=c['denom_nd'][nz]; print('weighted mean|c-1|',(abs(cc-1)*w).sum()/w.sum(), 'corr(rn,rd) weighted-ish', np.corrcoef(rn[n>1000],rd[n>1000])[0,1])
for lo,hi in((1,10),(10,100),(100,1000),(1000,1e4),(1e4,1e9)):
    s=(n>=lo)&(n<hi); print(lo,hi,s.sum(),'c-1: mean %.2e sd %.2e max %.2e; rn sd %.2e; expect sd(wt)/sqrt n'%((cc[s]-1).mean(),(cc[s]-1).std(),abs(cc[s]-1).max(),rn[s].std()))
c5=np.full(nz.shape,np.nan)
for ax,nm in enumerate(('pt','pz','ea','q3','W')):
    o=tuple(i for i in range(5) if i!=ax)
    print(nm,'c-1 by bin %',np.round(100*(b['fine_sumw'].sum(o)/b['denom_nd'].sum(o)-1),2),'| num ratio',np.round(b['fine_sumw'].sum(o)/c['fine_sumw'].sum(o),3),'| den ratio',np.round(b['denom_nd'].sum(o)/c['denom_nd'].sum(o),3))
for nm in ('period_PB','period_PA','period_PC','detector'):
    a=d[nm]; m=a['denom_nd']>0; r=a['fine_sumw'][m]/a['denom_nd'][m]-1; k=np.argsort(-abs(r))[:6]; idx=np.argwhere(m)[k]
    print(nm); [print('  ',tuple(int(v) for v in i),'c-1=%.3e'%r[j],'n',int(a['fine_n'][tuple(i)]),'share of xsec %.1e'%(a['denom_nd'][tuple(i)]/a['denom_nd'].sum())) for i,j in zip(idx,k)]
print('--- proxy test: numerator deviation / denominator deviation, cells with |den ratio-1|>2% and n>1000')
s=(abs(rd-1)>.02)&(n>1000); f=(rn[s]-1)/(rd[s]-1); print(s.sum(),'cells; ratio quantiles',q(f),'; share in [0,1]: %.4f'%((f>=0)&(f<=1)).mean())
