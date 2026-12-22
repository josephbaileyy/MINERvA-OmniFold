#!/usr/bin/env python3
"""Check the fetched tar against its log and the list, and write the good files out (t1-atrisk-copy-20261222).

    python3 -I -B unpack.py <s.out> <s.err> <new directory>

Every listed file must be accounted for by exactly one log line (GOT, MISSING or FETCH-ERROR). A file is written only if its bytes
are the logged ones and, for the stability set, the committed ones. It writes them under the new directory at their paths
below /pscratch/sd/j/josephrb, plus COPY.tsv (set, sha256, bytes, mtime, atime, path). It never opens an array.
Exit 0: all 121 are home; 5: some are not (each is named); 3: the tar or the log cannot be trusted, nothing is written.
"""
import hashlib
import io
import re
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(argv):
    if len(argv) != 3:
        raise SystemExit(__doc__)
    tar, log, out = map(Path, argv)
    want = {p: (w, s, n) for w, s, n, p in (ln.split("\t") for ln in (HERE / "files.tsv").read_text().splitlines())}
    if out.exists():
        print(f"STOP {out} exists")
        return 3
    got, gone, failed = {}, [], []
    for ln in log.read_text().splitlines():
        g = re.fullmatch(r"GOT (\w+) ([0-9a-f]{64}) (\d+) (\d+) (\d+) (\S+)", ln)
        m = re.fullmatch(r"MISSING (\w+) (\S+)", ln) or re.fullmatch(r"FETCH-ERROR (\w+) (\S+): .*", ln)
        if g:
            path, kind = g[6], g[1]
        elif m:
            path, kind = m[2], m[1]
        else:
            continue
        if path not in want or want[path][0] != kind or path in got or path in gone or path in failed:
            print(f"STOP the log names {path!r} wrongly or twice")
            return 3
        if g:
            got[path] = g.groups()
        else:
            (gone if ln.startswith("MISSING") else failed).append(path)
    if len(got) + len(gone) + len(failed) != len(want):
        print(f"STOP the log accounts for {len(got) + len(gone) + len(failed)} of {len(want)} files")
        return 3
    raw = {}
    try:
        if got:
            with tarfile.open(fileobj=io.BytesIO(tar.read_bytes()), mode="r:") as t:
                for m in t:
                    if not m.isreg() or m.name not in got or m.name in raw:
                        print(f"STOP unexpected tar member {m.name!r}")
                        return 3
                    raw[m.name] = t.extractfile(m).read()
    except (tarfile.TarError, EOFError) as e:
        print(f"NOTE the tar ends early or is damaged: {e}")
    rows = []
    for path, (kind, s, n, mt, at, _) in got.items():
        b = raw.get(path)
        if b is None or (hashlib.sha256(b).hexdigest(), str(len(b))) != (s, n) or want[path][1:] not in (("-", "-"), (s, n)):
            failed.append(path)
            continue
        p = out / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
        rows.append("\t".join((kind, s, n, mt, at, path)) + "\n")
    if rows:
        (out / "COPY.tsv").write_text("set\tsha256\tbytes\tmtime\tatime\tpath\n" + "".join(rows))
    for what, paths in (("MISSING on NERSC", gone), ("NOT COPIED", failed)):
        for p in paths:
            print(f"{what} {p}")
    for kind in ("sigma", "stability"):
        print(f"{kind}: {sum(r.startswith(kind) for r in rows)} of {sum(w[0] == kind for w in want.values())} home")
    return 0 if len(rows) == len(want) else 5


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
