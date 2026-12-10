"""cov2d path fence (basename = whole token; in/out/prep only as parent/base) for LR's fs2_div at M: every file named on the command line, read from git at M (git show M:path),
is scanned for (1) any of the 36 protected paths, their basenames, and any ancestor dir of one (EQUAL/UNDER/ABOVE on
every /pscratch|/global|/home|~ path literal), (2) the two staged inputs (condition A) must appear. Fail closed: a
missing file, an empty file list, or a git error is REFUSED.
usage: fence_fs2.py REPO M PROT FILE... ; exit 0 = CLEAR, 1 = REFUSED."""
import os, re, subprocess, sys

def main(argv):
    if len(argv) < 5:
        print("REFUSED: usage"); return 1
    repo, m, protf, files = argv[1], argv[2], argv[3], argv[4:]
    prot = [l.strip().rstrip("/") for l in open(protf) if l.strip()]
    if len(prot) != 36:
        print(f"REFUSED: prot has {len(prot)} lines, not 36"); return 1
    bases = {os.path.basename(p): p for p in prot}
    staged = ["ensemble-stage-20261208/inputs/of_inputs_5d.npz", "ensemble-stage-20261208/inputs/bkg_dump.npz"]
    pathre = re.compile(r"(?:/pscratch|/global|/home|/dvs_ro|~)[^\s'\"`;|&<>(){}\[\],]*")
    # exact (file, stripped line) pairs reviewed at 93efb0d2 as non-reads: an error-message string, and a relative
    # argparse default read only with --universe Flux:IDX (fs2 never passes it; its tasks run under cd <deploy>)
    allow = {("nd-unfolding/rounding_mechanism_probe.py",
              'return "the expected input digests are not the declared of_inputs_5d.npz and bkg_dump.npz"'),
             ("2d-unfolding/unfold_2d_omnifold_unbinned.py", 'default="baseline_flux/flux_integral_universes_MEFHC.root",')}
    rv = subprocess.run(["git", "-C", repo, "rev-parse", "--verify", m + "^{commit}"], capture_output=True)
    if rv.returncode != 0:
        print("REFUSED: M does not resolve"); return 1
    print("M", rv.stdout.decode().strip())
    bad, seen_staged, n = [], set(), 0
    for f in files:
        r = subprocess.run(["git", "-C", repo, "show", f"{m}:{f}"], capture_output=True)
        if r.returncode != 0 or not r.stdout:
            print(f"REFUSED: cannot read {m}:{f}"); return 1
        txt = r.stdout.decode("utf-8", "replace")
        n += 1
        print("file %s blob %s" % (f, subprocess.run(["git", "-C", repo, "rev-parse", f"{m}:{f}"], capture_output=True).stdout.decode().strip()))
        if f.endswith(".sh"):   # expand simple VAR=value / VAR="value" assignments (one pass, in file order)
            env, out = {}, []
            for line in txt.splitlines():
                for k in sorted(env, key=len, reverse=True):
                    line = line.replace("${%s}" % k, env[k]).replace("$" + k, env[k])
                mv = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)=([^\s;'\"`$()]*|\"[^\"`$()]*\")\s*$", line)
                if mv:
                    env[mv.group(1)] = mv.group(2).strip('"')
                out.append(line)
            txt = "\n".join(out)
        for s in staged:
            if s in txt: seen_staged.add(s)
        for lineno, line in enumerate(txt.splitlines(), 1):
            if (f, line.strip()) in allow:
                print(f"ALLOWED {f}:{lineno} (reviewed non-read)")
                continue
            for lit in pathre.findall(line):
                c = lit.rstrip("/.:")
                for p in prot:
                    if c == p: bad.append(f"{f}:{lineno} EQUAL {p}")
                    elif c.startswith(p + "/"): bad.append(f"{f}:{lineno} UNDER {p}")
                    elif p.startswith(c + "/"): bad.append(f"{f}:{lineno} ABOVE {p} (literal {c})")
            for b, p in bases.items():
                # a whole token: not inside a longer name; the 3 shortest only as parent/base (generic English words)
                tok = b if len(b) > 4 else os.path.basename(os.path.dirname(p)) + "/" + b
                for mt in re.finditer(r"(?<![A-Za-z0-9_.-])" + re.escape(tok) + r"(?![A-Za-z0-9_-])", line):
                    if line[:mt.start()].endswith("ensemble-stage-20261208/inputs/"):
                        continue
                    bad.append(f"{f}:{lineno} BASENAME {tok} (protected {p})")
    print(f"files scanned: {n}; staged inputs named: {len(seen_staged)}/2")
    for b in bad: print("HIT", b)
    if bad or len(seen_staged) != 2:
        print("RESULT: REFUSED"); return 1
    print("RESULT: CLEAR"); return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
