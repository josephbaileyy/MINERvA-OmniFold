"""Size of the stand-in weight's leftover, from committed records: within-cell variation, tested by merging fine cells.
push_c is the central 139 unfolded/prior ratio per fine cell; v and t are Flux universe 0's stand-in and real truth weights."""
raise SystemExit("REFUSED: this sums the version 2 central result over axes; not before V2-PROJ FIRST NUMBER GO (ruling FS4-RATIOS-1222)")
import tarfile,io,re,base64,hashlib,sys,numpy as np
TAR,CEN=sys.argv[1:3]
d={}
for m in (t:=tarfile.open(TAR)):
    if m.name.endswith('.npz'): d[m.name[:-4]]=dict(np.load(io.BytesIO(t.extractfile(m).read())).items())
txt=open(CEN).read()
m=[b for b in re.finditer(r"^== FILE (\S+) (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n([A-Za-z0-9+/=\n]*?)^== END \1 \2$",txt,re.M) if b[3].startswith('91a5ae1c')]
raw=base64.b64decode(m[0][5].replace('\n','')); assert hashlib.sha256(raw).hexdigest()==m[0][3]
x=np.load(io.BytesIO(raw)); xs=x['xsec_flat'].astype(float).reshape(14,16,7,7,6)
E=[d['bank'][f'edges_{i}'] for i in range(5)]; vol=np.ones((1,)*5)
for i,e in enumerate(E): vol=vol*np.diff(e).reshape([-1 if j==i else 1 for j in range(5)])
flux=d['period_ALL']['flux'].reshape(-1,1,1,1,1)
den=d['detector']['denom_nd']; t=d['bank']['denom_nd']; v=d['bank']['fine_sumw']; cv=d['detector']['fine_sumw']
N=xs*vol*flux; ok=(den>0)&(t>0)&(v>0); push=np.where(ok,N/np.where(ok,den,1),0); push/= (push*den).sum()/den.sum()
print('push quantiles over cells (weight>1e-5)',np.round(np.quantile(push[ok&(den>1e-5*den.sum())],[0,.05,.5,.95,1]),3))
def merge(a,ax,k):
    n=a.shape[ax]; return np.add.reduceat(a,np.arange(0,n,k),axis=ax)
def leftover(ks):
    """cells merged ks[i]-fold: extraction of a merged cell with stand-in weights over the exact one"""
    A,B,C,D=push*v,v,push*t,t
    for ax,k in enumerate(ks): A,B,C,D=[merge(q,ax,k) for q in (A,B,C,D)]
    s=B>0; est=np.where(s,A/np.where(s,B,1)*D,0); return est,C
def show(name,ks):
    est,C=leftover(ks); g=C>1e-5*C.sum(); r=est[g]/C[g]-1; w=C[g]
    print(f'{name:34s} cells {g.sum():5d}  weighted mean|r| {np.sum(abs(r)*w)/w.sum():.2e}  weighted rms {np.sqrt(np.sum(r*r*w)/w.sum()):.2e}  max {abs(r).max():.2e}  total {est.sum()/C.sum()-1:+.2e}')
    return est,C
for n,ks in (('fine cells (exact by construction)',(1,)*5),('pT x2',(2,1,1,1,1)),('p|| x2',(1,2,1,1,1)),('Eavail x2',(1,1,2,1,1)),('q3 x2',(1,1,1,2,1)),('W x2',(1,1,1,1,2)),('all x2',(2,)*5),('all x4',(4,)*5),('one cell',(99,)*5)): show(n,ks)
# merged-by-2 leftover, summed to one-dimensional spectra: the size a projection would see
est,C=leftover((2,)*5)
for ax,nm in enumerate(('pT','p||','Eavail','q3','W')):
    o=tuple(i for i in range(5) if i!=ax); print('all x2, spectrum in',nm,np.round(1e4*(est.sum(o)/C.sum(o)-1),2),'x1e-4')
r=t/np.where(cv>0,cv,1); s=ok&(d['detector']['fine_n']>1000); print('the universe itself: real weight / central, 5-95%',np.round(np.quantile(r[s],[.05,.5,.95]),3))
