#!/usr/bin/env python3
"""The pinned receipt check (final-members-20261210/check_smoke_receipt_f.py, sha256 pinned by connect_f.sh) on a
COMMITTED production fetch OUT, before any production pass line exists (the director, 2026-12-11).

check_smoke_receipt_f.py's CLI first looks up a committed ``KIND PASS …`` line, which for production may only be
written after this check. This wrapper therefore verifies the checker's bytes against connect_f.sh's pin, then calls
its ``check_receipt`` on the receipt blob read from COMMIT (never the working tree), with the kind's job prefix, PW,
roster and tables as login_f.sh defines them. ``check_receipt`` is the same function the CLI runs after that lookup.

Usage: run_pinned_receipt_check.py TOP COMMIT RECEIPT_REL M JOB_PREFIX PW ROSTER TABLES
Exit: 0 PASS, 1 REFUSE, 2 usage or a checker that is not the pinned one.
"""
from __future__ import annotations

import hashlib
import importlib.util
import subprocess
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[2] / "final-members-20261210"
CHECKER = PKG / "check_smoke_receipt_f.py"
PIN = "b3963fcdbed64a2e77a30fd68c48d333c6dd1cf9c2dbbad510bcbe6cac08ccf7"     # connect_f.sh d9040182, the SC check


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 8:
        print("usage: run_pinned_receipt_check.py TOP COMMIT RECEIPT_REL M JOB_PREFIX PW ROSTER TABLES")
        return 2
    top, commit, rel, m, prefix, pw, roster, tables = argv
    raw = CHECKER.read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if got != PIN:
        print(f"REFUSED: {CHECKER} is {got}, not the pinned {PIN}")
        return 2
    spec = importlib.util.spec_from_file_location("check_smoke_receipt_f", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    blob = subprocess.run(["/usr/bin/git", "-C", top, "show", f"{commit}:{rel}"], capture_output=True,
                          check=True).stdout
    print(f"checker {CHECKER.name} sha256={got} (pinned)")
    print(f"receipt {commit}:{rel} sha256={hashlib.sha256(blob).hexdigest()} bytes={len(blob)}")
    print(f"M={m} JOB_PREFIX={prefix} PW={pw} ROSTER={roster}")
    print(f"TABLES={tables}")
    try:
        jobs = mod.check_receipt(blob, m, prefix, pw, roster, tables)
    except mod.Refuse as exc:
        print(f"RESULT REFUSE: {exc}")
        return 1
    print(f"RESULT PASS jobs={','.join(jobs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
