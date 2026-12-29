"""The numbers of the binned-IBU comparison (Sec. 5.2 and its records paragraph) with another uncertainty. Only sigma changes; the errors are those of 24 December.
usage: python3 -I -B ibu2_again.py IBU2D PROJECTION SHA256 TODAYS_PROJECTION SHA256"""
import json,hashlib,sys
def pin(p,s):
    b=open(p,'rb').read()
    if hashlib.sha256(b).hexdigest()!=s: sys.exit('STOP: sum of '+p)
    return json.loads(b)
D=pin(sys.argv[1],'b8626a6b44658b3794ced0b16ec923146d072b5799fdb7d2960a2b1975d7a84e')['spectra']
new,old=(pin(*sys.argv[i:i+2])['views'] for i in (2,4)); T=("A7_genie_cv","A7_genie_mec","A7_nuwro","A7_gibuu")
def sig(P,v): x=P[{'EW':'J-Eav-W','EQ':'J-Eav-q3'}[v]]; return [a/b for a,b in zip(x['sigma'],x['f_B'])]
for v in D:
    if max(abs(a/b-1) for a,b in zip(sig(old,v),D[v]['sigma']))>1e-4: sys.exit("STOP: the comparison's sigma isn't today's")
def numbers(P):
    S={v:sig(P,v) for v in D}
    def q(v,t,k,w,drop=False):
        x=D[v]['truths'][t]; a,b=([abs(e/s) for e,s in zip(y[w],S[v],strict=True)] for y in (x['ours'],x['ibu'][str(k)])); out={a.index(max(a)),b.index(max(b))} if drop else set()
        return (sum(u*u for i,u in enumerate(a) if i not in out)/sum(u*u for i,u in enumerate(b) if i not in out))**.5
    al=lambda v,ks,ws=('first','second'),ts=T:[q(v,t,k,w) for t in ts for k in ks for w in ws]
    sh=[];own=[]
    for v in D:
        for t in T[2:]:
            x=D[v]['truths'][t]; z=list(zip(x['ours']['second'],x['ibu']['5']['second'],S[v],strict=True)); far=[abs(b)>2*s for a,b,s in z if abs(a)>2*s]; sh.append((sum(far),len(far))); own.append(sum(abs(b)>2*s>=abs(a) for a,b,s in z))
    e=al('EQ',[5],['first']); m=[1/x-1 for v in D for x in al(v,(20,30,50))]
    return {'both beyond 2 sigma / ours beyond 2 sigma':sh,'sum':[sum(x) for x in zip(*sh)],'only IBU beyond 2 sigma':own,'ours larger in (E_avail,q3), first way, %':[round(100*min(e)-100,1),round(100*max(e)-100,1)],
     'every ratio at 5 iterations within 0.80 to 1.25':all(.8<=x<=1.25 for v in D for x in al(v,[5])),'range at 5, then 3, 4 and 10 iterations':[f'{f(al(v,k)):.2f}' for k in ([5],[3,4,10]) for v in D for f in (min,max)],
     'without the largest bin, above 1.25':[f'{x:.3f}' for x in (q(v,t,5,w,True) for v in D for t in T for w in ('first','second')) if x>1.25],'IBU at 20 to 50 iterations: error against ours, smallest and largest':[round(min(m),3),round(max(m),3)],
     'second way at 20, 30, 50':[[f'{x:.2f}' for x in al(v,(20,30,50),['second'],[t])] for v,t in (('EW',T[2]),('EQ',T[2]),('EW',T[3]))],'first way at 20 to 50 never above 1.25':all(x<=1.25 for v in D for x in al(v,(20,30,50),['first'])),
     'GENIE at 50':[f(x for v in D for x in al(v,[50],ts=T[:1])) for f in (min,max)],'GiBUU (E_avail,q3) at 50, second way':q('EQ',T[3],50,'second')}
print(json.dumps({'today':numbers(old),'new':numbers(new)},indent=0))
