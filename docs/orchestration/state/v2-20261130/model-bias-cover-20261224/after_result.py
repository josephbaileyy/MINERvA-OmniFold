import sys,json
from pathlib import Path
B=Path.home()/'director-tools/hub/model-bias-cover-20261224'
src=(B/'cover_spectra.py').read_text(); a,b=src.split('views = json.loads(PJ'); 
sys.argv=['x',str(B/'in'),str(B/'cover-1.json'),'/dev/null']
g={'__file__':str(B/'cover_spectra.py'),'__name__':'m'}
exec(compile(a,'c','exec'),g)
np=g['np']; runs=g['runs']; V=json.loads(g['PJ'].read_text())['views']; j=json.loads((B/'spectra-1.json').read_text())['sets']
for S in ('J-Eav-q3','P-Eav','P-q3'):
    v=V[S]; lab=v['labels']; c=np.array(v['cells'])
    for k in ('W3','q3','stage0c_gibuu','A7_genie_cv','A7_genie_mec','A7_nuwro','A7_gibuu'):
        b=[lab.index(x) for x,_ in j[S]['truths'][k]['beyond']]
        if b:
            t=np.mean([t[S][c] for _,t in runs[k]],0); n=runs['floor'][0][1][S][c]; print(S,k,len(b),'share of truth %.3f, of simulation %.3f'%(t[b].sum()/t.sum(),n[b].sum()/n.sum()))
# GiBUU below 10 GeV/c in p_par
def cut(x,e):
    y=np.array(x); y[:, (e[1][1:]+e[1][:-1])/2>10]=0; return y
import csv
R={}
for w in csv.DictReader(open(g['LIST']),delimiter='\t'):
    if not w['member'].startswith('f4_gibuu'): continue
    d=np.load(g['ROOT']/w['path'].split('/josephrb/')[1]); e=[d[f'union_edges_{i}'] for i in range(5)]
    R.setdefault('g',[]).append((g['sums'](cut(d['union_xsec'],e),e),g['sums'](cut(d['union_xtrue'],e),e)))
for S in ('P-Eav','P-q3','P-W','J-Eav-q3','J-Eav-W'):
    v=V[S]; c=np.array(v['cells']); s=np.array(v['sigma'])/np.array(v['f_B']); T='EW' if S=='J-Eav-W' else S
    m=np.mean([u[T][c]/t[T][c]-1 for u,t in R['g']],0); q=abs(m)/s; print('GiBUU, p_par<10:',S,int((q>1).sum()),int((q>2).sum()),'worst %.2f'%q.max())
