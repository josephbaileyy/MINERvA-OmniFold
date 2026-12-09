#!/usr/bin/env python3
"""V2-F2D's staged-input layout and control 1 (a) (DECLARATION.md rev 16, section 3 and section 6, control 1).

The layout (the staging package's, section 7.1):
- a row of INPUTS.tsv whose ``location`` starts ``repo:`` is read from that path in the repository;
- a row whose location starts ``hpss:`` is read from ``<stage>/saved/<file_name>``. INPUTS.tsv's used file names are
  unique (control 1 checks it), so one flat directory holds them. Any other location scheme is refused;
- every other file under ``<stage>`` (the reruns' products, receipts and records) must be one the inputs revision's
  mapping identifies; its checks belong to step 3's admission.

Control 1 (a), at step 1, checks every required file and common reference apart from the 2 saved NuWro files (the
CAL-DESCRIPTIVE rows), which go to step 3 under section 3.5's NuWro rule. The whole stage is walked: no symlink, no
non-regular file, no subdirectory of ``saved``, and no file the layout or the mapping identifies with nothing.
Hashing reads bytes only: no array is decoded, as section 6's order requires before the support receipt is committed.

MEASURES: which staged files exist, their bytes and sha256. CANNOT AUTHORIZE: an input beyond control 1's check.
"""
from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path

import v2_f2d_grade as g

CHUNK = 1 << 24
REPO_PREFIX = "repo:"
TAPE_PREFIX = "hpss:"
#: Rows checked at step 3, not step 1: the 2 saved NuWro files (section 6, control 1 (a) and (c)).
DEFERRED_ROLES = {"CAL-DESCRIPTIVE": g.USED_ROLES["CAL-DESCRIPTIVE"]}
STEP1_ROLES = {k: v for k, v in g.USED_ROLES.items() if k not in DEFERRED_ROLES}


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
    """The repository path of a ``repo:`` row; None for an ``hpss:`` row; any other scheme is refused."""
    loc = row["location"]
    if loc.startswith(TAPE_PREFIX):
        return None
    if not loc.startswith(REPO_PREFIX):
        raise g.Refusal(f"{row['file_name']}: location {loc!r} is neither {REPO_PREFIX} nor {TAPE_PREFIX}")
    rel = Path(loc[len(REPO_PREFIX):])
    if rel.is_absolute() or ".." in rel.parts:
        raise g.Refusal(f"{row['file_name']}: a repo location must be a relative path inside the repository: {loc}")
    if rel.name != row["file_name"]:
        raise g.Refusal(f"{row['file_name']}: its repo location names another file: {loc}")
    return repo / rel


def stage_listing(stage: Path) -> dict[str, Path]:
    """Every file under <stage>, by its path relative to <stage>: regular files only, no symlink anywhere (lstat),
    and ``saved`` a real, flat directory."""
    d = stage / "saved"
    if not d.is_dir() or d.is_symlink():
        raise g.Refusal(f"{d} is not a directory")
    out = {}
    for top, dirs, files in os.walk(stage, followlinks=False):
        for name in sorted(dirs + files):
            e = Path(top) / name
            mode = e.lstat().st_mode
            if stat.S_ISDIR(mode):
                if Path(top) == d:
                    raise g.Refusal(f"{e.name} in {d} is a subdirectory: saved is flat")
                continue
            if not stat.S_ISREG(mode):
                raise g.Refusal(f"{e.relative_to(stage)} is not a regular file (a symlink or a special file)")
            out[e.relative_to(stage).as_posix()] = e
    return out


def control_1a(rows: list[dict], repo: Path, stage: Path, mapped: set[str] = frozenset(),
               roles=STEP1_ROLES, deferred_roles=DEFERRED_ROLES) -> tuple[dict, dict[str, Path], dict[str, Path]]:
    """Control 1 (a): each step-1 row's file, at its layout path, has its sha256 and bytes; the counts per role hold;
    no file is missing, repeated or unlisted. ``mapped`` holds the stage-relative paths the inputs revision's mapping
    identifies with a member (the reruns' files); they and the deferred rows' staged files are returned unhashed, for
    step 3. A file under the stage identified with nothing is a STOP.

    Returns (the check's record, the path of every step-1 file, the step-3 files by stage-relative path)."""
    used, deferred = used_rows(rows, roles), used_rows(rows, deferred_roles)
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
    for r in deferred:
        repo_path(r, repo)                                  # the location scheme is checked now; the file at step 3
    later_names = {r["file_name"] for r in deferred}
    staged, later, unknown = {}, {}, []
    for rel, p in stage_listing(stage).items():
        top, _, name = rel.partition("/")
        if top == "saved" and name in later_names:
            later[rel] = p
        elif top == "saved" and rel not in mapped:
            staged[name] = p
        elif rel in mapped:
            later[rel] = p
        else:
            unknown.append(rel)
    if unknown:
        raise g.Refusal(f"control 1: {len(unknown)} staged files the layout and mapping identify with nothing, "
                        f"e.g. {sorted(unknown)[:3]}")
    clash = sorted(repo_names & set(staged))
    if clash:
        raise g.Refusal(f"control 1: {len(clash)} repo-located files are also staged, e.g. {clash[:3]}")
    for name, p in staged.items():
        found[name] = sha256_file(p)
        paths[name] = p
    out = g.inputs_check(used, found, roles)
    return {**out, "files": len(found), "repo": len(repo_names), "staged": len(staged), "later": len(later),
            "bytes": sum(n for _, n in found.values())}, paths, later
