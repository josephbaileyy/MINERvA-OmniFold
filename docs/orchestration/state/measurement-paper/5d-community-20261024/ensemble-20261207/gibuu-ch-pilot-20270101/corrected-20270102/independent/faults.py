"""Plant faults in memory or in temporary synthetic files only."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import tempfile
import json
import numpy as np
from independent import ROOT,N,Grid,load_prediction,read_log,ratio
from products import unpack

def reject(fn, reason):
    try:
        fn()
    except ValueError as err:
        assert reason in str(err)
        return
    raise AssertionError(reason)

with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as d:
    path=Path(d)/"demo"
    names={str(i):[] for i in range(9)}
    obj={"faults":[],"as_now":names,"negative":names}
    clean="BEGIN NEGATIVE-WEIGHTS\n"+json.dumps(obj)+"\nEND NEGATIVE-WEIGHTS\nread rc=0\n"
    path.write_text(clean)
    assert read_log(path)==obj
    for bad,why in [(clean.replace("rc=0","rc=1"),"bad last line"),(clean+clean,"bad frame"),
                    (clean.replace('"faults": []','"faults": [1]'),"reported faults")]:
        path.write_text(bad)
        reject(lambda:read_log(path),why)
    z=Path(d)/"demo.npz"
    a=np.zeros(N)
    import hashlib
    h=hashlib.sha256(a.tobytes()).hexdigest()
    for change in range(-1,3):
        cols=[a.copy() for i in range(3)]
        if change>=0: cols[change][0]+=1
        np.savez(z,xsec_flat=cols[0],sumw2_flat=cols[1],nevt_flat=cols[2])
        if change<0: load_prediction(z,[h]*3)
        else: reject(lambda:load_prediction(z,[h]*3),"array pin")
s=dict(cell=[0,1],xsec=[-1.,-2.],sumw2=[1.,4.],events=[1,1])
unpack(s,True)
for field,bad,why in [("cell",[1,1],"bad cell"),("cell",[1,N],"bad cell"),("xsec",[-1.,2.],"sign"),
                      ("sumw2",[1.,-4.],"sign"),("events",[0,1],"event counts"),("events",[1],"sparse column")]:
    reject(lambda:unpack({**s,field:bad},True),why)
print("PASS malformed logs, changed array pins, sparse index, sign, variance, event faults")
g=np.array([1.,2.,4.,1.,1.,0.,1.])
v=np.array([.0025,.0144,.0576,1.,0.,0.,0.])
e=np.ones(7)
e[-1]=0
weights=np.arange(1.,8.)
valid=np.array([1,1,1,1,0,1,1],bool)
joint=np.array([0,0,0,1,0,0,0])
def calc(use):
    return ratio((g,v,None),(e,np.zeros(7),None),use,joint,weights)
r=calc(valid)
np.testing.assert_array_equal(r["mode"],[1,2,2,0,0,0,0])
np.testing.assert_array_equal(r["counts"],[1,2,4])
np.testing.assert_allclose(r["r"],[.375,1.125,1.125,1,1,1,1],rtol=0,atol=0)
reject(lambda:calc(valid & False),"no normalization")
print("PASS own threshold, disjoint pooling, excluded and fallback cells, no normalization")
