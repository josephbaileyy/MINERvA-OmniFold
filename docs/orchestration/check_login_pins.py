"""Every ACTIVE launch package's pins are current at a commit (the director, 2026-12-10).

A launch package's connect script pins its login and fetch scripts (``SL=$HERE/<login>``, ``SL_SHA=<sha256>``, and
the same for ``SF``), and the login pins every repo blob its job runs, in a heredoc ``<<'SUMS'`` ... ``SUMS`` of
``<sha256>  <repo path>`` lines that the job checks with ``sha256sum -c``. When a PR moves a bound blob without
re-pinning, the login fails closed on NERSC (``STOP bound blobs differ``), but no hosted check saw it: #1905, #1907
and #1917 went green while breaking three packages. This check makes such a PR red.

    python3 docs/orchestration/check_login_pins.py [--rev REV] [--list FILE]

``docs/orchestration/login-pins.txt`` lists each package as ``ACTIVE <connect script>`` or
``FROZEN <path or directory/> <reason>``. For each ACTIVE entry, at REV (default HEAD), the check requires:
- exactly one ``SL=$HERE/<name>``, ``SF=$HERE/<name>``, ``SL_SHA=<64 hex>`` and ``SF_SHA=<64 hex>``;
- the login and fetch blobs (exact paths beside the connect script) to have those digests;
- the login to hold at least one SUMS block, each line ``<64 hex>  <repo path>``, no path twice;
- every pinned path to be a blob at REV, matched by its EXACT path (never a basename), with that digest.
It fails closed on coverage, too:
- every tracked ``*.sh`` holding an ``SL_SHA=<64 hex>`` line must be listed (ACTIVE or FROZEN);
- every tracked ``*.sh`` holding a SUMS block must be an ACTIVE entry's login, or be listed FROZEN;
- every entry must name something that exists at REV; no path may be listed twice.
A connect that pins its files in a ``FILES_SHA="<sha256> <repo path>`` ... ``"`` block (the eav139 connects, which have
no login: the connect's own local gate checks the block before it launches) is listed as
``ACTIVE-FILES <connect script> <sha256 of the connect>`` (the director, 2026-12-17). For each, at REV, the check requires:
- the connect blob to have that digest (its bytes are bound by a GO and a fence: a PR that moves them must re-pin here);
- exactly one line holding ``FILES_SHA=`` or ``FILES_SHA+=`` in any form, opened at its start by ``FILES_SHA="`` and
  closed by a line ending in ``"``, with no here-document opener before it and no carriage return in it;
- the name elsewhere only as ``$FILES_SHA``, ``${FILES_SHA...}`` or ``${#FILES_SHA}`` (no unset/read/export, no
  assigning ``${FILES_SHA:=...}``);
- at least one row, each ``<64 hex> <repo path>`` (one space; the path only ``[A-Za-z0-9._/+@-]``), no path twice;
- every row's path to be a blob at REV, matched by its EXACT path, with that digest.
Coverage: every tracked ``*.sh`` holding ``FILES_SHA=`` or ``FILES_SHA+=`` anywhere (``export``, indented, appended)
must be listed (ACTIVE-FILES or FROZEN).
What the FILES mode cannot establish (stated, read 1 2026-12-17): it checks the pinned set as DATA and a few token
rules; it does not prove how bash runs the connect (a function, alias, eval, source or IFS change could alter the gate),
and a PR that edits a connect AND re-pins its sha here passes by design. Those are contained by the connect's own bytes
being bound out of band (the GO and the fence pin its sha) and by the director's merge review; the generator's
--check and the connect's own test suite run in lane/slot runs, not in hosted CI.
Everything is read from git objects at REV, never the working tree. Exit 0 and ``LOGIN-PINS: OK`` only when every
check passes; otherwise exit 1 and one ``FAIL`` line per defect.
"""
from __future__ import annotations

import argparse
import hashlib
import posixpath
import re
import subprocess
import sys
from pathlib import Path

LIST = "docs/orchestration/login-pins.txt"
HEX = re.compile(r"[0-9a-f]{64}")
PIN = re.compile(r"([0-9a-f]{64})  (\S+)")
SUMS_OPEN = re.compile(r"<<\s*'?SUMS'?\s*$")
SL_SHA = re.compile(r"^SL_SHA=[0-9a-f]{64}$", re.M)
FILES_SHA = re.compile(r"(?<![\w])FILES_SHA\+?=")        # anywhere: export/readonly/indented/+= forms too
FILES_ROW = re.compile(r"([0-9a-f]{64}) ([A-Za-z0-9._/+@-]+)")   # no shell syntax or whitespace: bash keeps it literal
FILES_NAME = re.compile(r"(?<![\w])FILES_SHA(?![\w])")


class Repo:
    """Blobs and the tree at one commit, read through git."""

    def __init__(self, root: Path, rev: str):
        self.root = root
        self.rev = self.git("rev-parse", "--verify", rev + "^{commit}").strip()
        out = self.git("ls-tree", "-r", "-z", "--full-tree", self.rev)
        self.tree = {}                                   # path -> (mode, type, oid)
        for rec in out.split("\0"):
            if rec:
                meta, path = rec.split("\t", 1)
                mode, kind, oid = meta.split()
                self.tree[path] = (mode, kind, oid)
        self._blobs = {}
        self._batch = None

    def git(self, *args: str) -> str:
        p = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True)
        if p.returncode:
            raise SystemExit("FAIL git %s: %s" % (" ".join(args), p.stderr.strip()))
        return p.stdout

    def blob(self, path: str) -> bytes | None:
        """The blob at EXACTLY this path, or None (absent, or not a regular blob)."""
        ent = self.tree.get(path)
        if ent is None or ent[1] != "blob" or ent[0] not in ("100644", "100755"):
            return None
        if path not in self._blobs:
            self._blobs[path] = self._read(ent[2])
        return self._blobs[path]

    def close(self) -> None:
        if self._batch is not None:
            self._batch.stdin.close()
            self._batch.stdout.close()
            self._batch.wait()
            self._batch = None

    def _read(self, oid: str) -> bytes:
        """One object through a single ``git cat-file --batch`` process."""
        if self._batch is None:
            self._batch = subprocess.Popen(["git", "-C", str(self.root), "cat-file", "--batch"],
                                           stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self._batch.stdin.write(oid.encode() + b"\n")
        self._batch.stdin.flush()
        head = self._batch.stdout.readline().split()
        if len(head) != 3 or head[0].decode() != oid or head[1] != b"blob":
            raise SystemExit("FAIL git cat-file --batch %s: %r" % (oid, head))
        size = int(head[2])
        data = self._batch.stdout.read(size)
        if len(data) != size or self._batch.stdout.read(1) != b"\n":
            raise SystemExit("FAIL git cat-file --batch %s: short read" % oid)
        return data

    def sha(self, path: str) -> str | None:
        b = self.blob(path)
        return None if b is None else hashlib.sha256(b).hexdigest()

    def candidates(self) -> list:
        """Tracked *.sh blobs whose text holds "SUMS", "SL_SHA=" or "FILES_SHA=" (fixed strings, broader than the exact patterns
        applied after, so the narrowing can drop nothing the patterns would match)."""
        p = subprocess.run(["git", "-C", str(self.root), "grep", "-l", "-F", "-e", "SUMS", "-e", "SL_SHA=", "-e", "FILES_SHA=",
                            "-e", "FILES_SHA+=", self.rev,
                            "--", "*.sh"], capture_output=True, text=True)
        if p.returncode not in (0, 1):                     # 1: no match
            raise SystemExit("FAIL git grep: %s" % p.stderr.strip())
        pre = self.rev + ":"
        out = [line[len(pre):] for line in p.stdout.splitlines()]
        if any(not line.startswith(pre) for line in p.stdout.splitlines()):
            raise SystemExit("FAIL git grep: unexpected output")
        return sorted(out)


def read_list(repo: Repo, list_path: str, fails: list) -> tuple[list, list, list]:
    """(ACTIVE connects, FROZEN paths, ACTIVE-FILES (connect, sha256) pairs)."""
    raw = repo.blob(list_path)
    if raw is None:
        fails.append("%s: not a blob at %s" % (list_path, repo.rev[:12]))
        return [], [], []
    active, frozen, seen, files = [], [], set(), []
    for n, line in enumerate(raw.decode().splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split(None, 2)
        kind, path = parts[0], parts[1] if len(parts) > 1 else ""
        if path in seen:
            fails.append("%s:%d: %s is listed twice" % (list_path, n, path))
            continue
        seen.add(path)
        if kind == "ACTIVE" and len(parts) == 2:
            if repo.blob(path) is None:
                fails.append("%s:%d: ACTIVE %s is not a blob at %s" % (list_path, n, path, repo.rev[:12]))
            else:
                active.append(path)
        elif kind == "FROZEN" and len(parts) == 3:
            if path.endswith("/"):
                if not any(p.startswith(path) for p in repo.tree):
                    fails.append("%s:%d: FROZEN %s holds nothing at %s" % (list_path, n, path, repo.rev[:12]))
            elif path not in repo.tree:
                fails.append("%s:%d: FROZEN %s is not at %s" % (list_path, n, path, repo.rev[:12]))
            frozen.append(path)
        elif kind == "ACTIVE-FILES" and len(parts) == 3 and HEX.fullmatch(parts[2]):
            if repo.blob(path) is None:
                fails.append("%s:%d: ACTIVE-FILES %s is not a blob at %s" % (list_path, n, path, repo.rev[:12]))
            else:
                files.append((path, parts[2]))
        else:
            fails.append("%s:%d: not 'ACTIVE <connect>' or 'FROZEN <path> <reason>' (or 'ACTIVE-FILES <connect> "
                         "<sha256>'): %r" % (list_path, n, s))
    return active, frozen, files


def assigned(text: str, name: str) -> list:
    return re.findall(r"^%s=(.*)$" % name, text, re.M)


def sums_blocks(text: str):
    """The SUMS heredocs' lines: [[line, ...], ...]; None if one is never closed."""
    blocks, cur = [], None
    for line in text.splitlines():
        if cur is None:
            if SUMS_OPEN.search(line):
                cur = []
        elif line == "SUMS":
            blocks.append(cur)
            cur = None
        else:
            cur.append(line)
    return None if cur is not None else blocks


def check_login(repo: Repo, login: str, fails: list) -> int:
    text = repo.blob(login).decode()
    blocks = sums_blocks(text)
    if blocks is None:
        fails.append("%s: a SUMS heredoc is never closed" % login)
        return 0
    if not blocks:
        fails.append("%s: no SUMS block (nothing pinned)" % login)
        return 0
    pins = {}
    for block in blocks:
        if not block:
            fails.append("%s: an empty SUMS block" % login)
        for line in block:
            m = PIN.fullmatch(line)
            if not m:
                fails.append("%s: not '<sha256>  <repo path>': %r" % (login, line))
                continue
            digest, path = m.groups()
            if path in pins:
                fails.append("%s: %s is pinned twice" % (login, path))
                continue
            pins[path] = digest
    for path, digest in pins.items():
        got = repo.sha(path)                           # the EXACT path: two pins sharing a basename are two blobs
        if got is None:
            fails.append("%s: pins %s, which is not a blob at %s" % (login, path, repo.rev[:12]))
        elif got != digest:
            fails.append("%s: STALE %s pinned %s, the blob is %s" % (login, path, digest[:12], got[:12]))
    return len(pins)


def check_active(repo: Repo, connect: str, fails: list) -> tuple[str | None, int]:
    text = repo.blob(connect).decode()
    here = posixpath.dirname(connect)
    files = {}
    for var in ("SL", "SF"):
        vals, shas = assigned(text, var), assigned(text, var + "_SHA")
        if len(vals) != 1 or not vals[0].startswith("$HERE/") or "/" in vals[0][6:] or len(shas) != 1 \
                or not HEX.fullmatch(shas[0]):
            fails.append("%s: needs exactly one %s=$HERE/<name> and one %s_SHA=<64 hex>" % (connect, var, var))
            continue
        path = posixpath.join(here, vals[0][6:])
        got = repo.sha(path)
        if got is None:
            fails.append("%s: %s names %s, which is not a blob" % (connect, var, path))
        elif got != shas[0]:
            fails.append("%s: STALE %s_SHA %s, %s is %s" % (connect, var, shas[0][:12], path, got[:12]))
        files[var] = path
    login = files.get("SL")
    n = check_login(repo, login, fails) if login and repo.blob(login) is not None else 0
    return login, n


def files_block(text: str):
    """The FILES_SHA block's rows: (rows, None), or (None, why) when there is not exactly one well-formed block."""
    starts = [i for i, line in enumerate(text.split("\n")) if FILES_SHA.search(line)]
    if len(starts) != 1:                               # a second assignment (any form) could change it at run time
        return None, "needs exactly one FILES_SHA= assignment (found %d)" % len(starts)
    at = sum(len(line) + 1 for line in text.split("\n")[:starts[0]])     # offset of the assignment's line
    for m in FILES_NAME.finditer(text):               # elsewhere only read: unset/read/export could change it at run time
        i = m.start()
        if i != at and not (text[i - 1:i] == "$" or text[i - 2:i] == "${" or text[i - 3:i] == "${#"):
            return None, "FILES_SHA is named outside its assignment other than as a $-expansion (line %d)" % (
                text.count("\n", 0, i) + 1)
        if text[i - 2:i] == "${" and re.match(r":?=", text[m.end():]):   # ${FILES_SHA:=...} assigns when empty
            return None, "an assigning expansion ${FILES_SHA=...} or ${FILES_SHA:=...} (line %d)" % (
                text.count("\n", 0, i) + 1)
    if any(re.search(r"(?<!<)<<(?!<)", line) for line in text.split("\n")[:starts[0]]):
        return None, "a here-document opener comes before the FILES_SHA assignment (it could be inert text)"
    lines = text.split("\n")[starts[0]:]
    if not lines[0].startswith('FILES_SHA="'):
        return None, "FILES_SHA= is not opened by a double quote at the start of its line"
    lines[0] = lines[0][len('FILES_SHA="'):]
    for k, line in enumerate(lines):
        if "\r" in line:
            return None, "a carriage return in the FILES_SHA block (bash would keep it in the path)"
        if line.endswith('"'):
            rows = lines[:k] + [line[:-1]]
            return ([] if rows == [""] else rows), None
    return None, "the FILES_SHA block is never closed"


def check_files(repo: Repo, connect: str, want: str, fails: list) -> int:
    got = repo.sha(connect)
    if got != want:
        fails.append("%s: STALE connect, login-pins.txt pins %s, the blob is %s" % (connect, want[:12], got[:12]))
    rows, why = files_block(repo.blob(connect).decode())
    if rows is None:
        fails.append("%s: %s" % (connect, why))
        return 0
    if not rows:
        fails.append("%s: an empty FILES_SHA block (nothing pinned)" % connect)
        return 0
    pins = {}
    for row in rows:
        m = FILES_ROW.fullmatch(row)
        if not m:
            fails.append("%s: not a FILES_SHA row '<sha256> <repo path>': %r" % (connect, row))
            continue
        pinned, path = m.groups()
        if path in pins:
            fails.append("%s: %s is in FILES_SHA twice" % (connect, path))
            continue
        pins[path] = pinned
    for path, pinned in pins.items():
        blob = repo.sha(path)                          # the EXACT path, never a basename
        if blob is None:
            fails.append("%s: FILES_SHA pins %s, which is not a blob at %s" % (connect, path, repo.rev[:12]))
        elif blob != pinned:
            fails.append("%s: STALE %s in FILES_SHA %s, the blob is %s" % (connect, path, pinned[:12], blob[:12]))
    return len(pins)


def covered(path: str, frozen: list) -> bool:
    return any(path == f or (f.endswith("/") and path.startswith(f)) for f in frozen)


def run(root: Path, rev: str = "HEAD", list_path: str = LIST) -> tuple[list, list]:
    repo = Repo(root, rev)
    try:
        return _run(repo, list_path)
    finally:
        repo.close()


def _run(repo: Repo, list_path: str) -> tuple[list, list]:
    fails, report = [], []
    active, frozen, files = read_list(repo, list_path, fails)
    logins = set()
    for connect in active:
        login, n = check_active(repo, connect, fails)
        if login:
            logins.add(login)
        report.append("ACTIVE %s: login %s, %d pins" % (connect, login, n))
    for connect, want in files:
        n = check_files(repo, connect, want, fails)
        report.append("ACTIVE-FILES %s: connect %s, %d FILES_SHA pins" % (connect, want[:12], n))
    listed_files = {connect for connect, _ in files}
    for path in repo.candidates():
        text = repo.blob(path)
        if text is None:
            continue
        text = text.decode(errors="replace")
        if SL_SHA.search(text) and path not in active and not covered(path, frozen):
            fails.append("%s: a connect script (SL_SHA=) that login-pins.txt does not list" % path)
        blocks = sums_blocks(text)
        if (blocks is None or blocks) and path not in logins and not covered(path, frozen):
            fails.append("%s: holds a SUMS block but is no ACTIVE entry's login and is not FROZEN" % path)
        if FILES_SHA.search(text) and path not in listed_files and not covered(path, frozen):
            fails.append("%s: a FILES_SHA connect that login-pins.txt does not list" % path)
    return fails, report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--rev", default="HEAD")
    ap.add_argument("--list", default=LIST)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    a = ap.parse_args(argv)
    fails, report = run(Path(a.root), a.rev, a.list)
    for line in report:
        print(line)
    for f in fails:
        print("FAIL " + f)
    if fails:
        print("LOGIN-PINS: FAIL (%d defect(s))" % len(fails))
        return 1
    print("LOGIN-PINS: OK (%d active package(s))" % len(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
