#!/usr/bin/env python3
"""F0 rows 1-4: the producer commit per producer group, from the references' own code records (eav139, 2026-12-13).

    python3 -I resolve_producers.py --repo <checkout> --ref origin/main --postfetch <committed postfetch OUT> [--out F]

--postfetch takes the committed OUT's s.out as it is (the login transcript: the f0_gates.py JSON block between the
one line starting "table " and the one line starting "postfetch rc=") or that block alone.

No committed record names the commit each F0 row was produced at, and the wrapper's code guard
(ens_capture.code_guard) checks the producer checkout against the reference meta's code_sha256 before any unfold.
So this reads the code_sha256 that f0_gates.py postfetch printed for every staged reference (the OUT is committed
unread first, then read), requires all 222 rows (EXPECTED per producer group, each name once), one code record per
producer group (every member of a group must carry the same WHOLE one; a group is its class, except a class SPLITS
divides into declared groups by member name, the rest of the class its last group),
and finds the first-parent commits of --ref at which, for every 64-hex entry, exactly one tracked file has that
basename (code_guard's rule) and its bytes hash to the digest. The answer is the EARLIEST such commit and the whole
contiguous run of commits from it that verify whole (n_nominated counts the intervals' candidates); an empty
intersection is REFUSED (the row cannot reproduce from this history: the director first).
The result (f0-producers/2: each group's class, members, commit and interval) goes into the table's producer_commit
and each member's pkey by a new generator run, which is a new M."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f0_gates  # noqa: E402  the ONE declaration of the producer groups (read 1 of 7aef9bc9, finding 1)

HEX64 = re.compile(r"[0-9a-f]{64}")
# DIR-RULING-F0R4-TWO-PRODUCERS-1217: f0r4 splits into the groups f0_gates.SPLITS declares, each held to the whole-
# record rule; every one ran --no-nuisance, where the two versions' code paths agree (F0-SCOPE). Two records inside
# one group still refuse.
SPLITS = f0_gates.SPLITS
EXPECTED = f0_gates.GROUP_N   # the 222 references per group
PKEY = f0_gates.PKEY


class Refused(Exception):
    pass


class NoFirstParent(Refused):
    """No first-parent commit of --ref holds the whole record: the only case the ancestor fallback may run."""


def need(cond, msg):
    if not cond:
        raise Refused(msg)


def git(repo, *a, binary=False):
    r = subprocess.run(["git", "-C", repo, *a], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    need(r.returncode == 0, f"git {' '.join(a)[:80]} failed: {r.stderr.decode(errors='replace')[:200]}")
    return r.stdout if binary else r.stdout.decode("utf-8", "surrogateescape")


HEADER = re.compile(r"@([0-9a-f]{40})")


def log_paths(repo, *a):
    """[(commit, path)] from `git log -z --format=@%H --name-only <a>`: NUL-delimited, so no path is quoted (read 1
    of 7aef9bc9, finding 5); each commit's header token is followed by its paths, the first one after a newline."""
    out, cur, after = [], None, False
    for tok in git(repo, "log", "-z", "--format=@%H", "--name-only", *a).split("\0"):
        h = HEADER.fullmatch(tok.strip("\n"))
        if h and not after:
            cur, after = h.group(1), True
            continue
        p = tok[1:] if after and tok.startswith("\n") else tok
        after = False
        if p and cur:
            out.append((cur, p))
    return out


def tree_paths(repo, commit):
    """Every tracked path at commit, NUL-delimited (never quoted)."""
    return [p for p in git(repo, "ls-tree", "-r", "-z", "--name-only", commit).split("\0") if p]


def pkey(cls, name, splits=SPLITS):
    """The member's producer group (f0_gates.group_of over splits)."""
    try:
        return f0_gates.group_of(cls, name, splits)
    except f0_gates.Refused as e:
        raise Refused(str(e)) from None


def postfetch_lines(text):
    """The f0_gates.py JSON block: the whole text if it is that block, else the lines strictly between the ONE line
    starting "table " and the ONE line starting "postfetch rc=" of the committed login transcript (read 1 of
    7aef9bc9, finding 6)."""
    lines = text.splitlines()
    first = next((ln for ln in lines if ln.strip()), "")
    if first.startswith("{"):
        return lines
    a = [i for i, ln in enumerate(lines) if ln.startswith("table ")]
    b = [i for i, ln in enumerate(lines) if ln.startswith("postfetch rc=")]
    need(len(a) == 1 and len(b) == 1 and a[0] < b[0], "the postfetch transcript does not hold ONE f0_gates.py block "
         f"(lines starting 'table ': {len(a)}, 'postfetch rc=': {len(b)})")
    need(lines[b[0]] == "postfetch rc=0", f"the transcript's {lines[b[0]]!r} is not postfetch rc=0")
    return lines[a[0] + 1:b[0]]


def class_records(lines, expected=EXPECTED, splits=SPLITS, members=None):
    """{producer group: file digests} from postfetch JSON lines. The LAST line is the PASS verdict and counts the rows;
    every row passed; every member of a group carries the same WHOLE code record (non-digest entries included). When
    members is a dict it gets {group: [names]}."""
    rows = [json.loads(ln) for ln in lines if ln.strip()]
    need(rows and "postfetch" in rows[-1], "the postfetch OUT does not end with its verdict line")
    v = rows.pop()
    need(v["postfetch"] == "PASS", f"the postfetch OUT is {v['postfetch']}, not PASS")
    need(rows and v.get("n") == len(rows) and v.get("failed") == 0, "the verdict line does not count these rows")
    recs, whole, names = {}, {}, set()
    for row in rows:
        need(isinstance(row, dict) and "postfetch" not in row, "two verdict lines, or a row that is not an object")
        need(isinstance(row.get("class"), str) and isinstance(row.get("name"), str), "a row without its class or name")
        need(row.get("name") not in names, f"{row.get('name')} appears twice")
        names.add(row.get("name"))
        need(row.get("pass") is True, f"{row.get('name')}: the row did not pass")
        cs = row.get("code_sha256")
        need(isinstance(cs, dict), f"{row.get('name')}: no code_sha256")
        files = {k: v for k, v in cs.items() if isinstance(v, str) and HEX64.fullmatch(v)}
        need(files, f"{row.get('name')}: code_sha256 holds no file digest")
        k = pkey(row["class"], row["name"], splits)
        need(PKEY.fullmatch(k) and PKEY.fullmatch(k).group(1) == row["class"], f"{row['name']}: group {k!r}")
        prev = whole.setdefault(k, cs)
        need(prev == cs, f"{k}: members carry different code records ({row['name']})")
        recs[k] = files
        if members is not None:
            members.setdefault(k, []).append(row["name"])
    count = {}
    for row in rows:
        k = pkey(row["class"], row["name"], splits)
        count[k] = count.get(k, 0) + 1
    need(count == expected, f"the rows per class are {count}, not {expected}")
    return recs


def history(repo, ref):
    return list(reversed(git(repo, "rev-list", "--first-parent", ref).split()))   # oldest first


_CHANGES = {}


def changes(repo, ref, base):
    k = (repo, ref, base)
    if k not in _CHANGES:
        _CHANGES[k] = _changes(repo, ref, base)
    return _CHANGES[k]


def _changes(repo, ref, base):
    """[(commit, path)] for every first-parent commit of ref that changed a file named base, newest first."""
    return [(c, p) for c, p in log_paths(repo, "--first-parent", "-m", "--no-renames", ref, "--", f"*/{base}", base)
            if p.rsplit("/", 1)[-1] == base]


def intervals(repo, ref, idx, base, want):
    """Index ranges [a, b) of the first-parent history during which SOME file named base hashes to want."""
    by_path = {}
    for c, p in changes(repo, ref, base):
        by_path.setdefault(p, []).append(c)
    rng = []
    for p, cs in by_path.items():
        cs = sorted({c for c in cs if c in idx}, key=idx.get)
        for i, c in enumerate(cs):
            r = subprocess.run(["git", "-C", repo, "show", f"{c}:{p}"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if r.returncode == 0 and hashlib.sha256(r.stdout).hexdigest() == want:
                rng.append((idx[c], idx[cs[i + 1]] if i + 1 < len(cs) else len(idx)))
    return rng


def resolve_first_parent(repo, ref, files):
    hist = history(repo, ref)
    idx = {c: i for i, c in enumerate(hist)}
    ok = None
    for key, want in sorted(files.items()):
        base = key.rsplit(":", 1)[-1].rsplit("/", 1)[-1]
        s = set()
        for a, b in intervals(repo, ref, idx, base, want):
            s.update(range(a, b))
        if not s:
            raise NoFirstParent(f"{key}: no first-parent commit of {ref} has a file {base} at {want[:8]}")
        ok = s if ok is None else ok & s
        if not ok:
            raise NoFirstParent(f"no first-parent commit of {ref} has all the files at their digests (stopped at {key})")
    for i in sorted(ok):                                  # the intervals only nominate; this commit is checked whole
        if verify(repo, hist[i], files):
            first = i
            break
    else:
        raise NoFirstParent("no nominated commit has exactly one tracked file per basename, each at its digest")
    # verify()'s verdict can change only at a commit that touches a file with one of the basenames (git log
    # --no-renames lists adds, deletes and edits), so the run from `first` ends just before the first such commit
    # that fails whole.
    brk = sorted({idx[c] for key in files for c, _ in changes(repo, ref, base_of(key)) if c in idx})
    last = len(hist) - 1
    for b in [b for b in brk if b > first]:
        if not verify(repo, hist[b], files):
            last = b - 1
            break
    return {"producer_commit": hist[first], "interval": [hist[first], hist[last]], "n_commits": last - first + 1,
            "n_nominated": len(ok), "files": files, "lineage": "first-parent"}


def resolve(repo, ref, files):
    """The first-parent answer; only when no first-parent commit holds the whole record, the ancestor fallback
    (DIR-RULING-F0-RESOLVER-LINEAGE-1217)."""
    try:
        return resolve_first_parent(repo, ref, files)
    except NoFirstParent as e:
        return resolve_ancestor(repo, ref, files, str(e))


def is_ancestor(repo, a, b):
    r = subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor", a, b], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE)
    need(r.returncode in (0, 1), f"git merge-base --is-ancestor {a[:8]} {b[:8]} failed: {r.stderr.decode()[:200]}")
    return r.returncode == 0


def resolve_ancestor(repo, ref, files, why):
    """DIR-RULING-F0-RESOLVER-LINEAGE-1217: a record no first-parent commit holds may come from a merged branch. The
    candidates are the ancestors of --ref off its first-parent line that change a file with one of the record's
    basenames (git log -m --full-history --no-renames over all ancestors, NUL-delimited); each is checked WHOLE
    (verify). The producer is the earliest that verifies; the merge that brought it in is the oldest first-parent commit
    it is an ancestor of (found by git merge-base, never typed), which must have exactly two parents with the producer
    behind the second only; the interval is the run of commits from it on the second parent's first-parent line that
    verify whole. STOP when the producer is not on that line (e.g. behind a nested merge), when the line verifies again
    after a commit that fails (two disjoint intervals), or when any verifying candidate lies outside the interval:
    ambiguity refuses."""
    hist = history(repo, ref)
    fp = set(hist)
    touch = set()
    for key in files:
        base = base_of(key)
        # --full-history: no history simplification, so a merged branch whose merge leaves the path as its first
        # parent had it is still listed (read 1 of 7aef9bc9, finding 3); -m: each merge's diff against every parent
        for c, p in log_paths(repo, "-m", "--full-history", "--no-renames", ref, "--", f"*/{base}", base):
            if p.rsplit("/", 1)[-1] == base:
                touch.add(c)
    cand = sorted(touch - fp)
    ok = [c for c in cand if verify(repo, c, files)]
    need(ok, f"no ancestor of {ref} holds the whole record either ({why})")
    order = {c: i for i, c in enumerate(git(repo, "rev-list", "--topo-order", "--reverse", ref).split())}
    ok.sort(key=order.get)
    first = ok[0]
    lo, hi = 0, len(hist) - 1                            # first-parent containment is monotone: bisect for the merge
    need(is_ancestor(repo, first, hist[hi]), f"{first[:8]} is not an ancestor of {ref}")
    while lo < hi:
        mid = (lo + hi) // 2
        if is_ancestor(repo, first, hist[mid]):
            hi = mid
        else:
            lo = mid + 1
    merge = hist[lo]
    parents = git(repo, "rev-list", "--parents", "-n", "1", merge).split()[1:]
    need(len(parents) == 2, f"{merge[:8]} brings {first[:8]} in with {len(parents)} parents, not a two-parent merge")
    need(is_ancestor(repo, first, parents[1]) and not is_ancestor(repo, first, parents[0]),
         f"{first[:8]} does not reach merge {merge[:8]} through its second parent alone")
    # the side line is the second parent's WHOLE first-parent history; the producer must be on it (a producer behind
    # a nested merge is not; read 1 of 7aef9bc9, finding 4), and the interval runs from it along that line
    line = git(repo, "rev-list", "--first-parent", "--reverse", parents[1]).split()
    need(first in line, f"{first[:8]} is not on the first-parent line of {parents[1][:8]} (merge {merge[:8]})")
    chain = line[line.index(first):]
    states = [verify(repo, c, files) for c in chain]
    n = states.index(False) if False in states else len(states)
    need(True not in states[n:], f"the record verifies on two disjoint intervals of {merge[:8]}'s branch line")
    run = set(chain[:n])
    stray = [c for c in ok if c not in run]
    need(not stray, f"the record also verifies at {(stray or [''])[0][:8]}, outside {first[:8]}'s interval: ambiguous")
    return {"producer_commit": first, "interval": [first, chain[n - 1]], "n_commits": n, "n_nominated": len(cand),
            "files": files, "lineage": "second-parent", "merge": merge, "first_parent": why}


def base_of(key):
    return key.rsplit(":", 1)[-1].rsplit("/", 1)[-1]


def verify(repo, commit, files):
    """code_guard at one commit: for every digest, exactly one tracked file has that basename and hashes to it."""
    paths = tree_paths(repo, commit)
    for key, want in files.items():
        base = key.rsplit(":", 1)[-1].rsplit("/", 1)[-1]
        hits = [p for p in paths if p.rsplit("/", 1)[-1] == base]
        if len(hits) != 1 or hashlib.sha256(git(repo, "show", f"{commit}:{hits[0]}", binary=True)).hexdigest() != want:
            return False
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--ref", default="origin/main")
    ap.add_argument("--postfetch", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    try:
        members = {}
        with open(a.postfetch, encoding="utf-8") as fh:
            recs = class_records(postfetch_lines(fh.read()), members=members)
        res = {k: dict(resolve(a.repo, a.ref, f), **{"class": PKEY.fullmatch(k).group(1), "members": sorted(members[k])})
               for k, f in sorted(recs.items())}
    except (Refused, f0_gates.Refused, OSError, ValueError, KeyError, TypeError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    text = json.dumps({"schema": "f0-producers/2", "ref": a.ref, "rule": "DIR-RULING-F0R4-TWO-PRODUCERS-1217",
                       "groups": res}, indent=1, sort_keys=True) + "\n"
    if a.out:
        with open(a.out, "x", encoding="utf-8") as fh:
            fh.write(text)
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
