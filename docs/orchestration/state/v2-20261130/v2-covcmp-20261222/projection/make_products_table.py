"""COVCMP-PRODUCTS.tsv: the product beside each union histogram of COVCMP-FILES.tsv, with the sha256 and size that the same committed fetch records."""
import collections,csv,re,sys
exec(open(sys.argv[3]).read().split("rows=list")[0].replace("D,R=sys.argv[1:]","D,R=sys.argv[1:3]"))
rows=list(csv.DictReader(open(D+'/COVCMP-FILES.tsv'),delimiter='\t')); got={}
for s,(p,h) in src.items():
    raw=show(E+p+'/s.out'); assert hashlib.sha256(raw).hexdigest().startswith(h)
    sha=collections.defaultdict(set); size=collections.defaultdict(set)
    for l in raw.decode(errors='replace').splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  (/pscratch/\S+\.npz)',l)
        if m: sha[m[2]].add(m[1])
        m=re.fullmatch(r'([0-9a-f]{64})\t(\d+)\t(\S+\.npz)',l)
        if m: size[m[3]].add((m[1],int(m[2])))
    for r in rows:
        if r['source']!=s: continue
        q=r['path'].replace('/ensemble-union/','/').replace('.union.npz','.npz'); assert q!=r['path']
        a=sha.get(q) or {x for l in raw.decode(errors='replace').splitlines() if q in l for x in re.findall(r'\b[0-9a-f]{64}\b',l)}
        assert len(a)==1,(q,a); a=next(iter(a))
        b={n for k,v in size.items() if q.endswith('/'+k) for x,n in v if x==a} if s not in('new','rerun') else {n for x,n in size.get(q.split('/',6)[6],()) if x==a}
        got[r['member']]=(a,next(iter(b)) if len(b)==1 else '',q,s)
o=['member\tsha256\tbytes\tpath\tsource']+[f'{r["member"]}\t'+'\t'.join(map(str,got[r['member']])) for r in rows]
open(sys.argv[4],'x').write('\n'.join(o)+'\n'); v=list(got.values())
print(len(v),'rows; without size',sum(x[1]=='' for x in v),collections.Counter(x[3] for x in v if x[1]==''),'total MB',sum(int(x[1] or 0) for x in v)/1e6,'unique',len({x[0] for x in v}),len({x[2] for x in v}))
