#!/usr/bin/env python3
"""Reading a file without moving its access time (O_NOATIME), for every program of the joint generator tests at 139.57 MeV.

Other jobs watch the access times of the same event, background and universe files and fail if one moves (cov2d, 2026-12-23). ``install`` replaces
Python's ``open``, so it also holds for np.load, memory maps, pathlib, threads and the shared s5p modules, which stay as they are. Each program calls
it before anything else, so a child program is covered too. Only the opening flag changes, so no number can.

There is no fallback: a file that can't be opened this way (Linux allows it only for one's own files) stops the program. The system's own folders
(``SYSTEM``) are the only exception. They hold no input, and Python's libraries read some of their files.

``eavail139_patch.open_noatime`` can't be used here: it also refuses symbolic links, and the Python environment has some.
"""
from __future__ import annotations

import builtins
import io
import os

SYSTEM = ("/proc/", "/sys/", "/dev/", "/etc/", "/usr/")


def _opener(path, flags):
    if os.path.realpath(os.fsdecode(path)).startswith(SYSTEM):
        return os.open(path, flags)
    return os.open(path, flags | os.O_NOATIME)


def install():
    """From now on every file that is only read is opened with O_NOATIME. Returns a function that undoes it, for the tests."""
    if not hasattr(os, "O_NOATIME"):
        raise SystemExit("STOP no O_NOATIME on this system")
    real = io.open

    def open_(file, mode="r", buffering=-1, encoding=None, errors=None, newline=None, closefd=True, opener=None):
        if opener is None and not isinstance(file, int) and not set(mode) & set("wax+"):
            opener = _opener
        return real(file, mode, buffering, encoding, errors, newline, closefd, opener)

    def undo():
        builtins.open = io.open = real

    builtins.open = io.open = open_
    return undo
