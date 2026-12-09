#!/usr/bin/env python3
"""V2-F2D's phase driver: section 6's order and section 7.3's read-out order, as three phases with a commit gate
between each.

- ``support`` (steps 1-2): control 1 (a) and control 2, reading pseudo-experiment files only as bytes, then the
  support reproduction and receipt. Its record must be committed before the next phase decodes any array.
- ``prepare`` (steps 3-5): admission and the frozen roster, control 11, the projections, and every matrix,
  probability and divisor that exists, with the reason for each one skipped. Its record must be committed before any
  residual is formed (section 7.3, step 1).
- ``score`` (steps 6-7): control 7, then the residuals and verdicts. Its output is written for commit unread: the
  driver prints only the file's path and sha256, never a value.

Each phase's record cites the previous phase's gate result (HEAD, path, blob, sha256), and the gate re-checks the
previous record against the sha256 the chain recorded for it. The phase bodies are supplied by the caller. This
module fixes their order and what each one may see.

MEASURES: nothing itself. CANNOT AUTHORIZE: a run; the code's sha goes to the director before it runs.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Callable

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import v2_f2d_gate as gate  # noqa: E402

PHASES = ("support", "prepare", "score")
SCHEMA = "v2-f2d-phase/1"


class DriverRefusal(RuntimeError):
    pass


def record_path(receipts: Path, phase: str) -> Path:
    if phase not in PHASES:
        raise DriverRefusal(f"unknown phase {phase!r}")
    return Path(receipts) / f"{phase}.json"


def _canonical(obj) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=1, ensure_ascii=True, allow_nan=False) + "\n").encode()


def _write_new(path: Path, data: bytes) -> str:
    """Write a record that must not exist yet, atomically. Returns its sha256."""
    if path.exists() or path.is_symlink():
        raise DriverRefusal(f"{path} exists: a phase never overwrites a record")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, path)                 # fails if the path appeared meanwhile
    finally:
        os.unlink(tmp)
    return hashlib.sha256(data).hexdigest()


def previous(repo: Path, receipts: Path, phase: str) -> dict | None:
    """The gate for ``phase``: the previous phase's record committed, clean tree, and its sha256 equal to the one the
    record before it chained (for ``prepare``, the support record's own; for ``score``, the one ``prepare`` cites)."""
    i = PHASES.index(phase)
    if i == 0:
        return None
    prev = record_path(receipts, PHASES[i - 1])
    if not prev.is_file():
        raise DriverRefusal(f"{phase}: the {PHASES[i - 1]} record {prev} does not exist")
    try:
        rec = json.loads(prev.read_bytes())
    except ValueError as exc:
        raise DriverRefusal(f"{phase}: the {PHASES[i - 1]} record is not JSON: {exc}")
    if not isinstance(rec, dict) or rec.get("schema") != SCHEMA or rec.get("phase") != PHASES[i - 1]:
        raise DriverRefusal(f"{phase}: {prev} is not a {PHASES[i - 1]} record")
    if rec.get("status") != "PASS":
        raise DriverRefusal(f"{phase}: the {PHASES[i - 1]} record's status is {rec.get('status')!r}")
    if i >= 2:
        cited = rec.get("previous") or {}
        before = record_path(receipts, PHASES[i - 2])
        g0 = gate.require_committed(repo, before, cited.get("sha256"))
        if cited.get("path") != g0["path"]:
            raise DriverRefusal(f"{phase}: the {PHASES[i - 1]} record cites {cited.get('path')!r}, not {g0['path']}")
    return gate.require_committed(repo, prev)


def run_phase(repo: Path, receipts: Path, phase: str, body: Callable[[dict | None], dict],
              out: Callable[[str], None] = print) -> dict:
    """Run one phase: the gate, then ``body(previous_gate)``, which returns the phase's result (JSON-able). The record
    is {schema, phase, status, previous, result} and is written once. A body that raises writes nothing past its
    step: the exception propagates and no record is written. Prints only the record's path and sha256."""
    g = previous(Path(repo), Path(receipts), phase)
    result = body(g)
    if not isinstance(result, dict):
        raise DriverRefusal(f"{phase}: the phase body returned {type(result).__name__}, not a dict")
    rec = {"schema": SCHEMA, "phase": phase, "status": "PASS", "previous": g, "result": result}
    data = _canonical(rec)
    path = record_path(receipts, phase)
    sha = _write_new(path, data)
    out(f"{phase}: wrote {path} sha256 {sha}; commit it before the next phase"
        + ("; it is read first by the director (section 7.3)" if phase == "score" else ""))
    return {"path": str(path), "sha256": sha}
