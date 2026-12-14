#!/usr/bin/env python3
"""F0 rows 1-4: the producer commit per class, from the references' own code records (eav139, 2026-12-13).

    python3 -I resolve_producers.py --repo <checkout> --ref origin/main --postfetch <committed postfetch OUT> [--out F]

No committed record names the commit each F0 row was produced at, and the wrapper's code guard
(ens_capture.code_guard) checks the producer checkout against the reference meta's code_sha256 before any unfold.
So this reads the code_sha256 that f0_gates.py postfetch printed for every staged reference (the OUT is committed
unread first, then read), requires all 222 rows (EXPECTED per class, each name once), one code record per class (every member of a class must carry the same one),
and finds the first-parent commits of --ref at which, for every 64-hex entry, exactly one tracked file has that
basename (code_guard's rule) and its bytes hash to the digest. The answer is the EARLIEST such commit and the whole
contiguous run of commits from it that verify whole (n_nominated counts the intervals' candidates); an empty
intersection is REFUSED (the row cannot reproduce from this history: the director first).
The result goes into the table's producer_commit by a new generator run, which is a new M."""
import argparse
import hashlib
import json
import re
import subprocess
import sys

HEX64 = re.compile(r"[0-9a-f]{64}")
EXPECTED = {"f0r1": 120, "f0r2": 20, "f0r3": 2, "f0r4": 80}      # the 222 references (f0_gates.CLASSES)


class Refused(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise Refused(msg)


def git(repo, *a, binary=False):
    r = subprocess.run(["git", "-C", repo, *a], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    need(r.returncode == 0, f"git {' '.join(a)[:80]} failed: {r.stderr.decode()[:200]}")
    return r.stdout if binary else r.stdout.decode()


def class_records(lines, expected=EXPECTED):
    """{class: file digests} from postfetch JSON lines. The LAST line is the PASS verdict and counts the rows; every
    row passed; every member of a class carries the same WHOLE code record (non-digest entries included)."""
    rows = [json.loads(ln) for ln in lines if ln.strip()]
    need(rows and "postfetch" in rows[-1], "the postfetch OUT does not end with its verdict line")
    v = rows.pop()
    need(v["postfetch"] == "PASS", f"the postfetch OUT is {v['postfetch']}, not PASS")
    need(rows and v.get("n") == len(rows) and v.get("failed") == 0, "the verdict line does not count these rows")
    recs, whole, names = {}, {}, set()
    for row in rows:
        need("postfetch" not in row, "two verdict lines")
        need(row.get("name") not in names, f"{row.get('name')} appears twice")
        names.add(row.get("name"))
        need(row.get("pass") is True, f"{row.get('name')}: the row did not pass")
        cs = row.get("code_sha256")
        need(isinstance(cs, dict), f"{row.get('name')}: no code_sha256")
        files = {k: v for k, v in cs.items() if isinstance(v, str) and HEX64.fullmatch(v)}
        need(files, f"{row.get('name')}: code_sha256 holds no file digest")
        prev = whole.setdefault(row["class"], cs)
        need(prev == cs, f"{row['class']}: members carry different code records ({row['name']})")
        recs[row["class"]] = files
    count = {c: sum(r.get("class") == c for r in rows) for c in set(r.get("class") for r in rows)}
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
    out, cur = [], None
    for ln in git(repo, "log", "--first-parent", "-m", "--no-renames", "--format=@%H", "--name-only", ref, "--",
                  f"*/{base}", base).splitlines():
        if ln.startswith("@"):
            cur = ln[1:]
        elif ln.strip() and cur and ln.rsplit("/", 1)[-1] == base:
            out.append((cur, ln))
    return out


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


def resolve(repo, ref, files):
    hist = history(repo, ref)
    idx = {c: i for i, c in enumerate(hist)}
    ok = None
    for key, want in sorted(files.items()):
        base = key.rsplit(":", 1)[-1].rsplit("/", 1)[-1]
        s = set()
        for a, b in intervals(repo, ref, idx, base, want):
            s.update(range(a, b))
        need(s, f"{key}: no first-parent commit of {ref} has a file {base} at {want[:8]}")
        ok = s if ok is None else ok & s
        need(ok, f"no first-parent commit of {ref} has all the files at their digests (stopped at {key})")
    for i in sorted(ok):                                  # the intervals only nominate; this commit is checked whole
        if verify(repo, hist[i], files):
            first = i
            break
    else:
        raise Refused("no nominated commit has exactly one tracked file per basename, each at its digest")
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
            "n_nominated": len(ok), "files": files}


def base_of(key):
    return key.rsplit(":", 1)[-1].rsplit("/", 1)[-1]


def verify(repo, commit, files):
    """code_guard at one commit: for every digest, exactly one tracked file has that basename and hashes to it."""
    paths = git(repo, "ls-tree", "-r", "--name-only", commit).splitlines()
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
        with open(a.postfetch, encoding="utf-8") as fh:
            recs = class_records(fh.read().splitlines())
        res = {c: resolve(a.repo, a.ref, f) for c, f in sorted(recs.items())}
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    text = json.dumps({"schema": "f0-producers/1", "ref": a.ref, "classes": res}, indent=1, sort_keys=True) + "\n"
    if a.out:
        with open(a.out, "x", encoding="utf-8") as fh:
            fh.write(text)
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
