import re
src=open('/tmp/claude-1000/s/213295055587/scratchpad/rs/mine.py').read()
exec(src[:src.index('def rate(K')].replace("print('sum of blocks","0 and print('sum of blocks"))
JE,JP=J(E),J(P); Z0=np.zeros((n,n)); M=Q+V; D_=E-P; R=(a@E)/(a@P)
full=D_@np.linalg.solve(M,D_); print('full',full,'R = our total / Ref.7 total',R,'R-1',R-1)
yy=E/(a@E)-P/(a@P)
print('identity y = J_P D / R, max rel',abs(yy-JP@D_/R).max()/abs(yy).max(),'; y = J_E D * R',abs(yy-JE@D_*R).max()/abs(yy).max())
def q(vec,C):
    C=Z.T@C@Z; v=Z.T@vec; w,U=np.linalg.eigh((C+C.T)/2); assert w[0]>1e-15*w[-1]; return ((U.T@v)**2/w).sum()
Mi=lambda v: np.linalg.solve(M,v)
for nm,x,Jx in (('Ref.7',P,JP),('ours',E,JE)):
    exact,lin=q(yy,Jx@M@Jx.T),q(Jx@D_,Jx@M@Jx.T); proj=full-(x@Mi(D_))**2/(x@Mi(x))
    print('common J at',nm,'exact',exact,'linear',lin,'nonlinear part',exact-lin,'| full minus the scale mode',proj,'scale mode',full-proj)
mixed=q(yy,JE@Q@JE.T+JP@V@JP.T); print('mixed',mixed,'over full',mixed/full)
# where the mixed excess sits: path between the placements, J at the normalized spectra only (same total, so no size effect)
sE,sP=E/(a@E),P/(a@P)
for t in (0,.25,.5,.75,1):
    JQ=J((1-t)*sP+t*sE)/(a@E); JV=J(sP)/(a@P); print(' J_ours moved from Ref.7 shape to our shape, t=',t,q(yy,JQ@M*0@JQ.T+JQ@Q@JQ.T+JV@V@JV.T))
# is the mixed form a linear map of Delta? its variance of the normalization direction
u1=sE-sP
print('relative sd of the totals: ours',np.sqrt(a@Q@a)/(a@E),'Ref.7',np.sqrt(a@V@a)/(a@P))
print('distance of s_E - s_P in the mixed matrix',mixed,'; if the two totals were known exactly (no normalization term at all):',q(yy,Q/(a@E)**2+V/(a@P)**2))
C1=JP@(Q/R**2+V)@JP.T; C2=JE@Q@JE.T+JP@V@JP.T
w=np.linalg.eigvals(np.linalg.solve(Z.T@C1@Z,Z.T@C2@Z)).real; print('mixed over common, generalized eigenvalues: min, max',w.min(),w.max(),'below 0.99:',(w<.99).sum(),'above 1.01:',(w>1.01).sum())
