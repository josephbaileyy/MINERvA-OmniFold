"""Peak memory per task from the fetched GNU time records. usage: mem.py ROOT OUTTSV. Prints S (stability) and B (B/C3) maxima and K."""
import sys,re,collections
from pathlib import Path
R=Path(sys.argv[1]); rows=[]
for f in sorted(R.rglob('*.time')):
    p=f.relative_to(R).as_posix(); t=f.read_text(errors='replace'); g=lambda k:(m:=re.findall(k+r'.*?: *(\S+)$',t,re.M)) and m[-1] or '-'
    n=f.stem; k='stability' if 'stability' in n else 'C3' if 'C3' in n else 'E_sig' if 'E_sig' in n else 'B' if re.search(r'(^|_)B_',n) else 'other'
    kb=g('Maximum resident set size'); rows.append(('T0' if p.startswith('t0/') else 'T1',p.split('/node-')[0],k,n,kb,g('Elapsed .wall clock. time'),g('Exit status'),'signal' if 'terminated by signal' in t else '-',str(f.stat().st_size),p))
Path(sys.argv[2]).write_text('set\tlog\tkind\ttask\tmax_rss_kb\telapsed\texit\tsignal\tfile_bytes\tpath\n'+''.join('\t'.join(r)+'\n' for r in rows))
G=1048576; q=collections.defaultdict(list)
for r in rows: q[r[0],r[1],r[2]].append(r)
print(len(rows),'records;',sum(r[8]=='0' for r in rows),'empty')
for key,v in sorted(q.items()):
    x=sorted((int(r[4])/G,r[3]) for r in v if r[4]!='-')
    print(*key,'n',len(v),'with a peak',len(x),*(['min %.2f median %.2f max %.2f GiB (%s)'%(x[0][0],x[len(x)//2][0],x[-1][0],x[-1][1]),'exits',dict(collections.Counter(r[6] for r in v)),'signals',sum(r[7]!='-' for r in v)] if x else []))
fin=lambda r:r[4]!='-' and r[7]=='-'                      # GNU time prints "Exit status: 0" for a killed command too: use the signal line
cls=lambda r:None if r[1]=='log-prep' else ('R' if r[0]=='T1' else 'B0')+('-stability' if r[2]=='stability' else '-other')
for c in ('R-stability','R-other','B0-stability','B0-other'):
    d=[int(r[4])/G for r in rows if cls(r)==c and fin(r)]; x=[int(r[4])/G for r in rows if cls(r)==c and r[4]!='-' and not fin(r)]
    print(c,'finished',len(d),'max %.2f GiB'%max(d) if d else '','| killed with a record',len(x),'highest at the kill %.2f GiB (a lower bound)'%max(x) if x else '')
