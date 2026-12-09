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
previous record against the sha256 the chain recorded for it, and each cited commit and blob against git. Every
record in the chain must hold its complete result: every key its phase requires, none of them null.

The score phase is fenced: it refuses to start until ``BOUND_MANIFEST`` names the bound pin-manifest record (its
repository path and sha256), and that record is committed with those bytes. ``BOUND_MANIFEST`` is None until the
manifest adapter lands; setting it is a change to this file, whose sha goes to the director. The score record cites
the manifest's gate result.

The phase bodies are supplied by the caller. This module fixes their order and what each one may see.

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
#: The bound pin-manifest record, {"path": repository-relative path, "sha256": its sha256}. None: the manifest adapter
#: has not landed, and score cannot run (the delta read's item 10).
BOUND_MANIFEST: dict | None = None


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


#: The keys each phase's result must carry (section 6's order and section 7.3). The values are the phase body's; an
#: empty or partial result is refused, never recorded as PASS.
REQUIRED = {
    "support": ("control_1a", "control_2", "support_receipt", "ledger", "stream_roots"),
    "prepare": ("roster", "control_11", "step5", "skipped"),
    "score": ("control_7", "verdicts"),
}


def _incomplete(result, phase: str) -> list[str]:
    """The keys of REQUIRED[phase] that ``result`` lacks or holds as null; every key when it is not a dict."""
    if not isinstance(result, dict):
        return list(REQUIRED[phase])
    return [k for k in REQUIRED[phase] if result.get(k) is None]


def _hex(x, n: int) -> bool:
    return isinstance(x, str) and len(x) == n and all(c in "0123456789abcdef" for c in x)


def _committed_record(repo: Path, path: Path, phase: str, expect_sha256: str | None) -> tuple[dict, dict]:
    """One record, gated and parsed from the same bytes the gate authenticated. Returns (gate result, record)."""
    if not path.is_file() or path.is_symlink():
        raise DriverRefusal(f"the {phase} record {path} does not exist as a regular file")
    raw = path.read_bytes()
    g = gate.require_committed(repo, path, expect_sha256)
    if hashlib.sha256(raw).hexdigest() != g["sha256"]:
        raise DriverRefusal(f"the {phase} record changed while it was being checked")
    try:
        rec = json.loads(raw)
    except ValueError as exc:
        raise DriverRefusal(f"the {phase} record is not JSON: {exc}")
    if not isinstance(rec, dict) or rec.get("schema") != SCHEMA or rec.get("phase") != phase:
        raise DriverRefusal(f"{path} is not a {phase} record")
    if rec.get("status") != "PASS":
        raise DriverRefusal(f"the {phase} record's status is {rec.get('status')!r}")
    bad = _incomplete(rec.get("result"), phase)
    if bad:
        raise DriverRefusal(f"the {phase} record's result lacks, or holds as null, {bad}")
    return g, rec


def _cited(rec: dict, phase: str) -> dict:
    c = rec.get("previous")
    if not (isinstance(c, dict) and isinstance(c.get("path"), str) and _hex(c.get("sha256"), 64)
            and _hex(c.get("head"), 40) and _hex(c.get("blob"), 40)):
        raise DriverRefusal(f"the {phase} record's link to its predecessor is missing or incomplete: {c!r}")
    return c


def previous(repo: Path, receipts: Path, phase: str) -> dict | None:
    """The gate for ``phase``: the previous phase's record committed with a clean tree, a PASS record of its phase
    parsed from the very bytes the gate authenticated, and its whole chain back to ``support`` intact: each record's
    complete link (path, sha256, head, blob) names its predecessor's committed bytes."""
    i = PHASES.index(phase)
    if i == 0:
        return None
    g, rec = _committed_record(repo, record_path(receipts, PHASES[i - 1]), PHASES[i - 1], None)
    for j in range(i - 1, 0, -1):                       # walk the chain back to support
        cited = _cited(rec, PHASES[j])
        before = record_path(receipts, PHASES[j - 1])
        g0, rec = _committed_record(repo, before, PHASES[j - 1], cited["sha256"])
        if cited["path"] != g0["path"]:
            raise DriverRefusal(f"the {PHASES[j]} record cites {cited['path']!r}, not {g0['path']}")
        if cited["blob"] != g0["blob"]:
            raise DriverRefusal(f"the {PHASES[j]} record cites blob {cited['blob']}, not the committed {g0['blob']}")
        try:
            gate.require_cited(repo, cited)
        except gate.GateRefusal as exc:
            raise DriverRefusal(f"the {PHASES[j]} record's link: {exc}")
    if rec.get("previous") is not None:
        raise DriverRefusal("the support record cites a predecessor")
    return g


def _manifest_fence(repo: Path) -> dict:
    """The score phase's fence: the bound pin-manifest record, committed with its bound sha256."""
    m = BOUND_MANIFEST
    if not (isinstance(m, dict) and isinstance(m.get("path"), str) and _hex(m.get("sha256"), 64)):
        raise DriverRefusal("score: no bound manifest record (BOUND_MANIFEST is unset until the manifest adapter "
                            "lands); score cannot run")
    return gate.require_committed(repo, Path(repo) / m["path"], m["sha256"])


def run_phase(repo: Path, receipts: Path, phase: str, body: Callable[[dict | None], dict],
              out: Callable[[str], None] = print) -> dict:
    """Run one phase: refuse first if its record exists, then the gate, then ``body(previous_gate)``, which returns
    the phase's result (JSON-able, with every key of REQUIRED[phase], none null). Score first passes the manifest
    fence. The record is {schema, phase, status, previous, result}, and score's also cites the manifest; it is
    written once. A body that raises writes nothing: the exception propagates. Prints only
    the record's path and sha256."""
    path = record_path(receipts, phase)
    if path.exists() or path.is_symlink():
        raise DriverRefusal(f"{path} exists: a phase never runs twice")
    manifest = _manifest_fence(Path(repo)) if phase == "score" else None
    g = previous(Path(repo), Path(receipts), phase)
    result = body(g)
    if not isinstance(result, dict):
        raise DriverRefusal(f"{phase}: the phase body returned {type(result).__name__}, not a dict")
    missing = _incomplete(result, phase)
    if missing:
        raise DriverRefusal(f"{phase}: the result lacks, or holds as null, {missing}; nothing is recorded")
    rec = {"schema": SCHEMA, "phase": phase, "status": "PASS", "previous": g, "result": result}
    if manifest is not None:
        rec["manifest"] = manifest
    data = _canonical(rec)
    sha = _write_new(path, data)
    out(f"{phase}: wrote {path} sha256 {sha}; commit it before the next phase"
        + ("; it is read first by the director (section 7.3)" if phase == "score" else ""))
    return {"path": str(path), "sha256": sha}
