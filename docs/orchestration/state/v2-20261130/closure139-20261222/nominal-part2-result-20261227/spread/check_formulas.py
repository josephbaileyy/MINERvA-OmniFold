"""One cell, made-up events of equal weight, no trees: are the page's three variances right?"""
import numpy as np
rng=np.random.default_rng(1); n=400000
for eps in (.3,.6,.9):
  for w in (.1,.5):
    Ns,Nm=int(eps*40000),int(round((1-eps)*40000)); S=w*Ns; D,M=1/S,1/Ns
    for g in (0,.5,1):
        As=rng.binomial(Ns,.5,n); d=rng.poisson(2*w*(Ns-As))            # new split and new data each time
        a=np.log(d/S)-g*np.log(2*w*As/S)
        A1,A2=Ns//2,Nm//2; s=rng.poisson(A1,n); t=s+rng.poisson(A2,n); d=rng.poisson(S,n)   # one split, resampled
        o=np.log(d/S)-g*np.log(s/A1); f=o+np.log(t/(A1+A2))
        p=(D+M*(1+g)**2, D+2*M*(eps*(1-2*g)+g*g), D+2*M*g*g)
        print(eps,w,g,[round(float(np.var(x)/y),3) for x,y in zip((a,f,o),p)])
