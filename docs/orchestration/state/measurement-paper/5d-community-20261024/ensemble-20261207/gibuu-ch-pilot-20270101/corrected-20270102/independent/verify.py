"""Recalculate from the supplied inputs with separate reductions and bin indexing."""
from pathlib import Path
import json
from itertools import combinations
import numpy as np
from zipfile import ZipFile

src=Path('../../in/independent-gibuu')
assert ZipFile("numbers.npz").testzip() is None
with np.load("numbers.npz") as f:
    assert len(set(f.files))==len(f.files)
    z=dict(f)
def check(key,value):
    result=z.pop(key)
    assert result.shape==np.shape(value), key
    if result.dtype.kind=="f":
        np.testing.assert_allclose(result,value,rtol=1e-11,atol=0,equal_nan=True,err_msg=key)
    else:
        np.testing.assert_array_equal(result,value,err_msg=key)

b=json.loads((src/'bins.json').read_text())
log=json.loads((src/'s.out').read_text().split('BEGIN NEGATIVE-WEIGHTS\n')[1].splitlines()[0])
axes=b["axes"]
edges=[np.asarray(b["fine_edges"][a]) for a in axes]
shape=tuple(len(e)-1 for e in edges)
vol=np.array(1.,np.longdouble)
for e in edges:
    vol=np.multiply.outer(vol,np.diff(e))
vol=vol.ravel()
n=vol.size
centers=np.meshgrid(*[(e[:-1]+e[1:])/2 for e in edges],indexing="ij")
def coarse(section,m):
    coords=[np.digitize(c,b[section]["edges"][a])-1 for a,c in zip(axes,centers)]
    return np.ravel_multi_index(coords,(m,)*5).ravel()
rid=np.take(b["regions16"]["box_to_region"],coarse("regions16",2))
jid=coarse("joint",3)
ids=b["joint"]["used_for_gibuu"]
check("joint72_ids",ids)
def add(x,idx,length):
    s=np.zeros(length,dtype=x.dtype)
    np.add.at(s,idx,x)
    return s
def collect(x):
    yield 'total',x.sum()
    for group in [*combinations(range(5),1),*combinations(range(5),2),(0,1,2)]:
        yield '_'.join(axes[j] for j in group),x.reshape(shape).sum(axis=tuple(i for i in range(5) if i not in group))
    yield "regions16",add(x,rid+1,17)[1:]
    yield "joint72",add(x,jid,243)[ids]

def load(name):
    with np.load(src/(name+".npz")) as f:
        return [f[k].astype(dtype) for k,dtype in zip(["xsec_flat","sumw2_flat","nevt_flat"],[np.longdouble,np.longdouble,np.int64])]
def append(rows,sparse):
    for arr,col in zip(rows,["xsec","sumw2","events"]):
        np.add.at(arr,sparse["cell"],sparse[col])
with np.load(src/"ratio-cells.npz") as rc:
    used=rc["used"]
    start=rc["start"].astype(np.longdouble)
y,w,_=load("genie_cv_gen")
base=used & (centers[1].ravel()<10) & (y>0)
def ratios(x,v,label):
    def precise(a,b,c,d):
        with np.errstate(divide='ignore',invalid='ignore'):
            return np.hypot(np.sqrt(c)/a,np.sqrt(d)/b)<=.05
    active=base & (x>0)
    solo=active & precise(x,y,v,w)
    remaining=active & ~solo
    a,b,c,d=[add(col[remaining],jid[remaining],243) for col in (x*vol,y*vol,v*vol**2,w*vol**2)]
    pool=remaining & precise(a,b,c,d)[jid]
    mode=solo*1+pool*2
    ratio=np.ones(n,np.longdouble)
    ratio[solo]=x[solo]/y[solo]
    ratio[pool]=a[jid[pool]]/b[jid[pool]]
    keep=solo|pool
    k=start[keep].sum()/np.dot(ratio[keep],start[keep])
    ratio[keep]*=k
    for key,val in dict(k=k,r=ratio,mode=mode,counts=[solo.sum(),pool.sum(),(~keep).sum()]).items():
        check(key+'_'+label,val)
    return ratio

names=sorted(log["negative"])+["gen135"]
check("variants",names)
for name in names:
    if name=="gen135":
        rows=[np.zeros(n,dtype=d) for d in [np.longdouble,np.longdouble,np.int64]]
        append(rows,log["at_135"]["as_now"])
        delta=log["at_135"]["negative"]
    else:
        rows=load("gibuu_C12_"+name)
        delta=log["negative"][name]
    maskA=base & (rows[0]>0)
    for state in ["today","corrected"]:
        if state=="corrected":
            append(rows,delta)
        g,v,evt=rows
        if name=="gen":
            if state=="today": old=ratios(g,v,state)
            else: new=ratios(g,v,state)
        x=g*vol
        var=v*vol**2
        for (p,a),(_,c),(_,e) in zip(collect(x),collect(var),collect(evt)):
            tag="__".join([name,state,p,""])
            check(tag+"xsec",a)
            check(tag+"error",np.sqrt(c))
            check(tag+"events",e)
            if state=="corrected":
                check(tag+"nonpos",np.flatnonzero((a<=0)&(e>0)))
    for letter,mask in zip("AB",[maskA,base]):
        wrong=np.where(mask & (evt!=0) & (g<=0))[0]
        num=x[wrong].sum()
        den=x[mask].sum()
        for key,value in dict(mask=mask,nonpos=wrong,sum=num,total=den,share=num/den if den else np.nan,
                              xsec=x[wrong],error=np.sqrt(var[wrong]),events=evt[wrong]).items():
            check(name+"__fine"+letter+"__"+key,value)
print("PASS projections, event counts, ratios, masks, lists, shares")
for (p,a),(_,c) in zip(collect(start*used*(new-old)**2),collect(start*used)):
    if p in ("total","pt_pz_eavail","joint72"): continue
    check("Dweight__"+p,c)
    with np.errstate(invalid="ignore"):
        expected=np.sqrt(a/c)
    assert np.array_equal(np.isnan(expected),c==0)
    check("D__"+p,expected)
assert not z
print("PASS D, denominators, undefined bins and complete key inventory")
