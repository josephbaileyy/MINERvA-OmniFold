import csv,hashlib,re,subprocess,sys,collections
D,R=sys.argv[1:]; show=lambda p,c='origin/main':subprocess.run(['git','-C',R,'show',f'{c}:{p}'],capture_output=True,check=True).stdout
E='docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/'; L='docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ll5d/'
src={'rerun':('ll5d-launch-run-20261215/fetch-20261216T034144Z','eab1bbf0'),'rerun-supp':('ll5d-launch-run-20261217/fetch-20261217T182611Z','a6a5d9a9'),'validation':('ll5d-launch-run-20261213/fetch-20261213T203715Z','74acedc3'),
'new':('ll5d-launch-run-20261218/fetch-20261219T012157Z','85288f91'),'new-supp':('ll5d-launch-run-20261220/fetch-20261220T035122Z','2e166dbe'),'datacentral135':('ll5d-datacentral-mprime-run-20261215/fetch-20261215T162557Z','d86c70e4'),
'laterals135':('lateral-redump-20261209/run3-fetch-20261210T204139Z','daa66887'),'cmodel135':('model-spread-b-20261211/receipts/fetch-20261219T233328Z','0953bcc2')}
rows=list(csv.DictReader(open(D+'/COVCMP-FILES.tsv'),delimiter='\t')); print(list(rows[0]),len(rows),collections.Counter(r['source'] for r in rows))
bad=0
for s,(p,h) in src.items():
    raw=show(E+p+'/s.out'); assert hashlib.sha256(raw).hexdigest().startswith(h),s
    lines=collections.defaultdict(list)
    for l in raw.decode(errors='replace').splitlines():
        for x in re.findall(r'\b[0-9a-f]{64}\b',l): lines[x].append(l)
    n=0
    for r in rows:
        if r['source']==s:
            hit=[l for l in lines.get(r['sha256'],[]) if r['path'].split('/')[-1] in l and (r['path'] in l or True)]
            full=any(r['path'] in l for l in hit); n+=full; bad+=not hit
            if not hit: print('NO LINE',s,r['member'])
    print(s,'rows whose full path and sha256 share one line:',n)
print('unique sha',len({r['sha256'] for r in rows}),'unique member',len({r['member'] for r in rows}),'unique path',len({r['path'] for r in rows}),'bad',bad)
o=[l.rstrip('\n').split('\t') for l in open(D+'/COVCMP-ORIGINALS.tsv')][1:]
for a in ('toys','null_roles'):
    m={}
    for l in show(L+f'hpss-u/run/cluster/manifests/SHA256SUMS.{a}').decode().splitlines():
        h,n=l.split(None,1); m[n.strip().lstrip('*').split('/')[-1]]=h
    q=[x for x in o if x[1].startswith(a)]; print(a,len(q),'match',sum(m.get(x[2].split('/')[-1])==x[0] for x in q))
