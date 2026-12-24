#!/usr/bin/env python3
"""Retrieve one ll5d_b set's tape references before any job is submitted. Login node only (hsi).

    python3 -I -B ll5d_refs.py --table T.json:SHA --set rerun|new|validation --dest PW/refs --work PW/refs-tar [--hsi /usr/bin/hsi]

The references a set needs, from the class table (``ensemble-ll5d-launch/1``):
* every rerun and validation member's ``code_reference`` (the wrapper's ``--code-reference``); set ``new`` reads none
  (FixFreeMode refuses --code-reference: its C-SAMECODE is RS5's stat-1 fix validation, in that PW), so its list is
  empty;
* for set ``rerun``, every member's own ``reference_tape`` (C-RERUN's saved products, ``REFS/<ref_dir>/``).
Each needed path must be the ``member`` of a ``reference_tape`` entry in the table, under ``ref_dir``; two entries
naming one member must name the same bytes.

Each distinct HPSS tar is fetched ONCE by the pilot's ``pilot_refs.fetch`` (``hsi -q "get <work>/<n>.tar : <tar>"``,
stdin /dev/null, the local name checked absent first) and opened ONCE with Python's tarfile (never htar). Each member
is streamed into ``<dest>/<its path inside the tar>``, created exclusively, hashed as it is written, and kept only if
its size and sha256 are the entry's (``pilot_refs.extract``'s rule, with the tar opened once instead of per member).
A member path must be relative, with no "." or ".." component; each directory under ``<dest>`` is made here, never a
symlink, and the file is opened O_EXCL|O_NOFOLLOW under ``<dest>``'s real path (#1916 read 1, MINOR 9). A refused
file is kept as ``<name>.REFUSED`` only by a hard link that cannot replace an existing file. The table's sha256 must be
the one this package's committed ``tables/SHA256SUMS`` names (MAJOR 8). Writes ``<dest>/../refs.json`` (the list, by
exclusive create). Exit 0 only if every reference is in place; nothing in ``<dest>`` is ever overwritten.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pilot-20261208"))
import pilot_refs  # noqa: E402

HEX64 = re.compile(r"[0-9a-f]{64}")
SAFE = re.compile(r"[A-Za-z0-9_.+-]+")
Refused = pilot_refs.Refused


def committed_table_sha(sums: Path = HERE / "tables" / "SHA256SUMS") -> str:
    rows = [l.split() for l in sums.read_text().splitlines() if l.strip()]
    want = [r[0] for r in rows if len(r) == 2 and r[1] == "ll5d-launch.json"]
    if len(want) != 1 or not HEX64.fullmatch(want[0]):
        raise Refused(f"{sums} names no single ll5d-launch.json")
    return want[0]


def load_table(spec: str) -> dict:
    path, sep, digest = spec.rpartition(":")
    if not sep or not HEX64.fullmatch(digest):
        raise Refused(f"{spec}: expected PATH:SHA256")
    if digest != committed_table_sha():
        raise Refused(f"{spec}: {digest} is not the committed tables/SHA256SUMS' ll5d-launch.json")
    raw = Path(path).read_bytes()                         # hashed and parsed from the same bytes
    if hashlib.sha256(raw).hexdigest() != digest:
        raise Refused(f"{path} is not {digest}")
    doc = json.loads(raw)
    if doc.get("schema") != "ensemble-ll5d-launch/1":
        raise Refused(f"{path}: schema {doc.get('schema')!r}")
    return doc


def needed(table: dict, which: str) -> dict[str, dict]:
    """member path -> its reference_tape entry, for every reference the set's members read."""
    if which not in ("rerun", "new", "validation"):
        raise Refused(f"set {which!r} is not a set of this deploy (rerun, new or validation)")
    by: dict[str, dict] = {}
    for m in table["members"]:
        ref = m.get("reference_tape")
        if not ref:
            continue
        name = ref["member"]
        if (name.startswith("/") or not all(SAFE.fullmatch(c) and c not in (".", "..") for c in name.split("/"))
                or not HEX64.fullmatch(str(ref.get("sha256")))):
            raise Refused(f"{m['name']}: unsafe member path or digest")
        if not isinstance(ref.get("bytes"), int) or isinstance(ref["bytes"], bool) or ref["bytes"] <= 0:
            raise Refused(f"{m['name']}: bytes must be a positive integer")
        if not name.startswith(table["ref_dir"].rstrip("/") + "/"):
            raise Refused(f"{m['name']}: {name} is not under the table's ref_dir")
        prev = by.get(name)
        if prev and (prev["sha256"], prev["bytes"], prev["hpss_tar"]) != (ref["sha256"], ref["bytes"], ref["hpss_tar"]):
            raise Refused(f"{name}: two entries name different bytes")
        by[name] = ref
    members = [m for m in table["members"] if m["set"] == which]
    if not members:
        raise Refused(f"set {which!r} has no members")
    paths = set() if which == "new" else {m["code_reference"] for m in members}
    if which in ("rerun", "validation"):        # each has its saved v1 product (C-RERUN or fixval-check)
        missing = [m["name"] for m in members if not m.get("reference_tape")]
        if missing:
            raise Refused(f"rerun members without a tape reference: {missing[:5]}")
        paths |= {m["reference_tape"]["member"] for m in members}
    absent = sorted(p for p in paths if p not in by)
    if absent:
        raise Refused(f"{len(absent)} needed references are no table entry's tape member: {absent[:3]}")
    return {p: by[p] for p in sorted(paths)}


def make_dirs(dest: Path, rel_parts: tuple[str, ...]) -> Path:
    """``dest``'s real path, then each directory of ``rel_parts`` under it, made or found as a real directory (never a
    symlink): the target's parent, under dest."""
    cur = dest.resolve(strict=True)
    for part in rel_parts:
        cur = cur / part
        try:
            os.mkdir(cur, 0o755)
        except FileExistsError:
            pass
        if cur.is_symlink() or not cur.is_dir():
            raise Refused(f"{cur} is not a real directory under {dest}")
    return cur


def extract_from(tf: tarfile.TarFile, members: dict, ref: dict, dest: Path) -> None:
    parts = tuple(ref["member"].split("/"))
    target = make_dirs(dest, parts[:-1]) / parts[-1]
    info = members.get(ref["member"])
    if info is None or not info.isfile() or info.size != ref["bytes"]:
        raise Refused(f"{ref['member']} is not a regular file of {ref['bytes']} bytes in {ref['hpss_tar']}")
    src = tf.extractfile(info)
    h = hashlib.sha256()
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    try:
        with os.fdopen(fd, "wb") as out:
            for block in iter(lambda: src.read(1 << 20), b""):
                h.update(block)
                out.write(block)
    except BaseException:
        target.unlink()
        raise
    if h.hexdigest() != ref["sha256"] or pilot_refs.sha256_file(target) != ref["sha256"]:
        try:
            os.link(target, target.with_name(target.name + ".REFUSED"))    # FileExistsError: never replaces a file
        finally:
            target.unlink()                                               # the wrong bytes never stay at the name
        raise Refused(f"{ref['member']} hashes to {h.hexdigest()}, not {ref['sha256']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--table", required=True, help="PATH:SHA256")
    ap.add_argument("--set", required=True, choices=("rerun", "new", "validation"))
    ap.add_argument("--dest", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--hsi", default="/usr/bin/hsi")
    a = ap.parse_args(argv)
    try:
        refs = needed(load_table(a.table), a.set)
        tars = sorted({r["hpss_tar"] for r in refs.values()})
        print(f"references={len(refs)} tars={len(tars)}", flush=True)
        a.dest.mkdir(parents=True)
        a.work.mkdir(parents=True)
        for n, tar in enumerate(tars):
            local = pilot_refs.fetch(tar, a.work, a.hsi, n)
            with tarfile.open(local, "r:") as tf:
                index = {i.name: i for i in tf.getmembers()}
                mine = [r for r in refs.values() if r["hpss_tar"] == tar]
                for ref in mine:
                    extract_from(tf, index, ref, a.dest)
            print(f"tar {tar} members={len(mine)} PASS", flush=True)
        listing = {p: {k: r[k] for k in ("hpss_tar", "sha256", "bytes")} for p, r in refs.items()}
        with open(a.dest.parent / "refs.json", "x") as fh:
            json.dump({"schema": "ensemble-ll5d-refs/1", "set": a.set, "n": len(refs), "refs": listing}, fh,
                      indent=1, sort_keys=True)
        print(f"refs PASS {len(refs)}", flush=True)
        return 0
    except (Refused, OSError, KeyError, ValueError, tarfile.TarError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
