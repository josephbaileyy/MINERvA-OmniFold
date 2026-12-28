#!/usr/bin/env python3
"""Pack the files that place_remote.sh puts into the upload's folder: python3 -B mk_tar.py FOLDER TARS

FOLDER holds any of start.sh, upload.py, records.json, records-test.json, and small/ with the small files of the Zenodo records. The tar gets them and
FILES.sha256, and nothing else. The same files always give the same tar. Its sha256 is its name in the folder TARS, where the
launcher looks for it, and goes into the signed line."""
import hashlib
import io
import re
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def names():
    text = (HERE / "place_remote.sh").read_text()
    return re.search(r'\nPROGRAM="([^"]+)"', text)[1].split() + ["small/" + n for n in re.search(r'\nSMALL="([^"]+)"', text)[1].split()]


def make(folder):
    there = sorted(str(p.relative_to(folder)) for p in Path(folder).rglob("*") if not p.is_dir() or p.is_symlink())
    odd = [n for n in there if n not in names() or (Path(folder) / n).is_symlink()]
    if odd or not there:
        raise SystemExit(f"STOP not a file of the upload: {', '.join(odd)}" if odd else "STOP no files")
    files = {n: (Path(folder) / n).read_bytes() for n in there}
    files["FILES.sha256"] = "".join(f"{hashlib.sha256(b).hexdigest()}  {n}\n" for n, b in files.items()).encode()
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as t:
        for n, b in sorted(files.items()):
            i = tarfile.TarInfo(n)
            i.size, i.mode = len(b), 0o600
            t.addfile(i, io.BytesIO(b))
    return out.getvalue(), files


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    tar, files = make(sys.argv[1])
    print(files["FILES.sha256"].decode(), end="")
    out = Path(sys.argv[2]) / f"{hashlib.sha256(tar).hexdigest()}.tar"
    out.write_bytes(tar)
    print(out, len(tar), "bytes")
