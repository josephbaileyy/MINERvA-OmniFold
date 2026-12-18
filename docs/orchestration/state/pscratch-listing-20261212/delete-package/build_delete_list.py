#!/usr/bin/python3 -I -B
"""Laptop: build the pscratch delete list from the finalized dry run, the hold file, the allow file and the listing.
Re-runnable: an objection is one more hold-roots.tsv row, then a re-run (the deleter re-pins the new list's sha).

  build_delete_list.py --final FINAL/dryrun.json[.txt] --listing LISTING/listing.json --hold hold-roots.tsv \
      --allow allow-pinned.tsv --prot prot.txt --repo <laptop clone> --out NEWDIR

Delete set = the final SAFE roots, minus every hold-roots.tsv path, minus any root whose HEAD is not durable.
  - DURABLE HEAD (D01, also in finalize.py): the HEAD must be an ancestor of origin/main or of a pushed tag
    refs/tags/evidence/* (git ls-remote --tags origin 'evidence/*', peeled; merge-base --is-ancestor). A root that
    fails is left out and reported NEEDS-OWNER, "HEAD only on a branch that may be deleted".
  - PINNED INPUTS (a report plus explicit allow rows): every path under ROOT pinned in ANY origin/main
    docs/**/inputs-sha256.txt that lies inside a SAFE root (or a pinned dir that contains one) is printed. A hit in a
    delete root REFUSES the build unless allow-pinned.tsv has a row for exactly that root (path, basis, ruling); the
    basis goes into the delete list and the deleter's receipt line for that root. An allow row for a root that is not
    in the delete set, or that no pin or mention hits, refuses too (a stale allow must be removed).
  - RECENT MENTIONS (D01, same class): a delete root's path, followed by "/" or any non-path character (end of line,
    a quote, a backtick, a space, a tab, trailing dots; not [A-Za-z0-9._@+-], so no lookalike), in any
    origin/main file changed since MENTION_SINCE (git log --name-only, plus -m --first-parent), except under EXCLUDE_DIR
    and any MANIFEST.tsv, refuses the build unless allow-pinned.tsv has a row for that root. Held roots print as HELD.
Refuses (exit 2) also when an input is malformed (N_FINAL final roots; hold header + 4 fields + verdict KEEP|NEEDS-OWNER +
a candidate path, no duplicate; allow header + 3 fields; 573 listing roots; prot.txt the pinned 36 lines) or when a
delete root is not a clean path under ROOT, does not have a .git DIRECTORY (in the final record and the listing),
contains another listing root, or meets a protected path.
Writes delete-list.tsv (the per-root baseline the deleter re-checks), listing-roots.tsv (all 573 listing roots, for
the deleter's borrowed-by gate) and build-summary.txt. Read-only except one `git fetch origin` and the new dir.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

ROOT = "/pscratch/sd/j/josephrb"
PROT_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"
N_FINAL = 45   # round 3 (dry run 3, finalize 2e237767; was 322 for run 2 on 12-12)
N_LISTING = 573
HOLD_HEADER = ["path", "verdict", "reason", "source"]
ALLOW_HEADER = ["path", "basis", "ruling"]
HOLD_VERDICTS = ("KEEP", "NEEDS-OWNER")
KINDS = ("git-dir", "deploy")
PATH_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")
PIN_FILE = "inputs-sha256.txt"
MENTION_SINCE = "2026-12-01T00:00:00Z"
EXCLUDE_DIR = "docs/orchestration/state/pscratch-listing-20261212/"
PIN_PATH = re.compile(re.escape(ROOT) + r"(?:/[A-Za-z0-9._@+-]+)*(?![A-Za-z0-9._@+-])")
LIST_COLS = ["n", "kind", "path", "head", "branch", "changed", "untracked", "ignored", "root_mtime", "newest_mtime",
             "inodes", "GiB", "durable", "basis"]


def die(msg):
    print("BUILD REFUSED: %s" % msg)
    sys.exit(2)


def is_under(p, q):
    return p == q or p.startswith(q + "/")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(repo, args, check=True):
    env = dict((k, v) for k, v in os.environ.items() if not k.startswith(("GIT_", "SLURM_")))
    env.update({"GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"})
    p = subprocess.run(["git", "-C", repo] + args, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, timeout=900)
    if check and p.returncode != 0:
        die("git %s failed: %s" % (" ".join(args[:2]), p.stderr.strip()[:300]))
    return p.returncode, p.stdout


def evidence_tags(repo):
    tags = {}
    for line in git(repo, ["ls-remote", "--tags", "origin", "evidence/*"])[1].splitlines():
        h, ref = line.split("\t", 1)
        if not ref.startswith("refs/tags/evidence/"):
            continue
        if ref.endswith("^{}"):
            tags[ref[:-3]] = h
        else:
            tags.setdefault(ref, h)
    return sorted(tags.items())


def durable(repo, head, tags):
    for name, tip in [("origin/main", "refs/remotes/origin/main")] + tags:
        if git(repo, ["merge-base", "--is-ancestor", head, tip], check=False)[0] == 0:
            return name
    return None


def pinned_paths(repo):
    """(path, file:line) for every path under ROOT in every origin/main docs/**/inputs-sha256.txt."""
    files = [f for f in git(repo, ["ls-tree", "-r", "--name-only", "origin/main", "docs"])[1].splitlines()
             if f.endswith("/" + PIN_FILE)]
    hits = []
    for f in files:
        for i, line in enumerate(git(repo, ["show", "origin/main:" + f])[1].splitlines(), 1):
            for m in PIN_PATH.finditer(line):
                hits.append((m.group(0).rstrip("/"), "%s:%d" % (f, i)))
    return files, hits


def recent_mentions(repo, roots):
    """(root, file:line) for each mention of a root's exact path in an origin/main file changed since MENTION_SINCE,
    outside EXCLUDE_DIR and MANIFEST.tsv. A mention is a maximal path token ROOT/... (trailing dots dropped) that is the
    root or starts with root + "/"; so a lookalike (root + "x", root + "-y") is not one."""
    files = set()
    for extra in ([], ["-m", "--first-parent"]):     # commits since by commit time, and every first-parent step of main
        files |= set(f for f in git(repo, ["log", "--since=" + MENTION_SINCE, "--name-only", "--format="] + extra
                                    + ["origin/main"])[1].splitlines()
                     if f and not f.startswith(EXCLUDE_DIR) and os.path.basename(f) != "MANIFEST.tsv")
    if not roots:
        return files, []
    rc, out = git(repo, ["grep", "-l", "-I", "-F", "-e", ROOT + "/", "origin/main", "--", ".",
                         ":(exclude)" + EXCLUDE_DIR.rstrip("/"), ":(exclude,glob)**/MANIFEST.tsv"], check=False)
    if rc not in (0, 1):
        die("git grep -l for recent mentions failed (rc %d)" % rc)
    cand = sorted(set(l[len("origin/main:"):] for l in out.splitlines() if l.startswith("origin/main:")) & files)
    rset = set(roots)
    tok = re.compile(re.escape(ROOT) + r"(?:/[A-Za-z0-9._@+-]+)+")
    depth = ROOT.count("/") + 1
    hits = []
    for i in range(0, len(cand), 400):
        rc, out = git(repo, ["grep", "-n", "-I", "-F", "-e", ROOT + "/", "origin/main", "--"]
                      + [":(literal)" + f for f in cand[i:i + 400]], check=False)
        if rc not in (0, 1):
            die("git grep -n for recent mentions failed (rc %d)" % rc)
        for line in out.splitlines():
            if not line.startswith("origin/main:"):
                continue
            f, _, rest = line[len("origin/main:"):].partition(":")
            n, _, text = rest.partition(":")
            seen = set()
            for m in tok.finditer(text):
                parts = m.group(0).rstrip(".").split("/")
                for k in range(depth + 1, len(parts) + 1):
                    p = "/".join(parts[:k])
                    if p in rset and p not in seen:
                        seen.add(p)
                        hits.append((p, "%s:%s" % (f, n)))
    return files, hits


def table(raw, header, what):
    lines = raw.decode().splitlines()
    if not lines or lines[0].split("\t") != header:
        die("%s header is not %s" % (what, header))
    rows = {}
    for i, l in enumerate(lines[1:], 2):
        f = l.split("\t")
        if len(f) != len(header) or not all(x.strip() for x in f):
            die("%s line %d malformed: %r" % (what, i, l[:200]))
        if f[0] in rows:
            die("%s line %d: %s is listed twice" % (what, i, f[0]))
        rows[f[0]] = dict(zip(header, f))
    return rows


def main():
    ap = argparse.ArgumentParser()
    for x in ("--final", "--listing", "--hold", "--allow", "--prot", "--repo", "--out"):
        ap.add_argument(x, required=True)
    a = ap.parse_args()
    if os.path.lexists(a.out):
        die("out %s exists" % a.out)
    raw = dict((k, open(getattr(a, k), "rb").read()) for k in ("final", "listing", "hold", "allow", "prot"))
    if sha(raw["prot"]) != PROT_SHA:
        die("prot.txt is not the pinned %s" % PROT_SHA)
    prot = [l.strip().rstrip("/") for l in raw["prot"].decode().splitlines() if l.strip()]
    if len(prot) != 36:
        die("prot.txt has %d lines, not 36" % len(prot))
    final = json.loads(raw["final"].decode())["roots"]
    by_path = dict((r["path"], r) for r in final)
    if len(final) != N_FINAL or len(by_path) != N_FINAL:
        die("final has %d roots (%d distinct), not %d" % (len(final), len(by_path), N_FINAL))
    hold = table(raw["hold"], HOLD_HEADER, "hold file")
    for p, h in hold.items():
        if h["verdict"] not in HOLD_VERDICTS or p not in by_path:
            die("hold row %s: verdict %s not in %s, or not a dry-run candidate" % (p, h["verdict"], HOLD_VERDICTS))
    allow = table(raw["allow"], ALLOW_HEADER, "allow file")
    safe = sorted(p for p, r in by_path.items() if r["verdict"] == "SAFE")
    L = json.loads(raw["listing"].decode())
    lroots = dict((c["path"], c) for c in L["clone_roots"])
    if len(L["clone_roots"]) != N_LISTING or len(lroots) != N_LISTING:
        die("listing has %d clone roots, not %d" % (len(lroots), N_LISTING))
    git(a.repo, ["fetch", "origin"])
    origin = git(a.repo, ["rev-parse", "--verify", "refs/remotes/origin/main"])[1].strip()
    tags = evidence_tags(a.repo)
    dur, not_durable = {}, []
    for p in safe:
        if p in hold:
            continue
        dur[p] = durable(a.repo, by_path[p]["head"], tags)
        if dur[p] is None:
            not_durable.append(p)
    delete = [p for p in safe if p not in hold and dur[p] is not None]
    for p in delete:
        r, c = by_path[p], lroots.get(p)
        comps = p[len(ROOT) + 1:].split("/") if p.startswith(ROOT + "/") else []
        if not comps or any(not x or x in (".", "..") or not set(x) <= PATH_CHARS for x in comps):
            die("delete root %s is not a clean path under %s" % (p, ROOT))
        if r["kind"] not in KINDS or r.get("git_type") != "dir" or not re.fullmatch(r"[0-9a-f]{40}", r.get("head") or ""):
            die("delete root %s is kind %s with .git %s and HEAD %r" % (p, r["kind"], r.get("git_type"), r.get("head")))
        if c is None or c["git"] != "dir" or c["status"] != "complete":
            die("delete root %s is not a complete listing root with a .git dir" % p)
        if c["nested"] or c["incl_inodes"] != c["own_inodes"] or [q for q in lroots if q != p and is_under(q, p)]:
            die("delete root %s contains another listing root" % p)
        if any(is_under(p, q) or is_under(q, p) for q in prot):
            die("delete root %s meets a protected path" % p)
    files, hits = pinned_paths(a.repo)
    report, bad, used = [], set(), set()
    for P, where in hits:
        for d in safe:
            if not (is_under(P, d) or is_under(d, P)):
                continue
            if d in hold:
                report.append("HELD     %s <- %s %s (hold %s)" % (d, where, P, hold[d]["verdict"]))
            elif d not in delete:
                report.append("OUT      %s <- %s %s (not durable)" % (d, where, P))
            elif d in allow:
                used.add(d)
                report.append("ALLOWED  %s <- %s %s" % (d, where, P))
            else:
                report.append("REFUSE   %s <- %s %s" % (d, where, P))
                bad.add(d)
    print("pinned-inputs report: %d %s files on origin/main %s, %d pinned paths under ROOT; hits in SAFE roots:"
          % (len(files), PIN_FILE, origin[:12], len(hits)))
    for x in report:
        print("  " + x)
    if bad:
        die("%d delete root(s) meet a pinned input path with no allow row: %s" % (len(bad), sorted(bad)))
    mfiles, mhits = recent_mentions(a.repo, [p for p in safe if p in hold or p in delete])
    mreport, mbad = [], set()
    for d, where in mhits:
        if d in hold:
            mreport.append("HELD     %s <- %s" % (d, where))
        elif d in allow:
            used.add(d)
            mreport.append("ALLOWED  %s <- %s" % (d, where))
        else:
            mreport.append("REFUSE   %s <- %s" % (d, where))
            mbad.add(d)
    print("recent-mentions report: %d origin/main files changed since %s (outside %s and MANIFEST.tsv); hits:"
          % (len(mfiles), MENTION_SINCE, EXCLUDE_DIR))
    for x in mreport:
        print("  " + x)
    if mbad:
        die("%d delete root(s) named in a recently changed origin/main file with no allow row: %s" % (len(mbad), sorted(mbad)))
    stale = sorted(set(allow) - used)
    if stale:
        die("allow row(s) for a root that is not a delete root hit by a pin or a recent mention: %s" % stale)
    os.mkdir(a.out)
    with open(os.path.join(a.out, "delete-list.tsv"), "w") as fh:
        fh.write("\t".join(LIST_COLS) + "\n")
        for i, p in enumerate(delete, 1):
            r, c = by_path[p], lroots[p]
            row = [i, r["kind"], p, r["head"], r.get("branch") or "-", r["changed"], r["untracked"], r["ignored"],
                   r["root_mtime"], c["incl_newest_mtime"], r["listing_inodes"], r["listing_GiB"], dur[p],
                   allow[p]["basis"] if p in allow else "-"]
            fh.write("\t".join(str(x) for x in row) + "\n")
    with open(os.path.join(a.out, "listing-roots.tsv"), "w") as fh:
        fh.write("path\tgit\n")
        for p in sorted(lroots):
            fh.write("%s\t%s\n" % (p, lroots[p]["git"]))
    inodes = sum(int(by_path[p]["listing_inodes"]) for p in delete)
    gib = sum(float(by_path[p]["listing_GiB"]) for p in delete)
    kinds = {}
    for p in delete:
        kinds[by_path[p]["kind"]] = kinds.get(by_path[p]["kind"], 0) + 1
    dsum = {}
    for p in delete:
        dsum[dur[p]] = dsum.get(dur[p], 0) + 1
    out_sha = sha(open(os.path.join(a.out, "delete-list.tsv"), "rb").read())
    lr_sha = sha(open(os.path.join(a.out, "listing-roots.tsv"), "rb").read())
    with open(os.path.join(a.out, "build-summary.txt"), "w") as fh:
        fh.write("pscratch delete list: %d roots (%s), %d inodes, %.2f GiB\n" % (len(delete), kinds, inodes, gib))
        fh.write("SAFE %d; held %d %s; not durable (NEEDS-OWNER, HEAD only on a branch that may be deleted) %d %s\n"
                 % (len(safe), len([p for p in safe if p in hold]), sorted(p for p in safe if p in hold),
                    len(not_durable), not_durable))
        fh.write("durable via: %s\n" % sorted(dsum.items()))
        fh.write("inputs: final %s, listing %s, hold %s, allow %s, prot %s; origin/main %s; %d evidence tags\n"
                 % (sha(raw["final"]), sha(raw["listing"]), sha(raw["hold"]), sha(raw["allow"]), sha(raw["prot"]),
                    origin, len(tags)))
        fh.write("outputs: delete-list.tsv %s, listing-roots.tsv %s\n" % (out_sha, lr_sha))
        fh.write("pinned-inputs report: %d %s files, %d pinned paths under ROOT; hits in SAFE roots:\n"
                 % (len(files), PIN_FILE, len(hits)))
        for x in report:
            fh.write("  " + x + "\n")
        fh.write("recent-mentions report: %d origin/main files changed since %s (outside %s and MANIFEST.tsv); hits:\n"
                 % (len(mfiles), MENTION_SINCE, EXCLUDE_DIR))
        for x in mreport:
            fh.write("  " + x + "\n")
    print("BUILD OK: %s: %d roots, %d inodes, %.2f GiB; not durable %d; delete-list.tsv %s; listing-roots.tsv %s"
          % (a.out, len(delete), inodes, gib, len(not_durable), out_sha, lr_sha))
    return 0


if __name__ == "__main__":
    sys.exit(main())
