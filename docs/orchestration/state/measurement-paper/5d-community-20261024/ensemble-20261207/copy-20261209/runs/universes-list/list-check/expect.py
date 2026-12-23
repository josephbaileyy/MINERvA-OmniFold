"""Independent expectation for the universes copy list, derived from committed fetches only (not from any reader):
the production fetch's PW MANIFEST (every file but deploy/, at 05:10Z, before the verify) plus the verify fetch's three
receipts (under the skipped verify-20261211T071438Z/out/). Optionally compares a fetched list.tsv against it.
usage: expect.py <pkg dir ensemble-20261207> [list.tsv]"""
import re, sys, json, hashlib, collections
base = sys.argv[1]
run = open(base + "/arrays-a-run-20261211/fetch-20261211T051000Z/s.out").read()
vfy = open(base + "/verify-arrays-run-20261211/fetch-20261211T074107Z/s.out").read()
man = {}
for l in run[run.index("== MANIFEST"):].splitlines()[1:]:
    t = l.split("\t")
    if len(t) == 3:
        man[t[2]] = (t[0], int(t[1]))
def section(text, name):
    m = re.search(r"^== FILE %s sha256=(\S+) bytes=(\d+)\n" % re.escape(name), text, re.M)
    raw = text[m.end():m.end() + int(m.group(2))].encode()
    assert hashlib.sha256(raw).hexdigest() == m.group(1)
    return raw, m.group(1)
def attempts(raw, col):
    lines = [l.split("\t") for l in raw.decode().splitlines() if l and not l.startswith("#")]
    return {r[lines[0].index(col)] for r in lines[1:]}
mraw, _ = section(vfy, "out/class-manifest.tsv"); rraw, _ = section(vfy, "out/class-repeats.tsv")
att = attempts(mraw, "attempt") | attempts(rraw, "attempt")
row = json.load(open(base + "/copy-20261209/copy-specs.json"))["classes"]["universes"]
exp = {}
for p, (h, n) in man.items():
    kind = "evidence" if any(p.startswith(a + "/") for a in att) else "context"
    if kind == "context":
        assert p in row["context"], p
    exp[p] = (kind, n, h)
V = "verify-20261211T071438Z/out/"
for name in ("class-manifest.tsv", "class-verify.json", "class-repeats.tsv"):
    raw, h = section(vfy, "out/" + name)
    exp[V + name] = ("receipt", len(raw), h)
c = collections.Counter(k for k, _, _ in exp.values())
b = collections.Counter()
for k, n, _ in exp.values():
    b[k] += n
print("EXPECTED files=%d bytes=%d  by kind: %s  bytes: %s  attempts=%d  size-only (>=64 MiB) rows=%d" % (
    len(exp), sum(b.values()), dict(c), dict(b), len(att), sum(1 for _, _, h in exp.values() if h == "size-only")))
if len(sys.argv) > 2:
    sys.path.insert(0, base + "/copy-20261209")
    import ensemble_copy as ec                       # its own parser: schema, header, sorting, one row per path
    raw = open(sys.argv[2], "rb").read()
    rows = ec.parse_list(raw)
    got = {p: (k, n, h) for k, p, n, h in rows}
    bad = 0
    for p in sorted(set(exp) | set(got)):
        if p not in got:
            print("MISSING from the list:", p, exp[p][:2]); bad += 1; continue
        if p not in exp:
            print("EXTRA in the list:", p, got[p][:2]); bad += 1; continue
        (ek, en, eh), (gk, gn, gh) = exp[p], got[p]
        if (ek, en) != (gk, gn):
            print("KIND/SIZE differ:", p, "expected", (ek, en), "listed", (gk, gn)); bad += 1
        elif eh != "size-only" and eh != gh:
            print("DIGEST differs:", p, "expected", eh, "listed", gh); bad += 1
        elif eh == "size-only" and gk == "context" and gh != row["context"][p]:
            print("DIGEST differs from the row pin:", p); bad += 1
    gb = sum(n for _, n, _ in got.values())
    xd = sum(1 for p in exp if exp[p][2] != "size-only")
    print("LIST files=%d bytes=%d sha256(list.tsv)=%s" % (len(got), gb, hashlib.sha256(raw).hexdigest()))
    print("digests cross-checked against the production MANIFEST: %d of %d (the rest are >= 64 MiB, size-only there)"
          % (xd, len(exp)))
    print("COMPARE: %s (%d differences)" % ("MATCH" if bad == 0 else "DIFFER", bad))
    sys.exit(0 if bad == 0 else 1)
