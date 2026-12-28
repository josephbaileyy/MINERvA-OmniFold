"""Closure residual of each added feature over version 2's relative total uncertainty (preliminary covariance), cell by cell, in the two hadronic planes.
Prints relative uncertainties and ratios only, no central value. Opens the named files only.
usage: python3 -I -B joint_vs_uncertainty.py READOUT SHA256 IBU_RUN SHA256 PROJECTION SHA256 TODAYS_PROJECTION
The projection's bins and central values must be those of today's file (e673fd94), number for number: only the uncertainty may change."""
import hashlib,json,sys
import numpy as np
def take(path,sha):
    b=open(path,'rb').read()
    if hashlib.sha256(b).hexdigest()!=sha: raise SystemExit('STOP: sha256 of '+path)
    return json.loads(b)
if len(sys.argv)!=8: raise SystemExit(__doc__)
s=take(*sys.argv[1:3])['features']; r=take(*sys.argv[3:5])['results']; p=take(*sys.argv[5:7]); old=take(sys.argv[7],'e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2')
for v in ('J-Eav-W','J-Eav-q3','P-Eav','P-q3','P-W'):
    for k in ('cells','f_B'):
        if p['views'][v][k]!=old['views'][v][k]: raise SystemExit(f"STOP: {k} of {v} isn't today's")
print('uncertainty:',sys.argv[6],p.get('status'))
EA=['0-.1','.1-.2','.2-.4','.4-.8','.8-1.5','1.5-3','>3']; Q=['0-.2','.2-.4','.4-.6','.6-.8','.8-1.2','1.2-2','>2']; W=['<1.1','1.1-1.4','1.4-1.8','1.8-2.2','2.2-3','>3']
for v,k,lab in (('J-Eav-W','eavail_W',W),('J-Eav-q3','eavail_q3',Q)):
    x=p['views'][v]; u=np.full(7*len(lab),np.nan); u[x['cells']]=100*np.array(x['sigma'])/np.array(x['f_B']); u=u.reshape(7,-1)
    print(v,'cells',len(x['cells']),'relative uncertainty %, median',round(float(np.nanmedian(u)),1)); print(np.round(u,1))
    for t in ('Eavail','q3','W'):
        for n,a in (('OF',s[t]['residuals_'+k]),('IBU',r[t]['IBU5']['5']['residuals_'+k])):
            a=100*np.array([[np.nan if z is None else z for z in row] for row in a],float); q=np.abs(a)/u
            over=[f"Eav {EA[i]} {lab[j]}: {a[i,j]:+.1f}% vs {u[i,j]:.1f}% = {q[i,j]:.2f}" for i,j in sorted(zip(*np.where(q>0.5)),key=lambda c:-q[c])]
            print(' ',t,n,'over 1:',int(np.nansum(q>1)),'| over 0.5:',over)
x=p['views']
for v,k in (('P-Eav','eavail'),('P-q3','q3'),('P-W','W')):
    u=100*np.array(x[v]['sigma'])/np.array(x[v]['f_B'])
    for t in ('Eavail','q3','W'):
        a=100*(np.array([np.nan if z is None else z for z in s[t]['unfolded_over_true']],float)-1)
        if {'Eavail':'eavail','q3':'q3','W':'W'}[t]==k: print(v,'unc %',np.round(u,1),'OF residual %',np.round(a,1),'ratio',np.round(np.abs(a)/u,2))
