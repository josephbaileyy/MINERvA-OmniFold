"""Tests of what trial_all.py does with closed folders, on made-up folders and a made-up repository.   python3 try_look_ahead.py <nd-unfolding>"""
import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import trial_all as T

d = Path(tempfile.mkdtemp()).resolve()
box, pub = d / "made-closed", d / "public"
for x in (box / "runs", box / "repo/a", pub / "a", d / "free"):
    x.mkdir(parents=True)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def put(p, b):
    p.write_bytes(b)
    return sha(b)


def says(f, *a):
    try:
        f(*a)
    except T.V.Stop as e:
        return str(e)
    return "NOT REFUSED"


same, other = put(pub / "a/list.txt", b"public\n"), put(pub / "a/two.txt", b"new\n")
put(box / "repo/a/list.txt", b"the closed copy must never be read\n")
old = put(box / "repo/a/two.txt", b"old\n")
for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
    subprocess.run(["git", "-C", str(pub), "-c", "core.hooksPath=/dev/null", *a], check=True)
T.CHECKOUT, T.CLONE = box / "repo", str(pub)
T.PUBLIC = subprocess.run(["git", "-C", str(pub), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
yes, no, free = put(box / "runs/yes.npz", b"1"), put(box / "runs/no.npz", b"2"), put(d / "free/f.npz", b"3")


def lists(one, two):
    T.FIVE = {yes: str(box / "runs/yes.npz")}
    for n, x in (("a", one), ("b", two)):
        T.FIVE[put(box / f"runs/{n}-inputs.json.txt", json.dumps(x).encode())] = str(box / f"runs/{n}-inputs.json.txt")


lists({"record": {"path": "../repo/a/list.txt", "sha256": same}, "schema": "x/1"}, {"npz": {"path": "yes.npz", "sha256": yes}, "root": "../../free"})
F = T.Files()
T.look_ahead(F)                                                                       # nothing else is closed: no stop
assert F.raw(box / "runs/../repo/a/list.txt", same) == b"public\n"                    # the public bytes, not the closed copy
assert F.raw(box / "runs/yes.npz", yes) == b"1" and F.raw(d / "free/f.npz", free) == b"3"
assert "no a/two.txt at the sum" in says(F.raw, box / "repo/a/two.txt", old)          # the public file differs: a stop, though the closed copy fits
assert "no a/three.txt" in says(F.raw, box / "repo/a/three.txt", same)
assert "not allowed" in says(F.raw, box / "runs/no.npz", no)
(d / "free/link").symlink_to(box / "runs/no.npz")
assert "not allowed" in says(F.raw, d / "free/link", no)                              # also behind a link

lists({"x": [{"path": "no.npz", "sha256": no}], "y": {"root": "more"}}, {"parts": {"product": str(box / "p.npz"), "sha256": "ab"}, "z": {"path": "../../free/f.npz", "sha256": free}})
F, out = T.Files(), io.StringIO()
with contextlib.redirect_stdout(out):
    why = says(T.look_ahead, F)
assert why.startswith("3 closed files or folders"), why
assert [x.split()[-2] if "no sum" not in x else "folder" for x in out.getvalue().splitlines()] == [str(box / "p.npz"), "folder", str(box / "runs/no.npz")], out.getvalue()
assert len(F.seen) == 2                                                               # it opened the two lists and nothing else
subprocess.run(["rm", "-r", str(d)])
print("OK")
