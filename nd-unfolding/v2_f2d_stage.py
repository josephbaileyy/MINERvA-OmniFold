#!/usr/bin/env python3
"""V2-F2D's staged-input layout and control 1 (a) (DECLARATION.md rev 16, section 3 and section 6, control 1).

The layout (the staging package's, section 7.1):
- a row of INPUTS.tsv whose ``location`` starts ``repo:`` is read from that path in the repository;
- every other used row (``hpss:``) is read from ``<stage>/saved/<file_name>``. INPUTS.tsv's used file names are
  unique (control 1 checks it), so one flat directory holds them.

``<stage>/saved`` must hold regular files only, with no symlink and no subdirectory. Every file in it is hashed, so
an unlisted file is found and refused. Hashing reads bytes only: no array is decoded, as section 6's order requires
before the support receipt is committed.

MEASURES: which staged files exist, their bytes and sha256. CANNOT AUTHORIZE: an input beyond control 1's check.
"""
from __future__ import annotations

import hashlib
import stat
from pathlib import Path

import v2_f2d_grade as g

CHUNK = 1 << 24
REPO_PREFIX = "repo:"


def sha256_file(path: Path) -> tuple[str, int]:
    h, n = hashlib.sha256(), 0
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(CHUNK), b""):
            h.update(block)
            n += len(block)
    return h.hexdigest(), n


def used_rows(rows: list[dict], roles=g.USED_ROLES) -> list[dict]:
    return [r for r in rows if r["role"] in roles]


def repo_path(row: dict, repo: Path) -> Path | None:
    loc = row["location"]
    if not loc.startswith(REPO_PREFIX):
        return None
    rel = Path(loc[len(REPO_PREFIX):])
    if rel.is_absolute() or ".." in rel.parts:
        raise g.Refusal(f"{row['file_name']}: a repo location must be a relative path inside the repository: {loc}")
    if rel.name != row["file_name"]:
        raise g.Refusal(f"{row['file_name']}: its repo location names another file: {loc}")
    return repo / rel


def saved_listing(stage: Path) -> dict[str, Path]:
    """Every entry of <stage>/saved: regular files only (lstat, so a symlink is seen as one)."""
    d = stage / "saved"
    if not d.is_dir() or d.is_symlink():
        raise g.Refusal(f"{d} is not a directory")
    out = {}
    for e in sorted(d.iterdir()):
        mode = e.lstat().st_mode
        if not stat.S_ISREG(mode):
            raise g.Refusal(f"{e.name} in {d} is not a regular file (a symlink or a directory)")
        out[e.name] = e
    return out


def control_1a(rows: list[dict], repo: Path, stage: Path, roles=g.USED_ROLES) -> dict:
    """Control 1 (a): each used row's file, at its layout path, has its sha256 and bytes; the counts per role hold; no
    file is missing, repeated or unlisted. Returns the check's record and the path of every used file."""
    used = used_rows(rows, roles)
    found: dict[str, tuple[str, int]] = {}
    paths: dict[str, Path] = {}
    repo_names = set()
    for r in used:
        p = repo_path(r, repo)
        if p is None:
            continue
        repo_names.add(r["file_name"])
        if p.is_file() and not p.is_symlink():
            found[r["file_name"]] = sha256_file(p)
            paths[r["file_name"]] = p
    staged = saved_listing(stage)
    clash = sorted(repo_names & set(staged))
    if clash:
        raise g.Refusal(f"control 1: {len(clash)} repo-located files are also staged, e.g. {clash[:3]}")
    for name, p in staged.items():
        found[name] = sha256_file(p)
        paths[name] = p
    out = g.inputs_check(used, found, roles)
    return {**out, "files": len(found), "repo": len(repo_names), "staged": len(staged),
            "bytes": sum(n for _, n in found.values())}, paths
