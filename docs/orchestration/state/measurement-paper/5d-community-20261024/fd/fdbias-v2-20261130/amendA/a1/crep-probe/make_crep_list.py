#!/usr/bin/env python3
"""Builds crep-list.tsv: the 534 clear paths of A1's C-REPLAY pre-check (the director, 2026-12-06: Part A), from
committed records only.
- The source list is LL5D's pinned unfolds list, receipts-ll5d/hpss-u/hpss_ll5d_u_list.tsv. Its sha256 must equal
  ll5d_regrade_capture.py's LIST_SHA, read from that file (the list the run16 capture used).
- The rows kept:
  - the 80 C-REPLAY toys: the first 20 seeds of each generator's LL5D toy block, read from LL5D's own constant
    ll5d.TOY_SEEDS (g18 and ar23), in both readings (rev 2 §7: "the first 20 toys");
  - every null_roles row (454): the products ll5d_b.remade() reads for X_T and the deltas the capture's E uses.
- Each row's size and recorded atime come from the hpss-u manifest (u_manifest.raw.tsv.txt: sha256, size,
  atime_before, atime_after, name, read O_NOATIME on 2026-11-16). Each manifest sha256 must equal the list's for the
  same file.
Columns: role, sha256, size, manifest_atime_ns, path.
Run: python3 -I -B make_crep_list.py --repo <worktree> --write      (or --check)
"""
import argparse
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
LIST = FD + "/receipts-ll5d/hpss-u/hpss_ll5d_u_list.tsv"
MANIFEST = FD + "/receipts-ll5d/hpss-u/u_manifest.raw.tsv.txt"
CAPTURE = FD + "/regrade-crep-20261121/ll5d_regrade_capture.py"
READINGS = ("minus2", "all")
HEAD = "role\tsha256\tsize\tmanifest_atime_ns\tpath"


def seeds(repo: Path) -> dict:
    """The first 20 of each generator's toy seeds, from LL5D's constant (the director, 2026-12-07: a consumer takes
    LL5D's seeds from LL5D, so they cannot drift)."""
    nd = str(repo / "nd-unfolding")
    if nd not in sys.path:
        sys.path.insert(0, nd)
    import ll5d
    return {t: ll5d.TOY_SEEDS[t][:20] for t in ("g18", "ar23")}


def build(repo: Path) -> str:
    SEEDS = seeds(repo)
    want = re.findall(r'^LIST_SHA = "([0-9a-f]{64})"$', (repo / CAPTURE).read_text(), re.M)
    raw = (repo / LIST).read_bytes()
    if len(want) != 1 or hashlib.sha256(raw).hexdigest() != want[0]:
        raise SystemExit("hpss_ll5d_u_list.tsv is not the capture's LIST_SHA")
    man = {}
    for line in (repo / MANIFEST).read_text().splitlines():
        f = line.split("\t")
        if len(f) == 5 and re.fullmatch(r"[0-9a-f]{64}", f[0]):
            man[f[4]] = (f[0], int(f[1]), int(f[3]))
    toys = {"ll5d_%s_toy_%s_%d.npz" % (t, rd, s) for t in SEEDS for rd in READINGS for s in SEEDS[t]}
    rows, seen = [], set()
    for line in raw.decode().splitlines():
        kind, sha, path = line.split("\t")
        name = path.rsplit("/", 1)[1]
        if kind == "null_roles" or (kind == "toys" and name in toys):
            if name not in man or man[name][0] != sha:
                raise SystemExit("%s: the manifest's sha256 is not the list's" % name)
            rows.append("\t".join((kind, sha, str(man[name][1]), str(man[name][2]), path)))
            seen.add(name)
    if not toys <= seen:
        raise SystemExit("toys missing from the list: %s" % sorted(toys - seen)[:3])
    if sum(1 for r in rows if r.startswith("toys\t")) != 80 or sum(1 for r in rows if r.startswith("null_roles\t")) != 454:
        raise SystemExit("not 80 toys and 454 null roles")
    return "\n".join([HEAD] + rows) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    text = build(a.repo.resolve())
    target = HERE / "crep-list.tsv"
    if a.write:
        target.write_text(text)
        print(hashlib.sha256(text.encode()).hexdigest())
        return 0
    ok = target.is_file() and target.read_text() == text
    print("crep-list.tsv " + ("matches a fresh build" if ok else "DIFFERS from a fresh build"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
