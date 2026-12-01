#!/usr/bin/env python3
"""IBUCOV-F stage guard: the on-node wrapper around the remote helper's `stage`, run as
`/usr/bin/python3 -I -B - REMOTE stage NAMESPACE SRC DST SHA [SRC DST SHA ...]` with this file on stdin.

The helper that does the protected reads stays byte-exact 697e3099, the bytes cov2d's rev 4 (bac9e099) measured; this
wrapper only decides whether it may run:
  1. anything but `stage` with whole SRC DST SHA triples refuses;
  2. a SRC on CFS (as given or as resolved: os.path.realpath, which only lstats, never an open) refuses unless this
     host's short name is in CFS_READ_HOSTS (dtn01: login x CFS moved a protected atime on 2026-12-01; the director
     lifted dtn01 x CFS on bac9e099);
  3. REMOTE (the deploy's copy of ibucov_f_remote.py, our own file) is read through O_NOFOLLOW and refuses unless its
     sha256 is REMOTE_SHA;
  4. RUN is then given exactly those bytes on stdin with the unchanged arguments, and its exit status is returned.
No SRC is opened here. Exit 9 on a refusal (the reason on stderr), before anything runs.
"""
import hashlib
import os
import subprocess
import sys

CFS = ("/global/cfs",)
CFS_READ_HOSTS = ("dtn01",)
REMOTE_SHA = "697e309906203912e49533217cbae4503cba052b8d47af96b47a739eec784892"
RUN = ["/usr/bin/python3", "-I", "-B", "-"]


def refuse(msg: str) -> int:
    print(f"REFUSED: {msg}", file=sys.stderr)
    return 9


def on_cfs(p: str) -> bool:
    """P, as given or as resolved, is a CFS root or lies under one."""
    return any(q == c or q.startswith(c + "/") for q in (p, os.path.realpath(p)) for c in CFS)


def host() -> str:
    return os.uname().nodename.split(".")[0]


def main(argv) -> int:
    if len(argv) < 7 or argv[2] != "stage" or (len(argv) - 4) % 3:
        return refuse("usage: REMOTE stage NAMESPACE SRC DST SHA [SRC DST SHA ...]")
    remote, args = argv[1], argv[2:]
    for src in args[2::3]:
        if on_cfs(src) and host() not in CFS_READ_HOSTS:
            return refuse(f"{src} is on CFS and {host()} is not in CFS_READ_HOSTS; nothing was opened")
    try:
        fd = os.open(remote, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            chunks = []
            while True:
                b = os.read(fd, 1 << 20)
                if not b:
                    break
                chunks.append(b)
        finally:
            os.close(fd)
    except OSError as e:
        return refuse(f"{remote}: {type(e).__name__}: {e}")
    blob = b"".join(chunks)
    if hashlib.sha256(blob).hexdigest() != REMOTE_SHA:
        return refuse(f"{remote} sha256 {hashlib.sha256(blob).hexdigest()} is not {REMOTE_SHA}")
    rc = subprocess.run(RUN + args, input=blob).returncode
    return rc if rc >= 0 else 9


if __name__ == "__main__":
    sys.exit(main(sys.argv))
