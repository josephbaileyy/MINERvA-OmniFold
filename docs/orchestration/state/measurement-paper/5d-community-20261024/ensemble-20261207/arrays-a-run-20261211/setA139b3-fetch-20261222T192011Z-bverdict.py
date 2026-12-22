# bverdict.py <fetch s.out> <class> <M> <first b> <last b> <first,main,repeat ids>: the member list, table hash and sacct counts
import sys,re,json,hashlib,collections
f,cls,M,b0,b1,ids=sys.argv[1:]; b0,b1=int(b0),int(b1); J=ids.split(',')
raw=open(f,'rb').read(); T=raw.decode('utf-8','replace'); bad=[]
def ck(n,ok,v=''):
    print('ok  ' if ok else 'BAD ',n,v); ok or bad.append(n)
rows=[]
for l in T[T.index('== sacct'):].split('\n')[2:]:
    if l.startswith('== '): break
    x=l.split('|')
    if len(x)==10: rows.append(x)
top=[x for x in rows if '.' not in x[0]]
ck('81 tasks, every one COMPLETED 0:0',len(top)==81 and all((x[2],x[3])==('COMPLETED','0:0') for x in top),dict(collections.Counter((x[0].split('_')[0],x[1],x[2],x[3]) for x in top)))
ck('every step COMPLETED 0:0',all((x[2],x[3])==('COMPLETED','0:0') for x in rows),len(rows))
for j in J:
    e=[int(x[6]) for x in top if x[0].split('_')[0]==j]; print('    ',j,len(e),'elapsed s',min(e),'-',max(e))
ck('tasks 0-39 each once',all(sorted(int(x[0].split('_')[1]) for x in top if x[0].startswith(j+'_'))==list(range(40)) for j in J[1:]))
print('     node-h',round(sum(int(x[6]) for x in top)/3600,2))
rec={}
for m in re.finditer(rb'^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n',raw,re.M):
    b=raw[m.end():m.end()+int(m[3])]; p=m[1].decode()
    if p.endswith('arrays-run.json'): assert hashlib.sha256(b).hexdigest()==m[2].decode(),p; rec[p]=json.loads(b)
ck('81 records of this class at M, pass_all',len(rec)==81 and all(d['class']==cls and d['deploy_commit']==M and d['pass_all'] is True for d in rec.values()))
print('     producer, table',{(d['producer_commit'],d['table']['sha256']) for d in rec.values()})
A=[(n,a) for p,d in rec.items() if p.startswith('main/') for n,a in d['attempts'].items()]
ck('main members exactly each once',sorted(n for n,_ in A)==sorted(f'data_b{b}_j{b+100}' for b in range(b0,b1+1)),len(A))
ck('ten checks true, PASS, rc 0',all(len(a['checks'])==10 and all(a['checks'].values()) and a['verdict']=='PASS' and a['rc']==0 for _,a in A))
s=sorted(a['seconds'] for _,a in A); print('     member s',s[0],s[len(s)//2],s[-1])
W=[(n,a) for p,d in rec.items() if p.startswith('repeat/') for n,a in d['c_repeat']['attempts'].items()]
ck('40 witnesses, bitwise pairs, two nodes, products',len({n for n,_ in W})==len(W)==40 and all(len(a['bitwise'])==2 and all(len(v)==2 and v[0]==v[1] for v in a['bitwise'].values()) and len(set(a['nodes']))==2 and a['pass'] and a['products'] and all(q['pass'] for q in a['products'].values()) for _,a in W))
print('VERDICT CHECKS','PASS' if not bad else bad); sys.exit(bool(bad))
