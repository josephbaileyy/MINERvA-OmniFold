"""Beside the two checks: the argv template, filled in, against the first batch's 50 argv files; and the difference lists across batches."""
import json,re,subprocess,sys
rev,listing=sys.argv[1:3]
A='docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/'
show=lambda p: subprocess.run(['git','show',f'{rev}:{p}'],check=True,capture_output=True).stdout
tpl=json.loads(show(A+'setA-139-argv-template.json'))
bad=[b for b in range(1,51) if [a.replace('{PAIR}',f'{b}:{100+b}') for a in tpl]!=json.loads(show(A+f'attempts-setA139/data_b{b}_j{100+b}/argv.json'))]
print('argv template filled in for b1-b50 against the first batch\'s 50 argv files: differing', bad)
parts=open(listing).read().split('\n== ')[1:-1]
norm=lambda s: re.sub(r'data_b\d+_j\d+','<NAME>',re.sub(r'(setA-?139-?)b[234]',r'\1<BATCH>',s))
lists={}
for x in parts:
    head,*rest=x.split('\n'); lists.setdefault('row' if ', row' in head else 'table',[]).append((head.split(',')[0],[norm(l).strip() for l in rest if l.startswith('  /')]))
for kind,v in lists.items(): print(kind,'differences at the same fields in all three batches:',all(l==v[0][1] for _,l in v),[(n,len(l)) for n,l in v])
if not all(l==lists['table'][0][1] for _,l in lists['table']):
    for n,l in lists['table']: print(n,l)
