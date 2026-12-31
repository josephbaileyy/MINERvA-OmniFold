#!/usr/bin/env python3
"""A private stand-in for the library's parameter folder, so that the job never opens the protected flux file in the ordinary way (c6a-20261226).

  private_params.py make  ORIGINAL TO SHA256 RECORD     before the event program: write the original's times into RECORD, then make TO
  private_params.py check ORIGINAL TO SHA256 RECORD     at the end, also after a failure: the original's times are those in RECORD, and TO's copy is unchanged

That file's access time mustn't move. ``make`` links everything else and copies only this file, with O_NOATIME and without a fallback.
``private_parameters`` is the function of nd-unfolding/moved_pass/run_moved.py (363c3410). It never deletes anything. Exit 0 or 2."""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

FLUX = "data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt"


def stop(why):
    print(f"STOP {why}", flush=True)
    raise SystemExit(2)


def times(path):
    s = os.stat(path)
    return {"atime_ns": s.st_atime_ns, "mtime_ns": s.st_mtime_ns, "size": s.st_size}


def private_parameters(original, to, want):
    """``to`` stands in for ``original``: folders on the way to the flux file are real, everything beside them is a link."""
    way = Path(FLUX).parts
    for depth in range(len(way)):
        here = Path(*way[:depth])
        (to / here).mkdir()
        with os.scandir(original / here) as it:
            for e in it:
                if e.name != way[depth]:
                    (to / here / e.name).symlink_to(original / here / e.name)
    fd = os.open(original / FLUX, os.O_RDONLY | os.O_NOATIME)      # without a fallback: if this is refused, the run ends
    with open(fd, "rb") as fh:
        raw = fh.read()
    if hashlib.sha256(raw).hexdigest() != want:
        stop("the flux file isn't the pinned one")
    with open(to / FLUX, "xb") as fh:
        fh.write(raw)


def main(argv):
    if len(argv) != 5 or argv[0] not in ("make", "check"):
        stop("usage: private_params.py make|check ORIGINAL TO SHA256 RECORD")
    original, to, want, record = Path(argv[1]), Path(argv[2]), argv[3], Path(argv[4])
    now = times(original / FLUX)
    print(f"protected flux file {'before' if argv[0] == 'make' else 'after'}: {now} {time.strftime('%FT%TZ', time.gmtime())}", flush=True)
    if argv[0] == "make":
        with open(record, "x") as fh:
            json.dump(now, fh)
        private_parameters(original, to, want)
        now = times(original / FLUX)
    if now != json.loads(record.read_text()):
        stop("the protected flux file's times moved: tell cov2d")
    if not (to / FLUX).is_file():
        stop("there is no private copy")
    if hashlib.sha256((to / FLUX).read_bytes()).hexdigest() != want:
        stop("the private copy changed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
