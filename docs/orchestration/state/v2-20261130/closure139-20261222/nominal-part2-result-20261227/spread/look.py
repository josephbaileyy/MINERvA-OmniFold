"""After the reading, not in the bound page: which of the two spreads departs, and where?"""
import json, io, sys, numpy as np
sys.path.insert(0,'../second'); from second_calc import Quantities, sumlist
import measure as M
P=json.load(open('prediction.json'))['quantities']; t=json.load(open('measured.json'))['table']
r=json.load(open('../second/result/second.json')); sg=np.array([x['sigma'] for x in r['quantities_153']+r['cells_16']])
Q=Quantities(json.load(open('../second/contract.json')),json.load(open('../second/h2_definition.json')))
L=open('/home/agent/director-tools/hub/closure139-part2-20261224/nominal40.sha256').read()
u=np.array([Q.of(np.load(p,allow_pickle=False)['xsec_flat']) for p in sorted(sumlist(L))]); mu=u.mean(0)
a=json.load(open('assess_receipt.json')); pf=a['points']['nominal']['per_functional']; s135=np.array(a['sigma_rel_pct'])/100; f135=np.array(pf['rel_sd'])
g=lambda k:np.array([p[k] for p in P]); D,Mm,e,Mb=g('D'),g('M'),g('e_eff'),g('M_background')
s40=u.std(0,ddof=1)/mu; s100=sg/mu; R9=s40/s100; R5=np.r_[f135/s135,np.full(16,np.nan)]
lo40,hi40=np.sqrt(D+Mm+4*Mb),np.sqrt(D+4*Mm+4*Mb)
n100=np.sqrt(D+2*Mm*e+2*Mb)
G={'EW, 42':slice(0,42),'EW_all_ones':slice(42,43),'J, 109':slice(43,152),'total':slice(152,153),'sixteen':slice(153,169)}
f=lambda x:'  '.join(f'{v:7.3f}' for v in np.percentile(x,[0,25,50,75,100]))
for k,sl in G.items():
    print('==',k); 
    for n,x in (('R 139',R9),('R 135',R5),('40 at 139 / predicted g=0',s40/lo40),('100 at 139 / predicted g=0',s100/n100),('40 at 135 / 40 at 139',np.r_[f135,np.full(16,np.nan)]/s40),('100 at 139 / 100 at 135',s100/np.r_[s135,np.full(16,np.nan)])):
        print(f'  {n:30s}',f(x[sl]))
o=np.argsort(R9)[:14]
print('smallest R:'); 
for i in o: print(f"  {P[i]['name']:12s} R139 {R9[i]:.3f} R135 {R5[i]:.3f} rel sd 40 {100*s40[i]:.2f}% 100 {100*s100[i]:.2f}% | 135: {100*(f135[i] if i<153 else np.nan):.2f}% {100*(s135[i] if i<153 else np.nan):.2f}%  D^.5 {100*D[i]**.5:.2f}% M^.5 {100*Mm[i]**.5:.2f}% e {e[i]:.3f}")
rk=lambda x:np.argsort(np.argsort(x)); print('rank corr of R139 with e:',np.corrcoef(rk(R9[:153]),rk(e[:153]))[0,1],' with D:',np.corrcoef(rk(R9[:153]),rk(D[:153]))[0,1])
