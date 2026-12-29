#!/usr/bin/env python3
"""Every packed file against its sum: check_sums.py <the packed files' folder> <SHA256SUMS> <files at a time> <seconds for one file>

It reads in pieces of 4 MiB. On 28 December 2026 sha256sum, which reads 32 KiB at a time, hadn't finished the 204 GB in 53 minutes on a compute node.
Each file gets one line when it ends, with its size and time. A file that takes longer than its limit is named and left, and the others go on.
The last line starts with SAME, exit code 0, only if every file was read and is at its sum; otherwise with STOP, exit code 2."""
import hashlib
import os
import queue
import re
import sys
import threading
import time

PIECE = 4 << 20


def read(path, name, ended):
    try:
        h, n = hashlib.sha256(), 0
        fd = os.open(path, os.O_RDONLY)
        try:
            while b := os.read(fd, PIECE):
                h.update(b)
                n += len(b)
        finally:
            os.close(fd)
        ended.put((name, h.hexdigest(), n))
    except OSError as x:
        ended.put((name, f"can't be read: {x.strerror}", 0))


def main(folder, listing, at_once, limit):
    rows = [re.fullmatch(r"([0-9a-f]{64})  (\S+)", x) for x in open(listing).read().splitlines()]
    if not rows or None in rows or len({m[2] for m in rows}) != len(rows):
        print("STOP the list isn't one of sums and different names")
        return 2
    want = {m[2]: m[1] for m in rows}
    path = {n: os.path.join(folder, n) for n in want}
    todo = sorted(want, key=lambda n: (-(os.path.getsize(path[n]) if os.path.exists(path[n]) else 0), n))     # the large ones first
    total, count, begun, ended = 0, {"OK": 0, "DIFFERS": 0, "TIMEOUT": 0}, {}, queue.Queue()

    def say(what, name, rest):
        count[what] += 1
        print(what, name, rest, f"{time.monotonic() - begun.pop(name):.0f} s", flush=True)

    while todo or begun:
        while todo and len(begun) < at_once:
            n = todo.pop(0)
            begun[n] = time.monotonic()
            threading.Thread(target=read, args=(path[n], n, ended), daemon=True).start()
        try:
            n, got, size = ended.get(timeout=0.5)
            if n in begun:                                                        # otherwise its time was up before
                total += size
                say("OK" if got == want[n] else "DIFFERS", n, f"{size} bytes" if len(got) == 64 else got)
        except queue.Empty:
            pass
        for n in [n for n, t in begun.items() if time.monotonic() - t > limit]:
            say("TIMEOUT", n, "not finished after")
    good = count["OK"] == len(want)
    print(f"{'SAME' if good else 'STOP'} {count['OK']} of {len(want)} files at their sums, {count['DIFFERS']} not, {count['TIMEOUT']} out of time, {total} bytes", flush=True)
    return 0 if good else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4])))      # the threads are daemons: a hanging one doesn't hold up the end
