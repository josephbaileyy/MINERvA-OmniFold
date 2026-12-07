"""cov2d set 3: compare a run's recorded source atimes with A rev 2's listing (the director's (C), 2026-12-07).
The copy takes its atime baseline in its own pass 1, so a move in a run that ended without reporting (a dead ssh pipe)
would be invisible to the next run. This check compares every `pass1` and `source-after` atime_ns in an OUT's
copy.jsonl with the atime_ns that A rev 2's listing (listing-20261206T181445Z, sha256 pinned below) recorded for that
file, and every `src-dir` line's atime_ns with the listing's own record of the directory. It reads only the committed
listing and the OUT (run it after the OUT is committed); it touches nothing on NERSC.
A SHORT OR PARTIAL OUT IS NOT AN ERROR (the director, 2026-12-07): every pass1, source-after and src-dir line that IS
present is compared (a partial log still fails on any difference it shows); no such line at all (a launch that failed
at ssh, an OUT with no copy.jsonl, a run that stopped before or during pass 1) is nothing to compare; an unparsable
LAST line (a log cut mid-line by a dead pipe) is skipped and counted. What a short run did not print is verified by the
next run's pass 1, which the check on that next OUT compares. The counts compared are printed.
usage: /usr/bin/python3 -I -B check_vs_listing_set3.py <OUT dir> [listing.json.gz]
exit 0 = every recorded atime present equals the listing's (the counts are printed, zero included);
     1 = an atime differs: the same incident as rc 7 (each differing path is printed on an ATIME-DIFFERS line);
     3 = no atime differs, but the directory's mtime or ctime differs from the listing's (an entry added or removed
         since 12-06): a human looks;
     2 = the check could not run (no OUT directory, an unparsable line other than the last, a record naming a file not
         in the listing or without its times, the listing's sha256).
The last line is `ATIME-CHECK OK|DIFFERS|DIR-CHANGED|ERROR ...`; the launcher runs this on every earlier OUT and
refuses to connect unless each exits 0."""
import gzip, hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LISTING = os.path.join(HERE, "..", "listing-20261206T181445Z", "listing.json.gz")
LISTING_SHA = "ef0498815d7813da1b126496227ce40dbfabb9e81cb8230b87843ce59308b292"
ROOT = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware"


def fail(msg):
    print("ATIME-CHECK ERROR %s" % msg)
    sys.exit(2)


def main():
    if len(sys.argv) not in (2, 3):
        fail("usage: check_vs_listing_set3.py <OUT dir> [listing.json.gz]")
    out = sys.argv[1]
    lp = sys.argv[2] if len(sys.argv) == 3 else LISTING
    raw = open(lp, "rb").read() if os.path.isfile(lp) else None
    if raw is None or hashlib.sha256(raw).hexdigest() != LISTING_SHA:
        fail("the listing %s is missing or not sha256 %s" % (lp, LISTING_SHA))
    R = json.loads(gzip.decompress(raw))["roots"][ROOT]
    want = {r[0]: r[4] for r in R["rows"]}            # name -> atime_ns (fields: name kind size mtime atime ctime nlink)
    d_m, d_a, d_c = R["self"][3], R["self"][4], R["self"][5]
    if not os.path.isdir(out):
        fail("no OUT directory %s" % out)
    jp = os.path.join(out, "copy.jsonl")
    lines = open(jp, encoding="utf-8", errors="replace").read().splitlines() if os.path.isfile(jp) else []
    n_file = n_dir = truncated = 0
    differs, dir_changed = [], []
    for i, line in enumerate(lines, 1):
        if not line.startswith("{"):
            continue
        try:
            r = json.loads(line)
        except ValueError:
            if i == len(lines):           # the last line, cut mid-line (a dead pipe): skipped and counted
                truncated = 1
                continue
            fail("copy.jsonl line %d (not the last) does not parse" % i)
        step = r.get("step")
        if step in ("pass1", "source-after"):
            n = r.get("file")
            if n not in want or not isinstance(r.get("atime_ns"), int):
                fail("copy.jsonl line %d: %r is not a listed file of the directory, or has no atime_ns" % (i, n))
            n_file += 1
            if r["atime_ns"] != want[n]:
                differs.append((ROOT + "/" + n, want[n], r["atime_ns"], "%s line %d" % (step, i)))
        elif step == "src-dir":
            if not all(isinstance(r.get(k), int) for k in ("atime_ns", "mtime_ns", "ctime_ns")):
                fail("copy.jsonl line %d: a src-dir line without its times" % i)
            n_dir += 1
            if r["atime_ns"] != d_a:
                differs.append((ROOT, d_a, r["atime_ns"], "src-dir %s line %d" % (r.get("when"), i)))
            if (r["mtime_ns"], r["ctime_ns"]) != (d_m, d_c):
                dir_changed.append("src-dir %s line %d: mtime_ns %d ctime_ns %d, listed %d %d"
                                   % (r.get("when"), i, r["mtime_ns"], r["ctime_ns"], d_m, d_c))
    for p, a0, a1, where in differs:
        print("ATIME-DIFFERS %s listed %d recorded %d (%s)" % (p, a0, a1, where))
    for x in dir_changed:
        print("DIR-CHANGED %s" % x)
    counts = "file_records=%d dir_records=%d truncated_last_line=%d copy_jsonl=%s out=%s" % (
        n_file, n_dir, truncated, "present" if os.path.isfile(jp) else "absent", out)
    if differs:
        print("ATIME-CHECK DIFFERS %d record(s) differ from the listing: an incident to the director (as rc 7); %s"
              % (len(differs), counts))
        sys.exit(1)
    if dir_changed:
        print("ATIME-CHECK DIR-CHANGED the directory's mtime/ctime differs from the listing (a human looks); %s" % counts)
        sys.exit(3)
    print("ATIME-CHECK OK every recorded atime present equals the listing's; %s" % counts)
    sys.exit(0)


if __name__ == "__main__":
    main()
