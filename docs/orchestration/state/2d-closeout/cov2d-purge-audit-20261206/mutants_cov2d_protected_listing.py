#!/usr/bin/env python3
"""Mutation driver for cov2d_protected_listing.py: each mutant is one exact-string replacement in a temporary copy
(the old string must occur exactly once); the test runs against the copy (MOD=<copy>); KILLED iff it exits non-zero.
Usage: python3 -I -B mutants_cov2d_protected_listing.py"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "cov2d_protected_listing.py")
TEST = os.path.join(HERE, "test_cov2d_protected_listing.py")
MUTANTS = [
    ("entries stat'ed following links", "s = e.stat(follow_symlinks=False)", "s = e.stat(follow_symlinks=True)"),
    ("descend into links too", "        if stat.S_ISDIR(s.st_mode):\n            subs.append((e.name, r))",
     "        if e.is_dir(follow_symlinks=True):\n            subs.append((e.name, r))"),
    ("directory opens lose O_NOATIME", "return os.O_RDONLY | os.O_DIRECTORY | NOATIME | os.O_NOFOLLOW",
     "return os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW"),
    ("directory opens lose O_NOFOLLOW", "return os.O_RDONLY | os.O_DIRECTORY | NOATIME | os.O_NOFOLLOW",
     "return os.O_RDONLY | os.O_DIRECTORY | NOATIME"),
    ("hook allows any open", "        if (flags & need) != need or flags & WRITE_FLAGS:", "        if False:"),
    ("hook allows write-flag directory opens", "if (flags & need) != need or flags & WRITE_FLAGS:", "if (flags & need) != need:"),
    ("hook allows listdir", '    elif event == "os.listdir":\n        TRIPS.append(event)\n        raise PermissionError("listing guard: os.listdir refused")\n', ""),
    ("hook allows scandir of a path", "        if not (args and isinstance(args[0], int)):", "        if False:"),
    ("guard self-test skipped", "    try:\n        open(os.devnull, \"rb\").close()\n    except PermissionError:\n        TRIPS.pop()\n        return True\n    raise Refusal(\"the guard did not refuse a plain open\")",
     "    return True"),
    ("subdirectory atime move not recorded", "            moved.append(srel)", "            pass"),
    ("root atime move not recorded", '        moved.append(".")', "        pass"),
    ("root type not checked", '    if not stat.S_ISDIR(st0.st_mode):\n        raise Refusal("root %s is not a directory" % root)\n', ""),
    ("budget not enforced", "        if len(out) >= budget:", "        if False:"),
    ("no O_NOATIME accepted", "    if NOATIME is None:\n        print(", "    if False:\n        print("),
    ("list sha not checked", "    if hashlib.sha256(PROTECTED.encode()).hexdigest() != PROTECTED_SHA256:", "    if False:"),
    ("roots not checked against the list", "    if bad or len(set(ROOTS)) != len(ROOTS):", "    if False:"),
    ("duplicate roots allowed", "    if bad or len(set(ROOTS)) != len(ROOTS):", "    if bad:"),
    ("symlinked root allowed", "        if os.path.realpath(r) != r:", "        if False:"),
    ("row drops nlink", "st.st_ctime_ns, st.st_nlink]", "st.st_ctime_ns]"),
]


def main():
    src = open(SRC).read()
    killed, bad = 0, []
    with tempfile.TemporaryDirectory() as td:
        base = subprocess.run([sys.executable, "-I", "-B", TEST], capture_output=True, text=True)
        if base.returncode != 0:
            print("BASELINE FAILED"); print(base.stderr[-2000:]); return 2
        for name, old, new in MUTANTS:
            if src.count(old) != 1:
                print(f"ERROR {name}: old string occurs {src.count(old)} times"); bad.append(name); continue
            m = os.path.join(td, "cov2d_protected_listing.py")
            with open(m, "w") as fh:
                fh.write(src.replace(old, new))
            r = subprocess.run([sys.executable, "-I", "-B", TEST], env={**os.environ, "MOD": m}, capture_output=True, text=True)
            if r.returncode != 0:
                killed += 1; print("KILLED", name)
            else:
                print("SURVIVED", name); bad.append(name)
    print(f"total {len(MUTANTS)} killed {killed}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
