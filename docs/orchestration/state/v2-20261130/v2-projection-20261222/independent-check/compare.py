"""My comparison of the two programs' outputs, at the limits fixed beforehand."""
import hashlib, sys
import numpy as np
from pathlib import Path
A, B = (Path(x) for x in sys.argv[1:3])  # my check-outputs.npz, ens-build's ours.npz
h=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert h(A)=='945c3ef3785b26301dc49d12cacc8b841d05ec522677220c5c8afe55cff790bf' and h(B)=='75f437c1de60be0d11715faf5483415dfe8a33a8f580310474044a9d9427b924'
def compare(a,b):
    """name -> worst difference over its limit (above 1 = over)"""
    assert set(a)==set(b),set(a)^set(b)
    out={}
    for k in sorted(a):
        x,y=np.asarray(a[k]),np.asarray(b[k])
        if x.shape!=y.shape: out[k]=np.inf; continue
        if x.size==0: out[k]=0.; continue
        last=k.split('/')[-1]
        if last in('cells','empty','neighbour_pairs') or k=='stat/closer_of_30': out[k]=0. if np.array_equal(x,y) else np.inf; continue
        x,y=x.astype(float),y.astype(float); d=np.abs(x-y)
        if not(np.isfinite(x).all() and np.isfinite(y).all()): out[k]=np.inf; continue
        if last=='V' or k=='C16_total':
            s=np.sqrt(np.diag(x)); lim=1e-12*np.outer(s,s)
        elif '/sigma/' in k: lim=1e-12*np.sqrt(np.diag(a[k.split('/')[0]+'/V']))
        elif last in('neighbour_correlation','neighbour_median'): lim=1e-12
        elif k.startswith('drawn/'): lim=1e-10*np.maximum(abs(x),abs(y))
        else: lim=np.maximum(1e-12*np.maximum(abs(x),abs(y)),1e-14*abs(x).max())
        with np.errstate(divide='ignore',invalid='ignore'): out[k]=float(np.max(np.where(d==0,0,d/lim)))
        if k=='stat/agreement' and not np.array_equal(x[1:],y[1:]): out[k]=np.inf
    return out
a,b=({k:z[k] for k in z.files} for z in (np.load(A),np.load(B)))
r=compare(a,b); over={k:v for k,v in r.items() if v>1}
print(len(r),'arrays; over a limit:',over); print('closest to its limit:',sorted(((round(v,4),k) for k,v in r.items()),reverse=True)[:6]); print('bit for bit equal:',sum(np.array_equal(a[k],b[k]) for k in a))
# would it notice? one 3e-12 (or 3e-10 for drawn) change in every array that is a float, one at a time
missed=[]
for k in a:
    c=dict(b); y=np.array(b[k])
    if y.size==0 or not np.any(y): continue
    if y.dtype.kind in 'iu' or k=='stat/closer_of_30': y=y+(np.arange(y.size).reshape(y.shape)==0)
    else:
        i=np.unravel_index(np.argmax(np.abs(y)),y.shape); y=y.astype(float)
        e=3e-10 if k.startswith('drawn/') else 3e-12
        step=e*np.abs(y[i])
        if '/sigma/' in k: step=e*np.sqrt(a[k.split('/')[0]+'/V'][i[0],i[0]])
        if 'neighbour' in k: step=e
        y[i]+=step if np.abs(b[k][i]-a[k][i]+step)>=step*.99 else -step
    c[k]=y
    if compare(a,c)[k]<=1: missed.append(k)
print('planted changes missed:',missed)
