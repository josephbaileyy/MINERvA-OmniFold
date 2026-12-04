"""The shared verdict rules of package v2.3's five unittest mutant runners (read v23-1, findings 11 and 12; the director's
rulings of 2026-12-04). An infrastructure error is never a verdict, and a kill is credited only by an assertion FAILURE
of the named test in the parent's own result, never by text scanned from stderr.

A run is INVALID (and the runner stops its campaign) when:
- "No space left on device" or "Disk quota exceeded" appears anywhere in its stdout or stderr;
- an exception line `<Name>: [Errno N]` carries an infrastructure errno, resolved by symbolic name (INFRA_ERRNO_NAMES),
  or a negative one; any other errno line counts nowhere;
- the shim's JSON result is missing or malformed, its testsRun differs from the baseline's, or the process ended with
  a return code other than 0 or 1 (a signal included);
- the named target ERRORED (an exception, never a kill);
- free bytes fell below FLOOR or free inodes below INODE_FLOOR at any POLL-second sample;
- the run exceeded its deadline (subprocess.TimeoutExpired), or an OSError occurred while preparing or running it.
Otherwise it is KILLED if the target is among the parent's failures, else SURVIVED."""
from __future__ import annotations

import errno
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHIM = HERE / "unittest_json_shim.py"
DISK_FULL = re.compile(r"No space left on device|Disk quota exceeded")
INFRA_ERRNO_NAMES = ("EIO", "ENOMEM", "ENFILE", "EMFILE", "EFBIG", "ENOSPC", "EROFS", "ENOBUFS", "EDQUOT", "EAGAIN")
INFRA_ERRNOS = frozenset(getattr(errno, n) for n in INFRA_ERRNO_NAMES)    # an unknown name fails loudly
ERRNO_LINE = re.compile(r"^[\w.]+: \[Errno (-?\d+)\]", re.M)
FLOOR = 2 * 1024 ** 3               # bytes; the least free space a run may see
INODE_FLOOR = 100_000               # free inodes (statvfs f_favail)
START_GATE = 30 * 1024 ** 3         # bytes; a campaign refuses to start below this
POLL = 0.5


def infra(text: str) -> bool:
    """A full disk or exceeded quota named anywhere, or an exception line with an infrastructure or negative errno."""
    return bool(DISK_FULL.search(text)) or any(int(n) < 0 or int(n) in INFRA_ERRNOS for n in ERRNO_LINE.findall(text))


def free_now(paths) -> tuple:
    """(least free bytes, least free inodes) over the filesystems of paths; (0, 0) if any is unmeasurable."""
    try:
        st = [os.statvfs(p) for p in paths]
        return min(s.f_bavail * s.f_frsize for s in st), min(s.f_favail for s in st)
    except OSError:
        return 0, 0


def watched(fn, *a, paths, poll=POLL):
    """(fn(*a), (least free bytes, least free inodes) on paths, sampled before, every `poll` s during, and after)."""
    low, stop = [free_now(paths)], threading.Event()

    def loop():
        while not stop.wait(poll):
            low.append(free_now(paths))
    th = threading.Thread(target=loop, daemon=True)
    th.start()
    try:
        out = fn(*a)
    finally:
        stop.set()
        th.join()
    low.append(free_now(paths))
    return out, (min(b for b, _ in low), min(i for _, i in low))


def run_suite(test_file: Path, result: Path, env: dict, timeout: int):
    """Run test_file under the shim with its JSON result at `result` (which must not exist), within `timeout` seconds.
    Returns (CompletedProcess, the parsed result or None). TimeoutExpired propagates (INVALID)."""
    if os.path.lexists(result):
        raise OSError(errno.EEXIST, "the result path already exists", str(result))
    r = subprocess.run([sys.executable, "-I", str(SHIM), str(test_file), str(result)], capture_output=True, text=True,
                       env=env, timeout=timeout)
    res = None
    try:
        with open(result) as fh:
            res = json.load(fh)
        if not (isinstance(res, dict) and isinstance(res.get("testsRun"), int)
                and all(isinstance(res.get(k), list) for k in ("failures", "errors", "skipped"))):
            res = None
    except (OSError, ValueError):
        res = None
    return r, res


def classify(r, res, n_base: int, target: str, low=None) -> tuple:
    """("KILLED" | "SURVIVED" | "INVALID", the parent's failures) for one run."""
    if infra(r.stdout) or infra(r.stderr) or res is None or r.returncode not in (0, 1) \
            or res["testsRun"] != n_base or target in res["errors"] \
            or (low is not None and (low[0] < FLOOR or low[1] < INODE_FLOOR)):
        return "INVALID", []
    return ("KILLED" if target in res["failures"] else "SURVIVED"), list(res["failures"])


def baseline_ok(r, res, low) -> bool:
    """The baseline passes every check a mutant run does, and every test passed."""
    return not (infra(r.stdout) or infra(r.stderr)) and res is not None and r.returncode == 0 \
        and res.get("wasSuccessful") is True and not res["failures"] and not res["errors"] \
        and low[0] >= FLOOR and low[1] >= INODE_FLOOR


def start_ok(paths) -> tuple:
    """(may the campaign start, (free bytes, free inodes)) against START_GATE and INODE_FLOOR."""
    b, i = free_now(paths)
    return b >= START_GATE and i >= INODE_FLOOR, (b, i)
