"""Read only the supplied simulation outputs. No fit or data input."""
from pathlib import Path
from itertools import combinations
from math import fsum, prod
import hashlib
import json
import sys
import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parents[1]/"in/independent-gibuu"
AXES = ("pt","pz","eavail","q3","W")
SHAPE = (14,16,7,7,6)
N = prod(SHAPE)
FIELDS = ("xsec_flat","sumw2_flat","nevt_flat")


def need(test, msg):
    if not test:
        raise ValueError(msg)


def read_log(path):
    lines = path.read_text().splitlines()
    need(lines[-1]=="read rc=0","bad last line")
    begin,end = "BEGIN NEGATIVE-WEIGHTS","END NEGATIVE-WEIGHTS"
    need(lines.count(begin)==lines.count(end)==1 and lines.index(end)==lines.index(begin)+2,"bad frame")
    entry = json.loads(lines[lines.index(begin)+1])
    need(entry["faults"]==[], "reported faults")
    need(len(entry["as_now"])==9 and entry["as_now"].keys()==entry["negative"].keys(),"variant names")
    return entry


def load_prediction(path, expected=None):
    with np.load(path,allow_pickle=False) as z:
        x = tuple(z[k] for k in FIELDS)
    need(all(t.shape==(N,) and t.dtype.str=="<f8" and np.isfinite(t).all() for t in x),"prediction layout")
    if expected is not None:
        need([hashlib.sha256(t.tobytes()).hexdigest() for t in x]==expected,"array pin "+path.name)
    need((x[1]>=0).all() and (x[2]>=0).all() and (x[2]==np.floor(x[2])).all(),"variance or event count")
    return x[0],x[1],x[2].astype(np.int64)


class Grid:
    def __init__(self,b):
        need(tuple(b["axes"])==AXES,"axes")
        self.fine = np.indices(SHAPE).reshape(5,-1)
        self.center = []
        self.volume = np.ones(N)
        for n,key,index in zip(SHAPE,AXES,self.fine):
            e=np.array(b["fine_edges"][key],float)
            need(len(e)==n+1 and (np.diff(e)>0).all(),"fine edges")
            self.volume *= np.diff(e)[index]
            self.center.append((e[index]+e[index+1])/2)
        def boxes(section,n):
            result=np.zeros(N,np.int64)
            for key,centers in zip(AXES,self.center):
                edges=np.asarray(section["edges"][key])
                need(len(edges)==n+1 and (np.diff(edges)>0).all(),"coarse edges")
                need(((centers>=edges[0]) & (centers<edges[-1])).all(),"outside")
                result = n*result+np.searchsorted(edges[1:-1],centers,side="right")
            return result
        self.joint = boxes(b["joint"],3)
        self.region = np.array(b["regions16"]["box_to_region"])[boxes(b["regions16"],2)]
        self.ids = np.array(b["joint"]["used_for_gibuu"])
        need(len(set(self.ids))==72 and np.all((0<=self.ids)&(self.ids<243)),"joint subset")
        need(set(self.region)==set(range(-1,16)),"region mapping")

    def integrate(self,raw):
        x,var,n=raw
        return x*self.volume,var*np.square(self.volume),n


def ratio(g,e,base,joint,start):
    x,v,_=g
    y,w,_=e
    eligible=base & (x>0) & (y>0)
    active=np.flatnonzero(eligible)
    uncertainty=np.sqrt(v[active]/np.square(x[active])+w[active]/np.square(y[active]))
    own=active[uncertainty<=.05]
    rest=active[uncertainty>.05]
    q=np.ones_like(x)
    mode=np.zeros(len(x),dtype=np.uint8)
    q[own]=x[own]/y[own]
    mode[own]=1
    for group in np.unique(joint[rest]):
        which=rest[joint[rest]==group]
        a,b,c,d=(fsum(col[which]) for col in (x,y,v,w))
        if (c/a**2+d/b**2)**.5<=.05:
            q[which]=a/b
            mode[which]=2
    mask=mode>0
    num=fsum(start[mask])
    den=fsum(start[mask]*q[mask])
    need(num>0 and den>0,"no normalization")
    k=num/den
    q[mask]*=k
    need(np.isfinite(q).all() and np.isclose(fsum(start[mask]*q[mask]),num,rtol=2e-14,atol=0),"normalization")
    return dict(k=np.float64(k),r=q,mode=mode,counts=np.bincount(mode,minlength=3)[[1,2,0]])


def controls():
    a=read_log(SOURCE/"s.out")
    names=sorted(a["as_now"])
    need({p.stem for p in SOURCE.glob("gibuu_C12_*.npz")}=={"gibuu_C12_"+v for v in names},"file set")
    today={v:load_prediction(SOURCE/f"gibuu_C12_{v}.npz",a["as_now"][v]) for v in names}
    print("PASS log frame and faults, every current array matches as_now")
    grid=Grid(json.loads((SOURCE/"bins.json").read_bytes()))
    genie=grid.integrate(load_prediction(SOURCE/"genie_cv_gen.npz"))
    with np.load(SOURCE/"ratio-cells.npz",allow_pickle=False) as z:
        used,start=z["used"],z["start"]
    need(used.shape==start.shape==(N,) and used.dtype==bool and np.isfinite(start).all(),"ratio fields")
    base=used & (grid.center[1]<10)
    current=ratio(grid.integrate(today["gen"]),genie,base,grid.joint,start)
    return a,grid,today,genie,used,start,base,current


if __name__=="__main__":
    result=controls()[-1]
    with (ROOT/"control.npz").open("xb") as f:
        np.savez(f,**result)
    print("Current control ready")
