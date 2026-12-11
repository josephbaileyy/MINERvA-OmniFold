import sys, hashlib, re
lout, cout, outp, plant = sys.argv[1:5]
A = "/home/j/josephrb/mnv-ensemble-copy-20261211/ensemble-arraysa-universes-20261211T033148Z.tar"
def sec(path, name):
    t = open(path, "rb").read()
    m = re.search(rb"^== FILE %s sha256=(\S+) bytes=(\d+)\n" % re.escape(name.encode()), t, re.M)
    return t[m.end():m.end() + int(m.group(2))]
lraw, sraw, rraw = sec(lout, "list.tsv"), sec(cout, "COPY.SHA256SUMS"), sec(cout, "COPY-RECORD.json")
base = "ensemble-arraysa-universes-20261211T033148Z"
sums = {l[66:]: l[:64] for l in sraw.decode().split("\n")[:-1]}
rows = [l.split("\t") for l in lraw.decode().splitlines()[2:]]
man = [(sums[r[1]], r[2], base + "/" + r[1]) for r in rows]
man += [(hashlib.sha256(sraw).hexdigest(), str(len(sraw)), base + "/COPY.SHA256SUMS"),
        (hashlib.sha256(rraw).hexdigest(), str(len(rraw)), base + "/COPY-RECORD.json")]
if plant == "sha":
    man[5] = ("0" * 64,) + man[5][1:]
if plant == "drop":
    man = man[:-1]
N = len(man) if plant != "drop" else len(man) + 1
st = "ab" * 32
files = {
 "lane/hpss/manifest.tsv": "".join("%s\t%s\t%s\n" % m for m in man),
 "lane/hpss/stream.sha256": st + "\n",
 "lane/hpss/readback.txt": "read-back: %d members, %d equal to the manifest of %d; stream sha256 %s EQUAL\n" % (N, N, N, st if plant != "stream" else "cd" * 32),
 "lane/hpss/tvf.txt": "".join("-rw-r--r-- u/g %s 2026-12-11 06:22 %s\n" % (m[1], m[2]) for m in man),
 "lane/hpss/tvf-check.txt": "tar -tvf: %d members; EQUAL to the manifest (names, sizes, order)\n" % N,
 "lane/hpss/after.txt": "members after: %d of %d unchanged\n" % (N, N),
 "lane/hpss/hsi-ls-after.txt": "-rw------- 1 josephrb josephrb 2 1 Dec 11 19:10 %s\n" % A.rsplit("/", 1)[1],
 "hpss.out": "stream rc=0 hsi put rc=0\nhashcreate rc=0\nhashverify rc=%s\nread-back: hsi get rc=0 tee rc=0 verify rc=0 tar -tvf rc=0\nrenamed to %s and listed\nhpss rc=0 x\nENS-HPSS DONE archive=%s stream_sha256=%s\n" % ("1" if plant == "hv" else "0", A, A, st),
}
o = ["host=x mode=hpss", "== sacct 63027160", "JobID|JobName|State|ExitCode|",
     "63027160|enscopy_hpss|%s|0:0|a|b|1|n||t" % ("FAILED" if plant == "sacct" else "COMPLETED")]
b = ("\n".join(o) + "\n").encode()
for k, v in files.items():
    v = v.encode()
    b += b"== FILE %s sha256=%s bytes=%d\n" % (k.encode(), hashlib.sha256(v).hexdigest().encode(), len(v)) + v + b"\n"
open(outp, "wb").write(b)
