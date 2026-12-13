#!/usr/bin/env python3
"""One ll5d_b member's srun step, ahead of the wrapper (A3 §5, "Before each call"): re-hash the staged ``cv.npz``
against its pin, through the producer's ``fd_1b_inv.sha256_noatime`` (O_NOATIME, never a plain read, so another
lane's running writer does not see its access time move), then replace this process with the wrapper.

    python3 -B ll5d_step.py --producer PROD --cv PATH --cv-sha256 SHA --dry-run 0|1 -- <fixval/ens_ll5d_cbind.py | fixval/ens_ll5d_fix.py> run ...

``--dry-run`` is the driver's pass (1 on the debug pass only). The step's OWN environment must agree with it before
anything is read: 0 refuses any ENS_DRY_RUN (a value a TaskProlog or the step's environment added after the
driver's guard would otherwise reach the wrapper through execv: #1916 read 1, MAJOR 5); 1 needs exactly "1".

``cv.npz`` is pinned but read by the writer under ``check_pins``' size and mtime only (``fd_1b_mc.py:391``), so this
hash is its content check. On a match the process becomes ``python3 -B <wrapper> run ...`` (os.execv: the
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


def parse(argv: list[str]) -> tuple[Path, Path, str, bool, list[str]]:
    if "--" not in argv:
        raise ValueError("usage: --producer PROD --cv PATH --cv-sha256 SHA --dry-run 0|1 -- <wrapper> run ...")
    i = argv.index("--")
    head, rest = argv[:i], argv[i + 1:]
    opts = dict(zip(head[::2], head[1::2]))
    if len(head) != 8 or set(opts) != {"--producer", "--cv", "--cv-sha256", "--dry-run"}:
        raise ValueError("expected exactly --producer, --cv, --cv-sha256 and --dry-run before --")
    if opts["--dry-run"] not in ("0", "1"):
        raise ValueError("--dry-run must be 0 or 1")
    if not re.fullmatch(r"[0-9a-f]{64}", opts["--cv-sha256"]):
        raise ValueError("--cv-sha256 must be 64 hex")
    if len(rest) < 2 or not rest[0].endswith(("/ensemble/fixval/ens_ll5d_cbind.py", "/ensemble/fixval/ens_ll5d_fix.py")) \
            or rest[1] != "run":
        raise ValueError("the command after -- must be <fixval/ens_ll5d_cbind.py> run ... or <fixval/ens_ll5d_fix.py> run ...")
    return Path(opts["--producer"]), Path(opts["--cv"]), opts["--cv-sha256"], opts["--dry-run"] == "1", rest


def deploy_root(wrapper: str) -> Path | None:
    """The checkout that holds the wrapper script: ``<root>/nd-unfolding/ensemble[/fixval]/<script>``, absolute."""
    p = Path(wrapper)
    up = 3 if p.parent.name == "fixval" else 2
    root = p.parents[up] if len(p.parents) > up else None
    if not p.is_absolute() or root is None or p.parents[up - 1] != root / "nd-unfolding" \
            or not (root / "nd-unfolding" / "ensemble").is_dir():
        return None
    return root


def main(argv=None) -> int:
    try:
        producer, cv, want, dry, rest = parse(list(sys.argv[1:] if argv is None else argv))
    except ValueError as exc:
        print(json.dumps({"ens_ll5d_b": "STOP", "refused": f"ll5d_step: {exc}"}), flush=True)
        return RC_STOP
    env = os.environ.get("ENS_DRY_RUN")
    if (env != "1") if dry else ("ENS_DRY_RUN" in os.environ):
        print(json.dumps({"ens_ll5d_b": "STOP", "refused": f"ll5d_step: ENS_DRY_RUN={env!r} in the step's environment "
                          f"on a {'debug' if dry else 'production'} pass"}), flush=True)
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
    # the deploy root is the working directory (the director, 2026-12-12): set new's writer argv names --pins and
    # --manifest repo-relative, so its frozen roster's argv sha is the same in every deploy
    root = deploy_root(rest[0])
    if root is None:
        print(json.dumps({"ens_ll5d_b": "STOP", "refused": f"ll5d_step: {rest[0]} is not a wrapper inside a deploy "
                          "(an absolute <root>/nd-unfolding/ensemble/... path)"}), flush=True)
        return RC_STOP
    os.chdir(root)
    os.execv(sys.executable, [sys.executable, "-B", *rest])
    return RC_STOP                                     # not reached


if __name__ == "__main__":
    sys.exit(main())
