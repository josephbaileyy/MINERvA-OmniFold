"""Post-HPSS verdict for one class: the hpss fetch's OUT against the committed list and copy fetches.
usage: verify_hpss.py <hpss fetch s.out> <list fetch s.out> <copy fetch s.out> <list sha256> <sums sha256> <job id> <archive path>
Every check prints PASS or FAIL, and the exit is 0 only when all of them pass.
 H1 the list fetch's list.tsv is at the GO's list sha, and the copy fetch's COPY.SHA256SUMS is at the GO's sums sha
 H2 the job's lane/hpss/manifest.tsv ('<sha>\t<size>\t<name>') is exactly the expected archive: each list row as
    <dest base>/<rel> at the COPY.SHA256SUMS digest and the list's size, in list order, then COPY.SHA256SUMS at the sums
    sha, then COPY-RECORD.json at the copy fetch's record digest
 H3 the read-back line: N members, N equal to the manifest of N; the stream sha256 EQUAL and equal to lane/hpss/stream.sha256
 H4 the job's tar -tvf listing (lane/hpss/tvf.txt), parsed here: names and sizes equal the manifest, in order;
    tvf-check.txt says EQUAL
 H5 members after: N of N unchanged
 H6 hpss.out: stream rc=0 hsi put rc=0; hashcreate rc=0; hashverify rc=0; read-back rcs all 0; 'renamed to <archive>
    and listed'; the last line 'ENS-HPSS DONE archive=<archive> stream_sha256=<stream.sha256>'
 H7 hsi-ls-after.txt lists <archive>
 H8 sacct: the job COMPLETED 0:0
Every fetched FILE section is checked against its own sha256 header."""
import sys, re, hashlib

hout, lout, cout, want_lsha, want_ssha, jid, archive = sys.argv[1:8]


def sections(path):
    t = open(path, "rb").read()
    out = {}
    for m in re.finditer(rb"^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n", t, re.M):
        raw = t[m.end():m.end() + int(m.group(3))]
        if hashlib.sha256(raw).hexdigest() != m.group(2).decode():
            raise SystemExit("FAIL section %s in %s: body is not at its header sha" % (m.group(1).decode(), path))
        out[m.group(1).decode()] = raw
    return t, out


bad = 0


def check(tag, ok, msg):
    global bad
    print("%s %s %s" % ("PASS" if ok else "FAIL", tag, msg))
    bad += not ok


ht, hs = sections(hout)
_, ls = sections(lout)
_, cs = sections(cout)
lraw, sraw, rraw = ls.get("list.tsv"), cs.get("COPY.SHA256SUMS"), cs.get("COPY-RECORD.json")
check("H1a", lraw is not None and hashlib.sha256(lraw).hexdigest() == want_lsha,
      "list.tsv sha256 %s" % (hashlib.sha256(lraw).hexdigest() if lraw else None))
check("H1b", sraw is not None and hashlib.sha256(sraw).hexdigest() == want_ssha,
      "COPY.SHA256SUMS sha256 %s" % (hashlib.sha256(sraw).hexdigest() if sraw else None))
check("H1c", rraw is not None, "COPY-RECORD.json in the copy fetch, sha256 %s"
      % (hashlib.sha256(rraw).hexdigest() if rraw else None))
if lraw is None or sraw is None or rraw is None:
    print("VERDICT FAIL (inputs missing)")
    sys.exit(1)
rows = [l.split("\t") for l in lraw.decode().splitlines()[2:]]
sums = {}
for l in sraw.decode().split("\n")[:-1]:
    sums[l[66:]] = l[:64]
dest_base = archive.rsplit("/", 1)[1][:-len(".tar")]
want = [(sums.get(r[1], "MISSING"), r[2], dest_base + "/" + r[1]) for r in rows]
want.append((want_ssha, str(len(sraw)), dest_base + "/COPY.SHA256SUMS"))
want.append((hashlib.sha256(rraw).hexdigest(), str(len(rraw)), dest_base + "/COPY-RECORD.json"))
N = len(want)
mraw = hs.get("lane/hpss/manifest.tsv")
man = [tuple(l.split("\t")) for l in mraw.decode().split("\n")[:-1]] if mraw is not None else []
diff = [i for i, (a, b) in enumerate(zip(man, want)) if a != b]
check("H2", mraw is not None and man == want,
      "manifest %d rows vs expected %d (%d list + sums + record); %d differ %s; list bytes %d"
      % (len(man), N, len(rows), len(diff) + abs(len(man) - N), [man[i] for i in diff[:2]],
         sum(int(r[2]) for r in rows)))
srows = [(l[:64], l[66:]) for l in sraw.decode().split("\n")[:-1]]
mby = {m[2]: m for m in man}
nmatch = sum(1 for d, rel in srows if mby.get(dest_base + "/" + rel, ("",))[0] == d)
mbytes = sum(int(m[1]) for m in man) if man and all(len(m) == 3 for m in man) else -1
lbytes = sum(int(r[2]) for r in rows)
check("H2b", nmatch == len(srows) == len(rows) and mbytes == lbytes + len(sraw) + len(rraw),
      "%d of %d COPY.SHA256SUMS rows (sums %s) are archive members at that digest; manifest bytes %d = list %d + "
      "sums %d + record %d" % (nmatch, len(srows), want_ssha[:8], mbytes, lbytes, len(sraw), len(rraw)))
st = (hs.get("lane/hpss/stream.sha256") or b"").decode().strip()
rb = (hs.get("lane/hpss/readback.txt") or b"").decode().strip()
check("H3", re.fullmatch(r"read-back: %d members, %d equal to the manifest of %d; stream sha256 %s EQUAL" % (N, N, N, st), rb)
      is not None and re.fullmatch(r"[0-9a-f]{64}", st) is not None, "[%s]; stream.sha256 %s" % (rb, st))
tv = hs.get("lane/hpss/tvf.txt")
got = []
if tv is not None:
    for line in tv.decode().splitlines():
        if line.strip():
            f = line.split(None, 5)
            got.append((f[5], f[2]) if len(f) == 6 else ("UNPARSED", line))
tc = (hs.get("lane/hpss/tvf-check.txt") or b"").decode().strip()
check("H4", got == [(w[2], w[1]) for w in want] and tc == "tar -tvf: %d members; EQUAL to the manifest (names, sizes, order)" % N,
      "parsed %d tvf lines, equal=%s; [%s]" % (len(got), got == [(w[2], w[1]) for w in want], tc))
af = (hs.get("lane/hpss/after.txt") or b"").decode().strip()
check("H5", af == "members after: %d of %d unchanged" % (N, N), "[%s]" % af)
ho = (hs.get("hpss.out") or b"").decode()
need = ["stream rc=0 hsi put rc=0", "hashcreate rc=0", "hashverify rc=0",
        "read-back: hsi get rc=0 tee rc=0 verify rc=0 tar -tvf rc=0", "renamed to %s and listed" % archive]
miss = [n for n in need if not re.search(r"^%s$" % re.escape(n), ho, re.M)]
last = ho.strip().split("\n")[-1] if ho.strip() else ""
check("H6", not miss and last == "ENS-HPSS DONE archive=%s stream_sha256=%s" % (archive, st),
      "missing %s; last [%s]" % (miss, last))
la = (hs.get("lane/hpss/hsi-ls-after.txt") or b"").decode()
check("H7", archive.rsplit("/", 1)[1] in la and not archive.endswith(".part"), "hsi ls after: [%s]" % la.strip()[-200:])
sac = re.search(rb"^%s\|enscopy_hpss\|(\w+)\|(\d+:\d+)\|" % jid.encode(), ht, re.M)
check("H8", bool(sac) and sac.groups() == (b"COMPLETED", b"0:0"), "sacct %s" % (sac.groups() if sac else None,))
print("VERDICT %s (%d failed)" % ("PASS" if bad == 0 else "FAIL", bad))
sys.exit(0 if bad == 0 else 1)
