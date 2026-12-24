"""The lane's pre-check of the IMD query's NERSC read set, for cov2d's fence (cov2d runs its own; this is an input).

Checks the connect's complete NERSC touch list (READS below: the twelve S1 dumps, their directory, the interpreter)
against (1) cov2d's 36 protected paths (a file given on the command line; its sha256 is printed), (2) the union of
every cov2d_protected_paths list in a *.json at commit M, each as EQUAL / UNDER / ABOVE, and (3) every tracked path at M
whose name contains "atime", for any that names a read path or the S1 directory. It also lists the NERSC path
literals in imd_remote.py and connect_imd.sh at M, which must all be in READS.

Usage: python3 -I -B fence_inputs_imd.py <M> <protected-paths file>
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = str(Path(__file__).resolve().parents[5])
PKG = "docs/orchestration/state/sentinel-trace-20261210/imd-query"
S1 = "/pscratch/sd/j/josephrb/measurement-paper/phase1/mp2/s1"
PLAYLISTS = ("1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P")
PY = "/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python"
READS = [f"{S1}/s1_{p}.npz" for p in PLAYLISTS] + [S1, PY]


def git(*a):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, check=True).stdout


def under(a, b):
    return a == b or a.startswith(b.rstrip("/") + "/")


def rel(prot, cand):
    out = []
    for r in cand:
        for q in prot:
            if r == q:
                out.append(("EQUAL", r, q))
            elif under(r, q):
                out.append(("UNDER", r, q))
            elif under(q, r):
                out.append(("ABOVE", r, q))
    return out


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    M, pf = argv
    M = git("rev-parse", "--verify", M + "^{commit}").decode().strip()
    raw = Path(pf).read_bytes()
    prot = [ln.strip() for ln in raw.decode().splitlines() if ln.strip()]
    print(f"M {M}")
    print(f"protected list {pf}: {len(prot)} paths, sha256 {hashlib.sha256(raw).hexdigest()}")
    print(f"READS ({len(READS)}):")
    for r in READS:
        print(f"   {r}")
    print("READS vs the protected list:", rel(prot, READS) or "none")
    lits = set()
    for f in ("imd_remote.py", "connect_imd.sh"):
        for m in re.findall(r"(/(?:pscratch|global)[^\s\"'`),;:{}]*)", git("show", f"{M}:{PKG}/{f}").decode()):
            lits.add(m.rstrip("/."))
    expand = {x for x in lits if "s1_<pl>" not in x}
    print(f"NERSC path literals in the reader and connect at M ({len(lits)}):", sorted(lits))
    stray = sorted(x for x in expand if x not in READS and not any(under(r, x) for r in READS))
    print("literals that are neither a READS entry nor an ancestor of one:", stray or "none")
    print("literals vs the protected list:", rel(prot, sorted(lits)) or "none")
    files = git("grep", "-l", "cov2d_protected_paths", M, "--", "*.json").decode().split()
    union = set()

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "cov2d_protected_paths" and isinstance(v, list):
                    union.update(x for x in v if isinstance(x, str))
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for fn in files:
        try:
            walk(json.loads(git("show", fn)))
        except ValueError:
            print("unparsed json:", fn)
    print(f"cov2d_protected_paths union at M: {len(union)} paths in {len(files)} files; "
          f"not in the protected list: {len(union - set(prot))}")
    print("READS vs the union:", rel(sorted(union), READS) or "none")
    ls = git("ls-tree", "-r", M).decode()
    at = [(ln.split()[2], ln.split("\t", 1)[1]) for ln in ls.splitlines() if "atime" in ln.split("\t", 1)[1].lower()]
    hits = {}
    for blob, p in at:
        t = git("cat-file", "blob", blob).decode("utf-8", "replace")
        for x in READS:
            if x in t:
                hits.setdefault(p, []).append(x)
    print(f"atime-named files at M: {len(at)}; naming a READS path: {len(hits)}")
    for p, v in sorted(hits.items()):
        print(f"   {p}: {len(v)} path(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
