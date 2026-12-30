import json,sys,numpy as np
S=sys.argv[1]
for m in ('gibuu','nuwro'):
    d=json.load(open(f'{S}/F-{m}.json'))
    N=np.array(d['numerator_cell_integrals']);D=np.array(d['denominator_cell_integrals']);on=np.zeros(243,bool);on[d['only_cells']]=1
    print(m,'cells D>0',(D>0).sum(),'N>0',(N>0).sum(),'off with D>0',(~on&(D>0)).sum(),'off with N>0',(~on&(N>0)).sum())
    print(' share off: our sim %.5f model %.5f'%(D[~on].sum()/D.sum(),N[~on].sum()/N.sum()),'N/D total %.4f on %.4f off %.4f'%(N.sum()/D.sum(),N[on].sum()/D[on].sum(),N[~on].sum()/D[~on].sum()))
    s=[3]*5
    for a,n in enumerate(('pt','pz','ea','q3','W')):
        ax=tuple(i for i in range(5) if i!=a); print('  ',n,d['coarse_edges'][a],np.round((D*~on).reshape(s).sum(ax)/D.reshape(s).sum(ax),4))
    g=np.argsort(-D*~on)[:6]; print('  biggest off:',[(int(i),[int(x) for x in np.unravel_index(i,s)],round(D[i]/D.sum(),5),round(N[i]/D[i],2)) for i in g])
    r=N[on]/D[on]; print('  on: cells within 2%% of ratio 1: %d, share %.4f'%((abs(r-1)<.02).sum(),D[on][abs(r-1)<.02].sum()/D.sum()))
    print('  sum(on) equal between files', D[on].sum())
