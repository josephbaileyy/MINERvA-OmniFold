"""The read layer for FDBIAS Amendment A step A0-L v2 and the adapter package v2: every input is read here.

- Reads come only from one fixed commit (``git show <commit>:<path>``). The bytes returned are the bytes hashed and the
  bytes parsed, so no file can change between the check and the use.
- PRIMARY (allowlist): a read must name a path in the caller's allowlist; any other read is refused before git runs.
  Each caller's allowlist is its pinned code and sums files, ratio_manifest.tsv and the manifest's ratio paths.
- SECONDARY (denylist): a read is also refused if its path is absolute, starts with ``~`` or ``..``, contains a ``..``
  component, or starts with a prefix in DENY_PREFIXES.
- Every successful read is logged in order (``ReadSet.log``); the record and the tests compare it with the allowlist.
- Git hygiene: the commit must be a full 40-hex object id; every git call runs with ``--no-replace-objects`` and with
  every ``GIT_*`` variable removed from its environment, so neither replacement objects nor an inherited GIT_DIR,
  GIT_WORK_TREE or GIT_OBJECT_DIRECTORY can change what a read returns. (Grafts, alternates and other tampering with
  .git on disk are outside this layer's threat model: see the adapter README's limits.)

This replaces the tree-wide hash scan of A0-L v1 (run b5d82620; see a0l/run/ERRATUM.md).
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
from pathlib import Path, PurePosixPath

# The director, 2026-12-02 (message to limitation-resolver), computed from origin/main with git ls-tree. The last two
# repo prefixes are a conservative superset for this test only; they do not change tune-generator's ban. To be
# re-pinned to the director's tracked ban record when it lands.
DENY_SOURCE = "the director, 2026-12-02, message to limitation-resolver (denylist for the A0-L/adapter read-set test)"
DENY_PREFIXES = (
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-cov2d/",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/tier2-20261110/t2a/",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/regrade-",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/COV2D-",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-p-",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-",
    "docs/orchestration/state/2d-closeout/covfix-20261122/COVFIX-DECLARATION.md",
    "docs/orchestration/state/2d-closeout/covfix-20261122/reads/",
    "2d-unfolding/cov2d/",
    "docs/orchestration/state/2d-closeout/stageF/methods/g2r-integration/",
)
MANIFEST_REL = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/manifest/"
                "ratio_manifest.tsv")


class Refusal(Exception):
    pass


_HEX40 = re.compile(r"[0-9a-f]{40}")


def git(repo: Path, *args: str, text: bool = False) -> subprocess.CompletedProcess:
    """``git --no-replace-objects -C <repo> <args>``, with every GIT_* variable removed from the environment."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "--no-replace-objects", "-C", str(repo), *args], capture_output=True, text=text,
                          env=env)


def denied(rel: str) -> str | None:
    """The reason a path may never be read, or None."""
    if not rel or rel.startswith(("/", "~", "..")) or ".." in PurePosixPath(rel).parts or "\\" in rel:
        return f"{rel!r} is not a plain path inside the repository"
    if str(PurePosixPath(rel)) != rel or "/./" in f"/{rel}/" or "//" in rel:
        return f"{rel!r} is not a canonical repository path"
    for p in DENY_PREFIXES:
        if rel.startswith(p):
            return f"{rel!r} is under the denylisted prefix {p!r} ({DENY_SOURCE})"
    return None


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class ReadSet:
    """Reads from one fixed commit, allowlisted paths only, with a log of every read."""

    def __init__(self, repo: Path, commit: str, allow) -> None:
        if not isinstance(commit, str) or not _HEX40.fullmatch(commit):
            raise Refusal(f"the commit must be a full 40-hex object id, not {commit!r}")
        self.repo, self.commit, self.allow, self.log = Path(repo), commit, frozenset(allow), []
        bad = sorted(r for r in self.allow if denied(r))
        if bad:
            raise Refusal(f"the allowlist itself names refused paths: {[denied(r) for r in bad]}")

    def read(self, rel: str) -> bytes:
        why = denied(rel)
        if why:
            raise Refusal(why)
        if rel not in self.allow:
            raise Refusal(f"{rel!r} is not in the allowlist")
        out = git(self.repo, "show", f"{self.commit}:{rel}")
        if out.returncode != 0:
            raise Refusal(f"{rel!r} is not in commit {self.commit}")
        self.log.append(rel)
        return out.stdout

    def read_pinned(self, rel: str, pin: str) -> bytes:
        data = self.read(rel)
        got = sha256(data)
        if got != pin:
            raise Refusal(f"{rel}: sha256 {got} is not the pin {pin}")
        return data

    def load_manifest(self, pin: str) -> dict[str, tuple[str | None, str | None]]:
        """Read ratio_manifest.tsv by its pin (it must be in the static allowlist), then allow its ratio paths."""
        m = parse_manifest(self.read_pinned(MANIFEST_REL, pin))
        self.allow = self.allow | {r for r, _ in m.values() if r}
        return m


def parse_manifest(data: bytes) -> dict[str, tuple[str | None, str | None]]:
    """truth -> (path, sha256), with (None, None) for nominal. Refuses a malformed or duplicated row."""
    lines = data.decode().splitlines()
    if not lines or lines[0] != "truth\tpath\tsha256":
        raise Refusal("ratio manifest: bad header")
    out: dict[str, tuple[str | None, str | None]] = {}
    for line in lines[1:]:
        f = line.split("\t")
        if len(f) != 3 or f[0] in out:
            raise Refusal(f"ratio manifest: bad or duplicated row {line!r}")
        name, rel, pin = f
        if (rel == "-") != (pin == "-") or (rel == "-") != (name == "nominal"):
            raise Refusal(f"ratio manifest: only nominal has no ratio ({line!r})")
        if rel != "-" and (denied(rel) or len(pin) != 64):
            raise Refusal(f"ratio manifest: refused row {line!r}")
        out[name] = (None, None) if rel == "-" else (rel, pin)
    return out


def manifest_paths(data: bytes) -> frozenset[str]:
    return frozenset(r for r, _ in parse_manifest(data).values() if r)


def head(repo: Path) -> str:
    out = git(repo, "rev-parse", "HEAD", text=True)
    sha = out.stdout.strip()
    if out.returncode != 0 or not _HEX40.fullmatch(sha):
        raise Refusal("git rev-parse HEAD failed")
    return sha


def clean(repo: Path) -> bool:
    out = git(repo, "status", "--porcelain", "--untracked-files=no", text=True)
    if out.returncode != 0:
        raise Refusal("git status failed")
    return not out.stdout.strip()


def tracked(repo: Path, rels) -> frozenset[str]:
    """The subset of the repository-relative paths ``rels`` that git tracks (an untracked file is outside C-CLEAN)."""
    rels = sorted(set(rels))
    if not rels:
        return frozenset()
    out = git(repo, "ls-files", "-z", "--", *rels, text=True)
    if out.returncode != 0:
        raise Refusal("git ls-files failed")
    return frozenset(p for p in out.stdout.split("\0") if p)
