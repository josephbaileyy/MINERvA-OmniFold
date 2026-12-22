import sys,io,contextlib,json,glob,numpy as np
sys.path.insert(0,sys.argv[1])
with contextlib.redirect_stdout(io.StringIO()): import exact as X
rng=np.random.default_rng(3); rows=[]
for _ in range(1500):
    kw=dict(w=rng.uniform(.5,2),effr=rng.uniform(.4,1.2),resp=rng.uniform(.6,1.15),eff0=rng.uniform(.25,.8),res=rng.uniform(.05,.35),f=tuple(rng.uniform(.05,.6,2)),mix=rng.uniform(.6,1.6),slope=rng.uniform(-.6,.6))
    z=X.case(**kw); rows.append((z[3],z[3]/z[2],z[3]/z[0],z[0],z[2],z[5],abs(z[4])))
r=np.array(rows); print('random cases, 5 iterations: quantiles 50/90/99/100')
for i,n in enumerate(('largest leftover','over largest shift','over max|c-1|','max|c-1|','largest shift','leftover, weighted regression','|slope on shift|')): print(f'{n:32s}',np.quantile(r[:,i],[.5,.9,.99,1]).round(6))
rows=[]
print('--- control fairness from the saved LightGBM runs (shared real-weight run: corr should be 0.5 and var(L-Z)=var(L)=var(Z) if the noise is saturated)')
D={}
for f in sorted(glob.glob(sys.argv[2]+'/*.txt')):
    if f.endswith('.err.txt'): continue
    d=json.loads([l for l in open(f) if l.startswith('{')][-1]); D.setdefault(d['scenario'],[]).append(d)
allL,allZ=[],[]
for s,v in D.items():
    L,Z=(np.array([d[k] for d in v]) for k in('leftover16','null16')); allL.append(L); allZ.append(Z)
    print(s,'rms L %.5f Z %.5f L-Z %.5f corr %.2f | seed-averaged L-Z largest cell %.5f, largest |t| (3 dof) %.1f'%(np.sqrt((L**2).mean()),np.sqrt((Z**2).mean()),np.sqrt(((L-Z)**2).mean()),np.corrcoef(L.ravel(),Z.ravel())[0,1],abs((L-Z).mean(0)).max(),abs((L-Z).mean(0)/((L-Z).std(0,ddof=1)/2)).max()))
L,Z=np.concatenate(allL),np.concatenate(allZ); b=[]
for _ in range(4000):
    i=rng.integers(0,12,12); b.append([np.corrcoef(L[i].ravel(),Z[i].ravel())[0,1],np.sqrt(((L[i]-Z[i])**2).mean()/(Z[i]**2).mean())])
b=np.array(b); print('all: rms L %.5f Z %.5f L-Z %.5f; corr %.2f (68%%: %.2f to %.2f); rms(L-Z)/rms(Z) %.2f (68%%: %.2f to %.2f)'%(np.sqrt((L**2).mean()),np.sqrt((Z**2).mean()),np.sqrt(((L-Z)**2).mean()),np.corrcoef(L.ravel(),Z.ravel())[0,1],*np.quantile(b[:,0],[.16,.84]),np.sqrt(((L-Z)**2).mean()/(Z**2).mean()),*np.quantile(b[:,1],[.16,.84])))
