"""FDBIAS V3E package (b), step 0: fetch GENIE R-3_00_04's config/G18_02b/ files and config/CommonParam.xml from GitHub.

The director's rulings (2026-12-03): CR-1 YES with conditions, and ruling (b) of 2026-12-02. This is local only: it reads a
public tag, writes nothing to NERSC and writes nothing into the repository.

    python3 -I fetch-g1802b.py <sealed dir: must not exist; its parent must>

- The tag ref refs/tags/R-3_00_04 must resolve to commit TAG_COMMIT, through one annotated-tag hop at most. Any other
  value is a FAIL, and nothing is fetched or written.
- Only two sources are fetched: the regular files directly in config/G18_02b/ (directory entries are not followed) and
  config/CommonParam.xml. Every path is checked against that allowlist, and any G18_02a in a path or name is refused.
- Files come from raw.githubusercontent.com at the commit sha, never from an API-supplied URL. Each one must match its
  API git-blob sha1 and size.
- Output goes only into the new sealed directory (mode 0700, files 0600): the files, SHA256SUMS and manifest.txt. The
  manifest also records subdirectory names, which are never printed.
- stdout carries only these lines:
    FETCH TAG R-3_00_04 <commit>
    FETCH FILE <path> <size> <sha256>     (one per file, in sorted path order; the path is under config/)
    FETCH PASS files=<n>
  or a single closing line, FETCH FAIL <fixed reason>, with no exception text. stderr is silenced from the start.
  File contents and numeric card values are never printed.
"""
import hashlib
import json
import os
import re
import sys
import urllib.request

REPO = "GENIE-MC/Generator"
TAG = "R-3_00_04"
TAG_COMMIT = "15f29561b435fd7390cc35b5031a54100b703662"
API = "https://api.github.com/repos/" + REPO
RAW = "https://raw.githubusercontent.com/" + REPO
CMC_DIR = "config/G18_02b"
GENERIC = ("config/CommonParam.xml",)
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.+-]*$")
FORBIDDEN_RE = re.compile(r"g18_02a", re.IGNORECASE)
HEX40 = re.compile(r"^[0-9a-f]{40}$")
TIMEOUT = 30
MAX_BYTES = 8 * 1024 * 1024


class Fail(Exception):
    """A refusal with a fixed reason."""


def get(url):
    """The only network call: GET url and return the body bytes (at most MAX_BYTES)."""
    req = urllib.request.Request(url, headers={"User-Agent": "fdbias-step0-fetch", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        if r.status != 200:
            raise Fail("HTTP-STATUS")
        body = r.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise Fail("TOO-LARGE")
    return body


def fetch(url):
    try:
        return get(url)
    except Fail:
        raise
    except Exception:
        raise Fail("NETWORK")


def api_json(path):
    try:
        return json.loads(fetch(API + path).decode("utf-8"))
    except Fail:
        raise
    except Exception:
        raise Fail("API-JSON")


def resolve_tag():
    ref = api_json("/git/ref/tags/" + TAG)
    if not isinstance(ref, dict) or ref.get("ref") != "refs/tags/" + TAG:
        raise Fail("TAG-REF")
    obj = ref.get("object") or {}
    if obj.get("type") == "tag":
        tag = api_json("/git/tags/" + str(obj.get("sha", "")))
        obj = (tag.get("object") or {}) if isinstance(tag, dict) else {}
    if obj.get("type") != "commit" or obj.get("sha") != TAG_COMMIT:
        raise Fail("TAG-MISMATCH")
    return TAG_COMMIT


def check_path(path):
    if FORBIDDEN_RE.search(path):
        raise Fail("FORBIDDEN-PATH")
    parts = path.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise Fail("BAD-PATH")
    allowed = path in GENERIC or (len(parts) == 3 and "/".join(parts[:2]) == CMC_DIR and NAME_RE.match(parts[2]))
    if not allowed:
        raise Fail("PATH-NOT-ALLOWED")


def entry_ok(e, want_path=None):
    if not isinstance(e, dict):
        raise Fail("API-ENTRY")
    path, sha, size = e.get("path"), e.get("sha"), e.get("size")
    if not isinstance(path, str) or not isinstance(sha, str) or not HEX40.match(sha) or not isinstance(size, int) or size < 0:
        raise Fail("API-ENTRY")
    if want_path is not None and path != want_path:
        raise Fail("PATH-NOT-ALLOWED")
    return path, sha, size


def listing(commit):
    """The regular files directly in config/G18_02b/ (path, blob sha, size), plus the subdirectory names (sealed only)."""
    items = api_json("/contents/" + CMC_DIR + "?ref=" + commit)
    if not isinstance(items, list):
        raise Fail("API-LIST")
    files, subdirs = [], []
    for e in items:
        if not isinstance(e, dict):
            raise Fail("API-ENTRY")
        name, typ = e.get("name"), e.get("type")
        if not isinstance(name, str) or FORBIDDEN_RE.search(name) or FORBIDDEN_RE.search(str(e.get("path", ""))):
            raise Fail("FORBIDDEN-PATH")
        if typ == "dir":
            if e.get("path") != CMC_DIR + "/" + name or not NAME_RE.match(name):
                raise Fail("BAD-PATH")
            subdirs.append(name)
            continue
        if typ != "file":
            raise Fail("NOT-FILE")
        path, sha, size = entry_ok(e, CMC_DIR + "/" + name)
        check_path(path)
        files.append((path, sha, size))
    if not files:
        raise Fail("NO-FILES")
    return files, sorted(subdirs)


def generic(commit):
    out = []
    for path in GENERIC:
        e = api_json("/contents/" + path + "?ref=" + commit)
        if not isinstance(e, dict) or e.get("type") != "file":
            raise Fail("NOT-FILE")
        out.append(entry_ok(e, path))
    return out


def blob_sha1(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def main(argv):
    if len(argv) != 2:
        raise Fail("USAGE")
    out = argv[1]
    if os.path.lexists(out):
        raise Fail("OUT-EXISTS")
    parent = os.path.dirname(os.path.abspath(out))
    if not os.path.isdir(parent) or os.path.islink(parent):
        raise Fail("OUT-PARENT")
    commit = resolve_tag()
    print("FETCH TAG " + TAG + " " + commit, flush=True)
    files, subdirs = listing(commit)
    want = sorted(files + generic(commit))
    if len({p for p, _, _ in want}) != len(want):
        raise Fail("DUPLICATE-PATH")
    got = []
    for path, sha, size in want:
        check_path(path)
        data = fetch(RAW + "/" + commit + "/" + path)
        if len(data) != size or blob_sha1(data) != sha:
            raise Fail("BLOB-MISMATCH")
        got.append((path, data))
    os.mkdir(out, 0o700)
    os.chmod(out, 0o700)
    sums, lines = [], []
    for path, data in got:
        dest = os.path.join(out, path.replace("/", "__"))
        fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.chmod(dest, 0o600)
        digest = hashlib.sha256(data).hexdigest()
        sums.append(digest + "  " + os.path.basename(dest))
        lines.append("FETCH FILE " + path + " " + str(len(data)) + " " + digest)
    for name, text in (("SHA256SUMS", "\n".join(sums) + "\n"),
                       ("manifest.txt", "tag " + TAG + " commit " + commit + "\n" +
                        "".join("file " + p + "\n" for p, _ in got) +
                        "".join("subdir " + CMC_DIR + "/" + s + " (not fetched)\n" for s in subdirs))):
        fd = os.open(os.path.join(out, name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(text)
    for ln in lines:
        print(ln, flush=True)
    print("FETCH PASS files=" + str(len(got)), flush=True)
    return 0


def run(argv):
    try:
        return main(argv)
    except Fail as e:
        print("FETCH FAIL " + str(e), flush=True)
        return 3
    except Exception:
        print("FETCH FAIL INTERNAL", flush=True)
        return 4


if __name__ == "__main__":
    sys.stderr = open(os.devnull, "w")
    sys.exit(run(sys.argv))
