#!/usr/bin/env python3
"""Runs stage_p139fix.py on stdin, as the launcher does, on made-up files in a temp dir (needs numpy). Prints one line per case."""
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

SRC = (Path(__file__).resolve().parent / "stage_p139fix.py").read_text()
META = {"b": 1, "a": [1.5, "x"], "code_sha256": {"f.py": "0" * 64}}


def case(edit=None, code=None):
    with tempfile.TemporaryDirectory() as d:
        s, rows = Path(d) / "src", []
        for rel, body in (("dumps/lat_PC.npz", os.urandom((1 << 24) + 5)), ("dumps/lat_PC_bkg.npz", os.urandom(1000)), ("unf/PC/5b_PC_b3001_j-.npz", None)):
            p = s / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            if body is None:
                b = io.BytesIO()
                np.savez(b, meta=np.asarray(json.dumps(META)), x=np.arange(3.0))
                body = b.getvalue()
            p.write_bytes(body)
            rows.append((rel, hashlib.sha256(body).hexdigest(), len(body)))
        D = Path(d) / "D"
        t = re.sub(r'^SRC = .*$', lambda m: f"SRC = {str(s) + '/'!r}", SRC, flags=re.M)
        t = re.sub(r'^D = .*$', lambda m: f"D = {str(D)!r}", t, flags=re.M)
        t = re.sub(r'^FILES = .*?\]$', lambda m: f"FILES = {rows!r}", t, flags=re.M | re.S)
        assert "/pscratch" not in t
        if code:
            assert t.count(code[0]) == 1
            t = t.replace(*code)
        if edit:
            edit(s, D)
        before = {p: (p.read_bytes(), p.lstat().st_mode) for p in s.rglob("*") if p.is_file()}
        r = subprocess.run([sys.executable, "-I", "-B", "-"], input=t, capture_output=True, text=True)
        same = all(p.read_bytes() == b and p.lstat().st_mode == m for p, (b, m) in before.items())
        files = {p.name: p for p in D.iterdir()} if D.is_dir() else {}
        good = len(files) == 3 and all((files[Path(a).name].stat().st_mode & 0o777, hashlib.sha256(files[Path(a).name].read_bytes()).hexdigest()) == (0o444, h) for a, h, _ in rows)
        meta = [ln[5:] for ln in r.stdout.splitlines() if ln.startswith("META\t")]
        n = [sum(ln.startswith(k + "\t") for ln in r.stdout.splitlines()) for k in ("SOURCE", "RECEIPT")]
        return r.returncode, r.stdout.strip().splitlines()[-1:], same, len(files), good, meta == [json.dumps(META, sort_keys=True)], n


def flip(rel):
    def f(s, D):
        p = s / rel
        b = bytearray(p.read_bytes())
        b[7] ^= 1
        p.write_bytes(b)
    return f


def link(s, D):
    p = s / "dumps/lat_PC_bkg.npz"
    p.rename(s / "real")
    p.symlink_to(s / "real")


CASES = {  # name: (edit, code edit, rc, last line starts with, files in D)
    "ok": (None, None, 0, "STAGE OK", 3),
    "first source changed": (flip("dumps/lat_PC.npz"), None, 2, "STOP source differs", 0),
    "last source changed": (flip("unf/PC/5b_PC_b3001_j-.npz"), None, 2, "STOP source differs", 0),
    "source one byte longer": (lambda s, D: (s / "dumps/lat_PC_bkg.npz").open("ab").write(b"x"), None, 2, "STOP source differs", 0),
    "source is a link": (link, None, 2, "STOP OSError", 0),
    "source missing": (lambda s, D: (s / "dumps/lat_PC.npz").unlink(), None, 2, "STOP FileNotFoundError", 0),
    "D exists": (lambda s, D: D.mkdir(), None, 2, "STOP ", 0),
    "D is a dangling link": (lambda s, D: D.symlink_to("nowhere"), None, 2, "STOP ", 0),
    "copy damaged after the write": (None, ("os.fchmod(fd, 0o444) ", 'os.pwrite(fd, b"zz", 0); os.fchmod(fd, 0o444) '), 2, "STOP the copy differs", 1),
    "copy left writable": (None, ("os.fchmod(fd, 0o444) ", "os.fchmod(fd, 0o644) "), 2, "STOP the copy differs", 1),
}
bad = 0
for name, (e, c, rc, last, nf) in CASES.items():
    g = case(e, c)
    ok = g[0] == rc and g[1] and g[1][0].startswith(last) and g[2] and g[3] == nf and (rc or (g[4] and g[5] and g[6] == [3, 3]))
    bad += not ok
    print(("PASS " if ok else "FAIL ") + name, "" if ok else g)
print(f"{len(CASES) - bad} of {len(CASES)} pass")
sys.exit(bool(bad))
