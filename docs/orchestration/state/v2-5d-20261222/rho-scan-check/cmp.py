import csv,numpy as np
T='/tmp/claude-1000/s/213295055587/scratchpad/rs/'; m=np.load(T+'mine.npz'); R=list(csv.DictReader(open(T+'scan.tsv'),delimiter='\t'))
for f,k in (('B','B'),('C','C'),('C10','C10'),('C+','Cp')):
    for cut,j in (('1e-15',0),('1e-10',4)):
        r=[x for x in R if x['family']==f and x['cutoff']==cut]; g=lambda c:np.array([float(x[c]) for x in r]); a=m[k]
        assert len(r)==1001 and np.allclose(g('rho'),np.arange(1001)/1000)
        rk=(g('r_s')!=a[:,j+1]).sum(); e=abs(g('T_s')/a[:,j]-1); ps=((g('p_s')<.05)!=(a[:,j+2]<.05)).sum()
        print(f,cut,'rank differs',rk,'T_s max rel %.1e at rho %.3f, median %.1e, max rho<=.99 %.1e'%(e.max(),e.argmax()/1000,np.median(e),e[:991].max()),'| z max rel %.1e'%abs(g('z')/a[:,9]-1).max(),'| p side differs',ps,'invalid',(g('shape_valid')!=1).sum()+(g('rate_valid')!=1).sum())
# sets from THEIR rows
def runs(x):
    i=np.flatnonzero(x); return [] if not i.size else [(s[0]/1000,s[-1]/1000) for s in np.split(i,np.flatnonzero(np.diff(i)>1)+1)]
for cut in ('1e-15','1e-10'):
    c={f:[x for x in R if x['family']==f and x['cutoff']==cut] for f in 'BC'}
    for col,ab in (('p_s',lambda v:v<.05),('z',lambda v:v>2)):
        s=[np.array([ab(float(x[col])) for x in c[f]]) for f in 'BC']; print(cut,col,'joint D',runs(s[0]&s[1]),'joint N',runs(~s[0]&~s[1]))
    print(cut,'largest p_s B, C',[max(float(x['p_s']) for x in c[f]) for f in 'BC'],'largest z',[max(float(x['z']) for x in c[f]) for f in 'BC'])
