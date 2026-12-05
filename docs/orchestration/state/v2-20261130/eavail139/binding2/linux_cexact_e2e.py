"""Linux end-to-end check of eavail139_cexact.py's real read path (O_NOATIME fileobj + uproot) on small ROOT files
written by uproot: equal multisets (permuted rows) give EQUAL, a changed value gives DIFFER, an event-key branch
refuses, and atime does not move under O_NOATIME. Run inside a Linux container."""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
import uproot

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "eavail139_cexact.py")
TUPLE = ("MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W", "MC_npip", "w_truth")


def tuples(n, seed, perm=None, bump=False, key=False):
    r = np.random.default_rng(seed)
    d = {"MC": r.random(n), "MC_pz": r.random(n) * 20, "MC_eavail": r.random(n), "MC_q3": r.random(n) * 2,
         "MC_W": r.random(n) * 3, "MC_npip": r.integers(0, 4, n).astype(np.int32), "w_truth": r.random(n),
         "MC_nproton": r.integers(0, 3, n).astype(np.int32), "MC_hadangle": r.random(n)}
    if perm is not None:
        d = {k: v[perm] for k, v in d.items()}
    if bump:
        d["MC_eavail"] = d["MC_eavail"].copy(); d["MC_eavail"][3] += 1e-6
    if key:
        d["mc_run"] = np.arange(n, dtype=np.int32)
    return d


def write(path, sig, td):
    with uproot.recreate(path) as f:
        f["mc_signal_reco"] = sig
        f["mc_truth_denom"] = td


def sha(path):
    import hashlib
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def run(lat, cv, out):
    p = subprocess.run([sys.executable, "-B", TOOL, "--lateral", lat, "--cv", cv, "--cv-sha256", sha(cv),
                        "--out", out], capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def main():
    d = tempfile.mkdtemp()
    n = 5000
    perm = np.random.default_rng(9).permutation(n)
    cv = os.path.join(d, "cv.root"); write(cv, tuples(n, 1), tuples(n, 2))
    same = os.path.join(d, "same.root"); write(same, tuples(n, 1, perm), tuples(n, 2, perm))
    diff = os.path.join(d, "diff.root"); write(diff, tuples(n, 1, perm, bump=True), tuples(n, 2, perm))
    keyed = os.path.join(d, "keyed.root"); write(keyed, tuples(n, 1, key=True), tuples(n, 2))
    # make atime observable: set it in the past so a relatime update would show
    for f in (cv, same):
        os.utime(f, (1_000_000_000, os.stat(f).st_mtime))
    res = {}
    rc, so, se = run(same, cv, os.path.join(d, "r1.json")); res["equal"] = (rc, json.loads(so)["verdict"], json.loads(so)["atime_changed"])
    rc, so, se = run(diff, cv, os.path.join(d, "r2.json")); res["differ"] = (rc, json.loads(so)["verdict"])
    rc, so, se = run(keyed, cv, os.path.join(d, "r3.json")); res["keyed"] = (rc, json.loads(so).get("refused", "")[:60])
    ok = (res["equal"] == (0, "EQUAL", []) and res["differ"] == (3, "DIFFER") and res["keyed"][0] == 2
          and "event-key" in res["keyed"][1])
    print(json.dumps(res))
    print("LINUX-CEXACT-E2E", "PASS" if ok else "FAIL", "O_NOATIME" if hasattr(os, "O_NOATIME") else "NO-O_NOATIME")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
