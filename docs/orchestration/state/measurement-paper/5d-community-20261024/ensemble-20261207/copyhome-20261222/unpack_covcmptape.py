#!/usr/bin/env python3
"""Check the two streamed LL5D archives, then unpack the 1,054 listed members into a new directory (copyhome-20261222; stdlib only).

    python3 -I -B unpack_covcmptape.py <s.out> <new directory>

<s.out> must be exactly toys.tar and then null_roles.tar, each at the size and md5 of LL5D's committed records. Each row of
COVCMP-ORIGINALS.tsv (its sha256 is pinned) must be one plain file of its archive, with that sha256. Everything is checked before anything
is written. The archives also hold other files: their names are read, because the tar format needs that, but their contents are not.
Exit 0 with a PASS line, or 2 with STOP."""
import hashlib
import io
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIST = HERE.parents[3] / "v2-20261130/v2-covcmp-20261222/projection/COVCMP-ORIGINALS.tsv"
LIST_SHA = "c76ca94811081a2d35a6581fe6ca08424317c6e75db11719d910948541b6fcb5"
ARCHIVES = (("toys.tar", 423021056, "6b48a30c79c54a5cd7b170a3c620ad72", 600), ("null_roles.tar", 76614656, "f324134cc78e5636c66e0b5f2eb0279b", 454))
BELOW = "pscratch/sd/j/josephrb/ll5d-unfolds-r2/"


class Part(io.RawIOBase):
    """Bytes [start, start + size) of an open file."""

    def __init__(self, fh, start, size):
        self.fh, self.start, self.size, self.at = fh, start, size, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, to, whence=0):
        self.at = max(0, to + (0, self.at, self.size)[whence])
        return self.at

    def readinto(self, b):
        self.fh.seek(self.start + self.at)
        got = self.fh.read(min(len(b), max(0, self.size - self.at)))
        b[:len(got)] = got
        self.at += len(got)
        return len(got)


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    src, out = Path(argv[0]), Path(argv[1])
    try:
        raw = LIST.read_bytes()
        if hashlib.sha256(raw).hexdigest() != LIST_SHA:
            raise ValueError("COVCMP-ORIGINALS.tsv is not at its pin")
        rows = [ln.split("\t") for ln in raw.decode().splitlines()[1:]]
        total = sum(a[1] for a in ARCHIVES)
        if src.stat().st_size != total:
            raise ValueError(f"{src.name} has {src.stat().st_size} bytes, not {total}")
        good, start = {}, 0
        with open(src, "rb") as fh:
            for name, size, md5, count in ARCHIVES:
                want = {BELOW + r[2]: r[0] for r in rows if r[1] == name}
                if len(want) != count:
                    raise ValueError(f"the list has {len(want)} files of {name}, not {count}")
                h, part = hashlib.md5(), Part(fh, start, size)
                while b := part.read(1 << 22):
                    h.update(b)
                if h.hexdigest() != md5:
                    raise ValueError(f"{name}: md5 {h.hexdigest()}, not the recorded {md5}")
                with tarfile.open(fileobj=Part(fh, start, size), mode="r:") as t:
                    for m in t:
                        if m.name not in want:
                            continue
                        if not m.isreg() or m.name in good:
                            raise ValueError(f"{m.name}: not a plain file, or twice")
                        body = t.extractfile(m).read()
                        if hashlib.sha256(body).hexdigest() != want[m.name]:
                            raise ValueError(f"{m.name}: differs from its pin")
                        good[m.name] = body
                if not set(want) <= set(good):
                    raise ValueError(f"{name}: {len(set(want) - set(good))} listed files are not in it")
                start += size
        out.mkdir()
        for name, body in good.items():
            with open(out / Path(name).name, "xb") as fh:
                fh.write(body)
    except (ValueError, OSError, tarfile.TarError) as e:
        print(f"STOP {e}")
        return 2
    print(f"PASS covcmptape: {len(good)} files, {sum(map(len, good.values()))} bytes, in {out}; both archives at their recorded size and md5")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
