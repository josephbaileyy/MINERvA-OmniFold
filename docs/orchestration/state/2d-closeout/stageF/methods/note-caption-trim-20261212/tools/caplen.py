import re,sys
def caps(t):
    t=re.sub(r'(?<!\\)%.*','',t); out=[]
    for m in re.finditer(r'\\caption(\[[^\]]*\])?\{',t):
        i=m.end();d=1;j=i
        while d and j<len(t):
            d+= {'{':1,'}':-1}.get(t[j],0) if t[j-1]!='\\' else 0; j+=1
        c=t[i:j-1]; c=re.sub(r'\$[^$]*\$','X',c); c=re.sub(r'\\[a-zA-Z]+\*?(\[[^\]]*\])?','',c); c=re.sub(r'[{}~]',' ',c)
        out.append(len(c.split()))
    return out
if __name__=="__main__":
    for f in sys.argv[1:]:
        n=caps(open(f,errors='ignore').read()); print(f, n)
