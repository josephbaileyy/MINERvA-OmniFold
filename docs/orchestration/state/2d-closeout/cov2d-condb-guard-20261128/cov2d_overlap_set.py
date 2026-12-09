"""Print every cov2d window and fenced job alive between two audit listings (guard rev 11, condition (B)).

Usage: cov2d_overlap_set.py LEDGER T0 T1      (T0, T1 as YYYY-MM-DDTHH:MM:SSZ, T0 <= T1)

LEDGER is ~/.cov2d/window-ledger.tsv: utc, event, token, detail (tab-separated). A window lives from its OPEN to its
RELEASE or DROPPED; a fenced job from its token's OPEN (it may have been submitted any time in that window; the
REGISTER line, detail ID:NAME, names it and its token) to its TERMINAL; no end means still alive. An item
overlaps [T0, T1] if it starts at or before T1 and has no end or ends at or after T0. If an atime moved between the
two listings, every printed item STOPs. Exit 0 with the set (possibly empty), 2 on any malformed input (fail closed).
"""
import re
import sys

ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
TOKEN = re.compile(r"^ACK-COV2D-[A-Za-z0-9-]+$")
PAIR = re.compile(r"^[0-9]+:[a-z0-9_]+$")
EVENTS = {"OPEN", "HELD", "RELEASE", "DROPPED", "REGISTER", "TERMINAL"}


def fail(msg):
    print("OVERLAP REFUSED: " + msg)
    sys.exit(2)


def main(argv):
    if len(argv) != 4:
        fail("usage: cov2d_overlap_set.py LEDGER T0 T1")
    path, t0, t1 = argv[1:]
    if not (ISO.match(t0) and ISO.match(t1)) or t0 > t1:
        fail("T0/T1 must be ISO UTC with T0 <= T1")
    win, job, owner = {}, {}, {}
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except OSError as e:
        fail("cannot read %s: %s" % (path, e))
    last = ""
    for n, line in enumerate(lines, 1):
        f = line.split("\t")
        if len(f) != 4 or not ISO.match(f[0]) or f[1] not in EVENTS:
            fail("line %d malformed: %r" % (n, line))
        utc, ev, tok, det = f
        if utc < last:
            fail("line %d goes back in time" % n)
        last = utc
        if ev == "TERMINAL":
            if tok != "-" or not PAIR.match(det) or det not in job or job[det][1] is not None:
                fail("line %d: TERMINAL for an unregistered or already ended job: %r" % (n, line))
            job[det][1] = utc
            continue
        if not TOKEN.match(tok):
            fail("line %d: bad token %r" % (n, tok))
        if ev == "OPEN":
            if tok in win:
                fail("line %d: token %s opened twice" % (n, tok))
            win[tok] = [utc, None]
        elif ev == "HELD":
            if tok not in win or win[tok][1] is not None:
                fail("line %d: HELD outside an open window" % n)
        elif ev in ("RELEASE", "DROPPED"):
            if tok not in win or win[tok][1] is not None:
                fail("line %d: %s of a window that is not open" % (n, ev))
            win[tok][1] = utc
        elif ev == "REGISTER":
            if not PAIR.match(det) or tok not in win or win[tok][1] is not None:
                fail("line %d: REGISTER malformed or outside its token's open window: %r" % (n, line))
            jid = det.split(":")[0]
            if jid in owner and (owner[jid] != (tok, det)):
                fail("line %d: job id %s registered again under another token or name: %r" % (n, jid, line))
            if jid not in owner:   # a release retried after a failed lock rewrite repeats the same line: kept once
                owner[jid] = (tok, det)
                job[det] = [win[tok][0], None]

    def alive(iv):
        return iv[0] <= t1 and (iv[1] is None or iv[1] >= t0)

    out = ["window %s %s..%s" % (k, v[0], v[1] or "open") for k, v in sorted(win.items()) if alive(v)]
    out += ["job %s %s..%s" % (k, v[0], v[1] or "open") for k, v in sorted(job.items()) if alive(v)]
    print("overlap %s..%s: %d item(s)" % (t0, t1, len(out)))
    for o in out:
        print(o)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
