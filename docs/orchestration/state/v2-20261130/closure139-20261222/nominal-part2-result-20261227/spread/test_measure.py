import json, numpy as np, measure as M
pred=json.load(open('prediction.json')); P=pred['quantities']; r=np.random.default_rng(3); n=169
A=r.standard_normal((n,30))@np.diag(np.linspace(1,.1,30))+.7*r.standard_normal((n,1)); sd=np.sqrt((A**2).sum(1))
rel=np.sqrt([p['D']+p['M']+4*p['M_background'] for p in P])
def draw(k,f): return (r.standard_normal((k,30))@A.T/sd)*rel*f
hits=0
for f,want in ((1/1.0,'1'),(1/1.6,'above'),(1.6,'below')):
    u=1+draw(40,1.); s=draw(100,f*np.ones(n)).std(0,ddof=1)
    o=M.report(u,s,u.std(0,ddof=1)[:153]/draw(100,f)[:, :153].std(0,ddof=1),pred)
    print(want,{k:(round(v['median_R'],3),round(v['sd_from_1'],1),round(v['sd_outside_range'],1)) for k,v in o.items() if 'median_R' in v})
# the simulation's part, planted
s=np.sqrt([p['D']+2*p['M']*p['e_eff'] for p in P]); v=np.array([p['D']+p['M'] for p in P])
print('planted part',M.simulation_part(v[:153],s[:153]**2,P[:153]))
