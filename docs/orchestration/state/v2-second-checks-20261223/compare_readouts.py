import json,sys
V=sys.argv[1]; skip={'argv','inputs','refs_sha256','defs_sha256','result','atime_deviations','a1'}
def walk(a,b,p=''):
    if isinstance(a,dict) and isinstance(b,dict):
        for k in sorted(set(a)|set(b)):
            if p=='' and k in skip: continue
            if k not in a or k not in b: yield p+'/'+k,'only in one',9; continue
            yield from walk(a[k],b[k],p+'/'+k)
    elif isinstance(a,list) and isinstance(b,list) and len(a)==len(b):
        for i,(x,y) in enumerate(zip(a,b)): yield from walk(x,y,f'{p}[{i}]')
    elif isinstance(a,float) or isinstance(b,float):
        N[0]+=1
        if a!=b: yield p,(a,b),abs(a-b)/max(abs(a),abs(b))
    else:
        O[0]+=1
        if a!=b: yield p,(str(a)[:80],str(b)[:80]),9
for f in ('defs','ch','native'):
    N,O=[0],[0]; d=list(walk(json.load(open(f'{V}/my-{f}.json')),json.load(open(f'{V}/theirs-{f}.json'))))
    print(f,'numbers',N[0],'other',O[0],'different',len(d)); [print('   ',*x) for x in sorted(d,key=lambda q:-q[2])[:6]]
