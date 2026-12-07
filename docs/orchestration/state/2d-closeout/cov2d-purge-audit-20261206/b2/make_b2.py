#!/usr/bin/env python3
"""B'' (cov2d purge audit, 2026-12-07): the 537 non-deploy files of the three 11-15/11-16 protected roots, streamed to
HPSS by B''s method. Built in two steps, both checkable byte for byte:
1. list-b2.json: from the rev-2 listing (../listing-20261206T181445Z/listing.json.gz, raw sha256 c6fe78bc), every row
   of type file under the three roots whose top-level entry does not start with "deploy"; rows [path, size, mtime_ns]
   in the listing's order. It must hold 537 files and 3,264,058,775 bytes, each with nlink 1.
2. cov2d_protected_stream_hpss_b2.sh: make_stream_script.py's output for that list (template a1bbb365, unchanged),
   then exactly four lines replaced, because B''s lane and HPSS names exist and the script refuses existing names:
   the header line naming the listing, LANE, H and R (20261206 -> 20261207). Nothing else differs from a B'-method
   fill of this list.
usage: make_b2.py            (writes list-b2.json and the script; refuses if either exists)
       make_b2.py --check    (rebuilds both in memory; exit 0 only if both equal the files byte for byte)"""
import gzip, hashlib, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
LISTING = os.path.join(UP, "listing-20261206T181445Z", "listing.json.gz")
LISTING_RAW_SHA = "c6fe78bc497c4ad23e39fe66df6925ea8cee647509fbe0211c90070c193ca8ac"
TEMPLATE_SHA = "a1bbb3654200f60a9335ebf1cdd109f9aabc486b6b1f4bf46c6f1675e009fca0"
ROOTS = ["/pscratch/sd/j/josephrb/cov2d-re2shapes-20261115", "/pscratch/sd/j/josephrb/cov2d-cr-g2r-20261116",
         "/pscratch/sd/j/josephrb/cov2d-xk-g2r-20261116"]
N, BYTES = 537, 3264058775
SWAP = [
    ("# The file list is embedded below (made by make_stream_script.py from the 12-06 listing e4eb1557) with each file's",
     "# The file list is embedded below (made by b2/make_b2.py from the 12-06 rev-2 listing f05a00f4) with each file's"),
    ("LANE=$P/cov2d-protected-stream-20261206", "LANE=$P/cov2d-protected-stream-20261207"),
    ("H=/home/j/josephrb/cov2d-protected-stream-20261206", "H=/home/j/josephrb/cov2d-protected-stream-20261207"),
    ("R=cov2d-protected-stream-20261206", "R=cov2d-protected-stream-20261207"),
]


def build_list():
    raw = gzip.open(LISTING).read()
    assert hashlib.sha256(raw).hexdigest() == LISTING_RAW_SHA, "the listing is not c6fe78bc"
    d = json.loads(raw)
    rows = []
    for r in ROOTS:
        R = d["roots"][r]
        assert R["dirs_atime_moved"] == [], r
        for name, kind, size, mtime_ns, atime_ns, ctime_ns, nlink in R["rows"]:
            if kind == "file" and not name.split("/")[0].startswith("deploy"):
                assert nlink == 1 and "'" not in name and "\n" not in name, name
                rows.append([r + "/" + name, size, mtime_ns])
    assert len(rows) == N and sum(x[1] for x in rows) == BYTES, (len(rows), sum(x[1] for x in rows))
    return json.dumps(rows, separators=(",", ":")) + "\n"


def build_script(list_text):
    t = open(os.path.join(UP, "cov2d_protected_stream_hpss.template.sh"), "rb").read()
    assert hashlib.sha256(t).hexdigest() == TEMPLATE_SHA, "the template is not a1bbb365"
    with tempfile.TemporaryDirectory() as d:
        lp, sp = os.path.join(d, "list.json"), os.path.join(d, "out.sh")
        open(lp, "w").write(list_text)
        subprocess.run([sys.executable, "-I", "-B", os.path.join(UP, "make_stream_script.py"), lp, sp], check=True,
                       stdout=subprocess.DEVNULL)
        s = open(sp).read()
    for a, b in SWAP:
        assert s.count(a) == 1, a
        s = s.replace(a, b)
    assert "20261206" not in s.replace("12-06", ""), "a 20261206 name is left"
    return s


def main():
    lt = build_list(); st = build_script(lt)
    lf, sf = os.path.join(HERE, "list-b2.json"), os.path.join(HERE, "cov2d_protected_stream_hpss_b2.sh")
    if sys.argv[1:] == ["--check"]:
        ok = open(lf).read() == lt and open(sf).read() == st
        print("rebuild", "EQUAL" if ok else "DIFFERENT")
        sys.exit(0 if ok else 1)
    assert sys.argv[1:] == []
    with open(lf, "x") as f: f.write(lt)
    with open(sf, "x") as f: f.write(st)
    print("list-b2.json rows %d bytes %d sha256 %s" % (N, BYTES, hashlib.sha256(lt.encode()).hexdigest()))
    print("cov2d_protected_stream_hpss_b2.sh sha256", hashlib.sha256(st.encode()).hexdigest())


if __name__ == "__main__":
    main()
