"""Step 2: measured R against 1 and against the saved prediction. Reads each input once, by its checksum."""
import sys, io, json, math, hashlib, os
from pathlib import Path
import numpy as np
sys.path.insert(0,'../second')
from second_calc import Quantities, sumlist
sha=lambda b:hashlib.sha256(b).hexdigest()
def get(p,h):
    b=Path(p).read_bytes(); assert sha(b)==h,p; return b
def median_scatter(u, n1=40, n2=100, trials=4000, seed=7):
    """standard deviation of the median ln R if both spreads were equal, with the correlations of u's rows"""
    z=(u-u.mean(0))/u.std(0,ddof=1)/math.sqrt(len(u)-1); r=np.random.default_rng(seed); out=[]
    for _ in range(trials):
        a=r.standard_normal((n1,len(u)))@z; b=r.standard_normal((n2,len(u)))@z
        out.append(np.median(np.log(a.std(0,ddof=1)/b.std(0,ddof=1))))
    return float(np.std(out))
def judge(R,lo,hi,mlo,mhi,s):
    """R: measured; lo, hi: each quantity's range; mlo, mhi: range of the set's median; s: scatter of the median"""
    m=float(np.median(np.log(R))); L,H=math.log(mlo),math.log(mhi); one=math.sqrt(1/78+1/198)
    d=(m-H)/s if m>H else (m-L)/s if m<L else 0.
    x=np.log(R); 
    return {'n':len(R),'median_R':math.exp(m),'scatter_of_median_ln_R':s,'sd_from_1':m/s,'range_of_median':[mlo,mhi],'sd_outside_range':d,
      'differs_from_1':abs(m/s)>3,'outside_range':abs(d)>3,'R_min':float(R.min()),'R_max':float(R.max()),
      'quantities_more_than_3sd_below_own_range':int(np.sum(x<np.log(lo)-3*one)),'above':int(np.sum(x>np.log(hi)+3*one))}
def simulation_part(v40,v100,P):
    """does variance(100) - variance(40) follow 2Me - M? (relative variances, from quantity to quantity)"""
    x=np.array([2*p['M']*p['e_eff']-p['M'] for p in P]); y=v100-v40; rk=lambda a:np.argsort(np.argsort(a))
    return {'rank_correlation':float(np.corrcoef(rk(x),rk(y))[0,1]),'median_measured_over_D':float(np.median(y/[p['D'] for p in P])),'median_expected_over_D':float(np.median(x/[p['D'] for p in P]))}
def report(u,sigma,R135,pred):
    P=pred['quantities']; names=[p['name'] for p in P]; R=u.std(0,ddof=1)/sigma; c=lambda k,sl:np.array([p[k] for p in P])[sl]; out={}
    A,B=slice(0,153),slice(153,169)
    for nm,sl in (('153',A),('16',B)):
        s=median_scatter(u[:,sl]); k=pred['sets'][nm]['139']; out['139.57 MeV, '+nm]=judge(R[sl],c('R139_min',sl),c('R139_max',sl),k['min'],k['max'],s)
        if nm=='153': k=pred['sets'][nm]['135']; out['135 MeV, 153']=judge(R135,c('R135_min',sl),c('R135_max',sl),k['min'],k['max'],s)
        mu=u.mean(0)[sl]; out['simulation part, 139.57 MeV, '+nm]=simulation_part((u.std(0,ddof=1)[sl]/mu)**2,(sigma[sl]/mu)**2,P[sl])
    out['table']=[{'name':n,'R139':float(R[i]),'range139':[P[i]['R139_min'],P[i]['R139_max']],'R135':float(R135[i]) if i<153 else None,'range135':[P[i]['R135_min'],P[i]['R135_max']]} for i,n in enumerate(names)]
    return out
def main():
    pred=json.loads(get('prediction.json','96a2b5a2efc4a222ea4a56574dcecfbc2c2108b5f56bfa37132183b337d49146')); names=[p['name'] for p in pred['quantities']]
    Q=Quantities(json.load(open('../second/contract.json')),json.load(open('../second/h2_definition.json')))
    L=get('/home/agent/director-tools/hub/closure139-part2-20261224/nominal40.sha256','dd85e56994828ca9eb86ca1d7bac14703b71800fa3765de0a04b5f850b5cff31')
    u=np.array([Q.of(np.load(io.BytesIO(get(p,h)),allow_pickle=False)['xsec_flat']) for p,h in sorted(sumlist(L.decode()).items())]); assert u.shape==(40,169)
    r=json.loads(get('../second/result/second.json','762f8e16c8a833ed405ea59a1c830e2007551698444a4af61679dfdbe7e58dce')); q=r['quantities_153']+r['cells_16']
    assert [x['name'] for x in q]==names; sigma=np.array([x['sigma'] for x in q])
    a=json.loads(get('assess_receipt.json',sys.argv[1])); assert a['stage']=='assessment' and a['sigma_replicas']>=90; print('resamplings at 135 MeV:',a['sigma_replicas'])
    print('135 MeV names equal:',[str(n) for n in a['functional_names']]==names[:153]); assert len(a['functional_names'])==153
    pt=a['points']['nominal']; assert pt['n']==40; R135=np.array(pt['per_functional']['pull_sd'])
    out=report(u,sigma,R135,pred); fd=os.open('measured.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f: json.dump(out,f,indent=1)
    print(json.dumps({k:v for k,v in out.items() if k!='table'},indent=1))
if __name__=='__main__': main()
