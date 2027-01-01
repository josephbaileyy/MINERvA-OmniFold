#!/usr/bin/env python3
"""Unpack the tar that home_remote.sh sent, only if it holds exactly the files its log calls OK, each at the sha256 of files.tsv (w-closures-20261231).

    python3 -I -B unpack.py <OUT>/s.out <OUT>/s.err <new folder>

Prints counts, checksums and the names of files that did not come, nothing of what is in them. Exit 0: all 72 are in the new folder; 4: those that
came are, and the others are named; 2: nothing usable, and the new folder does not exist.
"""
import hashlib
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    src, log, out = map(Path, argv)
    part = out.with_name(out.name + ".part")
    try:
        want = {p: (s, int(b)) for s, b, _, p in (r.split("\t") for r in (HERE / "files.tsv").read_text().splitlines())}
        sent = {ln.split(" ", 4)[4] for ln in log.read_text().splitlines() if ln.startswith("OK ")}
        got = {}
        with tarfile.open(src, "r:") as t:
            for m in t:
                if not m.isreg() or m.name in got or m.name not in want:
                    raise ValueError(f"{m.name}: not a plain file, twice, or not in the list")
                got[m.name] = t.extractfile(m).read()
        if not got or set(got) != sent:
            raise ValueError(f"{len(got)} files, but the log says that {len(sent)} were sent, or other ones")
        for n, b in got.items():
            if (hashlib.sha256(b).hexdigest(), len(b)) != want[n]:
                raise ValueError(f"{n}: not the recorded file")
        if out.exists() or out.is_symlink():
            raise ValueError(f"{out} is there already")
        part.mkdir(mode=0o700)
        for n, b in got.items():
            with open(part / Path(n).name, "xb") as f:
                f.write(b)
        part.rename(out)
    except (ValueError, IndexError, OSError, tarfile.TarError) as e:
        print(f"STOP {e}")
        return 2
    for n in want:
        if n not in got:
            print(f"NOT HOME {n}")
    print(f"{'PASS' if len(got) == len(want) else 'PART'} {len(got)} of {len(want)} files, {sum(map(len, got.values()))} bytes, in {out}; "
          f"tar sha256 {hashlib.sha256(src.read_bytes()).hexdigest()}")
    return 0 if len(got) == len(want) else 4


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
