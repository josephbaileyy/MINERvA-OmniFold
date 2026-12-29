import json,csv,numpy as np
I='/tmp/claude-1000/s/787605792666/scratchpad/newcov-in/'; H='/home/agent/director-tools/hub/science/'
p={k:json.load(open(f))['views'] for k,f in (('old',H+'t1/in/projection.json'),('with',I+'with-projection.json'),('wo',I+'without-projection.json'))}
c={k:np.array([float(r['sigma_cm2_per_nucleon'])/float(r['f_cm2_per_nucleon']) for r in csv.DictReader(open(f))]) for k,f in (('old',H+'t1h/in/cells.csv'),('with',I+'with-cells.csv'),('wo',I+'without-cells.csv'))}
def r(a,b): x=np.array(a)/np.array(b); return 'min %.4f med %.4f max %.4f'%(x.min(),np.median(x),x.max())
for v in ('M205','J-Eav-W','P-Eav','P-q3','P-W'):
    s={k:np.array(p[k][v]['sigma']) for k in p}; print(v,'with/wo',r(s['with'],s['wo']),'| with/old',r(s['with'],s['old']),'| wo/old',r(s['wo'],s['old']))
print('16','with/wo',r(c['with'],c['wo']),'| with/old',r(c['with'],c['old']),'| wo/old',r(c['wo'],c['old']))
for n in ('with','without'):
    d=json.load(open(H+f'newcov/new-{n}.json'))
    for w in ('old','new'):
        m=d['muon'][w]; print(n,w,json.dumps({k:x for k,x in m.items() if not k.startswith('table') and 'bins with' not in k}))
        print('   ',{k:(len(s['above half of the reported uncertainty']),len(s['above the whole']),s['share of the counts above half and above the whole, %'],s['size'],s['reading']) for k,s in d['hadronic']['sets'][w].items()})
    print('meaning same',d['hadronic']['meaning']['old']==d['hadronic']['meaning']['new'])
