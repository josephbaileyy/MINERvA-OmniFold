"""Integrated cross sections, standard errors, counts, nonpositive cells and ratio moves."""
from pathlib import Path
from itertools import combinations
import hashlib
from math import fsum,prod
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from independent import ROOT,SOURCE,AXES,SHAPE,N,need,ratio,controls


def unpack(block,negative):
    i=np.asarray(block["cell"],dtype=np.int64)
    need(i.ndim==1 and len(i)==len(set(i)) and ((0<=i)&(i<N)).all(),"bad cell index")
    result=[]
    for k in ("xsec","sumw2","events"):
        values=np.asarray(block[k])
        need(values.shape==i.shape and np.isfinite(values).all(),"sparse column "+k)
        if k=="events":
            need((values>0).all() and values.dtype.kind in "iu","event counts")
        else:
            need((values<=0).all() if negative and k=="xsec" else (values>=0).all(),"sign "+k)
        dense=np.zeros(N,dtype=np.int64 if k=="events" else np.float64)
        dense[i]=values
        result.append(dense)
    return tuple(result)


class Bins:
    """List the contributing fine indices for each output bin, in output order."""
    def __init__(self,labels,shape,keep=None):
        order=np.argsort(labels,kind="stable")
        bins=np.arange(prod(shape)) if keep is None else keep
        lo,hi=[np.searchsorted(labels[order],bins,side=side) for side in ("left","right")]
        self.rows=[order[a:b] for a,b in zip(lo,hi)]
        self.shape=shape

    def sums(self,col):
        if col.dtype.kind in "iu":
            return np.array([col[i].sum(dtype=np.int64) for i in self.rows]).reshape(self.shape)
        return np.array([fsum(col[i]) for i in self.rows]).reshape(self.shape)


def make_bins(grid):
    out={"total":Bins(np.zeros(N,dtype=int),())}
    for sub in [*combinations(range(5),1),*combinations(range(5),2),(0,1,2)]:
        shape=tuple(SHAPE[j] for j in sub)
        label=np.ravel_multi_index(tuple(grid.fine[j] for j in sub),shape)
        out["_".join(AXES[j] for j in sub)]=Bins(label,shape)
    out["regions16"]=Bins(grid.region,(16,))
    out["joint72"]=Bins(grid.joint,(72,),grid.ids)
    return out


def projections(out,prefix,fine,bins,corrected):
    x,var,events=fine
    for name,b in bins.items():
        v=b.sums(x)
        n=b.sums(events)
        tag=prefix+"__"+name+"__"
        out[tag+"xsec"]=v
        out[tag+"error"]=np.sqrt(b.sums(var))
        out[tag+"events"]=n
        if corrected:
            out[tag+"nonpos"]=np.flatnonzero((v<=0)&(n>0))


def below(out,prefix,mask,fine):
    x,var,n=fine
    bad=mask & (n>0) & (x<=0)
    ids=np.flatnonzero(bad)
    den=fsum(x[mask])
    num=fsum(x[bad])
    for k,array in dict(mask=mask,nonpos=ids,xsec=x[bad],error=np.sqrt(var[bad]),events=n[bad],
                        sum=num,total=den,share=num/den if den else np.nan).items():
        out[prefix+"__"+k]=array


def movement(out,bins,start,used,old,new):
    den=np.where(used,start,0.)
    num=den*np.square(new-old)
    for name,b in bins.items():
        if name in ("total","joint72","pt_pz_eavail"):continue
        w=b.sums(den)
        avg=np.divide(b.sums(num),w,where=w!=0,out=np.full(w.shape,np.nan))
        need(not np.any(avg<0),"negative mean square")
        out["D__"+name]=np.sqrt(avg)
        out["Dweight__"+name]=w


def prepare():
    for line in (SOURCE/"in-SHA256SUMS").read_text().splitlines():
        h,name=line.split()
        need(hashlib.sha256((SOURCE/name).read_bytes()).hexdigest()==h,"source digest "+name)
    a,grid,today,genie,used,start,base,current=controls()
    ctrl=ROOT/"control.npz"
    need(hashlib.sha256(ctrl.read_bytes()).hexdigest()=="bcd7c42467deb1728f5397642101d014f36ec1e4a43ff32ae9adc9e8cd851c07","control file changed")
    with np.load(ctrl,allow_pickle=False) as saved:
        for k,v in current.items():
            need(np.array_equal(v,saved[k]),"today control changed")
    today["gen135"]=unpack(a["at_135"]["as_now"],False)
    negative={**a["negative"],"gen135":a["at_135"]["negative"]}
    bins=make_bins(grid)
    out={"joint72_ids":grid.ids,"variants":np.array(list(today))}
    for name,raw in today.items():
        delta=unpack(negative[name],True)
        original=grid.integrate(raw)
        fixed=grid.integrate(tuple(x+y for x,y in zip(raw,delta)))
        projections(out,name+"__today",original,bins,False)
        projections(out,name+"__corrected",fixed,bins,True)
        mask=base & (genie[0]>0)
        below(out,name+"__fineA",mask & (original[0]>0),fixed)
        below(out,name+"__fineB",mask,fixed)
        if name=="gen":
            updated=ratio(fixed,genie,base,grid.joint,start)
    for label,record in [("today",current),("corrected",updated)]:
        for k,x in record.items():out[k+"_"+label]=x
    movement(out,bins,start,used,current["r"],updated["r"])
    return out


if __name__=="__main__":
    with (ROOT/"numbers.npz").open("xb") as f:
        np.savez_compressed(f,**prepare())
