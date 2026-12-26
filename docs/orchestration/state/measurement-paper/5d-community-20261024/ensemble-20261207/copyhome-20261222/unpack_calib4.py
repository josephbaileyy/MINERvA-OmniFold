#!/usr/bin/env python3
"""Unpack the four calibration files that connect_calib4.sh brought home (copyhome-20261222; stdlib only).

    python3 -I -B unpack_calib4.py <OUT> <new directory>

<OUT>/s.out must be a tar with exactly the four files, each a regular file with its recorded size and with the sha256 that the log <OUT>/s.err names, and
<OUT>/s-rc.txt must say 0. Only then the new directory is made, closed to others, with the four files, read-only. No content is shown.
The files belong to MINERvA: they stay out of git and out of every public folder. Exit 0 with a PASS line, or 2 with STOP."""
import hashlib
import io
import re
import sys
import tarfile
from pathlib import Path

WANT = {"PolyLineWeightCalorimeterConstantsBySubdet_DATA.txt": 627, "PolyLineWeightCalorimeterConstantsBySubdet_MC.txt": 631,
        "EMTunings.txt": 510, "CCNueCalorimetryTunning.txt": 406}


def files(out):
    """{name: bytes}, or ValueError."""
    if (out / "s-rc.txt").read_text() != "0\n":
        raise ValueError("s-rc.txt doesn't say 0")
    if (out / "s.out").stat().st_size > 100_000:
        raise ValueError("s.out is larger than 100 kB")
    log = re.findall(r"^OK ([0-9a-f]{64}) (\d+) (\S+)$", (out / "s.err").read_text(), re.M)
    sums = {name: (int(n), s) for s, n, name in log}
    if len(log) != 4 or {k: v[0] for k, v in sums.items()} != WANT:
        raise ValueError("s.err doesn't name the four files once each at their recorded sizes")
    got = {}
    with tarfile.open(fileobj=io.BytesIO((out / "s.out").read_bytes()), mode="r:") as tar:
        for m in tar:
            if m.name not in WANT or m.name in got or not m.isreg():
                raise ValueError(f"s.out holds {m.name!r}, which isn't one of the four, is there twice or is no regular file")
            got[m.name] = tar.extractfile(m).read()
    if {k: (len(b), hashlib.sha256(b).hexdigest()) for k, b in got.items()} != sums:
        raise ValueError("s.out and s.err disagree, or a file is missing")
    return got


def main(argv):
    if len(argv) != 2:
        print("STOP usage: unpack_calib4.py <OUT> <new directory>")
        return 2
    out, new = map(Path, argv)
    try:
        got = files(out)
        new.mkdir(mode=0o700)
        for name, body in got.items():
            with open(new / name, "xb") as f:
                f.write(body)
            (new / name).chmod(0o400)
    except (OSError, ValueError, tarfile.TarError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 2
    print(f"PASS {new}: {len(got)} files, {sum(map(len, got.values()))} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
