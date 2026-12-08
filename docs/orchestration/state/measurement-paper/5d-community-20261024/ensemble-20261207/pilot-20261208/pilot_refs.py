"""Retrieve the pilot's tape references (members 5-7) before any job is submitted. Login node only (hsi).

    python3 -I -B pilot_refs.py --tables T.json:SHA [...] --dest PW/refs --work PW/refs-tar [--hsi /usr/bin/hsi]

For every attempt with a "reference_tape" entry {"hpss_tar", "member", "sha256", "bytes"}: each distinct tar is
fetched ONCE with `hsi -q "get <work>/<n>.tar : <hpss_tar>"` (stdin /dev/null; the local name is checked absent
first), then opened with Python's tarfile (never htar). The member is streamed into <dest>/<its path inside the tar>
(limitation-resolver's rows name $REF/<member path>), created exclusively, hashed as it is written, and kept only if
its size and sha256 are the entry's; else this step refuses and the login stops before sbatch. A member path must be
relative, with no "." or ".." component. Two entries naming one member must name the same bytes. Prints one line per
reference. Exit 0 only if every reference is in place; nothing in <dest> is ever overwritten.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path

HEX64 = re.compile(r"[0-9a-f]{64}")


class Refused(Exception):
    pass


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def entries(specs):
    out = {}
    for spec in specs:
        path, _, digest = spec.rpartition(":")
        raw = Path(path).read_bytes()                     # hashed and parsed from the same bytes
        if not HEX64.fullmatch(digest) or hashlib.sha256(raw).hexdigest() != digest:
            raise Refused(f"{path} is not {digest}")
        for att in json.loads(raw)["attempts"]:
            ref = att.get("reference_tape")
            if not ref or att.get("deferred"):
                continue
            name = ref["member"]
            parts = name.split("/")
            if (name.startswith("/") or not all(re.fullmatch(r"[A-Za-z0-9_.+-]+", c) and c not in (".", "..") for c in parts)
                    or not HEX64.fullmatch(ref["sha256"])):
                raise Refused(f"{att['attempt']}: unsafe member path or digest")
            if not isinstance(ref["bytes"], int) or ref["bytes"] <= 0:
                raise Refused(f"{att['attempt']}: bytes must be a positive integer")
            prev = out.get(name)
            if prev and (prev["sha256"], prev["bytes"]) != (ref["sha256"], ref["bytes"]):
                raise Refused(f"{name}: two entries name different bytes")
            out[name] = ref
    return out


def fetch(tar, work, hsi, n):
    local = work / f"{n}.tar"
    if local.exists():
        raise Refused(f"{local} exists")
    r = subprocess.run([hsi, "-q", f"get {local} : {tar}"], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    print(f"hsi-get {tar} rc={r.returncode}", flush=True)
    if r.returncode != 0 or not local.is_file():
        raise Refused(f"hsi get {tar} rc {r.returncode}: {r.stderr.strip()[-300:]}")
    return local


def extract(local, ref, dest):
    target = dest / ref["member"]
    target.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(local, "r:") as tf:
        info = tf.getmember(ref["member"])
        if not info.isfile() or info.size != ref["bytes"]:
            raise Refused(f"{ref['member']} is not a regular file of {ref['bytes']} bytes in {ref['hpss_tar']}")
        src = tf.extractfile(info)
        h = hashlib.sha256()
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        try:
            with os.fdopen(fd, "wb") as out:
                for block in iter(lambda: src.read(1 << 20), b""):
                    h.update(block)
                    out.write(block)
        except BaseException:
            target.unlink()
            raise
    if h.hexdigest() != ref["sha256"] or sha256_file(target) != ref["sha256"]:
        target.rename(target.with_name(target.name + ".REFUSED"))
        raise Refused(f"{ref['member']} hashes to {h.hexdigest()}, not {ref['sha256']}")
    print(f"ref {ref['member']} sha256={ref['sha256']} bytes={ref['bytes']}", flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--tables", action="append", required=True)
    ap.add_argument("--dest", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--hsi", default="/usr/bin/hsi")
    a = ap.parse_args(argv)
    try:
        refs = entries(a.tables)
        print(f"references={len(refs)}", flush=True)
        if not refs:
            return 0
        a.dest.mkdir(parents=True)
        a.work.mkdir(parents=True)
        tars = {}
        for ref in refs.values():
            if ref["hpss_tar"] not in tars:
                tars[ref["hpss_tar"]] = fetch(ref["hpss_tar"], a.work, a.hsi, len(tars))
            extract(tars[ref["hpss_tar"]], ref, a.dest)
        return 0
    except (Refused, OSError, KeyError, tarfile.TarError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
