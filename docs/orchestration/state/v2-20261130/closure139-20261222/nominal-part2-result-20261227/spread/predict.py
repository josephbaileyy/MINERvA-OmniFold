"""Step 1: predicted R for the 153 quantities and the sixteen cells, from the open 135 MeV input (no real data in it).
Each quantity counts as one cell. Signal by its true values, background by its measured ones."""
import sys, json, hashlib
import numpy as np
sys.path.insert(0,'../second')
from second_calc import Quantities, EDGES, SHAPE
D='/home/agent/estimator-ideas-run/'
def table(sums, G):
    a,a2=sums['a'],sums['a2']            # a: quantity sums with weight a; a2: with a squared
    S,T,B1=a['S'],a['T'],a['B']
    D_=(a2['S']+a2['B'])/S**2; M=a2['S2']/S**2; MT=a2['T2']/T**2; C=a2['C']/(S*T); Mb=a2['B2']/S**2
    v40=np.array([D_+M*(1+g)**2+4*Mb for g in G]); n=np.array([D_+2*(MT-2*g*C+g*g*M)+2*Mb for g in G]); o=np.array([D_+2*g*g*M+2*Mb for g in G])
    return D_,M,MT/M,Mb,np.sqrt(v40/n),np.sqrt(v40/o)
def cells(x):
    i=np.zeros(len(x),np.int64); ok=np.ones(len(x),bool)
    for k,e in enumerate(EDGES):
        e=np.array(e,float); v=x[:,k].astype(float); ok&=(v>=e[0])&(v<=e[-1])
        i=i*SHAPE[k]+np.clip(np.searchsorted(e,v,side='right')-1,0,SHAPE[k]-1)
    return i,ok
def aggregate(Q,f,flux):
    """f: per fine cell sums. Counts per cell become quantity sums; 'EW_all_ones' adds densities, so its events weigh 1/volume."""
    n=len(Q.vol); ew=(np.indices(SHAPE)[2]*SHAPE[4]+np.indices(SHAPE)[4]).ravel(); jp=-np.ones(Q.nj,int); jp[Q.sup]=np.arange(109)
    out={}
    for key,p in (('a',1),('a2',2)):
        out[key]={}
        for k,x in f.items():
            y=x*flux**p
            r=[np.bincount(ew,y,42),[np.sum(y/Q.vol**p)],np.bincount(np.where(jp[Q.jmap]>=0,jp[Q.jmap],109),y,110)[:109],[y.sum()],np.bincount(np.where(Q.rmap>=0,Q.rmap,16),y,17)[:16]]
            out[key][k]=np.concatenate(r)
    return out
def main():
    Q=Quantities(json.load(open('../second/contract.json')),json.load(open('../second/h2_definition.json')))
    z=np.load(D+'of_inputs_5d-no-data.npz',allow_pickle=False); assert 'measured' not in z.files
    # the axes' names are a pickled array; the five lists of edges, all different, identify the axes instead
    for k in range(5): assert np.allclose(z[f'edges_{k}'],EDGES[k])
    fl=z['flux'].ravel(); assert len(fl)==SHAPE[0]; print('flux by pT bin, largest/smallest',fl.max()/fl.min())
    flux=np.repeat(fl.mean()/fl,int(np.prod(SHAPE[1:])))
    i,ok=cells(z['MCgen']); t=ok&z['pass_truth'].astype(bool); s=t&z['pass_reco'].astype(bool)
    wt,wr=z['w_truth'],z['w_reco']; n=int(np.prod(SHAPE)); bc=lambda m,w:np.bincount(i[m],w[m] if w.shape==m.shape else w,n)
    f={'S':bc(s,wr),'T':bc(t,wt),'S2':bc(s,wr*wr),'T2':bc(t,wt*wt),'C':bc(s,wr*wt)}
    b=np.load(D+'bkg_dump.npz',allow_pickle=False); j,okb=cells(b['bkg_reco']); w=b['bkg_w']
    f['B']=np.bincount(j[okb],w[okb],n); f['B2']=np.bincount(j[okb],w[okb]**2,n)
    G=np.linspace(0,1,101); D_,M,e,Mb,Rn,Ro=table(aggregate(Q,f,flux),G)
    names=Q.names153+Q.names16; rec={'input':'135 MeV event file without real data (337ec9c5...), background 2addac8f...; used for both masses','program_sha256':hashlib.sha256(open(__file__,'rb').read()).hexdigest(),'g':G.tolist(),'quantities':[],'sets':{}}
    for q,nm in enumerate(names):
        rec['quantities'].append({'name':nm,'D':D_[q],'M':M[q],'e_eff':e[q],'M_background':Mb[q],
          'R139_g0':Rn[0,q],'R139_g1':Rn[-1,q],'R139_min':Rn[:,q].min(),'R139_max':Rn[:,q].max(),'R135_g0':Ro[0,q],'R135_g1':Ro[-1,q],'R135_min':Ro[:,q].min(),'R135_max':Ro[:,q].max()})
    for nm,sl in (('153',slice(0,153)),('16',slice(153,169))):
        r={'median_M_over_D':float(np.median(M[sl]/D_[sl])),'median_e':float(np.median(e[sl])),'median_Mb_over_D':float(np.median(Mb[sl]/D_[sl])),'median_2Me_over_D':float(np.median(2*M[sl]*e[sl]/D_[sl]))}
        for m,R in (('139',Rn),('135',Ro)):
            med=np.exp(np.median(np.log(R[:,sl]),axis=1)); r[m]={'g0':med[0],'g1':med[-1],'min':med.min(),'max':med.max(),'g_at_max':G[med.argmax()]}
        rec['sets'][nm]=r
    json.dump(rec,open('prediction.json','x'),indent=1,default=float)
    print(json.dumps(rec['sets'],indent=1,default=float))
if __name__=='__main__': main()
