"""Time and peak memory of step (iii)'s finished rows. usage: step3.py <.../fetch-62950872/root/logs/tasks>"""
import re,sys,statistics as st
from pathlib import Path
sec=lambda t:sum(float(a)*60**i for i,a in enumerate(t.split(':')[::-1])); d={}
for f in Path(sys.argv[1]).glob('*.time'):
    t=f.read_text(); assert 'terminated' not in t and re.search(r'Exit status: 0$',t,re.M),f
    d[f.stem]=(int(re.search(r'Maximum resident.*: (\d+)',t)[1])/1048576,sec(re.search(r'Elapsed.*\): (\S+)',t)[1]))
j=[v for k,v in d.items() if re.fullmatch(r'E1_\d+',k)]
print(len(j),'R jitters: peak %.2f to %.2f GiB; elapsed %.0f to %.0f s, median %.0f'%(min(x[0] for x in j),max(x[0] for x in j),min(x[1] for x in j),max(x[1] for x in j),st.median(x[1] for x in j)))
for k in ('E1_-','A0R'): print(k,'peak %.2f GiB, elapsed %.0f s'%d[k])
