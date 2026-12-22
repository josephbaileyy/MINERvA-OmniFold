"""Pre-GO probe: simulation truth only (kinematics table, truth histograms). Opens no weight file and no unfolded value."""
import sys,json,tarfile,hashlib,numpy as np
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import v2_projection as pj, v2_union_cells as uc
raw=Path(sys.argv[2]).read_bytes(); print('tar',hashlib.sha256(raw).hexdigest())
with tarfile.open(sys.argv[2]) as t: print([m.name for m in t if m.isreg()])
r=pj.completeness_control(raw,pj.PB_INPUT); print('control 4 failed:',r['failed'],'largest',r['largest'])
t=pj.read_table(sys.argv[3]); print({k:(v.dtype.str,v.shape) for k,v in t.items()})
cell=pj.muon_cell(t['truth_pt'],t['truth_pz']); on=t['fine_index']>=0
und=(t['truth_q3']==-9999)|(t['truth_W']==-9999)
print('events',cell.size,'on grid',on.sum(),'undefined',und.sum(),'in muon range & off grid & defined:',int(((cell>=0)&~on&~und).sum()),'on grid & undefined:',int((on&und).sum()),'nonfinite',{k:int((~np.isfinite(t[k])).sum()) for k in pj.COLUMN.values()})
print('on grid but outside the 224:',int((on&(cell<0)).sum()))
g=pj.grid_cell(t,{a:e.tolist() for a,e in zip(uc.AXES,uc.FINE_EDGES)})
print('fine cell recomputed vs fine_index: different',int((np.where(on,t['fine_index'],-1)!=g).sum()))
e=pj.empty_bins(t); print('empty',{k:len(v) for k,v in e.items()})
d=[r for r in uc.v2_proj_binnings()['M205']['reported']]; n=np.bincount(cell[cell>=0],minlength=224); print('events in the 19 unreported bins',int(n.sum()-n[d].sum()),'fewest in a reported bin',int(n[d].min()))
