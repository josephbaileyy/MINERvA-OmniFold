#!/usr/bin/env python3
"""Are the input files of the January runs still at NERSC, whole and unchanged? A read-only look: existence, size, dates, sha256. Nothing of their content.

mk_look.py puts the list of files into LIST and writes inputs_look_sent.py, and connect_inputs_look.sh sends that to NERSC on stdin (python3 -I -B -). Python's
standard library only, 3.6 or later.

First every file's size and dates (S lines), then every file's sha256 (H lines). A missing or changed file is reported, and the look goes on. Each file is opened once,
read only, with O_NOATIME, so the look doesn't change when it was last read. If that is refused, the file isn't read. The program lists no folder and writes nothing.

  LIST files=<n> sha256=<of the list>
  S <number> <bytes> <last changed> <last read>      times in UTC; or  S <number> MISSING | NOT-A-FILE | ERROR <reason>
  H <number> <sha256> SAME | OTHER                   or  H <number> REFUSED <reason> | CHANGED-WHILE-READ
  DONE listed=<n> there=<n> other_size=<n> same_sum=<n> other_sum=<n> not_read=<n>
Exit 0: every file was looked at, whatever was found. 3: STOP, with the reason."""
import hashlib
import os
import re
import stat
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

LIST = """1 75162272 587358a997860d61533dac0610c2098ad2e999b861858c8756714cdb440518d3 /pscratch/sd/j/josephrb/measurement-paper/phase1/mp5/run/pool/pool_b0.npy
2 357617280 71545c153416b7da9e89b47321a5d04e9e005f0ad43b8eed60f5eeea27916761 /pscratch/sd/j/josephrb/measurement-paper/phase1/mp5/run/pool/pool_b1.npy
3 824090624 98c57cecc1606fdf5246a833792cf9fbc381b9d1fdf808944f1f02a5c1d5b64b /pscratch/sd/j/josephrb/measurement-paper/phase1/mp5/run/pool/pool_b2.npy
4 245415520 7ac7b6f8af5a65dc4ec46421c0d4c0debd5bd89af8a90f355f1155d7c0dab8fb /pscratch/sd/j/josephrb/measurement-paper/phase1/mp5/run/pool/pool_b3.npy
5 66180736 f0e1db5e3e4a259c08953c5496c9f599e341fead3d5f2dbe31bf9f8a970e4936 /pscratch/sd/j/josephrb/measurement-paper/phase1/mp5/run/pool/pool_b4.npy
6 28529792 722dbcc61c1905b830588ece61a48169a26cc380d057387b4cade6a91d72783b /pscratch/sd/j/josephrb/measurement-paper/phase1/mp5/run/pool/pool_b5.npy
7 - 8ee8db2a7da692f42f5d574aa3c45871824f420f36b0682e698ae75084368063 /pscratch/sd/j/josephrb/ll5d139-main-20261226T094923Z/main/task-56/ll5d_g18_toy_all_4821000/ll5d_g18_toy_all_4821000.npz
"""                    # one line for each file: number, bytes or -, sha256, absolute path
READERS = 4                  # files read side by side
LOCK = threading.Lock()


def say(line):
    with LOCK:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()


def stop(why):
    say("STOP " + why)
    sys.exit(3)


def rows(text):
    out = []
    for line in text.splitlines():
        m = re.match(r"([0-9]+) ([0-9]+|-) ([0-9a-f]{64}) (/[A-Za-z0-9_./+=-]+)\Z", line)
        if not m or int(m.group(1)) != len(out) + 1 or "/../" in m.group(4):
            stop("the list has a bad line after %d files" % len(out))
        out.append((int(m.group(1)), None if m.group(2) == "-" else int(m.group(2)), m.group(3), m.group(4)))
    if not out or len(set(r[3] for r in out)) != len(out):
        stop("the list is empty or names a file twice")
    return out


def utc(ns):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ns // 10 ** 9))


def there(row):
    """Size and dates, without opening the file: None if it can't be read, else whether the size is the recorded one."""
    n, size, _, path = row
    try:
        s = os.lstat(path)
    except FileNotFoundError:
        say("S %d MISSING" % n)
        return None
    except OSError as e:
        say("S %d ERROR %s" % (n, e.strerror))
        return None
    if not stat.S_ISREG(s.st_mode):
        say("S %d NOT-A-FILE" % n)
        return None
    say("S %d %d %s %s" % (n, s.st_size, utc(s.st_mtime_ns), utc(s.st_atime_ns)))
    return size is None or s.st_size == size


def same(row):
    """The file's sha256 against the recorded one: SAME, OTHER or None."""
    n, _, want, path = row
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as e:
        say("H %d REFUSED %s" % (n, e.strerror))
        return None
    h = hashlib.sha256()
    try:
        a = os.fstat(fd)
        if not stat.S_ISREG(a.st_mode):
            say("H %d REFUSED not a file" % n)
            return None
        while True:
            part = os.read(fd, 1 << 23)
            if not part:
                break
            h.update(part)
        b = os.fstat(fd)
    except OSError as e:
        say("H %d REFUSED %s" % (n, e.strerror))
        return None
    finally:
        os.close(fd)
    if any(getattr(a, k) != getattr(b, k) for k in ("st_atime_ns", "st_mtime_ns", "st_ctime_ns", "st_size")):
        say("H %d CHANGED-WHILE-READ" % n)
        return None
    got = "SAME" if h.hexdigest() == want else "OTHER"
    say("H %d %s %s" % (n, h.hexdigest(), got))
    return got


def main():
    if len(sys.argv) > 1:
        stop("this program takes no arguments")
    todo = rows(LIST)
    say("LIST files=%d sha256=%s" % (len(todo), hashlib.sha256(LIST.encode()).hexdigest()))
    found = [(r, there(r)) for r in todo]
    here = [r for r, ok in found if ok is not None]
    with ThreadPoolExecutor(READERS) as pool:
        sums = list(pool.map(same, here))
    say("DONE listed=%d there=%d other_size=%d same_sum=%d other_sum=%d not_read=%d" % (
        len(todo), len(here), sum(ok is False for _, ok in found), sums.count("SAME"), sums.count("OTHER"), sums.count(None)))


if __name__ == "__main__":
    main()
