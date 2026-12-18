#!/usr/bin/python3 -I -B
"""Laptop half of the pscratch cleanup dry run: final verdicts from the fetched probe.json.

  finalize.py --probe OUTDIR/probe.json --tsv delete-candidates-slice-20261217.tsv --repo <laptop clone> --out NEWDIR

1. Checks probe.json against the pinned TSV (sha, every n/run/kind/path in order). Fails closed on any mismatch.
2. Runs `git -C <repo> fetch origin` ONCE (the only network step; fails closed on rc != 0).
3. For each HEAD and local ref sha (refs/heads, refs/stash) from the probe: the commit is "on origin" if it exists in
   the laptop repo and some refs/remotes/origin/* contains it (for-each-ref --contains).
4. Verdicts: the probe's EXCLUDED and NEEDS-OWNER stand. SAFE-PENDING-ORIGIN becomes EXCLUDED ("HEAD not on origin")
   if the HEAD is not on origin, NEEDS-OWNER if any local branch or stash is not on origin, else SAFE.
   DURABLE HEAD (D01, 2026-12-12): a SAFE root's HEAD must also be an ancestor of origin/main or of a pushed tag
   refs/tags/evidence/* (listed by `git ls-remote --tags origin 'evidence/*'`, peeled, checked with
   merge-base --is-ancestor; a tag commit missing locally counts as not durable). Otherwise NEEDS-OWNER, "HEAD only on
   a branch that may be deleted".
5. Reverse borrow pass (reverse_pass): a SAFE root that another candidate root borrows from (that root's
   objects/info/alternates or commondir points into it, or its .git file's gitdir does) becomes NEEDS-OWNER
   ("alternates target of <borrower> (kept)") unless every such borrower is SAFE too; repeated until nothing moves.
   It uses what the probe recorded: outside-the-root alternates/commondir targets (in the EXCLUDED reasons) and
   gitdir. The probe does not read objects/info/http-alternates, and the 251 listing roots that are not candidates
   were not probed, so the deleter's live borrowed-by gate stays the binding check.
Writes dryrun.tsv, dryrun.json and summary.txt into NEWDIR. Read-only except the fetch.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

TSV_SHA = "5012b10300b41cae1f5ab9705c964d01033908e12109b12df0eb6b2428f4f547"
HEADER = ["n", "run", "kind", "inodes", "bytes_GiB", "newest_mtime", "path"]
VERDICTS = ("SAFE", "NEEDS-OWNER", "EXCLUDED")


def die(msg):
    print("FINALIZE REFUSED: %s" % msg)
    sys.exit(2)


def git_env():
    env = dict((k, v) for k, v in os.environ.items() if not k.startswith(("GIT_", "SLURM_")))
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def git(repo, args):
    p = subprocess.run(["git", "-C", repo] + args, env=git_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, timeout=900)
    return p.returncode, p.stdout, p.stderr.strip()


def on_origin(repo, sha, cache):
    if sha in cache:
        return cache[sha]
    res = None
    if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
        rc, _, _ = git(repo, ["cat-file", "-e", sha + "^{commit}"])
        if rc == 0:
            rc, out, err = git(repo, ["for-each-ref", "--contains", sha, "--count=1", "--format=%(refname)",
                                      "refs/remotes/origin"])
            if rc != 0:
                die("for-each-ref --contains %s failed: %s" % (sha, err))
            res = out.strip() or None
    cache[sha] = res
    return res


BORROW = re.compile(r"^\.git/(objects/info/alternates|commondir) points outside the root: (/.+)$")


def is_under(p, q):
    return p == q or p.startswith(q + "/")


def borrow_targets(f):
    """(kind, target path) pairs a root's own record names outside itself."""
    out = []
    for r in f.get("reasons") or []:
        m = BORROW.match(r)
        if m:
            out.append(("alternates" if m.group(1).startswith("objects") else "commondir", m.group(2)))
    if f.get("gitdir"):
        out.append(("gitdir", f["gitdir"]))
    return out


def reverse_pass(out):
    """SAFE roots that a kept (non-SAFE) root borrows from become NEEDS-OWNER; repeated to a fixed point."""
    moved = []
    while True:
        step = []
        for d in out:
            if d["verdict"] != "SAFE":
                continue
            kept = [(k, b["path"]) for b in out if b is not d and b["verdict"] != "SAFE"
                    for k, t in borrow_targets(b) if is_under(t, d["path"])]
            if kept:
                step.append((d, kept))
        if not step:
            return moved
        for d, kept in step:
            d["verdict"] = "NEEDS-OWNER"
            d["reasons"] = ["%s target of %s (kept)" % (k, b) for k, b in kept]
            moved.append(d["path"])


def evidence_tags(repo):
    """(name, commit) of every pushed refs/tags/evidence/* on origin, peeled; fails closed if ls-remote fails."""
    rc, out, err = git(repo, ["ls-remote", "--tags", "origin", "evidence/*"])
    if rc != 0:
        die("git ls-remote --tags origin failed: %s" % err)
    tags = {}
    for line in out.splitlines():
        sha_, ref = line.split("\t", 1)
        if not ref.startswith("refs/tags/evidence/"):
            continue
        if ref.endswith("^{}"):
            tags[ref[:-3]] = sha_
        else:
            tags.setdefault(ref, sha_)
    return sorted(tags.items())


def durable(repo, sha, tags, cache):
    """origin/main or refs/tags/evidence/<x> if sha is an ancestor of it, else None."""
    if sha in cache:
        return cache[sha]
    res = None
    for name, tip in [("origin/main", "refs/remotes/origin/main")] + tags:
        rc, _, _ = git(repo, ["merge-base", "--is-ancestor", sha, tip])
        if rc == 0:
            res = name
            break
    cache[sha] = res
    return res


def main():
    ap = argparse.ArgumentParser()
    for x in ("--probe", "--tsv", "--repo", "--out"):
        ap.add_argument(x, required=True)
    a = ap.parse_args()
    raw = open(a.tsv, "rb").read()
    if hashlib.sha256(raw).hexdigest() != TSV_SHA:
        die("TSV is not the pinned %s" % TSV_SHA)
    rows = [dict(zip(HEADER, l.split("\t"))) for l in raw.decode().splitlines()[1:]]
    P = json.load(open(a.probe))
    recs = P["roots"]
    if P["meta"].get("tsv_sha256") != TSV_SHA or len(recs) != len(rows) or any(
            (str(r["n"]), r["run"], r["kind"], r["path"]) != (t["n"], t["run"], t["kind"], t["path"])
            for r, t in zip(recs, rows)):
        die("probe.json does not match the pinned TSV row for row")
    if os.path.lexists(a.out):
        die("out %s exists" % a.out)
    rc, _, err = git(a.repo, ["fetch", "origin"])
    if rc != 0:
        die("git fetch origin failed: %s" % err)
    rc, origin_head, _ = git(a.repo, ["rev-parse", "--verify", "-q", "refs/remotes/origin/main"])
    tags = evidence_tags(a.repo)
    cache, dcache, out = {}, {}, []
    for r in recs:
        f = dict(r)
        v, reasons = r["verdict"], list(r["reasons"])
        if v == "SAFE-PENDING-ORIGIN" or r.get("head"):
            ref = on_origin(a.repo, r.get("head", ""), cache)
            f["head_on_origin"] = ref
            stray = [name for sha, name in r.get("local_refs", []) if on_origin(a.repo, sha, cache) is None]
            f["local_refs_not_on_origin"] = stray
            if v == "SAFE-PENDING-ORIGIN":
                if ref is None:
                    v, reasons = "EXCLUDED", ["HEAD not on origin"]
                elif stray:
                    v, reasons = "NEEDS-OWNER", ["%d local ref(s) not on origin: %s" % (len(stray), ", ".join(stray[:5]))]
                else:
                    f["head_durable"] = durable(a.repo, r["head"], tags, dcache)
                    if f["head_durable"] is None:
                        v, reasons = "NEEDS-OWNER", ["HEAD only on a branch that may be deleted"]
                    else:
                        v, reasons = "SAFE", ["clean; HEAD on %s; durable via %s" % (ref, f["head_durable"])]
        if v not in VERDICTS:
            die("root %s ended with verdict %s" % (r["path"], v))
        f["verdict"], f["reasons"] = v, reasons
        out.append(f)
    moved = reverse_pass(out)
    os.mkdir(a.out)
    cols = ["n", "verdict", "owner", "kind", "git_type", "path", "reasons", "head", "branch", "head_on_origin",
            "changed", "untracked", "ignored", "untracked_not_allowlisted", "ignored_not_allowlisted", "gitdir",
            "main_repo", "remote_urls", "listing_inodes", "listing_GiB"]
    with open(os.path.join(a.out, "dryrun.tsv"), "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for f in out:
            fh.write("\t".join("; ".join(f.get(c) or []) if c in ("reasons", "remote_urls") else
                               ("" if f.get(c) is None else str(f.get(c))) for c in cols) + "\n")
    with open(os.path.join(a.out, "dryrun.json"), "w") as fh:
        json.dump({"probe_meta": P["meta"], "origin_main": origin_head.strip(), "evidence_tags": tags, "roots": out}, fh, indent=1,
                  sort_keys=True)
    with open(os.path.join(a.out, "summary.txt"), "w") as fh:
        fh.write("pscratch cleanup dry run: %d roots; probe %s on %s, %s s, timed_out %s; origin/main %s\n"
                 % (len(out), P["meta"]["start_utc"], P["meta"]["host"], P["meta"]["duration_s"],
                    P["meta"]["timed_out"], origin_head.strip()))
        for v in VERDICTS:
            sel = [f for f in out if f["verdict"] == v]
            gib = sum(float(f["listing_GiB"]) for f in sel)
            inodes = sum(int(f["listing_inodes"]) for f in sel)
            kinds = {}
            for f in sel:
                kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
            fh.write("%-11s %3d roots  %8.2f GiB  %8d inodes  %s\n" % (v, len(sel), gib, inodes, kinds))
        reasons = {}
        for f in out:
            if f["verdict"] != "SAFE":
                k = (f["verdict"], re.sub(r"\d+", "N", f["reasons"][0]) if f["reasons"] else "-")
                reasons[k] = reasons.get(k, 0) + 1
        urls = {}
        for f in out:
            if f["reasons"] == ["HEAD not on origin"]:
                for u in f.get("remote_urls") or ["(no remote url)"]:
                    urls[u] = urls.get(u, 0) + 1
        fh.write("HEAD not on origin, by the root's own remote url (a root cloned from another repo can never be on this "
                 "repo's origin):\n")
        for u, n in sorted(urls.items(), key=lambda x: (-x[1], x[0])):
            fh.write("  %4d  %s\n" % (n, u))
        fh.write("reasons (first reason per root, digits as N):\n")
        for (v, k), n in sorted(reasons.items(), key=lambda x: (-x[1], x[0])):
            fh.write("  %4d  %-11s %s\n" % (n, v, k))
    print("reverse borrow pass: %d SAFE root(s) moved to NEEDS-OWNER %s" % (len(moved), moved))
    print("FINALIZE OK: %s %s" % (a.out, dict((v, sum(1 for f in out if f["verdict"] == v)) for v in VERDICTS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
