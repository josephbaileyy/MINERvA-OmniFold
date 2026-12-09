#!/usr/bin/env python3
"""One ll5d_b member's srun step, ahead of the wrapper (A3 §5, "Before each call"): re-hash the staged ``cv.npz``
against its pin, through the producer's ``fd_1b_inv.sha256_noatime`` (O_NOATIME, never a plain read, so another
lane's running writer does not see its access time move), then replace this process with the wrapper.

    python3 -B ll5d_step.py --producer PROD --cv PATH --cv-sha256 SHA -- <ens_ll5d_b.py> run ...

``cv.npz`` is pinned but read by the writer under ``check_pins``' size and mtime only (``fd_1b_mc.py:391``), so this
hash is its content check. On a match the process becomes ``python3 -B <ens_ll5d_b.py> run ...`` (os.execv: the
wrapper, and so the capture hooks, run in the step's own process). On a mismatch or a failed read it prints the
wrapper's STOP line form and exits 9 (``ens_ll5d_b.RC_STOP``) without running anything.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

RC_STOP = 9


def parse(argv: list[str]) -> tuple[Path, Path, str, list[str]]:
    if "--" not in argv:
        raise ValueError("usage: --producer PROD --cv PATH --cv-sha256 SHA -- <wrapper> run ...")
    i = argv.index("--")
    head, rest = argv[:i], argv[i + 1:]
    opts = dict(zip(head[::2], head[1::2]))
    if len(head) != 6 or set(opts) != {"--producer", "--cv", "--cv-sha256"}:
        raise ValueError("expected exactly --producer, --cv and --cv-sha256 before --")
    if not re.fullmatch(r"[0-9a-f]{64}", opts["--cv-sha256"]):
        raise ValueError("--cv-sha256 must be 64 hex")
    if len(rest) < 2 or not rest[0].endswith("ens_ll5d_b.py") or rest[1] != "run":
        raise ValueError("the command after -- must be <ens_ll5d_b.py> run ...")
    return Path(opts["--producer"]), Path(opts["--cv"]), opts["--cv-sha256"], rest


def main(argv=None) -> int:
    try:
        producer, cv, want, rest = parse(list(sys.argv[1:] if argv is None else argv))
    except ValueError as exc:
        print(json.dumps({"ens_ll5d_b": "STOP", "refused": f"ll5d_step: {exc}"}), flush=True)
        return RC_STOP
    sys.path.insert(0, str(producer / "nd-unfolding"))
    try:
        import fd_1b_inv
        got = fd_1b_inv.sha256_noatime(cv)
    except Exception as exc:                           # the producer's Refusal (no O_NOATIME, EPERM), or an OSError
        print(json.dumps({"ens_ll5d_b": "STOP", "refused": f"ll5d_step: cv.npz unread: {type(exc).__name__}: {exc}"}),
              flush=True)
        return RC_STOP
    print(json.dumps({"ll5d_step": "cv", "path": str(cv), "sha256": got, "pass": got == want}), flush=True)
    if got != want:
        print(json.dumps({"ens_ll5d_b": "STOP", "refused": f"ll5d_step: {cv} is {got}, not its pin {want}"}),
              flush=True)
        return RC_STOP
    os.execv(sys.executable, [sys.executable, "-B", *rest])
    return RC_STOP                                     # not reached


if __name__ == "__main__":
    sys.exit(main())
