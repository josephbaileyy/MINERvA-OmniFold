"""mrecdrop.py <arrays-a dir>: what the periods139r table builder does with a fetch that lacks the member's records, as
a fetch made with P139R-ft-mrec-dropped would (synthetic fetch from tests/test_periods_fix.py)"""
import sys; T=sys.argv[1]; sys.path[:0]=[T+'/tests',T]; sys.dont_write_bytecode=True
import test_periods_fix as p
files=p.pw_files(); L=[k for k in files if '/main/task-' in '/'+k and k.rsplit('/',1)[1] in ('ensemble_data.done','SHA256SUMS','run.json') and k.count('/')>=3]
print('member records in the fetch:',[k.split('/main/')[-1] for k in L])
def go(label,drop):
    f={k:v for k,v in p.pw_files().items() if k not in drop}; raw=p.ts.fetched(f,p.PW)
    try:
        with p.overlay_show(raw): p.mp.build_rerun(p.HIST,p.TABLE['commit'],p.TABLE['producer_commit'],p.FETCH)
        print(label,'-> BUILT')
    except Exception as e: print(label,'->',type(e).__name__,str(e)[:170])
go('complete fetch',[]); go('all three missing (the mutant)',L)
for k in L: go('only '+k.rsplit('/',1)[1]+' missing',[k])
