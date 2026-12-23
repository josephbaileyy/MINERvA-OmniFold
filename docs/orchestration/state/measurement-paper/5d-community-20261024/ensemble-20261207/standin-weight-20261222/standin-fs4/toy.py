"""The stand-in weight inside the unfolding: the production loop (omnifold_nn_core.omnifold_loop, LightGBM, 5 iterations) on a synthetic
sample. Truth cells follow the central 139 truth; the pseudo-data's truth is the prior times an invented smooth function; the universe weight per
cell is Flux universe 0's; the reconstruction probability per (pT, p||) bin is fitted from Flux 0's two histograms. Positions inside a cell, the
smearing and the hidden classes are invented. usage: toy.py TAR - REPO SCENARIO SEED N"""
import warnings; warnings.filterwarnings("ignore")
import sys,io,re,base64,tarfile,json,numpy as np
TAR,CEN,REPO,SC,SEED,N=sys.argv[1:7]; SEED,N=int(SEED),int(N)
sys.path[:0]=[REPO+'/nd-unfolding']
import omnifold_nn_core as onc, s5c_unfold as su
if SC!='hard': raise SystemExit("REFUSED: these scenarios draw the pseudo-data from the version 2 central result and sum it over axes (ruling FS4-RATIOS-1222)")
d={}
for m in (t:=tarfile.open(TAR)):
    if m.name.endswith('.npz'): d[m.name[:-4]]=dict(np.load(io.BytesIO(t.extractfile(m).read())).items())
shape=(14,16,7,7,6)
E=[d['bank'][f'edges_{i}'] for i in range(5)]; vol=np.ones((1,)*5)
for i,e in enumerate(E): vol=vol*np.diff(e).reshape([-1 if j==i else 1 for j in range(5)])
den=d['detector']['denom_nd']; cv=d['detector']['fine_sumw']; tt=d['bank']['denom_nd']; vv=d['bank']['fine_sumw']
ok=(den>0)&(d['detector']['fine_n']>30)
g=[np.linspace(-1,1,n) for n in shape]; G=np.meshgrid(*g,indexing='ij')
push=np.exp(.2*np.sin(2*G[0]+1)-.15*G[1]+.15*G[4]*G[2]-.1*G[3])                            # invented: no measured result is read
push=np.clip(push/((push*den)[ok].sum()/den[ok].sum()),.3,3)
ucell=np.where(ok,tt/np.where(ok,den,1),1)
dn,dd=np.where(ok,vv-cv,0),np.where(ok,tt-den,0)
num,dnm=(dn*dd/np.where(ok,den,1)).sum((2,3,4)),(dd*dd/np.where(ok,den,1)).sum((2,3,4))
eff=np.clip(num/np.where(dnm>0,dnm,1),.05,.95)
rng=np.random.default_rng(SEED)
def sample(n,extra):
    c=rng.choice(den.size,n,p=(np.where(ok,den,0)*extra).ravel()/(np.where(ok,den,0)*extra).sum()); ix=np.array(np.unravel_index(c,shape)).T
    x=np.empty((n,5),np.float32)
    for a,e in enumerate(E):
        lo,hi=e[ix[:,a]],np.minimum(e[ix[:,a]+1],e[ix[:,a]]+3*np.diff(e)[max(0,len(e)-3)]) if a>=2 else e[ix[:,a]+1]
        x[:,a]=lo+(hi-lo)*rng.random(n)
    k=rng.random(n)<(0.1+0.08*ix[:,4]) if SC in ('process','hard') else np.zeros(n,bool)          # a hidden interaction class, more common at high W
    p=eff[ix[:,0],ix[:,1]]*np.where(k,.5 if SC=='hard' else .8,1); reco=rng.random(n)<p
    s=np.array([.05,.05,.2,.15,.15]); y=x*(1+s*rng.standard_normal((n,5)))
    y[:,2]*=np.where(k,.6 if SC=='hard' else .85,1)
    if SC=='hard': y[:,4]*=np.where(k,.6,1)
    return x,y.astype(np.float32),reco,ix,k
x,y,reco,ix,k=sample(N,np.ones(shape)); xd,yd,rd,_,_=sample(N,push)
u=ucell[tuple(ix.T)]
if SC=='flux': u=u*np.exp(.05*rng.standard_normal(N))                                  # a hidden neutrino-energy part
if SC=='flux3': u=1+3*(u-1)                                                              # three times universe 0's shift
if SC in ('process','hard'): u=np.where(k,2. if SC=='hard' else 1.5,1.)
real=u.astype(float); stand=np.where(reco,real,1.); one=np.ones(N)
def H(w): return np.histogramdd(x.astype(float),bins=E,weights=w)[0]
def run(w):
    rec=[]
    with su.estimator_config(su.config_params('deterministic',2),rec):
        _,p=onc.omnifold_loop(x,y,yd[rd],reco,np.ones(N,bool),np.ones(int(rd.sum()),bool),5,kind='lgbm',MCgen_weights=w,MCreco_weights=w,measured_weights=None,seed=42,verbose=False)
    return p
D=H(real)
def ext(w): p=run(w); o=H(w); return np.where(o>0,H(p*w)/np.where(o>0,o,1),0)*D
a,r,z=ext(stand),ext(real),ext(real*(1+1e-4*rng.standard_normal(N)))
p=run(one); c0=H(p)
sys.path.insert(0,REPO+'/nd-unfolding/pv-ladder')
import s1_assemble as s1
U=s1.functional_matrix(s1.fine_map(__import__('pathlib').Path(REPO)/'nd-unfolding/pv-ladder/readouts/h2_definition.json'))
M=(U.reshape(-1,*shape)/vol).reshape(U.shape[0],-1)                                      # yields -> 16-cell sums (flux flat here)
A,R,C,Z=(M@q.ravel() for q in (a,r,c0,z))
g=D>2e-4*D.sum()
import warnings
print(json.dumps({'scenario':SC,'seed':SEED,'n':N,'missed':round(float(1-reco.mean()),3),'max|c-1| 16':round(float(abs((M@H(stand).ravel())/(M@D.ravel())-1).max()),4),
 'leftover16_max':float(abs(A/R-1).max()),'leftover16_rms':float(np.sqrt(np.mean((A/R-1)**2))),'shift16_max':float(abs(R/C-1).max()),'shift16_rms':float(np.sqrt(np.mean((R/C-1)**2))),
 'null16_rms':float(np.sqrt(np.mean((Z/R-1)**2))),'null16':[round(float(v),5) for v in Z/R-1],'shift16':[round(float(v),5) for v in R/C-1],'fine_wrms':float(np.sqrt(np.average((a[g]/r[g]-1)**2,weights=D[g]))),'leftover16':[round(float(v),5) for v in A/R-1]}))
