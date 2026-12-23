"""Post-copy verdict for one class: the copy fetch's OUT against the committed list.
usage: verify_copy.py <copy fetch s.out> <list.tsv> <expected list sha256> <job id>
Checks (each prints PASS/FAIL; exit 0 only when all pass):
 V1 list.tsv is at the GO's list sha
 V2 COPY.SHA256SUMS (the job's pscratch copy of DEST's) parses: '<64 hex>  <path>', sorted, LF, each path once
 V3 its paths are exactly the list's paths, and each sha equals the list's sha (every row: evidence, context, receipt)
 V4 copy.out ends 'ENS-COPY DONE files=N bytes=B sums_sha256=S atime_moved=A' with N=list rows, B=list bytes,
    S=sha256(COPY.SHA256SUMS), A=0
 V5 COPY-RECORD.json (if fetched) agrees: files, bytes, list_sha256, sums_sha256, atime_moved, slurm_job
 V6 sacct: the job COMPLETED 0:0
The CFS bytes themselves are read back inside the job: each file is hashed from its CFS partial after fsync and must
equal the streamed source hash before it is linked (ensemble_copy.py), so V3+V4 is the CFS tree's content at write."""
import sys, re, hashlib, json
out, lst, want_lsha, jid = sys.argv[1:5]
t = open(out, "rb").read()
def section(name):
    m = re.search(rb"^== FILE %s sha256=(\S+) bytes=(\d+)\n" % re.escape(name.encode()), t, re.M)
    if not m:
        return None
    raw = t[m.end():m.end() + int(m.group(2))]
    assert hashlib.sha256(raw).hexdigest() == m.group(1).decode(), name
    return raw
bad = 0
def check(tag, ok, msg):
    global bad
    print("%s %s %s" % ("PASS" if ok else "FAIL", tag, msg)); bad += not ok
lraw = open(lst, "rb").read()
check("V1", hashlib.sha256(lraw).hexdigest() == want_lsha, "list.tsv sha256 %s" % hashlib.sha256(lraw).hexdigest())
rows = [l.split("\t") for l in lraw.decode().splitlines()[2:]]
lsha = {r[1]: r[3] for r in rows}; lbytes = sum(int(r[2]) for r in rows)
sraw = section("COPY.SHA256SUMS")
check("V2a", sraw is not None, "COPY.SHA256SUMS fetched")
if sraw is not None:
    lines = sraw.decode().split("\n")
    ok = lines[-1] == "" and all(re.fullmatch(r"[0-9a-f]{64}  \S.*", l) for l in lines[:-1])
    sums = [(l[66:], l[:64]) for l in lines[:-1]]
    paths = [p for p, _ in sums]
    check("V2", ok and paths == sorted(paths) and len(set(paths)) == len(paths), "%d lines, sorted, unique, LF" % len(sums))
    sd = dict(sums)
    missing = sorted(set(lsha) - set(sd)); extra = sorted(set(sd) - set(lsha))
    diff = sorted(p for p in set(lsha) & set(sd) if lsha[p] != sd[p])
    check("V3", not missing and not extra and not diff,
          "paths %d vs list %d; missing %d, extra %d, sha differs %d %s" % (len(sd), len(lsha), len(missing), len(extra),
                                                                          len(diff), (missing + extra + diff)[:3]))
    ssha = hashlib.sha256(sraw).hexdigest()
    craw = section("copy.out")
    last = craw.decode().strip().split("\n")[-1] if craw else ""
    m = re.fullmatch(r"ENS-COPY DONE files=(\d+) bytes=(\d+) sums_sha256=([0-9a-f]{64}) atime_moved=(\d+)", last)
    check("V4", bool(m) and (int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4))) == (len(rows), lbytes, ssha, 0),
          "copy.out last line [%s]; want files=%d bytes=%d sums=%s atime_moved=0" % (last, len(rows), lbytes, ssha))
    rraw = section("COPY-RECORD.json")
    if rraw is not None:
        r = json.loads(rraw)
        got = (r.get("files"), r.get("bytes"), r.get("list_sha256"), r.get("sums_sha256"), r.get("atime_moved"), str(r.get("slurm_job")))
        check("V5", got == (len(rows), lbytes, want_lsha, ssha, 0, jid), "COPY-RECORD %s" % (got,))
    else:
        print("NOTE V5 COPY-RECORD.json not in the fetch (it lives on CFS)")
sac = re.search(rb"^%s\|enscopy_copy\|(\w+)\|(\d+:\d+)\|" % jid.encode(), t, re.M)
check("V6", bool(sac) and sac.groups() == (b"COMPLETED", b"0:0"), "sacct %s" % (sac.groups() if sac else None,))
print("VERDICT %s (%d failed)" % ("PASS" if bad == 0 else "FAIL", bad))
sys.exit(0 if bad == 0 else 1)
