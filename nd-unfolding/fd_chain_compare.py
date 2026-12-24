#!/usr/bin/env python3
"""Two runs of an fd chain, byte for byte, but for where they ran.

A chain's records quote their own paths (argv) and the sha256 of upstream records, which quote theirs. So a rerun in
another directory differs in those bytes only. This compares every file of two run directories after replacing, in the
new run's text files:
  - the run and deploy directories named with --dir OLD=NEW (a whole path component, nothing else), and
  - the sha256 of a new-run file already shown equal, by its old-run sha256.
Nothing else is replaced, no tolerance is applied, and every replacement is listed. A file holding numbers that changed
stays different, and so does every record that quotes its digest.

chain.json holds each step's start time and duration: --times names it, and only its "start_utc" and "wall_s" values are
left out. PROFILE.json (fd_chain_profile.py's) is in the new run only. --listed gives the old run's own sha256 list: the
old run is then the files it lists, each checked against it, and nothing added to the directory since.

    fd_chain_compare.py --old DIR [--listed run.sha256] --new DIR --dir OLD=NEW [--dir ...] [--times chain.json]
                        [--out report.json]

Exit 0 when the same files exist on both sides and each is equal; 1 on any difference; 2 on a refused argument."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

TEXT = {".json", ".md", ".csv", ".txt", ".out", ".err", ".sha256", ".tsv"}
NEW_ONLY = {"PROFILE.json"}
END = rb"(?![A-Za-z0-9._+-])"            # what may not follow a directory's name: the rest of a longer name
SHA = re.compile(rb"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
TIMES = re.compile(rb'("start_utc": )"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"|("wall_s": )\d+(?:\.\d+)?')


class Refused(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def files(d: Path) -> dict:
    out = {}
    for q in sorted(d.rglob("*")):
        if q.is_symlink():
            raise Refused(f"{q} is a symlink")
        if q.is_file():
            out[q.relative_to(d).as_posix()] = q.read_bytes()
    if not out:
        raise Refused(f"{d} holds no file")
    return out


def listed(d: Path, sums: Path) -> dict:
    out = {}
    for ln in sums.read_text().splitlines():
        h, _, name = ln.partition("  ")
        name = name.removeprefix("./")
        q = d / name
        if not re.fullmatch(r"[0-9a-f]{64}", h) or not name or name in out or q.is_symlink() or not q.is_file():
            raise Refused(f"{sums}: {ln!r}")
        out[name] = q.read_bytes()
        if sha(out[name]) != h:
            raise Refused(f"{q} is not the file {sums} lists")
    if not out:
        raise Refused(f"{sums} lists no file")
    return out


def dirs(pairs: list, new: dict) -> list:
    """The directory pairs, longest new name first. A new-run text that already names an old directory is refused: the
    replacement would hide that it reads the old run."""
    out = []
    for p in pairs:
        o, sep, n = p.partition("=")
        if not sep or not all(re.fullmatch(r"(/[A-Za-z0-9._+-]+){2,}", x) for x in (o, n)) or o == n:
            raise Refused(f"--dir {p!r}: OLD=NEW, two different absolute directories")
        out.append((o.encode(), n.encode()))
    if len({n for _, n in out}) != len(out):
        raise Refused("two --dir give the same new directory")
    for name, b in new.items():
        for o, _ in out:
            if Path(name).suffix in TEXT and re.search(re.escape(o) + END, b):
                raise Refused(f"the new run's {name} already names {o.decode()}")
    return sorted(out, key=lambda x: -len(x[1]))


def canonical(b: bytes, pairs: list, digests: dict, used: list) -> bytes:
    for o, n in pairs:
        b, k = re.subn(re.escape(n) + END, lambda _: o, b)
        if k:
            used.append({"directory": [n.decode(), o.decode()], "times": k})

    def swap(m):
        h = m.group().decode()
        if h not in digests:
            return m.group()
        used.append({"digest": [h, digests[h][0]], "file": digests[h][1]})
        return digests[h][0].encode()
    return SHA.sub(swap, b)


def untimed(b: bytes) -> bytes:
    return TIMES.sub(lambda m: (m.group(1) or m.group(2)) + b"0", b)


def first_difference(a: bytes, b: bytes) -> dict:
    la, lb = a.split(b"\n"), b.split(b"\n")
    for i, (x, y) in enumerate(zip(la, lb), 1):
        if x != y:
            return {"line": i, "old": x[:200].decode(errors="replace"), "new": y[:200].decode(errors="replace")}
    return {"lines": [len(la), len(lb)]}


def compare(old: dict, new: dict, pairs: list, times: list) -> dict:
    missing, extra = sorted(set(old) - set(new)), sorted(set(new) - set(old) - NEW_ONLY)
    todo = sorted(set(old) & set(new))
    equal, digests, replaced = {}, {}, {}
    while True:
        found = []
        for name in todo:
            used: list = []
            a, b = old[name], new[name]
            if a != b and Path(name).suffix in TEXT:
                b = canonical(b, pairs, digests, used)
                if name in times:
                    a, b = untimed(a), untimed(b)
            if a == b:
                found.append(name)
                equal[name] = "bytes" if not used and old[name] == new[name] else "after the listed replacements"
                if used:
                    replaced[name] = used
                if old[name] != new[name] and name not in times:
                    digests[sha(new[name])] = (sha(old[name]), name)
        if not found:
            break
        todo = [n for n in todo if n not in equal]
    diff = {}
    for name in todo:
        b = canonical(new[name], pairs, digests, []) if Path(name).suffix in TEXT else new[name]
        a = old[name]
        if name in times:
            a, b = untimed(a), untimed(b)
        diff[name] = first_difference(a, b) if Path(name).suffix in TEXT else {"binary": [sha(a), sha(b)]}
    return {"equal": equal, "different": diff, "missing": missing, "extra": extra, "replacements": replaced,
            "times_left_out": sorted(set(times) & set(old))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--old", type=Path, required=True)
    ap.add_argument("--listed", type=Path, help="the old run's sha256 list")
    ap.add_argument("--new", type=Path, required=True)
    ap.add_argument("--dir", action="append", default=[], metavar="OLD=NEW")
    ap.add_argument("--times", action="append", default=[], metavar="FILE", help="a chain receipt, chain.json")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    try:
        if any(Path(t).name != "chain.json" for t in a.times):
            raise Refused("--times takes a chain.json only")
        old, new = listed(a.old, a.listed) if a.listed else files(a.old), files(a.new)
        rep = compare(old, new, dirs(a.dir, new), a.times)
    except Refused as e:
        print(f"REFUSED {e}", file=sys.stderr)
        return 2
    bad = len(rep["different"]) + len(rep["missing"]) + len(rep["extra"])
    exact = sum(v == "bytes" for v in rep["equal"].values())
    print(f"{len(rep['equal'])} of {len(old)} files equal: {exact} as they are, {len(rep['equal']) - exact} after "
          f"replacing directories and digests of files shown equal; different {len(rep['different'])}, missing "
          f"{len(rep['missing'])}, extra {len(rep['extra'])}")
    for k in ("missing", "extra"):
        for n in rep[k]:
            print(f"  {k}: {n}")
    for n, d in rep["different"].items():
        print(f"  different: {n}: {json.dumps(d)}")
    if a.out:
        with open(a.out, "x") as fh:
            fh.write(json.dumps(rep, indent=1) + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
