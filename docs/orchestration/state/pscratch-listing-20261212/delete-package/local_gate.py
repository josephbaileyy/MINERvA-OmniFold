#!/usr/bin/python3 -I -B
"""Laptop gate the DELETE connect runs before its ssh (director ruling (2a), 2026-12-12): no file under docs/ or
nd-unfolding/ that changed on origin/main since the listing start may name a shared/borrowing clone.

  1. git fetch origin (it must succeed).
  2. The changed files: every origin/main commit since SINCE by commit time (git log --since --name-only), plus every
     first-parent step of origin/main since SINCE against its first parent (-m --first-parent), so a branch commit
     made before SINCE but merged after it counts too. Scope docs/ and nd-unfolding/.
  3. Excluded: this package's dir (EXCLUDE_DIR) and test or stand-in files (a path component tests, test, standin or
     standins; a file named test_* or mutants_* (a mutation runner clones into a local temp dir)).
  4. git grep -n -E -I PATTERN origin/main over the changed files: `clone` with --shared / --reference / --local / -s on
     the same line, or objects/info/alternates, or GIT_ALTERNATE_OBJECT_DIRECTORIES. A hit in an excluded file prints as
     EXCLUDED (for the record); any other hit refuses (exit 2), printed as origin/main:file:line. A git error refuses
     too (exit 3).
  5. Reviewed hits (director ruling DIR-RULING-PSCRATCH-DELETE-R4-1218): a hit passes, printed as ALLOWED, only when
     local-gate-allow.tsv (beside this file, sha256 pinned as ALLOW_SHA) has a row with its exact path, line number,
     the file's blob id at origin/main and the sha256 of the exact line text. Any edit to an allowed file changes its blob,
     so its rows stop matching and its hits refuse again. A wrong ALLOW_SHA refuses (exit 3).

  /usr/bin/python3 -I -B local_gate.py --repo <checkout of the repo>
"""
import argparse
import hashlib
import os
import re
import subprocess
import sys

SINCE = "2026-12-12T11:12:00Z"
SCOPE = ["docs", "nd-unfolding"]
EXCLUDE_DIR = "docs/orchestration/state/pscratch-listing-20261212/"
EXCLUDE_COMPONENT = re.compile(r"(?:^|/)(?:tests?|standins?)/|(?:^|/)(?:test|mutants)_[^/]*$")
PATTERN = (r"clone.*(--shared|--reference|--local|[[:space:]]-s([[:space:]]|$))"
           r"|objects/info/alternates|GIT_ALTERNATE_OBJECT_DIRECTORIES")
GIT = "/usr/bin/git"
ALLOW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "local-gate-allow.tsv")
ALLOW_SHA = "ac31f13dde3d3d2547a5d821b3180850e7fbbd1483e825af93308d117482c641"
ALLOW_COLS = ["path", "line", "blob", "line_sha256", "text"]


def git(repo, args):
    env = dict((k, v) for k, v in os.environ.items() if not k.startswith(("GIT_", "SLURM_")))
    env.update({"LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"})
    r = subprocess.run([GIT, "-C", repo] + args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, env=env, timeout=900)
    return r.returncode, r.stdout, r.stderr


def refuse(rc, msg):
    print("LOCAL GATE REFUSED: %s" % msg)
    sys.exit(rc)


def load_allow():
    raw = open(ALLOW, "rb").read()
    if hashlib.sha256(raw).hexdigest() != ALLOW_SHA:
        refuse(3, "%s is not %s" % (ALLOW, ALLOW_SHA))
    lines = raw.decode("utf-8").splitlines()
    if not lines or lines[0].split("\t") != ALLOW_COLS:
        refuse(3, "%s header is not %s" % (ALLOW, ALLOW_COLS))
    rows = set()
    for l in lines[1:]:
        c = l.split("\t")
        if len(c) != 5 or not re.fullmatch(r"[0-9]+", c[1]) or not re.fullmatch(r"[0-9a-f]{40}", c[2]) \
                or not re.fullmatch(r"[0-9a-f]{64}", c[3]):
            refuse(3, "bad row in %s: %r" % (ALLOW, l[:200]))
        rows.add((c[0], c[1], c[2], c[3]))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    a = ap.parse_args()
    allow = load_allow()
    rc, top, err = git(a.repo, ["rev-parse", "--show-toplevel"])
    if rc or os.path.realpath(top.strip()) != os.path.realpath(a.repo):
        refuse(3, "%s is not the top of a git checkout: %s" % (a.repo, err.strip()))
    rc, _, err = git(a.repo, ["fetch", "-q", "origin"])
    if rc:
        refuse(3, "git fetch origin failed: %s" % err.strip())
    rc, head, err = git(a.repo, ["rev-parse", "--verify", "-q", "refs/remotes/origin/main"])
    if rc:
        refuse(3, "no origin/main")
    files = set()
    for extra in ([], ["-m", "--first-parent"]):
        rc, out, err = git(a.repo, ["log", "--since=" + SINCE, "--format=", "--name-only"] + extra + ["refs/remotes/origin/main", "--"] + SCOPE)
        if rc:
            refuse(3, "git log failed: %s" % err.strip())
        files |= set(f for f in out.splitlines() if f)
    rc, live, err = git(a.repo, ["ls-tree", "-r", "--name-only", "refs/remotes/origin/main", "--"] + SCOPE)
    if rc:
        refuse(3, "git ls-tree failed: %s" % err.strip())
    live = set(live.splitlines())
    changed = sorted(f for f in files if f in live)
    excluded = set(f for f in changed if f.startswith(EXCLUDE_DIR) or EXCLUDE_COMPONENT.search(f))
    print("local gate: origin/main %s; %d file(s) under %s changed since %s, %d on origin/main, %d excluded (%s, tests, "
          "stand-ins, mutation runners)" % (head.strip(), len(files), "/".join(SCOPE), SINCE, len(changed), len(excluded), EXCLUDE_DIR))
    if not changed:
        print("LOCAL GATE OK: no changed file to scan")
        return 0
    rc, out, err = git(a.repo, ["grep", "-n", "-I", "-E", PATTERN, "refs/remotes/origin/main", "--"] + [":(literal)" + f for f in changed])
    if rc not in (0, 1):
        refuse(3, "git grep failed (rc %d): %s" % (rc, err.strip()))
    hits = []
    blobs = {}
    for l in out.splitlines():
        h = l.replace("refs/remotes/origin/main:", "origin/main:", 1)
        path, num, text = h.split(":", 3)[1:]
        if path in excluded:
            print("  EXCLUDED %s" % h[:300])
            continue
        if path not in blobs:
            rc, b, err = git(a.repo, ["rev-parse", "--verify", "-q", "refs/remotes/origin/main:" + path])
            if rc:
                refuse(3, "no blob for %s at origin/main" % path)
            blobs[path] = b.strip()
        if (path, num, blobs[path], hashlib.sha256(text.encode("utf-8")).hexdigest()) in allow:
            print("  ALLOWED %s" % h[:300])
        else:
            print("  HIT %s" % h[:300])
            hits.append(h)
    if hits:
        refuse(2, "%d line(s) in recently changed files name a shared/borrowing clone; first: %s" % (len(hits), hits[0][:300]))
    print("LOCAL GATE OK: 0 hits outside the excluded files and the reviewed rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
