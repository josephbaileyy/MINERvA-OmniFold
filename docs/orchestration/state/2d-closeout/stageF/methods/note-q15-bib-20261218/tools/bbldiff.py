import re,sys,difflib
def entries(f):
    t=open(f).read()
    out={}; order=[]
    for m in re.finditer(r'\\entry\{([^}]+)\}\{(\w+)\}(.*?)\\endentry',t,re.S):
        k,typ,body=m.groups(); out[k]=(typ,body); order.append(k)
    return out,order
a,oa=entries(sys.argv[1]); b,ob=entries(sys.argv[2])
print("entries before",len(a),"after",len(b),"order identical",oa==ob)
print("only before",sorted(set(a)-set(b)),"only after",sorted(set(b)-set(a)))
for k in oa:
    if k in b and a[k]!=b[k]:
        print("==",k, a[k][0],"->",b[k][0])
        for l in difflib.unified_diff(a[k][1].splitlines(),b[k][1].splitlines(),lineterm="",n=0):
            if l[:3] not in("---","+++") and not l.startswith("@@"): print("   ",l)
