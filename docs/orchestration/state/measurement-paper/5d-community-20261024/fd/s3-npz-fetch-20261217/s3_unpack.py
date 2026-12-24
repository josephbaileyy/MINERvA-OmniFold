#!/usr/bin/env python3
"""Unpack connect_s3_fetch.sh's OUT/fetch.jsonl into the two npz files, checked again on this side.

    python3 -I -B s3_unpack.py --jsonl <OUT>/fetch.jsonl --out <new directory>

The pins are this file's own PINS (its environment-bound block). They must equal, row for row, s3_fetch.py's FILES AND
the committed f1b3-SHA256SUMS lines `<sha256>  gen5d/<name>`, both read from git at HEAD (`git show HEAD:<path>`, with no
inherited GIT_* variable and no replace objects), never from the working tree: an uncommitted edit of either cannot
change what is accepted. FILES is read as a literal from the AST; nothing from HEAD is executed. Exactly the two names
of NAMES. The threat model is README.md's (not a hostile process running as the same user).
Refused (exit 1; nothing left behind: --out and every name in it are removed) unless ALL hold:
- the jsonl (read once; everything below uses that one read) ends in exactly
  `CFS-S3FETCH DONE files=2 bytes=<sum of the pinned sizes>`, and every other line is one JSON object;
- only `file` objects carry `b64`, as a string; there are exactly two `file` lines, one per pinned name, each after a
  `verified` line for that name with the pinned size and sha256, and each with the pinned size and sha256 itself;
- each `b64` decodes (strict) to exactly the pinned size and the pinned sha256.
--out must not exist; it is made 0700 while it is written and set 0755 at the end. Each npz is written to
`<name>.partial` (O_EXCL | O_NOFOLLOW) and, with that descriptor still open, given its name by os.link; the new name must
be that descriptor's inode (a name swapped in between is refused). Then FETCHED-SHA256SUMS and fetch-meta.jsonl (the
validated lines with each `b64` replaced by `b64_chars`, its length) are written O_EXCL. Last, each npz is reopened
O_NOFOLLOW, must still be the inode written, and must hash to its pin.
Exit 0 = both written and read back; 1 = refused; 2 = usage."""
from __future__ import annotations

import argparse
import ast
import base64
import binascii
import hashlib
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
SUMS = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS"
B0, B1 = "# --- environment-bound constants (the test rewrites only this block)\n", "# --- end of the block\n"

# --- environment-bound constants (the test rewrites only this block)
HOOK = None
PINS = [
    ('genie_v3_ar23_xsec5d.npz', 1619792, '8105f5b28073e5b34880d31b0908397a4afd53aa8d8b66821f3419f9096d56fe'),
    ('genie_v3_g18_xsec5d.npz', 1620024, '218832c68faedba958efaa4c50de5754f9d37d5b15e0d028839dc0ad82577a8a'),
]
# --- end of the block
NAMES = ("genie_v3_ar23_xsec5d.npz", "genie_v3_g18_xsec5d.npz")


class Refused(Exception):
    pass


def head_text(path: str) -> str:
    """HEAD:<path> of this checkout: no inherited GIT_* variable (GIT_DIR, GIT_WORK_TREE, ...) and no replace objects"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    r = subprocess.run(["git", "--no-replace-objects", "-C", str(REPO), "show", f"HEAD:{path}"], capture_output=True,
                       env=env)
    if r.returncode != 0:
        raise Refused(f"cannot read HEAD:{path} (git rc {r.returncode})")
    return r.stdout.decode("utf-8")


def pins() -> list[tuple[str, int, str]]:
    rows = [(n, s, p) for n, s, p in PINS]
    if len(rows) != 2 or tuple(sorted(n for n, _, _ in rows)) != NAMES:
        raise Refused(f"PINS must name exactly {NAMES}")
    t = head_text(HERE.relative_to(REPO).as_posix() + "/s3_fetch.py")
    files = None                    # FILES as a literal from the block's AST: nothing from HEAD is executed
    for node in ast.parse(t[t.index(B0):t.index(B1)]).body:
        if isinstance(node, ast.Assign) and [getattr(x, "id", None) for x in node.targets] == ["FILES"]:
            files = ast.literal_eval(node.value)
    if files is None or [tuple(r) for r in files] != rows:
        raise Refused("PINS are not s3_fetch.py's FILES at HEAD")
    committed = {}
    for line in head_text(SUMS).splitlines():
        parts = line.split()
        if len(parts) == 2:
            committed[parts[1]] = parts[0]
    for n, _, p in rows:
        if committed.get(f"gen5d/{n}") != p:
            raise Refused(f"{n}: the pin {p} is not the committed f1b3-SHA256SUMS line at HEAD")
    return rows


def parse(lines: list[str], rows) -> tuple[dict[str, bytes], list[dict]]:
    total = sum(s for _, s, _ in rows)
    if not lines or lines[-1] != f"CFS-S3FETCH DONE files={len(rows)} bytes={total}":
        raise Refused(f"the last line is not the DONE verdict: {lines[-1][:200] if lines else '(empty)'}")
    objs = []
    for i, line in enumerate(lines[:-1]):
        try:
            o = json.loads(line)
        except ValueError:
            raise Refused(f"line {i + 1} is not JSON")
        if not isinstance(o, dict):
            raise Refused(f"line {i + 1} is not one JSON object")
        if "b64" in o and (o.get("step") != "file" or not isinstance(o["b64"], str)):
            raise Refused(f"line {i + 1} carries b64 but is not a file line with a string payload")
        objs.append(o)
    pin = {n: (s, p) for n, s, p in rows}
    verified, data = {}, {}
    for o in objs:
        if o.get("step") == "verified":
            if o.get("name") not in pin or o["name"] in verified:
                raise Refused(f"an unexpected or repeated verified line: {o.get('name')!r}")
            verified[o["name"]] = (o.get("size"), o.get("sha256"))
        elif o.get("step") == "file":
            n = o.get("name")
            if n not in pin or n in data:
                raise Refused(f"an unexpected or repeated file line: {n!r}")
            if verified.get(n) != pin[n]:
                raise Refused(f"{n}: its file line comes without a verified line for the pin")
            if (o.get("size"), o.get("sha256")) != pin[n]:
                raise Refused(f"{n}: the file line's size and sha256 are not the pin")
            try:
                raw = base64.b64decode(o.get("b64", ""), validate=True)
            except (binascii.Error, TypeError, ValueError):
                raise Refused(f"{n}: the b64 field does not decode")
            if len(raw) != pin[n][0] or hashlib.sha256(raw).hexdigest() != pin[n][1]:
                raise Refused(f"{n}: the decoded bytes are not the pinned size and sha256")
            data[n] = raw
    if sorted(data) != sorted(pin):
        raise Refused(f"file lines for {sorted(data)}, not exactly {sorted(pin)}")
    return data, objs


def write_new(path: Path, text: str, made: list) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    made.append(path)
    try:
        v = memoryview(text.encode("ascii"))
        while v:
            v = v[os.write(fd, v):]
        os.fsync(fd)
    finally:
        os.close(fd)


def write(out: Path, rows, data: dict[str, bytes], objs: list[dict], made: list) -> None:
    if out.exists() or out.is_symlink():
        raise Refused(f"{out} exists")
    out.mkdir(0o700)
    made.append(out)
    ino = {}
    for n, _, _ in rows:
        part, final = out / f"{n}.partial", out / n
        fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        made.append(part)
        try:
            v = memoryview(data[n])
            while v:
                v = v[os.write(fd, v):]
            os.fsync(fd)
            mine = os.fstat(fd)
            if HOOK:
                HOOK("before-link", part)
            os.link(part, final, follow_symlinks=False)
            made.append(final)
            got = os.lstat(final)
            if not stat.S_ISREG(got.st_mode) or (got.st_ino, got.st_dev) != (mine.st_ino, mine.st_dev):
                raise Refused(f"{final} is not the file this run wrote (its partial name was replaced)")
            ino[n] = (mine.st_ino, mine.st_dev)
        finally:
            os.close(fd)
        os.unlink(part)
        made.remove(part)
    write_new(out / "FETCHED-SHA256SUMS", "".join(f"{p}  {n}\n" for n, _, p in rows), made)
    meta = []
    for o in objs:
        o = dict(o)
        if "b64" in o:
            o["b64_chars"] = len(o.pop("b64"))
        meta.append(json.dumps(o, sort_keys=True) + "\n")
    write_new(out / "fetch-meta.jsonl", "".join(meta), made)
    if HOOK:
        HOOK("before-readback", out)
    for n, s, p in rows:
        fd = os.open(out / n, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            st = os.fstat(fd)
            b = b""
            while True:
                c = os.read(fd, 1 << 20)
                if not c:
                    break
                b += c
        finally:
            os.close(fd)
        if (st.st_ino, st.st_dev) != ino[n] or len(b) != s or hashlib.sha256(b).hexdigest() != p:
            raise Refused(f"{out / n} does not read back as the pin from the file this run wrote")
    os.chmod(out, 0o755)


def clean(made: list) -> None:
    """remove what this run made, newest first"""
    for p in reversed(made):
        try:
            if p.is_dir() and not p.is_symlink():
                for q in p.iterdir():          # a name planted by another process inside our fresh --out
                    q.unlink()
                p.rmdir()
            else:
                p.unlink()
        except OSError:
            pass


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--jsonl", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    made: list = []
    try:
        rows = pins()
        lines = a.jsonl.read_bytes().decode("ascii").splitlines()
        if HOOK:
            HOOK("after-read", a.jsonl)
        data, objs = parse(lines, rows)
        write(a.out, rows, data, objs, made)
    except (Refused, OSError, UnicodeDecodeError, ValueError, SyntaxError) as e:
        clean(made)
        left = f"; and {a.out} could not be removed (a human looks)" if a.out in made and os.path.lexists(a.out) else ""
        print(f"S3-UNPACK REFUSED: {e}{left}", file=sys.stderr)
        return 1
    print(f"S3-UNPACK OK files={len(rows)} out={a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
