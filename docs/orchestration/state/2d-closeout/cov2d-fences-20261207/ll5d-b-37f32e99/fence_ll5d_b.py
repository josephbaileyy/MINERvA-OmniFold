"""cov2d's independent fence (FENCE_OUT) of limitation-resolver's ll5d_b launch package (ll5d-launch-20261209/) at M.

It imports nothing from the package. It extracts make_launch_tables.py from M, regenerates the class table read-only
from this repo at the table's two pinned commits (the login's own --commit/--producer literals at M), requires the
bytes to equal tables/SHA256SUMS at M, and then checks against cov2d's 36 (prot.txt), EQUAL / UNDER / ABOVE:
  1. every absolute path in ll5d-launch.json (staging root, world, cv, clip_prep, reads_receipted, ...) and the
     tape references' member prefix (ref_dir, made absolute);
  2. the environment literals of the shell files (P, PY, PYL) and the PW / deploy roots the login builds
     (P/ensemble-debug-ll5d-<set>-<UTC>, P/ensemble-ll5d-<set>-<UTC>);
  3. every NERSC path literal in the package code (tests and mutants excluded), and the ancestors of every candidate
     below the user roots that are ABOVE a protected path;
  4. the union of cov2d_protected_paths in *.json at M;
  5. the table's own fence pin (production-config.ready.json at M re-hashes to the table's sha256);
  6. every package blob is mode 100644;
  7. atime-named files at M that name a candidate (listed, not a verdict input).
Verdict: "FENCE: CLEAR" rc 0, or "FENCE: NOT CLEAR (n finding(s))" rc 3; rc 2 on a usage or read error.

usage: /usr/bin/python3 -I -B fence_ll5d_b.py M [--pkg-dir REPO_PATH]
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209"
PROT_FILE = os.path.expanduser("~/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt")
PROT_SHA = "9de02274bd834d11"
PY = os.path.expanduser("~/miniconda3/bin/python3")
USER_ROOTS = ("/pscratch/sd/j/josephrb", "/global/cfs/cdirs/m3246/josephrb", "/global/homes/j/josephrb",
              "/home/j/josephrb")
SHELLS = ("ll5d_login.sh", "ll5d_fetch.sh", "connect_ll5d.sh", "sbatch_ll5d.sh")
LIT = re.compile(r"(/(?:pscratch|global|dvs_ro|home/j)[A-Za-z0-9._+/-]*)")

findings = []


def bad(msg):
    findings.append(msg)
    print("FINDING:", msg)


def git(*a):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, check=True).stdout.decode("utf-8", "replace")


def under(a, b):
    return a == b or a.startswith(b.rstrip("/") + "/")


def rel(prot, cands):
    out = []
    for c in cands:
        for q in prot:
            if c == q:
                out.append(("EQUAL", c, q))
            elif under(c, q):
                out.append(("UNDER", c, q))
            elif under(q, c):
                out.append(("ABOVE", c, q))
    return out


def not_root_above(rows):
    """Drop ABOVE rows whose candidate is a user root or an ancestor of one (lookup through it opens no protected file)."""
    return [r for r in rows if r[0] != "ABOVE" or not any(under(u, r[1]) for u in USER_ROOTS)]


def main(argv):
    if len(argv) not in (1, 3) or (len(argv) == 3 and argv[1] != "--pkg-dir"):
        sys.stderr.write(__doc__)
        return 2
    pkg = argv[2] if len(argv) == 3 else PKG
    M = git("rev-parse", "--verify", argv[0] + "^{commit}").strip()
    raw = open(PROT_FILE, "rb").read()
    if not hashlib.sha256(raw).hexdigest().startswith(PROT_SHA):
        sys.stderr.write("prot.txt is not %s\n" % PROT_SHA)
        return 2
    prot = [l.strip() for l in raw.decode().splitlines() if l.strip()]
    assert len(prot) == 36 == len(set(prot))
    show = lambda f: git("show", "%s:%s/%s" % (M, pkg, f))
    print("M", M, "| prot.txt", PROT_SHA, "(36)")

    # the table, regenerated at the login's pinned commits
    login = show("ll5d_login.sh")
    pins = dict(re.findall(r"^(COMMIT|PRODUCER)=([0-9a-f]{40})\b", login, re.M))
    if set(pins) != {"COMMIT", "PRODUCER"}:
        bad("ll5d_login.sh at M has no 40-hex COMMIT= and PRODUCER= literals: %s" % pins)
        return finish()
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(__file__))) as td:
        open(os.path.join(td, "make_launch_tables.py"), "w").write(show("make_launch_tables.py"))
        r = subprocess.run([PY, "-I", "-B", os.path.join(td, "make_launch_tables.py"), "--repo", REPO, "--commit",
                            pins["COMMIT"], "--producer", pins["PRODUCER"], "--out", os.path.join(td, "t")],
                           capture_output=True, text=True)
        print("0. table regen at COMMIT %s PRODUCER %s: rc %d | %s" % (pins["COMMIT"][:8], pins["PRODUCER"][:8],
              r.returncode, r.stdout.strip().splitlines()[-1][:160] if r.stdout.strip() else r.stderr.strip()[-200:]))
        if r.returncode != 0:
            bad("the table generator failed at M")
            return finish()
        sums = {l.split()[1]: l.split()[0] for l in show("tables/SHA256SUMS").splitlines() if l.strip()}
        got = {f: hashlib.sha256(open(os.path.join(td, "t", f), "rb").read()).hexdigest() for f in sums}
        print("   tables/SHA256SUMS at M:", {f: (sums[f][:12], got[f] == sums[f]) for f in sorted(sums)})
        for f in sums:
            if got[f] != sums[f]:
                bad("regenerated %s is %s, not tables/SHA256SUMS %s" % (f, got[f][:16], sums[f][:16]))
        t = json.load(open(os.path.join(td, "t", "ll5d-launch.json")))

    # 1. every absolute path in the table
    tpaths = set()

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(k, str) and k.startswith("/"):
                    tpaths.add(k)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str) and o.startswith("/") and "\n" not in o:
            tpaths.add(o)
    walk(t)
    if isinstance(t.get("ref_dir"), str):
        tpaths.add("/" + t["ref_dir"].strip("/"))
    tpaths = {p for p in tpaths if LIT.fullmatch(p) or p.startswith("/home/")}
    print("1. absolute paths in the table (+ ref_dir): %d" % len(tpaths))
    for p in sorted(tpaths):
        print("   ", p)
    for kind, c, q in rel(prot, sorted(tpaths)):
        bad("table path %s %s protected %s" % (c, kind, q))

    # 2. shell literals and built roots
    env = {}
    for f in SHELLS:
        for k, v in re.findall(r"^(P|PY|PYL)=(\S+)", show(f), re.M):
            env.setdefault(k, {})[f] = v
    for k in sorted(env):
        print("2. %-4s %s" % (k, "; ".join("%s=%s" % (f, v) for f, v in sorted(env[k].items()))))
    p = env.get("P", {}).get("ll5d_login.sh", "")
    if not p:
        bad("no P= literal in ll5d_login.sh")
    built = [p + "/ensemble-debug-ll5d-SET-UTC", p + "/ensemble-ll5d-SET-UTC"] + \
        [v for k in ("PY", "PYL") for v in env.get(k, {}).values() if v.startswith("/")]
    for pat in ("ensemble-debug-ll5d-$SET-$TS", "ensemble-ll5d-$SET-$TS"):
        if "PW=$P/" + pat not in login:
            bad("ll5d_login.sh at M does not build PW=$P/%s" % pat)
    print("   built:", built)
    for kind, c, q in rel(prot, built):
        bad("built path %s %s protected %s" % (c, kind, q))

    # 3. code literals and ancestors
    names = git("ls-tree", "-r", "--name-only", M, pkg + "/").split()
    code = [n for n in names if n.endswith((".py", ".sh", ".json")) and "/test_" not in n and "/mutants_" not in n]
    # 2026-12-10 (M 37f32e99): also every BOUND row outside the package (the wrapper modules, evw5d, ess_capture,
    # pilot code, setup_salloc_env.sh). The pilot-c fence found these unscanned by a package-only list.
    blk = re.search(r"^# --- BOUND.*?\n(.*?)^# --- end BOUND", login, re.S | re.M)
    brows = re.findall(r"^([0-9a-f]{64})  (\S+)$", blk.group(1), re.M) if blk else []
    if len(brows) < 20:
        bad("BOUND block has %d rows (< 20)" % len(brows))
    outside = sorted({b for _, b in brows if not b.startswith(pkg + "/") and b.endswith((".py", ".sh"))})
    print("   BOUND rows %d; outside the package (.py/.sh): %d" % (len(brows), len(outside)))
    code = code + outside
    # exact (file, literal) pairs: ess_capture.SHARED's ESS defaults, never staged unless a scanned file calls a stager
    allow_lit = {("ess_capture.py", "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz"),
                 ("ess_capture.py", "/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz"),
                 ("ess_capture.py", "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b-_j-.npz")}
    stagers = re.compile(r"\bess\.stage\(|\bevw\.(run|main)\(|\bevw5d\.(run|main)\(|\bstage\(cfg\[")
    lits = {}
    for n in code:
        src = git("show", "%s:%s" % (M, n))
        base = n.rsplit("/", 1)[-1]
        if base not in ("evw5d.py", "ess_capture.py") and stagers.search(src):
            bad("%s calls ess.stage/evw.run/evw.main (the SHARED allowance assumes no caller)" % n)
        for m in LIT.findall(src):
            if (base, m.rstrip("/.")) in allow_lit:
                print("   ALLOWED %s %s (an unexecuted ess_capture.SHARED default)" % (base, m.rstrip("/.")))
                continue
            lits.setdefault(m.rstrip("/."), set()).add(base)
    print("3. NERSC path literals in %d code files: %d" % (len(code), len(lits)))
    for k in sorted(lits):
        print("   %s  <- %s" % (k, ", ".join(sorted(lits[k]))))
    for kind, c, q in not_root_above(rel(prot, sorted(lits))):
        bad("code literal %s %s protected %s" % (c, kind, q))
    cands = sorted(tpaths | set(built) | set(lits))
    anc = sorted({"/" + "/".join(x.strip("/").split("/")[:i]) for x in cands for i in range(1, len(x.strip("/").split("/")))})
    da = [r for r in not_root_above(rel(prot, anc)) if r[0] == "ABOVE"]
    print("   ancestors: %d; ABOVE a protected path below a user root: %s" % (len(anc), da or "none"))
    for kind, c, q in da:
        bad("ancestor %s ABOVE protected %s" % (c, q))

    # 4. union
    files = git("grep", "-l", "cov2d_protected_paths", M, "--", "*.json").split()
    union = set()

    def uw(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "cov2d_protected_paths" and isinstance(v, list):
                    union.update(x for x in v if isinstance(x, str) and x.startswith("/"))
                uw(v)
        elif isinstance(o, list):
            for v in o:
                uw(v)
    for fn in files:
        try:
            uw(json.loads(git("show", fn)))
        except ValueError:
            print("   unparsed json:", fn)
    extra = sorted(union - set(prot))
    print("4. union at M: %d paths in %d files; not in the 36: %s" % (len(union), len(files), extra))
    for kind, c, q in not_root_above(rel(extra, cands)):
        bad("candidate %s %s union path %s" % (c, kind, q))

    # 5. the table's fence pin
    fp = t.get("fence") or {}
    try:
        h = hashlib.sha256(subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (M, fp.get("path"))],
                                          capture_output=True, check=True).stdout).hexdigest()
    except subprocess.CalledProcessError:
        h = None
    print("5. table fence pin %s: %s" % (fp.get("path"), "match" if h == fp.get("sha256") else "MISMATCH %s" % h))
    if h != fp.get("sha256"):
        bad("the table's fence pin does not re-hash at M")

    # 6. modes
    modes = {}
    for l in git("ls-tree", "-r", M, pkg + "/").splitlines():
        modes.setdefault(l.split()[0], []).append(l.split("\t", 1)[1])
    print("6. package blob modes:", {k: len(v) for k, v in modes.items()})
    for k, v in modes.items():
        if k != "100644":
            bad("mode %s: %s" % (k, v))

    # 7. atime-named files naming a candidate (information)
    at = [(l.split()[2], l.split("\t", 1)[1]) for l in git("ls-tree", "-r", M).splitlines()
          if "atime" in l.split("\t", 1)[1].lower()]
    deep = [x for x in cands if not any(under(u, x) for u in USER_ROOTS)]
    hits = {}
    for sha, path in at:
        txt = git("cat-file", "blob", sha)
        for x in deep:
            if x in txt:
                hits.setdefault(path, []).append(x)
    print("7. atime-named files at M: %d | naming a candidate: %d" % (len(at), len(hits)))
    for path, v in sorted(hits.items()):
        print("   %s : %s" % (path, v[:3]))
    return finish()


def finish():
    if findings:
        print("FENCE: NOT CLEAR (%d finding(s))" % len(findings))
        return 3
    print("FENCE: CLEAR")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (subprocess.CalledProcessError, OSError) as e:
        sys.stderr.write("READ ERROR: %s\n" % e)
        sys.exit(2)
