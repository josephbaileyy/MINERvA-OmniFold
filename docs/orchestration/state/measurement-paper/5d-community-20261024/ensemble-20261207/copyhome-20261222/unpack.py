#!/usr/bin/env python3
"""Check one copied tar against its pins, then unpack it into a new directory (copyhome-20261222; stdlib only).

    python3 -I -B unpack.py ms139|closure|central|pool|ptruth|carbon135|period2d|v2members|v1replay|v2added|u1c|order3|periods139r|tunes139|covcmp|v2b2|v2b3|v2b4 <s.out> <new directory>
    python3 -I -B unpack.py gencmp|gencmpH|gencmpN <s.out> <new directory> <PW name> <sha256 of its out.sha256>
    python3 -I -B unpack.py native|dnrepeat|run5a|jan4 <s.out> <new directory> <s.err>

Every member must be a plain file on the list, once, with its pinned size and sha256, and none may be missing. 138 files of
`native` have no recorded sha256: they must have their listed size and the sha256 that the copy's own log (s.err) read on NERSC, which
shows the transfer was exact and nothing about the file's origin. The PASS line counts them. `dnrepeat`, `run5a` and `jan4` may lack
a file that the copy's own log says was MISSING on NERSC: the line then starts with PARTIAL, and the exit code is 4. Any other failure: exit 2; the set is checked in full before anything is written. The paths below the new directory are those below /pscratch/sd/j/josephrb."""
import hashlib
import re
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OWN = {"covcmp": "fetch_covcmp.sh", "v2b2": "fetch_v2batches.sh", "v2b3": "fetch_v2batches.sh", "v2b4": "fetch_v2batches.sh"}       # sets that are not in files.tsv
PARTIAL = ("dnrepeat", "run5a", "jan4")     # sets whose copy may report a file MISSING and still send the others


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pins(which, listing, extra):
    if not which.startswith("gencmp"):
        if which in OWN:            # its list is only in its remote script
            text = (HERE / OWN[which]).read_text().split("\ncat <<'@@END'\n")[1].split("\n@@END\n")[0]
        else:
            text = (HERE / "files.tsv").read_text()
        rows = [ln.split("\t") for ln in text.splitlines()]
        read = dict(re.findall(r"^SIZE-ONLY ([0-9a-f]{64}) \d+ (\S+)$", Path(extra[0]).read_text(), re.M)) if which == "native" else {}
        read = {p: s for s, p in read.items()}
        gone = set(re.findall(r"^MISSING (\S+)$", Path(extra[0]).read_text(), re.M)) if which in PARTIAL else set()
        out = {p: (read.get(p) if s == "-" else s, None if n == "-" else int(n)) for w, s, n, p in rows if w == which}
        if not gone < set(out):
            raise ValueError(f"the copy's log says MISSING of every file, or of one that is not in the set: {sorted(gone)[:5]}")
        out = {p: v for p, v in out.items() if p not in gone}
        if None in (s for s, _ in out.values()):
            raise ValueError("a file without a recorded sha256 is not in the copy's log")
        return out
    pw, want = extra
    if listing is None or sha(listing) != want:
        raise ValueError("out.sha256 is missing or not the pinned one")
    if which in ("gencmpH", "gencmpN"):
        rows = [re.fullmatch(r"([0-9a-f]{64})  (out(?:/[A-Za-z0-9][A-Za-z0-9._-]*){1,2})", ln) for ln in listing.decode().splitlines()]
        if not rows or not all(rows):
            raise ValueError("out.sha256 does not hold plain rows")
        return {f"{pw}/out.sha256": (want, None)} | {f"{pw}/{m[2]}": (m[1], None) for m in rows}
    rows = [re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9][A-Za-z0-9._-]*)", ln) for ln in listing.decode().splitlines()]
    if len(rows) != 34 or not all(rows):
        raise ValueError("out.sha256 does not hold 34 plain rows")
    return {f"{pw}/out.sha256": (want, None)} | {f"{pw}/out/{m[2]}": (m[1], None) for m in rows}


def digest(fh, to=None):
    h, n = hashlib.sha256(), 0
    while b := fh.read(1 << 22):
        h.update(b)
        n += len(b)
        if to:
            to.write(b)
    return h.hexdigest(), n


def main(argv):
    if not (len(argv) == 3 and argv[0] in ("ms139", "closure", "central", "pool", "ptruth", "carbon135", "period2d", "v2members", "v1replay", "v2added", "u1c", "order3", "periods139r", "tunes139", *OWN) or len(argv) == 5 and argv[0] in ("gencmp", "gencmpH", "gencmpN")
            or len(argv) == 4 and argv[0] in ("native", *PARTIAL)):
        print(__doc__)
        return 2
    which, src, out = argv[0], Path(argv[1]), Path(argv[2])
    try:
        got, listing = {}, None
        with tarfile.open(src, "r:") as t:
            for m in t:
                if not m.isreg() or m.name in got:
                    raise ValueError(f"{m.name}: not a plain file, or twice")
                if which.startswith("gencmp") and m.name == f"{argv[3]}/out.sha256" and m.size < 1 << 16:
                    listing = t.extractfile(m).read()
                got[m.name] = digest(t.extractfile(m))
            want = pins(which, listing, argv[3:])
            if set(got) != set(want):
                raise ValueError(f"not the pinned set: {sorted(set(got) ^ set(want))[:5]}")
            for p, (s, n) in want.items():
                if got[p][0] != s or n not in (None, got[p][1]):
                    raise ValueError(f"{p}: differs from its pin")
            out.mkdir()
            for p in want:
                f = out / p
                f.parent.mkdir(parents=True, exist_ok=True)
                with open(f, "xb") as fh:
                    if digest(t.extractfile(p), fh) != got[p]:
                        raise ValueError(f"{p}: changed while unpacking")
    except (ValueError, OSError, tarfile.TarError) as e:
        print(f"STOP {e}")
        return 2
    gone = sum(ln.split("\t")[0] == which for ln in (HERE / "files.tsv").read_text().splitlines()) - len(got) if which in PARTIAL else 0
    with open(src, "rb") as fh:
        print(f"{'PARTIAL, ' + str(gone) + ' MISSING on NERSC,' if gone else 'PASS'} {which}: {len(got)} files, {sum(n for _, n in got.values())} bytes, in {out}; tar sha256 {digest(fh)[0]}"
              + ("; 138 event files checked by SIZE ONLY against a record" if which == "native" else ""))
    return 4 if gone else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
