"""Pre-GO probe on simulation only: control 4 on the fetched histograms, and COUNTS of bins where a period truth is zero. Prints no projected value."""
import sys,hashlib,tarfile,io,numpy as np
from pathlib import Path
sys.path.insert(0,sys.argv[1]); import v2_projection as pj, v2_union_cells as uc
B=Path(sys.argv[2]); raw=(B/'ptruth-20261222T092229Z/s.out').read_bytes(); print('tar',hashlib.sha256(raw).hexdigest())
with tarfile.open(fileobj=io.BytesIO(raw)) as t: print([m.name for m in t if m.isreg()])
r=pj.completeness_control(raw,pj.PB_INPUT); print('control 4: failed',r['failed']); [print('  ',k,v) for k,v in r['largest'].items()]
empty=pj.empty_bins(pj.read_table(sys.argv[3])); bins=uc.v2_proj_binnings()
for P in ('PA','PB','PC','ALL'):
    a=np.load(B/f'build-20261222/truth_{P}.union.npz'); u=a['union_xsec']; out={}
    for k,b in bins.items():
        v=uc.grid(k,b['edges'],b['value'],b['reported'],b['restrict']).project(u); num=b['reported'] or range(v.size)
        z=[c for c,x in zip(num,v) if x==0 and c not in empty[k]]
        if z: out[k]=z
    print(P,'nonempty bins (by the table) with zero truth:',out)
