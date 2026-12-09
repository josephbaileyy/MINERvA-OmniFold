#!/usr/bin/env python3
"""V2-F2D's commit gate between the driver's phases (DECLARATION.md rev 16, section 6's order and section 7.3).

The order needs two records committed before later steps run: the support receipt before any pseudo-experiment array
is decoded (step 2), and step 5's frozen record before any residual is formed (steps 5-7; section 7.3, step 1). A
phase calls ``require_committed`` on the earlier record. It passes only if all of these hold:
- the file is tracked at HEAD;
- its bytes on disk equal HEAD's blob, with nothing staged or unstaged for it;
- the whole worktree is clean (tracked and untracked, ignored files aside), so the phase's own outputs are the only
  change it makes;
- its sha256 equals the one the caller expects, when one is given.
It returns HEAD's commit sha, the blob sha and the file's sha256, for the next record to cite.

MEASURES: git state. CANNOT AUTHORIZE: a phase's start beyond this check.
"""
from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path


class GateRefusal(RuntimeError):
    """A phase may not start: the record it depends on is not committed as required."""


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise GateRefusal(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def require_committed(repo: Path, record: Path, expect_sha256: str | None = None) -> dict:
    repo = Path(repo).resolve()
    record = Path(record).resolve()
    try:
        rel = record.relative_to(repo).as_posix()
    except ValueError:
        raise GateRefusal(f"{record} is not inside the repository {repo}")
    top = Path(_git(repo, "rev-parse", "--show-toplevel").strip()).resolve()
    if top != repo:
        raise GateRefusal(f"{repo} is not the worktree's top level ({top})")
    head = _git(repo, "rev-parse", "--verify", "HEAD^{commit}").strip()
    listed = _git(repo, "ls-tree", "HEAD", "--", rel).split()
    if len(listed) != 4 or listed[1] != "blob":
        raise GateRefusal(f"{rel} is not tracked at HEAD {head[:12]}")
    blob = listed[2]
    # git hash-object fails on a missing file, which _git turns into a refusal. It compares the bytes themselves,
    # which a skip-worktree or assume-unchanged flag would hide from git status.
    if _git(repo, "hash-object", "--no-filters", "--", rel).strip() != blob:
        raise GateRefusal(f"{rel} on disk differs from HEAD's blob")
    data = record.read_bytes()
    status = _git(repo, "status", "--porcelain=v1", "--untracked-files=all")
    if status.strip():
        raise GateRefusal(f"the worktree is not clean: {status.splitlines()[:3]}")
    sha = hashlib.sha256(data).hexdigest()
    if expect_sha256 is not None and sha != expect_sha256:
        raise GateRefusal(f"{rel} has sha256 {sha}, not the expected {expect_sha256}")
    return {"head": head, "path": rel, "blob": blob, "sha256": sha}


def require_cited(repo: Path, cited: dict) -> None:
    """A record's link to its predecessor, checked against git: ``head`` is a commit on HEAD's history (an invented
    or unknown id is not), and ``path`` at that commit is the blob ``blob``. Syntax alone is not enough."""
    repo = Path(repo).resolve()
    head, blob = cited["head"], cited["blob"]
    r = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", head, "HEAD"], capture_output=True)
    if r.returncode != 0:
        raise GateRefusal(f"the cited head {head} is not an ancestor of HEAD (or not a commit)")
    at = _git(repo, "rev-parse", "--verify", f"{head}:{cited['path']}").strip()
    if at != blob:
        raise GateRefusal(f"{cited['path']} at {head[:12]} is blob {at}, not the cited {blob}")
