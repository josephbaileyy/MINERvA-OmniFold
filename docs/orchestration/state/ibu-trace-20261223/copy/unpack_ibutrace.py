#!/usr/bin/env python3
"""Unpacks ibuhome's s.out at home:   python3 -I -B unpack_ibutrace.py <OUT>/s.out <new directory>
The tar must hold exactly the two pinned files, in order, with their pinned sha256. Otherwise it writes nothing (exit 2)."""
import hashlib
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(tar, new):
    pins = [r[1:] for r in (ln.split("\t") for ln in (HERE / "files.tsv").read_text().splitlines()) if r[0] == "ibuhome"]
    new, got = Path(new), []
    try:
        with tarfile.open(tar, "r:") as tf:
            for m in tf:
                got.append((m.name, tf.extractfile(m).read() if m.isreg() else b""))
    except (OSError, tarfile.TarError) as e:
        print(f"REFUSED: {e}")
        return 2
    if [n for n, _ in got] != [p[2] for p in pins] or len(pins) != 2:
        print(f"REFUSED: the tar holds {[n for n, _ in got]}")
        return 2
    for (name, body), (want, size, _) in zip(got, pins):
        if hashlib.sha256(body).hexdigest() != want or size not in ("-", str(len(body))):
            print(f"REFUSED: {name} differs from its pin")
            return 2
    try:
        new.mkdir()
    except OSError as e:
        print(f"REFUSED: {e}")
        return 2
    for name, body in got:
        p = new / Path(name).name
        with open(p, "xb") as f:
            f.write(body)
        p.chmod(0o440)
        print(f"OK {hashlib.sha256(p.read_bytes()).hexdigest()} {len(body)} {p}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: unpack_ibutrace.py <s.out> <new directory>")
    sys.exit(main(*sys.argv[1:]))
