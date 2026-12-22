"""mutreceipt.py <spec.json> <repo> [<outdir>]: score mutfast parts from their own logs, cross-check, write tables + copies.
spec: {parts:[{folder,head}], expect:[name files], extra_expect:n, reasons:{survivor: text}, omit:[names not to score here]}
Refuses: a part without rc.txt, a folder whose mutfast/runner sha is not the pinned/committed one, a control that did not
survive, a name scored twice with different verdicts, a set of scored names that is not the expected list, a survivor with
no reason, a disagreement with the runner's own KILLED/SURVIVED lines."""
import hashlib,json,re,shutil,subprocess,sys
from pathlib import Path
S=Path('/tmp/claude-1000/s/816618062348/scratchpad'); MF='f1d4d972a7fec59344e14627506be484ff79c405849f573638689d46d5855013'
RUN='docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tests/mutants_arrays_a.py'
spec=json.load(open(sys.argv[1])); repo=sys.argv[2]; bad=[]; got={}; rows=[]
need=lambda ok,msg: ok or bad.append(msg)
for p in spec['parts']:
    d=S/p['folder']; L=[json.loads(l) for l in open(d/'progress.jsonl')]; h=L[0]
    need((d/'rc.txt').is_file(),f'{d.name}: not ended'); need(h['mutfast_sha256']==MF,f'{d.name}: mutfast sha')
    blob=subprocess.run(['git','-C',repo,'show',f"{p['head']}:{RUN}"],capture_output=True,check=True).stdout
    need(hashlib.sha256(blob).hexdigest()==h['runner_sha256'],f'{d.name}: runner is not the head\'s')
    out=(d/'out.txt').read_text(); said=dict((m[2],m[1]) for m in re.finditer(r'^(KILLED|SURVIVED)(?:-EXPECTED)? (\S+) ',out,re.M))   # -EXPECTED: on the runner's list of equivalents
    m=[x for x in L[1:] if x['changed']]; n=p.get('expect_calls',len(h['order'])); need(len(m)==n,f'{d.name}: {len(m)} of {n} calls')
    tally={'KILLED':0,'SURVIVED':0,'UNDECIDED':0}; ctl=0
    for x in m:
        kill=[q for q in x['suites'] if q[1]!='TIMEOUT' and q[4] and q[3]]; odd=[q for q in x['suites'] if q[1]=='TIMEOUT' or not q[4]]
        v='KILLED' if kill else 'UNDECIDED' if odd else 'SURVIVED'; k=x['mutant']
        if said: need(said.get(k)==v,f'{d.name}: {k} here {v}, runner says {said.get(k)}')
        if k.startswith('Z-control'): need(v=='SURVIVED',f'{d.name}: control {k} {v}'); ctl+=1; continue
        tally[v]+=1; by=f"{kill[0][0]}: {kill[0][3][0]}" if kill else ''
        need(k not in got or got[k][0]==v,f'{k}: {got.get(k)} vs {v}'); got.setdefault(k,(v,p['head'],d.name,x['changed'][0],by))
    need(ctl==3,f'{d.name}: {ctl} controls'); rows.append((d.name,p['head'],tally,(d/'rc.txt').read_text().strip() if (d/'rc.txt').is_file() else '-'))
want={l for f in spec['expect'] for l in (S/f).read_text().split()}-set(spec.get('omit',[]))
need(set(got)==want,f'missing {sorted(want-set(got))} extra {sorted(set(got)-want)}')
sv=sorted(k for k,v in got.items() if v[0]!='KILLED')
for k in sv: need(k in spec['reasons'] and got[k][0]=='SURVIVED',f'{got[k][0]} without a reason: {k}')
print('parts',*rows,sep='\n  '); print('scored',len(got),'killed',sum(v[0]=='KILLED' for v in got.values()),'survived',sv)
print('PROBLEMS' if bad else 'NO PROBLEMS',*bad,sep='\n  ')
if len(sys.argv)>3 and not bad:
    o=Path(sys.argv[3]); o.mkdir(exist_ok=True); shutil.copy(S/'mutfast.py',o/'mutfast.py')
    for p in spec['parts']:
        for f,t in (('out.txt','out.txt'),('progress.jsonl','progress.jsonl')): shutil.copy(S/p['folder']/f,o/f"{p['folder']}-{t}")
    (o/'results.tsv').write_text('mutant\tresult\thead\tpart\tmutated file\tfirst failing test\n'+''.join('\t'.join((k,*got[k]))+'\n' for k in sorted(got)))
    print('wrote',o,len(list(o.iterdir())),'files')
sys.exit(1 if bad else 0)
