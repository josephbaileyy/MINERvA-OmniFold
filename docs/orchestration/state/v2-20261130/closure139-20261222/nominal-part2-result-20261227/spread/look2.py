"""After the reading, not in the bound page. (1) Is variance(100, 139.57, corrected code) = variance(100, 135, old code) + 2 V_T, no free parameter? V_T: the simulation's own count fluctuation.
(2) How much could the 139.57 MeV efficiency change the prediction?"""
import json, sys, numpy as np
sys.path.insert(0,'../second'); from second_calc import Quantities, sumlist
P=json.load(open('prediction.json'))['quantities'][:153]; r=json.load(open('../second/result/second.json')); a=json.load(open('assess_receipt.json'))
Q=Quantities(json.load(open('../second/contract.json')),json.load(open('../second/h2_definition.json')))
L=sorted(sumlist(open('/home/agent/director-tools/hub/closure139-part2-20261224/nominal40.sha256').read()))
z=np.load(L[0],allow_pickle=False); mu=np.mean([Q.of(np.load(p,allow_pickle=False)['xsec_flat']) for p in L],0)[:153]; v=Q.of(z['xtrue_flat'])
s9=np.array([x['sigma'] for x in r['quantities_153']])/mu; s5=np.array(a['sigma_rel_pct'])/100; f5=np.array(a['points']['nominal']['per_functional']['rel_sd'])
g=lambda k:np.array([p[k] for p in P]); D,M,e,Mb=g('D'),g('M'),g('e_eff'),g('M_background'); VT=M*e
f=lambda x:' '.join(f'{q:.3f}' for q in np.percentile(x,[0,5,25,50,75,95,100])); rk=lambda x:np.argsort(np.argsort(x))
pred=np.sqrt(s5**2+2*VT); print('percentiles 0 5 25 50 75 95 100'); print('sd(100, 139.57) / formula          ',f(s9/pred)); print('sd(100, 139.57) / sd(100, 135)      ',f(s9/s5))
print('part of the 139.57 variance from 2V_T',f(2*VT/pred**2)); print('rank corr. of variance difference with 2V_T',round(float(np.corrcoef(rk(s9**2-s5**2),rk(VT))[0,1]),3))
print('response to data, sd(100,135)/sqrt(D+2M)',f(s5/np.sqrt(D+2*M+2*Mb)))
print('R predicted from the formula: 40(135)/formula, median',round(float(np.median(f5/pred)),3),' measured 139 median',round(json.load(open('measured.json'))['139.57 MeV, 153']['median_R'],3))
# (2) the 135 MeV truth per quantity, from the same program
import predict as pr
zz=np.load(pr.D+'of_inputs_5d-no-data.npz',allow_pickle=False); i,ok=pr.cells(zz['MCgen']); t=ok&zz['pass_truth'].astype(bool)
T=np.bincount(i[t],zz['w_truth'][t],len(Q.vol)); q135=Q.of(T/Q.vol)[:153]; k=(v[:153]/v[152])/(q135/q135[152]); print('true value 139.57/135, shape only',f(k))
G=np.linspace(0,1,101)
for how,ee in (('efficiency 0.95x',e*.95),('efficiency 1.05x',e*1.05),('all of the truth change in the efficiency',np.clip(e/k,0,1)),('as saved',e)):
    R=np.array([np.median(np.log(np.sqrt((D+M*(1+x)**2+4*Mb)/(D+2*M*(ee*(1-2*x)+x*x)+2*Mb)))) for x in G]); print(f'{how:44s} range of the median R {np.exp(R.min()):.3f} {np.exp(R.max()):.3f}')
