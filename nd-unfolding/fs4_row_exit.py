#!/usr/bin/env python3
"""Run one row's program and end the process with the row's own exit code, without Python's or C's exit routines.

    python3 nd-unfolding/fs4_row_exit.py nd-unfolding/<program>.py <the program's arguments>

Why (KNOWN_ISSUES 176; the director's T1-EXIT-1224): on 2026-12-24 row fs4_T1R_stability_j50 of job 63796800 had
written its product and was leaving with code 0. ROOT then crashed in an exit routine, the process ended with 129, and the
job stopped. Here the program runs as python3 would run it: the same bytes as __main__, with the same sys.argv, sys.path[0]
and __file__. When it is done, everything written is flushed and os._exit ends the process.

The exit code is the program's own. No failure becomes 0:
- it returns, or calls sys.exit() or sys.exit(0): 0;
- sys.exit(n): n's low byte, as python3 gives, except that a nonzero n whose low byte is 0 gives 1 (python3 gives 0);
- sys.exit("text") or any other object: the text on stderr, and 1;
- an uncaught exception: its traceback on stderr, and 1 (KeyboardInterrupt: 130);
- output that can't be flushed: 120, as python3 gives, if the code would have been 0;
- a signal or a crash while the program runs ends the process there and then, as without this file.

Before the end: threads that aren't daemons are joined, as python3 does, then sys.stdout, sys.stderr and C's own streams
are flushed. Skipped are the atexit functions, the interpreter's teardown and C's exit handlers. A program that needs one
of those must not be run through this file: a file object it leaves open isn't flushed.
"""
import ctypes
import importlib.machinery
import os
import sys
import threading
import types


def exit_code(code) -> int:
    """What sys.exit(code) stands for; prints a code that is not a number, as python3 does."""
    if code is None:
        return 0
    if isinstance(code, int):
        return (code & 0xFF) or (1 if code else 0)
    print(code, file=sys.stderr)
    return 1


def run(argv: list[str]) -> int:
    """Run argv[0] as __main__ with sys.argv = argv; the row's exit code."""
    path = os.path.abspath(argv[0])
    main = types.ModuleType("__main__")
    main.__file__ = path
    main.__cached__ = None
    main.__annotations__ = {}
    main.__loader__ = importlib.machinery.SourceFileLoader("__main__", path)
    try:
        with open(path, "rb") as fh:
            code = compile(fh.read(), path, "exec", dont_inherit=True)
        sys.argv = list(argv)
        sys.path[0] = os.path.dirname(os.path.realpath(path))
        sys.modules["__main__"] = main
        exec(code, main.__dict__)
        rc = 0
    except SystemExit as exc:
        rc = exit_code(exc.code)
    except BaseException as exc:  # what python3 prints for an uncaught exception, less this file's own frame
        tb = exc.__traceback__
        exc = exc.with_traceback(tb.tb_next or tb)
        sys.excepthook(type(exc), exc, exc.__traceback__)
        rc = 130 if isinstance(exc, KeyboardInterrupt) else 1
    for t in threading.enumerate():
        if t is not threading.current_thread() and not t.daemon:
            t.join()
    return rc


def flush() -> bool:
    """Flush Python's and C's output streams; whether all of it went out."""
    ok = True
    for f in (sys.stdout, sys.stderr):
        try:
            if f is not None and not f.closed:
                f.flush()
        except (OSError, ValueError):
            ok = False
    return ctypes.CDLL(None).fflush(None) == 0 and ok


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: fs4_row_exit.py <program.py> [arguments]")
    rc = 1
    try:
        rc = run(sys.argv[1:])
        rc = rc if flush() else rc or 120
    finally:
        os._exit(rc)
