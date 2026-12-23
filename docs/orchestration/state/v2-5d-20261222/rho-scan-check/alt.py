src=open('/tmp/claude-1000/s/213295055587/scratchpad/rs/mine.py').read()
exec(src[:src.index("print('d',d")])
JE,JP=J(E),J(P); r=np.arange(1001)/1000; out={}
def runs(m):
    i=np.flatnonzero(m); return [] if not i.size else [(float(r[s[0]]),float(r[s[-1]])) for s in np.split(i,np.flatnonzero(np.diff(i)>1)+1)]
for nm,x in (('Ref.7',JP),('ours',JE)):
    for f in 'BC':
        a=np.array([shape(fam[f],t,x,x) for t in r]); out[f+nm]=a
        for cut,j in (('1e-15',0),('1e-10',4)):
            print('both at',nm,f,cut,'D',runs(a[:,j+2]<.05),'ranks',sorted(set(a[:,j+1].astype(int))),'T_s at 0, .25, .5, .75, .9, 1:',a[[0,250,500,750,900,1000],j].round(3),'p at 0 %.3f'%a[0,j+2])
            k=np.flatnonzero(a[:,j+2]<.05)[0]; print('    first point above: rho %.3f p %.5f, before it p %.5f'%(r[k],a[k,j+2],a[k-1,j+2] if k else -1))
    for j,cut in ((2,'1e-15'),(6,'1e-10')):
        ab=[out[f+nm][:,j]<.05 for f in 'BC']; print('  JOINT both at',nm,cut,'D',runs(ab[0]&ab[1]),'N',runs(~ab[0]&~ab[1]))
np.savez('/tmp/claude-1000/s/213295055587/scratchpad/rs/alt.npz',**out); print('s',time.time()-t0)
