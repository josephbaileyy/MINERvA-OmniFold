"""The harder case's analysis, fixed before its runs (HARD-PLAN.md). usage: analyse_hard.py OUTDIR"""
import json,glob,sys,itertools,numpy as np
R=[json.loads([l for l in open(f) if l.startswith('{')][-1]) for f in sorted(glob.glob(sys.argv[1]+'/hard-*.txt')) if not f.endswith('.err.txt')]
assert len(R)==12 and len({d['seed'] for d in R})==12,len(R)
L,Z,S=(np.array([d[k] for d in R]) for k in('leftover16','null16','shift16')); X=L-Z; rms=lambda v:float(np.sqrt(np.mean(v**2)))
print('max|c-1| %.4f; shift rms %.4f, largest %.4f; leftover rms %.5f; control rms %.5f; L-Z rms %.5f'%(max(d['max|c-1| 16'] for d in R),rms(S),abs(S).max(),rms(L),rms(Z),rms(X)))
b=(X*S).sum(1)/(S*S).sum(1); m,e=b.mean(),b.std(ddof=1)/12**.5
print('1. fraction of the shift left: %+.4f +- %.4f; one-sided 95%% limit %+.4f (t, 11 dof)'%(m,e,m+1.796*e))
M=X.mean(0); i=int(abs(M).argmax()); se=X[:,i].std(ddof=1)/12**.5
sg=np.array(list(itertools.product((1,-1),repeat=11))); sg=np.c_[np.ones(len(sg)),sg]                     # every sign flip of whole runs
p=float((abs(sg@X/12).max(1)>=abs(M[i])-1e-15).mean())
print('2. largest seed-averaged cell: cell %d, %+.5f +- %.5f; over the largest seed-averaged shift %.4f; sign-flip p %.3f'%(i,M[i],se,abs(M[i])/abs(S.mean(0)).max(),p))
print('seed-averaged L-Z',M.round(5).tolist()); print('seed-averaged shift',S.mean(0).round(4).tolist())
