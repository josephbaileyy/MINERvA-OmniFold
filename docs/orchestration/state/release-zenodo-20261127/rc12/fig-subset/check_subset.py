"""Check the fig2/fig3 subset: its sha256 is the recorded one, its key set is EXACTLY the 8 E_avail,W arrays (no
cov_*, no fig1 array), every array is numeric and loads with allow_pickle=False; with --parent, each array is
byte-equal (dtype, shape, bytes) to the parent's (the parent's sha256 must be 72394a2b...).
Usage: python3 -I check_subset.py SUBSET.npz SHA256 [--parent PARENT.npz]   (exit 0 iff every check passes)"""
import hashlib
import sys

import numpy as np

PARENT_SHA = "72394a2b4eff9f14b01903ff97525bcb690c2adee58ccaf573a8d95139b415b8"
KEYS = {"eavail_edges", "W_edges", "hData2D", "hGenCV2D", "gen_GENIE-CV", "gen_GENIE+MEC", "gen_NuWro", "gen_GiBUU"}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main(argv):
    if len(argv) not in (2, 4) or (len(argv) == 4 and argv[2] != "--parent"):
        print(__doc__)
        return 2
    sub, want = argv[0], argv[1]
    bad = []
    got = sha(sub)
    if got != want:
        bad.append("subset sha256 %s is not %s" % (got, want))
    with np.load(sub, allow_pickle=False) as z:
        files = set(z.files)
        if files != KEYS:
            bad.append("key set differs: extra %s, missing %s" % (sorted(files - KEYS), sorted(KEYS - files)))
        arrs = {k: np.array(z[k]) for k in files}
    for k, a in sorted(arrs.items()):
        if a.dtype.kind not in "fiu":
            bad.append("%s has dtype %s (not numeric)" % (k, a.dtype))
    if len(argv) == 4:
        par = argv[3]
        if sha(par) != PARENT_SHA:
            bad.append("parent sha256 is not %s" % PARENT_SHA)
        else:
            with np.load(par, allow_pickle=False) as p:
                for k in sorted(KEYS & files):
                    b = np.array(p[k])
                    if b.dtype != arrs[k].dtype or b.shape != arrs[k].shape or b.tobytes() != arrs[k].tobytes():
                        bad.append("%s differs from the parent" % k)
    for b in bad:
        print("FAIL", b)
    print("SUBSET CHECK: %s (%d keys: %s)" % ("OK" if not bad else "FAILED", len(files), " ".join(sorted(files))))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
