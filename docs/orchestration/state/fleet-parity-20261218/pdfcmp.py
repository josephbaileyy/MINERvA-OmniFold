import sys, pikepdf, hashlib
a, b = (pikepdf.open(p) for p in sys.argv[1:3])
print("pages", len(a.pages), len(b.pages))
diff_pages = [i for i,(x,y) in enumerate(zip(a.pages, b.pages)) if hashlib.sha256(b"".join(c.read_bytes() for c in ([x.obj.Contents] if isinstance(x.obj.Contents, pikepdf.Stream) else x.obj.Contents))).digest() != hashlib.sha256(b"".join(c.read_bytes() for c in ([y.obj.Contents] if isinstance(y.obj.Contents, pikepdf.Stream) else y.obj.Contents))).digest()]
print("content-stream-diff pages", len(diff_pages), diff_pages[:10])
def h(o):
    try: return hashlib.sha256(o.read_bytes()).hexdigest()[:12]
    except Exception: return None
sa = sorted(filter(None, (h(o) for o in a.objects if isinstance(o, pikepdf.Stream))))
sb = sorted(filter(None, (h(o) for o in b.objects if isinstance(o, pikepdf.Stream))))
print("streams", len(sa), len(sb), "multiset-equal", sa == sb, "only-a", len(set(sa)-set(sb)), "only-b", len(set(sb)-set(sa)))
print("docinfo a", {k:str(v) for k,v in a.docinfo.items() if k in ('/CreationDate','/ModDate','/Producer','/PTEX.FullBanner')})
print("docinfo b", {k:str(v) for k,v in b.docinfo.items() if k in ('/CreationDate','/ModDate','/Producer','/PTEX.FullBanner')})
print("ID equal", str(a.trailer.get('/ID')) == str(b.trailer.get('/ID')))
